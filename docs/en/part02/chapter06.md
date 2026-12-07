# Chapter 6 Multi-Agent Collaboration

A small bird wearing a tall chef's hat carefully prepares, pours hot water, and solemnly lifts a silver cloche—only to reveal a cup of instant noodles. This ten-plus-second story looks simple, yet producing it requires a chain of concrete decisions: which actions must appear on screen, how long to hold the pause before the reveal, and how separately generated clips splice together seamlessly.

This chapter uses the original short film *Gudang's Kitchen* to explain how to organize multiple agents to complete one cohesive piece of work. We begin with the finished film and its production pipeline, unpack collaboration mechanisms including task division, handoffs, inspection, and revision, and end with you building your own extension inside the same studio project. The companion repository includes reference images, video assets, and studio tooling so you can start directly from the existing film rather than generating everything from scratch.

Chapter 5 used Feya to explore how a single assistant stores and retrieves memory. Here we shift focus to collaboration among multiple members: how independent pieces of work connect cleanly and converge into a complete deliverable.

## 6.1 Understanding Collaboration Through a Short Film

### 6.1.1 Gudang's Kitchen

Watch the short film from start to finish, paying close attention to the cut between waiting and reveal: when does the cloche lift, and when does the viewer first see the food underneath? There is not a single line of dialogue—the entire story and comedic twist rely on motion, framing, and sound.

![Four-act storyboard overview of Gudang's Kitchen](../../assets/chapter06/zh/01_%E7%9F%AD%E7%89%87%E5%9B%9B%E6%AE%B5_%E9%87%8D%E7%BB%98-6fe7c382.png)

<em>Figure 6-1 Gudang's Kitchen. Redrawn from the finished film across four acts—preparation, pouring, waiting, and reveal—with each clip's edited duration marked.</em>

<div class="chapter-film">
<video controls playsinline preload="none" poster="../../assets/chapter06/zh/gudang-poster-19b6a67f.png" src="../../assets/chapter06/shared/gudang-kitchen-a671acfa.mp4" aria-label="Gudang's Kitchen, 17-second short film">Your browser does not support video playback; you can <a href="../../assets/chapter06/shared/gudang-kitchen-a671acfa.mp4">view the companion short film</a>.</video>
</div>

In the digital edition, you can play this 17-second film directly. Following the [First-Run Guide](../../../code/chapter06/film_studio/FIRST_RUN.md) to launch the project showcase also lets you inspect all four segments along the timeline. Playback and local editing run directly on the bundled assets; you need to connect model APIs only when scripting a new story or generating fresh shots.

Inspect the edit points closely: when the waiting segment ends, the cloche is still closed, and it opens only in the next segment. If the earlier clip already exposed the instant noodles while the following clip started with the cloche shut again, story time would jump backward. Stitching separately produced clips into one coherent film hinges on one rule: <strong>the deliverable of an earlier task must precisely satisfy the starting assumptions of the next.</strong>

Production begins with a shared story that fixes the protagonist, plot, and twist ending. A writer breaks it into a <strong>storyboard</strong> specifying each shot's visuals, actions, and duration. Two storyboard members then refine their respective halves of the shots in parallel, and a reviewer inspects the merged plan. Once the plan is approved, the system calls tools to generate reference images and video clips, then edits and scores the audio. Any new issues spotted when watching the rough cut feed into the next round of revisions.

Figure 6-2 illustrates how these stages connect. Two storyboard members detail their assigned shots, the program merges their outputs for review and revision, tools handle image/video generation and editing, and approval checkpoints bring your own judgment directly into production. Gudang's final cut likewise went through human curation of reference images, generated takes, and edit points.

![Overview of collaboration and production for Gudang's Kitchen](../../assets/chapter06/zh/06-02_%E5%8D%8F%E4%BD%9C%E4%B8%8E%E7%9F%AD%E7%89%87%E5%88%B6%E4%BD%9C-43bbd472.png)

<em>Figure 6-2 Collaboration and production of the short film. Members draft and revise plans, the program merges artifacts, tools produce media assets, and confirmations and screenings fold your judgment into the loop.</em>

Following this film's production and revision flow, let us see how members divide tasks, transfer responsibility, and resolve conflicting constraints.

### 6.1.2 Three Fundamental Organizational Relationships

Asking another member to join a task can assign downstream responsibility in three distinct ways: ask it to inspect a cut and return a report, hand over sound adjustments so it handles follow-up requests directly, or keep multiple members working continuously on the same film. These three patterns correspond to delegation, handoff, and team collaboration.

<strong>Delegation-based collaboration</strong> keeps overall responsibility with a lead agent. It dispatches a scoped subtask, receives the subagent's result, and decides what happens next—for example, asking a reviewer strictly to check the cloche's start and end states, then deciding whether to revise based on that report.<sup>[1]</sup>

<strong>Handoff-based collaboration</strong> transfers active handling responsibility to another member, which takes the required materials and responds directly to subsequent user requests—for example, once a sound specialist takes over audio adjustments, follow-up requests about volume and cue placement go straight to that member.<sup>[2]</sup>

<strong>Team-based collaboration</strong> keeps multiple members working continuously toward a shared goal. Each member maintains its own working state and coordinates via a shared task board and messaging—for example, when the film's ending changes, storyboard, editing, and sound members coordinate iteratively until a new cut is exported.<sup>[1]</sup>

![Responsibility and artifact transfer across the three collaboration relationships](../../assets/chapter06/zh/06-03_%E4%B8%89%E7%B1%BB%E5%8D%8F%E4%BD%9C%E5%85%B3%E7%B3%BB-bf7e950f.png)

<em>Figure 6-3 Three collaboration relationships: delegation returns scoped results, handoff transfers current ownership, and teams continuously advance shared work.</em>

Table 6-1 contrasts how each relationship applies to short-film production and what must be specified upfront.

<em>Table 6-1 Three collaboration relationships in short-film production.</em>

| Collaboration Relationship | How It Can Be Structured | What Must Be Specified |
| --- | --- | --- |
| Delegation-based (6.2) | Ask a reviewer to inspect adjacent shots, then decide edits from the report | What the subtask checks and what evidence it must return |
| Handoff-based (6.3) | Let a sound specialist take over audio adjustments and follow-up requests | When to hand off and what materials the recipient needs |
| Team-based (6.4) | Multiple members continuously collaborate on revisions to the same film | Who owns which tasks and how changes notify affected members |

Real systems routinely combine all three patterns—for example, a persistent production team may still delegate a one-off continuity check mid-project. Below we unpack each organizational pattern in turn, examine underlying orchestration and runtime mechanics in Section 6.5, evaluate quality and collaboration costs in Section 6.6, and return to the studio for your own extension in Section 6.7.

### 6.1.3 Organizational Roles and Execution Boundaries

Looking back at Figure 6-2, writers and storyboard members interpret goals and propose plans, video tools render assets from parameters, and the runtime program schedules steps and saves artifacts. Designing multi-agent collaboration starts by separating these responsibilities so you know which steps genuinely require independent agent judgment.

Multiple members can easily share the exact same underlying language model. What makes them distinct members is their assigned objective, the context they receive, and their perspective: a storyboard member thinks about staging actions, while a reviewer hunts for shot contradictions. By contrast, calling the same video-generation tool several times in a row is still just tool invocation, not multi-agent collaboration.

Orchestration connects these steps into an executable workflow: refine the storyboard only after the story is locked, run the two shot groups in parallel, merge them, and run a unified review. When revisions are needed, the program routes review notes back to the relevant member and versions the updated plan. The same orchestration substrate can support any of the organizational relationships above.

Keep one critical boundary in mind: validating a written plan is separate from validating the rendered footage. A storyboard may clearly read "pours hot water," yet the generated video clip might only show the bird standing beside a kettle. After agents review the script, a human or visual check must still watch the generated footage and listen to audio sync at the edit points.

When building your own collaborative system, begin with one task that truly warrants independent judgment. Trimming two seconds off a clip requires only an editing tool; deciding *where* to cut so motion stays smooth and the comedic twist lands justifies a dedicated member. Next, let us look at dispatching a clean, bounded subtask and collecting usable results.

## 6.2 Delegation-Based Collaboration

Before revising a film, a coordinator often needs to settle one localized question: do the waiting and reveal segments join cleanly? It can dispatch that check to another member and decide what to change once the report comes back. A member taking on such a scoped task is called a <strong>subagent</strong>, while the lead agent retains the overarching goal and final decision authority.

We start with a single-task delegation round trip, expand to parallel delegation across independent subtasks, and then examine when hierarchical layering is worth adding.

### 6.2.1 Single-Task Delegation

Once the coordinator holds all four storyboard segments, it can ask a reviewer to inspect specifically the final two shots: is the cloche still closed at the end of the waiting shot, and does the reveal shot open from that exact state? The reviewer reads the storyboard, identifies any conflicting shot ID and description, and returns its report so the coordinator can decide on edits.

![Single-task delegation: scoped result returns to the parent task](../../assets/chapter06/zh/02_%E5%8D%95%E4%BB%BB%E5%8A%A1%E5%A7%94%E6%B4%BE_v2.hires-a88c80c1.png)

<em>Figure 6-4 Single-task delegation. The subagent receives a scoped goal and required materials, returns a report, and the lead agent decides how to proceed.</em>

Hermes Agent, introduced in Chapter 5, provides an explicit delegation mechanism: the caller supplies a goal and necessary context, the subagent runs in an isolated session and returns its result, and a structured output schema can be specified for downstream parsing.<sup>[3]</sup> Applied to storyboard review, a clean delegation request specifies at least the check goal, shared story context, and expected output format:

```python
request = {
    goal: "Check whether the end state of the waiting shot matches the start state of the reveal shot",
    context: [shared_story, current_storyboard, descriptions_of_final_two_shots],
    output: [shot_id_with_issue, relevant_description, revision_suggestion]
}
# The subagent returns findings; the lead member decides whether to revise
report = delegate(request)
# Verify supporting evidence before acting on suggestions
if report.has_supporting_evidence:
    decide_revision(report)
else:
    clarify_missing_material(report)
```

Here `context` provides the basis for judgment, and `output` fixes the deliverable contract. If the waiting shot lifts the cloche prematurely, the reviewer flags that exact conflict. Following the schema used later in Experiment 6-1, a concise report looks like this:

```json
{
  "approved": false,
  "issues": [{
    "shot_id": "s03",
    "problem": "The cloche is already lifted at the end of the waiting shot, whereas the next shot starts with the cloche closed.",
    "suggestion": "Keep the cloche closed throughout the waiting shot and leave lifting it to the next shot."
  }]
}
```

Here `approved` set to `false` indicates the review failed, `issues` itemizes concrete defects, and `s03` points to the third shot. The coordinator uses this report to target its edit and resubmits for review. Remember that this report verifies only the written storyboard—generated video still needs visual screening afterward.

A major advantage of delegation is information isolation: the subagent keeps its exploratory reasoning inside its own session and returns only conclusions, supporting evidence, and open questions. If anything is disputed, the lead agent inspects raw sources on demand. This offloads work while keeping the main context clean and traceable. Note that isolated sessions separate conversation history only; preventing concurrent edits to the same files requires the workspace controls discussed in Section 6.5.

### 6.2.2 Parallel Delegation

Once the shared story and character design are locked, we can assign two storyboard members to work simultaneously: one refines the preparation and pouring shots, while the other refines the waiting and reveal shots. Advancing multiple subtasks concurrently and merging their outputs once collected is called <strong>parallel delegation</strong>.

One prerequisite is non-negotiable: both members must receive the complete story. If the first member gets only the first two shots without knowing the ending reveals instant noodles, it may introduce mismatched cookware or props. Task division bounds what each member *delivers*, never the shared premise and constraints.

![Parallel delegation: independent work collected and synthesized](../../assets/chapter06/zh/03_%E5%B9%B6%E8%A1%8C%E5%A7%94%E6%B4%BE_v2.hires-d25d6cd8.png)

<em>Figure 6-5 Parallel delegation. Multiple subtasks run concurrently; the lead agent gathers required results and synthesizes them.</em>

Both Codex's subagent mechanism and Anthropic's multi-agent research system follow this pattern of dispatching parallel local tasks and synthesizing results in a lead task.<sup>[4,5]</sup> In research workflows, agents explore separate angles simultaneously; in our film studio, two storyboard members share the same story brief and each submits only its assigned two shots:

```python
# Align on the shared story first so parallel members do not invent conflicting premises
story = confirm_shared_story()
tasks = [detail_first_two_shots(story), detail_last_two_shots(story)]
runs = [spawn(task) for task in tasks]
# Wait for all required outputs before merging and checking continuity across seams
reports = await_required_results(runs)
storyboard = combine_in_shot_order(reports)
review(storyboard, story)
```

In this flow, `await_required_results` waits until every mandatory subtask returns, `combine_in_shot_order` assembles them sequentially into a full storyboard, and a final review checks the whole sequence. No matter how polished the first half looks, the plan is incomplete until the second half arrives.

After merging, inspection focuses heavily on the seams between assignments. The first half might end with the bird setting down the kettle while the second opens with the kettle still raised, or both members might script a cloche reveal. Even when each half reads well on its own, their boundary states must match so the combined shots tell one continuous story.

Parallel delegation serves not only "partitioned production" but also "parallel candidate exploration"—for instance, having two members each propose a twist ending and picking the better one against character consistency, runtime cap, and production feasibility. Partitioned production merges complementary pieces into a whole, whereas candidate exploration selects one winner under shared criteria; their aggregation logic differs accordingly. As member counts grow, synthesis overhead rises too, so agree upfront on what core evidence every deliverable must carry.

### 6.2.3 Hierarchical Delegation

Suppose this short film expanded into a multi-scene feature, with each scene split further into motion, storyboarding, and sound. A single top-level coordinator would quickly drown in low-level details. Introducing a middle layer lets a scene lead own a cohesive sub-goal, delegate local subtasks downward, reconcile conflicts locally, and deliver a complete scene upward. This multi-level decomposition and synthesis is called <strong>hierarchical delegation</strong>.

![Hierarchical delegation: layered decomposition and integration](../../assets/chapter06/zh/04_%E5%88%86%E5%B1%82%E5%A7%94%E6%B4%BE_v2.hires-41d80d42.png)

<em>Figure 6-6 Hierarchical delegation. Work is partitioned layer by layer; intermediate members synthesize local outputs before reporting back to the lead task.</em>

For example, a scene lead dispatches motion storyboarding and sound design separately. Once both return, it checks that sound cues align with actions and pauses leave enough breathing room, then delivers the vetted scene upward. The top coordinator focuses solely on scene-to-scene transitions rather than micro-managing every local beat.

The test for adding a middle layer is pragmatic: does it actually absorb integration and conflict resolution? If an intermediate layer merely forwards lower-level reports verbatim, it only adds latency and telephone-game distortion. Hierarchy pays off only when it resolves intra-scene contradictions locally. With only four shots in *Gudang's Kitchen*, flat parallel delegation plus unified review is cleaner; reserve hierarchy for longer works.

Deeper hierarchies also amplify information drift—character design and the twist ending must never get dropped across handoffs, and upward reports should explicitly flag unresolved decisions requiring higher authority. The runtime must also enforce maximum delegation depth and total task budgets so decomposition always bottoms out in executable leaf work.

In Experiment 6-1, run parallel delegation directly on Gudang's four-shot story and watch how unified review catches seam gaps after merging two storyboard halves.

> <strong>[Experiment 6-1: Stitching Two Storyboards into One Story.](../../../code/chapter06/6-1_storyboard_collaboration/README.md)</strong>
>
> An early cut of *Gudang's Kitchen* had a jump cut. In one shot, the kettle steamed and Gudang nudged a spoon; in the next, the cloche was already set down. Viewers saw hot water, yet never saw what Gudang did with it. That seam sat right on the boundary between two storyboard members.
>
> Write one shared editing convention for both members. What action must the first group show clearly? Where can the second group pick up, and what must stay hidden until the cloche lifts? Give both groups the same story and convention to write two shots each. Read the end of shot 2 straight into the start of shot 3, then compare against the reviewer's notes. When revisions are needed, send back only the affected shots.
>
> Setup, run steps, and plan comparisons are in the [Experiment 6-1 Guide](../../../code/chapter06/6-1_storyboard_collaboration/TEACHING.md).

Across single-task, parallel, and hierarchical delegation, scoped results always return to the delegator. Next, we examine a different organizational pattern: handing active ownership directly to the receiving member so it faces follow-up requests itself.

## 6.3 Handoff-Based Collaboration

After watching a rough cut, you might fire off several rapid audio tweaks: "Soften the pouring sound," then "Leave a little more pause at the end." Letting a sound specialist handle that entire back-and-forth directly requires transferring active ownership to it. Shifting ongoing control to another member is called a <strong>handoff</strong>.

Handoffs can trigger either by domain specialty or when a project advances to its next production stage. Either way, two things must be explicit: which background materials the incoming member receives, and which session receives the user's next message.

### 6.3.1 Specialty-Based Handoff

When you say "The pouring sound is too loud," the current production member can hand off the rough cut, audio timeline, and your feedback to the sound specialist. When you follow up with "Softer still, but keep the sound of pouring stopping," the new message routes straight into the sound specialist's session—allowing it to iterate seamlessly without forcing the production member to act as a middleman.

![Sound specialist taking over audio adjustments and follow-up requests](../../assets/chapter06/zh/01_%E5%A3%B0%E9%9F%B3%E8%A6%81%E6%B1%82%E7%9A%84%E4%BA%A4%E6%8E%A5.hires-876f9f7f.png)

<em>Figure 6-7 Specialty-based handoff. The runtime updates the active handler and delivers required materials and subsequent inputs to the sound specialist.</em>

The agent framework LangChain provides an explicit Handoffs design: the application tracks the active handler inside session state, updating the active member and transferring needed context whenever a handoff fires.<sup>[2]</sup> In our audio-tweaking scenario, the runtime validates the target member and handoff payload before switching control:

```python
if current_member.needs_sound_specialist(request):
    context = prepare_handoff(
        current_film, sound_plan, request, unresolved_items
    )
    # Validate target member and handoff materials before transferring ownership
    validate_target_and_context("sound", context)
    session.active_member = "sound"
    session.context = context

# Subsequent input goes to the active handler instead of snapping back to the original member
reply = run(session.active_member, session.context, next_input)
```

Notice that a handoff changes more than the tone of one reply—it rewires where subsequent user inputs go. The state transition for this audio adjustment runs as follows:

```text
Before handoff: Active handler is the production member.
At handoff: Sound specialist receives the rough cut, audio plan, and the request "The pouring sound is too loud."
After handoff: "Softer still, but keep the sound of pouring stopping" routes directly to the sound specialist's session.
Edit scope: Adjust only the pouring sound; keep approved shots and cuts intact.
```

In code, `active_member` determines who receives the next message, while `context` determines what materials the incoming handler holds. If a system merely replies in text "Passing this to the sound specialist" without updating `active_member`, the next follow-up lands back on the production member. Conversely, flipping `active_member` without transferring the audio plan leaves the sound specialist unable to continue.

### 6.3.2 Stage-Based Handoff

Another common handoff occurs at production stage boundaries. While the storyboard is in flux, a planning member handles story and shot requirements. Once the plan is locked, control hands off to a production member to generate visual assets. Once every video clip is ready, control hands off to an editor for assembly and fine-tuning. Each stage handoff must carry that stage's approved artifacts plus any unresolved open items.

![Transferring to the next stage member once plans and assets meet entry criteria](../../assets/chapter06/zh/02_%E5%88%B6%E4%BD%9C%E9%98%B6%E6%AE%B5%E7%9A%84%E4%BA%A4%E6%8E%A5.hires-464f3b4e.png)

<em>Figure 6-8 Stage-based handoff. Once entry criteria are met, the next member takes over; while gaps remain, work stays in the current stage.</em>

Entry criteria across stages must be programmatically verifiable. Before handing off to asset production, check which storyboard version is approved; before handing off to editing, verify that every required video file is readable and matches the active storyboard version. If the pouring clip has not been generated yet, stay in the current stage to close the gap—never advance simply because the previous member wrote "All done!" in chat.

Also distinguish "sequential pipeline execution" from "control handoff." Calling planning, production, and editing tools one after another is merely sequential orchestration; setting the editor as the active handler so your follow-up cut tweaks go directly to it is a true handoff. Finally, plan the reverse path too: if you decide mid-edit to rewrite the story, specify upfront how control rolls back to planning and which approved assets must be re-verified.

In Experiment 6-2, hand an editing adjustment to a specialist and observe how follow-up instructions rely on continuous context.

> <strong>[Experiment 6-2: Letting an Editor Handle Follow-Up Revisions.](../../../code/chapter06/6-2_specialist_handoff/README.md)</strong>
>
> The editor proposes two ways to shorten the waiting segment, and you reply: "Go with the second option you just suggested." Another member—even one given the original film, duration cap, and full brief—may have no idea what "the second option" refers to.
>
> Send the exact same follow-up to a member that retains the prior turn's proposals versus one that received only the static brief. First determine which member has the basis to proceed, then inspect its chosen waiting duration and audio plan. If you want a fresh member to take over without forwarding the whole chat transcript, what must travel inside the handoff brief?
>
> Setup, run steps, and output inspection are in the [Experiment 6-2 Guide](../../../code/chapter06/6-2_specialist_handoff/TEACHING.md).

Handoffs answer "which single member owns the active turn." When a project enters iterative revisions where multiple members must retain their own working memory and coordinate back and forth, we step up to team-based collaboration.

## 6.4 Team-Based Collaboration

Passing one review rarely ends production—the film keeps evolving. Changing the twist ending forces storyboard updates; pulling the reveal cut earlier requires shifting audio cues along with it. Keeping multiple members stateful and collaborating continuously on the same deliverable forms an <strong>Agent Team</strong>.

Running a team requires both a clear shared plan and live visibility into what each member is doing. Members can keep their sessions alive between rounds while waiting for updates, yet overall completion still rests on whether the deliverable meets its bar. Below we examine three core questions: who steers overall direction, how pending work gets claimed fairly, and how members negotiate coupled constraints.

### 6.4.1 Centralized Coordination

Swapping the instant noodles at the end for another dish ripples across the storyboard, prop list, and post-reveal timing. Someone needs to stay continuously on point to assess impact, lock which story version is canonical, and notify every affected member—that role is the coordinator agent.

In operation, the coordinator communicates the new ending to the storyboard member, routes the draft for review, and sends any continuity issues back to the *same* storyboard member for revision. The storyboard member preserves its creative context from the prior pass, while the coordinator guards global consistency across the entire film.

![Coordinator assigning follow-up work to the same persistent member](../../assets/chapter06/zh/07_%E9%9B%86%E4%B8%AD%E5%8D%8F%E8%B0%83_v2.hires-30a5d0b4.png)

<em>Figure 6-9 Centralized coordination. The same member keeps its session, picks up follow-up work, and returns updated outputs to the coordinator.</em>

Claude Code's Agent Teams—providing a coordinator, independent contexts, a shared task list, and inter-agent messaging—offer a concrete reference for this team architecture.<sup>[1]</sup> Inside our studio, the coordinator guards the overarching story and delivery requirements while leaving domain-level judgments to each specialist.

For instance, the sound member can tune cue volume entirely on its own. If it believes the waiting shot needs an extra second for buildup, however, that affects overall pacing and must go back to the coordinator for shared-plan approval. Drawing a clear line upfront between local autonomy and decisions requiring global sync cuts down unnecessary back-and-forth while keeping everyone aligned on one canonical version.

### 6.4.2 Shared Task Claiming

When multiple shots need inspection, rather than having the coordinator assign every item one by one, place pending work on a shared task board recording each item's goal, owner, dependencies, and status. As soon as a member finishes its current task, it claims the next ready item from the board, while the coordinator keeps a live view of what remains.

Concurrent claiming must prevent a classic race condition: if two members see "Inspect pouring shot" at the exact same instant and both start working, model calls and time are wasted. The task board must combine "check readiness" and "assign owner" into one indivisible step so each task lands with at most one member—a mechanism called <strong>atomic claiming</strong>.

![Task board state before and after claiming, plus subsequent member work](../../assets/chapter06/zh/10_%E5%85%B1%E4%BA%AB%E4%BB%BB%E5%8A%A1%E7%9A%84%E9%A2%86%E5%8F%96%E4%B8%8E%E4%BA%A4%E4%BB%98_v2-f4789d44.png)

<em>Figure 6-10 Shared task claiming. Here Member A claims the pouring check, so Member B moves on to the reveal check. Passing acceptance marks the inspection task done, which does not by itself mean the video asset passed quality checks.</em>

Hermes Agent's task board centralizes task states, prerequisites, and ownership so downstream tasks unlock only after upstream work passes acceptance.<sup>[3]</sup> In Gudang's studio, pouring and reveal inspections run in parallel, unlocking revision-list synthesis only once both reports are accepted:

```python
board.add("pour", goal=inspect_pouring_shot)
board.add("reveal", goal=inspect_reveal_shot)
board.add("revision_list", depends_on=["pour", "reveal"])

# Claim and lock ownership atomically to prevent duplicate execution
task = board.claim_ready_atomically(member)
if task:
    report = member.run(task)
    board.submit(task, report)
    # Submission is not acceptance; verify required checks first
    if report_covers_required_checks(task, report):
        board.accept(task)
```

Here `depends_on` declares prerequisites and `claim_ready_atomically` atomically verifies readiness and assigns the owner. After submission, the system checks that the report actually covers every required item before accepting the task and unblocking downstream work.

Also keep "inspection task completed" distinct from "asset passed quality bar." A report that accurately flags "No water stream visible in the pouring clip" fully completes the *inspection task*, yet the *video clip* still needs rework. Compiling a revision list needs valid inspection reports; exporting the final cut needs approved video assets. Define task-board acceptance criteria directly around what downstream work actually requires.

### 6.4.3 Peer Negotiation

In real production, two members often satisfy their individual goals while clashing with each other: the editor plans to move the reveal cut half a second earlier while the sound specialist places audio cues on the old timing. Rather than discovering audio-video drift only after exporting the film, let the affected members exchange constraints directly and reconcile conflicts at the planning stage.

Drawing on the timing constraints used later in Experiment 6-3, consider one concrete negotiation exchange: preparation, pouring, and reveal total 14 seconds, the waiting segment needs at least 1.5 seconds, and total runtime cannot exceed 16 seconds.

```text
Storyboard member: Keep 2.5 seconds for waiting so viewers clearly see the cloche stays closed.
Editing & sound member: That makes the film 16.5 seconds, over the cap;
                        waiting can be only 1.5 to 2 seconds, and cues must finish inside that window.
Storyboard member: Switch waiting to 2 seconds, total 16 seconds;
                   shift the waiting-segment cues accordingly and leave other shots unchanged.
```

In one direct exchange, the editing and sound member supplied the runtime cap the storyboard member lacked, converging waiting time cleanly from 2.5 seconds to 2 seconds. Once timing aligns, audio cue start and end timestamps shift in lockstep. Figure 6-11 illustrates how moving the cut point shifts audio placement accordingly.

![After shortening the waiting segment, sound cues must be rescheduled to fit the new cut](../../assets/chapter06/zh/11_%E5%88%87%E7%82%B9%E4%B8%8E%E5%A3%B0%E9%9F%B3%E7%9A%84%E6%97%B6%E9%97%B4%E5%AF%B9%E7%85%A7_v2-5c75b649.png)

<em>Figure 6-11 Negotiating cut points and sound. Once waiting shortens from 2.5 s to 2 s, audio cues must move inside the new waiting window. The horizontal axis measures time from the start of the waiting shot; purple blocks indicate cue placement and duration rather than measured waveforms.</em>

Once both sides agree, the settled waiting duration and cue positions must be written back to the single shared plan and communicated to the integrator. Consensus that stays buried in chat logs never reaches the export script, which will keep cutting on old timestamps.

Remember too that agreement between members confirms consistency only on paper. Whether the audio cues feel natural against motion and whether a two-second beat sells the joke still require exporting and watching the film.

In Experiment 6-3, give storyboard and editing members different slices of the constraints and observe how they negotiate a feasible timeline—and how they escalate when constraints conflict irreconcilably.

> <strong>[Experiment 6-3: Coordinating Motion, Duration, and Sound.](../../../code/chapter06/6-3_team_negotiation/README.md)</strong>
>
> Gudang's pause before lifting the cloche makes or breaks the punchline. The storyboard member wants at least 1.5 seconds, while the editor must keep total runtime within 16 seconds. Each holds only part of the constraints. Follow their proposals and replies to pinpoint which message finally lets the other side compute the feasible pause range.
>
> Next, tighten the total cap to 15 seconds. With the other three shots already totaling 14 seconds, how should the team report the impossibility to you? Check the shortfall it reports, then decide whether to extend total runtime or trim the pause. Once you get the new timeline, listen to whether the two pre-reveal audio cues still fit cleanly.
>
> Setup, run steps, and plan comparisons are in the [Experiment 6-3 Guide](../../../code/chapter06/6-3_team_negotiation/TEACHING.md).

Centralized coordination, shared task claiming, and peer negotiation can be mixed flexibly. With organizational patterns clear, let us drop down to the runtime layer in the next section to see how execution order, message delivery, file isolation, and resource limits actually work in code.

## 6.5 Orchestration and Runtime Mechanisms

Clear roles are only the starting point; the runtime system must also ensure every task launches at the right moment—storyboards wait for a locked story, editing waits for complete footage, and revised shots re-enter review. <strong>Orchestration</strong> turns those dependencies and constraints into concrete execution order, routing rules, and managed runtime state.

### 6.5.1 Sequential, Parallel, and Conditional Routing

Locking the story before detailing the storyboard—where each step directly consumes the previous output—is <strong>sequential execution</strong>. Once character appearance, set design, and action conventions align, independent clips can render concurrently via <strong>parallel execution</strong>, converging again at editing once every required clip for the current cut is ready.

When a mid-project change touches only one part, there is no reason to rebuild the entire film from scratch. Tweaking an audio cue leaves existing video untouched; changing the pouring action requires checking whether the old pouring clip is now stale. Branching dynamically based on inspection outcomes is called <strong>conditional routing</strong>—maximizing reuse of valid work while redoing only affected pieces.

Real studios combine all three: run sequential alignment on the shared plan, produce independent shots in parallel, and conditionally route inspection results to delivery or targeted rework. Agents focus on judgment and tool calls while the runtime enforces startup conditions, joins, and state transitions reliably.

### 6.5.2 Inspection and Revision Loops

During early production of *Gudang's Kitchen*, a generated pouring clip showed only the bird standing beside the kettle with no pouring motion at all, making the jump to served food in the next shot jarring. Fixing that clip required pinning feedback to a concrete gap: how do viewers clearly see food preparation happening? The revised requirement became "show a visible water stream and the motion of stopping the pour," followed by watching the newly generated clip to verify.

This closed loop—inspecting an artifact, pinpointing gaps against requirements, revising, and re-inspecting—is an <strong>inspection and revision loop</strong>. Actionable feedback must directly guide the next edit. Table 6-2 illustrates the four elements of effective feedback on the pouring shot.

<em>Table 6-2 Revision evidence for the pouring shot.</em>

| Feedback Element | Question Answered | Example |
| --- | --- | --- |
| Inspected target | Which exact version was checked? | Pouring shot v1 |
| Observed evidence | What actually happened on screen? | Protagonist stands beside kettle; no visible water stream |
| Requirement | What is missing? | Viewers must see food preparation taking place |
| Revision direction | What should the next version change? | Show visible water stream and the stop-pouring motion |

Figure 6-12 wires this feedback back into the production loop. Every piece of feedback binds to the specific version inspected, and newly generated footage must be screened afresh rather than inheriting an earlier verdict.

![From a clip missing a water stream to revised targets showing pouring and setting down the kettle](../../assets/chapter06/zh/12_%E4%BB%8E%E9%95%9C%E5%A4%B4%E7%BC%BA%E5%8F%A3%E5%88%B0%E4%BF%AE%E8%AE%A2%E6%A3%80%E6%9F%A5_v2-b4fd3d60.png)

<em>Figure 6-12 From shot gap to revision inspection. Storyboards highlight missing actions and revision targets; once new footage renders, viewers still confirm whether the water stream and stop-pouring motion read clearly.</em>

```python
candidate = maker.run(task)
for attempt in range(revision_budget + 1):
    # Always inspect the current candidate; never reuse verdicts from older versions
    evidence = inspect(candidate, task.requirements)
    if evidence.meets_requirements:
        return candidate
    # Return an incomplete status with supporting evidence once the budget is exhausted
    if attempt == revision_budget:
        return incomplete(candidate, evidence)
    feedback = reviewer.explain(candidate.version, evidence)
    candidate = maker.revise(candidate, feedback)
```

Inspection steps split naturally by type: deterministic code verifies video decodability and duration limits, while vision-capable models or human reviewers evaluate motion clarity and comedic timing. Regardless of who reviews, the inspector must examine the actual artifact against original requirements rather than trusting the producer's self-summary—otherwise adding a reviewer merely echoes the same blind spots.

Revision loops also need explicit exit rules: deliver upon passing, or halt and return an incomplete state (with current artifacts and gap notes intact) once the revision budget runs out or a blocking prerequisite is missing. Also remember when evaluating revision mechanisms: a task that passes on the first try tells you nothing about whether the revision loop works; only observing an initial failure, specific feedback, and a subsequent fix proves the loop adds value.

Returning to Experiment 6-1, trace a reviewer report to the revised shot and compare the two inspection records before and after: the earlier report documents the flaw, while the fresh check confirms the updated version actually passes.

### 6.5.3 Plan Generation and Dependency Scheduling

Gudang's four shots ultimately settled on 2 s, 5 s, 3 s, and 7 s: a crisp intro for preparation, room for the pouring action, a beat of suspense for waiting, and space for reaction on the reveal. Fixing each segment's narrative beat and duration upfront gives video generation, editing cuts, and audio alignment a single shared reference.

Turning a story into executable tasks means specifying inputs, deliverables, and acceptance criteria for every step. "Produce pouring shot" takes the approved character sheet and action prompt, delivers a readable video file, and passes only when a visible water stream appears. Organizing these tasks together with their ordering constraints produces an actionable execution plan.

For predictable pipelines, code can hardwire the stage sequence—storyboard, review, production, editing—known as <strong>static orchestration</strong>. If assembly later uncovers an unexpected cloche mismatch and the system inserts an ad-hoc continuity check mid-run, that runtime adaptation is <strong>dynamic orchestration</strong>. Production systems typically combine both: a stable outer backbone where a planner can propose extra tasks inside a stage while the runtime validates dependencies, prevents duplicates, and enforces remaining budgets:

```python
proposal = planner.propose_next_task(findings, board)
if proposal is not None:
    # Normalize scope and deliverables first, then verify dependencies, budget, and duplicates
    task = normalize_scope_and_output(proposal)
    if valid_dependencies(task) and within_budget(task):
        if not duplicates_existing_work(task):
            board.add(task)
```

A plan answers "what needs to be done in total"; at runtime, the system must continuously answer "which tasks can start *right now*?" Pouring and reveal checks can run concurrently, whereas compiling the revision list must wait for both reports. Representing tasks as nodes and prerequisites as directed edges creates a <strong>task dependency graph</strong>.

![Dependencies and readiness states of shot inspections](../../assets/chapter06/zh/06-13_%E6%A3%80%E6%9F%A5%E7%BB%93%E6%9E%9C%E4%B8%8E%E4%BB%BB%E5%8A%A1%E4%BE%9D%E8%B5%96-33f40310.png)

<em>Figure 6-13 Pouring inspection is complete, the revision list still waits on the reveal inspection, and unrelated asset organization can continue.</em>

The program that dispatches tasks dynamically from this graph is the scheduler. Whenever any task returns, the scheduler validates and updates the board, then immediately dispatches newly unblocked tasks to free workers without waiting for an entire wave to finish in lockstep:

```python
while unfinished_tasks_exist():
    validate_and_update_board(receive_available_results())
    if all_required_tasks_accepted():
        return evaluate_final_product()
    # Only tasks whose prerequisites passed acceptance become ready
    ready = tasks_with_accepted_dependencies()
    # Dispatch up to available worker slots; launch only after atomic claim succeeds
    for task in choose(ready, free_worker_slots):
        if claim_atomically(task):
            dispatch(task, required_context(task))
    # If nothing is running and nothing is ready, report why the workflow is blocked
    if no_running_tasks() and no_ready_tasks():
        return blocked_with_reasons()
    wait_for_result_or_deadline()
```

The scheduler follows task-board acceptance criteria strictly: once valid inspection reports return for pouring and reveal, compiling the revision list starts immediately, while final export waits patiently for revised, approved clips.

As task graphs grow, the scheduler must also guard against dependency cycles—for instance, "edit waits on review while review waits on edit" deadlocks both tasks. Break cycles by unrolling each revision into a fresh versioned node capped by a maximum round limit. Also distinguish message passing from execution dependencies: allowing two members to exchange messages does not mean they should block each other in the task graph.

### 6.5.4 Context Distribution and Message Delivery

After negotiation locks a new cut point, how does the sound specialist receive the updated timing promptly? The runtime must supply essential context when tasks launch and send targeted notifications whenever shared decisions change so everyone works off the same version of the plan.

Different roles need different slices of context. Storyboard members need character design, the full story, and their assigned shots; sound specialists need current cut points, action beats, and pause windows. Everyone needs the currently active plan, not obsolete drafts. A lean pattern pushes only what is essential for the role, paired with an index of full artifacts for on-demand lookup when questions arise.

Change notices and inspection reports should always carry explicit pointers—linking a notice to the updated edit-plan version or an inspection report to the exact asset file checked—so recipients can verify version alignment.

Controlling inter-agent communication overhead works along two distinct axes: trimming message payload size, and routing messages strictly to affected recipients. Figure 6-14 separates these two levers. Compressing payloads must never strip out essential evidence, and narrowing recipients must never omit someone impacted by a change.

![Message payload size versus routing path](../../assets/chapter06/zh/06_%E6%B6%88%E6%81%AF%E5%86%85%E5%AE%B9%E4%B8%8E%E6%8A%95%E9%80%92%E8%B7%AF%E5%BE%84_v8.hires-8963d202.png)

<em>Figure 6-14 Compressing message content and narrowing recipients independently control how much each member reads and who receives the message.</em>

When a handoff artifact is large, write it to shared storage and send only its version ID, headline conclusions, and file path inside the message so recipients read details on demand.

When debugging collaboration failures, remember one fundamental rule: <strong>a message being sent, being read, and being acted upon are three completely separate events.</strong> Writing a message to a queue still requires the scheduler to dequeue it into the recipient's prompt—and even after the recipient reads it, only its outputs and artifacts prove whether the update was actually adopted. Asynchronous subagent callbacks require tracking each of these delivery states just as carefully.

### 6.5.5 Workspace Isolation and Artifact Merging

The pouring clip and audio cues can be edited concurrently, yet fresh audio must never overwrite source footage, and a newly generated clip must not replace a file while a reviewer is inspecting it. Shared character sheets and storyboards stay read-only references, while each member writes new outputs into an isolated location until an integrator selects approved versions to assemble the cut.

Spatial isolation defines each member's write boundary cleanly. In collaborative software engineering, boundaries can follow files or modules, or—when multiple agents modify the same repository concurrently—separate Git worktrees (isolated working directories checked out from one repo) so each member edits and tests on its own copy before unified review and merge. Note that even when coding tools support worktree isolation, spawning a subagent does not automatically create an isolated worktree for it.<sup>[4]</sup>

Even when every member passes local checks inside its own workspace, merging can still expose integration faults: a clip and an audio track each work fine alone yet drift out of sync together, or two code patches pass isolated unit tests yet fail after merging due to mismatched field names. Final acceptance must therefore always run on the merged artifact.

Filenames alone cannot identify which exact version was verified. Just as in earlier chapters, hash each artifact's content and embed that digest in its inspection report so any file edit immediately invalidates stale approvals. A hash binds a report strictly to a specific file version; whether the check itself was thorough still depends on what was tested.

Accompany every exported cut with a manifest listing exact shot, audio, and edit-plan versions so future partial revisions can see at a glance which existing assets stay reusable.

### 6.5.6 Lifecycle and Resource Control

Long-running tools such as video generators typically return a job ID immediately and produce media later. After persisting that job ID, the runtime should poll the same job; a single wait timeout means only that the polling window elapsed, not that remote generation failed—and certainly never justifies blindly submitting a duplicate paid job.

The runtime must manage every task's full lifecycle. While waiting on remote rendering, it can organize local assets in parallel, then verify file readability and route to review once completion fires. When every clip is mandatory for the final cut, wait for all of them; when exploring multiple candidate endings in parallel, cancel remaining speculative jobs as soon as one strong candidate passes, saving cost.

Cancellation and crash recovery must always defer to ground-truth external state. A remote job may have finished right as a cancel request went out, so issuing a cancel does not undo an already-completed external effect. After a process crash and restart, a local status reading "running" does not guarantee the remote job is still alive. Recovery must query actual remote state and existing outputs using saved job IDs before deciding to keep waiting or resubmit—keeping execution recovery cleanly separate from re-delivering result messages. Chapter 10 explores durability and execution-environment guarantees in greater depth.

Another recurring issue is duplicate message delivery: a result already arrived, yet a network retry delivers the same notification again. Assigning each delivery a stable message ID lets the receiver detect duplicates and skip reprocessing—the idempotency pattern from Chapter 2, ensuring repeated deliveries never trigger duplicate side effects. Of course, a newly revised version must receive a brand-new message ID so it is never discarded as a duplicate.

Pair message IDs with content consistency checks: if payload content changes while reusing an old ID, the receiver must flag an [ID conflict](../../../code/chapter06/reference_materials/runtime/README.md#5-定向消息) and raise an error rather than silently treating it as a benign duplicate.

Finally, cap resources across the entire multi-agent run. Concurrency limits bound simultaneous active jobs, while total budgets cap cumulative calls, spend, or elapsed time. Even with just two members, endless review-and-rework loops can burn through budgets rapidly—so bound maximum revision rounds explicitly and reserve budget for final integration and acceptance.

Stay clear-eyed about parallelism: adding more members does not automatically speed up delivery. If editing is waiting on one slow bottleneck clip, adding two more sound specialists will not shorten total wait time—and sharing one rate-limited external API across many members can actually worsen queuing delays. In the next section, we weigh final output quality directly against real resource costs to judge whether collaboration pays off.

## 6.6 Evaluating Collaborative Systems

Now that the short film plays end to end, two deeper questions remain: did the film actually tell its story well, and is this multi-agent setup genuinely worth keeping? Answering the first requires watching the work; answering the second requires weighing quality gains directly against elapsed time and spend. Below we begin with evaluation goals for *Gudang's Kitchen*, then introduce two objective benchmark tasks with unambiguous ground truth to dissect collaboration gains and costs more cleanly.

### 6.6.1 From Deliverable Requirements to Evaluation Goals

"Having multiple agents make a short film" is an organizational choice, not an evaluation criterion. Returning to Gudang's story, break a vague "is it good?" into three observable checks: Is the pouring action clearly shown? Do waiting and reveal connect smoothly? Does the instant-noodle twist land clearly for viewers?

Start acceptance with objective, easily checked criteria: deterministic code checks playability, duration, and audio tracks; visual screening checks character consistency, props, and key actions; creative evaluation judges pacing and comedic timing against artistic intent. Asking someone who never read the storyboard to watch the cut and retell the story immediately exposes narrative gaps that insiders overlook.

Next, tie every collaboration feature to a concrete hypothesis: adding a reviewer catches shot contradictions earlier, parallel storyboarding cuts wait time, and isolated storage prevents local edits from breaking global state. Binding every architectural choice to a verifiable goal tells your logs exactly what to measure.

For a four-shot short like *Gudang's Kitchen*, clean delegation plus unified review covers the core workflow well. Persistent teams and shared task boards earn their keep only once projects lengthen, rework frequency climbs, and simpler patterns start straining.

### 6.6.2 Task Outcomes and Resource Costs

Evaluating a multi-agent system splits quality into three progressive layers: whether each member fulfilled its scoped task, whether handoff artifacts are usable downstream, and whether the merged final product satisfies the shared goal. A storyboard member delivering text on time does not mean the rendered video shows the action; individually playable clips do not guarantee smooth cuts when spliced. Table 6-3 aligns these three quality layers with resource costs in one checklist.

<em>Table 6-3 Evaluation targets and observation methods for film collaboration.</em>

| Evaluation Target | Question to Answer | What to Observe |
| --- | --- | --- |
| Member task | Was the assigned scope completed? | Whether assigned shots were delivered without omissions |
| Handoff artifact | Can the next stage proceed from it? | Whether actions, durations, and versions are unambiguous |
| Final deliverable | Was the shared goal achieved? | Complete actions, seamless cuts, understandable story |
| Resource cost | How much did it take? | Wall-clock time, model usage, media fees, and rework |

When measuring latency, <strong>wall-clock time</strong> is the real elapsed time from accepting the task to passing final acceptance. Parallelism often reduces wall-clock time while raising total resource spend. When accounting for model usage, never count only the final response—include every input and output token spent on coordination, member execution, summarization, and final synthesis, and track image/video generation from actual billing records. Call counts help show pacing, yet one long call and one short call carry very different costs.

Dependencies also impose a hard ceiling on speedup. Suppose two independent shot checks take 3 minutes and 5 minutes respectively, followed by a 1-minute synthesis. Without queuing contention, sequential execution takes 9 minutes, while parallel execution drops to roughly 6 minutes. That longest dependency chain—"5-minute check plus 1-minute synthesis"—is the <strong>critical path</strong>. Adding another idle member cannot shorten wait time along the critical path.

Empirical studies reinforce measuring output alongside total spend. *Patterns and Problems in Emerging Multiagent Systems* compared collaborative vulnerability discovery against independent search: collaborative runs found more bugs, yet also spent more tokens and searched more directories. Once both setups were restricted to the same core directories, bugs found per token looked nearly identical.<sup>[6]</sup> That takeaway is sobering: always log resource budgets and search scope so you can tell whether gains came from collaboration itself or merely from throwing more compute and broader coverage at the problem.

### 6.6.3 Single-Agent Versus Team Comparisons

The cleanest test of the net value of multi-agent division of labor is pitting a single assistant against a team on the exact same problem. In film production, both sides must receive identical story briefs, reference assets, and media tools, enjoy equal inspection and revision opportunities, and operate under matching budget or time caps. Screen finished cuts blind—hiding which system produced each film—so expectations about "team output" never bias judgment.

In controlled comparisons, how information is distributed is itself a major variable. *The Collaboration Tax* studied the cost of coordinating distributed information using three clean conditions: giving one assistant all information unified (full-context single agent), presenting the information in separate chunks to one assistant (split-context single agent), and splitting private information across two members who must reconcile it via dialogue (distributed two-agent team)—separating the difficulty of synthesizing fragmented inputs from the tax of cross-agent communication.<sup>[7]</sup>

Figure 6-15 compares these three setups. Both of the first two conditions give a single assistant access to all material, differing only in whether it arrives pre-consolidated; in the third, each member sees only half the information and must communicate to complete the picture.

![Three organizational conditions for the same underlying information](../../assets/chapter06/zh/06_%E4%BF%A1%E6%81%AF%E7%BB%84%E7%BB%87%E4%B8%8E%E5%8D%8F%E4%BD%9C%E6%9D%A1%E4%BB%B6_v5.hires-750fce7e.png)

<em>Figure 6-15 The same information read unified by one assistant, read in separate slices by one assistant, or reconciled via messaging between two members.</em>

Let S<sub>full</sub>, S<sub>split</sub>, and S<sub>team</sub> denote average scores across the three conditions. The total gap between a full-context single agent and a distributed team decomposes into two terms:

<p class="display-equation"><span>S<sub>full</sub> − S<sub>team</sub> = (S<sub>full</sub> − S<sub>split</sub>) + (S<sub>split</sub> − S<sub>team</sub>).</span></p>

The first term measures the effect of fragmenting material across chunks, while the second measures the effect of replacing single-agent internal synthesis with inter-agent messaging. This decomposition provides a sharp analytical lens—though differences alone do not prove causation, as model strength, tooling, budgets, and stop conditions all matter, and either difference can turn negative whenever specialization helps a team outperform a solo agent.

To isolate distributed-information challenges without subjective creative taste, switch temporarily to a scheduling task with one unique ground-truth answer: two sets of calendars span different time zones, and the system must preserve every attendee's busy blocks to find the earliest common free slot.

> <strong>[Experiment 6-4: Reaching Shared Judgment Across Distributed Information.](../../../code/chapter06/6-4_information_distribution/README.md)</strong>
>
> Six people need a one-hour meeting; Members A and B each hold three calendars. Member A says, "Everyone on my side is free at 13:30." Can Member B send the invite right away? Check that slot against the calendars first, then remove one busy block on Member B's side and see which side's judgment has to change.
>
> Give the exact same calendars to a unified single agent, a split-context single agent, and a two-member messaging team, then compare the earliest slot each picks. Whenever the team misses, check first whether A's proposed slot actually lasts a full hour, then check whether B reconciled it accurately against B's own calendars.
>
> Setup, run steps, and input comparisons are in the [Experiment 6-4 Guide](../../../code/chapter06/6-4_information_distribution/TEACHING.md).

When building comparison tasks, also audit the benchmark itself for shortcuts. If most scheduling problems happen to share the same default slot, even a strategy ignoring calendars can score high; perturb a key calendar constraint and re-check to prove the model actually used the inputs. Likewise, a single lucky score or low-cost run reflects only one trial—use fresh tasks to check generalization and repeated runs on the same task to measure variance—and keep API errors, budget exhaustion, and invalid outputs fully visible in your totals.

### 6.6.4 Failure Localization and Local Intervention

If an exported cut shows the cloche opening twice, tracing backward reveals several possible causes: the storyboard never stated the waiting shot must stay closed, production dropped that requirement, the video model ignored its prompt, or the editor picked a stale clip. One visible symptom can originate at very different stages, so fixes must hit the true source.

*Why Do Multi-Agent LLM Systems Fail?* systematically cataloged failure trajectories across multi-agent LLM systems into three broad families: system design flaws, inter-agent misalignment, and missing task verification.<sup>[8]</sup> Such taxonomies help narrow your search quickly, yet diagnosing any specific failed run still requires pulling real inputs, action logs, message histories, and artifacts as evidence.

Separate *observations* from *hypotheses* while debugging. "The cloche is open in the waiting clip" is an observed fact; "the production member missed the requirement" is a hypothesis to test. If logs confirm the requirement never reached production's prompt, patch that input and re-run production and inspection; if logs show it *did* enter the prompt, keep tracing forward into generation parameters and clip selection.

Modifying only one suspected step while holding everything else constant is called <strong>local intervention</strong>—the cleanest way to confirm a component's actual role. Because LLM generation is stochastic, one passing run after an intervention supports your diagnosis without proving every similar failure shares the same root cause.

Outside filmmaking, interface mismatches across members are especially glaring in software engineering. Experiment 6-5 introduces a multi-module order-reconciliation program split into amount normalization, order-event management, and final report aggregation: inputs may arrive duplicated, out of order, or conflicting, requiring every module to honor one shared field and state contract—ideal practice for cross-module debugging and local intervention.

> <strong>[Experiment 6-5: Does Passing Local Checks Translate into Final Delivery?](../../../code/chapter06/6-5_reconciliation/README.md)</strong>
>
> Two members completed amount normalization and event management, and both passed all of their own checks. Now you take over the merged program. One payment of 100 cents and one refund of 40 cents appear on the final report as a net total of zero. Is the bug in amount conversion, order filtering, or final aggregation? One check bypasses the first two stages and feeds the ledger straight into reporting—use it to narrow the search.
>
> Fix the bug in your own working copy and run the same batch of orders end to end. Then let an integration agent take over and compare what it changed and which checks it ran to verify. Whenever you integrate deliverables from multiple members in the future, keep a matching pair of inputs: one testing the handoff seam, and one testing the final artifact delivered to users.
>
> Setup, run steps, and verification commands are in the [Experiment 6-5 Guide](../../../code/chapter06/6-5_reconciliation/TEACHING.md).

Bringing this diagnostic discipline back to the film studio makes troubleshooting crisp: if an audio cue still follows an old cut point, check sequentially where the cut changed, whether the sound member received the notice, and which plan version the export script actually read—immediately revealing whether to resend a message, re-render audio, or fix integration code.

### 6.6.5 Turning Evaluation Results into Collaboration Improvements

Once a root cause is pinpointed, improvements become surgical: tighten task requirements when storyboards omit actions, repair handoff wiring when cut updates fail to reach sound, or fix version selection when approved clips get left out of the export. Address one concrete issue at a time, re-verify on the full exported film, and keep the change only if it holds up.

When failures repeatedly point to communication overhead and information delivery, hold tasks and roles fixed and compare three strategies side by side: sending full reports, sending concise summaries, and sending summaries plus on-demand readback. Track both token spend and whether essential evidence arrived on time; sending fewer messages is never an end in itself—trimming communication counts as an improvement only while required evidence stays intact.

Research pushes even further by optimizing *which communication links should exist at all*. *Cut the Crap* dynamically prunes inter-agent and cross-round communication edges to reduce messaging cost, optimizing communication topology directly without touching underlying LLM weights.<sup>[9]</sup> In everyday engineering, start by routing messages explicitly from domain relationships; invest extra search cost in learned communication topologies only when static routing genuinely cannot handle dynamic workflows.

Taken together, improving a multi-agent system follows two complementary paths: refining organizational structure (boundaries, routing, and context distribution) and improving individual member capability (teaching members how to ask questions, hand off cleanly, and verify work). In every comparison, state which path a change targets and validate it on fresh tasks. Next, we return to Gudang's studio to turn these collaboration mechanics into a feature of your own.

## 6.7 Capstone Design: Adding a Collaboration Capability to the Studio

Now it is your turn to extend Gudang's studio project with a practical collaboration capability that tightens the handoff among user requests, member assignments, and result verification.

### 6.7.1 Identifying a Collaboration Bottleneck in Production

Before designing anything, run one real revision loop inside the studio using the bundled assets so you experience firsthand how waiting, reveal, and audio cues interact. You can start from the edits in Experiment 6-2 or 6-3, or try a tweak of your own.

Watch closely for the roughest friction point: Do follow-up requests force you to keep repeating background? Does shifting a cut leave audio cues out of sync? Do review notes drift away from the active video version? Pick the single pain point most worth solving and shape it into one complete interaction loop.

> <strong>[Experiment 6-6: Adding a Collaboration Capability to the Studio.](../../../code/chapter06/6-6_film_extension/README.md)</strong>
>
> Choose one extension on the existing studio project, specify its user flow, role division, and verification criteria, and build it with an AI coding tool. You can start with seam review between adjacent shots or pick another collaboration pain point you hit during production.
>
> Complete one full flow on the bundled assets first, then swap out one shot and verify how old versus new versions affect previewing, review verdicts, and follow-up edits. Connect your own API only when fresh model judgment or generated media is needed.
>
> Setup, design outline, and verification checks are in the [Experiment 6-6 Guide](../../../code/chapter06/6-6_film_extension/OPEN_DESIGN.md).

### 6.7.2 Organizing Review Around Shot Seams

If you choose "seam review," start by sketching a clear comparison view: the final frame of the waiting shot on the left, the opening frame of the reveal shot on the right, and the agreed continuity contract beside them. Seeing both keyframes side by side immediately exposes whether the cloche opened early or whether the bird's hand position jumped.

Next, clarify who judges the seam: either you enter revision notes directly, or a vision-capable reviewer reads both keyframes together and flags potential continuity mismatches. Deterministic studio code extracts frames automatically, binds asset version IDs, and routes accepted notes downstream—while real visual playback remains the final authority.

Finally, wire review verdicts cleanly into downstream action. Adjusting a cut point goes to the editor, whereas reshooting an action goes to production—two tasks requiring completely different materials. Before writing UI buttons or message channels, map out exactly who receives each verdict and which versioned evidence travels along with it.

### 6.7.3 Implementation and Verification

Give your clear goal, expected UI flow, and acceptance scenarios to your preferred AI coding tool and ask it first to inspect the studio codebase for reusable modules and edit points. Build incrementally: get the core loop—"inspect assets → submit verdict → drive downstream action"—working end to end before polishing interface details.

Once running, perform at least two checks: first walk through the happy path, then swap out one video clip and verify that previews refresh immediately and that an older version's approval is never mistaken for approval of the new clip. If you wired in a vision reviewer, inspect logs to confirm it actually received both target keyframes and text instructions. Keeping those input and artifact traces is the only way to verify the system truly behaves as designed.

Export and watch the full updated film to judge whether your feature genuinely helped spot or fix a real production issue. A working UI, lossless handoffs, and a noticeably better film are three progressively higher bars—test each in turn, then iterate from whatever new friction surfaces next.

## 6.8 Summary

Using the original short film *Gudang's Kitchen*, this chapter broke down how to connect multiple agents' scoped contributions into one coherent work. Delegation returns localized results to a lead task, handoffs transfer ongoing ownership directly to a specialist, and teams keep multiple members continuously aligned across iterative revisions. Beneath those organizational roles, dependency scheduling, targeted message delivery, workspace isolation, and idempotent lifecycle management ensure every step receives the right materials on the right version.

When designing your own multi-agent system, resist stacking roles upfront. Identify one judgment step genuinely worth separating, lock down its input boundary, deliverable contract, and acceptance criteria, and expand the team only as project complexity warrants. Measure every collaboration change against final deliverable quality alongside wall-clock time, model usage, and rework cost. Passing a local check is merely a ticket to the next step—achieving the shared goal always comes down to end-to-end acceptance.

Effective patterns discovered across repeated rounds of production, review, and revision should not have to be reinvented every time. In the next chapter on self-evolving agents, we explore how systems distill past trajectories into reusable experience, skills, and procedures so performance keeps improving across future tasks.

## Exercises

> <strong>Tip:</strong> Several exercises below have no single fixed answer. Ground your analysis in the materials each member actually received, the artifacts returned, and observed runtime outputs; when making changes, keep before/after versions and document what changed.

1. In Experiment 6-2, inspect which session received the follow-up request and whether it had access to the previous round's proposals. Redesign the same workflow as temporary delegation, diagram the paths of tasks, results, and the next user message, and explain who owns ongoing handling in each design.
2. Two members attempt to claim the same task concurrently, and the task board ultimately lists only one owner. Why does that alone not prove duplicate execution never occurred?
3. A shot inspection report accurately concludes "No water stream visible." Can compiling the revision list and exporting the final film proceed from this report? Write explicit entry criteria for both tasks, and compare them against local checks in multi-module code repair.
4. Two patches pass tests in separate Git worktrees and merge cleanly with zero Git conflicts. Construct a concrete example that still fails after merging, and specify which exact version must be used for acceptance testing.
5. A subagent has finished running, yet the parent task has not received its result. How do you distinguish "retry result delivery" from "re-execute the subtask"? What damage can blind re-execution cause?
6. In Experiment 6-3, pick one constraint given directly to only one member and trace through messages how it entered the other member's reasoning. If the reveal timestamp changed yet audio still uses the old cut point, how do you distinguish an undelivered message, a message omitted from prompt input, and a message read but ignored?
7. Consider a task graph where A and B can run in parallel, C depends on A, and D depends on both B and C. Draw the graph and explain under what timing conditions adding more worker slots fails to shorten total completion time.
8. A team uncovers more issues than a single agent, yet spends four times as many tokens and inspects more directories. What additional controls are needed to isolate the true effect of inter-agent communication?
9. In the multi-module reconciliation case, two members pass local checks while the merged program fails end-to-end verification. Pinpoint the interface mismatch, specify acceptance evidence for the final deliverable, then inject a version conflict and explain why neither old patches nor old test reports can be reused directly.
10. Starting from candidate plans in Experiment 6-2 or 6-3, design a follow-up revision or negotiation-confirmation feature for the studio. Specify how users add requests, what history members receive, which plan version takes effect, and when export is permitted—then analyze which assets and checks must re-run if instant noodles are swapped for a different ending.

## References

[1] ANTHROPIC. Claude Code documentation[EB/OL]. [2026-10-14]. [https://code.claude.com/docs/en/overview](https://code.claude.com/docs/en/overview).

[2] LANGCHAIN. Handoffs[EB/OL]. [2026-10-14]. [https://docs.langchain.com/oss/python/langchain/multi-agent/handoffs](https://docs.langchain.com/oss/python/langchain/multi-agent/handoffs).

[3] NOUS RESEARCH. Hermes Agent documentation[EB/OL]. [2026-10-14]. [https://hermes-agent.nousresearch.com/docs/](https://hermes-agent.nousresearch.com/docs/).

[4] OPENAI. ChatGPT and Codex documentation[EB/OL]. [2026-10-14]. [https://learn.chatgpt.com/](https://learn.chatgpt.com/).

[5] ANTHROPIC. How we built our multi-agent research system[EB/OL]. (2025-06-13) [2026-10-14]. [https://www.anthropic.com/engineering/multi-agent-research-system](https://www.anthropic.com/engineering/multi-agent-research-system).

[6] ANTHROPIC FRONTIER RED TEAM. Patterns and problems in emerging multiagent systems[EB/OL]. (2026-08-13) [2026-10-14]. [https://www.anthropic.com/research/multiagent-systems](https://www.anthropic.com/research/multiagent-systems).

[7] SUN W, WANG Z, HUANG H, et al. The Collaboration Tax: How Much LLM Multi-Agent Systems Pay to Coordinate[EB/OL]. (2026-08-23) [2026-10-07]. [https://arxiv.org/abs/2608.22152](https://arxiv.org/abs/2608.22152).

[8] CEMRI M, PAN M Z, YANG S, et al. Why Do Multi-Agent LLM Systems Fail?[EB/OL]. (2025-03-17) [2026-10-07]. [https://arxiv.org/abs/2503.13657](https://arxiv.org/abs/2503.13657).

[9] ZHANG G, YUE Y, LI Z, et al. Cut the Crap: An Economical Communication Pipeline for LLM-based Multi-Agent Systems[C]//The Thirteenth International Conference on Learning Representations. 2025.
