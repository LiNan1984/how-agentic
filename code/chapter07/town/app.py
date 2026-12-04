"""Run with Python 3.12+: python app.py. No third-party runtime dependencies."""
import argparse
import io
import json
import mimetypes
import os
from pathlib import Path
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, urlsplit

from engine import Journey, new_journey
from llm import configuration, write_json

HERE = Path(__file__).resolve().parent


class App:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        pointer = self.root/'active.json'
        self.journey = Journey(self.root/json.loads(pointer.read_text('utf8'))['id']) if pointer.exists() else new_journey(self.root)
        self.lock = threading.Lock()
        self.busy = False
        self.persist_pointer()

    def persist_pointer(self):
        write_json(self.root/'active.json', {'id': self.journey.path.name})

    def snapshot(self):
        # Read atomically persisted state while the worker is advancing.
        current = Journey(self.journey.path).snapshot()
        return {**current, 'busy': self.busy, 'service': configuration(), 'sessions':
                [p.parent.name for p in sorted(self.root.glob('*/state.json'), reverse=True)]}

    def advance(self, choice):
        if not self.lock.acquire(blocking=False):
            raise ValueError('这一幕正在进行，请等它完成')
        if not configuration()['configured']:
            self.lock.release()
            raise ValueError('模型尚未连接。按首次体验指南设置环境变量，再启动程序。')
        self.busy = True
        def work():
            try:
                self.journey.advance(choice)
            except Exception:
                pass  # The engine persists an actionable error without credentials.
            finally:
                self.busy = False
                self.lock.release()
        threading.Thread(target=work, daemon=True).start()


def serve(root, port):
    app = App(root)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, body, status=200, content_type='application/json; charset=utf-8'):
            data = json.dumps(body, ensure_ascii=False).encode('utf8') if isinstance(body, (dict, list)) else body
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            route = urlparse(self.path).path
            if route == '/api/state':
                self.send(app.snapshot())
            elif route == '/api/export':
                if app.busy:
                    self.send({'error': '请在本幕完成后导出'}, 409); return
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
                    for p in app.journey.path.rglob('*'):
                        if p.is_file() and p.suffix in ('.json', '.md', '.py'):
                            archive.writestr(str(p.relative_to(app.journey.path)), p.read_bytes())
                self.send(buffer.getvalue(), content_type='application/zip')
            elif route.startswith('/api/artifact/'):
                relative = route.removeprefix('/api/artifact/')
                base = (app.journey.path/'artifacts').resolve()
                file = (base/relative).resolve()
                if not file.is_relative_to(base) or not file.is_file() or file.suffix not in ('.json', '.py', '.md'):
                    self.send({'error': '没有这份文件'}, 404); return
                self.send({'text': file.read_text('utf8')})
            else:
                base = (HERE/'static').resolve()
                file = (base/('index.html' if route == '/' else route.lstrip('/'))).resolve()
                if not file.is_relative_to(base) or not file.is_file():
                    self.send({'error': '页面不存在'}, 404); return
                mime = mimetypes.guess_type(str(file))[0] or 'application/octet-stream'
                self.send(file.read_bytes(), content_type=mime+'; charset=utf-8')

        def do_POST(self):
            try:
                # Reject cross-origin browser POSTs; local credentials stay on server.
                origin = self.headers.get('Origin')
                if origin and origin not in (f'http://127.0.0.1:{port}', f'http://localhost:{port}'):
                    self.send({'error': '请求来源不符'}, 403); return
                if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                    self.send({'error': '需要 JSON 请求'}, 415); return
                size = int(self.headers.get('Content-Length', 0))
                if not 0 <= size <= 4096:
                    raise ValueError('请求过大')
                data = json.loads(self.rfile.read(size) or b'{}')
                if not isinstance(data, dict):
                    raise ValueError('请求必须是 JSON 对象')
                route = urlparse(self.path).path
                if route == '/api/advance':
                    app.advance(data.get('choice'))
                    self.send({'started': True}, 202); return
                if app.busy:
                    self.send({'error': '这一幕正在进行，请等它完成'}, 409); return
                with app.lock:
                    if route == '/api/config':
                        base = str(data.get('base_url', '')).strip().rstrip('/')
                        model = str(data.get('model', '')).strip()
                        key = str(data.get('key', '')).strip()
                        url = urlsplit(base)
                        if url.scheme not in ('http', 'https') or not url.netloc or url.username or url.password or url.query or url.fragment or not model or not key:
                            raise ValueError('请填写不含密钥的接口地址、模型 ID 与 API Key')
                        if (app.journey.path/'service.json').exists():
                            frozen = json.loads((app.journey.path/'service.json').read_text('utf8'))
                            if frozen != {'base_url': base, 'model': model}:
                                raise ValueError('当前旅程已冻结服务，请先新建旅程再更换服务或模型')
                        os.environ.update(LLM_BASE_URL=base, LLM_MODEL_ID=model, LLM_API_KEY=key)
                        app.journey.client = None
                    elif route == '/api/new':
                        app.journey = new_journey(app.root)
                        app.persist_pointer()
                    elif route == '/api/select':
                        target = (app.root/str(data.get('id', ''))).resolve()
                        if target.parent != app.root or not (target/'state.json').exists():
                            raise ValueError('旅程不存在')
                        app.journey = Journey(target)
                        app.persist_pointer()
                    elif route == '/api/version':
                        app.journey.switch_version(data.get('version'))
                    else:
                        self.send({'error': '未知操作'}, 404); return
                self.send(app.snapshot())
            except (ValueError, TypeError) as error:
                self.send({'error': str(error)}, 400)
    print(f'灯火小镇 http://127.0.0.1:{port}/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='灯火小镇：从任务经历到可复用做法')
    parser.add_argument('--port', type=int, default=18770)
    parser.add_argument('--data', type=Path, default=HERE/'runs')
    parser.add_argument('--run', action='store_true', help='以真实 API 完整运行一条新旅程')
    parser.add_argument('--choice', choices=['quiet', 'story'], default='quiet')
    args = parser.parse_args()
    if args.run:
        journey = new_journey(args.data)
        print('Run:', journey.path, flush=True)
        for _ in range(4):
            journey.advance(args.choice if journey.state['stage'] == 'choice' else None)
            print(json.dumps({'stage': journey.state['stage'], 'usage': journey.snapshot()['usage']}, ensure_ascii=False), flush=True)
    else:
        serve(args.data, args.port)
