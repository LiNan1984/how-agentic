from pathlib import Path
import argparse
import json
import os
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn
from core import Store, WorkspaceLease
from providers import load_config, media_provider
from studio import Studio

HERE = Path(__file__).resolve().parent


def create_app(workspace, config_path):
    store = Store(workspace)
    config = load_config(config_path)
    studio = Studio(store, config)
    @asynccontextmanager
    async def lifespan(app):
        lease = WorkspaceLease(workspace)
        try:
            # Recover only after acquiring the OS lock, not from a marker alone.
            for p in store.list():
                if p['status'] in ('planning', 'producing'):
                    store.update(p['id'], status='needs_attention', error='本地进程曾中断；继续制作将查询已记录的媒体任务')
            yield
        finally:
            lease.close()
    app = FastAPI(title='片场 / AI 短片工作室', docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.store = store

    @app.middleware('http')
    async def local_only(request, call_next):
        host = request.headers.get('host', '').split(':')[0]
        if host not in ('localhost', '127.0.0.1', 'testserver'):
            return JSONResponse({'detail':'仅供本机访问'}, status_code=403)
        origin = request.headers.get('origin')
        if request.method != 'GET' and origin and urlparse(origin).netloc != request.headers.get('host'):
            return JSONResponse({'detail':'拒绝跨站请求'}, status_code=403)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def value_error(request, exc):
        return JSONResponse({'detail':str(exc)}, status_code=409)

    @app.exception_handler(FileNotFoundError)
    async def missing(request, exc):
        return JSONResponse({'detail':'未找到项目或产物'}, status_code=404)

    class Brief(BaseModel):
        brief: str = Field(min_length=5, max_length=5000)
        mode: str = 'live'

    class Action(BaseModel):
        action: str
        feedback: str = Field(default='', max_length=5000)
        revision: int | None = None

    @app.get('/api/config')
    def public_config():
        return dict(llm_ready=bool(config['llm'].get('model') and os.getenv(config['llm']['key_env'])),
                    media_ready=bool(os.getenv(config['media']['key_env'])),
                    llm_model=config['llm'].get('model'), max_media_requests=config.get('max_media_requests',20),
                    media_provider=config['media'].get('provider', 'fal'),
                    models={k:config['media'][k]['endpoint'] for k in ('reference','image','video')})

    @app.get('/api/projects')
    def projects():
        return store.list()

    @app.post('/api/projects')
    def create(body: Brief):
        return store.create(body.brief, body.mode)

    @app.get('/api/projects/{pid}')
    def project(pid: str):
        p = store.get(pid)
        log = store.folder(pid)/'events.jsonl'
        p['events'] = [json.loads(x) for x in log.read_text(encoding='utf8').splitlines()][-80:] if log.exists() else []
        p['busy'] = pid in store.busy
        p['current_export'] = next((x for x in reversed(p['exports']) if x['revision']==p['revision']), None)
        if p.get('asset_revision') != p['revision']:
            p['assets'] = {}
        p['media_tasks'] = media_provider(config,store,pid).tasks()
        return p

    @app.post('/api/projects/{pid}/reconcile')
    def reconcile(pid: str, body: dict):
        if not isinstance(body.get('receipt'),dict):
            raise ValueError('请粘贴服务商提供的任务回执 JSON')
        return media_provider(config,store,pid).reconcile(body.get('fingerprint',''),body['receipt'],body.get('confirmed_input'))

    @app.post('/api/projects/{pid}/retry-rejected')
    def retry_rejected(pid: str,body:dict):
        return media_provider(config,store,pid).retry_rejected(body.get('fingerprint'))

    @app.post('/api/projects/{pid}/action')
    def action(pid: str, body: Action):
        if body.action == 'approve':
            return store.approve(pid, body.revision)
        if body.action not in ('plan','images','film','pilot'):
            raise ValueError('未知操作')
        p = store.get(pid)
        if body.action != 'plan' and (p['approved'] != p['revision'] or not p['plan']):
            raise ValueError('先确认当前分镜，再开始制作')
        store.claim(pid)
        threading.Thread(target=studio.run, args=(pid,body.action,body.feedback), daemon=True).start()
        return {'accepted':True}

    @app.put('/api/projects/{pid}/plan')
    def edit_plan(pid: str, body: dict):
        with store.lock:
            if pid in store.busy:
                raise ValueError('请等待正在运行的任务')
            if body.get('revision') != store.get(pid)['revision']:
                raise ValueError('版本已变化，请刷新后编辑')
            return store.commit_plan(pid, body.get('plan'))

    @app.get('/files/{pid}/{path:path}')
    def file(pid: str, path: str):
        root = store.folder(pid).resolve()
        target = (root/path).resolve()
        if not target.is_relative_to(root) or target.suffix not in ('.png','.mp4','.srt'):
            raise HTTPException(403)
        return FileResponse(target)

    @app.get('/showcase')
    def showcase():
        return FileResponse(HERE/'web/showcase.html')

    @app.get('/showcase/guide')
    def showcase_guide():
        return FileResponse(HERE/'examples/gudang/README.md', media_type='text/plain; charset=utf-8')

    @app.get('/showcase/media/{filename:path}')
    def showcase_media(filename: str):
        # Publish only these two artifacts, never the evidence or working folder.
        allowed = {'film.mp4': ('gudang-story-v4.mp4', 'video/mp4'),
                   'poster.png': ('reveal-before-v1.png', 'image/png')}
        if filename not in allowed:
            raise HTTPException(404)
        name, media_type = allowed[filename]
        target = HERE/'examples/gudang'/name
        if not target.is_file():
            raise HTTPException(404)
        return FileResponse(target, media_type=media_type)

    app.mount('/', StaticFiles(directory=HERE/'web', html=True), name='web')
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', default=str(HERE/'workspace'))
    parser.add_argument('--config', default=str(HERE/'config.example.json'))
    parser.add_argument('--port', type=int, default=18766)
    args = parser.parse_args()
    uvicorn.run(create_app(args.workspace,args.config), host='127.0.0.1', port=args.port)
