"""A single public schedule case: same facts, three information arrangements."""
import argparse
import copy
import json
import re
from pathlib import Path
import sys
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'shared'))
from chat import Session,save
HERE=Path(__file__).resolve().parent


def time_text(minutes, twelve=False):
    h,m=divmod(minutes,60)
    if twelve:return f'{h%12 or 12:02d}:{m:02d} '+('AM' if h%24<12 else 'PM')
    return f'{h:02d}:{m:02d}'


def views(data):
    common={'meeting_minutes':data['duration'],'search_window_utc':[
        time_text(data['search_start_utc']),time_text(data['search_end_utc'])],
        'start_step_minutes':data['tick'],'goal':'最早的全员共同空闲时段；输出 UTC 开始时间。区间左闭右开。'}
    def group(ids,offset,twelve):
        return {'timezone':f'UTC{offset//60:+d}', 'busy':[
            {'name':data['names'][i], 'intervals':[[time_text(a+offset,twelve),time_text(b+offset,twelve)]
             for a,b in data['participants_busy_utc'][i]]} for i in ids]}
    return common,group(range(data['n']),0,False),group(data['ids1'],-480,True),group(data['ids2'],480,False)


def starts(data):
    return range(data['search_start_utc'], data['search_end_utc'] - data['duration'] + 1, data['tick'])


def conflicts(data, start):
    return [(i, a, b) for i, busy in enumerate(data['participants_busy_utc'])
            for a, b in busy if start < b and start + data['duration'] > a]


def earliest(data):
    return next((time_text(t) for t in starts(data) if not conflicts(data, t)), None)


def solve(data,condition,ask):
    common,full,a,b=views(data)
    answer_rule='返回 start_utc (HH:MM；无解为 null) 与 explanation。核对全部已知参与者的忙碌区间。'
    if condition=='team':
        msg=ask('成员甲','你只持有部分人的日程。将其换算为 UTC，告知成员乙这些人的共同可行时段及限制。'
                '不要臆测另一组的安排。返回 message 字符串。',{'task':common,'your_schedule':a})
        if not isinstance(msg.get('message'),str):raise ValueError('Missing member message')
        return ask('成员乙','结合自己的日程与成员甲的消息求全员最早空闲时间。'+answer_rule,
                   {'task':common,'your_schedule':b,'message_from_a':msg['message']})
    materials={'task':common,'schedules':[full] if condition=='solo_full' else [a,b]}
    initial=ask('单体初答',answer_rule,materials)
    return ask('单体复核','重新核对日程与初答，必要时修正。'+answer_rule,{**materials,'initial_answer':initial})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--condition',choices=['all','solo_full','solo_split','team'],default='all')
    p.add_argument('--variant',choices=['original','changed','both'],default='original')
    action = p.add_mutually_exclusive_group()
    action.add_argument('--run',action='store_true')
    action.add_argument('--check-start', metavar='HH:MM', help='本地核对一个拟议 UTC 开始时间及双方各自可见的冲突')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    case=json.loads((HERE/'case.json').read_text(encoding='utf8'))
    conditions=['solo_full','solo_split','team'] if args.condition=='all' else [args.condition]
    variants=['original','changed'] if args.variant=='both' else [args.variant]
    if args.check_start is not None:
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', args.check_start):
            p.error('请以 HH:MM 填写 UTC 时间')
        h, m = map(int, args.check_start.split(':'))
        start = h * 60 + m
        for variant in variants:
            data = case[variant]
            if start not in starts(data):
                p.error('该开始时间不在搜索窗口内或未对齐会议步长')
            print(('原日程' if variant == 'original' else '修改后') +
                  f" · UTC {args.check_start}–{time_text(start + data['duration'])}")
            busy = conflicts(data, start)
            for label, ids in [('甲', data['ids1']), ('乙', data['ids2'])]:
                overlaps = [f"{data['names'][i]} {time_text(a)}–{time_text(b)}"
                            for i, a, b in busy if i in ids]
                print(f"{label}组：" + ('、'.join(overlaps) if overlaps else '可参加'))
            print('全员可参加' if not busy else '有时间冲突')
        return
    cap=2*len(conditions)*len(variants)
    if not args.run:
        print(json.dumps({'conditions':conditions,'variants':variants,'requests':cap,
            'inputs':{v:views(case[v]) for v in variants}},ensure_ascii=False,indent=2));return
    out=args.output or HERE/'runs'/uuid4().hex[:10]
    session=Session(out,cap)
    save(out/'case.json',case)
    results=[]
    try:
        for variant in variants:
            for condition in conditions:
                data=copy.deepcopy(case[variant])
                answer=solve(data,condition,session.call)
                expected=earliest(data)
                row={'variant':variant,'condition':condition,'answer':answer,'expected_utc':expected,
                     'valid_format':'start_utc' in answer,
                     'correct':'start_utc' in answer and answer['start_utc']==expected}
                results.append(row);save(out/f'{variant}-{condition}.json',row)
    except Exception as error:
        save(out/'summary.json',{'status':'failed','partial_results':results,'error_type':type(error).__name__,**session.usage()})
        raise SystemExit('Experiment stopped; no automatic retries; partial results retained.') from None
    save(out/'summary.json',{'status':'completed','results':results,**session.usage(),
        'boundary':'One case (or a paired constraint change), equal request caps, not equal token cost or paper replication.'})
    print(json.dumps({'output':str(out),'results':results,**session.usage()},ensure_ascii=False))


if __name__=='__main__':main()
