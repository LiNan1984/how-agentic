"""Run the frozen scene suite and retain failed episodes in the denominator."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import requests
from write_evaluation_report import write_report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--endpoint',default='http://127.0.0.1:18790')
    p.add_argument('--split',choices=['development','final_test'],default='development')
    p.add_argument('--protocol',default=str(Path(__file__).with_name('evaluation_protocol.json')))
    args=p.parse_args()
    protocol=json.loads(Path(args.protocol).read_text())
    out=Path(args.output)
    if out.exists(): raise RuntimeError('Use a new directory; suite results are not overwritten')
    out.mkdir(parents=True)
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2))
    session=requests.Session()
    session.trust_env=False
    policy=session.get(args.endpoint+'/health',timeout=10).json()
    if not policy.get('weight_sha256'): raise RuntimeError('Policy must report a weight fingerprint')
    identity_fields=('weight_sha256','model_config_sha256','stats_sha256','processor_configs')
    def check_identity():
        current=session.get(args.endpoint+'/health',timeout=10).json()
        for key in identity_fields:
            if current.get(key)!=policy.get(key):
                raise RuntimeError(f'Policy input contract changed during suite: {key}')
    rows=[]
    for seed in protocol[args.split+'_scene_seeds']:
        check_identity()
        folder=out/f'seed-{seed}'
        folder.mkdir()
        command=[sys.executable,str(Path(__file__).with_name('evaluate_closed_loop.py')),
                 '--assets',args.assets,'--output',str(folder),'--endpoint',args.endpoint,
                 '--seed',str(seed),'--steps',str(protocol['max_actions']),
                 '--execute',str(protocol['executed_chunk_length']),
                 '--substeps',str(protocol['physics_substeps_per_action']),
                 '--instruction',protocol['instruction'],
                 '--purpose','heldout' if args.split=='final_test' else 'development']
        with (folder/'console.log').open('w') as f:
            completed=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT)
        report_path=folder/'result.json'
        report=json.loads(report_path.read_text()) if report_path.exists() else {}
        row={'seed':seed,'successful':bool(report.get('successful',False)),
             'exit_code':completed.returncode,'error':report.get('error'),
             'steps':report.get('steps'),'calls':report.get('model_calls'),
             'grade':report.get('final_grade'),'report':str(report_path)}
        if completed.returncode and not row['error']: row['error']='Process failed; inspect console.log'
        rows.append(row)
        summary={'split':args.split,'policy':policy,'completed':len(rows),
                 'planned':len(protocol[args.split+'_scene_seeds']),
                 'successes':sum(r['successful'] for r in rows),'episodes':rows,'updated_at':time.time(),
                 'official_benchmark':False}
        (out/'summary.json').write_text(json.dumps(summary,indent=2))
        write_report(out,summary)
        print(json.dumps({'seed':seed,'success':row['successful'],'error':row['error'],
                          'completed':len(rows),'successes':summary['successes']}),flush=True)
        # Infrastructure errors are not silently turned into method failures.
        if completed.returncode: raise RuntimeError('Scene execution failed; preserve and diagnose before continuing')
        check_identity()


if __name__=='__main__':main()
