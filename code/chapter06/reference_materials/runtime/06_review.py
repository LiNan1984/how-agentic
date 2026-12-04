"""确定性状态实验：审阅版本、局部返工与再次检查，无模型调用。"""
import hashlib
import json


def version(pages):
    return hashlib.sha256(json.dumps(pages, sort_keys=True).encode()).hexdigest()


def review(pages):
    return {'version': version(pages),
            'issues': [key for key, value in pages.items() if len(value) > 12]}


def merge(pages, report, replacements):
    if report['version'] != version(pages):
        raise ValueError('stale_review')
    if set(replacements) != set(report['issues']):
        raise ValueError('repair_only_reported_pages')
    return {key: replacements.get(key, value) for key, value in pages.items()}


def run():
    pages = {'p1': '产品简介', 'p2': '这一页文字过长，需要缩短之后再交付'}
    first = review(pages)
    revised = merge(pages, first, {'p2': '整理资料并保留来源'})
    final = review(revised)
    assert revised['p1'] == pages['p1'] and final['issues'] == []
    assert first['version'] != final['version']
    return {'before': pages, 'review': first, 'after': revised, 'recheck': final}


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
