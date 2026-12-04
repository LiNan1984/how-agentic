"""Index saved trajectories for question-by-question reading, without inference."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def inspect(folder):
    rows = []
    for path in sorted(Path(folder).glob('*.json')):
        record = json.loads(path.read_text(encoding='utf8'))
        rollout = record['rollout']
        grouped = record['events_by_attempt']
        events = [event for batch in (grouped or {}).values() for event in batch]
        requests = [event['data'] for event in events if event['event_type'] == 'model_request']
        versions = {data.get('model_version') for data in requests}
        versions_complete = bool(requests) and all(type(v) is int and v >= 0 for v in versions)
        version = next(iter(versions)) if versions_complete and len(versions) == 1 else None
        rewards = [event['data'].get('value') for event in events if event['event_type'] == 'reward']
        reward = rewards[-1] if rewards else None
        if type(reward) not in (int, float) or not math.isfinite(reward):
            reward = None
        question = rollout.get('input', {}).get('question')
        identity = hashlib.sha256(question.encode('utf8')).hexdigest() if isinstance(question, str) else None
        requested, observed = set(), set()
        for data in requests:
            for choice in (data.get('response') or {}).get('choices', []):
                for call in (choice.get('message') or {}).get('tool_calls', []) or []:
                    if call.get('id'):
                        requested.add(call['id'])
            for message in (data.get('request') or {}).get('messages', []):
                if message.get('role') == 'tool' and message.get('tool_call_id'):
                    observed.add(message['tool_call_id'])
        rows.append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                     'rollout_id': rollout['rollout_id'], 'is_train': rollout['is_train'],
                     'state': rollout['status']['state'], 'question': question, 'question_sha256': identity,
                     'model_version': version, 'version_unambiguous': version is not None,
                     'model_requests': len(requests), 'reward': reward,
                     'requested_tool_ids': sorted(requested), 'observed_tool_result_ids': sorted(observed),
                     'events_available': grouped is not None})
    pairs = {}
    for row in rows:
        if row['is_train'] or row['question_sha256'] is None or row['model_version'] is None:
            continue
        question = pairs.setdefault(row['question_sha256'], {})
        question.setdefault(str(row['model_version']), []).append(row['file'])
    return {'saved_rollouts': len(rows), 'rows': rows, 'validation_by_question_and_version': pairs,
            'scope': 'Saved hook records only. Missing trajectories, gradients, checkpoint reload and general accuracy are not verified.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.folder)
    if not result['saved_rollouts']:
        parser.error('No saved rollout evidence; do not treat an empty folder as validation')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'saved_rollouts': result['saved_rollouts'],
                      'validation_questions': len(result['validation_by_question_and_version'])}))
