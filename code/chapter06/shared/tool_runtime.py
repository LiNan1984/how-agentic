"""Small native-tool agent loop. Standard library only; offline is a scripted stub."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import copy
import json
import os
import threading
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit

NOTES = {
    'empty': '导出接口约定：空输入必须返回 []，不能返回 null。',
    'sort': '排序模式按 score 升序，分数相同的记录保留原始顺序。',
    'api': '接口升级希望使用 record_id；过渡期允许同时返回 id 和 record_id。',
    'caller': '现有调用方只读取 id；本次发布不能修改调用方。',
    'account': '账户 A 的导出权限未开启，必须由管理员审批；客服不能直接授权。',
    'request': '申请 R 的项目、负责人和用途已齐全，预算为 80。',
    'policy': '申请预算不超过 100 且材料齐全时可以登记；登记只写入本例的内存台账。',
}


def tool(name, description, properties, required=None):
    return {'type': 'function', 'function': {'name': name, 'description': description,
        'parameters': {'type': 'object', 'properties': properties,
                       'required': list(properties) if required is None else required,
                       'additionalProperties': False}}}


TEXT = {'type': 'string'}
STRINGS = {'type': 'array', 'items': TEXT}
READ = tool('read_note', '读取一个材料并获得来源编号。可用编号见任务。', {'source': TEXT})
FINISH = tool('finish', '提交结论与已读取或已交接的来源编号，结束本轮。',
              {'answer': TEXT, 'evidence': STRINGS})


class Trace:
    def __init__(self):
        self.events = []
        self.lock = threading.Lock()

    def add(self, kind, **fields):
        with self.lock:
            self.events.append({'seq': len(self.events) + 1, 'kind': kind, **fields})


class Backend:
    def __init__(self, live=False, max_calls=48, max_output_tokens=1000):
        self.live = live
        self.calls = []
        self.lock = threading.Lock()
        self.max_calls = max_calls
        self.max_output_tokens = max_output_tokens
        self.issued = 0
        self.agents = {}
        if live:
            if not all(os.getenv(k, '').strip() for k in ['LLM_BASE_URL', 'LLM_MODEL_ID', 'LLM_API_KEY']):
                raise ValueError('Set LLM_BASE_URL, LLM_MODEL_ID and LLM_API_KEY in the environment')
            self.base = os.environ['LLM_BASE_URL'].rstrip('/')
            self.model = os.environ['LLM_MODEL_ID']
            self.key = os.environ['LLM_API_KEY']
            self.timeout = float(os.getenv('LLM_TIMEOUT_SECONDS', '60'))
            if not 1 <= self.timeout <= 300:
                raise ValueError('LLM_TIMEOUT_SECONDS must be between 1 and 300')
            u = urlsplit(self.base)
            if u.username or u.password or u.query or u.fragment:
                raise ValueError('Base URL cannot contain credentials or query')
            if u.scheme != 'https' and not (u.scheme == 'http' and u.hostname in {'127.0.0.1', 'localhost'}):
                raise ValueError('Use HTTPS or a local test server')

    def reply(self, actor, messages, tools):
        with self.lock:
            if self.issued >= self.max_calls:
                raise RuntimeError('global_model_call_budget_exhausted')
            self.issued += 1
            call_id = self.issued
        payload = {'model': self.model, 'messages': copy.deepcopy(messages),
                   'tools': tools, 'tool_choice': 'auto', 'max_tokens': self.max_output_tokens,
                   'temperature': 0, 'stream': False}
        req = urllib.request.Request(self.base + '/chat/completions',
            data=json.dumps(payload).encode(), headers={
                'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.key})
        start = time.perf_counter()
        record = {'id': call_id, 'actor': actor, 'request': payload}
        try:
            # Never forward a credential to a redirect target.
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *args, **kwargs):
                    return None
            with urllib.request.build_opener(NoRedirect).open(req, timeout=self.timeout) as response:
                raw = response.read(2_000_001)
                record['http_status'] = response.status
                record['response_content_type'] = response.headers.get('Content-Type', '')
                record['response_bytes'] = len(raw)
            if len(raw) > 2_000_000:
                raise ValueError('response_too_large')
            try:
                data = json.loads(raw)
            except (ValueError, UnicodeError):
                prefix = raw.lstrip()
                record['response_format'] = ('empty' if not prefix else 'sse' if prefix.startswith(b'data:')
                    else 'html' if prefix.startswith(b'<') else 'other_non_json')
                raise
            choice = data['choices'][0]
            msg = choice['message']
            public = {'role': 'assistant', 'content': msg.get('content')}
            if msg.get('tool_calls'):
                public['tool_calls'] = msg['tool_calls']
            record.update(response=public, usage=data.get('usage'),
                          finish_reason=choice.get('finish_reason'))
            if choice.get('finish_reason') not in {'stop', 'tool_calls'}:
                raise ValueError('incomplete_response')
            return public
        except Exception as exc:
            record['error_type'] = type(exc).__name__
            if isinstance(exc, urllib.error.HTTPError):
                record['http_status'] = exc.code
            raise RuntimeError('model_request_failed; see calls.json') from None
        finally:
            record['elapsed_seconds'] = round(time.perf_counter() - start, 3)
            # Store only public output, not reasoning_content or authorization headers.
            record = json.loads(json.dumps(record, ensure_ascii=False).replace(self.key, '[REDACTED]'))
            with self.lock:
                self.calls.append(record)


class Agent:
    def __init__(self, name, backend, trace, role='核实材料，使用工具完成任务。', sources=None):
        self.name, self.backend, self.trace = name, backend, trace
        backend.agents[name] = self
        self.messages = [{'role': 'system', 'content': role +
            ' 必须用工具执行动作，以 finish 提交。证据只能使用已读取或已交接的来源编号。不要捏造执行结果。'}]
        self.evidence = set()
        self.sources = set(NOTES if sources is None else sources)
        self.turns = 0

    def run(self, task, script, extra=None, inherited=()):
        """Reuse this instance to preserve conversation; new Agent means new context."""
        extra = extra or {}
        self.evidence.update(inherited)
        self.turns += 1
        self.messages.append({'role': 'user', 'content': task})
        self.trace.add('turn_start', actor=self.name, turn=self.turns, task=task,
                       history_messages=len(self.messages))
        scripted = iter(script)
        schemas = [READ, FINISH] + [v[0] for v in extra.values()]
        for step in range(8):
            if self.backend.live:
                msg = self.backend.reply(self.name, self.messages, schemas)
            else:
                name, args = next(scripted)
                msg = {'role': 'assistant', 'content': None, 'tool_calls': [{
                    'id': f'{self.name}-{self.turns}-{step}', 'type': 'function',
                    'function': {'name': name, 'arguments': json.dumps(args, ensure_ascii=False)}}]}
            self.messages.append(msg)
            calls = msg.get('tool_calls', [])
            if not calls:
                self.messages.append({'role': 'user', 'content': '请实际调用工具，并用 finish 提交。'})
                continue
            if len(calls) > 8:
                raise RuntimeError('too_many_tool_calls')
            completed = None
            for call in calls:
                name = call['function']['name']
                args = {}
                try:
                    args = json.loads(call['function']['arguments'])
                    if completed is not None:
                        result = {'error': 'turn_already_finished'}
                    elif name == 'read_note':
                        source = args['source']
                        if source not in self.sources:
                            raise ValueError('source_not_available_to_this_member')
                        result = {'source': source, 'text': NOTES[source]}
                        self.evidence.add(source)
                    elif name == 'finish':
                        ev = args['evidence']
                        if not isinstance(ev, list) or not all(isinstance(x, str) for x in ev):
                            raise ValueError('evidence_must_be_string_list')
                        if not set(ev) <= self.evidence or not str(args['answer']).strip():
                            raise ValueError('unverified_evidence_or_empty_answer')
                        completed = {'answer': args['answer'], 'evidence': ev}
                        result = {'accepted': True}
                    else:
                        result = extra[name][1](args)
                        if isinstance(result, dict):
                            self.evidence.update(result.get('evidence', []))
                except (KeyError, ValueError, TypeError) as exc:
                    result = {'error': str(exc)}
                self.trace.add('tool', actor=self.name, name=name, arguments=args if 'args' in locals() else {}, result=result)
                self.messages.append({'role': 'tool', 'tool_call_id': call['id'],
                                      'content': json.dumps(result, ensure_ascii=False)})
            if completed is not None:
                self.trace.add('turn_end', actor=self.name, turn=self.turns, result=completed)
                return completed
        raise RuntimeError(f'{self.name}: turn_budget_exhausted')


def reading_script(sources, answer):
    return [('read_note', {'source': s}) for s in sources] + [
        ('finish', {'answer': answer, 'evidence': sources})]


def parallel(jobs):
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(lambda f: f(), jobs))


def save(path, value, secret=None):
    text = json.dumps(value, ensure_ascii=False, indent=2)
    if secret:
        text = text.replace(secret, '[REDACTED]')
    Path(path).write_text(text, encoding='utf-8')
