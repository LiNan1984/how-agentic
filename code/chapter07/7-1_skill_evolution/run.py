"""Collect experience, distill a skill, then try an edited skill on a new task."""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'town'))
from lab_core import collect, compare, distill, main_error, new_task, operation, parser, text_file
from world import check_plan, mission


def review():
    excerpt = json.loads(Path(__file__).with_name('square_excerpt.json').read_text(encoding='utf-8'))
    task = mission(1)
    original = excerpt['plan']
    print(f"经验原文（据 {', '.join(excerpt['source_event_ids'])}）：{excerpt['lesson']}")
    print(f"所引规则：{excerpt['source_rule']}")
    print(f"原交付 {excerpt['delivery_event_id']}：{original['lanterns']} 盏灯，"
          f"{original['speakers']} 个音箱，音量 {original['volume']}，回执 {excerpt['result']['watts']} W。")
    for label, changes in [('重放原方案', {}), ('只调高一档音量', {'volume': original['volume'] + 1}),
                           ('只增加一个音箱', {'speakers': original['speakers'] + 1})]:
        result = check_plan({**original, **changes}, task)
        outcome = '通过' if result['ok'] else '、'.join(result['errors'])
        print(f"{label}：{result['watts']} W，{outcome}")


def main():
    p = parser('实验 7-1：经历 → 技能 → 新任务')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('review', help='在本地用广场原方案检验一条经验的解释')
    c = sub.add_parser('collect', help='导入广场记录，或用 API 单独完成广场任务')
    c.add_argument('--journey')
    d = sub.add_parser('distill', help='用 API 从实际记录整理技能')
    d.add_argument('--evidence', type=Path, required=True)
    t = sub.add_parser('compare', help='同一新任务分别使用原版与候选')
    t.add_argument('--candidate', type=Path, required=True)
    t.add_argument('--baseline', type=Path, help='省略时原版不加载技能，工具和请求上限相同')
    args = p.parse_args()
    if args.command == 'review':
        review()
        return
    with operation(args.workspace, 'skill-'+args.command) as op:
        if args.command == 'collect':
            print('输入记录：'+str(collect(op, args.journey)))
        elif args.command == 'distill':
            print('可修改的技能：'+str(distill(op, args.evidence)))
        else:
            baseline = text_file(args.baseline) if args.baseline else ''
            report = compare(op, baseline, text_file(args.candidate), [new_task('river')])
            print('候选交付：'+('通过' if report['compatible'] else '未通过或请求未完成'))
            print('对照结果：'+str(op.folder/'RESULTS.md'))


if __name__ == '__main__':
    main_error(main)
