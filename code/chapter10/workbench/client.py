"""Small local SDK. Uses the same API as the workbench; no provider key here."""
import argparse
import json
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit
import uuid
import base64
from pathlib import Path


class Client:
    def __init__(self, url='http://127.0.0.1:18780'):
        self.url = url.rstrip('/')
        parts = urlsplit(self.url)
        if parts.scheme != 'http' or parts.hostname not in {'127.0.0.1','localhost'} or parts.path or parts.query or parts.fragment or parts.username:
            raise ValueError('此 SDK 连接本机工作台，请使用 http://127.0.0.1:端口')

    def request(self, path, value=None):
        body = json.dumps(value, ensure_ascii=False).encode() if value is not None else None
        request = urllib.request.Request(self.url + path, data=body,
            headers={'Content-Type':'application/json', 'Origin':self.url})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise ValueError(json.load(error).get('error','请求失败')) from None

    def submit(self, title, prompt, kind='general', request_key=None, files=None,budget=None):
        """Retain request_key to retry a lost submission without creating another task."""
        from materials import normalize, MAX_FILE_BYTES
        attachments=[]
        for filename in files or []:
            path=Path(filename)
            if path.stat().st_size>MAX_FILE_BYTES:raise ValueError('单份材料不能超过 2 MB')
            attachments.append({'name':path.name,'data':base64.b64encode(path.read_bytes()).decode()})
        return self.request('/api/tasks', {'title':title,'prompt':prompt,'kind':kind,
            'request_key':request_key or uuid.uuid4().hex,'attachments':normalize(attachments),'budget':budget})

    def task(self, ident):
        return self.request('/api/tasks/' + ident)

    def action(self, ident, action):
        if action not in {'pause','resume','cancel','review'}:raise ValueError('未知操作')
        return self.request(f'/api/tasks/{ident}/{action}', {})

    def wait(self, ident, timeout=600):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            detail = self.task(ident)
            if detail['task']['status'] in {'completed','cancelled','failed','paused','needs_review'}:
                return detail
            time.sleep(1)
        raise TimeoutError('等待超时，任务没有取消；可以用同一任务 ID 继续查看')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description='连接已经启动的工作台')
    parser.add_argument('command',choices=['repair','status'])
    parser.add_argument('--id');parser.add_argument('--url',default='http://127.0.0.1:18780')
    parser.add_argument('--request-key',help='重试同一次提交时沿用此值')
    args=parser.parse_args();client=Client(args.url)
    if args.command=='repair':
        from tasks import REPAIR_BRIEF
        key=args.request_key or uuid.uuid4().hex
        print('提交标识（网络中断时用 --request-key 重试）：'+key,flush=True)
        result=client.submit('修复放映室预约余量',REPAIR_BRIEF,'code_repair',key)
    else:
        if not args.id:parser.error('status 需要 --id')
        result=client.task(args.id)
    print(json.dumps(result,ensure_ascii=False,indent=2))
