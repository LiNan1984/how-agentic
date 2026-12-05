# Chapter 7 Self-Evolving Agents

When working with agentic tools such as Claude Code or Codex, you can ask them directly to "fix this error" or "add a feature to this project," letting them read code, edit files, run commands, and continue based on execution results. For users, the focus gradually shifts from "how to prompt for a good answer" to "how to reliably delegate a complete piece of work to an agent."

Once these tools become part of daily work, a team's own practices and constraints matter just as much as raw model capability: which core files must never be modified, which tests must be verified before delivery, and whom to consult when requirements are ambiguous. If those rules and handling practices stay trapped inside a single conversation, you end up re-explaining them from scratch the next time a similar task arrives. Conversely, if effective practices are distilled into reusable skill instructions and repetitive checks are encoded into programs wired into the runtime flow, the agent can gradually accumulate a workflow tailored to the team and adapt as requirements evolve.

The core question of agent self-evolution is <strong>how a system uses task experience and execution feedback to continuously update the experiences, skills, and runtime programs used by subsequent tasks</strong>. Such updates can come from post-failure reflection and correction, from distilling successful practices, or from newly confirmed business requirements. Of course, whether an update actually raises success rates, reduces rework, or lowers cost must still be tested through real comparison.

This chapter focuses on system evolution while keeping the base model's internal weights frozen without retraining (methods that update model weights through training are covered in Chapter 8). The chapter unfolds around three progressive questions: What experience should a task leave behind? How does experience turn into durable instructions and skills? And which well-defined steps can be codified further into runtime programs? These correspond respectively to experience updating, instruction and skill optimization, and runtime program improvement.

Each of these questions is worked through in the "Lantern Town" project. You will first step into the town to help its caretaker robot, Xiaodeng, prepare a lantern festival, then open the handbook and tools it leaves behind to see firsthand how one task's experience changes the starting point of the next. Finally, you will design and implement an update capability of your own on top of the existing town project.

## 7.1 Understanding Self-Evolution Through Lantern Town

### 7.1.1 Xiaodeng's First Lantern Festival

Night is falling over Lantern Town. The plaza is preparing its opening event, the riverbank is waiting to be strung with lanterns, and the library wants to take part as well. Xiaodeng, the newly appointed robot caretaker, must arrange the entire festival within limited supplies and distinct venue constraints.

Once inside the project, you can walk Xiaodeng across fields and footbridges, approach townspeople to accept commissions, and open the handbook to inspect what it has recorded from past tasks. Residents bring different requests, venues and supplies impose objective constraints, and Xiaodeng invokes the model you connect to draft plans, operate tools, and revise its proposals in response to system feedback.

Figure 7-1 shows the town's interactive interface. Beside the clock tower lies the plaza preparing for the festival, with another venue waiting across the river. Use the arrow keys or WASD to move Xiaodeng and press E near a resident to talk. The "Handbook," "Skills," and "Tools" entries at the bottom of the screen expose what Xiaodeng has accumulated over the course of its tasks.

![Actual interface of Lantern Town](../../assets/chapter07/zh/01_%E7%81%AF%E7%81%AB%E5%B0%8F%E9%95%87%E5%85%A8%E6%99%AF-29d7cea8.png)

<em>Figure 7-1 Walking, commissions, and onboarding interface in Lantern Town. The scene shows the plaza lighting trial before it starts; venue layouts update as plans are actually delivered.</em>

In this project, map rendering and character movement are handled by local code, whereas concrete event plans, post-task skills, and verification code are produced gradually by the model as it executes tasks. What this chapter unpacks is the evolutionary mechanism behind Xiaodeng: how a single experience is saved, how the next task reads and adopts its methods, and how the system decides whether a new practice is worth enabling.

Start by launching Lantern Town according to the [First-Run Guide](../../../code/chapter07/town/FIRST_RUN.md) and connecting a model in the interface. First head to the plaza to find the resident Tuantuan and accept Act 1, "Plaza Lighting Trial": Xiaodeng needs to check the event requirements and the current batch of supplies to decide how many lanterns, chairs, and speakers to allocate. Only after the submitted plan passes an independent program check does the plaza display the resulting setup. Afterward, open the handbook and trace a recorded experience all the way back to the specific actions that produced it.

Figure 7-2 shows the handbook overview after a full sequence of tasks: the left side preserves the on-site evidence from plaza preparation, the middle shows the experiences and skills distilled from it, and the right shows how Xiaodeng later arrives at the riverbank, reads that skill, re-queries the riverbank conditions, and completes delivery.

![Source and subsequent reuse of experiences in Xiaodeng's handbook](../../assets/chapter07/zh/02_%E6%89%8B%E5%86%8C%E6%80%BB%E8%A7%88-7405b4e4.png)

<em>Figure 7-2 Overview of Xiaodeng's handbook. On-site preparation data, distilled practices, and subsequent usage appear side by side and can be expanded to inspect the actions taken at the time.</em>

When browsing the handbook, pay attention to the entry stating that venue rules and supply inventory should be checked separately, and consider why it is worth carrying into the next task. If Xiaodeng had recorded only "used three lanterns this time," would that still hold at a venue with a different crowd size? Carry that question over to the riverbank and observe whether Xiaodeng re-reads the new conditions before computing equipment counts.

Moving forward through the four acts, "Riverbank Relay" switches venues to test how Xiaodeng performs when starting afresh with its newly distilled skill. "Workshop Upgrade" turns repeatedly executed verification rules into code. The final library commission introduces a new event purpose, requiring your confirmation before Xiaodeng safely updates the corresponding procedure.

Running a successful lantern festival is only the surface story; making every task leave behind reusable methods for future tasks is the real subject of this chapter. Looking back across the previous two chapters, Feya in Chapter 5 brought past information into the next conversation, and Chapter 6 coordinated multiple roles to produce a short film. This chapter goes a step further to examine how an agent continuously improves its own working methods from execution experience.

### 7.1.2 Three Types of Updatable Objects

Consider the differences between the plaza and the riverbank. An equipment plan that works in the plaza may not fit the riverbank; Xiaodeng must re-read the new venue's power limit and supply inventory before finalizing the layout. A single execution experience like this can yield improvements across three progressively deeper layers.

The first layer is <strong>experience updating</strong>: recording the conditions encountered, the actions taken, and the verification feedback received. For instance, if a plan is rejected because the combined wattage of speakers and lanterns exceeds the riverbank's limit, and removing equipment then allows it to pass, keeping that record warns similar future tasks away from the same mistake.

The second layer is <strong>instruction and skill optimization</strong>: distilling scattered experiences into clear operating steps. For example, summarizing the rule "before allocating equipment, read the current venue's power limit and check the combined wattage of all powered devices," and writing it into the event-preparation skill so subsequent tasks can follow it directly.

The third layer is <strong>runtime program improvement</strong>: turning well-defined checks such as wattage summation and threshold validation into executable code that future plans invoke directly. This converts error-prone textual instructions into deterministic code, though the code itself still needs to be tested for correctness and verified to be invoked in subsequent tasks.

Using festival preparation as an example, Table 7-1 compares what each of the three update types leaves behind and how it is used later. Clarifying the update targets upfront makes it much easier to situate the research methods introduced later in the chapter.

<em>Table 7-1 Three types of updates in festival preparation.</em>

| Update Target | What It Leaves Behind | How It Is Used Later |
| --- | --- | --- |
| Experience (7.2) | Conditions, actions, and feedback from an equipment-limit violation | Consulted in similar situations to review causes and remedies |
| Instructions and skills (7.3) | Operating steps for checking venues, sizing equipment, verifying, and delivering | Read by a new session and carried out for the current task |
| Runtime programs (7.4) | A function that takes a plan and checks equipment rules | Called with the current plan and venue data to obtain verification results |

The three types of updates often work together: experiences supply factual evidence, skills specify when checks should happen, and programs perform the calculations accurately.

Updates also require versioning. A new version of an experience, skill, or program awaiting verification is called a <strong>candidate</strong>. The system decides whether to activate a candidate based on check results while keeping earlier versions intact, making it easy to compare changes and roll back if unintended side effects appear.

### 7.1.3 From One Experience to Subsequent Use

Once the update targets are clear, a single task experience still needs a reliable path into future task execution. The complete closed loop has four steps: <strong>obtain feedback from the task, propose an update, verify the update, and put it into use.</strong>

When a plan is rejected, Xiaodeng combines venue records, tool call logs, and error messages to pinpoint which step went wrong. Successful runs are equally worth distilling, such as proactively checking the power limit before assembling equipment. From these records, the system generates an experience, skill, or program candidate.

Each kind of candidate requires matching checks: conclusions in an experience must be backed by actual execution traces, skills must be tested on new tasks to verify they are understood and followed properly, and programs must both accept compliant plans and reliably reject non-compliant ones. Writing a document or script cleanly to disk is never a substitute for targeted effectiveness checks.

Only when a subsequent task actually reads the updated skill or calls the verified program has the previous experience changed how the system works. Fixing only the plan in front of you improves that single delivery. Letting effective practices persist across future tasks is what constitutes genuine self-evolution.

In Lantern Town, task execution and method updating are deliberately split into two phases: Xiaodeng first revises its plan using tool feedback until delivery succeeds or the attempt budget runs out, after which a consolidation routine reads the records and proposes update candidates. That way, the next task simply loads the verified skill or program instead of replaying lengthy old transcripts, as illustrated in Figure 7-3.

![Updating and reuse in Lantern Town](../../assets/chapter07/zh/07-03_%E7%BB%8F%E5%8E%86%E6%88%90%E4%B8%BA%E5%90%8E%E7%BB%AD%E5%81%9A%E6%B3%95-b82fa08d.png)

<em>Figure 7-3 Updating and reuse in Lantern Town. An experience can support an experience, skill, or program candidate, and the three objects can be updated independently or together. Candidates that pass their checks are adopted and later read or invoked by subsequent tasks; rejected candidates are revised with feedback.</em>

Next, Sections 7.2 through 7.4 examine experience updating, instruction and skill optimization, and runtime program improvement in turn. Section 7.5 addresses scoping updates and version maintenance under new requirements, Section 7.6 evaluates update effectiveness and maintenance cost, and Section 7.7 guides you through implementing an evolutionary capability of your own in the town.

## 7.2 Experience Updating

After the plaza lighting trial ends, Xiaodeng has completed a full round of querying, calculation, and delivery. Among everything it did, what is worth carrying to the next event, why are those steps needed, and under what preconditions do they apply? This section first defines what makes a well-formed experience entry, then examines how systems keep experiences useful through reflection, incremental curation, and on-demand retrieval.

### 7.2.1 Content and Structure of Experience Records

"Check carefully before setting up" sounds sensible, yet it is too vague to tell an assistant what to check. An experience entry worth referencing must capture <strong>conditions, actions, and outcomes</strong>: what constraints applied at the time, what actions were taken, and what feedback came back. Only by linking all three can future tasks understand why a practice worked or under what conditions an error will recur.

Note that successful experiences are just as valuable to record as failures. When Xiaodeng reads venue rules first, calculates equipment accordingly, and delivers a valid plan on the first try, that procedure itself is a worthwhile lesson. Still, one must distinguish what to keep from what to discard: inspection procedures and their applicability conditions deserve long-term retention, whereas a specific inventory count read during one event is transient state that must be re-queried next time.

Every experience entry should trace back to raw operational records, such as venue query returns, submitted plans, and checker feedback. If an entry ever comes under doubt later, you can return to the original evidence, verify the facts, and decide whether to revise it.

Figure 7-4 illustrates the path from execution to experience using a constructed input: the venue power limit is 50 W, and the plan allocates five 2 W lanterns plus two 30 W speakers, totaling 70 W, so it is rejected. At that point, recording "total power exceeded the limit" states the observed fact. Whether "removing one speaker solves the problem" still has to be checked against sound coverage needs, inventory, and attendance, and should not be declared prematurely before verification.

![From site conditions to action feedback and experience curation](../../assets/chapter07/zh/04_%E4%BB%8E%E6%93%8D%E4%BD%9C%E5%88%B0%E7%BB%8F%E9%AA%8C-39233e99.png)

<em>Figure 7-4 From operations to experience. Constructed inputs illustrate the correspondence among conditions, actions, and outcomes; proposed adjustments still require verification in subsequent execution.</em>

Accordingly, if raw records contain only a rejection without a verified fix, the experience entry should label any proposed adjustment as an "unverified suggestion." Once a subsequent run actually removes a speaker and passes every check, the verified result can be added. In this way, experiences mature alongside new evidence rather than overclaiming during the initial review.

### 7.2.2 Reflection Across Attempts

Once an execution record is in hand, how do you turn it into actionable advice for the next attempt? Suppose Xiaodeng has already read the riverbank's power limit, yet summed only the speakers and forgot the lanterns. After the checker reports a power overrun, the next attempt needs to include every powered device in the sum rather than merely rewording the explanation.

Putting the materials read, tool calls issued, and feedback received during a task in chronological order yields an execution trace. Reflection examines that trace to pinpoint the root cause of a mistake and formulate concrete guidance for the next attempt.

<strong>Reflexion</strong> is a classic method that uses verbal reflection to drive agent self-improvement across repeated attempts. It separates execution, evaluation, and reflection into three roles: the actor carries out an attempt, the evaluator scores the output, and the reflector reads the full trace and evaluation feedback to write a verbal reflection. Those reflections are stored in memory outside the model for the next attempt to read, without updating model weights at all.<sup>[1]</sup>

The simplified code below shows this iterative loop. `memory` holds accumulated reflections and starts empty; as long as the task does not pass verification, the system generates a new reflection and tries again:

```python
memory = []
for attempt in range(max_attempts):
    answer, trace = act(task, memory)
    feedback = evaluate(answer)
    if feedback.passed:
        break
    # Generate a reflection from this execution and evaluation for the next attempt
    reflection = reflect(task, trace, feedback)
    memory = retain_recent(memory + [reflection])
```

Here `act` returns the proposal and trace, `evaluate` runs external checks, `reflect` distills revision guidance, `retain_recent` caps how many recent reflections are kept, and `max_attempts` bounds the total number of tries.

A high-quality reflection is concrete and specific, such as: "Last time the power limit was read, but the sum only included speakers; next time list all powered devices before summing." It identifies both where the error occurred and what corrective step to take next.

At the same time, stay alert to the fact that reflections themselves can misdiagnose a problem. A power overrun might stem from selecting too many devices, from omitting an item in the calculation, or even from reading the limit of the wrong venue. Only by inspecting inputs, actions, and feedback together can you isolate the real cause. Moreover, succeeding on a retry within the same event only proves the immediate task was fixed; migrating that lesson to other venues still requires spelling out applicability conditions and validating them on new tasks.

### 7.2.3 Incremental Curation of Experience

As completed tasks pile up, newly distilled lessons will partly duplicate older entries and partly fill in edge cases not seen before. Rather than blindly appending to the end of a growing log, it is better to merge or revise entries against existing content so the experience base stays concise and accurate.

For example, plaza events require loud audio amplification, whereas quiet reading sessions at the library require silence. If an older entry simply states "prepare speakers," it needs an applicability condition added. The diff below highlights this localized edit (`-` marks deletion, `+` marks addition):

```diff
- Prepare speakers.
+ When the event requires audio amplification, prepare speakers and read the current venue's volume limit.
```

This preserves the useful practice for the plaza while preventing it from being misapplied to quiet settings.

<strong>Agentic Context Engineering (ACE)</strong> proposes a framework for continuous incremental curation of experience. It decouples experience extraction from repository maintenance: an actor completes tasks, a reflector extracts lessons from traces, and a curator compares them against the existing playbook entry by entry to decide whether to add or revise. Each entry carries its own identifier, so updates target specific entries incrementally instead of rewriting the whole playbook from scratch.<sup>[2]</sup>

This incremental maintenance flow can be summarized as follows:

```python
lessons = extract_lessons(trace, feedback)
for lesson in lessons:
    related = find_related_entries(playbook, lesson)
    change = propose_change(lesson, related)
    # Only changes with clear provenance and scope enter the playbook
    if supported_by_sources(change) and scope_is_clear(change):
        playbook.apply(change)
    else:
        save_pending(change)
```

Here `playbook` holds the existing handbook of experiences, and `change` describes the proposed entry modification. Following the town's extension model, only edits backed by reliable provenance and clear applicability scope are written directly into the playbook; uncertain changes are staged in a pending queue for human review.

The baseline version of Lantern Town first distills initial experiences and skills from plaza preparation, then adds localized rules for the library. If the system later needs to handle dozens of diverse events, adding entry retrieval, deduplication/merging, and pending-review gates along this same pipeline lets it evolve smoothly into a long-term experience maintenance system.

### 7.2.4 Retrieving and Revising Experiences

Even a well-curated experience base creates value only when the right entries are retrieved for a new task. The system must compare the new task's requirements against each entry's applicability conditions and pass only genuinely relevant items into context.

For instance, when Xiaodeng is allocating festival equipment for the riverbank, lessons on power and supply checks are essential. If it is merely telling a passing resident the festival's opening hours, however, injecting detailed wattage-calculation notes into context only adds noise. Whether an experience should be retrieved depends on the job at hand, not merely on sharing the same town.

Figure 7-5 links the full loop from feedback ingestion to retrieval in new tasks.

![Incremental experience updates](../../assets/chapter07/zh/07_%E7%BB%8F%E9%AA%8C%E5%A2%9E%E9%87%8F%E6%9B%B4%E6%96%B0_v1.hires-758735cb.png)

<em>Figure 7-5 Incremental updating and subsequent retrieval of experience. Feedback supports creating and revising entries, new tasks read applicable entries, and usage logs inform ongoing maintenance.</em>

Subsequent performance also guides troubleshooting and revision: if Xiaodeng clearly read the power-check entry yet still submitted an over-limit plan, the fault lies in unreliable calculation by the model. If the relevant entry never entered the prompt at all, the fault lies in retrieval filtering. Pinpointing the right stage ensures that fixes land where they actually matter.

When the town has only a small set of tasks, relevant experiences can be compiled into a short list for the model to read in full; once entries grow substantially, on-demand filtering by event type and applicability conditions becomes necessary. And once a set of experiences has been repeatedly validated and stabilized, it can be crystallized further into structured operating skills.

## 7.3 Instruction and Skill Optimization

Experiences faithfully record the conditions, actions, and feedback of specific tasks, but getting an assistant to reproduce those good practices consistently requires rewriting them as clear, actionable operating specifications. Such model-facing guidance is typically called instructions or prompts; when multi-step workflows are involved, it can be packaged as a skill document specifying when to activate, what order of steps to follow, and how to verify results.

### 7.3.1 Execution Traces and Edit Localization

Before rewriting operating instructions, inspect the execution trace first to confirm which step actually needs work. If Xiaodeng never called the tool to look up the riverbank's power limit, the instruction is missing an information-gathering requirement. If it read the right figure yet omitted lantern wattage from the sum, the calculation and verification steps need refinement. Both mistakes trigger the same "power limit exceeded" error, yet they call for completely different edits.

<strong>Genetic-Pareto (GEPA)</strong> is a method for automatically optimizing prompts from execution traces and feedback. The system runs tasks under the current prompt, inspects detailed traces and evaluation feedback to propose targeted edits that form new prompt candidates, and uses task performance to decide which candidates to adopt. Scores tell you how well the system did; traces show where edits can actually help.<sup>[3]</sup>

Successful traces inform skill refinement as well. If Xiaodeng checks the current supply batch before picking devices during a smooth delivery, that step can be written explicitly into the skill, specifying both when to check and what to verify.

Watch out for a common trap: if the underlying query tool itself does not return an inventory field, adding "always check inventory" to the prompt will not solve anything. In that case, fix the tool output first before deciding whether the instructions need changes.

### 7.3.2 Bounded Editing of Skill Documents

As operating rules for a category of tasks mature, they can be organized into an Agent Skill—a set of operating instructions and supporting resources maintained around a class of tasks. In Lantern Town, the event-preparation skill states its applicability conditions first, then lists steps for reading requirements, checking supplies, drafting plans, and self-checking before delivery, optionally paired with reference tables or verification scripts. This section focuses on the text skill document read by the model; accompanying code is covered in Section 7.4.

Suppose the previous skill version stated only "check equipment before delivery," leading the model to omit lantern wattage. Rather than rewriting the entire document from scratch, make a surgical revision to that single line while keeping all other working steps intact:

```diff
  Applicability: Arranging event equipment for a venue.
  Before drafting a plan: Read the attendance, schedule, supplies, and venue constraints.
- Before delivery: Check the equipment.
+ Before delivery: Verify equipment counts against inventory by category; sum the wattage of all powered devices,
+ compare against the current venue limit, and verify volume requirements.
  After a rejection: Revise the plan according to specific feedback and check again.
```

The revised wording clarifies the verification method while leaving concrete values to be read dynamically from the current venue. Whether this new text actually changes model behavior still has to be tested by running tasks with the candidate skill.

<strong>SkillOpt</strong> is a research method for controlled editing and validation of skill documents. An execution model completes tasks using the current skill, while an optimization model reads the execution traces and scoring feedback to propose specific additions, deletions, and modifications. To prevent overly disruptive rewrites in a single round, the system strictly limits the total edit magnitude per round—a constraint called <strong>bounded editing</strong>. Throughout the process, the execution model's weights remain untouched; only the skill document it reads evolves.<sup>[4]</sup>

Bounded editing controls change size, but data must decide whether a new version gets adopted. Tasks are typically split into two sets: <strong>development tasks</strong> that expose failure modes and inspire edits, and a separate set of <strong>validation tasks</strong> held out to compare old and new skills fairly.

The simplified code below illustrates the full cycle using validation score improvement as the adoption gate:

```python
# Use development tasks to uncover issues and propose edits
traces = run_tasks(current_skill, development_tasks)
edits = propose_edits(current_skill, traces, rejected_edits)
candidate = apply_bounded_edits(current_skill, edits)
# Compare both versions on the same validation tasks
base = evaluate(current_skill, validation_tasks)
trial = evaluate(candidate, validation_tasks)
if trial.score > base.score:
    current_skill = candidate
else:
    # Retain rejected edits and their outcomes to guide future proposals
    rejected_edits.append({"edits": edits, "result": trial})
```

Here `candidate` denotes the edited candidate skill, and `rejected_edits` stores previously declined edits along with their outcomes so the optimizer does not repeatedly suggest the same ineffective changes. Figure 7-6 illustrates this loop of proposing edits, validating by comparison, and either adopting the winner or logging the outcome.<sup>[4]</sup>

![Validation of skill candidates](../../assets/chapter07/zh/07_%E6%8A%80%E8%83%BD%E5%80%99%E9%80%89%E9%AA%8C%E8%AF%81_v1.hires-69088734.png)

<em>Figure 7-6 Generation and verification of skill candidates. Development tasks support proposing edits, validation tasks support version selection, and the current skill remains active when adoption criteria are not met.</em>

When maintaining a skill library in practice, drafting a first version from scratch requires checking that every step rests on real evidence, after which subsequent experiences drive ongoing revisions or merges. For example, <strong>AutoSkill</strong> feeds interaction experiences directly into skill generation and continual iteration, supporting automated candidate verification via task replay.<sup>[5]</sup> Experiment 7-1 isolates the skill workflow from Lantern Town so you can observe firsthand how experience distillation and skill edits affect a fresh riverbank task.

> <strong>[Experiment 7-1: From Preparation Experience to Skill Reuse.](../../../code/chapter07/7-1_skill_evolution/README.md)</strong>
>
> After the plaza event wraps up, a new commission arrives at the riverbank. Attendance and power conditions have changed: which practices should Xiaodeng carry over, and which details must it re-verify? Start by reviewing how it completed the plaza setup, then have the model compile a handbook. You can also use a completed run from your own playthrough of the town.
>
> One plaza delivery used three lanterns and one speaker, with pre-check reporting 36 W. Xiaodeng wrote the calculation steps correctly in the handbook, yet claimed in its explanation that volume also changes total wattage. If you turn the volume up one notch, does the reading change? What if you keep the volume unchanged and add a second speaker? Test the original plaza plan first, then decide how that lesson should be phrased.
>
> At the riverbank, hand the same commission to Xiaodeng both with and without the handbook. First check whether both plans pass delivery, then pick one specific action you expect the handbook to influence—for instance, does Xiaodeng re-check the riverbank's power constraints? If both runs check them and both pass on the first try, this comparison does not show that the handbook saved that step.
>
> For environment setup, skill edits, and comparative runs, see the companion [Experiment Guide](../../../code/chapter07/7-1_skill_evolution/TEACHING.md).

### 7.3.3 Complementary Candidates and Instruction Search

As a skill iterates, multiple versions with distinct strengths often emerge: Version A may specify powered-device verification rigorously, while Version B may add thorough human-confirmation steps whenever event purpose is unclear. Looking only at a single aggregate average across all tasks can prematurely discard versions with valuable specialized strengths.

GEPA, mentioned earlier, not only uses traces to propose revisions, but also maintains a candidate pool based on performance across different subtasks, preserving complementary versions that excel on particular subsets and combining their strengths. Even if a version does not rank first in overall average score, excelling on a hard class of tasks makes it worth keeping as a seed for further evolution.<sup>[3]</sup>

Combining complementary versions, of course, demands fresh comprehensive validation. Merging "equipment checks" and "purpose confirmation" into a single skill can introduce new side effects—such as prompting the model to ask unnecessary clarifying questions on tasks whose requirements were already explicit. Only by inspecting actual behavior task by task can you confirm whether the merger closed gaps or added friction.

Keep two distinct actions separate: <strong>retaining a candidate is not the same as activating a version.</strong> A candidate can remain in the pool for further evolution because of a specific strength, whereas the version deployed in active use should satisfy all adoption criteria across the board. And as a skill matures, steps with crisp inputs and deterministic rules can move one stage further and be codified directly into program code.

## 7.4 Runtime Program Improvement

No matter how clear a written skill is, it still relies on a language model to interpret and follow it at runtime, leaving room for omitted items or occasional calculation slips. A further step is letting the agent improve the runtime programs it depends on based on task feedback—for instance, turning repeated rule checks into tool functions or improving how tool outputs are passed back to the model. Code that passes rigorous testing and enters subsequent tasks constitutes self-evolution at the runtime program level.

### 7.4.1 Information Retention and Tool Results

Injecting skills into context, executing tool requests issued by the model, and passing execution outputs back to the model—the runtime system coordinating these steps is the Harness introduced earlier. It decides which fields returned by a tool the model gets to see and which history records persist, engineering details that often directly steer the model's next decision.

Returning to the constructed plan from Figure 7-4: total wattage is 70 W, exceeding the venue's 50 W limit. Suppose the underlying checker already computed the reason for rejection, yet the outer forwarding wrapper keeps only a single boolean pass/fail flag. All the model receives is one line:

```json
{"ok": false}
```

If we update the forwarding code so the checker's specific reasons and calculated wattage are passed back as well, the model receives far more useful feedback:

```json
{
  "ok": false,
  "errors": ["Power exceeds venue limit"],
  "watts": 70
}
```

Here `ok` set to `false` indicates failed validation, `errors` names the concrete violation, and `watts` reports the computed total wattage. This edit touches neither model weights nor equipment rules; simply delivering the critical feedback intact gives the model what it needs to trim devices accurately on the next turn.

<strong>Meta-Harness</strong> is a research approach that treats this runtime program (the Harness) itself as the optimization target. An improvement agent reads existing runtime code, task scores, and detailed execution traces to continuously propose program-level modification candidates. Scores identify weak spots, traces reveal what information was missing or which step went astray, and the source code pinpoints exactly where to make the edit.<sup>[6]</sup>

Everyday debugging follows the same sequence: first verify whether the underlying tool itself returns the needed data, then check whether the Harness stripped fields while forwarding them, and finally check whether the model acted properly once it saw the data. Missing tool output and dropped forwarding fields require edits in completely different places.

### 7.4.2 Execution Control and Candidate Checking

Beyond improving information flow, runtime code can also enforce mandatory execution gates. Whenever the assistant requests to submit a final plan, for instance, the runtime can automatically invoke a checker, bounce any violations back to the assistant with specific errors, and permit formal delivery only after validation passes. Changes to control-flow code like this must likewise be tested on real tasks to verify actual behavior.

In Meta-Harness's search loop, the system runs each modified program candidate, records complete scores and execution traces, decides whether to adopt the change, and moves on to the next bottleneck.

Keeping program evolution safe and reliable requires firm boundaries: restrict candidates to editing only designated code regions, and keep acceptance checks in an external program independent of the candidate so a candidate can never tamper with evaluation logic. Original versions, code diffs, and test logs are archived together. Figure 7-7 summarizes the relationship between program candidate search and external verification.

![Runtime program optimization](../../assets/chapter07/zh/07_%E8%BF%90%E8%A1%8C%E7%A8%8B%E5%BA%8F%E4%BC%98%E5%8C%96_v1.hires-b9a62642.png)

<em>Figure 7-7 Candidate search and external evaluation for runtime programs. Feedback informs proposed edits, external checks verify program behavior, and when comparing performance a version is fixed first and evaluated on tasks not used during editing.</em>

Back in Lantern Town, program improvement starts with "equipment checking." How many guests attend an event, how many lanterns and chairs are needed, and whether total wattage stays within limits all have unambiguous inputs and rules. Xiaodeng can write these rules as a standalone component—a single-purpose, reusable verification function—so every future plan goes through the exact same calculation.

In this design, keep two lines of defense strictly distinct: <strong>the model-generated verification component helps the assistant self-check its plan, while the environment checker independently verifies the actual delivery.</strong> Generated code itself can contain bugs, or an assistant might self-check Plan A and later submit a modified Plan B. Only an independent environment verifier protects against those failure modes.

To keep complexity manageable, the town gives the verification component a narrow contract: it accepts only an "equipment plan" and the "current task conditions," and returns a check result. Querying venue records and drawing supplies remain the job of existing tools; generated code does not need to take over the entire workflow.

Figure 7-8 shows how the self-check component cooperates with environment verification. Delivery must validate the exact same plan that passed self-checking; if Xiaodeng adds or removes even a single item afterward, the check must run again rather than reusing an old receipt to vouch for a changed plan.

![Generated component and environment checker independently verifying the same plan](../../assets/chapter07/zh/08_%E7%BB%84%E4%BB%B6%E4%B8%8E%E4%BA%A4%E4%BB%98-f2df8c78.png)

<em>Figure 7-8 Verification component and environment checking. The component checks the plan first, the environment independently verifies what is actually submitted, and any plan change requires re-checking.</em>

When testing a newly generated verification component, hold all other parameters constant and apply pressure right at boundary values. The three test cases below are all constructed from "five 2 W lanterns + one 30 W speaker (40 W total)":

```text
Input Variation                       Expected Result
Total power 40 W, limit 40 W          Pass (all other conditions satisfied)
Same plan, power limit changed to 39 W Reject: power limit exceeded
Same plan, lantern count omitted      Reject: incomplete input
```

The first two cases test whether the boundary comparison operator is right (distinguishing "exactly at the limit" from "above the limit"), while the third checks whether the code silently defaults missing fields to zero. Running these targeted cases quickly surfaces defects in conditional logic or input validation.

For safety controls, candidate code may edit only its own check function and must never touch external acceptance logic. Executing generated code also requires timeouts and operation allowlists to prevent infinite loops or unauthorized actions from stalling tasks. The companion project provides syntax and timeout checks suitable for local demonstration; deploying similar capabilities in production services requires stronger isolation such as sandboxing (see Chapter 10).

The pseudocode below outlines the full lifecycle of a verification component from generation and testing through integration into delivery:

```python
candidate = propose_checker(rules, traces)
# Test both plans that should pass and plans that should fail, preventing rubber-stamp candidates
checks = test_checker(candidate, valid_and_invalid_plans)
save_candidate(candidate, checks)
if not checks.passed:
    raise CandidateRejected(checks)  # Keep feedback and halt adoption
enabled_version = enable(candidate)

# Subsequent tasks still need to query current venue and supply conditions
result = run_checker(enabled_version, plan, current_task)
if result.accepted:
    receipt = deliver(plan)  # Independent environment verification
else:
    plan = revise(plan, result)
```

Once the component passes testing and is enabled, decide how it should be invoked: either exposed as a regular tool for the assistant to call at its discretion, or triggered mandatorily by the outer Harness before delivery. The former is flexible, while the latter guarantees the check cannot be skipped. Either way, log every invocation's inputs and return values to confirm the new component is actually participating in execution.

> <strong>[Experiment 7-2: Turning Verification Rules into Code.](../../../code/chapter07/7-2_program_evolution/README.md)</strong>
>
> Preparing for the plaza requires repeatedly checking equipment counts, inventory, and wattage. Can we give Xiaodeng a tool that runs these checks automatically? First have the model write the rules into a verification function, then prepare an event plan yourself and test the tool's verdicts.
>
> Check the candidate against the three boundary inputs above, then add a case of insufficient inventory yourself. Whenever a verdict does not match expectations, trace through counts, formulas, and conditional expressions to find the bug.
>
> The first time Xiaodeng received this tool, it used the venue pre-check to deliver and bypassed the new tool altogether. Only after the call order was made explicit did it run the new tool before delivering the same plan. What if it adds one more chair after running the check? Try having the delivery entry point verify the check result as well, and see which plan is allowed to reuse the earlier receipt.
>
> Configuration validation, report calculation audits, and file format checks can all follow this same generation, testing, and integration workflow.
>
> For candidate generation, feedback-driven revision, and live invocation, see the companion [Experiment Guide](../../../code/chapter07/7-2_program_evolution/TEACHING.md).

### 7.4.3 Candidate Archives and Branching Search

Program improvement rarely follows a single straight line: one branch may excel at filling in validation conditions, while another preserves richer tool feedback. If every attempted candidate is archived alongside its lineage, code diff, and evaluation score, subsequent evolution no longer has to stick to one linear track—it can branch off from any promising earlier version.

<strong>Darwin Gödel Machine</strong> uses this archive-based branching search, letting a coding agent continually modify its own codebase and validate edits against coding benchmarks. In each evolutionary round, the system selects an existing version from the archive as a parent, edits it, and stores the new version back into the archive with its score. A single parent can spawn multiple exploratory branches instead of always expanding only from the current top-scoring version.<sup>[7]</sup>

Consider a concrete scenario: several consecutive edits dramatically shorten tool feedback, yet inadvertently strip out a key field needed to debug failures. With a candidate archive, the system can either patch the latest version or step back to an earlier version whose information was intact and open a new branch that trims only irrelevant fields. Archived code and evaluation history provide the basis for backtracking, while every new branch still faces full acceptance testing.

At the same time, the deeper candidate search goes, the greater the risk of "raising development scores without generalizing." If generated code hardcodes specific answers to development tasks, high scores will not transfer to new tasks. Constraining the editable code surface and enforcing adoption gates helps curb overfitting edits tailored merely to one test set.<sup>[8]</sup> In Lantern Town, a verification function must read attendance and power limits dynamically from input parameters and be verified against fresh numbers—never hardcoding figures from the plaza event.

The town workshop starts with a compact single-branch loop: generate a verification function, run boundary tests, retain feedback, and enable it once accepted. Expanding this into multi-branch search later requires additional design choices around branch selection policies, stopping criteria, and evaluation budgets reserved for final acceptance.

When selecting versions, task scores are not the only consideration; shifting business purposes matter too. Next, the library joins the festival, and Xiaodeng must accommodate a new use case without breaking existing plaza events.

## 7.5 Update Scope and Version Maintenance

The library also wants to join the lantern festival, yet its atmosphere is nothing like the lively plaza. Facing a new requirement, the assistant must first confirm the event's purpose, add scoped steps strictly for that setting, and verify that the updated version does not disrupt existing uses.

### 7.5.1 Scenario Confirmation and Scoped Rules

When the librarian says only "The library would like to join the lantern festival too," Xiaodeng cannot simply guess how to arrange equipment. It must ask first: "Will tonight's event be quiet reading under the lanterns, or a soft storytelling session?" Quiet reading forbids speakers altogether, whereas storytelling requires low-volume amplification. Any ambiguity that materially alters the plan should be confirmed directly by the requester.

Suppose the librarian confirms "quiet reading under the lanterns." At this point, the general skill v1 has no library-specific policy yet; the relevant configuration excerpt looks like this:

```json
{
  "version": "v1",
  "library_policy": null
}
```

Xiaodeng leaves the existing general preparation steps untouched and adds a section dedicated exclusively to the library, forming candidate version v2:

```json
{
  "version": "v2",
  "library_policy": {
    "scope": "library",
    "mode": "quiet",
    "volume_limit": 0
  },
  "library_steps": ["Arrange lighting and seating; do not use speakers."]
}
```

Here `null` indicates no dedicated policy yet, `scope` restricts applicability to the library, `mode` records the confirmed quiet-reading setting, `volume_limit` of 0 enforces strict silence, and `library_steps` holds the corresponding instructions. In the skill document itself, the general workflow remains unchanged while the new rule lives inside a "Library Only" section.

This scoped isolation makes the edit crystal clear, yet whether the model keeps venue rules distinct at runtime still requires live verification. Any unconfirmed event purpose stays in a pending state rather than entering formal rules.

### 7.5.2 Regression Testing Across Old and New Scenarios

Deciding whether candidate v2 is ready to ship requires passing two exams: first, whether it satisfies the library's new requirements; second, whether existing plaza events remain unharmed. Seeing that the general steps are still present in the document proves only that text was not deleted—it does not guarantee the model will not accidentally apply "do not use speakers" to the plaza. Therefore, fresh sessions must run the candidate across both old and new task types.

For example, give the plaza a new crowd size and verify that Xiaodeng recalculates equipment properly and still includes speakers. Give the library a quiet-reading commission and verify that it arranges only lighting and seating with zero speakers. During comparison, baseline v1 and candidate v2 must receive identical confirmed requirements and identical tools so the effect of the skill edit is cleanly separated from changes in task inputs.

The pseudocode below shows the gating logic requiring both old and new use cases to pass before switching versions:

```python
# Check both the new use case and whether existing use cases still work
old_use = evaluate(candidate, plaza_tasks)
new_use = evaluate(candidate, library_tasks)
save_checks(candidate, old_use, new_use)
if old_use.passed and new_use.passed:
    activate(candidate)
else:
    keep(current_version)
```

Here `evaluate` runs the candidate on commissions in the real environment. In the town's main storyline, the system first re-checks existing plans, whereas companion Experiment 7-3 runs brand-new independent commissions for both old and new uses. Passing both categories clears the activation gate; claiming further that the new version is more efficient overall also requires comparing outcomes and runtime costs on identical tasks. Whether adopted or rejected, the diff and check outcomes are archived in full.

### 7.5.3 Adoption and Rollback

Once candidate v2 passes verification and is activated, subsequent new tasks load the updated skill automatically. If unexpected issues surface later, you can switch back to the previously verified v1 with a single step. Naturally, after rolling back, encountering a library quiet-reading commission again will require supplying the quiet requirement anew because v1 lacks that rule.

Crucially, switching skill versions neither undoes confirmations already given by the librarian nor makes already arranged lanterns and chairs disappear. Figure 7-9 draws this boundary clearly: switching versions changes which operating instructions future tasks read, whereas confirmed decisions and completed deliveries from past runs remain preserved independently.

![Skill versions stored separately from completed facts](../../assets/chapter07/zh/09_%E7%89%88%E6%9C%AC%E4%B8%8E%E4%BA%8B%E5%AE%9E-38e0bd6d.png)

<em>Figure 7-9 Skill selection and journey records. Switching versions changes the skill read by subsequent tasks, while confirmation and delivery records remain intact.</em>

> <strong>[Experiment 7-3: Purpose Confirmation and Version Updating.](../../../code/chapter07/7-3_candidate_archive/README.md)</strong>
>
> Once the library asks for quiet, can the plaza still host events under its original rules? First confirm either quiet reading or soft storytelling, and let the model append a library section to the general skill. You can edit that section yourself and predict upfront which tasks it should affect.
>
> Next, have both the original version and the candidate handle one new plaza commission and one new library commission. Give both versions identical confirmed requirements and run them from fresh sessions. Check whether the candidate meets the library's new rule and whether the plaza keeps its needed amplification setup.
>
> In one quiet-reading comparison, both versions of Xiaodeng used one speaker at the plaza and zero speakers at the library. Now you decide: does this note belong permanently in the handbook, or is keeping it within a single commission enough? If you choose to adopt it, roll back to the earlier version afterward and observe what changes in the text handed to Xiaodeng next time—and confirm that the library's already confirmed purpose is still preserved.
>
> For candidate editing, fresh-task checks, and version adoption, see the companion [Experiment Guide](../../../code/chapter07/7-3_candidate_archive/TEACHING.md).

## 7.6 Update Effectiveness and Operating Cost

After revising the handbook, adding a verification tool, and confirming a new use case, have Xiaodeng's performance and resource costs on subsequent tasks actually improved? The three targeted experiments above demonstrated localized effects; to answer objectively whether an update deserves long-term retention, old and new versions must be evaluated head to head on the same batch of fresh tasks under identical conditions.

### 7.6.1 Defining Evaluation Metrics from Update Goals

After equipping Xiaodeng with a verification component, the primary acceptance bar remains whether the final delivery satisfies every site constraint: attendance, supplies, timing, total power, and volume must all pass, with no exceptions. Even if the component itself passes unit tests, submitting a different unchecked plan still means the task failed.

Delivery quality must also be weighed alongside execution cost. This aligns with evaluation practices in the research literature: SkillOpt uses each benchmark's native task pass rate, Meta-Harness reports both accuracy and additional context length in text classification, and ACE tracks token consumption separately for the update-formation phase and subsequent execution phases.<sup>[2,4,6]</sup> Table 7-2 maps these measurement dimensions onto Lantern Town.

<em>Table 7-2 Observation scope for update effectiveness and cost.</em>

| Observation Target | What to Measure in the Town |
| --- | --- |
| Task outcome | Whether the entire plan satisfies all site requirements; partial satisfaction does not count as completion. |
| Actual usage | Whether Xiaodeng read the selected skill and whether the tool checked the final plan before delivery. |
| Model usage | Cumulative input and output tokens across all requests in the task; flag separately if the provider omits usage stats. |
| Latency | Separate model response time, program execution time, and human wait time; never count waiting for user confirmation as model compute. |
| Update investment | Overhead spent distilling skills and generating or revising candidates, including failed attempts. |

Guard against two common measurement illusions. First, shortening a skill document saves a few input tokens on initial load, yet if it causes extra tool re-reads or repeated rework, total tokens across the task can actually rise. Second, a run that crashes early looks fast and cheap—clearly not an efficiency gain.

Remember too that the plaza and riverbank have different conditions: seeing both succeed does not prove the intervening update made the difference. The only fair comparison is having the pre-update and post-update versions solve the exact same set of tasks.

Metric definitions also require precision. If you evaluate five new tasks and four meet every requirement while one fails within budget, the task success rate is 4/5. Even if each task contains five or six equipment constraints, never pass off "fraction of individual constraints satisfied" as "whole-task success rate," because violating volume alone still blocks delivery.

If an update aims to cut rework, you can also count "how many distinct plans were submitted before a valid delivery." Define upfront what counts as an attempt so five read-only queries are not conflated with five faulty submissions. Always keep failed tasks in the reporting table as well—averaging only over successful runs severely overstates efficiency.

### 7.6.2 Comparing Versions on Fresh Tasks

For a formal comparison, maintain both complete versions side by side: the baseline relies on the text skill to prepare plans, while the updated version adds the verified checker component on top of the exact same setup. Both versions share the same underlying model, task inputs, base tool permissions, and budget limits so the sole difference is the update under test. In particular, never artificially strip away normal tools from the baseline just to make the new component look better.

For data splits, development tasks uncover flaws and inform edits, validation tasks select among candidates, and once a final version is locked in, an independent batch of fresh tasks that played no part in editing or selection evaluates true performance. Figure 7-10 illustrates this three-stage division.

![From development to evaluation on fresh tasks](../../assets/chapter07/zh/07-10_%E5%BC%80%E5%8F%91%E9%AA%8C%E8%AF%81%E4%B8%8E%E6%96%B0%E4%BB%BB%E5%8A%A1%E6%B5%8B%E8%AF%84-074d5811.png)

<em>Figure 7-10 From development to fresh-task evaluation. Development and validation stages support editing and selection; once finalized, both versions process the same batch of fresh tasks with per-task outcomes preserved.</em>

Choose fresh tasks that span the target boundaries—such as large shifts in attendance, shortages in a specific supply item, total wattage sitting right on the limit, and contrasting quiet versus amplified needs. Merely renaming a venue while leaving every number identical yields weak evidence.

For each task, both versions must start from a clean initial venue state and a brand-new session so chat history, draft plans, or temporary files from earlier tasks never leak across runs:

```python
records = []
for task in test_tasks:
    for version in [original, updated]:
        # Each version runs the same task from an isolated initial state
        run = execute_fresh(version, task)
        quality = check_output(run.output, task.requirements)
        # Keep both delivery quality and cost; include failed tasks in the comparison
        records.append({
            "task": task.id,
            "version": version.name,
            "passed": quality.passed,
            "time": run.elapsed,
            "usage": run.token_usage,
        })
```

In this snippet, `execute_fresh` guarantees environment isolation for every run and records results even on errors or timeouts. `check_output` is the shared external judge that candidates cannot alter, and failing to produce an output within budget likewise counts as a failure.

When analyzing results, inspect pass/fail outcomes across the full set first, then compare latency and token usage on the subset of tasks that both versions passed. If the updated version saves one model round-trip yet adds net latency due to component initialization, decide whether that trade-off fits your real scenario. Evaluating multiple representative tasks helps gauge stability; if individual tasks fluctuate noticeably, run repeated samples.

When the updated version outperforms the baseline on a task, open the trace and check why: did it submit fewer invalid plans because the new component caught an over-limit draft early and fed the reason back to the model, or did the model simply happen to get lucky on that run? Tracing the evidence chain—component interception, feedback entering context, and targeted revision by the model—makes attribution solid.

### 7.6.3 Cost of Updating and Maintenance

Self-evolution is not free. Distilling skills, generating verification code, and running repeated acceptance checks all consume model calls and time. Judging whether an update pays off requires splitting cost into two parts: the upfront one-time investment to produce a working version, and the recurring savings earned each time a new task runs.

A simple illustration makes the break-even threshold concrete: suppose generating and validating a verification component takes 6 minutes total, and once deployed it cuts preparation time per event from 2 minutes down to 1 minute. Holding delivery quality and other costs equal:

```text
Across n tasks: baseline takes 2n minutes; updated version takes 6 + n minutes.
n = 6: both versions take 12 minutes.
n = 7: baseline takes 14 minutes; updated version takes 13 minutes.
```

These illustrative numbers highlight the reuse threshold: only after seven or more reuses do time savings surpass the upfront investment. Once ongoing maintenance and failed revision rounds are factored in, the required reuse count climbs even higher.

When accounting for cost, failed candidates discarded during upfront exploration still belong to the update investment. If multiple updates reuse the same execution trace, count its cost only once. Price model usage using actual API token counts and rates, while tracking program runtime and human wait time separately.

In research benchmarks, SkillOpt also tracks the number of accepted edits and the optimization-phase token cost per absolute percentage point gained on test scores to measure optimization cost-effectiveness.<sup>[4]</sup> Metrics like these fit comparisons where baseline pass rates leave room to climb. When baseline tasks already pass at high rates, comparing upfront investment directly against reductions in retry counts and runtime per task is more informative.

Over a longer lifecycle, new business uses, changing tool interfaces, and base-model upgrades gradually erode once-effective skills and programs, making periodic re-checking and maintenance unavoidable. Ultimately, whether a self-evolution update is worth building comes down to two plain questions: how many times it will be reused, and how costly it is to maintain.

## 7.7 Capstone Design: Adding an Update Capability to Lantern Town

Once the lantern festival concludes, Lantern Town can host new stories and commissions. Building directly on the existing map, resident dialogues, and task engine, you can give Xiaodeng a new capability that distills experience—turning an unexpected disruption into a reusable procedure rather than merely scripting a few static lines of dialogue.

### 7.7.1 Scoping an Update Goal from a New Commission

A practical starting point is "rainy-day venue relocation": residents still want to hold their planned event, but rain rules out the riverbank and forces an urgent move indoors. Xiaodeng must preserve the original event purpose, re-read the indoor venue's capacity, power, and supply constraints, and rebuild the plan. More importantly, the next time a relocation commission arrives, it should directly reuse the migration checklist distilled from this experience.

Before writing code, capture the goal as a single experiential, verifiable statement: "Upon receiving a venue-relocation request, Xiaodeng preserves the event purpose, inspects the new venue, and rearranges equipment. Afterward, I can view the newly added migration step and see it reused on another relocation commission." This statement locks down both immediate task delivery and the reusable capability left behind.

The base town does not yet include rainy-day relocation rules, making it a natural open-ended extension. Start small by adding one indoor venue and one clear relocation commission while keeping the original four acts intact and runnable. You may also choose another direction that interests you, such as "temporary supply shortages" or "a new category of event purpose." Picking one small, self-contained scenario and validating the full loop teaches far more than piling on dozens of new residents and storylines.

### 7.7.2 From Task Experience to General Rules

Before designing data structures and flows, separate three categories cleanly: events already completed at the old venue are historical facts; the new venue's power and capacity limits are inputs for the current task; and "always re-verify the new venue's limits when relocating" is the general method you want to preserve. Record which episode motivated it as an experience, spell out when to trigger it in a skill, and—if its rules and calculations are completely deterministic—consider wrapping it in a verification program.

For example, suppose on the first rainy-day relocation Xiaodeng copies the riverbank equipment list verbatim and gets rejected because the indoor power limit is lower. The system can log that feedback, propose a candidate step ("confirm the new venue's limits before recalculating equipment"), and test it at a second indoor venue. Even if Xiaodeng checks the new venue proactively on the first try, that successful procedure can still be distilled into a skill, with testing focused on verifying whether it actually reads and follows the step on the next similar commission.

In the interface, placing three views side by side works well: the current new commission, the migration step the system proposes to add, and the verification/adoption outcome. Clicking the step should link back to the source run that produced it; if a candidate fails verification, the UI should preserve the failure feedback while keeping the active version safely untouched. Making the update process transparent and inspectable lets you verify that your evolutionary loop is genuinely active inside the system.

### 7.7.3 Implementation and Verification

Hand your clear goal, UI sketch, and acceptance scenarios to your preferred AI coding tool, ask it to read the town source code first to locate reusable task-scheduling, tool-invocation, and version-management hooks, and agree on where changes belong. The companion [design outline](../../../code/chapter07/town/OPEN_DESIGN.md) catalogs the code entry points and verification questions for rainy-day relocation as a ready starting point.

Before editing code, give the coding agent concrete acceptance expectations, such as:

```text
New venue can host the original event: re-check power and supplies, then produce an updated plan.
New venue lacks sufficient capacity: explain the shortfall and wait for a decision without dropping guests unilaterally.
Second relocation commission: read the new conditions, follow the migration step, and recalculate equipment counts.
```

The first two lines verify handling boundaries on the immediate relocation task; the third directly verifies that the distilled migration procedure pays off on a subsequent task.

During implementation, reuse the chapter's existing mechanisms selectively: draw on Experiment 7-1 for experience distillation and fresh-task comparison, Experiment 7-2 for testing a verification component, and Experiment 7-3 for checking non-interference across old and new uses. Pick whichever update mechanism your feature actually needs instead of stacking skills, programs, and multi-branch versioning all at once.

Once built, test against every expectation: confirm the new skill truly originated from a real execution trace, verify it is read and applied on a second relocation, and rerun an original plaza commission to verify zero regressions. Document reproducible steps, one key design trade-off, and any uncovered edge cases. If the new step fails to take effect on subsequent tasks, trace saving, retrieval, and execution in order until the loop closes cleanly.

## 7.8 Summary

Through the "Lantern Town" project, this chapter traced the complete path from a single task experience to reusable future methods across three layers: experience updating, instruction and skill optimization, and runtime program improvement. Resident commissions and venue constraints drive execution, while complete traces and independent verification provide the foundation for safe evolution.

- <strong>What should an experience leave behind?</strong> Record conditions, actions, and outcomes with traceable provenance, clearly distinguishing verified facts from unverified suggestions.
- <strong>How does experience enter subsequent tasks?</strong> Distill verified practices into skill documents, ensure new sessions actually read them, and confirm the relevant steps are carried out in execution.
- <strong>Which practices belong in code?</strong> Calculations and validations with crisp inputs and deterministic rules fit well as standalone components. Candidate code must pass boundary tests before activation, be verified as actually invoked once enabled, and remain paired with independent environment verification of final deliveries.
- <strong>How do new requirements enter an existing system safely?</strong> Confirm purpose differences with requesters before acting, scope updates narrowly, test both old and new use cases against regressions, and maintain versions to support adoption and rollback.
- <strong>How do you judge whether an update is worthwhile?</strong> Weigh real usage, delivery quality, upfront development cost, and ongoing maintenance together; whenever quantifying improvement, hold conditions constant and compare versions on independent fresh tasks.

Throughout this chapter, the base model's internal weights remained frozen while external experiences, skills, and runtime programs evolved. The next chapter moves on to training model parameters directly from interaction traces and environment feedback—Agentic RL—to examine how weight updates directly optimize an agent's action policy.

## Exercises

> <strong>Hint:</strong> Several exercises below have no single fixed answer; explain your reasoning clearly. Whenever execution is involved, write down your expectations first, then verify them against inputs, execution records, and outputs.

1. Xiaodeng fixes a plan that exceeded the venue power limit. If the next task still runs with the original skill and program, has that correction produced a lasting update? Write one practice worth preserving along with its applicability conditions.
2. In Experiment 7-1, rewrite one sentence of the skill document, predict which specific action it will change, and run Xiaodeng on the riverbank commission. Did the observed actions match your prediction? Does opening the handbook guarantee that every step inside it was executed?
3. Prepare three test inputs for the component in Experiment 7-2: total power exactly equal to the limit, one unit above the limit, and a missing count for one equipment category. Write your expected verdicts first, then run the check. Should a missing field default to zero?
4. Suppose the component check passes, yet final delivery is rejected by the environment. How would you inspect component version, input plan, return value, and submitted plan? List possible root causes for each.
5. Review the v2 example in Section 7.5.1. If "Arrange lighting and seating; do not use speakers." were placed in the general steps instead, which events would be affected? State the requirements for both the library and the plaza, and explain how to test old and new use cases.
6. After rolling back to v1, should previously confirmed resident purposes and already placed equipment also be rolled back? How should the system behave when the active skill lacks instructions for a new event purpose?
7. If a verification component is meant to reduce repeated attempts, how should you compare the baseline and updated versions? Why is seeing both the plaza and riverbank succeed insufficient to prove the component helped?
8. Pick a new requirement in the town—such as relocating an event due to rain—and design the experience to record, the skill revision needed, and the verification procedure. Which items can be reused, and which must be queried anew?
9. An experience entry may point to a real source ID yet still summarize it unreliably. Construct an example where "the provenance is real, but the conclusion goes beyond the evidence," and explain what additional checks on wording and applicability conditions are needed.
10. Pick one update from your own town extension and sketch the path across inputs, candidates, checks, and subsequent reuse. Identify which judgments are made by the model, which are guaranteed by code, and which fresh task can verify the update.

## References

[1] SHINN N, CASSANO F, GOPINATH A, et al. Reflexion: Language Agents with Verbal Reinforcement Learning[C]//Advances in Neural Information Processing Systems. 2023.

[2] ZHANG Q, HU C, UPASANI S, et al. Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models[EB/OL]. (2026-03-29) [2026-10-23]. [https://arxiv.org/abs/2510.04618v3](https://arxiv.org/abs/2510.04618v3).

[3] AGRAWAL L A, TAN S, SOYLU D, et al. GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning[C]//International Conference on Learning Representations. 2026.

[4] YANG Y, GONG Z, HUANG W, et al. SkillOpt: Executive Strategy for Self-Evolving Agent Skills[EB/OL]. (2026-05-25) [2026-10-23]. [https://arxiv.org/abs/2605.23904v2](https://arxiv.org/abs/2605.23904v2).

[5] ECNU-ICALK. AutoSkill: Experience-Driven Lifelong Learning via Skill Self-Evolution[CP/OL]. [2026-11-12]. [https://github.com/ECNU-ICALK/AutoSkill](https://github.com/ECNU-ICALK/AutoSkill).

[6] LEE Y, NAIR R, ZHANG Q, et al. Meta-Harness: End-to-End Optimization of Model Harnesses[EB/OL]. (2026-03-30) [2026-10-23]. [https://arxiv.org/abs/2603.28052v1](https://arxiv.org/abs/2603.28052v1).

[7] ZHANG J, HU S, LU C, et al. Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents[EB/OL]. (2026-03-12) [2026-10-23]. [https://arxiv.org/abs/2505.22954v3](https://arxiv.org/abs/2505.22954v3).

[8] XIA P, HAN R, WANG Z, et al. RRSI: Regularized Recursive Self-Improvement of Agent Harnesses[EB/OL]. (2026-10-04) [2026-11-12]. [https://arxiv.org/abs/2609.24972v3](https://arxiv.org/abs/2609.24972v3).
