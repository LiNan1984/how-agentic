"""Task-level development selection around native GiGPO; no objective changes."""
import json
import os
from pathlib import Path
import re
import shutil
import time


class EarlyStop(Exception):
    pass


def install():
    from verl.trainer.ppo.ray_trainer import RayPPOTrainer
    from verl.utils.tracking import Tracking
    cls = RayPPOTrainer
    if getattr(cls, '_study_monitor', False):
        return
    config = json.loads(Path(os.environ['CH08_RETURNS_STUDY']).read_text())
    context = {'stop_step': None, 'saved': False, 'best': None, 'best_step': 0,
               'best_successes': -1, 'stale': 0, 'history': []}
    original_validate, original_save, original_fit, original_log = cls._validate, cls._save_checkpoint, cls.fit, Tracking.log

    def validate(self):
        trace = Path(os.environ['RETURNS_TRACE_DIR'])/f"{config['split']}-{os.getpid()}.jsonl"
        offset = trace.stat().st_size if trace.exists() else 0
        metrics = original_validate(self)
        with trace.open() as stream:
            stream.seek(offset)
            events = [json.loads(line) for line in stream]
        completed = [r for r in events if r['event'] == 'step' and r['grade'] is not None]
        if len(completed) != config['validation_cases'] or len({r['case_id'] for r in completed}) != len(completed):
            raise RuntimeError('Incomplete or duplicated development cases')
        good = sum(r['grade']['success'] for r in completed)
        invalid = sum(r['grade']['invalid_attempts'] for r in completed)
        actions = sum(r['grade']['steps'] for r in completed)
        rank = (good, -invalid, -actions)
        step = int(self.global_steps)
        if context['best'] is None or rank > context['best']:
            context.update(best=rank, best_step=step)
        if good > context['best_successes']:
            context.update(best_successes=good, stale=0)
        elif step > 0:
            context['stale'] += 1
        stop = step >= config['minimum_steps'] and context['stale'] >= config['patience']
        row = {'step': step, 'successes': good, 'cases': len(completed),
               'invalid_attempts': invalid, 'actions': actions, 'stale_checks': context['stale'],
               'early_stop': stop, 'time': time.time()}
        context['history'].append(row)
        root = Path(self.config.trainer.default_local_dir)
        root.mkdir(parents=True, exist_ok=True)
        (root/'development-selection.json').write_text(json.dumps({
            'config': config, 'best_step': context['best_step'], 'history': context['history'],
            'test_used': config['split'] == 'test'}, indent=2))
        if stop and not self.config.trainer.get('val_only', False):
            context['stop_step'] = step
        return metrics

    def save(self):
        original_save(self)
        root = Path(self.config.trainer.default_local_dir).resolve()
        current = root/f'global_step_{self.global_steps}'
        if not (current/'actor/model_world_size_1_rank_0.pt').is_file():
            raise RuntimeError('Checkpoint weights missing')
        keep = {int(self.global_steps), context['best_step']}
        for folder in root.glob('global_step_*'):
            if folder.is_symlink() or not re.fullmatch(r'global_step_\d+', folder.name) or folder.resolve().parent != root:
                raise ValueError('Unsafe checkpoint retirement path')
            if int(folder.name.rsplit('_', 1)[1]) in keep:
                continue
            catalogue = [{'name': str(p.relative_to(folder)), 'bytes': p.stat().st_size}
                         for p in folder.rglob('*') if p.is_file()]
            with (root/'retired-checkpoints.jsonl').open('a') as stream:
                stream.write(json.dumps({'checkpoint': folder.name, 'files': catalogue, 'time': time.time()})+'\n')
            shutil.rmtree(folder)
        context['saved'] = context['stop_step'] == int(self.global_steps)

    def log(self, data, step, *args, **kwargs):
        result = original_log(self, data, step, *args, **kwargs)
        trace = Path(os.environ['RETURNS_TRACE_DIR'])
        trace.mkdir(parents=True, exist_ok=True)
        # Keep unrounded driver metrics as well as upstream console output.
        serial = {k: float(v) for k, v in data.items() if isinstance(v, (int, float))}
        with (trace.parent/'training-metrics.jsonl').open('a') as stream:
            stream.write(json.dumps({'step': step, 'time': time.time(), 'values': serial}, allow_nan=False)+'\n')
        if context['saved'] and step == context['stop_step']:
            raise EarlyStop('Development plateau; checkpoint and metrics saved')
        return result

    def fit(self):
        try:
            return original_fit(self)
        except EarlyStop as error:
            print(str(error), flush=True)

    cls._validate, cls._save_checkpoint, cls.fit, Tracking.log = validate, save, fit, log
    cls._study_monitor = True
