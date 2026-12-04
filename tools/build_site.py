"""Build the reader from the single Markdown source in docs/ (standard library only)."""
from pathlib import Path
import html
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
SITE = ROOT / '_site'


def build():
    config = json.loads((ROOT / 'site.json').read_text(encoding='utf-8'))
    from check_site import check
    check()
    SITE.mkdir(exist_ok=True)
    shutil.copytree(DOCS/'assets', SITE/'assets', dirs_exist_ok=True)
    template = (ROOT/'tools/reader.html').read_text(encoding='utf-8')
    for language, settings in config['languages'].items():
        if not settings['published']:
            continue
        shutil.copytree(DOCS/language, SITE/language, dirs_exist_ok=True)
        rows = [p for p in config['pages'] if p['file'].startswith(language+'/')]
        nav, mapping, previous_group = [], {}, None
        for page in rows:
            if page['group'] != previous_group:
                if page['group']:
                    nav.append(f'<h2 class="nav-section">{html.escape(page["group"])}</h2>')
                previous_group = page['group']
            slug, title = page['slug'], html.escape(page['title'])
            nav.append(f'<section class="chapter-group" data-slug="{slug}"><a class="chapter-link" href="#{slug}" data-slug="{slug}"><strong>{title}</strong></a><div class="chapter-outline" data-outline-for="{slug}"></div></section>')
            mapping[slug] = {'title':page['title'], 'file':'./'+page['file'].split('/',1)[1]}
            if page.get('source'):
                source = ROOT/page['source']
                destination = SITE/page['file']
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
                mapping[slug]['source'] = page['source']
        generated = 'window.HOW_AGENTIC_LANGUAGE = '+json.dumps(language)+';\nwindow.HOW_AGENTIC_CHAPTERS = '+json.dumps(mapping,ensure_ascii=False,indent=2)+';\n'
        (SITE/language/'chapters.js').write_text(generated,encoding='utf-8')
        page = template.replace('<!-- CHAPTER_NAV -->','\n'.join(nav))
        page = page.replace('../assets/site/chapters.js', './chapters.js')
        (SITE/language/'index.html').write_text(page,encoding='utf-8')
    (SITE/'.nojekyll').touch()
    (SITE/'index.html').write_text('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>How-Agentic</title><script>location.replace('./zh/'+location.search+location.hash)</script><p><a href="./zh/">进入中文阅读</a></p></html>''',encoding='utf-8')
    print(f'Built {len(config["pages"])} pages into {SITE}')


if __name__ == '__main__':
    build()
