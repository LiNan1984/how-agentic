"""Durable project artifacts and a single-process production queue."""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time
import uuid


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temp, path)


class WorkspaceLease:
    """An OS-held lock; a stale file is not evidence of a live process."""
    def __init__(self, root):
        path = Path(root) / '.process.lock'
        self.file = path.open('a+b')
        self.file.seek(0, 2)
        if not self.file.tell():
            self.file.write(b'0')
            self.file.flush()
        self.file.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            raise RuntimeError('该工作目录已有运行中的服务，请使用现有工作台') from None

    def close(self):
        self.file.close()


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.busy = set()

    def folder(self, pid):
        if len(pid) != 12 or any(c not in '0123456789abcdef' for c in pid):
            raise ValueError('无效项目编号')
        return self.root / pid

    def get(self, pid):
        with self.lock:
            return json.loads((self.folder(pid) / 'project.json').read_text(encoding='utf-8'))

    def update(self, pid, **values):
        with self.lock:
            project = self.get(pid)
            project.update(values, updated=time.time())
            save_json(self.folder(pid) / 'project.json', project)
            return project

    def event(self, pid, actor, action, **details):
        with self.lock:
            with (self.folder(pid) / 'events.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(dict(at=time.time(), actor=actor, action=action, **details), ensure_ascii=False) + '\n')

    def create(self, brief, mode='live'):
        if mode not in ('live', 'rehearsal'):
            raise ValueError('未知模式')
        pid = uuid.uuid4().hex[:12]
        p = dict(id=pid, brief=brief, mode=mode, status='new', revision=0, approved=None,
                 plan=None, error=None, exports=[], created=time.time(), updated=time.time())
        save_json(self.folder(pid) / 'project.json', p)
        return p

    def list(self):
        with self.lock:
            return sorted([json.loads(f.read_text(encoding='utf-8')) for f in self.root.glob('*/project.json')],
                          key=lambda x: x['updated'], reverse=True)

    def commit_plan(self, pid, plan):
        validate_plan(plan)
        with self.lock:
            p = self.get(pid)
            rev = p['revision'] + 1
            save_json(self.folder(pid) / 'plans' / f'v{rev}.json', plan)
            return self.update(pid, plan=plan, revision=rev, approved=None, status='awaiting_review', error=None)

    def approve(self, pid, revision):
        with self.lock:
            if pid in self.busy:
                raise ValueError('任务进行中，请等待当前阶段结束')
            p = self.get(pid)
            if not p['plan'] or p['revision'] != revision:
                raise ValueError('分镜版本已改变，请重新查看后确认')
            self.event(pid, '你', '确认分镜', revision=revision)
            return self.update(pid, approved=revision, status='approved')

    def claim(self, pid):
        with self.lock:
            if pid in self.busy:
                raise ValueError('这个项目已经有任务在运行')
            self.busy.add(pid)

    def release(self, pid):
        with self.lock:
            self.busy.discard(pid)


def validate_plan(plan):
    if not isinstance(plan, dict) or not all(isinstance(plan.get(k), str) and plan[k].strip()
                                              for k in ('title', 'logline', 'style', 'character')):
        raise ValueError('分镜须包含 title、logline、style、character')
    shots = plan.get('shots')
    if not isinstance(shots, list) or not 2 <= len(shots) <= 8:
        raise ValueError('第一版短片须有 2—8 个镜头')
    for i, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError('镜头须为 JSON 对象')
        if shot.get('id') != f's{i+1:02d}':
            raise ValueError('镜头编号须依次为 s01、s02…')
        seconds = shot.get('seconds')
        if (isinstance(seconds, bool) or not isinstance(seconds, (int, float))
                or not math.isfinite(seconds) or not 1 <= seconds <= 15
                or not math.isclose(seconds*24, round(seconds*24), abs_tol=1e-7)):
            raise ValueError('镜头剪辑时长须为 1—15 秒且可表示为整数个 24fps 帧')
        generation = shot.get('generation_seconds')
        if generation is not None and (isinstance(generation, bool) or not isinstance(generation, int)
                                       or not seconds <= generation <= 15):
            raise ValueError('generation_seconds 须为不短于剪辑时长的整数，至多 15 秒')
        if not all(isinstance(shot.get(k), str) and shot[k].strip()
                   for k in ('title', 'action', 'image_prompt', 'video_prompt')):
            raise ValueError('每个镜头须有标题、动作、画面提示和运动提示')
        if not isinstance(shot.get('caption', ''), str) or len(shot.get('caption', '')) > 48:
            raise ValueError('每镜头字幕请控制在 48 字以内')


def demo_plan():
    actions = [
        ('雨后的车站', '旧车站，一台黄色小机器人发现角落里的发光种子。', 'wide establishing shot'),
        ('一点微光', '机器人蹲下，用双手轻轻捧起蓝色的发光种子。', 'close up, gentle push in'),
        ('穿过长廊', '机器人捧着种子穿过空荡长廊，光照亮墙壁。', 'side tracking shot'),
        ('找到天空', '机器人来到屋顶，把种子放进积水旁的花盆。', 'medium shot, slow tilt up'),
        ('等待', '机器人安静守在花盆旁，天边逐渐明亮。', 'locked off wide shot'),
        ('新的早晨', '种子长出发光的小芽，机器人抬头望向晨光。', 'slow pull back, hopeful ending'),
    ]
    return dict(title='最后一盏灯', logline='小机器人把一粒微光带出废弃车站，让它迎来清晨。',
                style='手工定格动画质感，蓝色雨夜到暖色晨光，无画面文字',
                character='黄色方头小机器人，单只圆形蓝色眼睛，短手臂，胸前白色圆点',
                shots=[dict(id=f's{i+1:02d}', title=t, seconds=5, action=act, image_prompt=act,
                            video_prompt=f'{act} {camera}. No dialogue, ambient sound only.', caption=t)
                       for i, (t, act, camera) in enumerate(actions)])
