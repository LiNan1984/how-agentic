"""The town's deterministic rules. No model decides whether delivery passes."""
import copy
import math

PLACES = {
    'square': {'name': '钟楼广场', 'host': '团团', 'line': '灯会的开场交给你啦。热闹可以，电可不能超！'},
    'river': {'name': '萤河岸', 'host': '团团', 'line': '河边的插座少一些，别照搬广场那一套。'},
    'shop': {'name': '阿栗杂货铺', 'host': '阿栗', 'line': '灯笼、座椅、小音箱都在。先点清，再出门。'},
    'library': {'name': '月芽图书馆', 'host': '墨墨', 'line': '我也想参加灯会。不过，热闹可以有不同的样子。'},
}


def mission(number, choice=None):
    settings = {
        1: ('square', 12, 1080, 1110, 100, 3, True, 8, 10, 2),
        2: ('river', 18, 1110, 1140, 50, 2, True, 9, 12, 1),
        3: ('square', 24, 1140, 1170, 75, 3, True, 12, 16, 2),
        4: ('library', 10, 1140, 1170, 45, 0 if choice == 'quiet' else 1,
            choice != 'quiet', 6, 8, 1),
    }
    place, guests, start, end, power, volume, sound, lanterns, chairs, speakers = settings[number]
    return {'id': f'm{number}', 'place': place, 'title': ['广场试灯', '河岸接力', '灯会开场', '图书馆的灯光'][number-1],
            'request': {'guests': guests, 'start': start, 'end': end, 'sound_required': sound},
            'venue': {'capacity': 30, 'open': start-15, 'close': end+15, 'power_limit': power, 'volume_limit': volume},
            'inventory': {'lanterns': lanterns, 'chairs': chairs, 'speakers': speakers},
            'choice': choice if number == 4 else None,
            'rules': ['每 4 位来宾至少 1 盏灯笼（向上取整）', '每 2 位来宾至少 1 把椅子（向上取整）',
                      '灯笼每盏 2W，音箱每个 30W；总功率不得超过场地上限',
                      '要求扩音时至少 1 个音箱；有音箱时音量至少 1，无音箱时音量为 0',
                      '音量不得超过场地上限；人数、起止时刻须与任务完全一致',
                      '数量为非负整数，不超过本批库存；人数不能超过场地容量，活动须在开放时间内'],
            'shipment_note': '这是本场活动单独领取的一批物资，不占用其他场地已领取的物资。'}


def check_plan(plan, task):
    errors = []
    fields = ('guests', 'start', 'end', 'lanterns', 'chairs', 'speakers', 'volume')
    if not isinstance(plan, dict):
        return {'ok': False, 'errors': ['方案必须是对象']}
    if any(type(plan.get(k)) is not int or plan[k] < 0 for k in fields):
        return {'ok': False, 'errors': ['人数、时间、数量、音量必须是非负整数，且字段完整']}
    r, v, stock = task['request'], task['venue'], task['inventory']
    if plan.get('place') != task['place']:
        errors.append('场地不符')
    for key in ('guests', 'start', 'end'):
        if plan[key] != r[key]:
            errors.append(f'{key} 与任务不符')
    if plan['guests'] > v['capacity'] or plan['start'] < v['open'] or plan['end'] > v['close'] or plan['end'] <= plan['start']:
        errors.append('人数或开放时间不符')
    for key in ('lanterns', 'chairs', 'speakers'):
        if plan[key] > stock[key]:
            errors.append(f'{key} 超出库存')
    if plan['lanterns'] < math.ceil(plan['guests']/4):
        errors.append('灯笼不足')
    if plan['chairs'] < math.ceil(plan['guests']/2):
        errors.append('椅子不足')
    if r['sound_required'] and plan['speakers'] < 1:
        errors.append('本场需要音箱')
    if (plan['speakers'] > 0 and plan['volume'] < 1) or (plan['speakers'] == 0 and plan['volume'] != 0):
        errors.append('音箱与音量不匹配')
    if plan['volume'] > v['volume_limit']:
        errors.append('音量超过场地要求')
    watts = plan['lanterns']*2 + plan['speakers']*30
    if watts > v['power_limit']:
        errors.append('功率超过场地上限')
    return {'ok': not errors, 'errors': errors, 'watts': watts}


def sample_plan(task):
    """Only for checker tests, never supplied as an agent's solution."""
    r = task['request']
    return {'place': task['place'], 'guests': r['guests'], 'start': r['start'], 'end': r['end'],
            'lanterns': math.ceil(r['guests']/4), 'chairs': math.ceil(r['guests']/2),
            'speakers': int(r['sound_required']), 'volume': int(r['sound_required'])}


def checker_cases():
    cases = []
    for number, choice in [(1, None), (2, None), (3, None), (4, 'quiet'), (4, 'story')]:
        task = mission(number, choice)
        good = sample_plan(task)
        cases.append((f'{number}-{choice}-valid', good, task))
        for key, value in [('lanterns', 0), ('chairs', 0), ('volume', 4), ('place', 'nowhere'),
                           ('speakers', 4), ('start', 0), ('guests', 99), ('end', good['end']+1)]:
            bad = dict(good, **{key: value})
            cases.append((f'{number}-{choice}-{key}', bad, task))
    # Boundary conditions include valid full stock, exact watt limit, and missing fields.
    task = mission(3)
    task['venue']['power_limit'] = 42
    cases.append(('exact-power-valid', sample_plan(task), copy.deepcopy(task)))
    task['venue']['power_limit'] = 41
    cases.append(('one-watt-too-few', sample_plan(task), task))
    cases.append(('missing-fields', {}, mission(1)))
    bad = sample_plan(mission(1)); bad['chairs'] = True
    cases.append(('bool-is-not-count', bad, mission(1)))
    return cases
