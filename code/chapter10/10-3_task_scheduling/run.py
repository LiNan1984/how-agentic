"""Observe real model tasks sharing a bounded Controller."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workbench"))

from controller import Controller
from lab import arguments, model_from_environment, new_run, execute, report, compare_runs
from settlement import BRIEF, material
from tasks import REPAIR_BRIEF


def main():
    parser = arguments('三项真实任务共享执行位置', HERE)
    parser.add_argument('--slots', type=int, choices=[1, 2, 3], default=2)
    parser.add_argument('--target-seconds', type=int, default=600,
                        help='从各任务提交时起计算的合格交付目标；开始前确定')
    parser.add_argument('--compare', nargs=2, metavar=('FIRST_RESULT','SECOND_RESULT'), help='只比较两次已有结果，不调用模型')
    args = parser.parse_args()
    if args.target_seconds <= 0: parser.error('交付目标必须大于零')
    if args.compare:
        compare_runs(args.compare,args.output/'comparison');return
    model = model_from_environment()
    folder, store, runtime = new_run(args, 'scheduling')
    controller = Controller(store, runtime, slots=args.slots, max_calls=args.max_calls)
    controller.configure(model)
    # Same workload and submission order for every slot setting.
    controller.create('工作日收入', BRIEF, kind='settlement', attachments=[material('weekday')])
    controller.create('修复预约余量', REPAIR_BRIEF, kind='code_repair')
    controller.create('周末收入', BRIEF, kind='settlement', attachments=[material('weekend')])
    try:
        timeline = execute(controller, args.timeout)
        report(folder, store, '真实任务的排队与交付',
               {'slots': args.slots, 'max_calls_per_task': args.max_calls,
                'workload': ['weekday-settlement', 'booking-repair', 'weekend-settlement']},
               timeline, deadline=args.target_seconds)
    finally:
        controller.shutdown()
        runtime.close()


if __name__ == '__main__': main()
