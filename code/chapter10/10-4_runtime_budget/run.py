"""Use the workbench's persistent budget, restart it, and inspect retained work."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workbench"))

import time
from controller import Controller
from lab import arguments, model_from_environment, new_run, execute, report
from store import Store

BRIEF = """为周末放映室制作一个中文活动网页，交付 output/index.html。
第一步先写出可以打开的首页草稿，包含活动标题和三场放映的卡片；
随后补充本地报名表单，检查必填项和所选场次，提交后显示确认信息。
不使用外部资源，报名不发送到远端。检查页面后交付使用说明。
每一步都把已经完成的部分保存到 output，便于中断以后继续。"""


def main():
    parser = arguments('把请求预算接进工作台', HERE)
    parser.set_defaults(max_calls=4)
    parser.add_argument('--seconds', type=int, default=600, help='任务总时限，包括排队和重新启动')
    args = parser.parse_args()
    if args.seconds <= 0: parser.error('任务总时限必须大于零')
    model = model_from_environment()
    folder, store, runtime = new_run(args, 'budget')
    controller = Controller(store, runtime, slots=1, max_calls=args.max_calls)
    controller.configure(model)
    task = controller.create('有预算的活动网页', BRIEF, kind='webpage',
        budget={'max_calls': args.max_calls, 'deadline': time.time() + args.seconds})
    ident = task['id']
    try:
        timeline = execute(controller, args.timeout)
        before = store.budget_state(ident)
        restored = Store(store.root)
        restored.recover()
        controller = Controller(restored, runtime, slots=1, max_calls=args.max_calls)
        controller.configure(model)
        observed = {'before_restart': before, 'after_restart': restored.budget_state(ident)}
        if restored.get(ident)['status'] in {'failed', 'paused'}:
            try: controller.action(ident, 'resume')
            except ValueError as error: observed['resume_decision'] = str(error)
            else:
                # No further paid execution here; show that legitimate remaining budget permits continuation.
                controller.action(ident, 'pause')
                observed['resume_decision'] = '仍有有效预算，可以继续；本次观察未追加调用'
        else: observed['resume_decision'] = '任务已结束或需要核对，保留实际状态'
        report(folder, restored, '停止请求，保留已经完成的工作', observed, timeline)
    finally:
        controller.shutdown(); runtime.close()


if __name__ == '__main__': main()
