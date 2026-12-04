"""Volcengine Ark: synchronous Seedream images and durable Seedance jobs."""
import json
import os
import re
import time
from urllib.parse import urlparse

import httpx
from core import digest, save_json
from providers import Fal, data_uri, generation_duration

BASE = 'https://ark.cn-beijing.volces.com/api/v3'


class Ark(Fal):
    def __init__(self, config, store, pid):
        super().__init__(config, store, pid)
        self.base = config['media'].get('base_url', BASE).rstrip('/')
        parsed = urlparse(self.base)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
                or parsed.query or parsed.fragment):
            raise ValueError('媒体 base_url 须为 HTTPS 接口根地址，不能包含密钥、查询参数或片段')

    def _headers(self):
        key = os.getenv(self.config['media']['key_env'], '')
        if not key:
            raise ValueError('请先配置 media.key_env 指定的本机环境变量')
        return {'Authorization': 'Bearer ' + key}

    def _task_url(self, task_id):
        if not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,160}', task_id):
            raise ValueError('无效的视频任务编号')
        return self.base + '/contents/generations/tasks/' + task_id

    def reconcile(self, fingerprint, receipt, confirmed_input=False):
        if not isinstance(fingerprint, str) or not re.fullmatch('[a-f0-9]{20}', fingerprint):
            raise ValueError('无效素材编号')
        if confirmed_input is not True:
            raise ValueError('请先确认原任务的模型、提示和首帧与本次请求一致')
        folder = self.store.folder(self.pid)/'assets'
        journal = folder/(fingerprint+'.json')
        task_id = receipt.get('id') or receipt.get('request_id')
        url = self._task_url(task_id)
        with self.store.lock:
            if self.pid in self.store.busy:
                raise ValueError('请等待当前任务结束')
            record = json.loads(journal.read_text(encoding='utf8'))
            if record.get('base_url', BASE) != self.base:
                raise ValueError('请切回提交原任务时的服务地址，再关联任务')
            if record.get('provider') != 'ark' or record.get('kind') != 'video':
                raise ValueError('此入口只关联方舟协议的视频任务；同步图片的未知提交请核对服务记录')
            if record['state'] not in ('unknown', 'submitting'):
                raise ValueError('这项请求已有明确状态，无需关联')
            for path in folder.glob('*.json'):
                other = json.loads(path.read_text(encoding='utf8'))
                if path != journal and other.get('base_url', BASE) == self.base and other.get('request_id') == task_id:
                    raise ValueError('该任务编号已属于另一项素材')
            with httpx.Client(timeout=30) as client:
                response = client.get(url, headers=self._headers())
                if response.status_code != 200:
                    raise ValueError(f'无法确认原任务（HTTP {response.status_code}）')
                body = response.json()
            if body.get('id') != task_id or body.get('model') != record['endpoint']:
                raise ValueError('任务编号或模型与原请求不符')
            if body.get('status') not in ('queued', 'running', 'succeeded', 'failed', 'expired', 'cancelled'):
                raise ValueError('服务未返回可识别的任务状态')
            record.setdefault('reconciliations', []).append(dict(at=time.time(), previous=record['state']))
            record.update(state='queued', request_id=task_id, returned_model=body.get('model'))
            save_json(journal, record)
            self.store.event(self.pid, '你', '已关联原视频任务', request_id=task_id)
        return {'state': 'queued'}

    def generate(self, kind, prompt, reference=None, generation_seconds=None):
        headers = self._headers()
        spec = self.config['media'][kind]
        payload = dict(spec.get('input', {}), model=spec['endpoint'])
        if kind == 'video':
            if generation_seconds is not None:
                payload['duration'] = generation_duration(spec, generation_seconds, generation_seconds)
            content = [{'type': 'text', 'text': prompt}]
            if reference:
                content.append(dict(type='image_url', image_url={'url': data_uri(reference)}, role='first_frame'))
                # Seedance 2.5 first-frame mode only accepts adaptive ratio.
                payload['ratio'] = 'adaptive'
            payload['content'] = content
            submit_url = self.base + '/contents/generations/tasks'
        else:
            payload.update(prompt=prompt, response_format='url', output_format='png')
            if reference:
                payload['image'] = data_uri(reference)
            submit_url = self.base + '/images/generations'
        fingerprint = digest(['ark', self.base, kind, payload])
        folder = self.store.folder(self.pid)/'assets'
        folder.mkdir(exist_ok=True)
        journal = folder/(fingerprint+'.json')
        output = folder/(fingerprint+('.mp4' if kind == 'video' else '.png'))
        with self.store.lock:
            record = json.loads(journal.read_text(encoding='utf8')) if journal.exists() else None
            if record and record['state'] == 'complete' and output.exists():
                self.store.event(self.pid, kind, '复用素材', asset=fingerprint)
                return output
            if record and record['state'] in ('submitting', 'unknown'):
                raise RuntimeError('提交结果待核对，未自动重发；请在制作请求中关联原视频任务，图片请核对服务记录')
            if record and record['state'] in ('rejected', 'failed'):
                raise RuntimeError('媒体请求已被拒绝或失败，请检查制作请求记录')
            if not record or record['state'] == 'retry_ready':
                attempts = sum(json.loads(p.read_text(encoding='utf8')).get('attempts', 1) for p in folder.glob('*.json'))
                if attempts >= self.config.get('max_media_requests', 20):
                    raise ValueError('项目已达到媒体请求次数上限，请先检查已有产物')
                record = record or dict(provider='ark', base_url=self.base,
                                        endpoint=spec['endpoint'], fingerprint=fingerprint,
                                        kind=kind, prompt=prompt, created=time.time(), attempts=0)
                record.update(state='submitting', attempts=record.get('attempts', 0)+1)
                save_json(journal, record)
        with httpx.Client(timeout=180) as client:
            if record['state'] == 'submitting':
                try:
                    response = client.post(submit_url, headers=headers, json=payload)
                    if response.status_code in (400, 401, 403, 404, 422, 429):
                        record.update(state='rejected', http_status=response.status_code)
                        save_json(journal, record)
                        raise RuntimeError(f'媒体服务拒绝请求（HTTP {response.status_code}），请核对模型权限、配置和余额')
                    response.raise_for_status()
                    body = response.json()
                    record['returned_model'] = body.get('model')
                    if kind == 'video':
                        self._task_url(body['id'])
                        record.update(state='queued', request_id=body['id'])
                    else:
                        record.update(state='ready_download', result_url=body['data'][0]['url'], usage=body.get('usage'))
                    save_json(journal, record)
                    self.store.event(self.pid, kind, '媒体服务已返回任务或素材', request_id=record.get('request_id'))
                except Exception:
                    if record['state'] == 'rejected':
                        raise
                    record['state'] = 'unknown'
                    save_json(journal, record)
                    raise RuntimeError('提交未能确认，已保存记录，未自动重发') from None
            if kind == 'video' and record['state'] not in ('ready_download', 'complete'):
                deadline = time.monotonic()+1200
                while time.monotonic() < deadline:
                    response = client.get(self._task_url(record['request_id']), headers=headers)
                    response.raise_for_status()
                    body = response.json()
                    status = body['status']
                    if status == 'succeeded':
                        record.update(state='ready_download', result_url=body['content']['video_url'],
                                      usage=body.get('usage'), remote_status=status,
                                      returned_model=body.get('model', record.get('returned_model')))
                        save_json(journal, record)
                        break
                    if status in ('failed', 'expired', 'cancelled'):
                        record.update(state='failed', remote_status=status,
                                      error_code=(body.get('error') or {}).get('code'))
                        save_json(journal, record)
                        raise RuntimeError('视频任务未完成：'+status+'；失败记录已保留')
                    if status not in ('queued', 'running'):
                        raise RuntimeError('媒体服务返回了尚未支持的任务状态')
                    time.sleep(5)
                else:
                    raise TimeoutError('视频仍在服务端处理，下次继续将查询原任务')
            url = record['result_url']
            if urlparse(url).scheme != 'https':
                raise ValueError('素材必须由 HTTPS 提供')
            # Do not attach Ark credentials to signed asset URLs.
            with client.stream('GET', url, follow_redirects=True) as stream:
                stream.raise_for_status()
                temp = output.with_suffix('.part')
                size = 0
                with temp.open('wb') as f:
                    for chunk in stream.iter_bytes():
                        size += len(chunk)
                        if size > 250_000_000:
                            raise ValueError('单素材超过 250 MB')
                        f.write(chunk)
                os.replace(temp, output)
            record.update(state='complete', output=output.name)
            save_json(journal, record)
        return output
