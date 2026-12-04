"""Plan timing and causal handoffs before generating replacement footage."""
import argparse
import json
from pathlib import Path
from core import Store, save_json
from providers import Chat


def validate_timing(plan):
    shots = plan.get('shots', [])
    if len(shots) != 4:
        raise ValueError('Return four shots')
    for i, shot in enumerate(shots):
        if shot.get('id') != f's{i+1:02d}':
            raise ValueError('Use s01..s04 in order')
        seconds = shot.get('target_seconds')
        if type(seconds) is not int or not 1 <= seconds <= 7:
            raise ValueError('target_seconds must be integer 1..7')
        for field in ('duration_reason', 'action', 'start_state', 'end_state', 'video_prompt'):
            if not isinstance(shot.get(field), str) or not shot[field].strip():
                raise ValueError('Each shot requires '+field)
        if i in (1, 3):
            generated = shot.get('generation_seconds')
            if type(generated) is not int or not 4 <= generated <= 15 or generated < seconds:
                raise ValueError('Replacement generation_seconds must cover target_seconds and obey 4..15')
    if not 14 <= sum(s['target_seconds'] for s in shots) <= 18:
        raise ValueError('Total editorial duration must be 14..18 seconds')
    if len({s['target_seconds'] for s in shots}) == 1:
        raise ValueError('Use action-led timing, not equal allocations')
    if shots[0]['target_seconds'] > 3 or shots[2]['target_seconds'] > 3:
        raise ValueError('Keep the two anticipation beats short (<=3 seconds)')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--brief', required=True)
    args = parser.parse_args()
    root = Path(args.workspace); root.mkdir(parents=True, exist_ok=True)
    store = Store(root); marker = root/'session.json'
    if marker.exists():
        pid = json.loads(marker.read_text(encoding='utf8'))['project_id']
    else:
        pid = store.create('咕铛：先编排动作与节奏，再生成倒水和纸杯揭晓替换镜头', 'live')['id']
        save_json(marker, {'project_id': pid})
    folder = store.folder(pid)
    agent = Chat({'llm': {'base_url': 'https://kuaipao.ai/v1', 'model': 'deepseek-v4.1-flash-1017-特价', 'key_env': 'FILM_GATEWAY_KEY'}}, store, pid)
    proposal = folder/'timing-proposal.json'
    if not proposal.exists():
        plan = agent.run('节奏与动作编排',
            '为已批准的四段故事制定生成前计划，总长14—18秒，按动作需要分配不等长镜头。'
            '返回title,shots。shots依次s01..s04，每项包含id,title,target_seconds(整数),generation_seconds(新生成镜头4—15整数；复用为null),'
            'duration_reason,action,start_state,end_state,video_prompt。s01和s03各<=3秒。s02必须实际提壶向画外倒热水，不能只看水壶。'
            's04须清晰普通光滑奶白纸杯，面条只在杯口，罩完全抬离再停顿。提示词时间按各自generation_seconds编写。'
            '生成时长与最终剪辑时长分别写，后续不能靠隐式冻结补齐。不要新增角色、文字或对白。',
            {'brief': Path(args.brief).read_text(encoding='utf8')}, validate_timing)
        save_json(proposal, plan)
    else:
        plan = json.loads(proposal.read_text(encoding='utf8')); validate_timing(plan)
    review_path = folder/'timing-review.json'
    if not review_path.exists():
        def check(value):
            if type(value.get('approved')) is not bool or not isinstance(value.get('issues'), list):
                raise ValueError('Return approved:boolean and issues:list')
        review = agent.run('因果与节奏复核',
            '只审文字方案，不能宣称看过新视频。核对倒水→盖罩→泡面揭晓的因果是否明确；'
            '不等长安排是否给动作足够时间；复用两段与新生成两段交接是否合理。'
            'source旧第三镜可取前段正反往返回到盖罩状态，这项剪辑已经允许。'
            '返回approved:boolean,issues:[{shot_id,problem,suggestion}],visual_checks:[string]。',
            {'plan': plan}, check)
        save_json(review_path, review)
    else:
        review = json.loads(review_path.read_text(encoding='utf8'))
    print(json.dumps({'project_id':pid,'timing':[s['target_seconds'] for s in plan['shots']],
                      'generation':[s['generation_seconds'] for s in plan['shots']],
                      'review':review},ensure_ascii=False))


if __name__ == '__main__': main()
