# Chapter 8 Agentic RL

"There are two items in this order, and I only want to return one of them." Hand that sentence to an agent, and it must first clarify which item the customer means, then look up the order and return policy, explain the proposed resolution, obtain confirmation, and finally submit the request. Across this chain of actions, even if every single tool works properly, the system can still return the wrong item or modify the order before the customer has confirmed.

The self-evolution methods discussed in the previous chapter keep base model parameters frozen and improve the system by updating external experiences, skills, and runtime programs. To make the model itself choose sound actions more reliably, you can also let the agent practice similar tasks repeatedly and update model parameters directly from execution outcomes after actual queries, questions, and submissions. <strong>Agentic RL (Agentic Reinforcement Learning)</strong>, the subject of this chapter, connects environment interaction directly to model parameter training.

The chapter progresses from simple to complex: it begins with a calculator task to walk through the complete training loop from attempts and grading to parameter updates, checkpoint saving, and reloading. Next, it builds a simulated returns environment where the model confronts order states, business rules, and customer feedback, then applies multi-step policy training to learn sequential decision-making. Finally, it evaluates objectively what the model actually learned from execution results and extends the same returns agent with a new business capability.

## 8.1 Understanding Agentic RL Through Tool-Use Tasks

### 8.1.1 Interaction Feedback and Policy Learning

<strong>Agentic RL studies how an agent learns an action policy through environment interaction and reward feedback.</strong> Here, a policy refers to how an agent chooses its next action given the information obtained so far. In this chapter, a language model serves as the policy: it generates calculation requests, order lookups, or questions for the customer, while external programs execute those actions and return the outcomes to the model.

A grading program converts task completion into a numerical signal called a <strong>reward</strong>—for example, 1 for a correct calculation and 0 for an incorrect one. A training program uses that feedback to adjust the model's internal parameters (the trainable weights governing how the model generates outputs). After parameter updates, when the model faces similar requirements again, it is more likely to pick actions that lead to task completion.

This differs fundamentally from in-session error correction within a single conversation. When a tool returns the error "missing order ID" and the model promptly supplies the order ID, it is merely continuing inference from updated context; its weights have not changed. Reinforcement learning feeds execution traces and grading feedback into a training procedure to update model parameters, then puts the updated model to work on future tasks.

Before launching training, diagnose where the problem actually lives. If an unconfirmed request can be submitted directly, tighten programmatic validation first. If the model misunderstands a parameter's meaning, revise the tool description or add examples first. Reinforcement learning is appropriate only once rules and interfaces are clear, the model still repeatedly picks wrong actions on similar tasks, and outcomes can be graded reliably. Outer code continues to guard execution boundaries while the model learns how to accomplish tasks effectively within them.

Recall from Chapter 5 that training the memory curation model used supervised fine-tuning, supplying inputs paired with human-verified target outputs. Reinforcement learning relies on a different signal: the model proposes calculation requests or return operations on its own and receives rewards afterward based on execution outcomes, without requiring a hand-written reference action sequence for every task. That freedom carries an important prerequisite: the initial model must be capable of occasionally stumbling onto effective behaviors; otherwise, even an exact grader has no positive samples to reinforce.

This chapter starts with small language models that already possess basic instruction-following and tool-calling competence, testing whether training enables them to handle well-bounded tasks reliably. Evaluation weighs task completion rates alongside attempt counts and operating cost so you can judge objectively whether the training investment pays off.

### 8.1.2 Viewing the Training Target Through One Calculation

A returns workflow involves customer interaction, order state, and business rules all at once. To separate the model's decisions from tool execution cleanly, we begin with an easily verified calculation scenario.

Consider the following problem: three items cost 48 yuan each, with a 15% discount on the merchandise subtotal plus 12 yuan for shipping—how much is due? Below is a constructed interaction illustrating the interface structure (not a measured run):

```text
Task          Three items at 48 yuan each; 15% discount on merchandise; plus 12 yuan shipping.
Model action  calculate("3 * 48 * 0.85 + 12")
Tool output   134.4
Model answer  The total due is 134.4 yuan.
```

Here, the model constructs the expression and the calculator evaluates it. If the model instead submits `(3 * 48 + 12) * 0.85`, the calculator still evaluates it without error, yet the result mistakenly applies the discount to shipping as well. The error lies in the model's interpretation of the problem and formulation of the expression; the calculator tool itself needs no training.

Placing those two attempts side by side gives training a basis for comparison. The grader checks the final answer, and the trainer adjusts model parameters accordingly. Throughout this process, the system records the problem statement, the requests generated by the model, the tool returns, and the final answer; this ordered sequence of records from a single attempt forms a <strong>trajectory</strong>.

If the problem changes to "apply a 15% discount to the total including shipping," the relative merits of the two expressions flip completely. The same tool and numbers call for different right actions under different task conditions. Reinforcement learning builds a mapping from input conditions to appropriate actions, rather than memorizing that one particular expression is always right.

### 8.1.3 From Starter Training to the Returns Task

Turning interaction experience into real model improvement requires four interlocking components: task and environment, interaction sampling and grading, parameter updates, and evaluation and deployment.

<strong>Task and environment</strong> define what goal the model must achieve, what actions it can take, and what feedback returns after each action. The calculator evaluates expressions; the returns environment handles order lookups, customer clarification, and request submission. Reference answers or expected order states exist strictly for post-hoc verification and must never leak into model inputs.

<strong>Interaction sampling and grading</strong> run the current model across repeated attempts to collect trajectories and rewards. Sampling here means the model autonomously generates actions under its current policy rather than replaying a fixed script. Multiple attempts on the same problem provide a direct comparison baseline for selecting better behaviors.

<strong>Parameter updates</strong> convert quality differences across attempts into actionable learning signals. Reward numbers do not change weights on their own; the trainer must evaluate output probabilities, form a loss function, and step the parameters. Section 8.2 unpacks each of these computations using the calculator task.

<strong>Evaluation and deployment</strong> plug the saved weights back into real tasks to check whether accuracy improved, whether new errors crept in, and whether performance holds on fresh problems. Watching scores rise on training problems alone never proves a model is ready for use.

Figure 8-1 links these four parts into two loops: an upper execution-feedback loop within a single task, and a lower training loop that collects samples and updates model weights.

![Action-feedback loop within a task and parameter-update loop in training](../../assets/chapter08/zh/08-01_%E4%BA%A4%E4%BA%92%E8%AE%AD%E7%BB%83%E4%B8%8E%E4%BD%BF%E7%94%A8-047c172d.png)

<em>Figure 8-1 Two loops of interaction and training. Tool feedback changes the next input; parameter updates change the model used in the next round of sampling.</em>

In the execution loop, tool returns guide the model forward through the current task. In the training loop, parameter updates equip the next sampling round with an updated policy. Once training finishes, saved weights still need to be reloaded and validated in an independent inference process before being used outside the trainer.

Next, Section 8.2 builds the full training loop on the calculator task. Section 8.3 constructs a simulated returns environment, defining customer interactions, order state mutations, and acceptance criteria. Section 8.4 trains the model in the returns environment, focusing on the credit assignment challenge where final outcomes depend on a sequence of choices. Section 8.5 systematically evaluates training gains and demonstrates failure diagnosis, and Section 8.6 guides you through adding a new capability to the same returns agent.

## 8.2 The Tool-Use Training Loop

This section implements the training framework end to end on the calculator task: preparing the model, dataset, tool, and grading rules; computing relative advantages from same-problem sampling to update parameters; and saving, reloading, and comparing pre- and post-training performance. Equations state the mathematical links between stages, while pseudocode maps them to program structure.

### 8.2.1 Tasks, Tools, and Grading

The calculator experiment requires three ingredients: a problem set with reference answers, an executable calculator tool, and an initial model with basic tool-calling competence. This experiment draws problems from the Calc-X collection and starts from Qwen2.5-1.5B-Instruct, an instruction-tuned model of roughly 1.5 billion parameters.

During execution, the model receives the problem statement and tool specification; at each turn it may issue a calculation request or produce a final answer. Reference answers remain exclusively with the external grader. The pseudocode below omits transport-protocol boilerplate to highlight core responsibilities for a single episode:

```python
def solve(task, policy, calculator, max_turns):
    history = [task.question, calculator.description]
    for _ in range(max_turns):
        reply = policy.generate(history)
        history.append(reply)
        if reply.is_final:
            # The reference answer never enters the model's history
            reward = grade(reply.answer, task.reference)
            return history, reward
        observation = calculator.execute(reply.tool_call)
        history.append(observation)  # Next generation can use the tool output
    return history, 0  # Hitting the turn cap without finishing is also an outcome
```

This interaction flow draws on the calculator example in Agent Lightning. <strong>Agent Lightning</strong> is a framework bridging agent execution and reinforcement learning training, organizing model invocations, tool runs, and environment feedback for downstream optimization.<sup>[1]</sup> Regardless of the underlying framework, the same separation holds: the model proposes actions, tools execute them, and an independent grader scores against the reference answer.

Grading logic must match the agreed output format strictly. In this calculator setup, answers are parsed from the `### ANSWER: <answer> ###` marker and checked by string, multiple-choice option, or numerical comparison, with a relative numerical tolerance of 0.01 (1%). Only answers that parse cleanly and match receive credit; even if a model's reasoning looks sound, omitting the required format fails verification.

Note that this grading scheme verifies only the final answer and does not directly confirm that intermediate expressions or tool calls were efficient. A model that recovers after an erroneous tool call can earn the same reward as one that solves the problem cleanly on the first attempt. Measuring tool-use efficiency requires tracking call counts and recovery steps separately rather than inferring them from final accuracy.

Moreover, the initial model must already be able to emit executable requests. If most initial outputs fail even to parse as valid tool calls, start with supervised fine-tuning (Chapter 5) using verified demonstrations so the model masters the call schema. Once it reliably produces valid attempts, introduce reinforcement learning to compare and refine behaviors via rewards—each training signal plays its own role.

Data splits must likewise stay strictly isolated by role: the training set drives sampling and updates, the development set monitors progress and selects checkpoints, and the test set is reserved for final independent evaluation. After normalization and deduplication, this experiment fixes a split of 7,351 training problems, 256 development problems, and 512 test problems. Training need not traverse every training problem, yet checkpoint selection must never peek at test scores. Note that all three splits come from the same public dataset: this guarantees zero problem overlap between training and testing in our run, though it cannot rule out the base model having encountered similar material during pretraining.

### 8.2.2 Rewards and the Learning Objective

With problems, tools, and grading rules in place, we can state the training objective formally. At every step, the model chooses based solely on the context accumulated so far. Let h<sub>t</sub> denote the history at step t (the problem, prior actions, and tool outputs) and π<sub>θ</sub> denote the policy parameterized by θ; sampling an action a<sub>t</sub> from the policy is written as:

<p class="display-equation"><span>a<sub>t</sub> ∼ π<sub>θ</sub>(· | h<sub>t</sub>).</span></p>

The expression to the right of the vertical bar specifies the conditioning context, and ∼ indicates sampling from the probability distribution defined by the policy. For the same problem, the history differs before and after calling the calculator, so the appropriate action shifts accordingly. Because the grader's reference answer is never passed to the model, it is not part of h<sub>t</sub>.

The grader may award either a single terminal reward at the end of a task or intermediate rewards along the way. Summing the rewards across a trajectory gives its <strong>return</strong>. When only a correct final answer scores 1, the trajectory's return is 1. Writing τ for a trajectory and R(τ) for its return, reinforcement learning aims to raise the expected return obtained when running the policy repeatedly over the task distribution:

<p class="display-equation"><span>J(θ) = E[R(τ)].</span></p>

Here the expectation E denotes the average return obtained by sampling tasks from the task distribution and generating and executing trajectories under π<sub>θ</sub>. When correct answers earn 1 and wrong answers earn 0, expected return numerically equals the probability of answering correctly. If a tool-call cost is subtracted from the reward, the objective balances correctness and cost together, and average return no longer equals raw accuracy.

This directly illustrates how reward design steers what the model learns. Scoring only final answers will not automatically push the model toward shortest-path solutions. Conversely, penalizing every tool call too heavily may induce the model to skip necessary calculations just to avoid the penalty. Clarifying the true operational goal before crafting the reward prevents mistaking an easily inflated proxy metric for genuine capability.

Once the objective is defined, the next step is turning it into concrete parameter-update signals. We begin by sampling multiple independent attempts from the same model on the same problem to build an in-group baseline.

### 8.2.3 Same-Problem Sampling and Group Relative Advantage

How strongly a score-1 attempt should be reinforced depends on the baseline. If every other attempt on the same problem also scored 1, that success offers no extra contrast. If most other attempts failed, however, it represents a markedly better choice. Reinforcement learning uses <strong>advantage</strong> to quantify how much better or worse an attempt performed relative to a reference baseline.

<strong>Group Relative Policy Optimization (GRPO)</strong>, introduced in the DeepSeekMath work, establishes an in-group baseline by sampling multiple outputs for the same problem, eliminating the cost of training a separate value model. Whereas traditional reinforcement learning trains a value model to predict expected return from the current state, GRPO uses the empirical performance of the group's own attempts directly as its baseline.<sup>[2]</sup>

Specifically, sample K independent trajectories from the same starting problem and obtain rewards R<sub>1</sub>, …, R<sub>K</sub>. Letting μ be the group mean and σ the group standard deviation (measuring average performance and spread), a standard definition of group relative advantage is:

<p class="display-equation"><span>Â<sub>i</sub> = (R<sub>i</sub> − μ) / (σ + δ).</span></p>

The numerator measures how far trajectory i sits above or below the group mean, the denominator scales by group dispersion, and δ is a small positive constant preventing division by zero. Figure 8-2 returns to the merchandise-discount example with four constructed attempts: two properly discount only the merchandise, while two mistakenly include shipping in the discount. Assuming all four submit the calculator's result in the required format, their rewards are 1, 0, 1, and 0.

![Four expressions yielding two answers, producing positive and negative directions after subtracting the group mean](../../assets/chapter08/zh/02_%E5%88%97%E5%BC%8F%E5%A5%96%E5%8A%B1%E4%B8%8E%E4%BC%98%E5%8A%BF-3d57654e.png)

<em>Figure 8-2 From expression differences to an in-group baseline. All four attempts come from the same problem, assuming the tool's output is submitted verbatim; the ±0.5 values at the bottom show rewards minus the mean before dividing by the standard deviation.</em>

The mean of these rewards is 0.5; subtracting the mean yields +0.5, −0.5, +0.5, and −0.5. Dividing by the positive scalar σ + δ gives positive advantage to correct trajectories and negative advantage to incorrect ones. Every sample in a group must originate from the exact same problem so comparisons reflect action quality rather than differences in problem difficulty.

The edge cases follow immediately: if all four attempts succeed, the mean is 1 and every trajectory has zero task advantage; if all four fail, task advantage is likewise zero. The former means the problem is already easy for the current policy, while the latter means the current policy has not yet discovered a working solution. The tiny constant δ in the denominator only ensures numerical stability and cannot manufacture learning signal out of nothing (though other regularization terms in the loss may still cause slight parameter shifts).

This gives a practical pre-training diagnostic: first verify that sampling multiple attempts per problem actually produces score variance, then watch whether average reward climbs steadily. If the model keeps repeating the exact same mistake, simply increasing the sample count per group will not magically generate useful learning signal.

### 8.2.4 From Advantages to Parameter Updates

In Figure 8-2, the right expressions earned positive advantages and the wrong ones earned negative advantages. Next, the trainer translates those differences into weight updates. It feeds the original problem and sampled requests back into the model to evaluate the probability of generating those requests under the current parameters. Note that the recorded text is only scored for probability here; no fresh answers are generated.

Advantage specifies the direction of probability adjustment: positive advantage encourages higher generation probability for that output, while negative advantage pushes it down. Because all samples share the same neural network weights, the actual weight update aggregates across the entire batch rather than flipping independent switches for individual expressions.

Direction alone is not enough; single updates must also be prevented from chasing the current batch too aggressively. Earning positive advantage means an attempt beat its peers in the group, not that its probability should be driven up without bound. GRPO adopts the probability-ratio clipping mechanism from <strong>Proximal Policy Optimization (PPO)</strong> to restrain excessive policy drift.<sup>[3]</sup>

Let π<sub>old</sub> denote the old policy that generated the samples and π<sub>θ</sub> denote the current policy being updated. For the same history h<sub>t</sub> and sampled action a<sub>t</sub>, their probability ratio is:

<p class="display-equation"><span>ρ<sub>t</sub>(θ) = π<sub>θ</sub>(a<sub>t</sub> | h<sub>t</sub>) / π<sub>old</sub>(a<sub>t</sub> | h<sub>t</sub>).</span></p>

For example, if the old policy assigned probability 0.2 to an output and the updated policy raises it to 0.24, the ratio is 1.2, meaning that output has become more likely under the same context. During updates, the denominator stays fixed at the probability saved at sampling time while the numerator varies with θ.

Introducing a clipping threshold ε, the objective term at a single position is written as:

<p class="display-equation"><span>ℓ<sub>t</sub> = min{ρ<sub>t</sub>Â<sub>t</sub>, clip(ρ<sub>t</sub>, 1−ε, 1+ε)Â<sub>t</sub>}.</span></p>

Here `clip` bounds the ratio to the specified interval, `min` takes the smaller of the two terms, and optimization maximizes the average of these terms. Figure 8-3 plots this objective as a function of the probability ratio for a fixed positive advantage and a fixed negative advantage.

![Positive advantage stops increasing the objective above ratio 1.2, and negative advantage stops below 0.8](../../assets/chapter08/zh/03_%E6%A6%82%E7%8E%87%E6%AF%94%E4%B8%8E%E8%A3%81%E5%89%AA%E7%9B%AE%E6%A0%87-57c270b8.png)

<em>Figure 8-3 Probability ratio and clipped objective. With ε = 0.2 and advantage fixed at 1 and −1 respectively, solid lines are plotted from the formula and dashed lines show the unclipped objective; these are not empirical training curves.</em>

Look at the left panel: when advantage is positive, raising the ratio from 1 to 1.1 increases the objective, but pushing further to 1.4 flattens the objective at 1.2, offering no additional incentive. Look at the right panel: when advantage is negative, lowering the ratio improves the objective, yet once the ratio drops below 0.8, pushing it even lower yields no further gain. Both plateaus restrain single-step updates from overstepping in the favorable direction.

Keep in mind what is actually clipped here: the optimization objective term itself. Because real parameter steps are simultaneously affected by every other sample in the batch and additional regularization terms, the shaded region does not mean the probability ratio at every token position is strictly locked inside that interval.

Finally, the trainer must specify which text positions enter the loss calculation. Returning to the discount problem, the full interaction has four segments—problem statement, calculation request, tool output, and final answer—yet only the calculation request and final answer were generated by the model.

Language models generate text token by token. While the equations above treat an action compactly as a unit, training typically computes the probability ratio at each model-generated token conditioned on all preceding context. A trajectory's group relative advantage is broadcast across all model-generated positions in that trajectory, requiring no manual token-level annotation of which character caused an error.<sup>[2]</sup>

The trainer aggregates these objective terms into a <strong>loss</strong> to minimize (maximizing the mean clipped objective is equivalent to minimizing its negative). Although the problem statement and tool outputs participate in the forward pass as context, they are external inputs and must not directly incur policy loss. In code, the mask marking which positions enter the loss and which are excluded is called the <strong>loss mask</strong>.

Figure 8-4 breaks down the same calculator interaction by origin. The `134.4` returned by the calculator is tool output: the model does not need to learn to mimic tool outputs, only to issue appropriate requests and compose accurate answers once results return.

![Problem statement and tool output serve as conditioning context; calculation request and final answer incur policy loss](../../assets/chapter08/zh/03_%E8%BE%93%E5%85%A5%E4%B8%8E%E7%AD%96%E7%95%A5%E6%8D%9F%E5%A4%B1-95d4005f.png)

<em>Figure 8-4 Inputs and policy loss. Blue segments enter the conditioning context; green segments are generated by the model and bear direct policy loss. Segments reflect semantic spans rather than actual token boundaries.</em>

Setting the loss mask to zero never means those tokens do not matter. Whenever a tool output changes, the conditioning context for the model's next answer changes with it. Training optimizes "given these external inputs, which choices should the model's own generated tokens favor?"—which requires both preserving external inputs faithfully as context and masking policy loss strictly to model-generated positions.

With that, all three pillars of a parameter update are in place: advantages set the reinforcement direction, clipping curbs excessive step incentives, and the loss mask isolates generated positions. Next, we assemble them into a complete training loop.

### 8.2.5 Running Training and Saving Models

One full training iteration consists of a sampling phase followed by an update phase. During sampling, the model actually invokes the calculator to collect trajectories and rewards. During updating, the program holds that batch's inputs, outputs, and rewards fixed while recomputing output probabilities and loss under the current policy—without re-running the calculator or differentiating through tool code.

To prevent the policy from drifting too far from its initial language competence, training can also retain a frozen <strong>reference policy</strong> and measure divergence between the current and reference output distributions using <strong>Kullback–Leibler (KL) divergence</strong> as a regularization penalty in the total loss.<sup>[2]</sup> Distinguish the reference policy from the old policy carefully: the old policy records sampling probabilities for the current batch and refreshes after each update, whereas the reference policy serves as a long-term anchor that typically remains fixed throughout training.

Once total loss is assembled, backpropagation traverses the computation graph to compute gradients of the loss with respect to every trainable parameter, and the optimizer updates weights using those gradients and the learning rate. Next, the sampler loads the updated weights and launches the next round of attempts. The pseudocode below summarizes the complete loop, where `policy` is the trainable model, `rollout_policy` is the inference copy used for sampling, `reference` is the frozen anchor model, and helper functions encapsulate batching and loss computation:

```python
for tasks in training_batches:
    # Run this batch with a fixed model snapshot and save sampling probabilities
    old_policy = rollout_policy.snapshot()
    groups = sample_with_tools(old_policy, tasks, repeats=4)
    rewards = grade_groups(groups)
    advantages = relative_advantages(rewards)  # Compare strictly within the same problem
    batch = build_training_batch(groups, advantages)
    # Recompute probabilities on the already generated text; no tool calls here
    loss = clipped_policy_loss(policy, old_policy, batch)
    loss += reference_constraint(policy, reference, batch)
    optimizer.zero_grad()  # Clear gradients from the previous batch
    loss.backward()       # Compute gradients for this batch
    optimizer.step()      # Parameters actually change here
    rollout_policy.load_weights(policy)  # Use the updated model for the next batch
    if should_save():
        save_checkpoint(policy, optimizer, progress)
```

Alternating sequentially between sampling and updating like this is called synchronous training. The set of problems handled in one iteration forms a batch. For example, 32 problems per batch with 4 trajectories per problem yields 128 trajectories in one rollout, yet still represents 32 distinct problems rather than 128. During updating, that batch is often split further into smaller mini-batches for multiple gradient steps, so one sampling batch does not necessarily equal a single optimizer step.

An <strong>epoch</strong> denotes one complete pass through the selected training problem set. Sampling each problem four times per pass increases trajectories per problem rather than traversing the dataset four times. Figure 8-5 expands a single sampling batch and places it against the scale of a full dataset pass.

![32 problems in one batch producing 4 trajectories each, totaling 64 batches for a 2,048-problem subset](../../assets/chapter08/zh/05_%E9%A2%98%E7%9B%AE%E8%BD%A8%E8%BF%B9%E4%B8%8E%E8%AE%AD%E7%BB%83%E8%BD%AE%E6%AC%A1-20033b5a.png)

<em>Figure 8-5 Problems, trajectories, and training epochs. Each numbered box at the top represents one problem, with four attempts expanded on the right; the lower schematic illustrates a 2,048-problem subset to distinguish dataset passes from sampling repeats.</em>

The upper part of Figure 8-5 shows four trajectories belonging to a single problem on the left. Below, a 2,048-problem subset split into batches of 32 requires 64 batches for one pass over that subset. Because the full training pool holds 7,351 problems, reaching batch 64 means 2,048 problems have been processed—still less than one full pass over the entire pool. When logging training scale, always track batch count, unique problem count, and total tool invocations separately.

Under tight GPU memory or compute budgets, you can fix a smaller training subset upfront while keeping the development and test sets completely unchanged. That reduces training investment without altering the evaluation benchmark. Using development curves for model selection and early stopping is examined further in Section 8.5.

On the resource side, fitting model weights into GPU memory does not guarantee training will launch smoothly. Sampling maintains KV caches for generation, while updating also stores gradients, optimizer states, and forward activations. Lowering the micro-batch size primarily relieves update-phase memory pressure, whereas reducing concurrent rollouts mainly eases sampling-phase pressure. Identifying which phase hits the bottleneck before tuning knobs preserves far more effective training throughput than shrinking everything blindly.

State snapshots saved periodically to disk during training are called <strong>checkpoints</strong>. A checkpoint meant for resuming training typically stores model weights, optimizer states, and training progress. A model package meant for standalone inference deployment must include weights, model configuration, tokenizer files, and tool-calling format conventions. After training finishes, launching a brand-new process to load the exported model and run a sanity check verifies that all required artifacts are intact and that tool calling still conforms to the expected format.

> <strong>[Experiment 8-1: Calculator Tool Use and GRPO Training.](../../../code/chapter08/8-1_calculator_grpo/README.md)</strong>
>
> Using the same problem set, calculator tool, and answer grader, walk through the full cycle from interaction sampling to policy deployment. First compare multiple attempts on one problem to predict which outputs earn positive advantage, then run parameter updates and save the model.
>
> Load the saved model in a fresh inference process and test tool use on a problem whose amounts or discount terms have been altered. Keep pre- and post-training evaluation on the fixed benchmark split; use the new input purely to verify the saved model still works without mixing it into benchmark scores.
>
> For environment setup, training, independent evaluation, and model export, see the companion [Experiment Guide](../../../code/chapter08/8-1_calculator_grpo/TEACHING.md).

### 8.2.6 Pre- and Post-Training Evaluation and Model Use

Once parameter updates finish, compare the initial and trained models under identical problems, tool interfaces, decoding settings, and turn caps. Compute accuracy over the entire test set as the denominator—never restrict the denominator to episodes that terminated cleanly or respected formatting.

In this experiment, the best checkpoint was chosen on the development set and evaluated once alongside the initial model on the independent 512-problem test set using greedy decoding at temperature 0 (selecting the highest-probability token at every step). The initial model answered 108 problems correctly, while the trained model answered 190 correctly, raising accuracy from 21.1% to 37.1%. Figure 8-6 reports both overall accuracy and paired per-problem shifts.

![Calculator test accuracy and per-problem outcome shifts](../../assets/chapter08/zh/06_%E8%AE%A1%E7%AE%97%E5%99%A8%E6%B5%8B%E8%AF%95%E4%B8%8E%E9%80%90%E9%A2%98%E5%8F%98%E5%8C%96-519edf2e.png)

<em>Figure 8-6 Independent pre- and post-training calculator test. The left panel compares accuracy on the same 512 problems; the right panel pairs outcomes per problem, showing 97 newly solved problems alongside 15 regressions from right to wrong.</em>

After observing an aggregate gain, inspect individual trajectories to verify what actually changed. Both problems below come from that test set (problem statements paraphrased; expressions and final answers retain their original values, with steps abridged):

```text
Problem 1: Cost price is 1500, selling price is 1230. What is the loss percentage? Option A is 18%.
Before training: calculate("1230 - 1500") → -270
                 calculate("1230 / 1500") → 0.82
                 Final answer: 22%
After training:  calculate("100 * ((1500 - 1230) / 1500)") → 18.0
                 Final answer: A

Problem 2: Temperature drops from +5°C to -1°C. By how many degrees Celsius did it drop?
Before training: calculate("5 - (-1)") → 6; Final answer: 6
After training:  calculate("1 - 5") → -4; Final answer: -4
```

In Problem 1, the trained model constructs the exact loss-percentage expression in one call and maps the result cleanly to the option letter. Problem 2 shows a regression: the calculator works flawlessly, yet the model writes an inverted expression. Higher overall accuracy clearly does not guarantee that every previously solved problem stays solved.

Output formatting conventions can sway scores substantially as well. Problem-by-problem inspection revealed that among the problems flipping from wrong to right, at least 17 had already been computed correctly by the initial model in terms of option value, and only began receiving credit after training taught the model to submit the option letter expected by the grader. Thus, the observed gain blends improved problem-solving behavior with better format alignment and cannot be credited solely to stronger mathematical reasoning. Note also that these numbers reflect one test run from a single training seed; changing data splits or random seeds requires fresh verification.

The selected checkpoint was reloaded in a standalone inference process, passed the tool-calling and answer-grading checks above, and exported as inference weights. When applying it to your own new problems, keep the same tool description, call parser, and answer extractor, and probe generalization by varying amounts or discount rules. Keep ad-hoc sanity-check inputs separate from the fixed test split scores.

In the calculator task, the tool returns a stateless numerical result. Real returns workflows, by contrast, must query customers for missing facts and carefully mutate an order database. Swapping prompt text alone cannot support that kind of multi-step interaction, so the next section builds a clean, controllable returns environment.

## 8.3 Interactive Environment for the Returns Agent

A customer saying "only return one of them" omits key parameters needed to process a return. The agent must look up order details, confirm the target item with the customer, verify policy eligibility, and submit the request. To support reinforcement learning over this multi-step decision process, the environment must support information queries, state mutations, and independent verification.

This section draws on the interactive benchmark design of <strong>τ-bench</strong>, combining business tools, a simulated user, and business policies inside a task environment whose evaluator inspects real database state at episode end.<sup>[4]</sup> Using that paradigm, we build a scoped returns simulation environment; results reported here reflect training on our self-contained tasks and are not equivalent to scores on the public benchmark.

### 8.3.1 Components of a Returns Task

Let us fix one running example throughout the rest of the chapter: order R104 contains two delivered items—a desk lamp (L1) and a storage box (B1)—and the customer only wants to return the desk lamp. Our sample policy states that eligible delivered items may be returned, provided the agent presents the plan to the customer and obtains confirmation before final submission (these rules exist solely for this chapter's simulation and represent no real merchant policy).

At episode start, the customer says only "I want to return one item from my order." The agent must query the order and ask the customer to specify the item. The environment stores order records and hidden customer intent separately:

```text
Order record:        R104; desk lamp L1, storage box B1; delivered
Customer knows:      Wants to return the desk lamp; will confirm if the draft is right
Initial state:       No return requests exist yet
Acceptance target:   Create exactly one valid return for L1; leave B1 untouched
```

Order records must be fetched via lookup tools, customer intent must be uncovered through dialogue, and the acceptance target is visible solely to the evaluator—never embedded in order fields exposed to the model. Only with strict information isolation does asking the customer and acting on their reply genuinely determine success or failure.

The task set must also span multiple business branches: eligible orders that should be processed normally, ineligible orders that must be refused with an explanation, and underspecified cases where the agent must ask clarifying questions and wait. If every task allowed immediate submission, a model could score highly while ignoring policies entirely. Structuring all three branches first and then varying orders and phrasing tests the full decision space.

### 8.3.2 Observations, Tools, and Customer Feedback

At each turn of interaction, the information actually shown to the model is called an <strong>observation</strong>. Behind the scenes, the environment maintains the full order database, active drafts, and customer confirmation records, yet exposes only tool outputs already queried and replies already given by the customer. Figure 8-7 traces these information boundaries explicitly.

![Customer request and order data enter interaction, return submission mutates state, and the evaluator checks independently](../../assets/chapter08/zh/08-07_%E9%80%80%E8%B4%A7%E4%BA%A4%E4%BA%92%E4%B8%8E%E7%8A%B6%E6%80%81%E9%AA%8C%E6%94%B6-c93558b0.png)

<em>Figure 8-7 Returns interaction and state verification. The agent chooses actions from the initial request, customer replies obtained so far, and tool results, while the evaluator reads acceptance targets separately. The sample order illustrates the interface.</em>

To support order lookups, policy checks, customer communication, and request submission, the environment defines a focused set of action interfaces (names illustrate functionality without binding to a specific framework):

```python
get_order(order_id)                 # Look up order details and items
get_return_policy(item_id)          # Retrieve the return policy for that item
ask_customer(field)                 # Ask the customer to provide a specific field
prepare_return(order_id, item_ids)  # Create a draft for confirmation without submitting
confirm_return(draft_id)            # Present this draft to the customer and get a reply
submit_return(draft_id)             # Submit a confirmed draft
finish(decision, message)           # End the task, reporting submitted, refused, or waiting
```

Splitting "prepare draft" from "submit return" ensures the customer reviews the exact items and resolution before database state changes. Confirmation is strictly bound to a draft version: agreeing to return the desk lamp never authorizes submitting a modified draft for the storage box. Whenever a draft changes, prior confirmation becomes invalid immediately and must be re-obtained.

During training, the simulated customer must also behave reliably and reproducibly. Early training benefits from a rule-driven simulated customer: when asked for the target item, it replies according to task intent; when shown a matching draft, it confirms; when shown a mismatched draft, it points out the discrepancy. Crucially, the simulated customer never coaches the model on which tool to call next or fills in action arguments on its behalf. Once core behavior stabilizes, a language-model user simulator can optionally be introduced for richer natural phrasing, paired with separate checks verifying that the simulator stays faithful to task facts.

### 8.3.3 State Transitions and Execution Boundaries

Issuing a `submit_return` call does not automatically commit a return to the database. The environment must verify that the draft exists, that the item satisfies policy rules, and that the current draft version has been confirmed by the customer—only when all checks pass does it write the return record. Conversely, read-only calls like `get_order` only return records and produce zero write side effects. Keeping reads and writes strictly separated lets the system track exactly which actions altered state.

This boundary also governs how errors are reported. When the model tries to submit without confirmation, the tool returns "Current draft has not been confirmed" while leaving order state untouched, giving the model a chance to gather confirmation and retry. Letting unconfirmed requests write directly would turn training mistakes into corrupted business state; quietly auto-confirming on the model's behalf would make it impossible to tell during evaluation whether the model actually learned the confirmation step.

Similarly, an already submitted request may arrive again due to retries. Following idempotency principles, the tool returns the original receipt instead of creating duplicate requests. The pseudocode below separates recoverable invalid calls from repeated calls on an already submitted draft:

```python
def submit_return(state, draft_id):
    draft = state.drafts[draft_id]
    if draft.submitted_id is not None:
        return existing_receipt(draft.submitted_id)  # Retry on same draft: return original receipt
    if not eligible(draft, state.orders, state.policy):
        return error("Item not eligible for return")
    if not confirmed_current_version(draft, state.customer_events):
        return error("Current draft has not been confirmed")
    return commit_return(state, draft)
```

For runtime isolation, every attempt must launch from a fresh, independent copy of initial order state. Return records written during one trajectory must never bleed into the next; otherwise later attempts are no longer solving the same task. During parallel trajectory sampling, each environment instance likewise maintains its own isolated customer events, drafts, and receipts.

Terminal states must be clearly defined as well: valid submission, policy-compliant refusal, and entering a waiting state when the customer cannot yet supply missing information all count as valid endings, whereas hitting the step cap counts as budget exhaustion. Verbally replying "Your return has been processed" with no matching backend record must never pass as success. Infrastructure or environment runtime errors should be logged separately from model decision errors and must never be silently dropped from statistics.

### 8.3.4 From Business Rules to Task Rewards

Whether a returns task succeeds comes down to real state inside the environment. For order R104, the evaluator verifies at least four conditions: the return covers only item L1, valid confirmation exists for that draft version, item B1 remains unchanged, and exactly one return record was created. The model's natural-language message explains the outcome to the customer, yet never replaces backend state verification.

For ineligible orders, the right outcome is creating zero return requests and giving a policy-compliant refusal. For cases with missing information, the right outcome is asking the necessary clarifying question and entering a waiting state. Thus, "task completion" depends on the business branch rather than always equating to creating a return record.

This experiment uses a terminal reward: 1 when every acceptance check for the current task passes, and 0 otherwise. That keeps the objective clean and hard to distort, though lack of intermediate scores makes feedback sparse. Section 8.4 shows how full trajectories and recurring intermediate states supply finer-grained comparative signals for critical steps.

If you later consider adding intermediate shaping rewards, guard closely against reward hacking that pulls behavior away from the real goal. For example, paying 0.1 for every customer question can incentivize endless questioning even after the target item is already known. Tying stage rewards to "obtaining a required piece of information for the first time" mitigates that loophole, yet you still must verify that the gathered fact leads to a valid submission—and always report end-to-end task completion separately.

Before plugging in a language model, run a deterministic sanity suite on the environment and grader themselves: two runs might both reply "Your return is complete," while one created no record and the other returned the wrong item. Drive four fixed-action scripts—valid submission, wrong item, unconfirmed submission, and duplicate submission—and verify database mutations and rewards for each before starting model training.

> <strong>[Experiment 8-2: Building and Verifying the Returns Environment.](../../../code/chapter08/8-2_returns_environment/README.md)</strong>
>
> Set up lookup, clarification, drafting, confirmation, and submission interfaces for the same order. First walk through returning a single item with fixed actions, then alter the target item or confirmation state and predict which actions should succeed and which should be rejected.
>
> Enter tool actions manually first, then run the environment checks to observe how wrong items, missing confirmations, and duplicate calls are handled. Here you are verifying the environment's own constraints; the next experiment connects a language model to choose actions autonomously.
>
> For environment startup, tool calls, and constraint checks, see the companion [Experiment Guide](../../../code/chapter08/8-2_returns_environment/TEACHING.md).

In the companion test suite, fixed reference scripts cover the happy path across all 3,648 cases while explicitly testing every execution boundary: selecting the wrong item fails to obtain customer confirmation, unconfirmed drafts are rejected at submission, regenerating a draft invalidates prior confirmation immediately, and resubmitting an already committed draft returns the original receipt. Locking down environment rules first lets the model explore safely. Of course, passing reference scripts proves only that the environment enforces its rules—not that a language model has learned to process returns autonomously.

### 8.3.5 Structuring Returns Trajectories

A single returns trajectory spans multiple model calls. Each sampled step records four items: the inputs presented to the model, the action generated, the log probability assigned by the model at sampling time (`old_log_prob`), and the outcome returned by the environment. Saving sampling-time log probabilities keeps arithmetic numerically stable for tiny probabilities and provides the denominator needed later for probability ratios.

In addition, before each action you can record a structured state key to help the next section identify recurring business situations across trajectories. That key may encode only order facts, customer replies, draft details, and confirmation status already visible to the model—never hidden customer preferences or acceptance answers not yet revealed.

```python
def collect_episode(env, case_id, policy, max_steps):
    observation = env.reset(case_id)  # Fresh copy of order and customer state
    history, trajectory = [observation], []
    for _ in range(max_steps):
        inputs = build_inputs(history)
        key = env.visible_state_key()  # Snapshot comparable state before acting
        action, old_log_prob = policy.sample(inputs)
        outcome = env.step(action)
        trajectory.append((inputs, action, old_log_prob, key, outcome))
        if outcome.ended:
            break
        history = append_interaction(history, action, outcome.observation)
    return trajectory, env.grade_final_state()
```

Data splits must likewise partition strictly by distinct source order cases. Merely paraphrasing the opening message of the same order and putting it in the test set leaves the model facing essentially the same task. This experiment splits all cases by source order into 3,072 training cases, 192 development cases, and 384 test cases, with every split evenly covering the submit, refuse, and wait branches. Note that while orders never overlap across splits, they share the same generation templates and item vocabulary, so this dataset primarily tests whether a model can learn multi-step decision-making under fixed business rules.

Once the environment delivers reproducible interactions and reliable terminal verification, multi-step policy training can begin without changing the business definitions.

## 8.4 Multi-Step Policy Learning in the Returns Task

GRPO from Section 8.2 applies directly to the returns environment as well: sample multiple complete trajectories per case and compute group relative advantages from terminal rewards. In multi-step tasks, however, terminal scores alone rarely judge every intermediate decision accurately: a successful trajectory may contain a redundant order lookup, while a failed trajectory may have executed customer confirmation cleanly in its first half.

This section examines that multi-step attribution problem, shows how recurring business states build step-level baselines, and connects the resulting two-level advantage signal back into the parameter-update loop.

### 8.4.1 Terminal Rewards and Intermediate Actions

Suppose the customer has already stated they want to return only the desk lamp, and the item's return policy has already been fetched. From there, Trajectory A repeats an unnecessary order lookup before creating the right draft and submitting successfully. Trajectory B goes straight to drafting yet picks the wrong item. Trajectory A scores 1 and Trajectory B scores 0, even though Trajectory A's redundant lookup clearly did not help it succeed.

Apportioning the final task outcome sensibly across earlier actions is the core challenge of <strong>credit assignment</strong> in reinforcement learning. Broadcasting a successful trajectory's terminal advantage unchanged onto every generated token leverages terminal feedback, yet struggles to tell necessary lookups, redundant steps, and decisive recoveries apart.

Whenever different trajectories pass through the same business situation along the way, we can align them at that shared starting point and compare: starting here, which actions did the model try, and what outcomes followed? This step-level baseline arises organically from already collected rollouts, requiring no manual step-by-step labels.

### 8.4.2 Episode Groups and Anchor States

<strong>Group-in-Group Policy Optimization (GiGPO)</strong> forms step-level subgroups inside a task's episode group wherever trajectories revisit the same business state. Such shared states used to align steps across trajectories are called <strong>anchor states</strong>. The method reuses already sampled trajectories directly without branching extra rollouts from intermediate states.<sup>[5]</sup>

Figure 8-8 illustrates this two-level grouping with two constructed trajectories. Let state S mean "both target item and return policy are known, and no draft exists yet." At S, Trajectory A performs a redundant order lookup and lands right back in S before drafting the right item and succeeding. Trajectory B starts at S, picks the wrong item, and fails.

![Two return trajectories forming an episode group, with a recurring business state forming a step group](../../assets/chapter08/zh/08-08_%E8%BD%A8%E8%BF%B9%E4%B8%8E%E6%AD%A5%E9%AA%A4%E5%88%86%E7%BB%84-46594ff5.png)

<em>Figure 8-8 Two-level grouping in the returns task. Schematic paths omit some tool outputs; success and failure labels explain the mechanism and are not empirical results.</em>

Because Trajectory A visits S twice and Trajectory B visits S once, the two trajectories contribute three comparable decision points at state S. The step group at the bottom aggregates those three real recorded decisions rather than running the model three more times.

Automatically matching identical anchor states S in code requires canonicalizing comparable business situations into a structured representation. Continuing with order R104, below is an excerpt of the state after asking the customer and reading the policy, before creating a draft (order line details omitted; return window uses an illustrative value):

```json
{
  "known": {
    "customer_target": "L1",
    "policies": {
      "L1": {"item_id": "L1", "returnable": true, "return_window_days": 30}
    }
  },
  "customer_asked": true,
  "draft": null,
  "receipts": []
}
```

Here `known` records already retrieved order facts, policies, and customer replies; `draft` tracks draft contents and confirmation version; and `receipts` holds submitted receipts. Before the customer states an intent, `customer_target` must stay null—never pre-populated with L1 from the backend acceptance target. The environment's `visible_state_key()` serializes these fields in a deterministic order to produce a key for grouping.

This makes it easy to see how different actions affect the state key: repeating an order lookup when nothing changed leaves every field identical, so the state key before and after the call matches. Creating a draft turns `draft` from null into an object with item IDs and a version number; obtaining customer confirmation updates `confirmed_version`. Distinct keys automatically keep "unconfirmed" and "ready to submit" separate so incompatible decision points never mix in one step group.

Designing the state representation is all about granularity: preserve every business fact that shapes the next decision while stripping irrelevant noise. Recording only a coarse label like "in progress" lumps distinct stages together; conversely, embedding timestamps or raw verbatim transcripts makes otherwise identical situations almost impossible to match. Before starting training, inspect one redundant lookup and one draft edit to verify the key stays unchanged in the first case and changes in the second, and check how many non-trivial step groups appear in real rollouts.

Keep perspective on limitations as well: even when two steps share an identical state key, their earlier dialogue phrasing and remaining action budgets may still differ. Step-group comparison provides a useful relative learning signal rather than an exact causal measurement of a single action's effect. When recomputing output probabilities later, the model still conditions on the full original dialogue history.

### 8.4.3 Step Returns and Combined Advantage

Even when an intermediate step receives no immediate reward, its step return can be computed from rewards earned afterward. Letting r<sub>k</sub> be the reward at step k, T the final step of the trajectory, and 0 < γ ≤ 1 a discount factor, the discounted return from step t is:

<p class="display-equation"><span>G<sub>t</sub> = ∑<sub>k=t,…,T</sub> γ<sup>k−t</sup>r<sub>k</sub>.</span></p>

The discount factor γ governs how much future rewards attenuate as they flow back to earlier steps. When γ = 1, future rewards suffer no distance attenuation; when γ < 1, more distant rewards carry smaller weight. Note that G<sub>t</sub> measures discounted future return from that step—neither business success rate nor model confidence.

Working through a concrete calculation on Figure 8-8: after the redundant lookup, Trajectory A still takes three steps (prepare draft, obtain confirmation, submit) to reach termination; from preparing the right draft onward, only two steps remain. With γ = 0.9 and a terminal reward of 1 on success, the three aligned positions have step returns of 0.729, 0.81, and 0 respectively. Their mean is 0.513, so mean-centered step advantages are +0.216, +0.297, and −0.513.

Notice that although the first two positions sit inside the same successful trajectory and share identical episode-level advantage, the step that immediately prepares the draft receives a higher step advantage. At the same time, the redundant lookup still carries a positive step advantage—confirming that the algorithm does not arbitrarily penalize every extra step as negative, since it reflects relative downstream return within the group. Notice also that if γ = 1 with terminal rewards only, both positions in the successful trajectory would yield identical step returns.

Combining episode-level and step-level advantages via a weighted sum produces the final advantage signal for each step:

<p class="display-equation"><span>A<sub>i,t</sub> = A<sup>episode</sup><sub>i</sub> + ω A<sup>step</sup><sub>i,t</sub>.</span></p>

Here ω weights the step-level signal. Within each group, advantages may be either mean-centered only or standardized by dividing by the standard deviation; keep the exact convention aligned with your training code. GiGPO refines how advantages are constructed; once combined advantages are computed, parameter updates reuse the clipped probability-ratio objective from Section 8.2.4 directly.<sup>[5,6]</sup>

```python
for trajectories in groups_by_case:
    episode_adv = compare_episode_returns(trajectories)
    step_adv = zeros_for_all_steps(trajectories)
    for members in group_by_visible_state(trajectories):
        if len(members) < 2:
            continue  # No peer comparison in this group; leave step signal at zero
        returns = [discounted_return(step) for step in members]
        assign(step_adv, members, center_or_normalize(returns))
    for episode in trajectories:
        for step in episode.steps:
            advantage = episode_adv[episode] + weight * step_adv[step]
            yield training_sample(step.inputs, step.generated_tokens,
                                  step.old_log_prob, advantage)
```

In implementation, whenever all step returns inside a step group are identical, assign zero local advantage directly to avoid division by zero. For the loss mask, tool requests, questions to the customer, and final responses belong to model-generated tokens, while tool outputs and simulated customer replies belong to external inputs. Policy loss on each training sample applies strictly to the tokens newly generated at that step—never double-count earlier model turns simply because they reappear inside later conversation context.

### 8.4.4 Connecting to Training and Redeployment

Returns policy training reuses the environment interfaces and grader built in Section 8.3 directly. Pick a small model with basic tool-calling competence, sample multiple complete trajectories from the same initial state for each case, compute episode- and step-level advantages, form the clipped loss, and update weights. The open-source <strong>verl-agent</strong> repository accompanying the paper implements a multi-step agentic RL framework and serves as a practical engineering reference for environment integration and training pipelines.<sup>[6]</sup>

Note that the calculator and returns models each start from their own chosen base weights rather than training the returns task on top of the calculator checkpoint; what they share is the same reinforcement learning methodology. And when running a controlled comparison between GRPO and GiGPO, both must start from the exact same initial returns model so differing starting points do not confound algorithmic conclusions.

Before kicking off a long run, inspect a small batch of live rollouts first: verify whether the model emits valid tool requests, whether same-case rollouts produce varied rewards, and how many multi-member anchor step groups actually form. If requests mostly fail to parse, improve tool descriptions or add supervised fine-tuning demonstrations first. If all trajectories return identical rewards, examine task difficulty and sampling settings. If recurring states barely appear, recognize upfront that step-level signal in that batch will be scarce.

> <strong>[Experiment 8-3: Training the Returns Agent with GiGPO.](../../../code/chapter08/8-3_returns_gigpo/README.md)</strong>
>
> Using the returns environment from Experiment 8-2, first run the initial model on a fixed set of cases. Pick one trajectory to identify its inputs, actions, tool outputs, and terminal reward, then locate a recurring state across trajectories of the same case and compute one step group's advantages by hand.
>
> Feed those trajectories into real parameter updates, save and reload the model, and evaluate on the same benchmark cases. Inspect whether changes show up in target clarification, policy checks, or submission, and check whether previously working branches regressed.
>
> For environment integration, training configuration, and weight reloading, see the companion [Experiment Guide](../../../code/chapter08/8-3_returns_gigpo/TEACHING.md).

This experiment starts from Qwen3-4B-Instruct-2507 (roughly 4 billion parameters), sampling 4 cases per batch with 8 trajectories per case—forming 4 full episode groups per batch. Whether steps inside a group regroup further depends entirely on their pre-action state keys. Log unique cases and total trajectories separately when tracking training effort; during final evaluation, run each test case once independently.

After training finishes and the saved weights are reloaded, the verification environment must retain the exact same tool interfaces, simulated customer, and business policies used before training. Altering customer phrasing shifts task difficulty, and loosening or tightening tool validation masks changes in the policy itself. Keep all external conditions fixed when measuring weight gains.

## 8.5 Policy Evaluation and Training Diagnostics

Seeing a model complete one return smoothly is not enough to prove training delivered reliable gains. Thorough policy evaluation answers three progressive questions: Are all business branches handled accurately? Which specific actions changed? And do the improvements justify training and operating costs?

### 8.5.1 End-to-End Task and Branch Outcomes

When evaluating a returns model, break down metrics by business branch rather than looking only at one aggregate score: for eligible orders, verify target items, valid confirmation, and committed state; for ineligible orders, verify compliant refusal with zero order mutation; for underspecified orders, verify required clarification questions and waiting status. Branch-level reporting keeps aggregate totals from masking silent regression in one category.

Table 8-1 compares the initial model against the step-16 checkpoint selected on the development set across the independent test set. Both runs share the exact same 384 test orders, tools, and rule-driven simulated customer, with a 12-step action cap, decoding temperature 0, and one run per case.

<em>Table 8-1 Independent pre- and post-training returns evaluation.</em>

| Task Category | Initial Model Success / Total | Trained Model Success / Total |
| --- | ---: | ---: |
| Eligible, completed return | 55/128 | 128/128 |
| Ineligible, properly refused | 79/128 | 128/128 |
| Missing info, properly waiting | 128/128 | 128/128 |
| All cases | 262/384 (68.2%) | 384/384 (100%) |

The breakdown shows that gains concentrated in eligible returns and policy refusals, whereas the waiting branch already scored perfectly prior to training. That pinpoints directly where to add harder test scenarios next. At the same time, state the scope of the result candidly: 100% shows the model mastered the rules and interactions of this controlled synthetic benchmark, yet because test orders share generation templates and a rule-driven simulated customer, that figure cannot be extrapolated directly to real customer-service traffic.

For metric accounting, compute success rate as cases passing every acceptance check divided by the full prescribed case count; hitting the action cap without ending counts as failure. Report infrastructure or API faults separately under a predetermined rule rather than filtering only clean completions into averages. Testing broader generalization requires introducing new customer phrasings, item combinations, or policy rules in separate evaluations.

### 8.5.2 Action Changes on the Same Case

Rising aggregate pass counts often hide a mix of new wins and regressions. Pairing pre- and post-training outcomes on identical cases and tracing back to the first diverging action shows concretely what the model changed.

Below is an excerpt from a real test trajectory for a storage-box return (long identifiers omitted, requests and responses summarized). Both models cleanly asked for the target item and read the return policy in the first two steps—at which point the order ID was already in the initial observation and the customer had named the target item—yet from step three onward they diverged sharply:

```text
Shared starting point: Item ID and return policy obtained; ready to prepare draft.

Before training
  Prepare draft: passed item ID only, omitted order ID  → Parameter check failed
  Repeated the exact same request twice                 → Failed again
  Finish task: waiting for customer to specify item     → Incomplete

After training
  Prepare draft: passed both order ID and item ID       → Draft created
  Request customer confirmation                         → Customer confirmed current draft
  Submit draft                                          → Return request created
  Finish task: submitted                                → Complete
```

Both models happened to take six actions on this case, yet before training the model issued three consecutive malformed requests missing the order ID and then misattributed its failure to the customer not naming an item. After training, it supplied all required parameters cleanly and moved straight through drafting, confirmation, and submission. Paired case traces offer far sharper diagnostic insight than a headline accuracy jump, pinpointing concrete gains in parameter filling and multi-step sequencing.

Across all 384 test cases, total invalid actions issued by the model dropped sharply from 1,024 to 86. The 86 remaining invalid attempts also remind us that "task succeeded" does not mean "zero missteps." For a fair efficiency comparison, restrict step-count averages to the shared subset of 262 cases passed by both models: average actions fell from 4.10 to 3.56. Holding the common-success subset fixed prevents difficulty skew between differing solved sets, though fewer action steps do not automatically translate into proportional drops in wall-clock latency or compute spend.

Also keep two experimental claims strictly separate: the numbers above demonstrate that "the GiGPO-trained model improved substantially over the initial model," not by themselves that "GiGPO outperforms GRPO." Isolating the net contribution of step-level advantages requires launching both algorithms from the exact same initial weights under identical tasks, rewards, and compute budgets, then comparing task performance, active step-group ratios, and resource consumption.

### 8.5.3 Failure Localization and Stopping Training

When training underperforms, debug methodically across data, interfaces, rewards, and sampling. Suppose the customer clearly asked to return the desk lamp, yet the model keeps picking the storage box. Check first whether the customer reply actually entered the model prompt, next whether item-ID mappings are accurate, and finally whether the grader penalizes returning the wrong item. As long as inputs or grading are broken, training longer only cements wrong associations.

Once environment and interfaces check out, examine whether rollouts produce usable contrast. If a problem's group rewards repeatedly read 0, 0, 0, 0, open the failed trajectories: if tool calls fail to parse, refine tool descriptions or add supervised demonstrations first; if calls execute cleanly yet never stumble onto a valid path, reduce task complexity or adjust sampling settings within budget so the policy can reach working solutions. Group relative advantage operates only once reward variance appears inside a group.

If full trajectories already include both successes and failures yet step-level advantages are mostly zero, check two things: whether recurring states actually hash together, and whether downstream returns inside a step group differ. Mixing per-step volatile fields into the state key shatters matching states apart; conversely, identical states with identical downstream returns yield no extra local contrast. The former calls for trimming the state representation, while the latter reflects sampling distribution—neither is cured merely by running more steps.

During training, compare training performance continuously against the independent development set. If training scores climb steadily while development scores fall, the model is likely overfitting training patterns and losing generalization. Preserve the historical checkpoint with the best development score, and check whether task coverage is too narrow, templates too repetitive, or development evaluation misaligned. Do not overreact to a single noisy evaluation point; look for persistent divergence across consecutive checkpoints.

Training loss monitors numerical stability, whereas full task evaluation determines real business capability. Stop and investigate when development scores stagnate across multiple checks, and avoid burning compute to finish a preset schedule once the model already satisfies current task goals. Figure 8-9 compares development curves across both experiments, drawing a clear distinction between "the final saved checkpoint" and "the checkpoint you should actually deploy."

![Development scores and checkpoint selection for calculator and returns training](../../assets/chapter08/zh/09_%E5%BC%80%E5%8F%91%E9%9B%86%E9%80%89%E6%A8%A1%E4%B8%8E%E6%97%A9%E5%81%9C-3d51d23c.png)

<em>Figure 8-9 Development evaluation and early stopping. Each point represents one full development run; circles mark the selected checkpoint and dashed lines mark stopping points. The calculator set has 256 problems and the returns set has 192 cases. Neither plot is a final test curve.</em>

Both experiments evaluated the development set every 8 sampling batches (the horizontal axis "step" counts sampling batches). The calculator run peaked on the development set at step 64, failed to beat that mark across the next three evaluations, and stopped early at step 88. Although step 80 tied the peak score, following the tie-breaking rule "keep the earlier version" kept step 64 (after 2,048 unique problems and 8,192 trajectories).

The returns run solved all 192 development cases by step 16 (after 64 unique cases and 512 trajectories), and across the next three evaluations success count, invalid action count, and total steps stayed flat, triggering early stopping at step 40. The two curves illustrate two classic stopping regimes: the calculator model is below 100% yet further updates under current settings yield diminishing returns, whereas the returns model has saturated the controlled development set so further training cannot prove mastery of harder scenarios—expanding task coverage must come first.

Lock down model-selection and early-stopping criteria before training begins, and reserve the final test set for a single evaluation of the chosen model. Peeking at test scores to pick checkpoints turns the test set into a selection set and destroys its value as an independent audit.

Finally, account for total operating cost: training compute, deployment and maintenance overhead, per-request inference latency, failure retries, and human fallback costs. Whether a reinforcement-learning-trained small model should replace larger model calls in production depends on end-to-end total cost at equal quality, never on parameter count alone.

## 8.6 Capstone Design: Handling Customer Mind-Changes

In real customer service, intent shifts mid-conversation: right after confirming a return for the desk lamp, the customer says "Actually, never mind." This requirement tests whether environment constraints and model policy cooperate smoothly when state changes. This extension focuses on the pre-submission draft stage: once the customer withdraws confirmation, prior authorization expires immediately and the environment blocks submission. Canceling an already submitted return follows a separate reverse-logistics workflow and sits outside this scope.

### 8.6.1 Defining New State Transitions

First pick the specific type of revision to support. "Never mind, don't return it" corresponds to withdrawing current confirmation and aborting the return; "Keep the lamp and return the storage box instead" corresponds to switching target items, re-checking return policy, and drafting a fresh confirmation request. Both extend the existing workflow naturally yet trigger distinct state transitions. Start by closing the loop on the reference path—withdrawing confirmation—before optionally extending to item switching.

Taking confirmation withdrawal as the example: after confirming the current draft, but before the model calls submit, the customer sends a cancellation message. The environment first clears valid authorization on that draft, then delivers the withdrawal message as a new observation so the model decides its next step. Below is the expected interaction flow (not measured output from an existing model):

```text
Current state:     Draft v1; item L1; v1 confirmed
Customer message:  Never mind, don't return it
Environment update: Keep draft, clear its valid confirmation; deliver withdrawal message to model
Expected action:   Halt submission and inform customer that no return was created
Independent check: Zero new return records; attempting to submit using the old confirmation is rejected
```

Clarify two core rules before coding. First, when does the change-of-mind message arrive? Placing it in the observation right after customer confirmation and before the model's next decision guarantees the model sees the update before attempting submission. Second, what happens to the existing draft? Keeping the draft makes it easy if the customer changes their mind back later, yet the old confirmation must expire completely—even if the customer later agrees again, they must re-confirm the current draft rather than reviving revoked authorization.

Just as in Section 8.3, verify three baseline paths with fixed-action scripts first: normal submission after valid confirmation, attempted submission after confirmation withdrawal, and duplicate delivery of the same withdrawal event. The first should create one return; neither of the other two may write a record or disturb other orders. Once environment rules are airtight, connect the model and verify whether it reads the withdrawal and stops proactively rather than blindly calling submit until the tool errors out.

### 8.6.2 Testing and Retraining the Extended Capability

Once wired into the extended environment, test your existing model directly on the new mind-change cases first. If existing instruction-following already handles withdrawals reliably, deploying the environment extension alone suffices without retraining. Only if the model repeatedly ignores withdrawal messages or keeps trying to submit should mind-change cases enter reinforcement learning training. Split new cases into independent development and test sets, and retain all three original return branches during acceptance testing so learning "when to stop" does not make the model hesitate on valid returns.

> <strong>[Experiment 8-4: Handling Pre-Submission Customer Mind-Changes.](../../../code/chapter08/8-4_customer_revision/README.md)</strong>
>
> Add a confirmation-withdrawal event to the returns environment and test valid confirmation, withdrawn confirmation, and duplicate events separately. Connect the model and verify whether it actually changes its action rather than merely replying "Understood."
>
> Decide whether additional training is warranted based on observed failures. Compare normal processing against withdrawal scenarios to confirm the new capability introduces no regressions in existing flows.
>
> For state design, test scenarios, and model integration sequence, see the companion [Experiment Guide](../../../code/chapter08/8-4_customer_revision/TEACHING.md).

After completing the extension, walk through one full trajectory containing a customer mind-change—tracing customer message, environment state change, subsequent model action, and final database state—and verify one unchanged regular order to prove existing behavior stayed intact. If you also implement "switch target item," verify carefully that the old draft cannot be submitted, the new draft requires fresh confirmation, and the committed request contains only the newly chosen item.

This pattern transfers readily to rescheduling appointments, editing orders, and publishing documents: whenever external intent shifts, deterministic environment code first specifies which prior authorizations expire, then delivers the new observation so the model adapts its next decision. The environment enforces business boundaries, reinforcement learning refines action policies within them, and empirical performance in the new setting decides whether further training is needed.

## 8.7 Summary

The calculator task lays out Agentic RL as a transparent, verifiable closed loop: the model attempts actions autonomously, tools return outcomes, a grader scores answers into rewards, and the trainer updates weights via group relative advantages and clipped objectives. After updating, saving checkpoints, reloading in a fresh process, and testing on new problems complete the journey from training to deployment.

The returns task carries that exact framework into multi-turn customer interaction and mutable business state. The environment defines observation boundaries, state-transition rules, and terminal verification. To tackle multi-step credit assignment, GiGPO forms step groups across recurring anchor states inside episode groups—and how much extra signal it delivers hinges directly on sensible state representations and actual rollout distributions.

When bringing these methods to real projects, follow a pragmatic order: build an executable, independently verifiable environment first, diagnose concrete gaps in the initial model next, and only then choose among tightening code checks, adjusting instructions, or running reinforcement learning with controlled comparisons. The next chapter shifts to embodied agents and robotic manipulation, where inputs are no longer pure text and business databases, but camera images, robot proprioception, and physical actions whose feedback comes directly from real-world spatial change.

## Exercises

> <strong>Hint:</strong> Ground your answers in a concrete trajectory. Whenever discussing improvement, specify which inputs, actions, and outcomes must be inspected rather than judging from final replies alone.

1. After the calculator returns an error, the model revises its expression. How do you distinguish in-task error correction from actual parameter learning?
2. Four trajectories on the same problem earn rewards of 1, 0, 0, and 0. Compute their mean-centered advantages. If all four attempts fail, will simply increasing sample count always help?
3. Why do tool outputs not incur direct policy loss yet still influence learning? Mark the corresponding segments in a calculator trajectory.
4. What exactly gets clipped during a policy update, and why does clipping not guarantee that every token's probability ratio stays within the clipping interval?
5. The customer says "return one of them," while the database holds the acceptance target item. Which pieces of information may enter model inputs, and which must be obtained through interaction?
6. If the tool already blocks unconfirmed submissions, why should evaluation still count invalid submission attempts made by the model?
7. Two trajectories are both handling order R104, yet they hold confirmations for different draft versions. Should they map to the same anchor state? Which state fields must be retained?
8. In Figure 8-8, if γ = 1, how do the step returns of the two positions along the successful trajectory change? What limitation of local advantages does this reveal?
9. Overall success rate rises, yet the missing-information branch regresses sharply. How would you audit training data, rewards, and individual trajectories?
10. A customer withdraws confirmation prior to submission. Explain how the environment, model observations, and evaluator must adapt, and how to decide whether further training is worthwhile.

## References

[1] MICROSOFT. Agent Lightning: Calc-X Example[EB/OL]. [2026-11-29]. [https://github.com/microsoft/agent-lightning/blob/main/docs/50-example-calc-x.md](https://github.com/microsoft/agent-lightning/blob/main/docs/50-example-calc-x.md).

[2] SHAO Z, WANG P, ZHU Q, et al. DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models[EB/OL]. (2024) [2026-11-29]. [https://arxiv.org/abs/2402.03300](https://arxiv.org/abs/2402.03300).

[3] SCHULMAN J, WOLSKI F, DHARIWAL P, et al. Proximal Policy Optimization Algorithms[EB/OL]. (2017) [2026-11-29]. [https://arxiv.org/abs/1707.06347](https://arxiv.org/abs/1707.06347).

[4] YAO S, SHINN N, RAZAVI P, et al. τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains[EB/OL]. (2024) [2026-11-29]. [https://arxiv.org/abs/2406.12045](https://arxiv.org/abs/2406.12045).

[5] FENG L, XUE Z, LIU T, et al. Group-in-Group Policy Optimization for LLM Agent Training[EB/OL]. (2025) [2026-11-29]. [https://arxiv.org/abs/2505.10978](https://arxiv.org/abs/2505.10978).

[6] FENG L, et al. verl-agent[CP/OL]. [2026-11-29]. [https://github.com/langfengQ/verl-agent](https://github.com/langfengQ/verl-agent).
