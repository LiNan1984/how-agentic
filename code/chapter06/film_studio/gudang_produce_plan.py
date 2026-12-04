"""Generate only replacement shots, using durations and references from a frozen plan."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from core import WorkspaceLease, save_json
from gudang_resources import resolve_media
from kuaipao_pilot import VideoPilot


def intents(plan_path):
    path = Path(plan_path).resolve()
    plan = json.loads(path.read_text(encoding='utf-8-sig'))
    result = []
    for shot in plan['shots']:
        if shot.get('generation_seconds') is None:
            continue
        seconds = shot['generation_seconds']
        if type(seconds) is not int or not 4 <= seconds <= 15 or seconds < shot['target_seconds']:
            raise ValueError('Invalid requested generation duration for '+shot['id'])
        refs = [resolve_media(path.parent, name) for name in shot['reference_images']]
        if not refs or len(refs) > 9:
            raise ValueError('Invalid reference count')
        result.append(dict(id=shot['id'], generation_seconds=seconds,
                           target_seconds=shot['target_seconds'], references=refs,
                           prompt=shot['video_prompt'], output=path.parent/shot['source_path']))
    return result


def run(plan_path, workdir, action):
    plan_path = Path(plan_path).resolve()
    requests = intents(plan_path)  # Validate every replacement before sending any request.
    if action == 'dry-run':
        return [dict(id=r['id'], generation_seconds=r['generation_seconds'], target_seconds=r['target_seconds'],
                     references=[p.name for p in r['references']], output=r['output'].name) for r in requests]
    workdir = Path(workdir); workdir.mkdir(parents=True, exist_ok=True)
    lease = WorkspaceLease(workdir)
    try:
        if action == 'submit':
            for request in requests:
                if request['output'].exists() and not (workdir/request['id']/'job.json').exists():
                    raise ValueError('素材已存在；直接剪辑复用，或为新版本设置新文件名：'+request['output'].name)
        fingerprint = hashlib.sha256(plan_path.read_bytes()).hexdigest()
        marker = workdir/'plan-lock.json'
        if marker.exists():
            if json.loads(marker.read_text(encoding='utf8'))['plan_sha256'] != fingerprint:
                raise ValueError('Plan changed: retain this run and use a new work directory')
        else:
            save_json(marker, {'plan_sha256':fingerprint,'plan_file':str(plan_path)})
            shutil.copy2(plan_path,workdir/'frozen-plan.json')
        results=[]
        for request in requests:
            folder=workdir/request['id'];pilot=VideoPilot(folder)
            if action=='submit':
                job=pilot.submit(request['references'][0],request['prompt'],
                    seconds=request['generation_seconds'],extra_images=request['references'][1:])
            else:
                job=pilot.read()
                if job['state'] in ('queued','in_progress'):job=pilot.poll()
                if job['state']=='ready_download':job=pilot.download()
            if job['state']=='complete':
                source=folder/job['output'];destination=request['output']
                digest=hashlib.sha256(source.read_bytes()).hexdigest()
                if destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest()!=digest:
                    raise ValueError('Output exists with different content: '+destination.name)
                if not destination.exists():shutil.copy2(source,destination)
                evidence={k:v for k,v in job.items() if k!='video_url'}
                evidence.update(plan_sha256=fingerprint,output=destination.name,target_seconds=request['target_seconds'])
                save_json(destination.with_suffix('.evidence.json'),evidence)
            results.append({'id':request['id'],**{k:job.get(k) for k in ('state','task_id','seconds','error')}})
        return results
    finally:
        lease.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['dry-run','submit','poll'])
    parser.add_argument('--plan',required=True)
    parser.add_argument('--workdir',required=True)
    args=parser.parse_args()
    print(json.dumps(run(args.plan,args.workdir,args.action),ensure_ascii=False))
