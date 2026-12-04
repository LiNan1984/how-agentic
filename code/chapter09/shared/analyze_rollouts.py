"""Locate incomplete placement from measured object motion in a development suite.

These diagnostics supplement the frozen completion test. A rise in height is
not proof of a stable grasp, and single-object placement is not task success.
"""
import argparse
import json
from pathlib import Path


def analyze(folder):
    summary = json.loads((folder / 'summary.json').read_text(encoding='utf-8'))
    results = []
    for episode in summary['episodes']:
        directory = folder / f"seed-{episode['seed']}"
        trace = [json.loads(line) for line in (directory / 'trace.jsonl').read_text().splitlines()]
        objects = []
        for i, name in enumerate(('006_hamburg', '005_french-fries')):
            positions = [row['food_positions_m'][name] for row in trace]
            initial = positions[0]
            displacement = [sum((p[j] - initial[j]) ** 2 for j in range(3)) ** .5 for p in positions]
            grade = episode['grade']
            objects.append({
                'object': name,
                'max_rise_from_first_step_m': max(p[2] for p in positions) - initial[2],
                'max_displacement_from_first_step_m': max(displacement),
                'first_motion_over_1cm_step': next((row['step'] for row, d in zip(trace, displacement) if d > .01), None),
                'final_planar_error_m': grade['planar_errors_m'][i],
                'final_height_error_m': grade['height_errors_m'][i],
                'within_final_placement_tolerances': grade['planar_errors_m'][i] < .08 and grade['height_errors_m'][i] < .05,
            })
        results.append({'seed': episode['seed'], 'task_success': episode['successful'], 'objects': objects})
    return {'split': summary['split'], 'checkpoint': summary['policy']['checkpoint'],
            'successes': summary['successes'], 'completed': summary['completed'],
            'note': 'Object-motion diagnostics; individual placement and height rises are not complete-task success.',
            'episodes': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', type=Path)
    args = parser.parse_args()
    report = analyze(args.suite)
    (args.suite / 'motion-analysis.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
