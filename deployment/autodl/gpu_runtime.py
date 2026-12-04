"""Recover fixed Linux GPU environments from verified ModelScope archives."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import tarfile
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, ProxyHandler, build_opener

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
IMAGE_ARCHIVES = Path('/opt/how-agentic/gpu-archives')


def catalog():
    return json.loads((HERE / 'gpu_runtimes.json').read_text(encoding='utf8'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def fetch(spec, cache, repo, revision):
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / spec['file']
    if target.is_file() and target.stat().st_size == spec['bytes'] and digest(target) == spec['sha256']:
        return target
    part = target.with_suffix(target.suffix + '.part')
    url = f'https://modelscope.cn/api/v1/datasets/{repo}/repo?' + urlencode(
        {'Revision': revision, 'FilePath': spec['file']})
    opener = build_opener(ProxyHandler({}))
    for attempt in range(4):
        offset = part.stat().st_size if part.exists() else 0
        if offset == spec['bytes'] and digest(part) == spec['sha256']:
            part.replace(target)
            return target
        if offset >= spec['bytes']:
            part.unlink(); offset = 0
        request = Request(url, headers={'Range': f'bytes={offset}-'} if offset else {})
        print(f"下载 {spec['file']}：{offset / 1024**3:.2f} / {spec['bytes'] / 1024**3:.2f} GiB", flush=True)
        try:
            with opener.open(request, timeout=120) as source:
                content_range = source.headers.get('Content-Range', '')
                partial = source.status == 206 or bool(content_range)
                append = offset > 0 and partial
                if partial:
                    expected = offset if append else 0
                    if not content_range.startswith(f'bytes {expected}-'):
                        raise ValueError('下载续传位置不符。')
                with part.open('ab' if append else 'wb') as output:
                    shutil.copyfileobj(source, output, 4 * 1024 * 1024)
            if part.stat().st_size == spec['bytes'] and digest(part) == spec['sha256']:
                part.replace(target)
                return target
            # Keep an incomplete file for the next attempt; discard a corrupt full file.
            if part.stat().st_size >= spec['bytes']: part.unlink()
        except OSError:
            if attempt == 3: raise
        time.sleep(2)
    raise ValueError('环境包未通过大小或 SHA-256 校验，请重新运行 install-gpu。')


def extract(archive, destination, spec):
    """Allow the packed interpreter link, but forbid other paths outside staging."""
    root = destination.resolve()
    interpreter = Path(spec['base_python']).resolve()

    def safe(member, target):
        name = PurePosixPath(member.name)
        if name.is_absolute() or '..' in name.parts or member.isdev() or member.isfifo():
            raise ValueError('环境包包含不安全的路径或文件类型。')
        path = root.joinpath(*name.parts)
        # Do not follow a previously extracted symlink out of the destination.
        if not path.parent.resolve().is_relative_to(root):
            raise ValueError('环境包路径越过解压目录。')
        if member.issym() or member.islnk():
            link = Path(member.linkname)
            # Some CUDA wheels install absolute links inside their own environment.
            # Relocate only the prefixes recorded for this hash-verified archive.
            if link.is_absolute():
                for prefix in spec.get('packed_prefixes', []):
                    if link.is_relative_to(prefix):
                        relocated = root / link.relative_to(prefix)
                        member.linkname = (os.path.relpath(relocated, path.parent) if member.issym()
                                           else str(relocated.relative_to(root)))
                        link = Path(member.linkname)
                        break
            resolved = (path.parent / link if member.issym() else root / link).resolve()
            python_link = (len(name.parts) == 2 and name.parts[0] == 'bin'
                           and name.name in ('python', 'python3', 'python3.10', 'python3.12')
                           and resolved == interpreter)
            if not resolved.is_relative_to(root) and not python_link:
                raise ValueError(f'环境包包含外部链接：{member.name}')
        elif not path.resolve().is_relative_to(root):
            raise ValueError('环境包文件不能覆盖外部链接。')
        member.uid = member.gid = 0
        member.uname = member.gname = None
        member.mode &= 0o755
        return member

    with tarfile.open(archive, 'r:gz') as packed:
        packed.extractall(root, filter=safe)


def child_env(target, data):
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    env.pop('PYTHONHOME', None)
    env.update(VIRTUAL_ENV=str(target), PYTHONDONTWRITEBYTECODE='1',
               HF_HOME=str(data / 'cache/huggingface'), HF_HUB_CACHE=str(data / 'cache/huggingface/hub'),
               XDG_CACHE_HOME=str(data / 'cache/xdg'),
               TRITON_CACHE_DIR=str(data / 'cache/triton'),
               TORCHINDUCTOR_CACHE_DIR=str(data / 'cache/torchinductor'),
               TORCH_EXTENSIONS_DIR=str(data / 'cache/torch-extensions'),
               VLLM_CACHE_ROOT=str(data / 'cache/vllm'), CUDA_CACHE_PATH=str(data / 'cache/cuda'),
               OMP_NUM_THREADS='2', TOKENIZERS_PARALLELISM='false')
    env['PATH'] = str(target / 'bin') + ':' + env.get('PATH', '')
    return env


def inspect(target, spec, data, gpu=False):
    py = target / 'bin/python'
    script = '''
import importlib, importlib.metadata as m, json, platform, sys
from pathlib import Path
s=json.loads(sys.argv[1]); assert platform.python_version()==s['python'], platform.python_version()
versions={k:m.version(k) for k in s['versions']}
assert versions==s['versions'], versions
for name in s['imports']:
 module=importlib.import_module(name)
 if getattr(module,'__file__',None):
  assert Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()), (name,module.__file__)
import torch
assert torch.version.cuda==s['cuda'], torch.version.cuda
result={'python':platform.python_version(),'versions':versions,'cuda':torch.version.cuda,
        'gpu_available':torch.cuda.is_available(),'gpu_check':'not_requested'}
if sys.argv[2]=='gpu':
 assert torch.cuda.is_available(), 'CUDA 不可用：请确认已分配显卡，且宿主驱动支持本环境的 CUDA 运行库'
 assert torch.cuda.is_bf16_supported(including_emulation=False), '本章训练需要支持原生 BF16 的 NVIDIA 显卡'
 x=torch.randn(32,32,device='cuda'); y=x@x.T; torch.cuda.synchronize()
 assert torch.isfinite(y).all().item()
 result['gpu_check']='matrix_calculation_passed'; result['device']=torch.cuda.get_device_name(0)
 result['native_bf16']=True
 result['vram_gib']=round(torch.cuda.get_device_properties(0).total_memory/1024**3,1)
print(json.dumps(result,ensure_ascii=False))
'''
    completed = subprocess.run([str(py), '-c', script, json.dumps(spec), 'gpu' if gpu else 'cpu'],
                               env=child_env(target, data), capture_output=True, text=True, timeout=300)
    if completed.returncode:
        raise ValueError('环境检查未通过：\n' + (completed.stdout + completed.stderr)[-3500:])
    print(completed.stdout.strip(), flush=True)
    return json.loads(completed.stdout.strip().splitlines()[-1])


def cleanup_archive(spec, data):
    archive = data / 'downloads/gpu' / spec['file']
    if archive.is_file() and archive.stat().st_size == spec['bytes'] and digest(archive) == spec['sha256']:
        archive.unlink()
        print(f'已清理校验通过的环境压缩包，释放 {spec["bytes"] / 1024**3:.2f} GiB。', flush=True)


def available_archive(spec, data):
    # Image archives stay on the system disk; extraction goes directly to data.
    # Never copy or delete the shared image copy when installing one experiment.
    for archive in (data / 'downloads/gpu' / spec['file'], IMAGE_ARCHIVES / spec['file']):
        if archive.is_file() and archive.stat().st_size == spec['bytes'] and digest(archive) == spec['sha256']:
            return archive
    return None


def storage_plan(name, data):
    spec = catalog()['environments'][name]
    target = data / 'envs' / name
    receipt = target / 'how-agentic-gpu.json'
    ready = receipt.is_file() and json.loads(receipt.read_text())['sha256'] == spec['sha256']
    if target.exists() and not ready:
        raise ValueError(f'{target} 已存在但不是对应版本，请先把自己的环境移到其他目录。')
    cached = ready or available_archive(spec, data) is not None
    return {'installed': ready, 'download_bytes': 0 if ready or cached else spec['bytes'],
            'unpack_bytes': 0 if ready else spec['unpacked_bytes']}


def install(name, data):
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('该恢复包用于本教程的 AutoDL Linux x86_64 镜像。其他系统请按章节指南安装。')
    book = catalog(); spec = book['environments'][name]
    if not Path(spec['base_python']).is_file():
        raise ValueError('缺少镜像中的固定 Python 解释器，请使用配套镜像。')
    target = data / 'envs' / name
    receipt = target / 'how-agentic-gpu.json'
    if receipt.exists() and json.loads(receipt.read_text())['sha256'] == spec['sha256']:
        inspect(target, spec, data)
        cleanup_archive(spec, data)
        print(f'环境已就绪：{target}')
        return
    if target.exists():
        raise ValueError(f'{target} 已存在但不是对应版本，请先把自己的环境移到其他目录。')
    target.parent.mkdir(parents=True, exist_ok=True)
    cache = data / 'downloads/gpu'
    remaining = storage_plan(name, data)['download_bytes']
    needed = remaining + spec['unpacked_bytes'] + 1024**3
    if shutil.disk_usage(target.parent).free < needed:
        raise ValueError(f'数据盘至少需要 {needed / 1024**3:.1f} GiB 可用空间。')
    archive = available_archive(spec, data)
    if archive is None:
        archive = fetch(spec, cache, book['repo'], book['revision'])
    elif archive.parent == IMAGE_ARCHIVES:
        print('使用镜像预置环境包，无需联网下载。', flush=True)
    with tempfile.TemporaryDirectory(prefix=f'.{name}-', dir=target.parent) as temp:
        stage = Path(temp)
        extract(archive, stage, spec)
        # Packed console entry points resolve Python through PATH.
        result = inspect(stage, spec, data)
        (stage / 'how-agentic-gpu.json').write_text(json.dumps(
            {'sha256': spec['sha256'], 'check': result}, ensure_ascii=False, indent=2))
        stage.rename(target)
    inspect(target, spec, data)
    cleanup_archive(spec, data)
    print(f'环境已恢复：{target}\n有卡后执行：how-agentic check-gpu {name}')


def run(name, data, command, gpu_check=False):
    spec = catalog()['environments'][name]
    target = data / 'envs' / name
    receipt = target / 'how-agentic-gpu.json'
    if not receipt.is_file() or json.loads(receipt.read_text())['sha256'] != spec['sha256']:
        raise ValueError(f'请先执行：how-agentic install-gpu {name}')
    if gpu_check:
        inspect(target, spec, data, gpu=True)
        if name == 'gigpo':
            subprocess.run([str(target / 'bin/python'), str(ROOT / 'code/chapter08/shared/training/environment/check_gigpo.py'), '--gpu'],
                           env=child_env(target, data), check=True)
        return
    if command[:1] == ['--']: command = command[1:]
    if command[:1] in (['python'], ['python3']): command = command[1:]
    if not command: raise ValueError('请在 -- 后填写章节指南中的 Python 命令。')
    subprocess.run([str(target / 'bin/python'), *command], cwd=ROOT / spec['cwd'],
                   env=child_env(target, data), check=True)
