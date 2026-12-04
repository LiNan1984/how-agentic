"""确定性状态实验：唯一领取和依赖放行，无模型调用。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import json


class Board:
    def __init__(self):
        self.lock = Lock()
        self.tasks = {name: {'state': 'pending', 'owner': None, 'deps': deps}
                      for name, deps in [('write', []), ('review', ['write'])]}

    def claim(self, name, member):
        with self.lock:  # 检查与修改必须在同一个临界区。
            task = self.tasks[name]
            if task['state'] != 'pending':
                return False
            if any(self.tasks[d]['state'] != 'accepted' for d in task['deps']):
                return False
            task.update(state='running', owner=member)
            return True

    def accept(self, name, member):
        with self.lock:
            task = self.tasks[name]
            if task['state'] != 'running' or task['owner'] != member:
                raise ValueError('not_current_owner')
            task['state'] = 'accepted'


def run():
    board = Board()
    blocked = not board.claim('review', 'reviewer')
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda m: board.claim('write', m), ['alice', 'bob']))
    assert sum(claims) == 1 and blocked
    board.accept('write', board.tasks['write']['owner'])
    assert board.claim('review', 'reviewer')
    return {'blocked_before_write': blocked, 'claims': claims, 'tasks': board.tasks}


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
