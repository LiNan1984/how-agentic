"""Validate the inputs that give a saved optimizer step its meaning."""
import json
from pathlib import Path


def validate_resume(checkpoint, output, current_config, split, stats):
    checkpoint, output = Path(checkpoint), Path(output)
    required = ['complete.json','training_state.pt','train-stats.json',
                'pretrained_model/model.safetensors','pretrained_model/config.json']
    for name in required:
        if not (checkpoint/name).is_file():
            raise ValueError(f'Checkpoint is incomplete: missing {name}')
    marker = json.loads((checkpoint/'complete.json').read_text())
    if marker.get('checkpoint_saved') is not True or not isinstance(marker.get('step'),int):
        raise ValueError('Invalid checkpoint completion marker')
    origin = checkpoint.parent
    frozen_split = json.loads((origin/'split.json').read_text())
    frozen_stats = json.loads((checkpoint/'train-stats.json').read_text())
    if frozen_split != split:
        raise ValueError('Data split changed; resume requires the original split')
    if frozen_stats != stats:
        raise ValueError('Normalization changed; resume requires the original training statistics')
    previous = json.loads((origin/'run-config.json').read_text())
    for key in ['steps','batch_size','accumulation','warmup','eval_every','save_every']:
        if current_config[key] != previous[key]:
            raise ValueError(f'Training parameter changed: {key}; start a separately named run instead')
    if marker['step']>=current_config['steps']:
        raise ValueError('This checkpoint already reached the requested training limit')
    log = output/'metrics.jsonl'
    if log.exists():
        recorded = [json.loads(row).get('step',0) for row in log.read_text().splitlines() if row.strip()]
        if recorded and max(recorded)>marker['step']:
            raise ValueError('Output contains later steps; resume into a new output directory')
    return marker['step']
