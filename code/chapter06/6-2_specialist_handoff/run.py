"""Check what a film editor needs in order to resolve a follow-up."""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'shared'))
from member import Member, main
from chat import parse_object, save
from film_plan import load_material, build_plan, export_proposal, PATCH_SCHEMA


def assess(reply, visible, selected):
    decision = parse_object(reply)
    status = decision.get('status')
    reason = decision.get('reason')
    if status not in ('clarify', 'choose') or not isinstance(reason, str) or not reason.strip():
        raise ValueError('需要 choose 或 clarify，并说明依据')
    if status == 'clarify':
        return '有方案仍需追问' if visible else '缺少方案，已追问'
    if not visible:
        return '缺少方案，选择无依据'
    if decision.get('wait_seconds') != selected['wait_seconds']:
        return '与用户所选方案不符'
    return '与所选方案吻合'


def run(case, session):
    choice = case['choice']
    if type(choice) is not int or choice not in (1, 2) or '{choice}' not in case['followup']:
        raise ValueError('请用 choice 指定 1 或 2，并在追问中保留 {choice}')
    original, material = load_material()
    save(session.output / 'source-plan.json', original)
    reception = Member('接待成员', '将用户的请求整理为剪辑委托。不要替剪辑成员制定方案。', session)
    handoff = reception.ask({'request': case['request'], 'film': material['title']})
    instruction = '你是接手本次修改的剪辑成员。只能依据收到的材料工作，不猜测以前说过的内容。'
    editor = Member('剪辑成员', instruction, session)
    brief = {'handoff': handoff, 'timeline': material, 'constraints': case['constraints'],
             'task': '提出两种都可执行但等待时长不同的剪法，分别说明节奏意图。只返回 {"options":[第一种,第二种]}。每项都用下面的 ready 方案格式。' + PATCH_SCHEMA}
    raw = editor.ask(brief)
    options = parse_object(raw).get('options')
    if not isinstance(options, list) or len(options) != 2:
        raise ValueError('需要两个有序剪法')
    for option in options:
        build_plan(original, option, case['constraints'])
    if options[0]['wait_seconds'] == options[1]['wait_seconds']:
        raise ValueError('两个剪法必须有不同的等待时长')
    save(session.output / 'options.json', options)
    followup = {'followup': case['followup'].format(choice=choice),
                'task': '知道所指剪法时返回 {"status":"choose","wait_seconds":实际数值,"reason":"依据"}；缺少所指方案时返回 {"status":"clarify","reason":"你要问用户的问题"}。'}
    fresh = Member('剪辑成员', instruction, session)
    fresh.history = [{'task': brief}]
    selected = options[choice - 1]
    reports = {}
    for label, member, visible in [('未收到上轮方案', fresh, False), ('保有上轮方案', editor, True)]:
        reply = member.ask(followup)
        reports[label] = {'回答': reply, '检查': assess(reply, visible, selected)}
        save(session.output / 'handoff.json', reports)
    exported = {'plan_exported': False}
    if reports['保有上轮方案']['检查'] == '与所选方案吻合':
        exported = export_proposal(json.dumps(selected, ensure_ascii=False), session, original, case['constraints'])
    return {'交接摘要': handoff, '两种剪法': options, '追问对照': reports, '计划交付': exported}


if __name__ == '__main__':
    main(run, __file__, '让剪辑成员接续修改与追问', 4)
