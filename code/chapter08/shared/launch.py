"""Launch the calculator or returns experiment with the packaged training code."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

CHAPTER = Path(__file__).resolve().parents[1]
BACKEND = CHAPTER / 'shared/training'
STUDY = BACKEND / 'study-20261129'
sys.path.insert(0, str(BACKEND))
from resource_data import dataset_root


def main(kind):
    parser = argparse.ArgumentParser(description='先预览运行计划；加 --execute 才启动模型。')
    parser.add_argument('action', choices=['train', 'evaluate', 'export'])
    parser.add_argument('--python', default=sys.executable, help='本实验独立环境的 Python')
    parser.add_argument('--model', type=Path, help='本地模型目录：训练用底模，评价也可用训练后模型')
    parser.add_argument('--checkpoint', type=Path, help='开发集选出的原生 global_step 目录')
    parser.add_argument('--split', choices=['dev', 'test'], default='dev')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if args.action == 'train' and (args.checkpoint or args.split == 'test'):
        parser.error('训练从基座开始，只使用训练集和开发集。')
    if args.action == 'export' and not args.checkpoint:
        parser.error('导出需要 --checkpoint。')
    if args.action != 'export' and not args.model:
        parser.error('请用 --model 指向本地模型目录。')
    output = args.output.resolve()
    plan = {'experiment': kind, 'action': args.action, 'split': args.split,
            'model': str(args.model.resolve()) if args.model else None,
            'checkpoint': str(args.checkpoint.resolve()) if args.checkpoint else None,
            'output': str(output), 'python': args.python,
            'external_model_api': False, 'execute': args.execute,
            'training': {'maximum_updates': 96, 'development_every': 8,
                         'minimum_updates': 64 if kind == 'calculator' else 24,
                         'patience': 3, 'questions_per_batch': 32 if kind == 'calculator' else 4,
                         'trajectories_per_question': 4 if kind == 'calculator' else 8}}
    print(json.dumps(plan, ensure_ascii=False, indent=2), flush=True)
    if not args.execute:
        return
    if sys.platform != 'linux':
        parser.error('训练和模型评价使用 Linux GPU 环境；Windows 可阅读材料和运行环境实验。')
    if output.exists():
        parser.error('输出目录已经存在，请为本次运行选择新目录。')
    if args.model and not (args.model / 'config.json').is_file():
        parser.error('模型目录缺少 config.json，请先完成资源准备。')
    if args.checkpoint and not (args.checkpoint / 'actor').is_dir():
        parser.error('请选择包含 actor/ 的原生检查点，不是 HF 导出目录。')
    if args.action != 'export':
        dataset_root()  # Check resources before creating a run directory.
    # Two experiments share one GPU lease but keep their dependency environments separate.
    import fcntl
    runtime = CHAPTER / 'runtime'
    runtime.mkdir(exist_ok=True)
    with (runtime / 'gpu.lock').open('a') as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('另一个章节训练任务正在使用 GPU，请等待它结束。')
        output.mkdir(parents=True)
        (output / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
        env = {**os.environ, 'HF_HUB_OFFLINE': '1', 'HF_DATASETS_OFFLINE': '1',
               'CUDA_VISIBLE_DEVICES': '0', 'OMP_NUM_THREADS': '4', 'MKL_NUM_THREADS': '4',
               'TOKENIZERS_PARALLELISM': 'false', 'PYTHONUNBUFFERED': '1'}
        if args.action == 'export':
            if kind == 'calculator':
                command = [args.python, '-m', 'verl.model_merger']
                env['PYTHONPATH'] = ''
            else:
                command = [args.python, str(BACKEND / 'reference/verl-agent/scripts/model_merger.py')]
                env['PYTHONPATH'] = str(BACKEND / 'reference/verl-agent')
            command += ['merge', '--backend', 'fsdp', '--local_dir', str(args.checkpoint.resolve() / 'actor'),
                        '--target_dir', str(output / 'model')]
            env['CUDA_VISIBLE_DEVICES'] = ''
        elif kind == 'returns':
            env['CH08_RETURNS_MODEL'] = str(args.model.resolve())
            command = [args.python, str(STUDY / 'returns-v3/run_experiment.py'), '--mode',
                       'train' if args.action == 'train' else 'evaluate', '--output', str(output / 'experiment'),
                       '--split', args.split]
            if args.checkpoint:
                command += ['--checkpoint', str(args.checkpoint.resolve())]
        else:
            config = json.loads((STUDY / 'calculator-historical-recipe.json').read_text(encoding='utf-8'))
            data = dataset_root() / 'calculator-v2'
            if args.action == 'evaluate':
                # The upstream runner reads dev.parquet; use the selected split under that filename.
                data = output / 'evaluation-data'
                data.mkdir()
                source = dataset_root() / 'calculator-v2'
                for src, dst in [('train.parquet', 'train.parquet'), (args.split + '.parquet', 'dev.parquet'),
                                 ('manifest.json', 'manifest.json')]:
                    shutil.copy2(source / src, data / dst)
                config.update({'trainer.val_only': True, 'data.val_batch_size': 512 if args.split == 'test' else 256})
                if args.checkpoint:
                    config.update({'trainer.resume_mode': 'resume_path', 'trainer.resume_from_path': str(args.checkpoint.resolve())})
            config_path = output / 'configuration.json'
            config_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
            env['CH08_STUDY_FILE'] = str(STUDY / 'calculator-historical-early-stop.json')
            command = [args.python, str(BACKEND / 'calc/run.py'), '--profile', 'full', '--data-dir', str(data),
                       '--config-file', str(config_path), '--model-path', str(args.model.resolve()),
                       '--output', str(output / 'experiment'), '--tracking', 'offline', '--workers', '32',
                       '--port', '8185', '--validation-temperature', '0', '--worker-hook',
                       'study_hooks.setup_worker' if args.action == 'train' else 'training_observer.setup_worker', '--run']
        state = {'status': 'running', 'started_at': time.time(), 'command': command}
        child = None
        try:
            with (output / 'run.log').open('w', encoding='utf-8') as log:
                child = subprocess.Popen(command, cwd=BACKEND, env=env, stdout=log,
                                         stderr=subprocess.STDOUT, start_new_session=True)
                state['pid'] = child.pid
                (output / 'state.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
                code = child.wait(timeout=21600 if args.action == 'train' else 7200)
                state.update(status='completed' if code == 0 else 'failed', exit_code=code)
        except BaseException as error:
            state.update(status='interrupted', error=type(error).__name__)
            if child and child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
            raise
        finally:
            state['finished_at'] = time.time()
            (output / 'state.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
        if state['exit_code']:
            raise SystemExit(state['exit_code'])
        print('运行结束，请查看输出目录中的评价与检查点。')


if __name__ == '__main__':
    raise SystemExit('请从实验 8-1 或 8-3 的 run.py 进入。')
