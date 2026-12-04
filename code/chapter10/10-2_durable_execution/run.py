"""Crash only this experiment's worker after a real model-produced file change."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workbench"))

import hashlib
import json
import os
import subprocess
import time
from agent import Model
from controller import Controller
from lab import arguments, model_from_environment, new_run, execute, report
from runtime import Runtime
from settlement import BRIEF, material
from store import Store


class CrashStore(Store):
    def finish_operation(self, op_id, result):
        operation = self.operation(op_id)
        if operation['name'] not in {'write_file', 'run_command'}:
            return super().finish_operation(op_id, result)
        data, files = self.runtime.export(operation['task'])
        if not any(f['size'] for f in files):
            return super().finish_operation(op_id, result)
        if self.boundary == 'after-result':
            super().finish_operation(op_id, result)
        # Capture evidence before the worker disappears. No tool message was appended yet.
        (self.root.parent / 'interrupted.zip').write_bytes(data)
        evidence = {'operation_id': op_id, 'tool': operation['name'],
                    'result_saved': self.boundary == 'after-result', 'files': files,
                    'calls_before_restart': self.get(operation['task'])['calls']}
        (self.root.parent / 'interruption.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf8')
        os._exit(73)


def worker(folder, ident, boundary):
    # Configuration arrives through stdin, never through command arguments or files.
    values = json.load(sys.stdin)
    model = Model(values['base'], values['model'], values['key'])
    runtime = Runtime(); store = CrashStore(folder)
    store.runtime = runtime; store.boundary = boundary
    task = store.get(ident)
    controller = Controller(store, runtime, slots=1, max_calls=task['budget']['max_calls'])
    store.end_phase(ident, 'queue')
    store.update(ident, status='running')
    try: controller.run(ident, model)
    finally:
        controller.shutdown(); runtime.close()


def main():
    parser = arguments('生成中的成果怎样从中断处继续', HERE)
    parser.add_argument('--boundary', choices=['after-result', 'before-result'], default='after-result')
    args = parser.parse_args()
    model = model_from_environment()
    folder, store, runtime = new_run(args, 'recovery')
    controller = Controller(store, runtime, slots=1, max_calls=args.max_calls)
    controller.configure(model)
    task = controller.create('中断后继续收入汇总', BRIEF, kind='settlement', attachments=[material()])
    ident = task['id']
    controller.shutdown()
    process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--worker', str(store.root), ident, args.boundary],
                               stdin=subprocess.PIPE, text=True, encoding='utf8')
    config = json.dumps({'base': model.base, 'model': model.model, 'key': model.key})
    try:
        try: process.communicate(config, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            process.kill(); process.wait()
        runtime.stop(ident)
        restored = Store(store.root)
        restored.recover()
        observed = {'worker_exit': process.returncode, 'recovered_status': restored.get(ident)['status']}
        evidence_path = folder / 'interruption.json'
        if evidence_path.exists():
            observed.update(json.loads(evidence_path.read_text(encoding='utf8')))
            observed['calls_after_restart'] = restored.get(ident)['calls']
            # Expose the interrupted draft in the same workbench file pane, without
            # confirming the operation or running a model/acceptance check again.
            artifacts = restored.root / 'artifacts'
            artifacts.mkdir(exist_ok=True)
            data = (folder / 'interrupted.zip').read_bytes()
            (artifacts / (ident + '.zip')).write_bytes(data)
            restored.update(ident, artifact={'files': observed['files'], 'bytes':len(data),
                                            'saved_at':time.time(), 'check':None})
        controller = Controller(restored, runtime, slots=1, max_calls=args.max_calls)
        controller.configure(model)
        timeline = []
        if process.returncode == 73 and args.boundary == 'after-result':
            controller.action(ident, 'resume')
            timeline = execute(controller, args.timeout)
            observed['saved_result_reused'] = any(e['kind'] == 'result_reused' and
                e['body']['operation_id'] == observed['operation_id'] for e in restored.events(ident))
        elif process.returncode == 73:
            try: controller.action(ident, 'resume')
            except ValueError: observed['automatic_resume_blocked'] = True
            else: raise AssertionError('未确认操作不应自动继续')
        else:
            observed['interruption_triggered'] = False
        report(folder, restored, '保留真实成果，从检查点继续', observed, timeline)
        print('中断时的实际成果：', folder / 'interrupted.zip')
    finally:
        if process.poll() is None: process.kill(); process.wait()
        controller.shutdown(); runtime.stop(ident); runtime.close()


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--worker': worker(*sys.argv[2:])
    else: main()
