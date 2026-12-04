"""Preview or run the original food-shop trainer using portable paths."""
import argparse
import shlex
import subprocess
import sys
from pathlib import Path

CHAPTER = Path(__file__).resolve().parents[1]


def command(args):
    resource = args.resources.resolve()
    cmd = [sys.executable, str(CHAPTER / '9-2_policy_learning/run.py'),
           '--data', str(resource / 'data'), '--audit', str(resource / 'prepared'),
           '--model', str(resource / 'models/smolvla_base'),
           '--processor', str(resource / 'models/smolvlm_processor'),
           '--output', str(args.output.resolve())]
    for name in ('steps', 'batch_size', 'accumulation', 'workers', 'warmup', 'eval_every', 'save_every'):
        cmd.extend(['--' + name.replace('_', '-'), str(getattr(args, name))])
    if args.resume:
        cmd.extend(['--resume', str(args.resume.resolve())])
    return cmd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resources', type=Path, default=CHAPTER / 'runtime')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--steps', type=int, default=20000)
    parser.add_argument('--batch-size', type=int, default=16)
    parser.add_argument('--accumulation', type=int, default=2)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--warmup', type=int, default=500)
    parser.add_argument('--eval-every', type=int, default=500)
    parser.add_argument('--save-every', type=int, default=2000)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plan', action='store_true', help='Print command without loading data or a GPU (default)')
    mode.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if min(args.steps, args.batch_size, args.accumulation, args.eval_every, args.save_every) < 1 or min(args.workers, args.warmup) < 0:
        parser.error('Steps, batches and intervals must be positive; workers/warmup must be nonnegative')
    cmd = command(args)
    print(shlex.join(cmd), flush=True)
    if not args.run:
        return
    if sys.platform != 'linux' or sys.version_info[:2] != (3, 10):
        parser.error('Run training under Linux with the dedicated Python 3.10 environment')
    required = ['prepared/split.json', 'prepared/train-stats.json',
                'models/smolvla_base/config.json', 'models/smolvla_base/model.safetensors',
                'models/smolvlm_processor/config.json', 'data/meta/info.json']
    missing = [p for p in required if not (args.resources / p).is_file()]
    if missing:
        parser.error('Prepare resources first: ' + ', '.join(missing))
    # The original trainer owns checkpoint/resume validation and all optimization.
    subprocess.run(cmd, cwd=CHAPTER, check=True)


if __name__ == '__main__':
    main()
