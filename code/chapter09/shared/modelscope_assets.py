"""从已核对版本的国内镜像恢复训练材料，保留原始文件校验。"""
from collections import defaultdict
import json
from pathlib import Path
import sys


def jobs(entries, root):
    mapping = json.loads((Path(__file__).parent / 'manifests/modelscope_sources.json').read_text(encoding='utf8'))
    groups = defaultdict(list)
    for entry in entries:
        source = mapping.get(entry['url'])
        if source is None or source['sha256'] != entry['sha256']:
            raise ValueError('这份材料尚未配置匹配版本的国内镜像。')
        groups[(source['repo'], source['kind'], source['revision'])].append((entry, source))
    result = []
    for (repo, kind, revision), items in groups.items():
        result.append(dict(repo=repo, files={e['path']:e['sha256'] for e, s in items}, output=root,
                           revision=revision, repo_type=kind,
                           remote_paths={e['path']:s['file'] for e, s in items},
                           sizes={e['path']:e['bytes'] for e, s in items}))
    return result


def prepare(entries, root):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from model_assets import download_modelscope
    for job in jobs(entries, root):
        download_modelscope(**job)
