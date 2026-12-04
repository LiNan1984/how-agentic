"""Download and verify a pinned base model or trained tutorial model."""
import argparse
import hashlib
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', choices=['calculator', 'returns'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--trained', action='store_true', help='Download the selected tutorial model instead of the original base')
    parser.add_argument('--source', choices=('huggingface', 'modelscope'), default='huggingface', help='Download source for base or trained tutorial models')
    args = parser.parse_args()
    manifest = 'trained_models.json' if args.trained else 'training/models.required.json'
    spec = json.loads((Path(__file__).parent/manifest).read_text(encoding='utf8'))[args.model]
    args.output.mkdir(parents=True, exist_ok=True)
    receipt = args.output/'download-source.json'
    if receipt.exists() and json.loads(receipt.read_text(encoding='utf-8')) != spec:
        parser.error('This directory belongs to another model revision; choose a new directory.')
    if not receipt.exists() and any(args.output.iterdir()):
        parser.error('Use an empty directory or resume a download made by this script.')
    receipt.write_text(json.dumps(spec, indent=2), encoding='utf8')
    if args.source == 'modelscope':
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from model_assets import download_modelscope, download_base_modelscope
        if args.trained:
            download_modelscope(spec['repo'], spec['files'], args.output)
        else:
            download_base_modelscope(spec, args.output)
    else:
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=spec['repo'], revision=spec['revision'], local_dir=args.output,
                          allow_patterns=list(spec['files']) if args.trained else None)
    if args.trained:
        for name, expected in spec['files'].items():
            path = (args.output/name).resolve()
            if not path.is_relative_to(args.output.resolve()) or not path.is_file():
                raise RuntimeError(f'Missing or unsafe model file: {name}')
            digest = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(8*1024*1024), b''):
                    digest.update(block)
            if digest.hexdigest() != expected:
                raise RuntimeError(f'Model verification failed: {name}')
    assert (args.output/'config.json').is_file(), 'Download incomplete'
    print(json.dumps({'model': spec, 'directory': str(args.output.resolve())}, indent=2))

if __name__ == '__main__':
    main()
