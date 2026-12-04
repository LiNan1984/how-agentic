"""Inventory a clean source release without copying private/runtime material.

Only reports filenames/line numbers for possible credentials, never values.
No files are deleted or published by this command.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

SKIP_DIRS={'.git','.cache','__pycache__','node_modules','runs','.runtime','checkpoints',
           'outputs','private','sessions','.pytest_cache','.mypy_cache'}
RUNTIME_PATHS={'code/chapter09/runtime'}
PRIVATE_SUFFIX={'.sqlite','.sqlite3','.db','.pem','.key','.pfx','.p12'}
LARGE_SUFFIX={'.safetensors','.pt','.pth','.ckpt','.bin','.onnx','.hdf5','.h5','.zip','.tar','.gz','.whl'}
SECRET=re.compile(r'(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{24,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----')

def inventory(book):
    included=[]; excluded=[]; resources=[]; findings=[]
    profiles=json.loads((book/'deployment/autodl/profiles.json').read_text(encoding='utf-8'))
    omitted={path for profile in profiles['profiles'] for path in profile.get('source_excludes',[])}
    for prefix in ['code','deployment/autodl']:
        for root,dirs,files in os.walk(book/prefix,followlinks=False):
            root=Path(root)
            kept=[]
            for name in dirs:
                p=root/name
                if p.relative_to(book).as_posix() in omitted:
                    excluded.append({'path':p.relative_to(book).as_posix(),'reason':'outside_current_learning_path'})
                    continue
                if p.relative_to(book).as_posix() in RUNTIME_PATHS or name in SKIP_DIRS or name.startswith(('.venv','venv')) or p.is_symlink():
                    excluded.append({'path':p.relative_to(book).as_posix(),'reason':'runtime_or_environment_directory'})
                else: kept.append(name)
            dirs[:]=kept
            for name in files:
                p=root/name; rel=p.relative_to(book).as_posix(); size=p.stat().st_size
                if rel in omitted:
                    excluded.append({'path':rel,'reason':'outside_current_learning_path'}); continue
                if p.is_symlink() or p.suffix in PRIVATE_SUFFIX or name.startswith('.env') and name not in {'.env.example','.env.sample'}:
                    excluded.append({'path':rel,'reason':'private_or_external_link'}); continue
                if size>20_000_000 or p.suffix in LARGE_SUFFIX:
                    resources.append({'path':rel,'bytes':size,'reason':'separate_resource_or_binary_review'}); continue
                content=p.read_bytes()
                try:
                    txt=content.decode('utf-8')
                    for match in SECRET.finditer(txt):
                        findings.append({'path':rel,'line':txt[:match.start()].count('\n')+1,'kind':'possible_credential'})
                except UnicodeDecodeError: pass
                included.append({'path':rel,'bytes':size,'sha256':hashlib.sha256(content).hexdigest()})
    return {'kind':'source_inventory_not_a_published_bundle','included_files':included,'excluded':excluded,
            'separate_resources':resources,'possible_credentials':findings,'publish_ready':False,
            'pending':['review binary resources and private-data exclusions','verify all required references after staging',
                       'install and accept each chapter on a clean instance','provide resource archive checksums and download locations']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--book',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args(); result=inventory(a.book.resolve()); a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'source_files':len(result['included_files']),'excluded_paths':len(result['excluded']),
                      'separate_resources':len(result['separate_resources']),'possible_credential_count':len(result['possible_credentials'])},ensure_ascii=False))
