"""Small explicit member context; HTTP transport stays in shared/chat.py."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'shared'))
from chat import Session, save


class Member:
    def __init__(self, name, instruction, session):
        self.name, self.instruction, self.session = name, instruction, session
        self.history = []

    def ask(self, task):
        # Only this member's earlier turns and the explicitly delivered task.
        material = {'history': deepcopy(self.history), 'task': deepcopy(task)}
        result = self.session.call(self.name, self.instruction, material, as_json=False)
        self.history.append({'task': deepcopy(task), 'reply': deepcopy(result)})
        return result


def main(run, source, title, cap):
    source = Path(source)
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument('--run', action='store_true', help='Call your configured text API')
    parser.add_argument('--case', type=Path, default=source.parent / 'case.json')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    case = json.loads(args.case.read_text(encoding='utf-8-sig'))
    if not args.run:
        print(json.dumps({'title': title, 'input': case, 'request_cap': cap,
                          'next': 'Add --run to obtain real model output.'}, ensure_ascii=False, indent=2))
        return
    output = args.output or source.parent / 'runs' / (source.stem + '_' + uuid4().hex[:8])
    session = Session(output, cap)
    save(output / 'case.json', case)
    try:
        result = run(case, session)
        save(output / 'result.json', result)
        sections = []
        for label, value in result.items():
            content = value if isinstance(value, str) else '```json\n' + json.dumps(value, ensure_ascii=False, indent=2) + '\n```'
            sections.append('## ' + label + '\n\n' + content)
        (output / 'OUTPUT.md').write_text('# ' + title + '\n\n' + '\n\n'.join(sections) + '\n', encoding='utf8')
    except Exception as error:
        save(output / 'summary.json', {'status': 'failed', 'error_type': type(error).__name__, **session.usage()})
        raise SystemExit('Stopped; input and partial call records retained in ' + str(output)) from None
    save(output / 'summary.json', {'status': 'completed', **session.usage(),
         'scope': 'Pattern execution, not independent quality approval or collaboration benefit.'})
    print(json.dumps({'output': str(output), 'result': result, **session.usage()}, ensure_ascii=False, indent=2))
