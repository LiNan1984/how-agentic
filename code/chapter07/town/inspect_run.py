"""Read a saved journey without calling a model or executing generated code.

This report checks evidence consistency. It does not measure improvement, prove
the meaning of a generated lesson, or replace trying the interface.
"""
import argparse
import hashlib
import json
from pathlib import Path

from world import check_plan, mission


def read_json(path):
    return json.loads(path.read_text(encoding='utf8'))


def inspect_run(folder):
    folder = Path(folder)
    state = read_json(folder/'state.json')
    events = state['events']
    calls = [read_json(p) for p in sorted((folder/'calls').glob('*.json'))]
    checks = []

    def record(name, passed, detail):
        checks.append({'check': name, 'passed': bool(passed), 'detail': detail})

    totals = {'requests': len(calls), 'returned': 0, 'failed': 0, 'unfinished': 0,
              'reported_tokens': 0, 'unknown_usage': 0}
    phases = {}
    for call in calls:
        status = call.get('status')
        totals[{'returned': 'returned', 'failed': 'failed'}.get(status, 'unfinished')] += 1
        tokens = (call.get('usage') or {}).get('total_tokens')
        if isinstance(tokens, (int, float)):
            totals['reported_tokens'] += tokens
        else:
            totals['unknown_usage'] += 1
        request = call.get('request', {})
        messages = request.get('messages', [])
        instruction = messages[0].get('content', '') if messages else ''
        phase = 'other'
        if request.get('tools'):
            try:
                phase = json.loads(messages[1]['content'])['task']
            except (ValueError, KeyError, IndexError, TypeError):
                phase = '任务执行'
        elif '整理可复用技能' in instruction:
            phase = '经验与技能整理'
        elif '纯函数 check' in instruction:
            phase = '程序候选'
        elif '图书馆的操作说明' in instruction:
            phase = '用途更新'
        row = phases.setdefault(phase, {'requests': 0, 'reported_tokens': 0, 'unknown_usage': 0})
        row['requests'] += 1
        if isinstance(tokens, (int, float)):
            row['reported_tokens'] += tokens
        else:
            row['unknown_usage'] += 1

    record('请求预算', len(calls) <= state['call_cap'],
           f"{len(calls)} / {state['call_cap']}，包含失败和未完成请求")
    record('没有仍未结束的请求', totals['unfinished'] == 0, totals['unfinished'])
    for number in range(1, 5):
        name = f'm{number}'
        delivery = state['deliveries'].get(name)
        if not delivery:
            record(name+' 交付', False, '尚无交付记录')
            continue
        # Recheck against current project rules, not the saved success flag.
        task = mission(number, state.get('choice') or 'quiet')
        grade = check_plan(delivery['plan'], task)
        record(name+' 当前规则复核', grade['ok'], grade)
        trace = [e for e in events if e.get('mission') == name and e['kind'] == 'tool']
        matching = [e for e in trace if e.get('tool') == 'deliver'
                    and e.get('arguments', {}).get('plan') == delivery['plan']
                    and e.get('result', {}).get('ok') is True]
        record(name+' 有对应交付回执', matching, len(matching))
        expected_version = {2: 'v1', 3: 'v1', 4: 'v2'}.get(number)
        if expected_version:
            loaded = [e for e in trace if e.get('tool') == 'load_skill'
                      and e.get('result', {}).get('version') == expected_version
                      and e['at'] <= delivery['at']]
            record(name+' 实际读取技能', loaded and delivery.get('skill_version') == expected_version,
                   {'expected': expected_version, 'events': [e['id'] for e in loaded]})
        if number >= 3:
            invoked = [e for e in trace if e.get('tool') == 'run_component'
                       and e.get('arguments', {}).get('plan') == delivery['plan']
                       and e.get('result', {}).get('accepted') is True
                       and e['at'] <= delivery['at']]
            record(name+' 组件核对同一方案', invoked, [e['id'] for e in invoked])

    v1 = state['skills'].get('v1')
    allowed = {e['id'] for e in events if e.get('mission') == 'm1' and e['kind'] == 'tool'}
    lessons = v1.get('lessons', []) if v1 else []
    supported = bool(lessons) and all(isinstance(x, dict) and x.get('source_event_ids')
                    and all(isinstance(k, str) and k in allowed for k in x['source_event_ids'])
                    for x in lessons)
    record('经验来源编号', supported, '只核对来源存在，不判定经验文字是否正确')
    component = state.get('component')
    program_ok = False
    if component:
        code = folder/'artifacts'/component/'checker.py'
        report = folder/'artifacts'/component/'grade.json'
        program_ok = (code.is_file() and report.is_file()
                      and hashlib.sha256(code.read_text('utf8').encode()).hexdigest() == state.get('component_hash')
                      and read_json(report).get('ok') is True)
    record('组件与已检查源码一致', program_ok, component)
    v2 = state['skills'].get('v2')
    scoped = bool(v1 and v2 and v1['steps'] == v2['steps']
                  and v2.get('library_policy', {}).get('scope') == 'library'
                  and v2['library_policy'].get('mode') == state.get('choice'))
    record('新用途范围与通用步骤', scoped, '不替代新版在旧用途上的实际重跑')
    confirmed = [e for e in events if e['kind'] == 'human' and e.get('choice') == state.get('choice')]
    record('用途有确认记录', confirmed, [e['id'] for e in confirmed])
    version_sequence = [e.get('version') for e in events if e['kind'] == 'rollback']
    reverted = 'v1' in version_sequence and 'v2' in version_sequence[version_sequence.index('v1')+1:]
    record('已体验回退与恢复', reverted, version_sequence)
    record('完整剧情结束', state.get('completed') and state['stage'] == 'finale', state['stage'])

    return {'journey': state['id'], 'stage': state['stage'],
            'delivered_tasks': len(state['deliveries']), 'usage': totals, 'phases': phases,
            'checks': checks, 'all_checks_passed': all(c['passed'] for c in checks),
            'limitations': ['只读核对，不调用模型、不执行生成代码。',
                            '按当前项目规则复核交付；历史规则变化时须核对保存的源码。',
                            '通过这些检查不代表效率提升或跨任务泛化，也不替代界面体验。']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journey', help='例如 runs/旅程编号')
    parser.add_argument('--output', type=Path, help='可选：保存报告的位置')
    args = parser.parse_args()
    report = inspect_run(args.journey)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(f"旅程 {report['journey']} · {report['stage']} · {report['delivered_tasks']}/4 项交付")
    print(f"{report['usage']['requests']} 次请求，{report['usage']['reported_tokens']} 个已报告 token，"
          f"{report['usage']['unknown_usage']} 次用量未知")
    for check in report['checks']:
        print(('通过' if check['passed'] else '待完成或需检查')+' · '+check['check'])
    print('这份报告核对记录一致性，不作为效果提升证明。')


if __name__ == '__main__':
    main()
