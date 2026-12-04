"""Bounded task attachments; originals belong to the task, never to a host mount."""
import base64
import binascii
import hashlib

MAX_FILES = 10
MAX_FILE_BYTES = 2_000_000
MAX_TOTAL_BYTES = 5_000_000


def normalize(items):
    if not isinstance(items, list) or len(items) > MAX_FILES:
        raise ValueError('最多添加 10 份材料')
    result = []; names = set(); total = 0
    for item in items:
        if not isinstance(item, dict): raise ValueError('无效材料')
        name = item.get('name', '')
        if (not isinstance(name, str) or not name.strip() or len(name) > 120
                or name in {'.', '..'} or any(c in name for c in '/\\:')
                or any(ord(c) < 32 or ord(c) == 127 for c in name)):
            raise ValueError('材料请使用不含路径的文件名，最长 120 字符')
        if name.casefold() in names: raise ValueError('材料文件名不能重复')
        value = item.get('data')
        if not isinstance(value, str) or len(value) > 2_666_668:
            raise ValueError('单份材料不能超过 2 MB')
        try: content = base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error): raise ValueError('材料编码无效') from None
        total += len(content)
        if len(content) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise ValueError('单份材料上限 2 MB，合计上限 5 MB')
        names.add(name.casefold())
        result.append({'name': name, 'data': base64.b64encode(content).decode(),
                       'size': len(content), 'sha256': hashlib.sha256(content).hexdigest()})
    return sorted(result, key=lambda item: item['name'])


def manifest(items):
    return [{k: v for k, v in item.items() if k != 'data'} for item in items]
