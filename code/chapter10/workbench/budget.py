"""Task-wide admission rules. Reservations live in Store's operation transaction."""
import math
import time


class BudgetExceeded(RuntimeError):
    pass


def normalize_budget(value=None, default_calls=32):
    value = {} if value is None else value
    if not isinstance(value, dict) or set(value) - {'max_calls', 'deadline'}:
        raise ValueError('预算只接受 max_calls 和绝对时间 deadline')
    calls = value.get('max_calls', default_calls)
    deadline = value.get('deadline')
    if type(calls) is not int or not 1 <= calls <= 200:
        raise ValueError('模型请求次数上限需要在 1–200 之间')
    if deadline is not None and (type(deadline) not in (int, float) or not math.isfinite(deadline) or deadline <= 0):
        raise ValueError('deadline 需要为有效的 Unix 绝对时间')
    return {'max_calls': calls, 'deadline': deadline}


def check_deadline(budget):
    if budget.get('deadline') is not None and time.time() >= budget['deadline']:
        raise BudgetExceeded('任务已到截止时间；已有成果保留，不再开始新操作')


def request_timeout(budget, default=100):
    check_deadline(budget)
    if budget.get('deadline') is None:
        return default
    return min(default, max(.001, budget['deadline'] - time.time()))
