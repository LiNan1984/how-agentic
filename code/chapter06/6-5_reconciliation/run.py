"""Baseline by default; solo/team require --live and explicit environment settings."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from lab import HERE, execute, test_workspace


def restore_merge(output):
    import sys
    sys.path.insert(0, str(HERE.parents[1]))
    from materials import resource_path
    history = resource_path('chapter06/6-5_reconciliation/recorded_cases/team_live_02')
    receipt = json.loads((history/'after_merge.json').read_text(encoding='utf8'))
    sources = {'normalizer.py': history/'work/normalizer/normalizer.py',
               'ledger.py': history/'work/ledger/ledger.py', 'report.py': HERE/'fixtures/report.py'}
    files = {name: path.read_bytes() for name, path in sources.items()}
    for name, content in files.items():
        # Source checkouts may translate line endings. Restore the exact archived bytes.
        lf = content.replace(b'\r\n', b'\n')
        expected = receipt['hashes'][name]
        for candidate in (content, lf, lf.replace(b'\n', b'\r\n')):
            if hashlib.sha256(candidate).hexdigest() == expected:
                files[name] = candidate
                break
        else:
            raise ValueError(f'{name} 与当时的合并版本不符')
    output.mkdir(parents=True, exist_ok=False)
    for name, content in files.items():
        (output/name).write_bytes(content)


def check_work(folder, acceptance=False):
    report = test_workspace(folder, holdout=acceptance)
    if 'count' not in report:
        raise SystemExit(f'检查未完成：{report}')
    print(f"{folder.resolve()} · 通过 {report['count'] - len(report['failures'])}/{report['count']}")
    for failure in report['failures']:
        print(f"  {failure['group']} / {failure['name']}")
        actual = failure.get('actual', failure.get('error'))
        expected = failure['expected']
        if isinstance(actual, dict) and isinstance(expected, dict):
            for key, value in expected.items():
                if key not in actual or type(actual[key]) is not type(value) or actual[key] != value:
                    print(f"    {key}：实际 {actual.get(key, '缺失')}，预期 {value}")
        else:
            print(f"    实际 {actual}，预期 {expected}")
    return report['passed']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['baseline', 'merge', 'solo', 'team'])
    parser.add_argument('--check-work', type=Path, help='检查修订后的本地工作副本')
    parser.add_argument('--acceptance', action='store_true', help='同时运行扩展验收样例，与 --check-work 配合')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--inject-stale', action='store_true')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.check_work is not None:
        if args.mode or args.output or args.plan or args.live or args.inject_stale:
            parser.error('--check-work 只读取已有工作副本，可与 --acceptance 配合')
        if not args.check_work.is_dir():
            parser.error('工作副本目录不存在')
        raise SystemExit(0 if check_work(args.check_work, args.acceptance) else 1)
    if args.acceptance:
        parser.error('--acceptance 需要指定 --check-work')
    args.mode = args.mode or 'baseline'
    if args.mode == 'merge':
        if args.live or args.inject_stale or args.plan:
            parser.error('merge 从已有团队交付恢复三份文件并在本地检查')
        out = args.output or HERE/'runs'/('merge_' + uuid.uuid4().hex[:10])
        if out.exists():
            parser.error('请选择新目录，以保留已有工作')
        restore_merge(out)
        check_work(out)
        return
    if args.mode != 'baseline' and not args.live:
        parser.error('solo/team call a real model; add --live after configuring credentials')
    if args.mode == 'baseline' and (args.live or args.inject_stale):
        parser.error('baseline only evaluates the supplied faulty files')
    if args.plan:
        print(json.dumps({'mode': args.mode, 'model_call_cap': 48 if args.live else 0,
                          'max_output_tokens_per_call': 2200, 'member_turn_cap': 18,
                          'test_timeout_seconds': 4, 'network_retries': 0}, indent=2))
        return
    out = args.output or HERE/'runs'/(args.mode + '_' + uuid.uuid4().hex[:10])
    result = execute(args.mode, out, args.inject_stale)
    print(json.dumps({'output': str(out.resolve()), **{k: result.get(k) for k in [
        'mode','workflow_completed','final_passed','final_test_count','model_requests',
        'applied_patches','stale_patch_rejections','error']}}, ensure_ascii=False, indent=2))
    if args.mode != 'baseline' and not (result['workflow_completed'] and result['final_passed']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
