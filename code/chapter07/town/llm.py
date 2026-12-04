"""Chat Completions, real tool messages, one durable record per HTTP attempt."""
import json
import os
from pathlib import Path
import time
import urllib.request
import urllib.parse
import urllib.error


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    temporary.replace(path)


def configuration():
    return {'base_url': os.environ.get('LLM_BASE_URL', '').rstrip('/'),
            'model': os.environ.get('LLM_MODEL_ID', ''),
            'configured': bool(os.environ.get('LLM_API_KEY') and os.environ.get('LLM_BASE_URL') and os.environ.get('LLM_MODEL_ID'))}


class Client:
    def __init__(self, directory, cap=40):
        self.directory = Path(directory)
        self.cap = cap
        self.config = configuration()
        url = urllib.parse.urlsplit(self.config['base_url'])
        if not self.config['configured'] or url.scheme not in ('http', 'https') or not url.netloc or url.username or url.password or url.query or url.fragment:
            raise ValueError('请在启动前配置有效的 LLM_BASE_URL、LLM_MODEL_ID、LLM_API_KEY')
        config_path = self.directory/'service.json'
        frozen = {k: self.config[k] for k in ('base_url', 'model')}
        if config_path.exists() and json.loads(config_path.read_text('utf8')) != frozen:
            raise ValueError('已有旅程的服务和模型已冻结，请另建旅程使用新配置')
        write_json(config_path, frozen)

    def call(self, messages, *, tools=None, json_mode=False):
        existing = sorted((self.directory/'calls').glob('*.json'))
        number = len(existing)+1
        if number > self.cap:
            raise ValueError('本次旅程已达 HTTP 请求上限，已有记录保留；不会自动重置预算')
        payload = {'model': self.config['model'], 'messages': messages, 'max_tokens': 3600,
                   'thinking': {'type': 'disabled'}}
        if tools:
            payload.update(tools=tools, tool_choice='auto', parallel_tool_calls=False)
        if json_mode:
            payload['response_format'] = {'type': 'json_object'}
        record = {'number': number, 'started_at': time.time(), 'status': 'started', 'request': payload}
        target = self.directory/'calls'/f'{number:03d}.json'
        write_json(target, record)
        try:
            req = urllib.request.Request(self.config['base_url']+'/chat/completions',
                  data=json.dumps(payload).encode('utf8'), headers={'Content-Type': 'application/json',
                  'Authorization': 'Bearer '+os.environ['LLM_API_KEY']})
            with urllib.request.urlopen(req, timeout=150) as response:
                result = json.loads(response.read(4*1024*1024))
            record.update(response=result, usage=result.get('usage'), status='returned')
            choice = result['choices'][0]
            if choice.get('finish_reason') not in ('stop', 'tool_calls'):
                raise ValueError('模型响应未完整结束')
            message = choice['message']
            if not message.get('content') and not message.get('tool_calls'):
                raise ValueError('模型返回空消息')
            return message
        except Exception as error:
            record.update(status='failed', error_type=type(error).__name__)
            if isinstance(error, urllib.error.HTTPError):
                record['http_status'] = error.code
            if isinstance(error, urllib.error.URLError):
                record['transport_error_type'] = type(error.reason).__name__
            raise RuntimeError('模型请求未完成：'+record['error_type']+'。日志已保留，可显式继续。') from None
        finally:
            record['finished_at'] = time.time()
            write_json(target, record)

    def object(self, instruction, material):
        response = self.call([{'role': 'system', 'content': instruction+'\n只返回 JSON 对象。'},
                              {'role': 'user', 'content': json.dumps(material, ensure_ascii=False)}], json_mode=True)
        text = response['content'].strip()
        if text.startswith('```') and text.endswith('```'):
            text = text.split('\n', 1)[1].rsplit('```', 1)[0]
        value = json.loads(text)
        if not isinstance(value, dict):
            raise ValueError('候选必须是 JSON 对象')
        return value


def usage(directory):
    records = [json.loads(p.read_text('utf8')) for p in (Path(directory)/'calls').glob('*.json')]
    return {'requests': len(records), 'reported_tokens': sum((r.get('usage') or {}).get('total_tokens', 0) or 0 for r in records),
            'unknown_usage': sum((r.get('usage') or {}).get('total_tokens') is None for r in records)}
