"""Check the native adapter against a source demonstration, without a policy.

The original images and camera calibration are kept as reference evidence.
A passing replay verifies the adapter and grader, not learned task success.
"""
import argparse
import json
from pathlib import Path
import h5py
import numpy as np
from PIL import Image
from food_scene import FoodServingScene


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--source',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--seed',type=int,default=0)
    args = p.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    env = FoodServingScene(args.assets,seed=args.seed)
    state,images = env.observe()
    result = {'purpose':'adapter and grader validation','model_evaluation':False,'seed':args.seed,
              'source':str(Path(args.source).resolve()),'camera_checks':{}}
    with h5py.File(args.source) as f:
        source_state = np.concatenate([f['state/'+name][0] for name in
            ['left_arm_joint_states','left_ee_joint_states','right_arm_joint_states','right_ee_joint_states']])
        result['initial_command_max_error'] = float(np.max(np.abs(state-source_state)))
        for name,source_name in [('cam_high','cam_head'),('cam_left_wrist','cam_left_wrist'),('cam_right_wrist','cam_right_wrist')]:
            camera = env.cameras[name]
            actual = camera.get_model_matrix()
            expected = f[f'vision/{source_name}/extrinsics_matrix'][0]
            intrinsic = f[f'vision/{source_name}/intrinsic_matrix'][0].copy()
            intrinsic[:2,:] *= 2
            result['camera_checks'][name] = {
                'translation_error_m':float(np.linalg.norm(actual[:3,3]-expected[:3,3])),
                'rotation_matrix_max_error':float(np.max(np.abs(actual[:3,:3]-expected[:3,:3]))),
                'intrinsic_max_error':float(np.max(np.abs(camera.get_intrinsic_matrix()-intrinsic))),
                'source_matrix':expected.tolist(),'native_matrix':actual.tolist()}
            Image.fromarray(images[name]).save(out/f'initial-{name}.png')
        result['initial_grade'] = env.grade()
        action = np.concatenate([f['action/'+name][:] for name in
            ['left_arm_joint_states','left_ee_joint_states','right_arm_joint_states','right_ee_joint_states']],axis=1)
    tracking_errors = []
    arm_indices = [env.indices[n] for n in env.arm_names]
    for index,command in enumerate(action):
        env.step(command)
        tracking_errors.append(float(np.max(np.abs(
            env.robot.get_qpos()[arm_indices]-command[env.arm_columns]))))
        if index in [60,120,180,len(action)-1]:
            _,images = env.observe()
            Image.fromarray(images['cam_high']).save(out/f'replay-{index:03d}.png')
    result['final_grade'] = env.settle()
    result['control_tracking'] = {'max_joint_error_rad':max(tracking_errors),
        'p95_joint_error_rad':float(np.quantile(tracking_errors,.95)),
        'scope':'Measured joint position versus commanded target after each held action'}
    _,images = env.observe()
    Image.fromarray(images['cam_high']).save(out/'final.png')
    result['passed'] = (result['initial_command_max_error']<1e-6
        and all(c['translation_error_m']<.002 and c['rotation_matrix_max_error']<.005
                and c['intrinsic_max_error']<.01 for c in result['camera_checks'].values())
        and not result['initial_grade']['physical_completion']
        and result['final_grade']['completion_confirmed'])
    (out/'audit.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    if not result['passed']: raise RuntimeError('Adapter audit did not pass; inspect preserved evidence')


if __name__=='__main__': main()
