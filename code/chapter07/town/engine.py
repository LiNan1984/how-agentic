"""Four acts, durable world events, explicit adoption and verifiable use."""
import copy
import hashlib
import json
from pathlib import Path
import time
import uuid

from component import grade, run_many
from llm import Client, write_json, usage
from world import PLACES, mission, check_plan

PLAN = {'type': 'object', 'properties': {
    'place': {'type': 'string'}, **{k: {'type': 'integer', 'minimum': 0} for k in
    ('guests', 'start', 'end', 'lanterns', 'chairs', 'speakers', 'volume')}},
    'required': ['place', 'guests', 'start', 'end', 'lanterns', 'chairs', 'speakers', 'volume'],
    'additionalProperties': False}


def tool(name, description, props=None, required=None):
    return {'type': 'function', 'function': {'name': name, 'description': description,
           'parameters': {'type': 'object', 'properties': props or {}, 'required': required or [], 'additionalProperties': False}}}


TOOLS = [tool('inspect', '到一个地点查阅本场活动资料。shop 提供本批库存，场地提供要求、开放时间与计算规则。',
              {'place': {'type': 'string', 'enum': list(PLACES)}}, ['place']),
         tool('load_skill', '读取当前采用的技能及其版本，之后可以按其中做法处理当前任务。'),
         tool('preview', '用环境检查器检查方案，不领取物资，不修改世界。', {'plan': PLAN}, ['plan']),
         tool('run_component', '运行已检查通过、由你生成的核对组件。返回程序判定及版本。', {'plan': PLAN}, ['plan']),
         tool('deliver', '交付当前方案；环境独立检查通过后领取本批物资并完成任务。', {'plan': PLAN}, ['plan'])]

SYSTEM = '''你是灯火小镇的新管理员小灯。帮助居民筹办灯会，做事认真但语言轻快。
通过工具了解当前任务并交付实际方案。每个场地的库存和要求可能不同，时间单位是从零点起的分钟数。
所有决定必须依据当前资料；不要以口头宣称代替 deliver。每轮可用一句简短中文说明正在做的事，然后调用工具。
若有技能，主动读取并使用；若有已采用的组件，交付前实际调用组件核对同一份方案。
工具失败时根据反馈修订。不要透露内部思考，不要调用工具外的能力。'''


class Journey:
    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.file = self.path/'state.json'
        if self.file.exists():
            self.state = json.loads(self.file.read_text('utf8'))
        else:
            self.state = {'id': self.path.name, 'created_at': time.time(), 'stage': 'arrival', 'events': [],
                          'deliveries': {}, 'skills': {}, 'active_skill': None, 'component': None, 'choice': None,
                          'location': 'square', 'error': None, 'completed': False, 'call_cap': 40}
            self.event('welcome', '小灯到任', '团团：今晚灯会就要开始了。先替广场试一次灯吧！')
        self.client = None

    def save(self):
        write_json(self.file, self.state)

    def event(self, kind, title, text='', **data):
        row = {'id': f'e{len(self.state["events"])+1:03d}', 'at': time.time(), 'kind': kind, 'title': title, 'text': text, **data}
        self.state['events'].append(row)
        self.save()
        return row

    def snapshot(self):
        data = copy.deepcopy(self.state)
        data['usage'] = usage(self.path)
        data['places'] = PLACES
        number = {'arrival': 1, 'reuse': 2, 'workshop': 3, 'choice': 4, 'finale': 4}.get(data['stage'], 4)
        data['mission'] = mission(number, data['choice'] or 'quiet')
        data['evidence_available'] = (self.path/'calls').exists()
        return data

    def http_client(self):
        root = Path(__file__).resolve().parent
        sources = {p.name: p.read_text('utf8') for p in root.glob('*.py') if not p.name.startswith('test_')}
        signature = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()
        if signature != self.state.get('source_revision'):
            folder = self.path/'source'/signature[:12]
            folder.mkdir(parents=True, exist_ok=True)
            for name, content in sources.items():
                (folder/name).write_text(content, encoding='utf8')
            self.state['source_revision'] = signature
            self.event('runtime', '记录本次运行程序', '保存当前源码版本，便于核对后续调用的实现。', source_sha256=signature)
        if self.client is None:
            self.client = Client(self.path, self.state['call_cap'])
        return self.client

    def execute_tool(self, name, args, task):
        plan = args.get('plan')
        selected_skill = task.get('skill_version', self.state['active_skill'])
        if name == 'inspect':
            place = args.get('place')
            if place not in PLACES:
                raise ValueError('未知地点')
            self.state['location'] = place
            if place == 'shop':
                result = {'inventory': task['inventory'], 'note': task['shipment_note'], 'npc': PLACES[place]['line']}
            elif place == task['place']:
                result = {k: task[k] for k in ('id', 'place', 'request', 'venue', 'rules', 'choice')}
                result['npc'] = PLACES[place]['line']
            else:
                result = {'npc': PLACES[place]['line'], 'note': '当前任务在 '+PLACES[task['place']]['name']}
        elif name == 'load_skill':
            version = selected_skill
            result = {'version': version, 'skill': self.state['skills'].get(version), 'note': '此处是已保存的文档，不包含之前的对话历史。'}
        elif name in ('preview', 'deliver'):
            result = check_plan(plan, task)
            if name == 'deliver' and result['ok']:
                if task['id'] in self.state['deliveries']:
                    return {'ok': True, 'already_delivered': True}
                events = [e for e in self.state['events'] if e.get('mission') == task['id']]
                if selected_skill and not any(e.get('tool') == 'load_skill' and e.get('result', {}).get('version') == selected_skill for e in events):
                    result = {'ok': False, 'errors': ['请先实际读取当前技能，保留复用依据']}
                elif self.state['component'] and not any(e.get('tool') == 'run_component' and e.get('arguments', {}).get('plan') == plan and e.get('result', {}).get('accepted') is True for e in events):
                    result = {'ok': False, 'errors': ['请先用已采用组件核对这份方案，保留程序调用依据']}
                else:
                    self.state['deliveries'][task['id']] = {'plan': copy.deepcopy(plan), 'task': copy.deepcopy(task),
                         'grade': result, 'skill_version': selected_skill, 'component': self.state['component'], 'at': time.time()}
                    self.state['location'] = task['place']
        elif name == 'run_component':
            component = self.state['component']
            if not component:
                result = {'accepted': False, 'error': '尚未采用组件'}
            else:
                source = (self.path/'artifacts'/component/'checker.py').read_text('utf8')
                if hashlib.sha256(source.encode()).hexdigest() != self.state.get('component_hash'):
                    raise ValueError('组件源码与通过检查的版本不符，请重新形成并检查候选')
                result = {'accepted': run_many(source, [{'plan': plan, 'task': task}])[0], 'version': component,
                          'source_sha256': hashlib.sha256(source.encode()).hexdigest()}
        else:
            raise ValueError('未知工具')
        self.event('tool', {'inspect': '查阅现场', 'load_skill': '读取技能', 'preview': '环境预检',
                   'deliver': '交付检查', 'run_component': '调用自己的程序'}[name],
                   mission=task['id'], tool=name, arguments=args, result=result)
        return result

    def run_mission(self, number, skill_version=None):
        task = mission(number, self.state['choice'])
        task['skill_version'] = skill_version or self.state['active_skill']
        if task['id'] in self.state['deliveries']:
            return
        conversation = self.path/'missions'/f'{task["id"]}.json'
        if conversation.exists():
            messages = json.loads(conversation.read_text('utf8'))
        else:
            messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': json.dumps({
                'task': task['title'], 'place': task['place'], 'request': task['request'],
                'available_skill': task['skill_version'], 'available_component': self.state['component'],
                'human_choice': self.state['choice'] if number == 4 else None}, ensure_ascii=False)}]
            self.event('mission', task['title'], '团团：'+('这次换了场地。把上次留下的方法带上吧。' if number == 2 else '具体要求和物资都可以到现场查阅。'), mission=task['id'])
        for _ in range(8):
            # Resume an assistant tool call that was persisted before a process interruption.
            last_assistant = next((i for i in range(len(messages)-1, -1, -1) if messages[i]['role'] == 'assistant'), None)
            pending = []
            if last_assistant is not None:
                calls = messages[last_assistant].get('tool_calls', [])
                answered = {m.get('tool_call_id') for m in messages[last_assistant+1:] if m['role'] == 'tool'}
                pending = [c for c in calls if c['id'] not in answered]
            if not pending:
                message = self.http_client().call(messages, tools=TOOLS)
                clean = {k: message[k] for k in ('role', 'content', 'tool_calls') if k in message}
                messages.append(clean)
                write_json(conversation, messages)
                if message.get('content'):
                    self.event('speech', '小灯', message['content'], mission=task['id'])
                pending = message.get('tool_calls', [])
                if not pending:
                    messages.append({'role': 'user', 'content': '请实际调用工具交付方案，口头说明不会改变场地状态。'})
                    write_json(conversation, messages)
                    continue
            for call in pending:
                try:
                    args = json.loads(call['function']['arguments'])
                    if not isinstance(args, dict):
                        raise ValueError('工具参数应为对象')
                    result = self.execute_tool(call['function']['name'], args, task)
                except Exception as error:
                    result = {'error': type(error).__name__, 'message': str(error)[:220]}
                    self.event('tool_error', '工具未完成', str(error)[:220], mission=task['id'])
                messages.append({'role': 'tool', 'tool_call_id': call['id'], 'content': json.dumps(result, ensure_ascii=False)})
                write_json(conversation, messages)
            if task['id'] in self.state['deliveries']:
                self.event('delivered', task['title']+'已就绪', '物资和场地要求经独立检查通过。', mission=task['id'])
                return
        raise ValueError('本步已到 8 轮上限，尚未完成交付。可以查看日志后继续，已有调用计入同一预算。')

    def form_skill(self):
        if 'v1' in self.state['skills']:
            return
        evidence = [e for e in self.state['events'] if e.get('mission') == 'm1' and e['kind'] == 'tool']
        ids = {e['id'] for e in evidence}
        attempts = sorted((self.path/'artifacts').glob('skill-attempt-*/review.json'))
        previous = json.loads(attempts[-1].read_text('utf8')) if attempts else None
        latest = self.path/'artifacts'/'skill-proposal.json'
        legacy = self.path/'artifacts'/'skill-proposal-before-repair.json'
        if latest.exists() and not attempts and not legacy.exists():
            write_json(legacy, json.loads(latest.read_text('utf8')))
        material = {'tool_evidence': evidence, 'allowed_source_event_ids': sorted(ids),
                    'previous_review': previous}
        proposal = self.http_client().object('你要从已完成的真实任务中整理可复用技能。不要预填下一任务答案，不保存具体库存、场地坐标或人数。'
            '返回 {"title":字符串,"steps":[操作步骤字符串],"lessons":[{"lesson":经验字符串,"source_event_ids":[实际事件ID]}]}。'
            '每条经验只可引用 allowed_source_event_ids 中的工具回执编号，不引用旁白或自行补出编号。'
            '如果提供 previous_review，按其中具体错误修订。步骤和经验使用中文，描述条件与做法，不宣称统计改善。', material)
        folder = self.path/'artifacts'/f'skill-attempt-{len(attempts)+1:02d}'
        write_json(folder/'proposal.json', proposal)
        write_json(latest, proposal)
        errors=[]
        if not isinstance(proposal.get('steps'), list) or not 2 <= len(proposal['steps']) <= 12 or not all(isinstance(x, str) and x.strip() for x in proposal['steps']):
            errors.append('steps 应包含 2 至 12 条非空文字步骤')
        lessons = proposal.get('lessons')
        if not isinstance(lessons, list) or not lessons:
            errors.append('lessons 应包含至少一条有来源的经验')
        else:
            for index, lesson in enumerate(lessons, 1):
                sources = lesson.get('source_event_ids') if isinstance(lesson, dict) else None
                if not isinstance(lesson, dict) or not isinstance(lesson.get('lesson'), str) or not lesson['lesson'].strip():
                    errors.append(f'第 {index} 条经验缺少非空文字')
                if not isinstance(sources, list) or not sources or not all(isinstance(x,str) for x in sources):
                    errors.append(f'第 {index} 条经验的来源必须是非空编号列表')
                elif not set(sources).issubset(ids):
                    errors.append(f'第 {index} 条经验引用了非工具回执编号：'+', '.join(sorted(set(sources)-ids)))
        review={'ok':not errors, 'errors':errors, 'allowed_source_event_ids':sorted(ids)}
        write_json(folder/'review.json',review)
        if errors:
            self.event('skill_rejected','经验需要补充依据','；'.join(errors),candidate=folder.name)
            raise ValueError('经验检查未通过；具体反馈与候选已保留，继续时将用于修订')
        skill = {**proposal, 'version': 'v1', 'scope': '所有活动；具体要求每次读取', 'library_policy': None}
        self.state['skills']['v1'] = skill
        self.state['active_skill'] = 'v1'
        write_json(self.path/'artifacts'/'v1'/'skill.json', skill)
        (self.path/'artifacts'/'v1'/'SKILL.md').write_text('# '+skill.get('title', '活动筹备')+'\n\n'+'\n'.join(f'{i+1}. {s}' for i, s in enumerate(skill['steps'])), encoding='utf8')
        self.event('skill', '留下第一份技能', '来源与格式已检查；在下一场任务中继续观察它是否可用。', version='v1')

    def build_component(self):
        if self.state['component']:
            return
        previous = []
        attempts = sorted((self.path/'artifacts').glob('checker-*/candidate.json'))
        if attempts:
            last = attempts[-1].parent
            previous = [{'candidate': json.loads((last/'candidate.json').read_text('utf8')),
                         'feedback': json.loads((last/'grade.json').read_text('utf8')) if (last/'grade.json').exists() else '未完成检查'}]
        for offset in range(2):
            name = f'checker-{len(attempts)+offset+1:02d}'
            candidate = self.http_client().object('为灯火小镇生成一个纯函数 check(plan, task)，返回 bool，检查全部场地规则。'
                '只返回 {"source":完整Python源码,"explanation":简短中文说明}。'
                '仅一个函数，禁止导入、注解、推导式、生成器、文件网络与递归。可用 if/for/try/except，字典下标/get，列表append，'
                '内置 len/min/max/sum/int/bool/str/isinstance/dict/list/type。异常输入返回 False。整数不包括bool。'
                '输入字段见任务；plan 包含 place, guests, start, end, lanterns, chairs, speakers, volume。'
                '所有数量非负整数，端点包含，end>start。缺字段要返回False。不要写死某个任务的数值。',
                {'task_schema_example': mission(1), 'skill': self.state['skills']['v1'], 'previous': previous})
            folder = self.path/'artifacts'/name
            write_json(folder/'candidate.json', candidate)
            source = candidate.get('source', '')
            (folder/'checker.py').write_text(source, encoding='utf8')
            try:
                report = grade(source)
            except Exception as error:
                report = {'ok': False, 'error': type(error).__name__+': '+str(error)[:200]}
            write_json(folder/'grade.json', report)
            self.event('candidate', '检查程序候选', candidate.get('explanation', ''), version=name, grade=report)
            if report['ok']:
                self.state['component'] = name
                self.state['component_hash'] = hashlib.sha256(source.encode()).hexdigest()
                self.event('adopt', '启用核对组件', '候选通过有效方案、违规方案与边界输入检查。', version=name)
                return
            previous = [{'candidate': candidate, 'feedback': report}]
        raise ValueError('两份程序候选尚未通过检查，已保留源码和反馈，未启用。')

    def version_skill(self):
        if 'v2' in self.state['skills']:
            return
        choice = self.state['choice']
        policy = {'scope': 'library', 'mode': choice, 'volume_limit': 0 if choice == 'quiet' else 1}
        candidate = self.http_client().object('根据业务负责人的确认，为现有技能补充一段仅适用于图书馆的操作说明。'
           '不要改写通用步骤，不将图书馆条件用于广场或河岸。返回 {"library_steps":[字符串],"reason":字符串}。',
           {'skill_v1': self.state['skills']['v1'], 'confirmed_policy': policy,
            'meaning': '安静阅读，不使用音箱' if choice == 'quiet' else '轻声故事会，需要音箱，音量为1'})
        write_json(self.path/'artifacts'/'v2-proposal.json', candidate)
        if not isinstance(candidate.get('library_steps'), list) or not candidate['library_steps'] or not all(isinstance(x, str) for x in candidate['library_steps']):
            raise ValueError('用途补充未通过格式检查')
        skill = copy.deepcopy(self.state['skills']['v1'])
        skill.update(version='v2', library_policy=policy, library_steps=candidate['library_steps'])
        self.state['skills']['v2'] = skill
        write_json(self.path/'artifacts'/'v2'/'skill.json', skill)
        (self.path/'artifacts'/'v2'/'SKILL.md').write_text((self.path/'artifacts'/'v1'/'SKILL.md').read_text('utf8')+'\n\n## 仅限图书馆\n'+'\n'.join(candidate['library_steps']), encoding='utf8')
        self.event('version', '为图书馆保留另一种做法', candidate.get('reason', ''), version='v2', policy=policy)

    def advance(self, choice=None):
        self.state['error'] = None
        self.save()
        try:
            stage = self.state['stage']
            if stage == 'arrival':
                self.run_mission(1)
                self.form_skill()
                self.state['stage'] = 'reuse'
                self.event('chapter', '第二幕 · 河岸接力', '阿栗：同样是灯会，河边可只有一个小电箱。带上方法，重新看现场吧。')
            elif stage == 'reuse':
                self.run_mission(2)
                self.state['stage'] = 'workshop'
                self.event('chapter', '第三幕 · 给自己做一件工具', '小灯已经留下了操作说明。现在试着把反复核对的规则写成程序。')
            elif stage == 'workshop':
                self.build_component()
                self.run_mission(3)
                self.state['stage'] = 'choice'
                self.event('question', '第四幕 · 墨墨的邀请', '墨墨：图书馆也想亮灯。我们是一起安静读书，还是办一场轻声故事会？由你来定。')
            elif stage == 'choice':
                if self.state['choice'] is None:
                    if choice not in ('quiet', 'story'):
                        raise ValueError('请先确认图书馆的活动用途')
                    self.state['choice'] = choice
                    self.event('human', '用途已经确认', '安静阅读' if choice == 'quiet' else '轻声故事会', actor='user', choice=choice)
                elif choice is not None and choice != self.state['choice']:
                    raise ValueError('本旅程的用途已确认；尝试另一种选择请新建旅程')
                self.version_skill()
                self.run_mission(4, skill_version='v2')
                old = self.state['deliveries']['m3']
                regression = {'plaza_still_valid': check_plan(old['plan'], old['task'])['ok'],
                    'common_steps_unchanged': self.state['skills']['v1']['steps'] == self.state['skills']['v2']['steps'],
                    'scope': self.state['skills']['v2']['library_policy']['scope'],
                    'note': '核对旧交付与通用步骤，不等同于重新运行一次广场智能体。'}
                write_json(self.path/'artifacts'/'v2'/'regression.json', regression)
                if not regression['plaza_still_valid'] or not regression['common_steps_unchanged']:
                    raise ValueError('旧用途检查失败')
                self.state.update(stage='finale', completed=True, active_skill='v2')
                self.event('adopt', '采用技能 v2', '图书馆交付与原用途检查通过；v1 继续保留。', version='v2')
                self.event('ending', '灯火亮起，每一处都刚刚好', '广场有欢呼，河岸有倒影，图书馆也有自己的灯光。小灯把今晚的方法收好，留给下一次出发。', regression=regression)
            else:
                raise ValueError('本次故事已经完成，可以查看记录、切换版本或新建旅程')
            self.save()
        except Exception as error:
            self.state['error'] = str(error)
            self.event('error', '在这里停一下', str(error))
            raise

    def switch_version(self, version):
        if not self.state['completed'] or version not in self.state['skills']:
            raise ValueError('故事完成后才能切换已有版本')
        previous = self.state['active_skill']
        self.state['active_skill'] = version
        self.event('rollback', '采用 '+version, '改变下一次读取的技能；已经发生的交付与业务确认保留。', previous=previous, version=version)
        return self.snapshot()


def new_journey(root):
    return Journey(Path(root)/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]))
