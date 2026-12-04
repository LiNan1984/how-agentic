"""Independent evaluator. Test definitions stay outside the candidate workspace."""
import ast
import copy
from decimal import Decimal, InvalidOperation
import hashlib
import itertools
import json
from pathlib import Path
import re
import sys

FILES = ['normalizer.py', 'ledger.py', 'report.py']
GROUPS = ['normalizer', 'ledger', 'report', 'integration']


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate(source):
    tree = ast.parse(source)
    if any(not isinstance(n, ast.FunctionDef) for n in tree.body):
        raise ValueError('Only function definitions are allowed at module scope')
    forbidden = (ast.Import, ast.ImportFrom, ast.ClassDef, ast.Global, ast.Nonlocal,
                 ast.AsyncFunctionDef, ast.With, ast.AsyncWith)
    banned = {'eval', 'exec', 'open', 'compile', 'globals', 'locals', 'getattr', 'setattr',
              'delattr', 'vars', 'dir', 'input', 'print', 'help', 'breakpoint', '__import__'}
    for node in ast.walk(tree):
        if isinstance(node, forbidden):
            raise ValueError('Unsupported statement')
        if isinstance(node, ast.Attribute) and node.attr.startswith('_'):
            raise ValueError('Private attributes are not available')
        if isinstance(node, ast.Name) and (node.id.startswith('__') or node.id in banned):
            raise ValueError('Unsupported name')
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            raise ValueError('Decorators are not available')
    return tree


def load(folder):
    allowed = {k: getattr(__import__('builtins'), k) for k in [
        'dict', 'list', 'tuple', 'set', 'str', 'int', 'bool', 'float', 'len', 'range',
        'enumerate', 'zip', 'sorted', 'sum', 'min', 'max', 'abs', 'all', 'any',
        'isinstance', 'ValueError', 'TypeError', 'KeyError', 'Exception']}
    result = {}
    for name, entry in zip(FILES, ['normalize_order', 'build_ledger', 'summarize']):
        env = {'__builtins__': allowed.copy(), 'Decimal': Decimal, 'InvalidOperation': InvalidOperation,
               'fullmatch': re.fullmatch}
        source = (folder / name).read_text(encoding='utf-8')
        exec(compile(validate(source), name, 'exec'), env)
        result[entry] = env[entry]
    return result


def event(oid='A', version=1, cents=29, status='paid'):
    return dict(order_id=oid, version=version, amount_cents=cents, status=status)


def row(**changes):
    result = dict(order_id='A', version=1, amount='0.29', status='paid')
    result.update(changes)
    return result


def cases(holdout=False):
    out = []
    def add(group, name, args, expected=None, raises=False):
        out.append(dict(group=group, name=name, args=args, expected=expected, raises=raises))
    add('normalizer', 'exact_minor_units', [row()], event())
    add('normalizer', 'trim_id', [row(order_id=' A ')], event())
    for name, change in [('bool_version', {'version': True}), ('negative_amount', {'amount': '-1'}),
                         ('exponent_amount', {'amount': '1e2'}), ('missing_status', {})]:
        item = row(**change)
        if name == 'missing_status':
            item.pop('status')
        add('normalizer', name, [item], raises=True)
    add('ledger', 'latest_not_last', [[event(version=2, cents=50), event()]],
        {'orders': [event(version=2, cents=50)], 'conflicts': []})
    add('ledger', 'exact_duplicate', [[event(), event()]], {'orders': [event()], 'conflicts': []})
    add('ledger', 'same_version_conflict', [[event(), event(cents=30)]], {'orders': [], 'conflicts': ['A']})
    add('ledger', 'new_version_resolves_conflict', [[event(), event(cents=30), event(version=2, cents=40)]],
        {'orders': [event(version=2, cents=40)], 'conflicts': []})
    add('report', 'paid_and_refund', [{'orders': [event(cents=100), event('B', cents=40, status='refunded')], 'conflicts': ['C']}],
        dict(paid_orders=1, refunded_orders=1, paid_cents=100, refund_cents=40, net_cents=60, conflict_orders=1))
    add('report', 'empty', [{'orders': [], 'conflicts': []}],
        dict(paid_orders=0, refunded_orders=0, paid_cents=0, refund_cents=0, net_cents=0, conflict_orders=0))
    add('integration', 'mixed_batch', [[row(), row(), row(version=2, amount='0.50'),
        row(order_id='B', amount='0.20', status='refunded'), row(order_id='bad', version=True)]],
        dict(paid_orders=1, refunded_orders=1, paid_cents=50, refund_cents=20, net_cents=30, conflict_orders=0))
    if holdout:
        for cents in [0, 1, 7, 29, 57, 58, 99, 101, 1007, 99999999]:
            amount = f'{cents // 100}.{cents % 100:02d}'
            add('normalizer', f'grid_{cents}', [row(amount=amount)], event(cents=cents))
        for i, change in enumerate([{'amount': '0.001'}, {'amount': 'NaN'}, {'amount': 'Infinity'},
            {'amount': '1000000'}, {'amount': ' 1'}, {'amount': 1}, {'version': '1'},
            {'version': 0}, {'order_id': ' '}, {'order_id': 5}, {'status': 'PAID'}]):
            add('normalizer', f'invalid_{i}', [row(**change)], raises=True)
        records = [event('B'), event('A', version=2, cents=77), event('A', version=1)]
        for i, perm in enumerate(itertools.permutations(records)):
            add('ledger', f'permutation_{i}', [list(perm)],
                {'orders': [event('A', version=2, cents=77), event('B')], 'conflicts': []})
        add('ledger', 'status_conflict', [[event(), event(status='refunded')]], {'orders': [], 'conflicts': ['A']})
        add('report', 'negative_net', [{'orders': [event(cents=90, status='refunded')], 'conflicts': []}],
            dict(paid_orders=0, refunded_orders=1, paid_cents=0, refund_cents=90, net_cents=-90, conflict_orders=0))
    return out


def exact(actual, expected):
    """Python equality treats True as 1; the contract requires actual integers."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(exact(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def evaluate(folder, group='all', holdout=False):
    hashes = {f: digest(folder / f) for f in FILES}
    env = load(folder)
    def pipeline(rows):
        normalized = []
        for item in rows:
            try:
                normalized.append(env['normalize_order'](item))
            except ValueError:
                pass
        return env['summarize'](env['build_ledger'](normalized))
    funcs = dict(normalizer=env['normalize_order'], ledger=env['build_ledger'],
                 report=env['summarize'], integration=pipeline)
    results = []
    for case in cases(holdout):
        if group != 'all' and case['group'] != group:
            continue
        args = copy.deepcopy(case['args'])
        before = copy.deepcopy(args)
        try:
            actual = funcs[case['group']](*args)
            passed = not case['raises'] and exact(actual, case['expected']) and exact(args, before)
            if case['group'] == 'ledger' and isinstance(actual, dict):
                passed = passed and all(x is not y for x in actual.get('orders', []) for y in args[0])
            result = dict(actual=actual, passed=passed)
        except Exception as exc:
            result = dict(error=type(exc).__name__, passed=case['raises'] and type(exc) is ValueError and exact(args, before))
        results.append({'name': case['name'], 'group': case['group'], 'expected': 'ValueError' if case['raises'] else case['expected'], **result})
    return dict(group=group, holdout=holdout, hashes=hashes, evaluator_sha=digest(__file__),
                count=len(results), passed=all(x['passed'] for x in results),
                failures=[x for x in results if not x['passed']])


if __name__ == '__main__':
    try:
        result = evaluate(Path(sys.argv[1]), sys.argv[2], '--holdout' in sys.argv)
    except Exception as exc:
        result = {'passed': False, 'load_error': type(exc).__name__, 'detail': str(exc)}
    print(json.dumps(result, ensure_ascii=False, default=lambda value: '<' + type(value).__name__ + '>'))
