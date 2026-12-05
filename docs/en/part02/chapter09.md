# Chapter 9 Embodied Agents

One burger, one order of fries, two robotic arms. Placing them onto a tray is an effortless everyday motion for a person, yet for a robot every step requires continuous judgment: whether the gripper is aligned, whether the food has actually been lifted, whether it might slip during transit, and whether it rests steadily on the tray after release. Each action alters the physical scene in real time, and the altered scene in turn dictates what must happen next.

The agents examined in earlier chapters operate primarily within conversation, code, and business software environments. Once an agent enters physical space and becomes a system controlling robotic motion, it must connect instruction understanding, environmental perception, and mechanical control into a single loop. It cannot merely predict the next action; it must also confront the real physical consequences of its previous move—an object may have been nudged out of place, or an expected grasp may never have happened at all.

This chapter builds that progression around the "Robot Snack Shop" project. We begin by clarifying the scope of embodied intelligence and where tray-plating sits within it, then get hands-on experience with bimanual manipulation. Next, we unpack the four core components supporting the system—observation and action interfaces, demonstration learning, closed-loop execution, and evaluation-driven iteration—before extending the Robot Snack Shop with a practical "missed-grasp alert" feature.

## 9.1 Embodied Intelligence and the Design of the Robot Snack Shop

### 9.1.1 From Understanding an Environment to Changing It

<strong>Embodied intelligence</strong> studies how an agent perceives its environment through a physical body, takes action, and completes tasks in response to the resulting environmental changes. Here, the "body" consists of two core classes of components: sensors that gather external information, and mechanisms that execute physical motion. Cameras capture visual observations, while robotic arms and grippers change the spatial positions of objects. Physical morphology determines both what an agent can observe and how it can intervene in the world.<sup>[1]</sup>

Along a concrete task, the core pipeline of an embodied agent can be divided into perception, decision-making, and control. Perception extracts environmental state—such as the relative positions of food items and the tray—from cameras and other sensors. Decision-making plans the next action based on the task goal and current observation. Control translates those action commands into actual motion of mechanical joints. Once the mechanism starts moving, object positions, contact states, and visual occlusions all shift, forcing fresh observations back into the decision loop. Learning and evaluation run across this entire cycle, acquiring manipulation skills and measuring system performance respectively.

These capabilities underpin distinct categories of embodied tasks. When a robot delivers an item to another room, it must continuously localize itself and plan a navigable route—a class of tasks known as <strong>navigation</strong>. When a robot places food onto a tray, it must carefully manage object contact, grasping, and release—a class of tasks known as <strong>manipulation</strong>. Complex scenarios frequently combine both, such as moving into a kitchen before picking up tableware. Likewise, the physical form of an embodied agent is not restricted to humanoids: wheeled bases, fixed robotic arms, and legged robots each reflect different physical constraints and application domains.

This chapter focuses on <strong>vision-driven robotic manipulation</strong>: enabling a tabletop dual-arm robot to place a burger and fries onto a tray according to multi-camera images and a text instruction. The system learns a manipulation policy from demonstration data, then verifies execution outcomes using object positions and contact feedback. Mobile navigation, bipedal balance, and physical hardware manufacturing lie outside the scope of this project.

The Robot Snack Shop runs inside a physics simulation environment, where a computer simulates the motion, gravity, friction, and collisions of robotic arms and objects according to mechanics models. Simulation allows us to experience the complete pipeline—observation, training, execution, and evaluation—on ordinary computing hardware without purchasing physical arms. To be clear, simulation offers safe and reproducible verification conditions, but success in simulation does not automatically mean a policy can be deployed directly onto real hardware. Let us first try bimanual plating in this clearly bounded environment before dissecting the system architecture.

### 9.1.2 Serving a Combo Meal Steadily onto the Tray

A burger, a serving of fries, and a tray sit on the table. The Robot Snack Shop aims to control both arms to place both food items onto the tray and open the grippers so the food remains stable inside. Figure 9-1 shows the project interface: the live physical scene occupies the center, and interaction revolves around starting, pausing, and resetting the table layout.

![Dual arms, food items, and tray in the Robot Snack Shop](../../assets/chapter09/zh/01_%E6%9C%BA%E5%99%A8%E4%BA%BA%E5%B0%8F%E9%A3%9F%E9%93%BA-722b8243.jpg)

[Watch the robot plating process](../../assets/chapter09/shared/ch09-food-serving-5e30a90c.mp4)

<em>Figure 9-1 Robot Snack Shop. The model generates actions from camera images, and the robotic arms carry out plating inside the physics simulator.</em>

When watching a complete plating run, pay close attention to the interaction between the grippers and the food: after the gripper closes, does the food actually lift off the table? Once positioned above the tray, does the robot genuinely release its grip? The accompanying video is re-rendered from an action sequence generated by an actual model inference run, preserving the full action order and scene progression for continuous inspection.

After starting the project according to the [Robot Snack Shop User Guide](../../../code/chapter09/food_shop/README.md), you can launch a plating run directly, pause at any moment to zoom in on gripper details, and resume from the exact same state. On a first run, load the provided fine-tuned checkpoint; later, you can train your own version with the same codebase. The panoramic view displayed by default is solely for human observation—at every decision step, the model actually reads images from a head camera and two wrist-mounted cameras. Switching among these three robot views makes it immediately clear why some locations are plainly visible while others are occluded by the arms or the food itself.

The physics simulator computes joint forces, object contacts, and collision responses in real time. A food item leaves the table only through genuine friction created when the two fingers clamp onto it; the program does not snap or attach food to the hand simply because a "grasp" command was issued. For that reason, a missed grasp is just as instructive to observe: the arm may proceed normally through lifting and moving toward the tray while the burger stays motionless on the table.

The Robot Snack Shop reuses the plating task definition, robot model, and public demonstration dataset from <strong>RoboTwin</strong>, a data-generation and benchmarking platform for bimanual robotic manipulation that provides reproducible objects, scenes, and task setups.<sup>[2]</sup> On top of those assets, this chapter builds an independent model inference service, physics execution engine, and interactive web interface. The policy model runs inference locally, so the entire plating workflow requires no cloud LLM API calls.

### 9.1.3 Four Core Designs of the Robot Snack Shop

Turning tray plating into a runnable, verifiable system requires four tightly linked designs: observation and action interfaces, demonstration learning, closed-loop execution, and evaluation and improvement. Together they answer four fundamental questions: what data the model reads and writes, where motion capability comes from, how the runtime responds to feedback, and how we verify and iterate on the system objectively.

The first design is the <strong>observation and action interface</strong>. The three camera images, task instruction, and robot state must be packaged into model inputs under a strict convention, and the numeric vectors returned by the model must map precisely to the intended mechanical joints and grippers. Simply swapping the left and right camera feeds scrambles the spatial relationships the model sees. Section 9.2 clarifies these data contracts and validates the interface directly using a known demonstration sequence.

The second design is <strong>demonstration learning</strong>. Once the interface is fixed, the model must learn what motion to execute given the current scene. Continuing the terminology from Chapter 8, a model that selects actions from current observations is called a policy; the Robot Snack Shop uses <strong>SmolVLA</strong> as its policy model.<sup>[3]</sup> Section 9.3 breaks a full demonstration into standard training samples, explains how continuous actions are generated, and shows how to adapt a pretrained model to this dual-arm robot.

The third design is <strong>closed-loop execution</strong>. Even when the model issues a reasonable grasp action, a deviation of a few millimeters can leave the food sitting on the table; fresh observations after physical execution must therefore flow back into subsequent decisions. Section 9.4 connects the trained policy back to the physics simulator, examining when to re-observe, how many steps to execute per prediction, and how to pause or terminate when something goes wrong.

The fourth design is <strong>evaluation and improvement</strong>. Watching the arms move from start to finish does not guarantee that a combo meal has been properly plated. Section 9.5 translates plating requirements into three programmatic acceptance criteria—position, release, and stability—then compares checkpoints under identical scenes and pinpoints where failures occur to guide the next round of improvement.

Figure 9-2 summarizes how these four designs work together. Rather than a one-pass linear pipeline, the interface contract governs both demonstration data preparation and online execution, demonstration learning produces a policy that cycles continuously between observation and action at runtime, and the evaluation module inspects real execution outcomes to guide subsequent data collection or code changes (feedback from a single online run does not automatically rewrite model weights).

![Observation and action interfaces govern both learning and execution, while physical execution results drive evaluation and improvement](../../assets/chapter09/zh/02_%E5%B0%8F%E9%A3%9F%E9%93%BA%E7%9A%84%E5%9B%9B%E9%A1%B9%E8%AE%BE%E8%AE%A1-45442087.png)

<em>Figure 9-2 Four core designs of the Robot Snack Shop. The interface standardizes input and output semantics, demonstrations train the policy, execution forms the observe-and-act loop, and evaluation guides subsequent improvements.</em>

These four designs can be tested independently as modules yet must operate seamlessly as a whole. An interface mismatch prevents a well-trained policy from functioning properly, while failure modes exposed during execution reveal which kinds of new demonstrations are needed. Section 9.6 further connects observation, execution control, and state checks through the "missed-grasp alert" extension, enabling automatic pauses and user notifications on anomalies.

### 9.1.4 From Task Instructions to Action Values

No matter how naturally a task is phrased, making a robot "place the burger onto the tray" must ultimately translate into concrete motion targets for mechanical joints and grippers. Between high-level instructions and low-level control, a model can intervene at two different levels of abstraction: selecting existing skills, or directly generating action values.

In an architecture that <strong>selects existing skills</strong>, the model outputs high-level commands such as "grasp the burger," while pre-programmed or separately trained controllers handle low-level motions like approaching, closing the gripper, and lifting. <strong>SayCan</strong> exemplifies this approach: it scores each candidate skill on both its semantic relevance to the user's instruction and whether the robot is physically able to succeed at that skill in the current scene.<sup>[4]</sup> For example, if the burger has fallen outside the arm's reachable workspace, the system will not blindly invoke "grasp" even though the skill is semantically appropriate.

In an architecture that <strong>directly generates actions</strong>, the model takes images, robot state, and the task instruction as inputs and predicts motion targets for every joint and gripper end to end. Models that unify vision, language, and robotic action in this way are called <strong>Vision-Language-Action Models (VLAs)</strong>. For instance, <strong>RT-2</strong> discretizes continuous actions into tokens for prediction, whereas SmolVLA—used in the Robot Snack Shop—directly generates continuous action values.<sup>[3,5]</sup>

The Robot Snack Shop follows the second path: feeding three camera images, robot state, and the plating instruction directly into SmolVLA, then handing the predicted numeric actions to the simulator for execution. Section 9.2 dissects this input-output interface in detail.

## 9.2 Observation and Action Interfaces

Examining a single invocation of the policy model, the input comprises multi-view images, a task instruction, and robot state, while the output is a sequence of numeric action values to execute next. This section explains how inputs are assembled, what physical quantities the output numbers represent, and how to validate the entire interface using a known demonstration.

### 9.2.1 Camera Views and Robot State

Switching the "What the robot sees" view in the Robot Snack Shop interface lets you inspect the head, left-wrist, and right-wrist camera feeds one by one. The head camera is mounted above the front of the table, providing an overhead view of the tray and food layout. The left and right wrist cameras are attached near the end of each arm, moving with the arms to supply close-up detail. Note that the view switcher in the UI changes only which feed is displayed to the user; at every step, the policy model simultaneously receives all three images.

Figure 9-3 aligns the physical mounting positions of the three cameras with actual frames captured at the same instant. The head view clearly spans the tray and the food on both sides, whereas the wrist views exhibit noticeable close-range occlusion from the arm hardware itself. Mounting a camera closer to the gripper does not automatically yield a better view; mounting coordinates, orientation angle, and current arm posture jointly determine what is actually visible.

![Fixed head camera, arm-mounted wrist cameras, and the three real camera views captured at the same moment](../../assets/chapter09/zh/03_%E7%9B%B8%E6%9C%BA%E5%AE%89%E8%A3%85%E4%B8%8E%E4%B8%89%E8%B7%AF%E8%A7%82%E5%AF%9F-baa9f385.png)

<em>Figure 9-3 Camera mounts and three-view observations. The top panel illustrates mounting relationships rather than exact coordinates or fields of view; the bottom panel comes from the same playback timestamp and preserves real hardware occlusions in the wrist views.</em>

When configuring a simulation scene, each camera requires a mounting position, orientation, and viewing span. Viewing span is measured by the <strong>field of view (FOV)</strong>: a wider FOV covers a larger area, but each object occupies fewer pixels in the image. All three cameras in the Robot Snack Shop use a resolution of 640 × 480 pixels and a vertical FOV of 37°. The head camera remains fixed, while the poses of the two wrist cameras update dynamically with the arm links to which they are attached. If the gripper repeatedly drifts out of the image border, adjust camera orientation first; if the gripper is visible but surrounding food falls outside the frame, inspect mounting distance and FOV. All of these parameters live in the scene configuration script, and after any adjustment you should replay approach, grasp, and placement phases to inspect visibility across the full trajectory.

In addition to visual frames, the model receives a set of numbers describing the robot's own configuration, known as the <strong>robot state</strong>. Typical state vectors list joint angles, joint velocities, and gripper openness in a fixed order. They supply proprioceptive information about the robot's own body—such as how wide a gripper is open—rather than object labels or food coordinates.

Pay special attention to the fact that different demonstration datasets define "state" differently. The public demonstrations used in this chapter record the <strong>previous joint and gripper control targets</strong> as the state input, and the Robot Snack Shop follows that convention strictly: six joint target angles plus one gripper target for the left arm, and the same seven numbers for the right arm, totaling 14 values. For instance, if the previous command instructed the gripper to close, the state vector stores that closed target even if the fingers are physically propped open by the burger. Actual joint angles, contact forces, and object motion inside the physics simulator are read separately by the outcome checker. Figure 9-4 contrasts "control target state" with "actual physical state."

![Gripper close target feeds into the next state input, while actual physical state after food props open the fingers is used for outcome checking](../../assets/chapter09/zh/04_%E7%9B%AE%E6%A0%87%E4%B8%8E%E5%AE%9E%E9%99%85%E7%8A%B6%E6%80%81-9280edff.png)

<em>Figure 9-4 Target versus actual state. Taking the gripper component as an example, 0 represents a close target, yet the fingers may be propped open by food. In this project, the state input stores the target, while outcome verification reads actual motion and contact.</em>

The snippet below shows how the three camera images, state vector, and task instruction are assembled into a single observation. Here, `capture` grabs the current frame from the named camera, and `last_applied_target` stores the previous control target after joint-limit clamping. Physics stepping stays paused while assembling the observation so that all three images and the state vector align to the exact same physical timestamp:

```python
observation = {
    # Provide all three camera views, control state, and task instruction at each decision
    "images": {
        "head": capture("cam_high"),
        "left_wrist": capture("cam_left_wrist"),
        "right_wrist": capture("cam_right_wrist"),
    },
    "state": last_applied_target.copy(),  # 7 values for left arm, 7 for right arm
    "instruction": "Place the burger and fries onto the tray",
}
```

Camera identifiers, state definitions, and component ordering must match identically between training and inference deployment. Even if the array length remains 14, swapping the left and right wrist camera feeds or substituting measured joint angles for target angles shifts the model's input distribution out of alignment.

### 9.2.2 Joint Targets and End-Effector Actions

Once the gripper hovers above the burger and prepares to descend and close, software can express that motion command in two fundamentally different ways: specifying the target angle for every joint directly, or specifying the target spatial position and orientation of the gripper tip. Both describe the same physical motion, yet they entail different computations inside the control stack.

Consider joint targets first. A robotic arm consists of rigid links joined sequentially by rotatable joints; once every joint angle is specified, the spatial posture of the entire arm is uniquely determined. Each arm in the Robot Snack Shop has six revolute joints, so the model must output six joint target angles together rather than a single abstract "move down" scalar.

The alternative is specifying an end-effector target. Choosing a reference coordinate frame (such as one anchored at the robot base), we specify the gripper's 3D position along with its orientation—together called the <strong>end-effector pose</strong> ("end-effector" refers to the operating tool at the outermost tip of the arm, and "pose" denotes both position and orientation). Given an end-effector target, lower-level software must solve backward for the corresponding joint angles, a computation known as <strong>inverse kinematics</strong>. Figure 9-5 compares the two control representations.

![Joint targets specify individual joint angles directly, whereas end-effector targets specify gripper pose and convert via inverse kinematics](../../assets/chapter09/zh/04_%E5%85%B3%E8%8A%82%E4%B8%8E%E6%9C%AB%E7%AB%AF%E7%9B%AE%E6%A0%87-9e276e78.png)

<em>Figure 9-5 From two target representations to joint motion. The diagram illustrates a simplified two-joint planar arm; each arm in the Robot Snack Shop actually has six joints.</em>

End-effector poses align more closely with human spatial intuition ("move the gripper right above the burger"), but they introduce new engineering issues: some spatial points lie outside the arm's reachable workspace and have no solution, while others correspond to multiple valid joint configurations. Moreover, even when a target configuration is found, verifying that the links will not knock over the tray along the way still requires path planning and collision checking. Choosing an action representation therefore determines which conversions and safety checks downstream control software must perform.

The Robot Snack Shop outputs joint targets plus gripper openness commands directly, all expressed as absolute targets. For example, an output of 0.5 radians for a joint (a standard angular unit where π radians equals 180°) instructs that joint to rotate to an absolute angle of roughly 28.6°, rather than adding 28.6° to its current angle. Relative delta representations instead accumulate predicted increments onto the current position; the two semantics must never be mixed.

Combining six joint targets and one gripper target per arm yields 14 numbers across both arms, arranged in the fixed order shown in Table 9-1. Gripper values of 0 and 1 denote fully closed and fully open respectively, with intermediate values mapping to intermediate openings that are converted into mechanical finger displacements at execution time.

<em>Table 9-1 Meaning of a single action vector in the Robot Snack Shop.</em>

| Action Components | Corresponding Hardware | Numeric Meaning |
| --- | --- | --- |
| Values 1 to 6 | Six joints of left arm | Target angles, in radians |
| Value 7 | Left gripper | 0 = closed, 1 = open |
| Values 8 to 13 | Six joints of right arm | Target angles, in radians |
| Value 14 | Right gripper | 0 = closed, 1 = open |

Using Python's zero-based indexing, we unpack these 14 values as follows (the slice `0:6` covers indices 0 through 5, excluding 6, matching the six joints of the left arm):

```python
# Extract six joint targets and one gripper command per side, matching training order
left_joint_targets = action[0:6]
left_gripper = action[6]
right_joint_targets = action[7:13]
right_gripper = action[13]
```

No single joint angle determines the gripper's spatial position on its own; all six joints must coordinate together. If you later transfer a policy to another robot model, you must re-verify joint ordering, zero-angle definitions, motion limits, and angular units. Having the same array length never guarantees that the components share the same physical meaning.

### 9.2.3 Control Period and Physical Execution

When a joint currently rests at 0.2 radians and a new action commands it to move to 0.5 radians, the control software passes that target to a joint drive, which applies torque to rotate the joint. The Robot Snack Shop runs on the <strong>SAPIEN</strong> physics engine: joint drives compute actuating force from the error between current and target angles while applying angular velocity damping to curb oscillation, and the simulator steps forward in time to solve dynamics and contact collisions.<sup>[6]</sup> Because real physics are simulated, the gripper experiences genuine reaction force upon touching the burger rather than passing through the object to snap shut instantaneously.

When an action vector enters the execution function, the program checks that its length is 14 and that every entry is finite, clamps components to mechanical joint limits, converts gripper openness commands to finger displacements, and holds those targets while advancing the physics simulation:

```python
def execute_action(action):
    # Validate action first, then clamp targets to mechanical joint limits
    require_shape(action, length=14)
    require_finite(action)                # Reject NaN, infinity, and other invalid values
    target = constrain_to_joint_limits(action)
    set_drive_targets(map_gripper_commands(target))

    for _ in range(15):
        advance_physics(dt=1 / 250)       # Compute motion, collisions, and contact

    return read_joint_and_object_states()
```

Two distinct timescales appear in this code: the physics engine solves mechanics every 1/250 s, yet the controller holds the same set of targets across 15 consecutive physics substeps before advancing to the next action target. Each action target thus corresponds to 0.06 s of simulated time. By the end of those 0.06 s, a mechanical joint may not have fully reached its target angle. If you casually shorten the hold count from 15 to 5, targets switch three times as fast; the arm may pivot toward the next target before approaching the previous one, and the gripper may fail to clamp firmly onto the food.

Consequently, the true physical duration of a single action is governed by the control-loop parameters and cannot be inferred from the playback frame rate of a rendered video. The Robot Snack Shop fixes this control period identically across replay and model evaluation. Furthermore, joint-angle limits only keep each joint within its individual mechanical travel range; they do not provide whole-body collision protection. Even when every joint angle is legal, arm links can still strike the table or tray during motion.

### 9.2.4 Checking the Interface with a Demonstration

Before spending compute to train a model, validate the robot interface directly by feeding an existing demonstration sequence into `execute_action`. Because the input actions are completely deterministic, if the left gripper fails to close as expected you can immediately attribute the bug to action index mapping or drive configuration instead of guessing whether a trained model predicted poorly.

During replay verification, inspect three layers in sequence: first confirm which arm the issued target commands to move and how gripper openness changes; second check whether the physical joints track the target; third verify whether the food responds with contact, lift, and placement. If targets are right but joints lag behind, look at drive parameters or the control period. If joints move accurately yet miss the food, check whether the initial table layout matches that specific demonstration.

> <strong>[Experiment 9-1: Wiring a Demonstration into the Robot.](../../../code/chapter09/9-1_robot_interface/README.md)</strong>
>
> Feed a public plating demonstration into the Robot Snack Shop, compare the initial frames across all three cameras, and replay the dual-arm motions. Pick a segment where the gripper closes and lifts, linking the numeric gripper values, physical joint movement, and food displacement to explain how a grasp unfolds.
>
> Modify one gripper target in simulation, predict which hand will respond, and verify in the rendered view. After restoring the original action, continue observing placement and release. Only when numbers and physical motion correspond cleanly does the action interface have an unambiguous meaning.
>
> See the accompanying [Experiment Guide](../../../code/chapter09/9-1_robot_interface/README.md) for environment setup, replay instructions, and interface inspection.

A clean demonstration replay proves that known actions can execute physically through the interface, yet the robot still cannot decide how to act from new scenes on its own. The next section introduces demonstration learning so the model can map observations to actions.

## 9.3 Demonstration Learning

Replaying a demonstration merely plays back a fixed action sequence in order. To act autonomously from whatever appears on camera, the model must learn what action to produce given a particular observation. Training a policy from paired observation and demonstration action data is called <strong>imitation learning</strong>.<sup>[7]</sup> Accordingly, a robotic demonstration is never just a video recording; it must also record the synchronized state vector, task instruction, and action values at every timestep.

Demonstration data can be collected by human teleoperation or generated automatically in simulation by verified scripted controllers. The Robot Snack Shop uses public plating demonstrations from RoboTwin: a scripted simulation task completes standard plating and logs the entire rollout, and the policy learns the observation-to-action mapping from those logs.<sup>[2]</sup> Below, we examine how training samples are sliced from trajectories, how the pretrained model is structured, how continuous actions are generated, and how fine-tuning and checkpoint selection work.

### 9.3.1 Manipulation Demonstrations and Sample Construction

A full demonstration recording observations and actions in chronological order is called a trajectory. Suppose we extract a training sample at timestep t, as the gripper approaches the burger: the sample input consists of the three camera images, robot state, and task instruction at time t, while the learning target consists of the next 50 consecutive demonstration actions starting at t (`a[t]` through `a[t+49]`). Sliding the sampling timestamp along the trajectory yields many training samples from a single demonstration, as shown in Figure 9-6.

![Slicing 50 actions from t through t+49 paired with the observation at time t to form one training sample](../../assets/chapter09/zh/06_%E6%88%AA%E5%8F%96%E4%B8%80%E4%B8%AA%E8%AE%AD%E7%BB%83%E6%A0%B7%E6%9C%AC-0472d147.png)

<em>Figure 9-6 Extracting a training sample from a demonstration. Inputs come from timestep t, and the action target spans 50 steps from a[t] to a[t+49]; the sampling point need not align with semantic phase boundaries such as grasping or carrying.</em>

These 50 consecutive actions (each containing 14 control values) form an <strong>action chunk</strong>. Predicting an entire chunk at once captures coordinated multi-joint motion over a short horizon. <strong>Action Chunking with Transformers (ACT)</strong> introduced action-chunk prediction into bimanual imitation learning, mitigating the compounding error that plagues single-step frame-by-frame prediction.<sup>[7]</sup> SmolVLA, used in the Robot Snack Shop, likewise learns continuous manipulation through action chunks.

Keep in mind that an action chunk is a fixed-length temporal slice rather than a manually segmented semantic skill like "approach" or "grasp." One chunk may cover only part of approaching the burger, while another may straddle gripper closure and lifting. Moreover, predicting 50 steps during training does not mean all 50 steps must be executed at runtime; Section 9.4 examines when to truncate a chunk and re-observe.

When the sampling timestamp approaches the end of a trajectory—say, only 12 real actions remain—batched tensor training still requires a fixed length of 50. The data loader pads the remaining 38 slots with placeholder values alongside a validity mask marking the first 12 positions as valid and the last 38 as padded. During training, loss is computed strictly over valid positions so the model is never forced to fit meaningless padding.

In addition, joint angles (in radians) and gripper openness (0 to 1) span noticeably different numeric ranges; combining their raw errors directly allows larger-scale components to dominate gradient updates. The Robot Snack Shop therefore subtracts the training-set mean and divides by the training-set standard deviation for every state and action component—a form of normalization called <strong>standardization</strong>, where the standard deviation measures how widely a component typically fluctuates around its mean.

To illustrate the arithmetic (using hypothetical numbers rather than measured joint statistics): if a joint target has a training mean of 0.4 radians and standard deviation of 0.2 radians, a target value of 0.6 radians standardizes to `(0.6 - 0.4) / 0.2 = 1`. At inference time, when the model outputs 1, the runtime reverses the transformation via `1 × 0.2 + 0.4` to recover 0.6 radians. Inference deployment must reuse the exact mean and standard deviation computed on the training set; otherwise, identical model outputs map to completely wrong physical targets.

### 9.3.2 Capabilities of the Pretrained Foundation

Training a policy from a few hundred plating demonstrations does not require teaching the model from scratch to recognize image textures or understand words like "burger" and "tray." Large-scale pretrained models already capture general visual and linguistic representations, so fine-tuning only needs to establish the mapping from visual semantics and proprioceptive state to the specific robot's actions. <strong>OpenVLA</strong> exemplifies this paradigm by pairing a pretrained vision-language model with robot demonstrations and providing a practical fine-tuning recipe for new tasks.<sup>[8]</sup>

SmolVLA in the Robot Snack Shop consists of two parts: a vision-language backbone and an action expert. The backbone encodes the three camera images and task instruction into high-dimensional semantic features, while the action expert fuses those features with the 14-dimensional robot state to generate continuous action chunks (here, "expert" refers to the dedicated sub-module specializing in action generation).<sup>[3]</sup> Figure 9-7 depicts the information flow and which parameters are updated during fine-tuning.

![Images and instruction pass through the frozen vision-language backbone, while the state projection and action generation modules are fine-tuned](../../assets/chapter09/zh/06_%E7%AD%96%E7%95%A5%E7%9A%84%E8%AE%AD%E7%BB%83%E8%8C%83%E5%9B%B4-bffe3421.png)

<em>Figure 9-7 Fine-tuning scope in the Robot Snack Shop. Gray modules participate in forward computation with fixed weights, while modules inside the dashed box are updated. The diagram outlines data flow; generation inside the action expert is detailed in Section 9.3.3.</em>

Keeping selected modules' weights exempt from gradient updates during fine-tuning is called <strong>freezing</strong>. The Robot Snack Shop freezes the large vision-language backbone and trains only the action expert along with the state and action interface layers. Note that freezing does not skip forward computation: every sample's three images and task instruction still pass through the vision-language backbone to extract the features consumed by the action expert.

Here, the state projection layer is a trainable mapping that converts the 14 robot state numbers into the model's internal feature dimension, while the action output head projects internal features from the action expert back into the 14-dimensional action space before un-standardization restores physical control targets. On a dual-arm setup, learning which dimensions drive the left arm versus the right arm and grippers requires fine-tuning on demonstrations from that exact robot; merely widening the vector dimension does not confer that mapping automatically.

The primary job of fine-tuning here is thus adapting to dual-arm morphology and tray-plating dynamics. If a future scenario introduces unfamiliar viewpoints or extreme lighting where the model fails even to recognize the food, the bottleneck may lie in visual representation, and fine-tuning only the action module may no longer suffice. When deciding which modules to freeze and which to unfreeze, first identify which task conditions have changed relative to pretraining.

### 9.3.3 Generating Continuous Actions

Each call to the action expert must output 50 × 14 continuous values. An effective way to generate such sequences is to treat the entire chunk as a continuous tensor constructed iteratively: starting from random noise, the tensor is nudged over several steps—guided by visual features, instruction embeddings, and robot state—until it evolves into smooth joint and gripper targets. <strong>Flow Matching</strong>, used in SmolVLA, learns this continuous transformation; robot foundation models such as <strong>π₀</strong> similarly rely on flow matching to generate continuous actions conditioned on vision and language.<sup>[3,9]</sup>

During training, the ground-truth demonstration chunk is known, so we can construct the exact target direction directly. Let A denote the standardized ground-truth action chunk and Z a random noise tensor of the same shape. Sampling a mixing coefficient τ uniformly from [0, 1], we form an intermediate tensor A<sub>τ</sub> = (1 − τ)Z + τA. As τ moves from 0 to 1, A<sub>τ</sub> travels in a straight line from pure noise to the true demonstration chunk. Note that τ tracks generation progress, not elapsed physical simulation time.

Along this straight-line interpolation path, the target direction pointing from noise to the true action is simply A − Z. Take a single scalar component as an example: if the demonstration value is 0.6 and the noise sample is −0.4, then at τ = 0.5 the intermediate value is 0.1 and the target direction is 1.0. Training asks the action expert to predict this target direction given the current observation, intermediate tensor A<sub>τ</sub>, and progress τ (in practice, predicting all 50 × 14 components jointly).

Summing the squared error between predicted and target directions and applying the validity mask from Section 9.3.1 to exclude padded trailing steps yields the flow-matching training loss. The pseudocode below summarizes one training update (written in the noise-to-action convention; specific codebases may reverse the progress direction):

```python
observation, actions, valid = sample_demonstration()
# Standardize actions with training statistics and mix with noise
actions = normalize_actions(actions, train_statistics)
noise = random_noise_like(actions)
tau = random_between_zero_and_one()
mixed = (1 - tau) * noise + tau * actions

direction = action_expert(observation, mixed, tau)
target_direction = actions - noise
# Compute error only on real actions, ignoring padded sequence positions
loss = mean_over_valid_actions((direction - target_direction) ** 2, valid)
update_trainable_parameters(loss)
```

At inference time, no ground-truth demonstration A exists. The runtime samples a random noise tensor, then calls the action expert repeatedly to predict the direction of motion, advancing a small step along that direction on each iteration until integration produces the final standardized action chunk. This entire denoising process takes place inside the model before the arms move at all. Only after the complete chunk is generated and un-standardized into joint angles and gripper commands does the executor begin driving the arms.

From this mechanics, it follows that the training loss measures only how accurately the action generator fits demonstration direction vectors—it is neither actual joint-angle tracking error nor plating failure rate. Whether a policy can reliably pick up food can only be verified by running its generated actions inside physics simulation.

### 9.3.4 Fine-Tuning and Model Selection

With data and model architecture in place, training proceeds through standard parameter-update iterations. The Robot Snack Shop builds its training pipeline on <strong>LeRobot</strong>, a library providing standardized data loading, preprocessing, and policy training interfaces for robot learning.<sup>[10]</sup> Each iteration reads a batch of samples, computes the flow-matching loss, and updates the action expert and interface layers via the optimizer while keeping frozen modules unchanged.

Before training starts, the dataset must be split strictly by whole trajectories. Adjacent frames within the same demonstration look nearly identical; randomly scattering individual frames from the same grasp across training and validation sets would evaluate the model on scenes it had virtually memorized. The Robot Snack Shop splits all 550 demonstrations by full trajectory into 440 training trajectories, 55 validation trajectories, and 55 held-out test trajectories, verifying zero trajectory overlap across splits and computing standardization means and standard deviations strictly from the 440 training trajectories.

The training set drives weight updates, while the validation set monitors generalization on unseen demonstrations. Evaluating validation loss on the same fixed set of validation observations every fixed number of steps allows fair comparison across training stages. Still, keep in mind that fixed validation samples measure only offline single-shot prediction error on demonstration states; they cannot substitute for closed-loop evaluation once the model takes control of the arms.

As in Chapter 8, checkpoints saved periodically during training store model weights, optimizer state, and step counters. When selecting a checkpoint to deploy into the Robot Snack Shop, you must export not only the weights but also the image and text preprocessing configuration, training standardization statistics, and action interface specification. Copying weights alone while omitting statistics or configuration causes severe input-output scale mismatches at inference time.

> <strong>[Experiment 9-2: Learning to Plate from Demonstrations.](../../../code/chapter09/9-2_policy_learning/README.md)</strong>
>
> Fine-tune SmolVLA on public plating demonstrations. Inspect a single sample first, matching its three camera views to the subsequent actions and verifying the padding mask at trajectory boundaries. Then launch training and watch how training loss and fixed validation loss evolve.
>
> Load a complete checkpoint into the Robot Snack Shop and examine whether "better prediction on demonstrations" coincides with "better actual plating." Trace the implementation to confirm which parameters are updated and which step restores outputs to joint targets, using those observations to explain the model's behavior.
>
> See the accompanying [Experiment Guide](../../../code/chapter09/9-2_policy_learning/README.md) for data preparation, training, and model export.

A newly trained policy immediately confronts the real test of closed-loop control: the moment its own actions nudge the tabletop away from the demonstration trajectory, the next frame becomes a situation rarely seen in training. Next, we connect the policy back to the physics simulator to close the loop between prediction, execution, and re-observation.

## 9.4 Closed-Loop Execution

Once trained, the policy must operate inside a dynamically changing physical world. In a demonstration, the gripper clamps cleanly onto the burger; at runtime, a deviation of just a few millimeters can nudge the burger sideways or leave it untouched, causing the observed scene to diverge from the demonstration. Executing an entire pre-generated action sequence without consulting environmental feedback is called <strong>open-loop execution</strong>. Continuously feeding back new observations triggered by recent actions to guide the next prediction forms <strong>closed-loop execution</strong>.

This section examines receding-horizon chunk execution ("predict a chunk, execute part of it"), clarifies the division of responsibilities among policy, executor, and checker, and analyzes contact deviations and failure recovery.

### 9.4.1 Action-Chunk Prediction and Segmented Execution

Suppose the model predicts a 50-step chunk covering "close gripper, lift, and move toward the tray," yet the gripper misses the burger when closing. Blindly executing all remaining steps sends an empty arm gliding over to the tray. To let fresh visual feedback correct course, execution must interrupt the chunk and re-observe well before all 50 steps finish.

The Robot Snack Shop uses receding-horizon execution: each inference pass predicts 50 steps, yet the simulator executes only the first 10 steps before immediately re-capturing all three camera images and robot state, predicting a fresh 50-step chunk, and starting from the beginning of the new chunk while discarding the remaining 40 unused steps, as illustrated in Figure 9-8. This strategy preserves the short-horizon smoothness of action chunks while enabling timely course correction from live physical feedback.

![After executing 10 actions in round 1, the system re-observes and shifts the prediction window forward in round 2, replacing the 40 unexecuted steps](../../assets/chapter09/zh/08_%E9%87%8D%E6%96%B0%E8%A7%82%E5%AF%9F%E4%B8%8E%E6%9B%BF%E6%8D%A2%E9%A2%84%E6%B5%8B-8b90040d.png)

<em>Figure 9-8 Re-observing and replacing predictions. Actions are zero-indexed: round 1 executes steps 0 through 9, and round 2 begins at step 10. Each round predicts 50 steps ahead, executes only the first 10, and refreshes from a new observation.</em>

Combined with the control period from Section 9.2.3—0.06 s of simulation time per action—a 50-step chunk spans roughly 3 s of physical motion, and the system refreshes its visual observation every 10 steps (about 0.6 s of simulated time). Because the current runtime pauses physics stepping while waiting for model inference, that 0.6 s is strictly simulated time and excludes wall-clock inference latency.

The number of steps executed per cycle reflects a trade-off between responsiveness and compute cost. Shortening the execution horizon (re-observing more frequently) detects food displacement sooner, but multiplies inference calls and can introduce jerky transitions between successive chunks. Lengthening the horizon saves inference compute at the cost of acting longer on stale visual observations. In experiments, you can hold weights and initial table layout fixed while varying the execution step count alone to compare grasping accuracy, motion smoothness, and total runtime directly.

### 9.4.2 Division of Responsibilities: Policy, Executor, and Checker

Re-observing in closed loop gives the policy a chance to adjust, but it does not guarantee self-recovery. If the burger has rolled off the table, outer control software should terminate the run decisively rather than letting the policy spin indefinitely. Clean system architecture therefore separates the responsibilities of policy, executor, and checker.

Specifically, the policy model receives only the three camera images, robot state, and task instruction, outputting action chunks. The executor validates action shapes and finiteness, enforces joint limits, and drives simulated joints. The checker reads ground-truth 3D object coordinates, velocities, and contact states directly from the physics engine to detect dropped items and confirm plating completion. To reiterate: exact simulator object coordinates exist strictly for checker verification and are never leaked to the policy as extra input.

The pseudocode below shows how these three components cooperate in the main loop. `scene.step` executes a single action target and returns physical feedback, while `completion_confirmed` indicates that plating criteria have been continuously satisfied. Each cycle runs at most 10 steps, subject to an overall attempt budget of 400 steps:

```python
executed = 0
finished = False
while executed < 400 and not finished and not stopped():
    wait_while_paused()
    if stopped():
        break
    # Predict a chunk from the latest observation and execute only its first 10 steps
    chunk = policy.predict(scene.observe(), instruction)
    validate_action_chunk(chunk)

    count = min(10, 400 - executed)
    for action in chunk[:count]:
        wait_while_paused()
        if stopped():
            break
        feedback = scene.step(action)
        executed += 1
        # Check environment feedback on every step rather than waiting for the chunk to finish
        if feedback.dropped or feedback.completion_confirmed:
            finished = True
            break

# After stopping new commands, verify that the food remains steady in the target region
final_result = scene.settle_and_check()
show_outcome(final_result, stopped_by_user=stopped())
```

Notice that environment checks and policy decisions run at different temporal granularities: the simulator checks drops and completion on every single action step, whereas the policy reads fresh images every 10 steps. Once plating completion triggers, the runtime stops issuing new actions, holds the current targets during a short settling window (`settle_and_check`), and verifies that inertia does not slide the food back off the tray. At any time, the user may pause to freeze the scene and resume from the same state; only clicking "Reset" starts a new attempt.

This serial "observe → pause physics while inferring → execute" flow is synchronous execution. In real-world deployments, to avoid visible pauses whenever the robot waits for inference, research such as SmolVLA also explores <strong>asynchronous inference</strong>, overlapping execution of the current action chunk with inference of the next chunk.<sup>[3]</sup> Introducing asynchrony, however, means the robot has already moved farther along by the time the new chunk arrives, requiring the runtime to align action timelines carefully and discard stale leading steps.

### 9.4.3 Contact Feedback and Failure Recovery

A familiar pattern often surfaces at runtime: the gripper nudges the burger slightly off-center, and the model keeps grasping futilely around the original spot. The root cause is clear—demonstrations record smooth, ideal grasps, so once the policy's own actions push the scene into an anomalous state rarely covered in demonstrations, the model faces inputs outside its training distribution. This phenomenon, where a policy's own actions induce test-time inputs that drift away from training states, is known as <strong>distribution shift</strong>.<sup>[11]</sup>

When diagnosing such failures, never stop at a vague "incomplete" label. Trace the four stages—"approach → close gripper → lift → carry"—to locate the earliest step that deviated from expectation. If the fingers never touched the food when closing, the fault lies in approach alignment. If they made contact yet the food stayed on the table upon lifting, look at closure timing and lift coordination. If the food lifted cleanly only to drop mid-transit, inspect clamping force and carry trajectory.

Equipping a policy to recover genuinely from deviations requires additional training data covering off-nominal situations. <strong>Dataset Aggregation (DAgger)</strong> introduces a classic iterative paradigm: roll out the current policy in the environment, have an expert annotate corrective actions on the states the policy actually encountered, and aggregate those samples back into the training set.<sup>[11]</sup> In the Robot Snack Shop, that means specifically adding corrective demonstrations showing how to retract, realign, and re-grasp a nudged burger—rather than piling on more ideal-layout demonstrations. The expert can be a human teleoperator or a verified scripted controller, and its generated actions still require replay validation.

Because the fine-tuned policy in the Robot Snack Shop has not been trained on corrective demonstrations, adding blind automatic retries would easily trap the robot in repetitive empty grasps. A more pragmatic, verifiable engineering step is to detect missed grasps accurately at runtime, pause immediately, and report the cause to the user—leaving automatic retries until reliable recovery policies exist. Section 9.6 builds this exact capability into the Robot Snack Shop.

> <strong>[Experiment 9-3: Acting Continuously on Visual Outcomes.](../../../code/chapter09/9-3_closed_loop/README.md)</strong>
>
> Plug a fine-tuned checkpoint into the Robot Snack Shop and run the observe-predict-execute loop in a fixed scene. Pick an incomplete plating run and trace approach, closure, and lifting to pinpoint the earliest moment where food motion diverged from expectation.
>
> When comparing checkpoints, keep initial layout, cameras, control period, and completion rules identical. Check separately whether the food was lifted, delivered to the target zone, and stably released before deciding where the difference occurred.
>
> See the accompanying [Experiment Guide](../../../code/chapter09/9-3_closed_loop/README.md) for model integration, execution comparison, and failure analysis.

## 9.5 Policy Evaluation and Iterative Improvement

Once a policy moves inside physics simulation, how do we assess its actual capability objectively? A cherry-picked successful plating video shows only that success is possible—it cannot support checkpoint selection, reliability estimation, or engineering iteration. This section first encodes "serving a combo meal properly" into verifiable completion criteria, then pairs training curves with closed-loop rollouts to demonstrate checkpoint selection, and finally uses controlled scene comparisons and failure tracing to convert evaluation results into concrete next steps.

### 9.5.1 Task Requirements and Completion Criteria

To verify a served meal, begin by stating success unambiguously in plain language: within the allotted action budget, place both the burger and the fries inside the tray, open the grippers, and ensure both items remain stably at rest inside the tray. This statement defines both the goal and the budget ceiling—running out of the 400-step budget mid-carry, or plating only the burger while leaving the fries behind, counts as incomplete.

Before turning prose into code, stress-test the criteria with boundary counterexamples. Seen from above, the burger's horizontal projection may fall within the tray even while it still dangles in mid-air inside the gripper, so position checks must verify both horizontal coordinates and vertical height. Two fingers that look separated may simply be pried apart by a thick burger, so release checks must verify all three of an open command, actual finger opening, and zero finger-food contact. Food that has just landed on the tray may still carry enough momentum to slide over the rim, so velocity must remain below threshold continuously.

Encoding these anti-false-positive checks yields a rigorous <strong>evaluator</strong>. The Robot Snack Shop requires position, full release, and motion stability to hold simultaneously and continuously: each physics substep increments a timer, and if any condition fails at any instant, the timer resets to zero. The pseudocode below illustrates this continuous check (timing starts only once both food items satisfy all conditions):

```python
placed = both_foods_inside_target_regions()
released = open_command() and fingers_open() and no_finger_contact()
stable = food_motion_below_thresholds()

# All three conditions must hold continuously; any break resets the timer
if placed and released and stable:
    completion_time += physics_dt
else:
    completion_time = 0

# Enter final confirmation after 1 full second; success is not declared yet
ready_to_confirm = completion_time >= 1.0
```

Only after all three criteria hold continuously for 1.0 s does the system enter a final settling confirmation phase, holding current control targets for another 1.0 s to verify that both food items stay securely on the tray. If an item sits stably for 0.8 s and then slips, the accumulated 0.8 s must reset to zero rather than being stitched together with later intervals. All acceptance thresholds—position tolerances, velocity caps, and hold durations—must be locked before comparing models; loosening criteria after seeing a checkpoint nearly pass invalidates the comparison.

Physics simulation directly exposes exact object coordinates, linear velocities, and contact states, making programmatic evaluation far stricter than judging by eye from screenshots. Again, keep the boundary airtight: these exact physical quantities serve only the evaluator, while the policy's online inputs remain strictly the three camera views, state vector, and task instruction specified in Section 9.2.

### 9.5.2 From Training Curves to Model Selection

Fine-tuning saves checkpoints across many training steps. Should we pick the final checkpoint, or the one with the lowest validation loss? Look first at the loss curves in the upper panel of Figure 9-9: the horizontal axis shows training steps, and the vertical axis shows the flow-matching loss defined in Section 9.3.3 (lower values indicate closer offline fit to demonstration direction vectors). Remember that this curve measures neither gripper alignment precision nor plating failure rate.

Early in training, both training loss and validation loss drop steeply in tandem, indicating that the model is absorbing demonstration motion patterns effectively. In later stages, training loss keeps falling while validation loss flattens out. At that point, one must never assume that falling loss justifies training longer or automatically selecting the final checkpoint; closed-loop evaluation must guide the decision.

![Training and validation losses decline steadily, yet the 8,000-step and 18,000-step checkpoints complete 3 and 1 runs respectively across five development scenes](../../assets/chapter09/zh/09-09_%E8%AE%AD%E7%BB%83%E6%9B%B2%E7%BA%BF%E4%B8%8E%E8%A3%85%E7%9B%98%E8%A1%A8%E7%8E%B0-7fdb1cf1.png)

<em>Figure 9-9 Training curves versus plating performance. The top chart uses a logarithmic scale where adjacent major ticks differ by a factor of ten: the light gray line shows per-batch training loss, the green line shows the rolling median over the previous 500 logged steps, and the validation curve evaluates a fixed set of 275 observations. The bottom panel compares the two tested checkpoints across the same five development scenes.</em>

Compare the lower panel of Figure 9-9 showing actual closed-loop rollouts: at 8,000 steps, validation loss is roughly 0.0127 and the policy succeeds in 3 of 5 fixed development scenes. Continuing to 18,000 steps lowers validation loss further to roughly 0.0094, yet the checkpoint completes only 1 of the same 5 scenes. Choosing purely by validation loss would pick the worse checkpoint; based on closed-loop plating performance, the 8,000-step version is clearly preferred.

Why do offline validation loss and online closed-loop success diverge? Validation loss is measured offline on fixed demonstration observations—a small prediction error on one sample never alters the camera image of the next sample. During closed-loop execution, however, a slight error nudges the burger, forcing the policy to act on novel scenes of its own making where small deviations compound. Offline fit metrics and online closed-loop capability must therefore be evaluated separately.

A sound model-selection workflow uses fixed validation loss first to shortlist reasonably converged candidate checkpoints, then runs closed-loop tests on a shared set of development scenes. That comparison led the Robot Snack Shop to select the 8,000-step checkpoint and advance it to held-out testing. At the same time, maintain scientific restraint: five development scenes suffice for initial candidate screening, yet the sample is too small to conclude definitively that the 18,000-step checkpoint overfitted. A flattening loss curve does not prove capability has matured—it signals that marginal gains from further training should be re-examined.

### 9.5.3 Controlled Scene Testing

If a model plates successfully on one tabletop layout, will it still work across a fresh batch of layouts? Answering this question requires a fixed suite of test scenes presenting every compared model with identical initial conditions: identical coordinates for burger, fries, and tray, plus locked camera settings, action mappings, control periods, action budgets, and acceptance rules. Changing a tolerance or step cap alongside changing models makes it impossible to tell what caused any difference.

Consistent with Chapter 8's data-splitting discipline, simulation scenes must also be separated by role. <strong>Development scenes</strong> may be replayed and inspected repeatedly for checkpoint selection and system debugging. Final verification requires a separate batch of held-out scenes never touched during tuning, evaluated once after all design choices are locked. Distinguish "demonstration splits" from "scene splits": the former support offline training and validation loss, whereas the latter support online closed-loop testing. The moment you repeatedly tweak designs based on failures in your final test scenes, those scenes have effectively degraded into development scenes.

After selecting the 8,000-step fine-tuned checkpoint, the Robot Snack Shop paired it against the original pretrained model wired into the same interface across 20 independent held-out scenes never used during selection. Both ran under identical initial layouts, standardization parameters, a 400-step action budget, and identical acceptance checks. Figure 9-10 summarizes the outcomes.

![Across the same 20 scenes, the pretrained model completes 0 runs while the fine-tuned model completes 6](../../assets/chapter09/zh/09-10_%E7%9B%B8%E5%90%8C%E5%9C%BA%E6%99%AF%E4%B8%AD%E7%9A%84%E8%A3%85%E7%9B%98%E7%BB%93%E6%9E%9C-56d77f14.png)

<em>Figure 9-10 Plating outcomes across identical scenes. Each column corresponds to one initial scene: a checkmark indicates passing the full task check within the action budget, and a blank square indicates an incomplete run. Scenes appear in fixed order, not sorted by difficulty.</em>

Overall task success rate is calculated strictly as "full passes ÷ total scheduled tests": the pretrained model scored 0/20, while the selected fine-tuned checkpoint scored 6/20 (30%). Every run that exhausted the 400-step budget, dropped food, or plated only one item is counted honestly as incomplete. If an inference server disconnects unexpectedly mid-run, record the infrastructure failure separately with an explicit retest policy rather than computing success rates only over smooth runs.

These measurements map out the current policy's capability boundary candidly: fine-tuning enabled autonomous dual-arm plating on a subset of scenes, yet substantial room remains before reliable delivery. Moreover, with a small sample of 20 runs, a single pass or failure shifts the percentage by 5 points, so results should always report both raw counts and percentages. Assessing reliability more rigorously calls for larger scene suites and repeated rollouts across random seeds on the same layouts rather than treating 30% as a fixed absolute score.

Be equally clear about the scope of these conclusions. Because fine-tuning here simultaneously handled "dual-arm interface adaptation" and "plating skill acquisition," the pretrained model's 0/20 score only shows that unadapted generic weights cannot drive this specific dual-arm morphology—not that the model lacks visual understanding. Also, while demonstrations were split by whole trajectory, the raw public dataset does not include unique layout identifiers, so we should not claim strict layout disjointness between training and test scenes. To test environmental generalization systematically, one can vary object placements, table textures, or lighting—following RoboTwin's <strong>domain randomization</strong> approach (systematically randomizing visual appearance and layout conditions in simulation)—and measure which shifts degrade stability.<sup>[2]</sup> After perturbing scene conditions, always verify that the task remains physically reachable while keeping the original acceptance criteria unchanged.

### 9.5.4 Turning Failure Traces into Improvement Directions

Faced with 14 incomplete scenes, should the next iteration train longer, gather more data, or revise control code? The answer lies inside concrete failure replays. In one failure log, for example, the burger sits neatly on the tray while the fries never leave their original tabletop spot, and the right arm finishes an empty carry trajectory. A single "incomplete" label obscures the diverging fates of the two items; left-arm and right-arm trajectories must be inspected separately.

Anchor debugging at the moment the fries should have been lifted, then trace backward through approach and closure and forward through lift and carry, aligning camera views, action targets, physical contacts, and object displacements: did the wrist camera clearly see the fries, did the gripper reach the vicinity, did the fingers make real contact on closure, and did the fries rise when the arm lifted? Phased tracing narrows hypotheses quickly, though one must stay alert to multiple causes sharing one symptom: fries failing to rise could mean misaligned fingers missed them, or simply that the lift phase had not started yet. Avoid jumping to conclusions.

Once a suspect cause is isolated, test one hypothesis at a time. If you suspect swapped cameras or misordered joints, return to Section 9.2 and verify the interface via demonstration replay. If the interface is sound yet the policy repeatedly whiffs after nudging food aside, add targeted corrective demonstrations. If food lifts cleanly but slips mid-carry, examine clamping targets alongside carry speed. After applying a change, re-test on the same development scenes to verify that the target failure drops without regressing previously passing scenes. Stage progress makes a helpful diagnostic signal, while full combo-meal success remains the ultimate yardstick.

When two candidate improvements achieve similar success rates, compare their operational costs side by side. Adding automatic retries might rescue several extra scenes while pushing up total action steps, inference calls, and real waiting time. Report "first-attempt completions" separately from "completions after retry," alongside action counts, model call counts, and wall-clock durations. Likewise, keep durations of successful runs separate from timeout failures; otherwise an early drop that aborts a run looks artificially fast. Because the Robot Snack Shop pauses physics during inference, simulated motion time also cannot stand in for actual wall-clock wait time experienced by a user.

Everything above takes place within simulation. Transferring a policy to physical robotic arms alters surface friction, food deformability, camera distortion, and communication latency—the classic <strong>Sim-to-Real Gap</strong> in robotics. Real-hardware deployment requires re-checking joint directions, extrinsic camera calibration, conservative low-speed motion limits, and real force or tactile sensors to confirm grip and release. Even within simulation, changing the low-level control adapter shifts benchmark numbers: the Robot Snack Shop runs a local instructional adapter rather than the official RoboTwin evaluation harness, so the measurements in this chapter pertain specifically to this project setup.

Returning to the most prominent issue observed—"continuing an empty carry after missing a grasp"—one immediately actionable, verifiable engineering improvement is adding live phase monitoring to the executor: detect when food fails to lift, pause right away, and explain the cause so the user can choose whether to continue or reset. While this does not teach the policy to re-grasp on its own, it stops wasted empty motion promptly. Section 9.6 designs and integrates this feature into the Robot Snack Shop.

## 9.6 Integrated Design: Adding a Missed-Grasp Alert to the Robot Snack Shop

The Robot Snack Shop now forms a complete closed loop from policy inference to physical execution. Next, we tackle a practical engineering extension: when the robot fails to pick up a food item, how can the system pause promptly and display a clear message instead of carrying thin air all the way to the tray? This extension spans physical feedback reading, manipulation phase tracking, and UI interaction, building directly on top of the existing Robot Snack Shop codebase.

### 9.6.1 Trigger Conditions for the Missed-Grasp Alert

Detecting a missed grasp reliably requires knowing which stage of manipulation is currently underway. While the gripper is still moving toward the burger, seeing the burger rest motionless on the table is completely normal. Only after a close-gripper command has been issued and a reasonable lift window has elapsed without the food leaving the table should a missed-grasp alert fire. Similarly, once the arm reaches the tray and intentionally commands the gripper to open, food leaving the fingers is expected behavior and must never be misclassified as a slip.

A static rule like "alert whenever food height falls below a threshold" is therefore guaranteed to flood the user with false alarms. Sensible detection anchors on action intent: issuing a close-gripper command marks the start of a grasp attempt, after which the monitor tracks physical contact and food elevation across a reasonable mechanical response window. If the food still has not lifted once the allotted simulated time expires, the system pauses and raises a missed-grasp alert. If the food did lift cleanly into the carrying phase and later lost contact mid-air, the system raises a separate mid-carry slip alert.

The scope of this extension is intentionally sharp: first achieve reliable anomaly detection, execution pause, and clear user notification, handing the choice to continue or reset to the human operator. It intercepts wasted empty carries without trying to make the policy re-grasp autonomously; automated retract-and-retry logic belongs in a later iteration once verified recovery motions are available.

### 9.6.2 State Machine Design and Execution Integration

Because the exact same sensor reading carries completely different meanings across phases, the runtime must maintain the active execution phase explicitly. Structuring behavior around a finite set of well-defined states and explicit transition conditions is called a <strong>state machine</strong>. Figure 9-11 shows the single-arm state machine for grasping: issuing a close target enters "Attempting Grasp," confirming food lift and sustained grip transitions to "Carrying," and commanding an open gripper at the target region transitions to "Release."

![Single-arm grasping transitions sequentially through Approach, Attempting Grasp, Carrying, and Release, pausing with alerts on anomalies](../../assets/chapter09/zh/08_%E6%8A%93%E7%A9%BA%E6%8F%90%E9%86%92%E7%9A%84%E9%98%B6%E6%AE%B5%E5%88%A4%E6%96%AD-b6f812f2.png)

<em>Figure 9-11 Phase tracking for the missed-grasp alert. Conditions on each arrow govern state transitions; grasp timeouts and losing food mid-carry trigger separate alerts.</em>

Because dual arms rarely move in lockstep—the left arm may already be carrying the burger while the right arm is still approaching the fries—each side must run an independent state machine bound to the food item it is handling. The pseudocode below shows the phase-check logic plugged into the main execution loop. Internally, `warn_once` tracks already-reported anomalies so the same failure triggers a single pause rather than interrupting repeatedly the instant the user clicks Resume:

```python
if phase == "attempting_grasp":
    # Confirm food is actually lifted rather than trusting gripper closure alone
    if food_lifted_and_held():
        phase = "carrying"
    elif grasp_attempt_timed_out():
        warn_once("missed_grasp", "Food was not picked up; check position before continuing.")

elif phase == "carrying":
    # Distinguish intentional release at target from an accidental mid-carry slip
    if commanded_release_at_target():
        phase = "release"
    elif food_lost_during_carry():
        warn_once("slipped", "Food slipped during transport.")
```

Timeout timers must accumulate elapsed simulated physics time—never wall-clock time spent waiting on model inference or while paused by the user. Reset the alert flag only when a fresh grasp attempt begins. That way, slow local inference never prematurely times out an unfinished physical motion, and new failures on subsequent grasp attempts are never suppressed.

Start by implementing this main pipeline directly on exact simulator contacts and object heights. Once verified, if you wish to move closer to physical-robot conditions, you can experiment with detecting lift solely from consecutive camera frames while keeping simulator ground truth as a benchmark to identify which occluded viewpoints cause vision-only checks to fail.

### 9.6.3 Implementation and Verification

With state transitions and pause interactions specified, you can hand the requirements to a coding agent to locate where the existing Robot Snack Shop reads step feedback and handles pauses before implementing the feature. Architecturally, keep the state machine and alert rules inside the server-side execution loop; the web frontend should only display the alert reason alongside "Resume" and "Reset" buttons when an event arrives, ensuring background monitoring never breaks if the user switches tabs or closes the page.

Once implemented, validate the rules against three canonical recorded trajectories: a normal full grasp must trigger zero interruptions, a sustained empty grasp must alert right after the timeout window, and a normal release above the tray must never be flagged as a slip. Debug offline on fixed recorded action sequences first so every threshold adjustment faces identical physics; only after offline checks pass should you test live pause-and-resume interaction.

Evaluate the missed-grasp alert along three quantitative metrics: <strong>false negatives</strong> (a real missed grasp fails to trigger an alert), <strong>false positives</strong> (a normal grasp or release is wrongly interrupted), and <strong>alert latency</strong> (time elapsed between a predefined failure-determination instant and the UI surfacing the alert). The failure-determination instant must be defined objectively up front (for instance, reaching the allotted wait window with food still on the table); otherwise, blindly shrinking the timeout appears to reduce latency while triggering waves of false positives.

Troubleshooting follows clear directions: high false positives usually point to entering the carrying phase too early or setting too tight a lift window, whereas high false negatives often stem from mistaking a close-gripper command for a confirmed grasp while ignoring food displacement. Finally, compare failed runs before and after enabling the alert to confirm genuine savings in wasted empty-carry steps and wait time. This loss-cutting benefit can be measured independently of overall plating success rate; automated re-grasping—and its trade-off between higher success and extra overhead—can be explored as a next-level extension.

## 9.7 Summary

The Robot Snack Shop brings multi-camera perception, imitation learning, and closed-loop physical execution together into a runnable, inspectable embodied agent system. Building similar robotic manipulation systems revolves around four central questions:

- <strong>What does the model see, and what does it control?</strong> Specify camera poses, state vectors, and joint action semantics rigorously, verify the interface early by replaying a known demonstration, and keep control targets cleanly distinct from measured physical states.
- <strong>How are manipulation skills acquired from demonstrations?</strong> Slice observations and continuous trajectories into fixed action chunks, decide deliberately which pretrained modules to freeze or fine-tune, and preserve exact parity in standardization statistics and interface configs between training and inference.
- <strong>How should execution respond when motion drifts from expectation?</strong> Use receding-horizon chunk execution ("predict a chunk, execute part of it") to bring live feedback into the loop, paired with an independent checker for drops and task completion. Closed-loop observation enables course correction, while dependable anomaly recovery still calls for targeted demonstrations or dedicated control logic.
- <strong>How do we know a change actually helped?</strong> Separate offline validation loss, stage-by-stage grasp diagnostics, and end-to-end closed-loop acceptance. Compare versions under locked initial layouts and budgets, and reserve an independent held-out scene suite for final verification.

The missed-grasp alert extension weaves these mechanisms into a concrete feature, using a state machine to interpret physical feedback by manipulation phase so anomalies pause cleanly for human judgment. Across memory, multi-agent collaboration, self-evolution, reinforcement learning, and embodied manipulation, we have now examined the major capabilities of modern agents. The next—and final—chapter shifts focus to the infrastructure supporting reliable agent operation (Agent Infra), exploring execution isolation, durable state recovery, scheduling, and trustworthy delivery.

## Exercises

> <strong>Tip:</strong> For exercises involving hands-on implementation or design, start from the existing Robot Snack Shop codebase. State clearly which observations you use, which decision point you modify, and how you verify that the change works.

1. The panoramic camera clearly shows the burger, while the wrist camera is occluded by the gripper. Why can we not conclude that the policy clearly sees the burger? Sketch the relationship between UI cameras and model inputs.
2. In the dataset, the state vector stores the previous joint targets. If you replace those values with actual measured joint angles—keeping the exact same vector dimension—why must you still re-verify consistency across training and execution?
3. Keeping the action array unchanged, cut the hold duration of each action target in half. Predict which physical motion effects will change, then check with a demonstration replay. Why is this not equivalent to simply speeding up video playback?
4. One checkpoint has lower validation loss yet misses grasps more often across the same set of scenes. Propose testable explanations spanning input preprocessing, the execution interface, and training data coverage.
5. The robot holds the burger directly above the tray with both fingers still clamped onto it. Design a completion check that will not mistakenly declare success here, and list every piece of information it requires.
6. The policy predicts 50 actions per call and executes only a prefix. If that executed prefix is made shorter versus longer, how might feedback timing, inference calls, and motion smoothness change? Outline an experiment to compare them.
7. Expand the "missed-grasp alert" with three boundary cases: gripper closed but not yet lifted, food slipping mid-carry, and normal release onto the tray. Explain how your state machine distinguishes them and what it should do when uncertain.
8. Suppose you migrate the plating task to a different robotic arm while reusing the same VLA architecture. Which observation, action, and control conventions must be re-verified? Which issues can be checked in simulation, and which still demand physical hardware testing?

## References

[1] LIU Y, CHEN W, BAI Y, et al. Aligning Cyber Space with Physical World: A Comprehensive Survey on Embodied AI[EB/OL]. (2025-08-25) [2026-12-02]. [https://arxiv.org/abs/2407.06886](https://arxiv.org/abs/2407.06886).

[2] CHEN T, CHEN Z, CHEN B, et al. RoboTwin 2.0: A Scalable Data Generator and Benchmark with Strong Domain Randomization for Robust Bimanual Robotic Manipulation[EB/OL]. (2025) [2026-11-28]. [https://robotwin-platform.github.io/](https://robotwin-platform.github.io/).

[3] SHUKOR M, AUBAKIROVA D, CAPUANO F, et al. SmolVLA: A Vision-Language-Action Model for Affordable and Efficient Robotics[EB/OL]. (2025) [2026-11-28]. [https://arxiv.org/abs/2506.01844](https://arxiv.org/abs/2506.01844).

[4] AHN M, BROHAN A, BROWN N, et al. Do As I Can, Not As I Say: Grounding Language in Robotic Affordances[EB/OL]. (2022) [2026-11-28]. [https://arxiv.org/abs/2204.01691](https://arxiv.org/abs/2204.01691).

[5] ZITKOVICH B, YU T, XU S, et al. RT-2: Vision-Language-Action Models Transfer Web Knowledge to Robotic Control[C]//Proceedings of the 7th Conference on Robot Learning. PMLR, 2023, 229: 2165-2183.

[6] SAPIEN. Drive Robot with PID Controller[EB/OL]. [2026-11-28]. [https://sapien-sim.github.io/docs/user_guide/robotics/pid.html](https://sapien-sim.github.io/docs/user_guide/robotics/pid.html).

[7] ZHAO T Z, KUMAR V, LEVINE S, et al. Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware[C]//Proceedings of Robotics: Science and Systems XIX. 2023.

[8] KIM M J, PERTSCH K, KARAMCHETI S, et al. OpenVLA: An Open-Source Vision-Language-Action Model[C]//Proceedings of the 8th Conference on Robot Learning. PMLR, 2025, 270: 2679-2713.

[9] BLACK K, BROWN N, DRIESS D, et al. π₀: A Vision-Language-Action Flow Model for General Robot Control[EB/OL]. (2024) [2026-11-28]. [https://arxiv.org/abs/2410.24164](https://arxiv.org/abs/2410.24164).

[10] HUGGING FACE. LeRobot documentation: SmolVLA[EB/OL]. [2026-11-28]. [https://huggingface.co/docs/lerobot/smolvla](https://huggingface.co/docs/lerobot/smolvla).

[11] ROSS S, GORDON G, BAGNELL D. A Reduction of Imitation Learning and Structured Prediction to No-Regret Online Learning[C]//Proceedings of the Fourteenth International Conference on Artificial Intelligence and Statistics. 2011: 627-635.
