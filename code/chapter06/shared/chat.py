"""Small audited JSON chat client for the two introductory experiments."""
import json
import os
import re
from pathlib import Path
import threading
import time
import urllib.error
import urllib.parse
from transport import complete, settings, ResponseError


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')


def parse_object(content):
    """Accept one JSON object, optionally wrapped in one Markdown fence."""
    text = content.strip()
    fence = re.fullmatch(r'```(?:json)?\s*\n(.*?)\n```', text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1)
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError('Expected a JSON object')
    return value


class Session:
    def __init__(self, output, cap):
        self.output = Path(output)
        self.cap, self.count = cap, 0
        self.lock = threading.Lock()
        self.records = []
        self.base = os.environ.get('LLM_BASE_URL', '').rstrip('/')
        self.model = os.environ.get('LLM_MODEL_ID', '')
        self.key = os.environ.get('LLM_API_KEY', '')
        parsed = urllib.parse.urlsplit(self.base)
        if not all((self.base, self.model, self.key)):
            raise ValueError('Configure LLM_BASE_URL, LLM_MODEL_ID and LLM_API_KEY')
        if parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.username or parsed.password or parsed.query:
            raise ValueError('Use an API base URL without credentials or query parameters')
        self.options = settings()
        self.output.mkdir(parents=True, exist_ok=False)
        save(self.output/'config.json', {'base_url': self.base, 'model': self.model,
             'call_cap': cap, 'max_output_tokens': 1600, 'automatic_retries': 0,
             'transport': self.options})

    def call(self, role, instruction, material, *, as_json=True):
        with self.lock:
            if self.count >= self.cap:
                raise RuntimeError('Call budget exhausted')
            self.count += 1
            number = self.count
        messages = [{'role': 'system', 'content': instruction+('\n只返回一个 JSON 对象。' if as_json else '')},
                    {'role': 'user', 'content': json.dumps(material, ensure_ascii=False)}]
        record = {'call': number, 'role': role, 'messages': messages, 'status': 'started'}
        target = self.output/'calls'/f'{number:02d}.json'
        save(target, record)
        start = time.monotonic()
        try:
            payload = {'model': self.model, 'messages': messages, 'max_tokens': 1600,
                       'stream': self.options['stream']}
            if self.options['stream']:
                payload['stream_options'] = {'include_usage': True}
            if as_json:
                payload['response_format'] = {'type': 'json_object'}
            record['request'] = payload
            save(target, record)
            body = complete(self.base+'/chat/completions', self.key, payload, self.options, record)
            record.update(response=body, usage=body.get('usage'))
            choice = body['choices'][0]
            if choice.get('finish_reason') != 'stop':
                raise ValueError('Incomplete model response')
            content = choice['message']['content']
            if not isinstance(content, str) or not content.strip():
                raise ValueError('Empty model response')
            record['phase'] = 'validating_content'
            result = parse_object(content) if as_json else content
            record['status'] = 'returned'
            record['phase'] = 'completed'
            return result
        except Exception as error:
            # Never persist response bodies from HTTP errors or authentication headers.
            record.update(status='failed', error_type=type(error).__name__,
                          error_code=error.code if isinstance(error, ResponseError) else 'invalid_content'
                          if record.get('phase') == 'validating_content' else 'transport_error')
            if isinstance(error, urllib.error.HTTPError):
                record['http_status'] = error.code
            elif isinstance(error, urllib.error.URLError):
                record['transport_error_type'] = type(error.reason).__name__
            raise RuntimeError(f'{role}: {record["error_code"]} ({record.get("phase")}); see saved call record') from None
        finally:
            record['seconds'] = round(time.monotonic()-start, 3)
            save(target, record)
            with self.lock:
                self.records.append(record)

    def usage(self):
        values = [r.get('usage') or {} for r in self.records]
        return {'requests': self.count,
                'reported_total_tokens': sum(v.get('total_tokens', 0) or 0 for v in values),
                'requests_with_unknown_usage': sum(v.get('total_tokens') is None for v in values)}
