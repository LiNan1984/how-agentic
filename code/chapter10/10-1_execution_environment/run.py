"""Submit two real material-processing tasks to independent workspaces."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workbench"))

from controller import Controller
from lab import arguments, model_from_environment, new_run, execute, report
from settlement import BRIEF, material


def main():
    args = arguments('两份收入材料，共用一套 Agent 工作台', HERE).parse_args()
    model = model_from_environment()
    folder, store, runtime = new_run(args, 'isolation')
    controller = Controller(store, runtime, slots=2, max_calls=args.max_calls)
    controller.configure(model)
    tasks = [controller.create(title, BRIEF, kind='settlement', attachments=[material(batch)])
             for title, batch in [('工作日收入', 'weekday'), ('周末收入', 'weekend')]]
    observations = {}
    try:
        # Prepare both actual task workspaces before dispatch. No model chooses the mount.
        for task in tasks:
            runtime.provision(task['id'])
        a, b = [t['id'] for t in tasks]
        runtime.file(b, 'write', 'input/b-only.txt', '仅属于周末任务的边界检查材料')
        cross = runtime.shell(a, 'cat /workspace/input/b-only.txt')
        mounts = [[m['Name'] for m in runtime.inspect(t['id'])['Mounts']
                   if m['Destination'] == '/workspace'] for t in tasks]
        observations = {'independent_workspace_volumes': mounts[0] != mounts[1],
                        'other_task_marker_readable': cross['exit_code'] == 0,
                        'network_modes': [runtime.inspect(t['id'])['HostConfig']['NetworkMode'] for t in tasks]}
        if not observations['independent_workspace_volumes'] or observations['other_task_marker_readable']:
            raise RuntimeError('工作空间边界检查失败，尚未调用模型')
        # The normal Controller handles preparation, native tool calls, checking and ZIP delivery.
        timeline = execute(controller, args.timeout)
        report(folder, store, '两份材料怎样各自完成交付', observations, timeline)
    finally:
        controller.shutdown()
        for task in tasks: runtime.stop(task['id'])
        runtime.close()


if __name__ == '__main__': main()
