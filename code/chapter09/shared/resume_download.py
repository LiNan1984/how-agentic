"""Resume and verify the pinned task shards and models on Linux or Windows."""
import concurrent.futures
import argparse
from functools import partial
import hashlib
import json
import time
from pathlib import Path
import requests

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4*1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def download(entry, root, proxy=None, verify_only=False):
    root = Path(root).resolve()
    dest = (root / entry['path']).resolve()
    if not dest.is_relative_to(root): raise ValueError('Unsafe manifest path')
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == entry['bytes']:
        if not entry['sha256'] or digest(dest) == entry['sha256']:
            return {'path': entry['path'], 'status': 'verified', 'bytes': entry['bytes']}
    if verify_only: raise RuntimeError(f"Missing or mismatched file: {entry['path']}")
    partial = dest.with_suffix(dest.suffix+'.part')
    for attempt in range(5):
        start = partial.stat().st_size if partial.exists() else 0
        if start >= entry['bytes'] and partial.exists():
            if start == entry['bytes'] and (not entry['sha256'] or digest(partial) == entry['sha256']):
                break
            # A complete corrupt cache must not trap every later invocation.
            # Retain it for inspection and fetch a clean copy into a new .part.
            quarantined = partial.with_name(partial.name+f'.invalid-{time.time_ns()}')
            partial.replace(quarantined)
            print(f'Retained invalid partial: {quarantined.name}', flush=True)
            start = 0
        try:
            with requests.get(entry['url'], headers={'Range': f'bytes={start}-'},
                              proxies={'https':proxy} if proxy else None,
                              timeout=(30,120), stream=True) as response:
                response.raise_for_status()
                if start and (response.status_code != 206 or not response.headers.get('Content-Range','').startswith(f'bytes {start}-')):
                    raise RuntimeError('Server did not honor the resume offset')
                with partial.open('ab' if start else 'wb') as f:
                    for block in response.iter_content(1024*1024):
                        f.write(block)
            if partial.stat().st_size != entry['bytes']:
                raise RuntimeError('Incomplete response')
            break
        except (requests.RequestException, RuntimeError) as exc:
            print(f"retry {attempt+1}: {entry['path']}: {type(exc).__name__}", flush=True)
            if attempt == 4:
                raise
            time.sleep(3)
    if partial.stat().st_size != entry['bytes']:
        raise RuntimeError('Size mismatch')
    if entry['sha256'] and digest(partial) != entry['sha256']:
        raise RuntimeError(f"SHA256 mismatch: {entry['path']}; partial retained")
    partial.replace(dest)
    print(f"verified {entry['path']}", flush=True)
    return {'path': entry['path'], 'status': 'verified', 'bytes': entry['bytes']}

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True)
    parser.add_argument('--manifest',required=True)
    parser.add_argument('--proxy',help='Optional HTTPS proxy URL; otherwise use the normal environment settings')
    parser.add_argument('--verify-only',action='store_true')
    parser.add_argument('--source',choices=('huggingface','modelscope'),default='huggingface',help='ModelScope supports the trained policy, training models and selected demonstrations')
    args=parser.parse_args()
    root=Path(args.root)
    entries = json.loads(Path(args.manifest).read_text(encoding='utf-8-sig'))
    if args.source == 'modelscope':
        if args.proxy:
            parser.error('ModelScope 国内下载使用直连，不与 --proxy 同用。')
        if not args.verify_only:
            from modelscope_assets import prepare
            prepare(entries, root)
        args.verify_only=True
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(partial(download,root=root,proxy=args.proxy,verify_only=args.verify_only), entries))
    (root/'download-result.json').write_text(json.dumps(results, indent=2))
    print(f'Verified all {len(results)} files', flush=True)
