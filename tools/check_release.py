"""Check the reader bundle without starting models, downloading assets or running training."""
from pathlib import Path
from urllib.parse import urlsplit, unquote
import ast
import json
import re
from check_site import check

ROOT=Path(__file__).resolve().parents[1]
SKIP={'upstream','reference','results','teaching','example','examples','assets','data','__pycache__'}
GUIDE_SKIP={'upstream','source','delivery_source'}

def main():
    check()
    errors=[]; python_files=0; files=0; guides=0
    for p in (ROOT/'code').rglob('*'):
        if not p.is_file(): continue
        files+=1
        rel=p.relative_to(ROOT)
        if p.name.startswith('.env') and p.name not in {'.env.example','.env.sample'}:
            errors.append(f'Private config: {rel}')
        try:text=p.read_text(encoding='utf-8')
        except UnicodeDecodeError:continue
        if re.search(r'(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{24,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',text):
            errors.append(f'Possible credential: {rel}')
        if p.suffix=='.py' and not set(rel.parts)&SKIP:
            python_files+=1
            try:ast.parse(text,filename=str(rel))
            except SyntaxError as error: errors.append(f'{rel}:{error.lineno}: {error.msg}')
        if (p.suffix=='.md' and not set(rel.parts)&GUIDE_SKIP
                and 'code/chapter08/shared/training/' not in rel.as_posix()):
            guides+=1
            text=re.sub(r'^```[^\n]*\n.*?^```[^\n]*$','',text,flags=re.M|re.S)
            for link in re.findall(r'!?\[[^\]\n]*\]\(([^)\n]+)\)',text):
                u=urlsplit(link)
                if u.scheme or u.netloc or not u.path:continue
                if not (p.parent/unquote(u.path)).resolve().exists():errors.append(f'Missing link: {rel}: {link}')
    print(json.dumps({'code_files':files,'python_files_checked':python_files,'reader_guides_checked':guides,'errors':errors},ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
