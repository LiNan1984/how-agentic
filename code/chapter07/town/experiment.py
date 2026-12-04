"""The three numbered experiments share one town and one journey ledger."""
import argparse
from pathlib import Path
from engine import Journey, new_journey


def run_experiment(number, root, journey_id=None, choice=None):
    root = Path(root).resolve()
    if number != '7-1' and not journey_id:
        raise ValueError('请用 --journey 指定上一实验的旅程编号')
    if journey_id:
        path = (root/journey_id).resolve()
        if path.parent != root or not (path/'state.json').exists():
            raise ValueError('请指定本运行目录中已有的旅程编号')
        journey = Journey(path)
    else:
        journey = new_journey(root)
    allowed = {'7-1': ['arrival','reuse'], '7-2':['workshop'], '7-3':['choice']}[number]
    targets = {'7-1':'workshop', '7-2':'choice', '7-3':'finale'}
    if journey.state['stage'] == targets[number]:
        print('这一实验已完成；已有记录保留，不重复调用。')
        return journey
    if journey.state['stage'] not in allowed:
        raise ValueError('当前旅程不在这个实验的阶段，请按 7-1、7-2、7-3 顺序继续')
    if number == '7-3' and choice not in ('quiet','story'):
        raise ValueError('请选择 --choice quiet 或 --choice story，确认图书馆用途')
    print('旅程编号：'+journey.path.name, flush=True)
    while journey.state['stage'] in allowed:
        journey.advance(choice)
        print('阶段：'+journey.state['stage'], flush=True)
    return journey


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('experiment', choices=['7-1','7-2','7-3'])
    parser.add_argument('--data', type=Path, default=Path(__file__).resolve().parent/'runs')
    parser.add_argument('--journey')
    parser.add_argument('--choice', choices=['quiet','story'])
    args = parser.parse_args()
    run_experiment(args.experiment,args.data,args.journey,args.choice)
