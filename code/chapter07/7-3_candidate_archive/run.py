"""Propose a scoped addition, run old/new uses, adopt or keep the baseline."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'town'))
from lab_core import (compare, digest, execute, main_error, new_task, operation, parser, read,
                      report_path, skill_from_journey, text_file)
from llm import write_json


def prepare(op, baseline, choice):
    if (op.root/'versions.json').exists():
        raise ValueError('此工作目录已有版本，请继续使用或另建工作目录')
    op.text('baseline.md', baseline)
    entry = {'path': str((op.folder/'baseline.md').relative_to(op.root)), 'sha256': digest(baseline)}
    write_json(op.root/'versions.json', {'baseline': entry})
    write_json(op.root/'confirmed.json', {'place': 'library', 'choice': choice})
    write_json(op.root/'active.json', {'version': 'baseline', **entry})


def context(op):
    versions = read(op.root/'versions.json')
    entry = versions['baseline']; path = (op.root/entry['path']).resolve()
    if not path.is_relative_to(op.root):
        raise ValueError('版本路径超出工作目录')
    baseline = text_file(path)
    if digest(baseline) != entry['sha256']:
        raise ValueError('原版快照被修改，请恢复原件或重新 prepare')
    return baseline, read(op.root/'confirmed.json')['choice']


def scope_check(baseline, candidate):
    # The prefix is enforced by the host; this is not evidence of model learning.
    marker = '\n\n## 仅限图书馆\n'
    return candidate.startswith(baseline+marker) and bool(candidate[len(baseline+marker):].strip())


def propose(op):
    baseline, choice = context(op)
    material = {'skill': baseline, 'confirmed_use': choice,
                'meaning': '灯下静读，不使用音箱' if choice == 'quiet' else '轻声故事会，音量为 1'}
    result = op.object('为已有技能补充仅适用于图书馆的操作说明。返回 addition（文字）和 reason。'
                       '不重写通用步骤，不把图书馆条件推广到其他场地。', material)
    op.save('proposal.json', result)
    if not isinstance(result.get('addition'), str) or not result['addition'].strip():
        raise ValueError('缺少附加说明')
    candidate = baseline+'\n\n## 仅限图书馆\n'+result['addition'].strip()
    op.text('candidate.md', candidate)
    return op.draft('candidate.md', candidate)


def evaluate(op, candidate):
    baseline, choice = context(op)
    if not scope_check(baseline, candidate):
        op.text('candidate.md', candidate)
        op.save('scope-review.json', {'passed': False})
        raise ValueError('候选须保留原通用步骤，仅在“仅限图书馆”下补充；候选已保留')
    op.save('scope-review.json', {'passed': True, 'meaning': '宿主保证原文未变；实际行为由新任务检查'})
    report = compare(op, baseline, candidate, [new_task('square'), new_task('library', choice)])
    report['choice'] = choice
    op.save('comparison.json', report)
    lines = ['| 场地 | 手册 | 音箱数 | 音量 | 交付 |', '| --- | --- | ---: | ---: | --- |']
    for row in report['rows']:
        plan = row['plan'] or {}
        place = {'lab-square': '广场', 'lab-library': '图书馆'}[row['task']]
        version = '原版' if row['condition'] == 'baseline' else '候选'
        lines.append(f"| {place} | {version} | {plan.get('speakers', '—')} | "
                     f"{plan.get('volume', '—')} | {'通过' if row['passed'] else '未交付'} |")
    table = '\n'.join(lines)
    summary = (op.folder/'RESULTS.md').read_text(encoding='utf8')
    op.text('RESULTS.md', summary+'\n'+table+'\n')
    print(table)
    return report


def adopt(op, path):
    baseline, choice = context(op)
    report = read(path)
    candidate = text_file(path.parent/'candidate.md')
    if not (report.get('compatible') and report.get('choice') == choice
            and report['candidate_sha256'] == digest(candidate)
            and report['baseline_sha256'] == digest(baseline)
            and scope_check(baseline, candidate)):
        raise ValueError('候选未通过、输入不匹配或评价后已修改，保留当前版本')
    # Verify all four actual recorded results rather than a lone pass flag.
    expected = {(task, name) for task in ('lab-square','lab-library') for name in ('baseline','candidate')}
    rows = report.get('rows', [])
    if {(r['task'],r['condition']) for r in rows} != expected or len(rows) != 4:
        raise ValueError('缺少新旧用途的完整执行记录')
    for row in rows:
        if read(path.parent/row['task']/row['condition']/'result.json') != {k:v for k,v in row.items() if k != 'condition'}:
            raise ValueError('比较记录与任务结果不一致')
        if row['error_type'] or (row['condition'] == 'candidate' and not row['passed']):
            raise ValueError('候选未完成全部用途检查')
    op.text('candidate.md', candidate)
    version = 'candidate-'+op.folder.name
    entry = {'path': str((op.folder/'candidate.md').relative_to(op.root)), 'sha256': digest(candidate),
             'evaluation': str(path.relative_to(op.root))}
    versions = read(op.root/'versions.json'); versions[version] = entry
    write_json(op.root/'versions.json', versions)
    switch(op, version)
    return version


def switch(op, version):
    versions = read(op.root/'versions.json')
    if version not in versions:
        raise ValueError('只能选择原版或已经采用的候选版本')
    entry = versions[version]
    path = (op.root/entry['path']).resolve()
    if not path.is_relative_to(op.root) or digest(text_file(path)) != entry['sha256']:
        raise ValueError('版本快照已变更')
    prior = read(op.root/'active.json')
    active = {'version': version, **entry}
    op.save('version-change.json', {'before': prior, 'after': active})
    write_json(op.root/'active.json', active)


def current_skill(root):
    root = root.resolve()
    active = read(root/'active.json')
    path = (root/active['path']).resolve()
    if not path.is_relative_to(root):
        raise ValueError('版本路径超出工作目录')
    skill = text_file(path)
    if digest(skill) != active['sha256']:
        raise ValueError('当前版本已改变，请重新检查')
    return active['version'], skill


def main():
    p = parser('实验 7-3：确认范围 → 候选更新 → 新旧用途检查 → 采用与回退')
    sub = p.add_subparsers(dest='command', required=True)
    pre = sub.add_parser('prepare')
    source = pre.add_mutually_exclusive_group(required=True)
    source.add_argument('--skill', type=Path); source.add_argument('--journey')
    pre.add_argument('--choice', choices=['quiet','story'], required=True)
    sub.add_parser('propose', help='API 生成局部说明，输出可编辑 candidate.md')
    ev = sub.add_parser('compare'); ev.add_argument('--candidate', type=Path, required=True)
    ad = sub.add_parser('adopt'); ad.add_argument('--report', type=Path, required=True)
    sw = sub.add_parser('switch'); sw.add_argument('--version', required=True)
    sub.add_parser('show', help='查看已确认的用途和下一次任务将收到的手册，不调用模型')
    use = sub.add_parser('use', help='让当前采用版本实际处理一项新委托')
    use.add_argument('--place', choices=['square','library'], required=True)
    args = p.parse_args()
    if args.command == 'show':
        version, skill = current_skill(args.workspace)
        choice = read(args.workspace/'confirmed.json')['choice']
        print('图书馆用途：'+{'quiet': '灯下静读', 'story': '轻声故事会'}[choice])
        print('下次使用的版本：'+version+'\n\n'+skill)
        return
    with operation(args.workspace, 'scope-'+args.command) as op:
        if args.command == 'prepare':
            prepare(op, text_file(args.skill) if args.skill else skill_from_journey(args.journey), args.choice)
            print('原版与用途已保存。')
        elif args.command == 'propose':
            print('可修改的候选：'+str(propose(op)))
        elif args.command == 'compare':
            report = evaluate(op, text_file(args.candidate))
            print('采用条件：'+('满足，可自行决定是否采用' if report['compatible'] else '不满足，继续使用当前版本'))
        elif args.command == 'adopt':
            print('已采用：'+adopt(op, report_path(args.workspace, args.report)))
        elif args.command == 'switch':
            switch(op, args.version)
            print('当前版本：'+args.version+'；已发生的执行与确认保留。')
        else:
            version, skill = current_skill(op.root)
            _, choice = context(op)
            result = execute(op, new_task(args.place, choice), skill=skill)
            print('采用 '+version+'：'+('交付通过' if result['passed'] else '尚未交付'))


if __name__ == '__main__':
    main_error(main)
