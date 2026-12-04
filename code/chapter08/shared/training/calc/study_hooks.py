"""Development-only selection and early stopping around the pinned trainer."""
import json
import math
import os
from pathlib import Path
import re
import shutil
import time


class Selection:
    def __init__(self, config):
        self.config = config
        self.best = None
        self.best_step = 0
        self.stale = 0
        self.history = []

    def observe(self, step, score):
        if not math.isfinite(score):
            raise ValueError('Nonfinite development score')
        if self.best is None or score > self.best + 1e-9:
            self.best, self.best_step, self.stale = score, step, 0
        elif step > 0:
            self.stale += 1
        stop = step >= self.config['minimum_steps'] and self.stale >= self.config['patience']
        self.history.append({'step': step, 'score': score, 'best_step': self.best_step,
                             'stale_checks': self.stale, 'early_stop': stop, 'time': time.time()})
        return stop


def setup_worker():
    from training_observer import setup_worker as observe
    observe()
    config_path = os.environ.get('CH08_STUDY_FILE')
    if not config_path:
        raise RuntimeError('Missing frozen study configuration')
    settings = json.loads(Path(config_path).read_text())
    from agentlightning.verl.trainer import AgentLightningRayPPOTrainer
    cls = AgentLightningRayPPOTrainer
    if getattr(cls, '_ch08_selection_installed', False):
        return
    original_validate, original_save = cls._validate, cls._save_checkpoint

    def validate(self, *args, **kwargs):
        started = time.time()
        metrics = original_validate(self, *args, **kwargs)
        if int(metrics['val/n_rollouts']) != settings['validation_cases']:
            raise ValueError('Development evaluation incomplete or unexpectedly partitioned')
        if not hasattr(self, '_ch08_selection'):
            self._ch08_selection = Selection(settings)
        stop = self._ch08_selection.observe(int(self.global_steps), float(metrics['val/reward']))
        event = self._ch08_selection.history[-1]
        event.update(started_at=started, finished_at=time.time(), metrics=metrics)
        root = Path(self.config.trainer.default_local_dir)
        root.mkdir(parents=True, exist_ok=True)
        (root/'development-selection.json').write_text(json.dumps({
            'config': settings, 'best_step': self._ch08_selection.best_step,
            'history': self._ch08_selection.history, 'test_used': False}, indent=2))
        if stop and not self.config.trainer.get('val_only', False):
            # Upstream saves this evaluation step, logs it, then exits its loop.
            self.total_training_steps = int(self.global_steps)
            print(f'CH08 early stopping after development step {self.global_steps}', flush=True)
        return metrics

    def save(self, *args, **kwargs):
        original_save(self, *args, **kwargs)
        root = Path(self.config.trainer.default_local_dir).resolve()
        current = root/f'global_step_{self.global_steps}'
        if not (current/'actor/model_world_size_1_rank_0.pt').is_file():
            raise RuntimeError('Checkpoint save did not produce model weights')
        best = self._ch08_selection.best_step
        keep = {int(self.global_steps), int(best)}
        for folder in root.glob('global_step_*'):
            if not re.fullmatch(r'global_step_\d+', folder.name) or folder.is_symlink():
                raise ValueError('Unexpected checkpoint path')
            if int(folder.name.rsplit('_', 1)[1]) in keep:
                continue
            if folder.resolve().parent != root:
                raise ValueError('Checkpoint path escaped this run')
            # Retain the exact file catalogue before retiring unselected weights.
            catalogue = [{'name': str(p.relative_to(folder)), 'bytes': p.stat().st_size}
                         for p in folder.rglob('*') if p.is_file()]
            with (root/'retired-checkpoints.jsonl').open('a') as stream:
                stream.write(json.dumps({'checkpoint': folder.name, 'files': catalogue,
                                         'time': time.time(), 'kept_steps': sorted(keep)})+'\n')
            shutil.rmtree(folder)

    cls._validate, cls._save_checkpoint = validate, save
    cls._ch08_selection_installed = True
