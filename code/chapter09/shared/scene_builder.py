"""Build the food-serving scene with SAPIEN and pinned RoboTwin assets.

Geometry, camera, object sampling and drive parameters follow RoboTwin's
place_burger_fries task and aloha-agilex config (commit ea8b21121ebb3cd201ff5b3fe361944ac94eda3f).
The native adapter uses joint drives and PhysX contacts. It never attaches
food to grippers or teleports food to a target. The task's official evaluation
runner uses a different trajectory controller; see SOURCES.md.
"""
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image
import sapien
import yaml


def build_scene(assets, seed=0, raytracing=False, denoiser='none'):
    sapien.render.set_log_level('warn')
    if raytracing:
        sapien.render.set_camera_shader_dir('rt')
        sapien.render.set_ray_tracing_samples_per_pixel(16)
        sapien.render.set_ray_tracing_path_depth(8)
        sapien.render.set_ray_tracing_denoiser(denoiser)
    scene = sapien.Scene()
    scene.set_timestep(1/250)
    scene.add_ground(0)
    scene.default_physical_material = scene.create_physical_material(.5,.5,0)
    scene.set_ambient_light([.5,.5,.5])
    scene.add_directional_light([0,.5,-1],[.5,.5,.5],shadow=True)
    for x in [-1,1]: scene.add_point_light([x,0,1.8],[1,1,1],shadow=True)

    def box(name, position, size, color):
        b = scene.create_actor_builder()
        b.add_box_collision(half_size=size)
        b.add_box_visual(half_size=size, material=color)
        b.set_initial_pose(sapien.Pose(position))
        return b.build_static(name)

    box('table',[0,0,.715],[.6,.35,.025],[1,1,1])
    box('wall',[0,1,1.5],[3,.6,1.5],[1,.9,.9])
    config = yaml.safe_load((assets/'embodiments/aloha-agilex/config.yml').read_text())
    loader = scene.create_urdf_loader()
    loader.fix_root_link = True
    robot = loader.load(str(assets/'embodiments/aloha-agilex'/config['urdf_path']))
    print('Loaded robot URDF',flush=True)
    robot.set_root_pose(sapien.Pose(config['robot_pose'][0][:3],config['robot_pose'][0][3:]))
    joints = robot.get_active_joints()
    joint_index = {j.name:i for i,j in enumerate(joints)}
    for joint in joints: joint.set_drive_property(stiffness=1000,damping=200)
    initial = np.zeros(len(joints),dtype=np.float32)
    for name in ['fl_joint7','fl_joint8','fr_joint7','fr_joint8']:
        initial[joint_index[name]] = .045
    robot.set_qpos(initial)
    for joint, value in zip(joints,initial): joint.set_drive_target(float(value))

    def apply(action):
        target = robot.get_qpos().copy()
        for arm, offset in [('fl',0),('fr',7)]:
            for j in range(6): target[joint_index[f'{arm}_joint{j+1}']] = action[offset+j]
            gripper = -.01+float(np.clip(action[offset+6],0,1))*.055
            for j in (7,8): target[joint_index[f'{arm}_joint{j}']] = gripper
        for joint, value in zip(joints,target): joint.set_drive_target(float(value))
        robot.set_qf(robot.compute_passive_force(gravity=True,coriolis_and_centrifugal=True))

    camera = scene.add_camera('cam_high',640,480,math.radians(37),.1,100)
    basis = np.eye(4)
    basis[:3,:3] = np.stack([[0,.6,-.8],[-1,0,0],[0,.8,.6]],axis=1)
    basis[:3,3] = [-.032,-.45,1.35]
    camera.entity.set_pose(sapien.Pose(basis))
    # Match the clean task's RNG consumption before actor placement.
    rng = np.random.RandomState(seed)
    rng.uniform(0,0)
    for _ in range(2): rng.randn(3); rng.uniform(0,0)
    objects, details = {}, {}
    for name, xlim, ylim, quat, n, static in [
        ('008_tray',(0,0),(-.15,-.1),[.706527,.706483,-.0291356,-.0291767],4,True),
        ('006_hamburg',(-.3,-.25),(-.15,-.07),[.5,.5,.5,.5],6,False),
        ('005_french-fries',(.2,.3),(-.15,-.07),[1,0,0,0],2,False)]:
        pos = [rng.uniform(*xlim),rng.uniform(*ylim),rng.uniform(.741,.741)]
        rng.uniform(0,0,3)
        model_id = int(rng.choice(n))
        folder = assets/'objects'/name
        info = json.loads((folder/f'model_data{model_id}.json').read_text())
        b = scene.create_actor_builder()
        b.add_multiple_convex_collisions_from_file(str(folder/'collision'/f'base{model_id}.glb'),scale=info['scale'])
        b.add_visual_from_file(str(folder/'visual'/f'base{model_id}.glb'),scale=info['scale'])
        b.set_initial_pose(sapien.Pose(pos,quat))
        obj = b.build_static(name) if static else b.build(name)
        if not static:
            body = obj.find_component_by_type(sapien.physx.PhysxRigidDynamicComponent)
            body.set_mass(.05)
        objects[name] = obj
        details[name] = {'model_id':model_id,'initial_position':pos,'model_data':info}
        print(f'Loaded {name}, variant {model_id}',flush=True)
    print('Stepping physics',flush=True)
    for _ in range(250):
        robot.set_qf(robot.compute_passive_force(gravity=True,coriolis_and_centrifugal=True))
        scene.step()
    return scene, robot, camera, objects, details, apply

