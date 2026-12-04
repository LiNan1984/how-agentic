"""API adapters. Submitted media requests are journalled before polling."""
from __future__ import annotations
import base64
import json
import os
import re
from pathlib import Path
import time
from urllib.parse import urlparse
import httpx
from core import digest, save_json


def load_config(path):
    config = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if config['media'].get('provider', 'fal') not in ('fal', 'ark'):
        raise ValueError('媒体 provider 仅支持 fal 或 ark')
    if not 1 <= config.get('max_parallel', 2) <= 4:
        raise ValueError('并发上限应为 1—4')
    return config


def generation_duration(spec, target, explicit=None):
    """Choose only service durations explicitly declared in configuration.

    Older configurations retain their one configured duration; no unsupported
    duration is silently sent to a paid service.
    """
    default = spec.get('input', {}).get('duration', 5)
    if isinstance(default, str) and default.isdigit():
        default = int(default)
    allowed = spec.get('supported_seconds', [default])
    if (not isinstance(allowed, list) or not allowed or
            any(isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 15 for n in allowed)):
        raise ValueError('video.supported_seconds 须列出服务支持的整数秒数')
    if explicit is not None:
        if isinstance(explicit, bool) or not isinstance(explicit, int) or explicit not in allowed or explicit < target:
            raise ValueError('生成时长不符合 video.supported_seconds 或短于剪辑时长')
        return explicit
    choices = [n for n in allowed if n >= target]
    if not choices:
        raise ValueError('服务预设无法覆盖镜头时长，请核对 video.supported_seconds 后修改配置')
    return min(choices)


def media_provider(config, store, pid):
    if config['media'].get('provider', 'fal') == 'ark':
        from ark import Ark
        return Ark(config, store, pid)
    return Fal(config, store, pid)


def data_uri(path):
    return 'data:image/png;base64,' + base64.b64encode(Path(path).read_bytes()).decode()


class Chat:
    def __init__(self, config, store, pid):
        self.config, self.store, self.pid = config, store, pid

    def run(self, role, instructions, material, validate=lambda x: None, normalize=lambda x: x):
        cfg = self.config['llm']
        key = os.getenv(cfg['key_env'], '')
        if not key or not cfg.get('model'):
            raise ValueError('请先配置文字模型及其环境变量密钥')
        messages = [dict(role='system', content=instructions + '\n只返回一个 JSON 对象。'),
                    dict(role='user', content=json.dumps(material, ensure_ascii=False))]
        trace = []
        # Independent member context; schema feedback stays with the same member.
        for attempt in range(3):
            self.store.event(self.pid, role, '开始处理', attempt=attempt+1)
            with httpx.Client(timeout=120) as client:
                response = client.post(cfg['base_url'].rstrip('/') + '/chat/completions',
                    headers={'Authorization': 'Bearer ' + key}, json=dict(model=cfg['model'],
                    messages=messages, response_format={'type': 'json_object'}, max_tokens=5000))
            if response.status_code >= 400:
                raise RuntimeError(f'文字模型 HTTP {response.status_code}；检查本机模型配置')
            body = response.json()
            text = body['choices'][0]['message']['content']
            trace.append(dict(attempt=attempt+1, messages=list(messages), response=text,
                              usage=body.get('usage'), model=body.get('model')))
            trace_id = digest([role, material, time.time_ns()])
            save_json(self.store.folder(self.pid) / 'traces' / f'{role}-{trace_id}.json', trace)
            self.store.event(self.pid, role, '收到产物', usage=body.get('usage'), trace=trace_id)
            try:
                result = normalize(json.loads(text))
                validate(result)
                return result
            except (ValueError, KeyError, TypeError) as error:
                messages += [dict(role='assistant', content=text),
                             dict(role='user', content='请修正这项交付问题：' + str(error))]
        raise ValueError(f'{role} 的产物经三次检查仍不符合要求，请查看成员记录')


class Fal:
    def __init__(self, config, store, pid):
        self.config, self.store, self.pid = config, store, pid

    def _url(self, url):
        if not isinstance(url,str):
            raise ValueError('任务地址必须是字符串')
        parsed = urlparse(url)
        if parsed.scheme != 'https' or parsed.netloc != 'queue.fal.run' or parsed.query or parsed.fragment:
            raise ValueError('媒体任务返回了非 fal 队列地址')
        return url

    def tasks(self):
        """A summary without credentials, signed URLs, or image request bodies."""
        items = []
        for path in sorted((self.store.folder(self.pid)/'assets').glob('*.json')):
            record = json.loads(path.read_text(encoding='utf8'))
            items.append({k: record.get(k) for k in
                          ('fingerprint','state','endpoint','kind','prompt','request_id','http_status','attempts')})
        return items

    def reconcile(self, fingerprint, receipt, confirmed_input=False):
        if not isinstance(fingerprint,str) or not re.fullmatch('[a-f0-9]{20}', fingerprint):
            raise ValueError('无效素材编号')
        if confirmed_input is not True:
            raise ValueError('请先确认服务商任务的模型、提示和参考图与本次请求一致')
        journal = self.store.folder(self.pid)/'assets'/(fingerprint+'.json')
        with self.store.lock:
            if self.pid in self.store.busy:
                raise ValueError('项目仍在运行，请等待当前阶段结束')
            record = json.loads(journal.read_text(encoding='utf8'))
            if record['state'] not in ('unknown','submitting'):
                raise ValueError('只有提交结果不明确的任务需要关联')
            rid = receipt.get('request_id')
            if not isinstance(rid,str) or not re.fullmatch('[A-Za-z0-9_-]{1,128}',rid):
                raise ValueError('请提供有效 request_id')
            response_url = self._url(receipt.get('response_url',''))
            status_url = self._url(receipt.get('status_url',''))
            root = '/'.join(record['endpoint'].split('/')[:2])
            expected = f'https://queue.fal.run/{root}/requests/{rid}'
            if response_url != expected or status_url != expected+'/status':
                raise ValueError('任务地址与模型或任务编号不匹配')
            for other in self.tasks():
                if other['fingerprint'] != fingerprint and other['request_id'] == rid:
                    raise ValueError('这个服务任务已经关联到另一项素材')
            key = os.getenv(self.config['media']['key_env'],'')
            if not key:
                raise ValueError('请先配置媒体服务密钥')
            # A read-only check. Never submit a new generation during reconciliation.
            try:
                with httpx.Client(timeout=30) as client:
                    response = client.get(status_url,headers={'Authorization':'Key '+key})
                    response.raise_for_status()
                    status = response.json().get('status')
                if status not in ('IN_QUEUE','IN_PROGRESS','COMPLETED'):
                    raise ValueError('服务任务当前不可继续，请先核对服务商记录')
            except (httpx.HTTPError,KeyError):
                raise ValueError('未能验证原任务，保留原记录；请检查编号、账户或网络') from None
            before = dict(record)
            record.update(state='queued',request_id=rid,response_url=response_url,status_url=status_url,
                          reconciliation=dict(at=time.time(),previous_state=before['state'],input_confirmed=True))
            save_json(journal,record)
            self.store.event(self.pid,'你','关联已有媒体任务',asset=fingerprint,request_id=rid)
            return {'state':'queued','request_id':rid}

    def retry_rejected(self,fingerprint):
        if not isinstance(fingerprint,str) or not re.fullmatch('[a-f0-9]{20}',fingerprint):
            raise ValueError('无效素材编号')
        with self.store.lock:
            if self.pid in self.store.busy:
                raise ValueError('请等待当前任务结束')
            path=self.store.folder(self.pid)/'assets'/(fingerprint+'.json')
            record=json.loads(path.read_text(encoding='utf8'))
            if record['state']!='rejected':
                raise ValueError('只有明确被服务拒绝的请求可以安排重试；未知提交请关联原任务')
            record.setdefault('failures',[]).append(dict(at=time.time(),state='rejected',http_status=record.get('http_status')))
            record.update(state='retry_ready')
            save_json(path,record)
            self.store.event(self.pid,'你','允许重试已拒绝的请求',asset=fingerprint)
            return {'state':'retry_ready'}

    def generate(self, kind, prompt, reference=None, generation_seconds=None):
        cfg = self.config['media']
        key = os.getenv(cfg['key_env'], '')
        if not key:
            raise ValueError('请先配置 FAL_KEY，或接入你选择的媒体服务')
        spec = cfg[kind]
        payload = dict(spec.get('input', {}), prompt=prompt)
        if kind == 'video' and generation_seconds is not None:
            duration = generation_duration(spec, generation_seconds, generation_seconds)
            payload['duration'] = str(duration) if isinstance(payload.get('duration'), str) else duration
        if reference:
            payload[spec.get('reference_field', 'image_url')] = data_uri(reference)
        fingerprint = digest([kind, spec['endpoint'], payload])
        folder = self.store.folder(self.pid) / 'assets'
        folder.mkdir(exist_ok=True)
        journal = folder / (fingerprint + '.json')
        output = folder / (fingerprint + ('.mp4' if kind == 'video' else '.png'))
        with self.store.lock:
            record = json.loads(journal.read_text(encoding='utf8')) if journal.exists() else None
            if record and record.get('state') == 'complete' and output.exists():
                self.store.event(self.pid, kind, '复用素材', asset=fingerprint)
                return output
            if record and record.get('state') in ('submitting', 'unknown'):
                raise RuntimeError('提交结果不明确，请核对服务商记录后恢复任务，避免重复计费')
            if record and record.get('state') in ('rejected','failed'):
                raise RuntimeError('这项媒体请求已被拒绝或失败；请查看制作请求记录并修正配置或提示')
            if not record or record['state']=='retry_ready':
                count = sum(json.loads(p.read_text(encoding='utf8')).get('attempts',1) for p in folder.glob('*.json'))
                if count >= self.config.get('max_media_requests', 20):
                    raise ValueError('项目已达到媒体请求次数上限，请先检查已有产物')
                record = record or dict(endpoint=spec['endpoint'],fingerprint=fingerprint,
                                        kind=kind,prompt=prompt,created=time.time(),attempts=0)
                record.update(state='submitting',attempts=record.get('attempts',1)+1)
                save_json(journal, record)
        with httpx.Client(timeout=90) as client:
            headers = {'Authorization': 'Key ' + key}
            if record['state'] == 'submitting':
                try:
                    response = client.post('https://queue.fal.run/' + spec['endpoint'], headers=headers, json=payload)
                    if response.status_code in (400,401,403,404,422,429):
                        record.update(state='rejected',http_status=response.status_code)
                        save_json(journal,record)
                        raise RuntimeError(f'媒体服务拒绝请求（HTTP {response.status_code}），请核对配置和余额')
                    response.raise_for_status()
                    body = response.json()
                    record.update(state='queued', request_id=body['request_id'],
                                  status_url=self._url(body['status_url']), response_url=self._url(body['response_url']))
                    save_json(journal, record)
                    self.store.event(self.pid, kind, '服务已接单', request_id=body['request_id'])
                except Exception:
                    if record['state']=='rejected':
                        raise
                    record['state'] = 'unknown'
                    save_json(journal, record)
                    raise RuntimeError('提交未能确认；已保存现场，未自动再次提交') from None
            deadline = time.monotonic() + 1200
            while time.monotonic() < deadline:
                response = client.get(self._url(record['status_url']), headers=headers)
                response.raise_for_status()
                status = response.json()['status']
                if status == 'COMPLETED':
                    response = client.get(self._url(record['response_url']), headers=headers)
                    response.raise_for_status()
                    result = response.json()
                    url = result['video']['url'] if kind == 'video' else result['images'][0]['url']
                    # Provider result URLs are downloaded without API credentials.
                    if urlparse(url).scheme != 'https':
                        raise ValueError('素材必须由 HTTPS 提供')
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
                    record.update(state='complete', output=output.name, usage=result.get('usage'))
                    save_json(journal, record)
                    return output
                if status not in ('IN_QUEUE', 'IN_PROGRESS'):
                    if status in ('FAILED','CANCELLED'):
                        record.update(state='failed',remote_status=status)
                        save_json(journal,record)
                    raise RuntimeError('媒体任务状态：' + status)
                time.sleep(5)
        raise TimeoutError('媒体任务仍在服务端处理；再次继续时查询原任务，不重复提交')
