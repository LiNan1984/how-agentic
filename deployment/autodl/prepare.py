"""准备独立环境、下载材料，并使用对应解释器运行实验。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('HOW_AGENTIC_DATA', '/root/autodl-tmp/how-agentic-user'))
ENVS = Path(os.environ.get('HOW_AGENTIC_ENVS', '/opt/how-agentic/envs'))
PYTHONS = '/opt/how-agentic/python'


def profiles():
    return json.loads((HERE / 'environments.json').read_text(encoding='utf8'))


def environment():
    env = os.environ.copy()
    env.update(UV_PYTHON_INSTALL_DIR=PYTHONS, UV_CACHE_DIR=str(DATA / 'cache/uv'),
               UV_LINK_MODE='copy', UV_CONCURRENT_DOWNLOADS='2', UV_CONCURRENT_INSTALLS='1',
               UV_HTTP_TIMEOUT='60', UV_HTTP_RETRIES='2',
               HF_HOME=str(DATA / 'cache/huggingface'),
               HF_HUB_CACHE='/opt/how-agentic/assets/huggingface/hub',
               TIKTOKEN_CACHE_DIR='/opt/how-agentic/assets/tiktoken',
               PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2', TOKENIZERS_PARALLELISM='false')
    env['PATH'] = '/root/miniconda3/bin:/root/.local/bin:' + env.get('PATH', '')
    return env


def call(args, cwd=ROOT, env=None):
    subprocess.run([str(x) for x in args], cwd=cwd, env=env or environment(), check=True)


def python_for(name):
    return ENVS / name / 'bin/python'


def signature(spec):
    # Editing a display title or documentation path does not invalidate dependencies.
    settings = {key: spec[key] for key in ('python', 'requirements', 'imports')}
    value = hashlib.sha256(json.dumps(settings, sort_keys=True).encode())
    for filename in spec['requirements']:
        value.update((ROOT / filename).read_bytes())
    return value.hexdigest()


def install(name):
    spec = profiles()[name]
    if spec.get('gpu'):
        raise ValueError('此入口只准备 CPU/API 环境。GPU 环境按对应章节的锁定脚本准备，不能共用 CPU 环境。')
    uv = shutil.which('uv', path=environment()['PATH'])
    if not uv:
        raise ValueError('未找到 uv；请先安装 uv==0.12.23。')
    py = python_for(name)
    if not py.exists():
        call([uv, 'venv', '--python', spec['python'], py.parent.parent])
    actual = subprocess.check_output([str(py), '-c', 'import platform;print(platform.python_version())'], text=True).strip()
    if actual != spec['python']:
        raise ValueError(f'{name} 的 Python 版本为 {actual}，需要 {spec["python"]}；请使用独立的空环境目录。')
    receipt = py.parent.parent / 'how-agentic-environment.json'
    if receipt.is_file() and json.loads(receipt.read_text())['signature'] == signature(spec):
        call([uv, 'pip', 'check', '--python', py])
        call([py, '-c', ';'.join('import ' + mod for mod in spec['imports'])])
        print(f'{name} 预装环境检查通过，无需下载或重新安装。解释器：{py}', flush=True)
        return
    if spec['requirements']:
        # Keep every version/hash from the chapter lock. Route ordinary packages
        # to the domestic index and only PyTorch packages to its CPU wheel index.
        with tempfile.TemporaryDirectory(prefix='how-agentic-requirements-') as tmp:
            command = [uv, 'pip', 'install', '--python', py, '--torch-backend', 'cpu',
                       '--default-index', 'https://pypi.tuna.tsinghua.edu.cn/simple']
            for index, requirement in enumerate(spec['requirements']):
                source = ROOT / requirement
                lines = []
                for line in source.read_text(encoding='utf8').splitlines():
                    if line.strip().startswith(('--index-url ', '--extra-index-url ')):
                        continue
                    if line.startswith(('-r ', '-c ')):
                        option, filename = line.split(maxsplit=1)
                        line = option + ' ' + str((source.parent / filename).resolve())
                    lines.append(line)
                prepared = Path(tmp) / f'{index}.txt'
                prepared.write_text('\n'.join(lines) + '\n', encoding='utf8')
                command += ['-r', prepared]
            call(command)
    call([uv, 'pip', 'check', '--python', py])
    call([py, '-c', ';'.join('import ' + mod for mod in spec['imports'])])
    receipt.write_text(json.dumps({'profile': name, 'signature': signature(spec), 'python': actual,
                                   'status': 'dependencies_checked_not_case_acceptance'}, indent=2), encoding='utf8')
    print(f'{name} 依赖已检查。解释器：{py}', flush=True)


def materials():
    sys.path.insert(0, str(ROOT / 'code'))
    import materials as resource_module
    from model_assets import digest, download_modelscope, require_space
    try:
        resource_module.verify()
        return
    except (ValueError, FileNotFoundError):
        pass
    name = 'how-agentic-resources-2026.12.03-r2.zip'
    revision = '4557d3ccbb9b040d0106f33f9abb961c8a4b9298'
    expected = '59453abb30f8259b4af6988f49b5298c3097341f0131a0c1711bab39a9a25e13'
    cache = DATA / 'downloads'; cache.mkdir(parents=True, exist_ok=True)
    archive = cache / name
    download_modelscope('jjyaoao/how-agentic-resources', {name: expected}, cache,
                        revision=revision, repo_type='dataset')
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        stage = Path(tmp).resolve()
        with zipfile.ZipFile(archive) as z:
            unpacked = sum(entry.file_size for entry in z.infolist())
            # Staging and installed resources can share a filesystem on Pro instances.
            same_disk = os.stat(cache).st_dev == os.stat(ROOT).st_dev
            require_space(cache, unpacked * (2 if same_disk else 1) + 1024**3)
            if not same_disk:
                require_space(ROOT, unpacked + 1024**3)
            for entry in z.infolist():
                if not (stage / entry.filename).resolve().is_relative_to(stage):
                    raise ValueError('资源包含有无效路径。')
            z.extractall(stage)
        manifest = stage / 'resources/MANIFEST.json'
        if digest(manifest) != resource_module.MANIFEST_SHA256:
            raise ValueError('资源包版本与代码不符。')
        for item in json.loads(manifest.read_text(encoding='utf8'))['files']:
            path = (stage / 'resources' / item['path']).resolve()
            if not path.is_relative_to(stage / 'resources') or digest(path) != item['sha256']:
                raise ValueError('资源文件校验失败。')
        shutil.copytree(stage / 'resources', ROOT / 'resources', dirs_exist_ok=True)
    resource_module.verify()
    archive.unlink()  # This fixed archive has been checked and its installed files verified.


def model_jobs(name):
    sys.path.insert(0, str(ROOT / 'code'))
    target = DATA / 'models'
    jobs = []
    if name == 'food-training':
        sys.path.insert(0, str(ROOT / 'code/chapter09/shared'))
        from modelscope_assets import jobs as food_jobs
        for filename, folder in [('models.json', 'models'), ('data.json', 'data')]:
            entries = json.loads((ROOT / 'code/chapter09/shared/manifests' / filename).read_text(encoding='utf8'))
            jobs.extend(food_jobs(entries, DATA / 'chapter09' / folder))
    elif name in ('calculator', 'returns', 'writer'):
        key = 'returns' if name == 'writer' else name
        bases = json.loads((ROOT / 'code/chapter08/shared/training/models.required.json').read_text(encoding='utf8'))
        base_name = 'qwen2.5-1.5b' if key == 'calculator' else 'qwen3-4b'
        mirrors = json.loads((ROOT / 'code/base_model_mirrors.json').read_text(encoding='utf8'))
        mirror = mirrors[bases[key]['repo']]
        if mirror['source_revision'] != bases[key]['revision']:
            raise ValueError('底模版本与国内镜像清单不一致。')
        jobs.append(dict(repo=bases[key]['repo'], files=mirror['files'], output=target / base_name,
                         revision=mirror['revision']))
        if name == 'writer':
            spec = json.loads((ROOT / 'code/chapter05/5-5_memory_writer/trained_model.json').read_text(encoding='utf8'))
        else:
            spec = json.loads((ROOT / 'code/chapter08/shared/trained_models.json').read_text(encoding='utf8'))[name]
        jobs.append(dict(repo=spec['repo'], files=spec['files'], output=target / name))
    else:
        from urllib.parse import unquote, urlparse
        manifest = json.loads((ROOT / 'code/chapter09/shared/manifests/policy.json').read_text(encoding='utf8'))
        files = {}
        for item in manifest:
            parts = unquote(urlparse(item['url']).path).split('/resolve/', 1)
            if len(parts) != 2 or parts[0] != '/jjyaoao/how-agentic-food-shop-smolvla':
                raise ValueError('装盘策略清单来源异常。')
            files[parts[1].split('/', 1)[1]] = item['sha256']
        jobs.append(dict(repo='jjyaoao/how-agentic-food-shop-smolvla', files=files, output=target / 'food-policy',
                         sizes={item['path']: item['bytes'] for item in manifest}))
    return jobs


def planned_models(name):
    sys.path.insert(0, str(ROOT / 'code'))
    from model_assets import plan_modelscope
    jobs = model_jobs(name)
    for job in jobs:
        rows = plan_modelscope(**job)
        job['sizes'] = {row['path']: row['bytes'] for row in rows}
        yield job, rows


def models(name):
    sys.path.insert(0, str(ROOT / 'code'))
    from model_assets import download_modelscope, require_space
    plan = list(planned_models(name))
    required = sum(row['bytes'] for _, rows in plan for row in rows if not row['valid'])
    require_space(DATA, required + 1024**3)
    for job, _ in plan:
        download_modelscope(**job)
        print(f'材料已校验：{job["output"]}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list')
    setup = sub.add_parser('install'); setup.add_argument('profiles', nargs='+', choices=list(profiles()))
    sub.add_parser('materials')
    model = sub.add_parser('models'); model.add_argument('name', choices=['calculator', 'returns', 'writer', 'food-policy', 'food-training'])
    sub.add_parser('configure')
    ready = sub.add_parser('prepare', help='无卡模式按实验恢复环境、模型与训练材料')
    ready.add_argument('experiment', choices=['5-5', '8-1', '8-3', '9-2'])
    ready.add_argument('--plan', action='store_true', help='只检查现有文件和空间，显示准备计划')
    ready.add_argument('--reserve-gib', type=float, default=10,
                       help='为后续输出预留的空间，默认 10 GiB；不代表完整训练的最大用量')
    for action in ('install-gpu', 'check-gpu', 'run-gpu'):
        gpu = sub.add_parser(action)
        gpu.add_argument('name', choices=['writer', 'calculator', 'gigpo', 'food'])
        if action == 'run-gpu': gpu.add_argument('command', nargs=argparse.REMAINDER)
    run = sub.add_parser('run'); run.add_argument('--api', action='store_true'); run.add_argument('profile', choices=list(profiles()))
    run.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.action == 'list':
        for name, spec in profiles().items():
            print(f'{name:16} {spec["title"]}  Python {spec["python"]}')
    elif args.action == 'install':
        for name in args.profiles: install(name)
    elif args.action == 'materials': materials()
    elif args.action == 'models': models(args.name)
    elif args.action == 'prepare':
        import experiment_setup
        experiment_setup.prepare(args.experiment, args.plan, args.reserve_gib)
    elif args.action in ('install-gpu', 'check-gpu', 'run-gpu'):
        import gpu_runtime
        if args.action == 'install-gpu': gpu_runtime.install(args.name, DATA)
        else: gpu_runtime.run(args.name, DATA, getattr(args, 'command', []), gpu_check=args.action == 'check-gpu')
    elif args.action == 'configure':
        import api_config
        api_config.configure(api_config.DEFAULT, services=True)
    elif args.action == 'run':
        name = args.profile; spec = profiles()[name]; py = python_for(name)
        receipt = py.parent.parent / 'how-agentic-environment.json'
        if not py.is_file() or not receipt.is_file() or json.loads(receipt.read_text())['signature'] != signature(spec):
            raise ValueError(f'请先执行：python deployment/autodl/prepare.py install {name}')
        command = args.command[1:] if args.command[:1] == ['--'] else args.command
        if not command: raise ValueError('请在 -- 后填写实验指南中的 Python 命令。')
        if command[0] in ('python', 'python3'): command = command[1:]
        env = environment()
        if args.api:
            import api_config
            credentials = api_config.child_environment(api_config.read_config(api_config.DEFAULT))
            for key in ('BOOK_BASE_URL', 'BOOK_MODEL', 'BOOK_API_KEY', 'LLM_BASE_URL', 'LLM_MODEL_ID',
                        'LLM_MODEL', 'LLM_API_KEY', 'FILM_LLM_KEY', *api_config.SERVICES):
                if key in credentials: env[key] = credentials[key]
        call([py, *command], cwd=ROOT / spec['cwd'], env=env)


if __name__ == '__main__':
    try: main()
    except (ValueError, OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        print(f'准备未完成：{error}', file=sys.stderr)
        raise SystemExit(1)
