"""Fine-tune pretrained SmolVLA on verified RoboTwin food-serving episodes.

Uses LeRobot's dataset reader, model, normalization and checkpoint format.
Validation is offline flow-matching loss, not a robot task-success rate.
"""
import argparse
import json
import math
import random
import time
from pathlib import Path
from training_contract import validate_resume

import numpy as np
import torch
from safetensors.torch import load_file
from torch.utils.data import DataLoader, Sampler, Subset
from lerobot.configs.policies import PreTrainedConfig
from lerobot.configs.types import FeatureType, PolicyFeature
from lerobot.datasets.lerobot_dataset import LeRobotDataset
from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
from lerobot.policies.smolvla.processor_smolvla import make_smolvla_pre_post_processors


class StepBatches(Sampler):
    """Reproducible sampling indexed by optimizer step, including after resume."""
    def __init__(self, size, batch_size, accumulation, start, stop, seed):
        self.size, self.batch_size, self.accumulation = size, batch_size, accumulation
        self.start, self.stop, self.seed = start, stop, seed

    def __iter__(self):
        for step in range(self.start, self.stop):
            rng = np.random.default_rng(self.seed + step)
            for _ in range(self.accumulation):
                yield rng.integers(0, self.size, self.batch_size).tolist()

    def __len__(self):
        return (self.stop-self.start)*self.accumulation


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', required=True)
    p.add_argument('--audit', required=True)
    p.add_argument('--model', required=True)
    p.add_argument('--processor', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--steps', type=int, default=10000)
    p.add_argument('--batch-size', type=int, default=4)
    p.add_argument('--accumulation', type=int, default=4)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--eval-every', type=int, default=500)
    p.add_argument('--save-every', type=int, default=1000)
    p.add_argument('--warmup', type=int, default=500)
    p.add_argument('--resume')
    args = p.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    if (out/'metrics.jsonl').exists() and not args.resume:
        raise RuntimeError('Output already contains a run; use --resume or a new directory')
    torch.set_num_threads(4)
    random.seed(20261128)
    np.random.seed(20261128)
    torch.manual_seed(20261128)
    torch.cuda.manual_seed_all(20261128)
    audit = Path(args.audit)
    splits = json.loads((audit/'split.json').read_text())
    stats = json.loads((audit/'train-stats.json').read_text())
    resume_step = (validate_resume(args.resume,out,vars(args),splits,stats)
                   if args.resume else None)
    dataset_kwargs = dict(repo_id='lerobot/robotwin_unified', root=Path(args.data),
                          revision='1287871839fae2296bc27b88a5457c3e1eba8e1f',
                          delta_timestamps={'action': [i/30 for i in range(50)]},
                          video_backend='torchcodec')
    train = LeRobotDataset(episodes=splits['train'], **dataset_kwargs)
    valid = LeRobotDataset(episodes=splits['validation'], **dataset_kwargs)
    # Resume the saved architecture/settings together with its weights. Loading
    # a different base config here could silently change the resumed policy.
    weight_dir = Path(args.resume)/'pretrained_model' if args.resume else Path(args.model)
    cfg = PreTrainedConfig.from_pretrained(weight_dir)
    cfg.vlm_model_name, cfg.load_vlm_weights = args.processor, False
    cfg.device, cfg.push_to_hub = 'cuda', False
    cfg.input_features = {'observation.state': PolicyFeature(type=FeatureType.STATE, shape=(14,))}
    for camera in ['cam_high', 'cam_left_wrist', 'cam_right_wrist']:
        cfg.input_features[f'observation.images.{camera}'] = PolicyFeature(type=FeatureType.VISUAL, shape=(3,480,640))
    cfg.output_features = {'action': PolicyFeature(type=FeatureType.ACTION, shape=(14,))}
    cfg.n_action_steps = 10
    policy = SmolVLAPolicy(cfg)
    policy.load_state_dict(load_file(str(weight_dir/'model.safetensors')), strict=True)
    policy.to('cuda')
    pre, post = make_smolvla_pre_post_processors(cfg, stats)
    optimizer = torch.optim.AdamW((p for p in policy.parameters() if p.requires_grad),
                                 lr=1e-4, betas=(.9,.95), eps=1e-8, weight_decay=1e-10)
    start = 0
    if args.resume:
        state = torch.load(Path(args.resume)/'training_state.pt', map_location='cpu', weights_only=False)
        if state['step'] != resume_step:
            raise ValueError('Optimizer step disagrees with checkpoint completion marker')
        optimizer.load_state_dict(state['optimizer'])
        start = state['step']
        torch.set_rng_state(state['rng'])
        torch.cuda.set_rng_state_all(state['cuda_rng'])
    sampler = StepBatches(len(train), args.batch_size, args.accumulation, start, args.steps, 20261128)
    loader = DataLoader(train, batch_sampler=sampler, num_workers=args.workers,
                        pin_memory=True, persistent_workers=args.workers>0,
                        # Iterator creation consumes a base seed. Keep it separate
                        # from the policy's saved RNG so resume draws the same noise.
                        generator=torch.Generator().manual_seed(20261128),
                        multiprocessing_context='spawn' if args.workers else None)
    # Five fixed stages per held-out episode, without reading test episodes.
    val_indices = []
    running = 0
    for ep in splits['validation']:
        count = int(valid.meta.episodes[ep]['length'])
        val_indices.extend(running+min(count-1, round((count-1)*fraction))
                           for fraction in (.05, .25, .5, .75, .9))
        running += count
    val_loader = DataLoader(Subset(valid, val_indices), batch_size=args.batch_size, num_workers=0)
    (out/'run-config.json').write_text(json.dumps(vars(args), indent=2))
    (out/'split.json').write_text(json.dumps(splits, indent=2))

    def log(entry):
        entry['unix_time'] = time.time()
        with (out/'metrics.jsonl').open('a') as f:
            f.write(json.dumps(entry)+'\n')
        print(json.dumps(entry), flush=True)

    def prepare(raw):
        batch = pre(raw)
        # LeRobot 0.4.4 SmolVLA expects this key; its dataset emits action_is_pad.
        # Explicitly forward the mask so action chunks cannot learn across episode ends.
        if 'action_is_pad' in raw:
            batch['actions_id_pad'] = raw['action_is_pad'].to('cuda')
        return batch

    @torch.no_grad()
    def evaluate(step):
        policy.eval()
        values = []
        with torch.random.fork_rng(devices=[0]):
            torch.manual_seed(987654)
            torch.cuda.manual_seed_all(987654)
            for raw in val_loader:
                with torch.autocast('cuda', dtype=torch.bfloat16):
                    loss, _ = policy(prepare(raw), reduction='none')
                values.extend(loss.float().cpu().tolist())
        log({'event':'validation', 'step':step, 'offline_flow_loss':float(np.mean(values)),
             'observations':len(values), 'task_success_rate':None})
        policy.train()

    def save(step):
        folder = out/f'checkpoint-{step:06d}'
        folder.mkdir()
        policy.save_pretrained(folder/'pretrained_model')
        pre.save_pretrained(folder/'pretrained_model')
        post.save_pretrained(folder/'pretrained_model')
        torch.save({'step':step, 'optimizer':optimizer.state_dict(),
                    'rng':torch.get_rng_state(), 'cuda_rng':torch.cuda.get_rng_state_all()},
                   folder/'training_state.pt')
        (folder/'train-stats.json').write_text(json.dumps(stats, indent=2))
        (folder/'complete.json').write_text(json.dumps({'step':step, 'checkpoint_saved':True}))
        log({'event':'checkpoint', 'step':step, 'path':str(folder)})

    log({'event':'start', 'step':start, 'train_frames':len(train),
         'train_episodes':len(splits['train']), 'validation_episodes':len(splits['validation']),
         'gpu':torch.cuda.get_device_name(), 'effective_batch_size':args.batch_size*args.accumulation})
    evaluate(start)
    iterator = iter(loader)
    torch.cuda.reset_peak_memory_stats()
    for step in range(start, args.steps):
        t = time.perf_counter()
        ratio = min(1., (step+1)/max(1,args.warmup))
        progress = max(0., (step-args.warmup)/max(1,args.steps-args.warmup))
        lr = ratio*(2.5e-6 + (1e-4-2.5e-6)*.5*(1+math.cos(math.pi*progress)))
        for group in optimizer.param_groups:
            group['lr'] = lr
        optimizer.zero_grad(set_to_none=True)
        losses = []
        for _ in range(args.accumulation):
            batch = prepare(next(iterator))
            with torch.autocast('cuda', dtype=torch.bfloat16):
                loss, _ = policy(batch)
            if not torch.isfinite(loss):
                raise FloatingPointError(f'Non-finite loss at step {step}')
            (loss/args.accumulation).backward()
            losses.append(loss.detach().item())
        grad = torch.nn.utils.clip_grad_norm_(policy.parameters(), 10, error_if_nonfinite=True)
        optimizer.step()
        torch.cuda.synchronize()
        elapsed = time.perf_counter()-t
        if step<start+5 or (step+1)%10==0:
            log({'event':'train', 'step':step+1, 'loss':float(np.mean(losses)), 'lr':lr,
                 'gradient_norm':float(grad), 'step_seconds':elapsed,
                 'peak_allocated_gib':torch.cuda.max_memory_allocated()/1024**3,
                 'peak_reserved_gib':torch.cuda.max_memory_reserved()/1024**3})
        if (step+1)%args.eval_every==0 or step+1==args.steps:
            evaluate(step+1)
        if (step+1)%args.save_every==0 or step+1==args.steps:
            save(step+1)
    log({'event':'training_finished', 'step':args.steps, 'closed_loop_evaluation':'pending'})


if __name__ == '__main__':
    main()
