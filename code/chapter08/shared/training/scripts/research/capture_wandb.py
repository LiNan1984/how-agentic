"""Run a pinned training entry and keep numeric W&B history locally as JSONL.

No change to training objectives or upstream source. Original W&B calls still
run; this additional record works with W&B offline mode and needs no account.
"""
import argparse
import datetime as dt
import json
import math
import numbers
import os
from pathlib import Path
import runpy
import sys
import time


def numeric_record(data):
    values, nonfinite = {}, []
    for key, value in data.items():
        if isinstance(value, numbers.Real) and not isinstance(value, bool):
            value = float(value)
            if math.isfinite(value):
                values[str(key)] = value
            else:
                values[str(key)] = None
                nonfinite.append(str(key))
    return values, nonfinite


def install_capture(metrics_dir):
    """Install in the process that logs metrics, including a Ray training worker."""
    metrics_dir = Path(metrics_dir)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    from wandb.sdk.wandb_run import Run
    original = Run.log
    if getattr(original, '_how_agentic_capture', False):
        return original
    started = time.monotonic()

    def recorded_log(self, data, *positional, **kwargs):
        explicit_step = kwargs.get('step', positional[0] if positional else None)
        step = explicit_step if explicit_step is not None else self.step
        result = original(self, data, *positional, **kwargs)
        values, nonfinite = numeric_record(data)
        if values:
            record = {'timestamp_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
                      'elapsed_seconds': time.monotonic()-started, 'pid': os.getpid(),
                      'run_id': self.id, 'logged_step': step, 'values': values,
                      'nonfinite': nonfinite}
            # Each process writes its own file; no shared writer races.
            with (metrics_dir/f'metrics-{os.getpid()}.jsonl').open('a', encoding='utf8') as handle:
                handle.write(json.dumps(record, ensure_ascii=False, allow_nan=False)+'\n')
                handle.flush()
        return result

    recorded_log._how_agentic_capture = True
    Run.log = recorded_log
    return original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=Path, required=True)
    parser.add_argument('--metrics-dir', type=Path, required=True)
    args, target_args = parser.parse_known_args()
    target = args.target.resolve(strict=True)
    from wandb.sdk.wandb_run import Run
    original = install_capture(args.metrics_dir)
    sys.argv = [str(target), *target_args]
    sys.path.insert(0, str(target.parent))
    try:
        runpy.run_path(str(target), run_name='__main__')
    finally:
        Run.log = original


if __name__ == '__main__':
    main()
