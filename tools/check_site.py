"""Validate chapter titles, local document links and media before publication."""
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json
import re

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT/'docs'


def check():
    config = json.loads((ROOT/'site.json').read_text(encoding='utf-8'))
    seen, errors = set(), []
    for page in config['pages']:
        language = page['file'].split('/', 1)[0]
        key = (language, page['slug'])
        if key in seen: errors.append(f'Duplicate page: {language}/{page["slug"]}')
        seen.add(key)
        source = ROOT/page['source'] if page.get('source') else DOCS/page['file']
        if not source.is_file():
            errors.append('Missing page: '+page['file'])
            continue
        text = source.read_text(encoding='utf-8')
        if page['slug'].startswith('chapter') and text.splitlines()[0] != '# '+page['title']:
            errors.append('Chapter title differs from navigation: '+page['file'])
        text = re.sub(r'^```[^\n]*\n.*?^```[^\n]*$', '', text, flags=re.M|re.S)
        links = re.findall(r'!?\[[^\]\n]*\]\(([^)\n]+)\)',text)
        links += re.findall(r'(?:href|src|poster)=["\']([^"\']+)["\']',text)
        for link in links:
            u = urlsplit(link)
            if u.hostname in ('localhost','127.0.0.1'):
                errors.append(f'Local server URL: {page["file"]}: {link}')
            if u.scheme or u.netloc or not u.path: continue
            path = (source.parent/unquote(u.path)).resolve()
            if not path.is_relative_to(ROOT) or not path.exists():
                errors.append(f'Missing target: {page["file"]}: {link}')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'Checked {len(seen)} pages: titles and local links OK.')


if __name__ == '__main__':
    check()
