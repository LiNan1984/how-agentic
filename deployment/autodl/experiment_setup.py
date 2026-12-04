"""Prepare one training experiment without a GPU or model API."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import gpu_runtime
# Reuse the command module when prepare.py is the executable, including its configured paths.
setup = sys.modules.get('__main__')
if not hasattr(setup, 'model_jobs'):
    import prepare as setup

EXPERIMENTS = {
    '5-5': ('writer', 'writer', '记忆整理模型'),
    '8-1': ('calculator', 'calculator', '计算器 GRPO'),
    '8-3': ('gigpo', 'returns', '退货 GiGPO'),
    '9-2': ('food', 'food-training', 'SmolVLA 示范学习'),
}
GIB = 1024**3
# Capacity estimates use existing native checkpoints and the current retention rules.
# They are not claims that GPU training has passed on the current image.
TRAINING_STORAGE = {'5-5': (50, 10), '8-1': (100, 64), '8-3': (250, 170), '9-2': (50, 25)}


def run_cpu(name, args, cwd=None):
    target = setup.DATA / 'envs' / name
    env = gpu_runtime.child_env(target, setup.DATA)
    # Preparation must not accidentally allocate a GPU even on a GPU-enabled instance.
    env.update(CUDA_VISIBLE_DEVICES='', HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1',
               OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    subprocess.run([str(target / 'bin/python'), *map(str, args)],
                   cwd=cwd or setup.ROOT / gpu_runtime.catalog()['environments'][name]['cwd'],
                   env=env, check=True)


def prepare_food():
    root = setup.DATA / 'chapter09'
    target = root / 'prepared'
    # Recompute from verified data, but never replace a learner's different split or statistics.
    with tempfile.TemporaryDirectory(prefix='.prepare-', dir=root) as tmp:
        stage = Path(tmp)
        run_cpu('food', ['shared/audit_data.py', '--root', root / 'data', '--output', stage])
        names = ['split.json', 'train-stats.json', 'audit.json', 'initial-scenes.jpg']
        for name in ('split.json', 'train-stats.json'):
            old = target / name
            if old.exists() and json.loads(old.read_text()) != json.loads((stage / name).read_text()):
                raise ValueError(f'{old} 与固定示范重新计算的结果不同。请保留自己的文件，改用新的 HOW_AGENTIC_DATA。')
        target.mkdir(exist_ok=True)
        for name in names:
            if not (target / name).exists():
                (stage / name).replace(target / name)
    run_cpu('food', ['autodl/run.py', '--resources', root,
                     '--output', root / 'results/my-first-run', '--plan'])


def check_inputs(experiment, name):
    if experiment == '9-2':
        prepare_food()
    elif experiment == '5-5':
        run_cpu(name, ['-c', """
import json
from common import load, examples
splits = {s: load(s) for s in ('train', 'dev', 'test')}
ids = {s: {x['id'] for x in rows} for s, rows in splits.items()}
assert all(rows for rows in splits.values()), '训练材料为空'
assert not (ids['train'] & ids['dev'] or ids['train'] & ids['test'] or ids['dev'] & ids['test']), '数据切分重叠'
for split in splits:
    for prompt, target in examples(split):
        assert prompt and isinstance(target['items'], list)
print(json.dumps({'data_checked': {s: len(v) for s, v in splits.items()}}, ensure_ascii=False))
"""])
        run_cpu(name, ['train.py', '--help'])
    else:
        folder = '8-1_calculator_grpo' if experiment == '8-1' else '8-3_returns_gigpo'
        base = 'qwen2.5-1.5b' if experiment == '8-1' else 'qwen3-4b'
        run_cpu(name, ['-c', "import sys;sys.path.insert(0,'shared/training');from resource_data import dataset_root;print('训练材料：',dataset_root())"])
        run_cpu(name, [f'{folder}/run.py', 'train', '--model', setup.DATA / 'models' / base,
                      '--output', setup.DATA / 'results' / experiment / 'my-first-run'])


def prepare(experiment, plan_only=False, reserve_gib=10):
    if not math.isfinite(reserve_gib) or reserve_gib < 1:
        raise ValueError('--reserve-gib 必须至少为 1，且为有限数值。')
    name, model, title = EXPERIMENTS[experiment]
    sys.path.insert(0, str(setup.ROOT / 'code'))
    from model_assets import download_modelscope, require_space, digest
    print('正在校验已有文件并查询缺失材料大小；大模型的首次校验可能需要几分钟。', flush=True)
    runtime = gpu_runtime.storage_plan(name, setup.DATA)
    jobs = list(setup.planned_models(model))
    missing = sum(r['bytes'] for _, rows in jobs for r in rows if not r['valid'])
    reserve = int(reserve_gib * GIB)
    # Environment archive is removed before downloading models. Leave 1 GiB for preparation.
    needed = max(runtime['download_bytes'] + runtime['unpack_bytes'],
                 runtime['unpack_bytes'] + missing + reserve) + GIB
    free = require_space(setup.DATA, 0)
    print(f'实验 {experiment} · {title}\n材料位置：{setup.DATA}\n'
          f'环境待下载：{runtime["download_bytes"] / GIB:.2f} GiB；'
          f'模型与数据待准备：{missing / GIB:.2f} GiB\n'
          f'本次保守空间预算：{needed / GIB:.2f} GiB（含输出预留 {reserve_gib:g} GiB）；'
          f'当前可用：{free / GIB:.2f} GiB。\n'
          '断点文件按重新下载所需空间保守计入。完整训练可能保存多个检查点，需另行关注剩余空间。', flush=True)
    total_gb, training_reserve = TRAINING_STORAGE[experiment]
    print(f'按默认配置训练并保留检查点：建议数据盘总容量 {total_gb} GB，'
          f'相对免费 50GB 需额外 {total_gb - 50} GB（估算）。\n'
          f'完整训练前可检查：how-agentic prepare {experiment} --plan --reserve-gib {training_reserve}', flush=True)
    require_space(setup.DATA, needed)
    if plan_only:
        print('计划检查完成；没有下载大文件、安装环境或启动训练。')
        return
    setup.DATA.mkdir(parents=True, exist_ok=True)
    receipt = setup.DATA / 'prepared' / f'{experiment}.json'
    # An interrupted rerun must not leave a previous success marker looking current.
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps({'experiment': experiment, 'status': 'preparing'}, indent=2), encoding='utf8')
    setup.materials()
    gpu_runtime.install(name, setup.DATA)
    require_space(setup.DATA, missing + reserve + GIB)
    for job, _ in jobs:
        download_modelscope(**job)
    check_inputs(experiment, name)
    require_space(setup.DATA, reserve)
    # Keep one compact preparation receipt, not a collection of diagnostic runs.
    result = {'experiment': experiment, 'status': 'prepared_without_gpu',
              'gpu_execution_verified': False, 'environment': name,
              'environment_sha256': gpu_runtime.catalog()['environments'][name]['sha256'],
              'resources_manifest_sha256': digest(setup.ROOT / 'resources/MANIFEST.json'),
              'materials': [{'repo': job['repo'], 'revision': job.get('revision', 'v2026.12.03'),
                             'path': str(job['output']), 'verified_files': len(job['files'])} for job, _ in jobs],
              'reserved_output_gib': reserve_gib}
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'\n实验 {experiment} 的环境、模型与训练材料已准备好，可以开启 GPU。\n'
          f'有卡后先执行：how-agentic check-gpu {name}\n'
          '本次没有启动训练或调用模型 API；GPU 兼容性及训练运行仍需有卡后检查。', flush=True)
