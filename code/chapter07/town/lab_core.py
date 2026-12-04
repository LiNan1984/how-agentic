"""Shared mechanics for three independent labs; never writes a town journey.

The numbered run.py files own the experiment sequence. This module owns fresh
tool conversations, immutable operation folders, the common budget and grades.
"""
import argparse
import copy
from contextlib import contextmanager
import difflib
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from component import run_many
from engine import TOOLS
from llm import Client, usage, write_json
from journey_io import load_journey
from world import check_plan, mission, sample_plan

HERE = Path(__file__).resolve().parent
CAP = 60
SYSTEM = ('你是活动筹备助手。通过工具查阅当前场地与本批库存，形成方案并调用 deliver 交付。'
          '分钟数表示时间，规则以本次现场资料为准。可以使用 preview 核对方案。'
          '若有技能，可读取后使用；若有核对组件，可调用它检查方案。'
          '工具反馈可用于修订；不要以口头回答代替实际交付。不输出内部思考。')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def text_file(path):
    value = Path(path).read_text(encoding='utf-8-sig').strip()
    if not value or len(value) > 18000:
        raise ValueError('文本不能为空，且最多 18000 字符')
    return value


def new_task(kind, choice='quiet'):
    """Small declared transfer cases, distinct from the four story missions."""
    number = {'river': 2, 'square': 3, 'library': 4}[kind]
    task = mission(number, choice if kind == 'library' else None)
    task['id'] = 'lab-'+kind
    task['title'] = {'river': '河岸的新委托', 'square': '广场的新开场', 'library': '图书馆的新活动'}[kind]
    task['request']['guests'] = {'river': 14, 'square': 20, 'library': 8}[kind]
    task['venue']['power_limit'] = {'river': 42, 'square': 48, 'library': 38}[kind]
    return task


class Operation:
    def __init__(self, root, kind, factory=Client):
        self.root = Path(root).resolve()
        if self.root == HERE or self.root.is_relative_to(HERE/'runs') or (self.root/'state.json').exists():
            raise ValueError('实验工作目录不能是小镇源码或原始旅程；请使用 results/my-...')
        self.root.mkdir(parents=True, exist_ok=True)
        self.folder = self.root/'operations'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]+'-'+kind)
        self.factory = factory
        self._client = None

    def client(self):
        if self._client is None:
            self._client = self.factory(self.root, cap=CAP)
        return self._client

    def object(self, instruction, material):
        return self.client().object(instruction, material)

    def save(self, name, value):
        write_json(self.folder/name, value)

    def text(self, name, value):
        p = self.folder/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value, encoding='utf-8')

    def draft(self, name, value):
        """Editable copy outside the immutable operation evidence."""
        p = self.root/name
        if p.exists():
            p = self.root/'drafts'/self.folder.name/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value, encoding='utf-8')
        return p


@contextmanager
def operation(root, kind, factory=Client):
    op = Operation(root, kind, factory)
    lock = op.root/'.lab.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise ValueError('工作目录已有实验锁；先核实该进程是否仍在运行，不要同时启动') from None
    os.write(fd, json.dumps({'pid': os.getpid(), 'started_at': time.time()}).encode())
    os.close(fd)
    before = usage(op.root)
    try:
        op.folder.mkdir(parents=True)
        # Freeze the small executable source set, without credentials or run data.
        files = list(HERE.glob('*.py')) + list(HERE.parent.glob('7-*/run.py'))
        for file in files:
            if not file.name.startswith('test_'):
                op.text('source/'+file.relative_to(HERE.parent).as_posix(), file.read_text('utf-8'))
        op.save('operation.json', {'kind': kind, 'status': 'started', 'started_at': time.time()})
        yield op
        op.save('operation.json', {'kind': kind, 'status': 'finished', 'finished_at': time.time()})
    except Exception as error:
        if op.folder.exists():
            op.save('operation.json', {'kind': kind, 'status': 'failed', 'error_type': type(error).__name__})
        raise
    finally:
        if op.folder.exists():
            after = usage(op.root)
            op.save('usage.json', {k: after[k]-before[k] for k in before})
            op.save('call_range.json', {'first': before['requests']+1, 'last': after['requests'], 'workspace_cap': CAP})
            print('记录：'+str(op.folder), flush=True)
        lock.unlink()


def checked_plan(events, plan, component_hash):
    if not isinstance(plan, dict) or not component_hash:
        return False
    submitted = json.dumps(plan, sort_keys=True)
    return any(event['tool'] == 'run_component' and event['result'].get('accepted') is True
               and event['result'].get('sha256') == component_hash
               and json.dumps(event['arguments'].get('plan'), sort_keys=True) == submitted
               for event in events)


def execute(op, task, *, skill='', component=None, label='task', require_check=False):
    """Fresh context with the same tools/budget for both skill conditions.

    The world grades the plan. With require_check enabled, submission also
    requires a matching component receipt from this task before delivery.
    """
    # Configuration errors are setup failures, not failed agent performances.
    # Resolve the client before creating task results or entering the runtime
    # error handler, so missing credentials cannot masquerade as a comparison.
    if require_check and not component:
        raise ValueError('交付前检查需要指定组件')
    component_hash = digest(component) if component else None
    client = op.client()
    task = copy.deepcopy(task)
    op.save(label+'/task.json', task)
    op.text(label+'/skill.md', skill)
    if component:
        op.text(label+'/checker.py', component)
    system = SYSTEM
    if component:
        system += ('\n本次使用已验证组件核对交付：在 deliver 前调用 run_component 检查最终方案，'
                   '收到 accepted=true 后再交付同一方案。若修改方案，重新检查。'
                   'preview 可以辅助排查，但不替代这一步。')
    messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': json.dumps({
        'task': task['title'], 'place': task['place'], 'request': task['request'],
        'confirmed_choice': task.get('choice'), 'available_skill': bool(skill),
        'available_component': bool(component)}, ensure_ascii=False)}]
    tools = [t for t in TOOLS if (t['function']['name'] != 'load_skill' or skill)
             and (t['function']['name'] != 'run_component' or component)]
    events, delivered, failure = [], None, None
    before = usage(op.root)
    start = time.monotonic()
    try:
        for _ in range(6):
            message = client.call(messages, tools=tools)
            messages.append({k: message[k] for k in ('role', 'content', 'tool_calls') if k in message})
            op.save(label+'/messages.json', messages)
            calls = message.get('tool_calls', [])
            if not calls:
                messages.append({'role': 'user', 'content': '请通过工具完成交付。'})
            if len(calls) > 12:
                raise ValueError('单次响应工具调用超过 12 项，保留响应后停止')
            for call in calls:
                name = call['function']['name']
                args = {}
                try:
                    args = json.loads(call['function']['arguments'])
                    if not isinstance(args, dict):
                        raise ValueError('工具参数应为对象')
                    if name == 'inspect':
                        if args.get('place') == 'shop':
                            result = {'inventory': task['inventory'], 'note': task['shipment_note']}
                        elif args.get('place') == task['place']:
                            result = {k: task[k] for k in ('place', 'request', 'venue', 'rules', 'choice')}
                        else:
                            result = {'error': '请查阅当前场地或 shop'}
                    elif name == 'load_skill' and skill:
                        result = {'skill': skill, 'sha256': digest(skill)}
                    elif name == 'run_component' and component:
                        result = {'accepted': run_many(component, [{'plan': args.get('plan'), 'task': task}])[0],
                                  'sha256': digest(component)}
                    elif name in ('preview', 'deliver'):
                        result = check_plan(args.get('plan'), task)
                        if name == 'deliver' and result['ok']:
                            if require_check and not checked_plan(events, args['plan'], component_hash):
                                result = {'ok': False, 'plan_valid': True,
                                          'errors': ['请先用 run_component 检查即将提交的这份方案，再交付。']}
                            else:
                                delivered = copy.deepcopy(args['plan'])
                    else:
                        raise ValueError('未知或未启用工具')
                except Exception as error:
                    result = {'error': type(error).__name__}
                events.append({'id': f'e{len(events)+1:03d}', 'kind': 'tool', 'tool': name,
                               'arguments': args, 'result': result})
                messages.append({'role': 'tool', 'tool_call_id': call['id'], 'content': json.dumps(result, ensure_ascii=False)})
                op.save(label+'/events.json', events)
                op.save(label+'/messages.json', messages)
            if delivered is not None:
                break
    except Exception as error:
        failure = type(error).__name__
    after = usage(op.root)
    submitted = [e['arguments'].get('plan') for e in events if e['tool'] == 'deliver' and isinstance(e['arguments'], dict)]
    delivery_index = max((i for i,e in enumerate(events) if e['tool'] == 'deliver'
                          and e['result'].get('ok') and e['arguments'].get('plan') == delivered), default=-1)
    row = {'task': task['id'], 'passed': delivered is not None, 'plan': delivered,
           'error_type': failure, 'submission_count': len(submitted),
           'distinct_plans': len({json.dumps(p, sort_keys=True) for p in submitted}),
           'observed': {'venue_read': any(e['tool'] == 'inspect' and isinstance(e['arguments'], dict) and e['arguments'].get('place') == task['place'] and 'venue' in e['result'] for e in events),
                        'inventory_read': any(e['tool'] == 'inspect' and 'inventory' in e['result'] for e in events),
                        'skill_read': any(e['tool'] == 'load_skill' and 'skill' in e['result'] for e in events),
                        'component_checked_delivery': delivery_index >= 0 and checked_plan(
                            events[:delivery_index], delivered, component_hash)},
           'usage': {k: after[k]-before[k] for k in before}, 'elapsed_seconds': round(time.monotonic()-start, 3)}
    op.save(label+'/result.json', row)
    return row


def skill_from_journey(value):
    _, state = load_journey(value)
    skill = state.get('skills', {}).get('v1')
    if not skill:
        raise ValueError('旅程尚未形成 v1 技能')
    return '# '+skill.get('title', '筹备技能')+'\n\n'+'\n'.join(skill['steps'])


def collect(op, journey=None):
    if journey:
        _, state = load_journey(journey)
        events = [e for e in state['events'] if e.get('mission') == 'm1' and e['kind'] == 'tool']
        if 'm1' not in state['deliveries']:
            raise ValueError('请先完成广场交付，或不传 --journey 用 API 单独执行')
        origin = {'journey': state['id'], 'imported': True}
    else:
        result = execute(op, mission(1), label='source-task')
        if not result['passed']:
            raise ValueError('基础任务尚未完成，保留反馈；检查后显式重新采集')
        events = read(op.folder/'source-task/events.json')
        origin = {'imported': False}
    op.save('evidence.json', {'origin': origin, 'events': events})
    return op.draft('evidence.json', (op.folder/'evidence.json').read_text('utf-8'))


def distill(op, evidence_file):
    data = read(evidence_file)
    events = data['events']
    ids = {e['id'] for e in events if e.get('kind') == 'tool'}
    proposal = op.object('从工具记录整理可复用技能，不照抄当前库存和人数，也不编写未来任务答案。'
        '返回 title、steps（2至12条非空步骤）、lessons（每条有 lesson 与 source_event_ids）。'
        '来源只引用实际工具记录编号。', {'events': events})
    op.save('proposal.json', proposal)
    steps, lessons = proposal.get('steps'), proposal.get('lessons')
    valid = isinstance(steps, list) and 2 <= len(steps) <= 12 and all(isinstance(x, str) and x.strip() for x in steps)
    valid = valid and isinstance(lessons, list) and bool(lessons) and all(
        isinstance(x, dict) and isinstance(x.get('lesson'), str) and bool(x['lesson'].strip())
        and isinstance(x.get('source_event_ids'), list) and bool(x['source_event_ids'])
        and all(isinstance(i, str) and i in ids for i in x['source_event_ids']) for x in lessons)
    op.save('source-review.json', {'passed': bool(valid), 'meaning': '格式与来源编号检查；文字是否由证据支持仍需阅读判断'})
    if not valid:
        raise ValueError('候选格式或来源未通过检查，proposal.json 已保留')
    skill = '# '+str(proposal.get('title', '筹备技能'))+'\n\n'+'\n'.join(f'{i+1}. {s}' for i,s in enumerate(steps))
    op.text('skill.md', skill)
    op.save('evidence.json', data)
    return op.draft('skill.md', skill)


def compare(op, baseline, candidate, tasks):
    required = len(tasks)*2*6
    if CAP-usage(op.root)['requests'] < required:
        raise ValueError(f'本次配对比较需预留 {required} 次请求额度；当前工作目录余量不足，已有预算不重置')
    op.text('baseline.md', baseline)
    op.text('candidate.md', candidate)
    op.text('diff.txt', '\n'.join(difflib.unified_diff(baseline.splitlines(), candidate.splitlines(), fromfile='baseline', tofile='candidate', lineterm='')))
    rows = []
    for i,task in enumerate(tasks):
        # Alternate order across tasks; a single run still cannot remove sampling variance.
        for name, skill in ([('baseline', baseline), ('candidate', candidate)] if i % 2 == 0 else [('candidate', candidate), ('baseline', baseline)]):
            result = execute(op, task, skill=skill, label=task['id']+'/'+name)
            rows.append({'condition': name, **result})
    prior = {r['task']: r for r in rows if r['condition'] == 'baseline'}
    new = [r for r in rows if r['condition'] == 'candidate']
    complete = all(r['error_type'] is None for r in rows)
    compatible = complete and all(r['passed'] for r in new)
    gain = sum(r['passed'] and not prior[r['task']]['passed'] for r in new)
    report = {'rows': rows, 'candidate_sha256': digest(candidate), 'baseline_sha256': digest(baseline),
              'compatible': compatible, 'observed_task_gains': gain,
              'decision': 'compatible_on_these_tasks' if compatible else 'keep_baseline',
              'limitation': '单次配对运行；兼容不等于提高成功率，读取技能不等于语义遵循。'}
    op.save('comparison.json', report)
    lines = ['本次新任务的实际执行', '', '| 条件 | 任务 | 交付 | 提交次数 | 请求 | token（服务报告） |', '|---|---|---|---:|---:|---:|']
    for row in rows:
        u = row['usage']; status = '通过' if row['passed'] else ('请求未完成' if row['error_type'] else '未通过')
        lines.append(f"| {row['condition']} | {row['task']} | {status} | {row['submission_count']} | {u['requests']} | {u['reported_tokens']}（未知 {u['unknown_usage']} 次） |")
    lines += ['', '候选在这些任务上兼容。' if compatible else '保留原版，查看失败反馈。', report['limitation']]
    op.text('RESULTS.md', '\n'.join(lines)+'\n')
    return report


def report_path(root, value):
    path = Path(value).resolve()
    if not path.is_relative_to(Path(root).resolve()/'operations') or not path.is_file():
        raise ValueError('请指定当前工作目录 operations 中的检查报告')
    return path


def parser(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument('--workspace', type=Path, required=True, help='独立工作目录，例如 results/my-skill')
    return p


def main_error(action):
    try:
        action()
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as error:
        raise SystemExit('未完成：'+str(error)) from None
