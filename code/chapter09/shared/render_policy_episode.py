"""Render an existing learned-action trajectory and verify identical final poses.

This creates a presentation video, never a new policy-evaluation score.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import numpy as np
from food_scene import FoodServingScene


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--episode',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--ffmpeg',default='ffmpeg',help='FFmpeg executable name or full path')
    args=p.parse_args()
    encoder=shutil.which(args.ffmpeg)
    if not encoder:
        p.error('FFmpeg was not found; add it to PATH or pass --ffmpeg with its full path.')
    if args.output.exists(): raise RuntimeError('Use a new render directory')
    original=json.loads((args.episode/'result.json').read_text())
    trace=[json.loads(row) for row in (args.episode/'trace.jsonl').read_text().splitlines()]
    # Batch evaluations nest the protocol; interactive runs keep it at the top level.
    protocol=original.get('protocol',original)
    if not trace:
        raise ValueError('This episode has no executed actions to render.')
    args.output.mkdir(parents=True)
    env=FoodServingScene(args.assets,seed=protocol['seed'])
    env.add_observer(960,540)
    substeps=protocol['substeps']
    fps=250/substeps
    path=args.output/'robot-food-serving.mp4'
    log=(args.output/'encoding.log').open('wb')
    proc=subprocess.Popen([encoder,'-hide_banner','-loglevel','error','-nostdin',
        '-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r',str(fps),'-i','pipe:0',
        '-an','-c:v','libx264','-crf','18','-preset','medium','-pix_fmt','yuv420p',
        '-r','30','-movflags','+faststart',str(path)],stdin=subprocess.PIPE,stderr=log)
    frames=0
    def emit(frame):
        nonlocal frames
        proc.stdin.write(frame.tobytes())
        frames+=1
    try:
        initial=env.observer_frame()
        for _ in range(round(fps)): emit(initial)
        for row in trace:
            env.step(row['applied_action'],substeps)
            emit(env.observer_frame())
        for tick in range(250):
            env.physics_tick()
            if (tick+1)%substeps==0: emit(env.observer_frame())
        final=env.grade()
        final_frame=env.observer_frame()
        for _ in range(round(fps*2)): emit(final_frame)
    finally:
        proc.stdin.close()
        status=proc.wait()
        log.close()
    errors={name:float(np.max(np.abs(np.asarray(pos)-original['final_grade']['food_positions_m'][name])))
            for name,pos in final['food_positions_m'].items()}
    report={'purpose':'re-render existing model actions for presentation; not a new policy trial',
            'source_episode':str(args.episode.resolve()),'policy':original['policy'],
            'scene_seed':protocol['seed'],'source_successful':original['successful'],
            'model_requests':0,'actions_from':'preserved applied_action sequence',
            'source_trace_sha256':hashlib.sha256((args.episode/'trace.jsonl').read_bytes()).hexdigest(),
            'final_pose_errors_m':errors,'identical_final_poses':max(errors.values())<1e-5,
            'final_grade':final,'video_frames_before_rate_conversion':frames,
            'input_frames_per_second':fps,'encoding_exit_code':status,
            'video_sha256':hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None}
    (args.output/'render.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if status or not report['identical_final_poses']:
        raise RuntimeError('Render verification failed; do not present as original execution')


if __name__=='__main__':main()
