"""Export the complete inference inputs of a saved food-serving checkpoint.

The optimizer and demonstration data stay in the training run. The exported
folder is consumed by this chapter's policy_server.py, which resolves the VLM
configuration and tokenizer from the explicitly supplied processor directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


PROCESSOR_FILES = (
    'config.json', 'preprocessor_config.json', 'processor_config.json',
    'tokenizer_config.json', 'tokenizer.json', 'special_tokens_map.json',
    'added_tokens.json', 'chat_template.json', 'merges.txt', 'vocab.json',
    'generation_config.json',
)


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def export(checkpoint, processor, output):
    checkpoint, processor, output = map(Path, (checkpoint, processor, output))
    if output.exists():
        raise ValueError('Use a new output folder; exported policies are not overwritten')
    marker = json.loads((checkpoint/'complete.json').read_text(encoding='utf-8'))
    if marker.get('checkpoint_saved') is not True or not isinstance(marker.get('step'), int):
        raise ValueError('Checkpoint has not finished saving')
    files = {
        'pretrained_model/config.json': checkpoint/'pretrained_model/config.json',
        'pretrained_model/model.safetensors': checkpoint/'pretrained_model/model.safetensors',
        'train-stats.json': checkpoint/'train-stats.json',
        'MODEL_SOURCES.md': Path(__file__).with_name('MODEL_SOURCES.md'),
        'licenses/Apache-2.0.txt': Path(__file__).parent/'licenses/Apache-2.0.txt',
        **{f'processor/{name}': processor/name for name in PROCESSOR_FILES},
    }
    for relative, source in files.items():
        if not source.is_file():
            raise ValueError(f'Missing inference input: {relative}')
    # Record source digests before copying, then verify the destination. A
    # missing normalization file or an interrupted copy must not look usable.
    manifest = {
        'format': 'food-shop-policy-v1',
        'training_step': marker['step'],
        'task': 'Place the burger and fries on the tray.',
        'purpose': 'Inference only; not a resumable training checkpoint',
        'files': {name: {'bytes': source.stat().st_size, 'sha256': digest(source)}
                  for name, source in files.items()},
    }
    output.mkdir(parents=True)
    for relative, source in files.items():
        target = output/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if target.stat().st_size != manifest['files'][relative]['bytes'] or digest(target) != manifest['files'][relative]['sha256']:
            raise RuntimeError(f'Copy verification failed: {relative}; preserve this folder and export again to a new one')
    (output/'bundle.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', required=True, help='Complete checkpoint folder, not pretrained_model')
    parser.add_argument('--processor', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    manifest = export(args.checkpoint, args.processor, args.output)
    print(json.dumps({'output': str(Path(args.output).resolve()),
                      'step': manifest['training_step'], 'verified_files': len(manifest['files']),
                      'bytes': sum(item['bytes'] for item in manifest['files'].values())}))


if __name__ == '__main__':
    main()
