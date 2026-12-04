"""Verify the bundled training sources and data without loading a model."""
import hashlib
import json
import sys
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    manifest = json.loads((here / 'source-manifest.json').read_text(encoding='utf-8'))
    sys.path.insert(0, str(here.parents[1]))
    from materials import ROOT
    failures = []
    for name, expected in manifest['packaged_files'].items():
        external = manifest.get('external_resources', {}).get(name)
        path = ROOT / external if external else here / 'training' / name
        if not path.is_file():
            failures.append({'path': name, 'reason': 'missing'})
        elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            failures.append({'path': name, 'reason': 'changed'})
    print(json.dumps({'checked': len(manifest['packaged_files']), 'failures': failures,
                      'scope': 'Bundled sources and datasets; model weights and GPU runtime are checked separately.'},
                     ensure_ascii=False, indent=2))
    if failures:
        print('请先按 code/chapter08/MATERIALS.md 准备统一资源包，再重新检查。')
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
