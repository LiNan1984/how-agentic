"""Plot measured training and held-out flow loss from one run's metrics.jsonl."""
import argparse
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read_events(path):
    # A live writer may not have finished the last line. Do not hide malformed
    # completed lines or join the end of one training run onto another one.
    raw = path.read_bytes()
    lines = raw.splitlines(keepends=True)
    events = []
    ignored_last = False
    for number, line in enumerate(lines, 1):
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            if number == len(lines) and not line.endswith(b'\n'):
                ignored_last = True
            else:
                raise
    return events, ignored_last


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    events, ignored_last = read_events(args.run/'metrics.jsonl')
    train = [row for row in events if row['event'] == 'train']
    valid = [row for row in events if row['event'] == 'validation']
    if not train or not valid:
        raise ValueError('The run needs both training and validation observations')
    if any(b['step'] <= a['step'] for a, b in zip(train, train[1:])):
        raise ValueError('Training steps are not increasing; inspect this run before plotting')
    steps = [row['step'] for row in train]
    smoothed = [statistics.median(row['loss'] for row in train[:i+1]
                                 if row['step'] >= point['step']-500)
                for i, point in enumerate(train)]
    last = train[-1]
    recent = [row['step_seconds'] for row in train if row['step'] >= last['step']-500]
    summary = {
        'source': str(args.run/'metrics.jsonl'),
        'last_optimizer_step': last['step'],
        'training_finished': any(row['event'] == 'training_finished' for row in events),
        'last_validation_step': valid[-1]['step'],
        'last_offline_flow_loss': valid[-1]['offline_flow_loss'],
        'validation_observations': valid[-1]['observations'],
        'recent_median_step_seconds': statistics.median(recent),
        'peak_torch_allocated_gib': max(row['peak_allocated_gib'] for row in train),
        'ignored_incomplete_last_log_line': ignored_last,
        'task_success_rate': None,
        'note': 'Flow loss is not task success. Step timing includes logged training steps only; GPU memory is this training process PyTorch allocation.',
    }
    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False,
                         'axes.spines.right': False, 'axes.edgecolor': '#91a096',
                         'text.color': '#25463c', 'axes.labelcolor': '#25463c',
                         'xtick.color': '#65756a', 'ytick.color': '#65756a'})
    fig, ax = plt.subplots(figsize=(10.5, 5.4), layout='constrained')
    ax.plot(steps, [row['loss'] for row in train], color='#bfcfc5', alpha=.5,
            linewidth=.6, label='Training (logged batches)')
    ax.plot(steps, smoothed, color='#356a53', linewidth=1.8, label='Training (500-step median)')
    ax.plot([row['step'] for row in valid], [row['offline_flow_loss'] for row in valid],
            color='#b68038', marker='o', markersize=3, linewidth=1.6,
            label='Validation (fixed observations)')
    ax.set(xlabel='Optimizer step', ylabel='Flow-matching loss (log scale)', yscale='log')
    ax.grid(axis='y', color='#e4e9e3', linewidth=.7)
    ax.legend(frameon=False, loc='upper right')
    fig.suptitle('Learning the action model', x=.07, ha='left', fontsize=16, weight='medium')
    fig.supxlabel('Offline loss measures prediction on demonstration observations, not completed servings.',
                  fontsize=10, color='#65756a')
    fig.savefig(args.output/'learning-curve.png', dpi=240)
    plt.close(fig)
    (args.output/'training-summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
