"""Story and editing members exchange constraints before exporting one plan."""
from pathlib import Path
import math
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'shared'))
from member import Member, main
from chat import parse_object, save
from film_plan import load_material, export_proposal, number, PATCH_SCHEMA


def duration_check(original, constraints):
    shots = original['shots']
    fixed = sum(s['target_seconds'] for s in shots if s['id'] != 's03')
    available = next(s['target_seconds'] for s in shots if s['id'] == 's03')
    fps = original['fps']
    minimum = number(constraints['min_wait_seconds'])
    limit = number(constraints['max_total_seconds'])
    if minimum < 0 or limit <= 0:
        raise ValueError('Invalid duration constraints')
    # A forward/reverse cut needs two equal, nonempty whole-frame halves.
    wait_frames = 2 * max(1, math.ceil(minimum * fps / 2))
    wait = wait_frames / fps
    shortest = fixed + wait
    return {'fixed_seconds': fixed, 'minimum_wait_frames': wait_frames,
            'minimum_wait_seconds': wait, 'available_wait_seconds': available,
            'shortest_total_seconds': shortest, 'extra_seconds_needed': max(0, shortest - limit),
            'duration_feasible': wait <= available and shortest <= limit}


def run(case, session):
    original, material = load_material()
    save(session.output/'source-plan.json', original)
    story = Member('分镜成员', '负责叙事与动作完整性。根据自己的保留条件提出节奏方案，收到剪辑反馈后修订；不能假称已看过画面。', session)
    editor = Member('剪辑与声音成员', '负责成片时长、现有素材与声音范围。指出具体冲突与可操作的调整，直接写给分镜成员。', session)
    proposal = story.ask({'goal': case['goal'], 'your_constraints': case['story'],
        'shots': material['shots']})
    reply = editor.ask({'goal': case['goal'], 'your_constraints': case['editing'],
        'timeline': material, 'from_story': proposal})
    final = story.ask({'from_editor': reply,
        'task': '保留双方限制，形成共同修改候选。'+PATCH_SCHEMA+
        '若判断为时长冲突，再填写 fixed_seconds（固定三镜时长之和）、shortest_total_seconds'
        '（按整帧往返计算的最短总长）、extra_seconds_needed（超出总长上限多少秒，未超填0）。'
        '在 reason 中提出一项可交给委托人决定的取舍。'})
    constraints = {'min_wait_seconds': case['story']['min_wait_seconds'],
                   'max_total_seconds': case['editing']['max_total_seconds']}
    timing = duration_check(original, constraints)
    save(session.output/'duration-check.json', timing)
    exported = export_proposal(final, session, original, constraints)
    if exported.get('status') == 'conflict':
        patch = parse_object(final)
        fields = ('fixed_seconds', 'shortest_total_seconds', 'extra_seconds_needed')
        agrees = all(type(patch.get(k)) in (int, float) and
                     math.isclose(patch[k], timing[k], rel_tol=0, abs_tol=1e-8) for k in fields)
        if timing['duration_feasible']:
            exported['status'] = '时长可满足，请复核成员提出的冲突'
        elif not agrees:
            exported['status'] = '时长确有冲突，成员给出的计算尚未核对通过'
        else:
            exported['status'] = '时长冲突已核实，等待你决定放宽哪项要求'
    return {'分镜提议': proposal, '剪辑与声音回应': reply,
            '共同修改候选': final, '独立时长计算': timing, '计划交付': exported}


if __name__ == '__main__':
    main(run, __file__, '协调短片动作、时长与声音', 3)
