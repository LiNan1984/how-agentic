# Chapter 10 Agent Infra

After handing a long-running task to an agent, users often step away and return later to inspect the finished deliverables. If the agent is building an event web page, files it has already written should remain intact; even if the controller process exits unexpectedly mid-run, restarting the system should let the task resume from its existing progress rather than starting over from scratch.

Delivering that level of reliability requires far more than strong model reasoning. It calls for careful systems engineering outside the model: isolated, controlled storage for task files; durable records of progress and tool outputs; and fair sharing of finite compute and API quotas across concurrent tasks. These engineering capabilities that keep agents running steadily and predictably are precisely what agent infrastructure is built to provide.

Using an "Agent Computer" viewable live in a browser, this chapter unpacks how these underlying mechanisms fit together into a working task platform. We begin by locating this project within the broader landscape of Agent Infra, then submit a web-page task to watch execution and delivery unfold. From there, we examine execution isolation, durable recovery, task scheduling, observability, and budget-bounded termination in turn, before extending the Agent Workbench with a practical "stopped-task handoff note" feature.

## 10.1 Components and Practical Scope of Agent Infra

### 10.1.1 From Model Calls to a Runtime System

<strong>Agent Infrastructure (Agent Infra)</strong> refers to the general-purpose software and service layer that enables agents to invoke models and tools, persist runtime state, and execute reliably over time. It can run locally on a personal computer or be hosted on a cloud platform. Wiring up a model API is only the starting point: where tools execute safely, how interrupted tasks resume, and how multiple tasks share quotas and compute all depend on this infrastructure layer.

Following the lifecycle of a task, Agent Infra breaks down into several cooperating foundational layers. The model and tool access layer routes requests to available services while handling networking, rate limits, and retries. The execution and scheduling layer prepares controlled environments for code execution, browser actions, and other tools, while managing task queuing, startup, pausing, and teardown. The state and data storage layer persists task progress, workspace files, and cross-task knowledge or long-term memory (here, "state" denotes the system's confirmed runtime status—for instance, which steps have finished and which operation outcomes have not yet been committed to disk).

Beyond core execution, a system also needs unified governance and feedback. Identity and access management specifies who may invoke tools, read data, or control tasks, while observability and evaluation help developers track per-stage latency, diagnose runtime failures, and verify deliverable quality. Many mature platforms organize runtime environments, memory stores, tool gateways, identity services, and observability into composable modular services.<sup>[1]</sup> This breakdown clarifies system responsibilities cleanly without requiring every capability to be deployed as a separate microservice in practice.

This chapter focuses on <strong>task runtime infrastructure</strong>: allocating isolated execution environments, persisting the progress needed to recover from interruptions, coordinating finite local and remote resources, and closing the verification loop around both runtime behavior and deliverable quality. Figure 10-1 marks the exact scope covered here and how it connects to neighboring infrastructure capabilities.

![Related capabilities of Agent Infra and the scope covered in this chapter](../../assets/chapter10/zh/10-1_%E5%9F%BA%E7%A1%80%E8%AE%BE%E6%96%BD%E8%8C%83%E5%9B%B4_v2-86d313ce.png)

<em>Figure 10-1 Agent Infra capabilities and the scope of this chapter. The dashed box highlights the task runtime layer explored here; connecting lines denote cooperation with neighboring layers rather than execution order.</em>

In practice, this chapter builds a local Agent Workbench backed by an existing model API, walking through each engineering design around an event web-page task. Large-scale GPU model serving clusters and multi-tenant cloud operations belong to production planning outside this local setup.

### 10.1.2 Handing a Job to an Agent

The companion Agent Workbench runs locally and operates through a web browser. Once a user submits task requirements and input materials, the agent writes web pages or processes data files inside an isolated sandbox, then packages the results for delivery. An "Agent Computer" panel streams the sandbox desktop live so you can watch execution unfold directly.

The workbench host process runs on either Windows or Linux, while actual tasks always execute inside a Linux sandbox. Consequently, even when the host machine runs Windows, the browser displays a standard Linux desktop environment. Decoupling the host controller from the task execution environment guarantees consistent command-line tools and directory layouts across host operating systems.

We start with a "Weekend Screening Room" event web-page task: the page must clearly introduce the event, present three screening sessions, and provide a working local registration form. The agent reads the provided materials, writes the web code, and opens the result in a browser to verify it.

After completing environment setup, starting the service, and configuring your model API according to the [Agent Workbench Guide](../../../code/chapter10/workbench/README.md), you can submit this task right away. Switching to the "Agent Computer" view shows the browser and terminal updating live. The desktop feed streams through the browser-based remote desktop client noVNC, while underneath the agent carries out its work via file I/O and command-execution tools.<sup>[2]</sup>

Figure 10-2 captures the agent reading task inputs mid-run: the browser on the left waits to load the upcoming web page, while the terminal on the right logs live tool invocations and model-wait states.

![Browser and terminal inside the Agent Computer](../../assets/chapter10/zh/10-2_%E4%BB%BB%E5%8A%A1%E6%89%A7%E8%A1%8C_v2-f8374eaf.png)

<em>Figure 10-2 Task execution inside the Agent Computer, adapted from the live interface.</em>

Once the task completes, you can preview the deliverable online inside the workbench and download the packaged archive. Figure 10-3 shows the preview of the "Weekend Screening Room" page.

![Web deliverable preview inside the Agent Workbench](../../assets/chapter10/zh/10-1_%E5%B7%A5%E4%BD%9C%E5%8F%B0%E6%88%90%E6%9E%9C-c5d89d25.png)

<em>Figure 10-3 Web deliverable preview in the Agent Workbench, with layout cleaned up for presentation.</em>

With the page in hand, perform two hands-on interactive checks: first leave a required field blank and attempt submission, then select the second screening session, complete the form, and submit a local registration to verify that validation prompts and confirmation messages behave as required. Next, download the zip archive and open the page independently in your local browser outside the workbench. This simple test highlights two distinct layers: whether the agent delivered files on time, and whether those files actually satisfy every functional requirement in real use.

### 10.1.3 Harness and Runtime Support

Clicking "Submit" does not block the workbench frontend until the entire job finishes. The server persists the task specification first and returns a task ID immediately; a background scheduler starts execution in turn while the frontend polls progress using that task ID. Decoupling task submission from background execution is called <strong>asynchronous execution</strong>. Closing the browser tab therefore does not interrupt the job—as long as the local backend service keeps running, the task continues progressing.

Once a task starts, following our earlier terminology, the <strong>Agent Harness</strong> orchestrates the loop between model and tools: feeding context and materials to the model, parsing and dispatching tool calls, and deciding from tool outputs whether to continue, pause, or finish. Agent Infra supplies the underlying execution environments, durable storage, and scheduling capacity that this loop relies upon. Figure 10-4 illustrates how the execution loop interacts with the workbench's four runtime pillars.

![Responsibilities and coordination between the Agent Harness and Agent Infra](../../assets/chapter10/zh/10_%E5%B7%A5%E4%BD%9C%E5%8F%B0%E7%9A%84%E6%89%A7%E8%A1%8C%E5%BE%AA%E7%8E%AF%E4%B8%8E%E8%BF%90%E8%A1%8C%E6%94%AF%E6%92%91-8ac5071c.png)

<em>Figure 10-4 Execution loop and runtime support in the Agent Workbench. The upper layer orchestrates model-tool interaction; the lower layer provides environments, durable progress, scheduling, and delivery checks for the same task. The four responsibilities cooperate concurrently rather than denoting sequential stages or mandatory separate deployments.</em>

For example, when the model decides to write `index.html`, the Harness dispatches that request to the file tool, which writes the file inside the sandbox. The return value is committed to the durable state store first before the Harness appends it to the next model turn. Even if the controller process crashes at that exact instant, both the web page on disk and the tool result in the state store remain intact. Decoupling control state from the ephemeral execution container prevents a single container fault from wiping out the records required to recover the task.<sup>[3]</sup>

Note that different systems in industry draw the Harness boundary somewhat differently; some frameworks fold state persistence and sandbox management directly into the Harness itself.<sup>[4]</sup> What matters in architecture design are three concrete questions: which layer decides the next step, which layer executes side effects, and which records must survive a process exit. Starting with execution environments, let us build each mechanism into the workbench.

## 10.2 Execution Environments and Task Isolation

Building a web page entails reading local files, running scripts, and launching a browser. When one machine hosts multiple tasks concurrently, the system must allow each task to access its own materials and tools smoothly while strictly preventing unauthorized cross-task file access and resource contention. Execution environment design addresses this exact balance.

### 10.2.1 Workspaces and Access Scope

Imagine finishing the "Weekend Screening Room" page and immediately submitting a book-club web-page task. Both tasks naturally name their home page `index.html`; sharing a single directory would cause the second write to overwrite the first. The most basic layer of isolation assigns every task its own dedicated <strong>workspace</strong>, ensuring each reads inputs and writes outputs in a separate directory.

Separating directories alone, however, only avoids accidental filename collisions—it does not enforce access control. If both tasks run under the same privileged process, a script in Task A can still read Task B's directory by path. Enforcing strict access boundaries requires a <strong>sandbox</strong>, which restricts what resources a program can see and what operations it can perform at the operating-system level.

The Agent Workbench assigns each task its own Docker container. The container provides an isolated filesystem view and mounts a dedicated persistent volume (a workspace volume) belonging exclusively to that task at `/workspace`. That path exists strictly inside the sandbox and stays isolated from the host machine's project repository. Both containers therefore see the exact same internal directory layout while pointing to completely separate underlying files:

```text
Task A's /workspace                 Task B's /workspace
├── input/   Task A's materials     ├── input/   Task B's materials
└── output/  Task A's outputs       └── output/  Task B's outputs
```

Under the hood, Docker uses Linux namespaces to isolate what processes, mount points, and network interfaces a container can see, and control groups (cgroups) to cap CPU, memory, and other hardware usage.<sup>[5]</sup> The former controls visibility; the latter controls consumption. Even with fully isolated filesystems, a runaway script in one task allocating memory in an infinite loop can exhaust host RAM and bring down another task. Permission boundaries and resource quotas must therefore be configured together.

A practical way to define access scope is to derive permissions backward from concrete task actions: building a local web page requires reading only that task's inputs, writing its output directory, and launching a local browser—never browsing other tasks' directories or talking to the host Docker daemon. Translating required actions into explicit path allowlists, permitted tools, and resource limits puts the security engineering <strong>principle of least privilege</strong> into practice: granting only the minimal permissions necessary to complete the task.

Once access rules are in place, test them from both the "allow" and "deny" sides: verify that valid inputs are readable and outputs writable, and actively verify that attempting to read another task's path is denied. Confirming only the happy path never proves that an isolation boundary actually holds. Equally important, instructing the model in a prompt "not to touch other files" merely nudges model behavior; hard enforcement must come from tool-interface checks and underlying sandbox permissions.

Be realistic as well about container isolation boundaries: Linux containers share the host's Linux kernel (or, when running on Windows via WSL 2, the Linux kernel provided by WSL 2). If a workbench serves untrusted external users and executes arbitrary code, stronger kernel-level isolation warrants evaluation. Lightweight virtual machine monitors such as <strong>Firecracker</strong> give each task its own isolated kernel while trimming virtual device models to keep startup latency and memory overhead low.<sup>[6]</sup> Choosing between containers and microVMs depends on code trust levels, balancing isolation strength, cold-start latency, and memory footprint.

Network egress is another vital part of the isolation boundary. Because local web-page tasks rely strictly on local static assets, the sandbox runs with external networking disabled by default.<sup>[5]</sup> Model API requests are proxied by the host controller process, keeping API keys completely outside the sandbox. Expanding later to online research tasks requires designing explicit network allowlists or egress proxies rather than reusing an offline sandbox as-is.

Finally, execution-layer sandboxing cannot substitute for application-layer user access control. Authentication verifies who sent a request, and authorization verifies whether that caller is allowed to view, cancel, or download a given task. Even with rock-solid container isolation in the backend, if the download endpoint returns files based solely on a task ID, anyone who guesses or enumerates IDs can fetch someone else's deliverables. Upgrading a local workbench to a multi-user service requires enforcing task ownership on every single API endpoint.

To inspect file isolation and deliverable accuracy side by side, Experiment 10-1 applies the workbench to screening-room order data: weekday and weekend order batches share the exact filename `orders.csv`, yet contain completely different sessions and amounts. Both tasks travel through identical submission, isolated execution, and delivery pipelines; comparing the two identically named summary tables verifies both calculation accuracy and file-ownership isolation.

> <strong>[Experiment 10-1: Delivering Two Datasets Independently.](../../../code/chapter10/10-1_execution_environment/README.md)</strong>
>
> Use the workbench runtime and agent loop to process two batches of orders, delivering a summary table, calculation script, and notes for each. Instruct the agent to count only paid orders using decimal arithmetic; an independent checker verifies outputs against each task's raw input and re-runs the generated script.
>
> Download both identically named summary tables and explain why their figures must differ. Inspect workspace volume mounts and cross-task read checks to identify which layer guarantees file ownership. Once verified, you can swap in your own order files while keeping the same workspace and verification structure.
>
> See the accompanying [Experiment Guide](../../../code/chapter10/10-1_execution_environment/README.md) for environment setup, run steps, and code entry points.

During verification, always keep "business calculation correctness" separate from "isolation boundary enforcement." Computing two accurate revenue totals does not prove that Task A cannot read Task B's folder. Conversely, when a script fails with "file not found," inspect mount paths and directory permissions layer by layer to pinpoint the cause.

### 10.2.2 Sandbox Interface and Lifecycle

With isolation boundaries defined, the system must manage each sandbox cleanly from creation through teardown. When a user submits a web-page task, the runtime mounts the workspace volume, starts the container, and waits for dependencies such as the browser to become ready before letting the agent proceed. Once the task pauses or finishes, the compute container is torn down promptly to reclaim memory while the workspace volume preserves deliverables. This complete arc—creation, readiness, execution, stopping, and cleanup—is the sandbox <strong>lifecycle</strong>.

In code, the Harness interacts with execution backends through an abstract interface for environment preparation, file I/O, command execution, and teardown, decoupling the task loop from any single container or VM engine. Moving later from local Docker to cloud sandboxes therefore requires no rewrite of the upper control loop. Open-source sandbox infrastructure projects such as <strong>OpenSandbox</strong> similarly wrap lifecycle operations and in-sandbox actions behind a unified interface spanning diverse backend deployments.<sup>[7]</sup>

The pseudocode below outlines how a web-page task coordinates with the sandbox runtime, where `run_and_checkpoint` advances execution while saving progress along the way (recovery logic is detailed in Section 10.3):

```python
workspace = storage.open(task.id)       # Create or reopen this task's files
sandbox = runtime.prepare(image, workspace, limits)
try:
    run_and_checkpoint(task, sandbox)   # Advance task and persist progress along the way
finally:
    runtime.stop(sandbox)               # Release compute resources while preserving files
```

Notice how cleanly three configuration concerns separate here: `image` is a prebuilt software image bundling the OS, browser, and tools; `workspace` binds to one specific task to hold inputs and deliverables; `limits` declares CPU, memory, timeout, and network caps for that task. Multiple tasks can share a single base image while mounting isolated workspace volumes under tailored resource quotas.

Interface contracts must also define clear completion semantics for every lifecycle transition. "Ready" means tool processes and the browser inside the container have passed health checks and can serve requests—not merely that the container process has started. "Stopped" should specify which ephemeral processes were terminated and which volume files remain safely preserved.

Cleanup policies should likewise distinguish ephemeral runtime caches from user deliverables. Temporary browser caches can be purged as soon as a container exits, whereas undownloaded web-page deliverables must remain in durable storage according to a retention policy. When compute containers are reclaimed and how long deliverables are retained are two separate lifecycle decisions.

### 10.2.3 Retaining vs. Rebuilding Environments

While a web-page task runs, its sandbox is not busy every second: after each tool call finishes, the system waits for the remote model to decide the next step, leaving the browser idle while still holding memory. Keeping the container alive eliminates restart latency on the next step; stopping it immediately frees RAM for other tasks, but requires restarting the container, relaunching the browser, and reloading the page upon resume. The core trade-off compares idle holding cost against cold-restart cost.

Before stopping a container during wait gaps, identify exactly which runtime state survives a restart. A Docker workspace volume outlives its container and preserves written web files reliably, yet it does not automatically save uncommitted in-memory state inside the browser process.<sup>[5]</sup> Without explicit form persistence or session restoration:

```text
Before stop:   index.html is saved, and "Lin Qing" is typed into the form
After restart: the web page file remains, but the form opens empty
```

If the next step simply reloads `index.html` for static inspection, preserving the volume is sufficient. If the next step depends on transient form values just entered in memory, that state must either be persisted beforehand or replayed after restart. <strong>Whether the runtime state needed for the next step can be reconstructed reliably</strong> determines whether an environment may safely be released during idle intervals.

When choosing a keep-alive policy, work backward from the next action: which disk files and in-memory UI states does it depend on, and how cheaply can they be restored from durable storage? Only after confirming reliable reconstruction should you weigh memory holding cost against cold-start latency and task deadlines. If a model call takes only a few seconds while cold-starting a browser takes more than ten seconds, tearing down and rebuilding containers constantly will lengthen overall delivery times substantially.

Accordingly, the Agent Workbench keeps a container alive while its task is actively running and tears it down only when the task pauses or finishes, allowing multi-turn browser interactions to retain live page state smoothly. Adapting this design to offline report generation—where every intermediate artifact already sits on disk—makes releasing containers much easier. Adapting it to multi-step online form workflows, by contrast, requires an explicit plan to restore transient page state. Environment reclamation always hinges on downstream state dependencies rather than merely whether a command happens to be running at a given millisecond.

## 10.3 Durable Execution and Crash Recovery

If the controller process restarts unexpectedly, web files inside the workspace volume survive intact, yet the newly started process does not know whether those files already passed form validation or whether the last tool call ever finished. Enabling true resume-from-checkpoint capability requires persisting task state, confirmed tool results, and operation logs alongside workspace files.

### 10.3.1 Task State and Submission Identity

From submission to completion, a task moves through queuing, running, pausing, and terminal phases. Defining the exact set of legal states and permitted transitions between them creates a <strong>task state machine</strong>. It restricts which control commands the backend accepts in each state and ensures the frontend reports true backend progress accurately.

Take "Pause Task" as an example: when a user clicks Pause, a sandbox tool may currently be mid-write, so the system must never declare the task paused the instant the request arrives. Instead, the workbench transitions the task to "Pausing," waits for the active atomic step to return, saves its result durably, releases the sandbox container, and only then enters "Paused." A normal pause-and-resume cycle flows as follows:

```text
Running → Pausing → Paused → Queued → Running
          draining           waiting for slot
```

This underscores an essential systems rule: <strong>accepting a control request is not the same as completing the action.</strong> While the UI displays "Pausing," the backend is still draining the current step. If an operation outcome cannot be confirmed while draining, the task should transition into a review-required state rather than blindly permitting resume. Similarly, requesting cancellation cannot recall an external API call already dispatched over the network; the UI must communicate these intermediate states and limits honestly.

Beyond runtime states, task creation requires a stable submission identity. Suppose the server writes a new web-page task to disk, but the network drops while returning the task ID to the browser. When the frontend times out and retries, treating the retry as a fresh request spawns duplicate tasks that burn double the compute and API budget. The standard engineering solution is a client-generated request key (`request_key`) sent identically across retries, allowing the server to recognize and return the existing task. Deduplicating solely by matching prompt text is unreliable, since users legitimately want to generate a brand-new web page using the exact same prompt later.<sup>[8]</sup>

When validating `request_key`, identical key plus identical specification returns the original task, whereas reusing a key with altered requirements must be rejected explicitly:

```text
Request key submit-01, Spec A → Create task web-01
Request key submit-01, Spec A → Return task web-01
Request key submit-01, Spec B → Reject: payload conflict
```

Keep three identifier levels distinct: a request key prevents duplicate task creation, a task ID tracks the job end to end, and each individual tool invocation within a task needs its own unique operation ID. Even if a task is created exactly once, sending an email or writing data midway through could still be duplicated by retries, so crash recovery must operate down to the individual operation level.

### 10.3.2 Checkpoints and Result Reuse

Imagine the agent has finished writing the web page and is about to open the browser for form checks when the host controller crashes. If the restarted process sees only the original user request, it will invoke the model all over again and rewrite the entire page from scratch. Avoiding wasted work and resuming cleanly requires saving recovery state at key execution boundaries.

A <strong>checkpoint</strong> here is a persisted snapshot of runtime state saved at a task execution boundary for resuming after failure (distinct from the training checkpoints in Chapters 8 and 9 that store model weights and optimizer states).<sup>[9]</sup> For a web-page task, recording only "page generated" is far too coarse; a checkpoint must also reference deliverable file paths, conversation history, confirmed tool return values, and consumed call budgets.

Workspace files and the state database together form the complete recovery record: the volume stores actual code and artifacts, while the database stores task metadata, message sequences, and operation logs. For instance, if a file write's result has already been committed to the state store, yet the controller crashes before appending that result into the model conversation, recovery simply pulls the stored result back into context so the model proceeds straight to page checking without rewriting the file.

The JSON snippet below illustrates key recovery fields saved after writing a web page:

```json
{
  "task_id": "web-01",
  "next_step": "check_page",
  "completed_operation": "write-index-01",
  "output": "output/index.html",
  "model_calls_used": 3
}
```

Reading this record, the recovery routine locates `output/index.html`, reuses existing context and tool output, and steps directly into `check_page`. Crucially, `model_calls_used: 3` persists alongside the task so restarts can never stealthily reset call budgets. During recovery validation, the runtime should also verify that `output/index.html` actually exists on disk and is intact rather than trusting a completion flag blindly.

In the open-source ecosystem, <strong>LangGraph</strong> structures agent workflows as stateful execution graphs—where nodes run actions and edges govern transitions—automatically persisting checkpoints at node boundaries while maintaining a separate cross-session store for long-term knowledge across future tasks.<sup>[9]</sup> This reflects two distinct kinds of state: "the web page is written and awaiting form verification" is a per-task runtime checkpoint, whereas "the user prefers minimalist layouts" is cross-session long-term memory as examined in Chapter 5. Long-term memory can guide future jobs, but it never substitutes for the crash-recovery state of an active task.

Writing runtime state to non-volatile storage that survives process exit is called <strong>persistence</strong>. Upon recovery, verify that persisted state still matches current inputs and file versions: if a user manually edits `index.html` while a task is paused, an earlier "check passed" record no longer applies to the modified file. Binding version digests to task specs, runtime configs, and workspace files lets recovery determine accurately which cached outcomes remain reusable and which steps must re-run.

### 10.3.3 Event Replay and Unconfirmed Operations

Alongside saving latest-state snapshots directly, another classic durable-execution paradigm logs every control-flow-determining event sequentially to disk and reconstructs workflow state on recovery by walking through that history from the start—a mechanism called <strong>event replay</strong>. When the event log records that "generate web page" completed with a saved return value, replay injects that stored return value directly, skipping the model call and advancing straight to the next check.

The durable workflow engine <strong>Temporal</strong> exemplifies this paradigm by strictly separating deterministic orchestration (Workflow) from side-effecting external actions (Activity). Upon crash recovery, the Workflow replays its event history to rebuild in-memory execution state; any Activity already confirmed complete in the log immediately returns its recorded output without re-executing.<sup>[10]</sup> Because LLM sampling, wall clocks, and external API calls are non-deterministic, every such call must live inside a managed Activity whose output is persisted—never re-evaluated directly inside deterministic replay code.

Yet between "an external side effect actually takes place" and "its result is committed to the state store," an unavoidable vulnerability window exists. Suppose a tool command appends a line to a file, and the controller crashes just before writing the result into the state store. After restart, the database holds only an "operation started" entry: blindly re-running appends a duplicate line, whereas blindly skipping assumes completion without proof.

Flipping the order—recording "completed" in the state store before executing the file append—does not close the gap either; it merely trades duplicate execution risk for missed execution risk:

```text
Operate first: append line → crash → result not yet saved
               re-running on recovery risks duplicate writes

Mark first:    save "completed" → crash → line not yet appended
               skipping on recovery risks lost writes
```

Whenever an external tool action and a local database commit cannot share a single atomic transaction, no ordering eliminates this fault window completely. When designing recovery for any tool, always trace the four-step timeline—"register operation ID → dispatch external call → receive response → persist result"—then hypothesize a crash between every adjacent pair of steps to verify whether persisted records suffice for a safe decision.

Figure 10-5 contrasts crash recovery before and after persisting a web-page write result. Interruption A occurs before persistence: the disk file may already have changed even though the state store lacks confirmation, requiring careful verification. Interruption B occurs after persistence: recovery simply restores the saved result into conversation context and resumes cleanly. Systems must always anchor recovery decisions in persisted objective records rather than guessing from the last message flashed on screen.

![Crash interruptions before and after persisting a tool result and their respective recovery paths](../../assets/chapter10/zh/10-5_%E4%B8%AD%E6%96%AD%E4%BD%8D%E7%BD%AE%E4%B8%8E%E6%81%A2%E5%A4%8D-a24cb05f.png)

<em>Figure 10-5 Crash timing and recovery evidence. The top timeline shows a single tool operation; the bottom branches show recovery decisions after two different crash points rather than two consecutive crashes.</em>

In that gray zone of "possibly executed but unconfirmed," <strong>idempotency</strong>—revisited earlier across file saves, message delivery, and return submissions—becomes decisive. Idempotency asks whether executing the exact same operation multiple times yields the same resulting state as executing it exactly once. Absent concurrent writers, overwriting a file with its full content is naturally idempotent: repeating the write yields the identical file. Appending a line is not idempotent: every retry adds another line. Because Temporal Activities may be retried automatically when reporting a result fails, Temporal's documentation explicitly recommends making external operations idempotent.<sup>[10]</sup>

For inherently non-idempotent operations that create new external objects—such as creating an order or sending a notification—rely on receiver-side idempotency keys: the caller generates one stable operation ID and sends it unchanged across retries, while the receiver records that key and applies the business write inside a single database transaction, returning the original result whenever the same key arrives with matching parameters. Crucially, deduplication must be enforced by the remote receiver—recording keys locally alone cannot prevent remote duplicates—and the receiver's key retention window must outlast the caller's maximum retry horizon.<sup>[8]</sup>

If a tool is neither naturally idempotent nor equipped with idempotency keys, check next whether it supports querying outcome status by operation ID: if the remote side confirms completion, backfill the result and continue. Only when the remote side explicitly confirms that the operation never ran and will not take effect late is re-sending safe (a generic "not found yet" is not sufficient proof). When an operation can neither be retried safely nor verified remotely, the safest course is to freeze execution and escalate to human review.

The Agent Workbench maintains an independent state entry for every tool invocation—distinguishing "not started," "dispatched but unconfirmed," and "result persisted"—and conservatively pauses for review whenever recovery encounters an unconfirmed operation. The pseudocode below summarizes this core recovery logic (omitting database transactions and error handling):

```python
def recover_step(operation):
    if operation.has_saved_result():
        # Result for this operation is already saved; restore into context without re-running
        return reuse(operation.result)
    if operation.has_started():
        # Dispatched but unconfirmed; verify effects before assuming it never ran
        return wait_for_review()
    return execute(operation)
```

Only after a specific tool provides an idempotent interface or reliable remote status query should `wait_for_review()` be upgraded to controlled automatic retry. Experiment 10-2 returns to the revenue-summary task—where exact figures make verification unambiguous—letting you inject crashes right before and right after result persistence to compare both recovery paths firsthand.

> <strong>[Experiment 10-2: Resuming In-Progress Work After a Crash.](../../../code/chapter10/10-2_durable_execution/README.md)</strong>
>
> Have the agent write a summary script from order data. Right after the first tool operation that creates a deliverable file finishes, terminate the worker process and reopen the same task state and workspace. First crash after the result has been saved, watching how the saved return value flows back into context so the report finishes smoothly.
>
> Next, move the crash point ahead of result persistence. Compare deliverables on disk, recovery states, and call counts to determine when the system can resume directly and when review is mandatory. Both runs use the real model and workbench components, with crash timing controlled by the harness.
>
> See the accompanying [Experiment Guide](../../../code/chapter10/10-2_durable_execution/README.md) for run instructions, crash injection points, and recovery code.

## 10.4 Task Scheduling and Resource Usage

When multiple tasks arrive together, a task may wait in a local queue before receiving a sandbox container, or hold a container already while waiting for remote model API capacity. A scheduler's job is to distinguish these two forms of waiting and manage local execution resources alongside model call capacity.

### 10.4.1 Queues and Execution Slots

Suppose the local workbench allows at most two tasks to run simultaneously, and a user submits three tasks back to back; the third must wait in a queue. Each concurrent runtime berth permitted by the system is called an <strong>execution slot</strong>. One execution slot spans environment preparation, model wait times, tool execution, and delivery checks alike, so an execution slot is not equivalent to a continuously saturated CPU core.

Whenever the scheduler sees a free execution slot, it pops the next ready task from the queue and starts it. A paused task returns its slot only after its active step finishes draining and its container stops; resuming places it back in the queue. The pseudocode below wraps slot checking, task claiming, and worker registration inside a process lock (omitting deadline and capability matching):

```python
def schedule():
    with scheduler_lock:
        # Reclaim a slot only after its worker has fully exited
        release_finished_workers()
        while has_free_slot():
            task = next_ready_task()
            if task is None:
                break
            # Claim and register atomically; launch work asynchronously in background
            start_and_register_worker(task)
```

The process lock serializes shared-state access across threads within the scheduler process so two concurrent triggers cannot grab the same last slot. `start_and_register_worker` marks the task running and registers a background worker (rolling back the slot and recording an error if launch fails). Keep lock granularity tight: hold the lock only for the brief metadata update and thread spawn—never while waiting for model inference or tool execution—or the entire machine degrades to single-task serial execution.

Once a system scales out to multiple machines pulling from a shared queue, in-process locks no longer work; workers must coordinate task ownership through distributed locks or leases backed by shared storage. Network partitions make this harder still: if Machine A briefly loses connectivity and Machine B takes over the task, Machine A may reconnect unaware and keep writing to files, causing dual-writer corruption. Multi-machine takeover therefore pairs reassignment with mechanisms like monotonically increasing fencing tokens so stale workers are rejected from committing writes.

Beyond capping active concurrency, bound the waiting queue length itself. Rejecting new submissions once the queue fills—forcing upstream callers to slow down—is a flow-control mechanism known as <strong>backpressure</strong>. Capping concurrency while allowing queues to grow without bound still lets wait times and storage usage spiral out of control.

Keep in mind that adding execution slots shortens local queue wait times at the expense of spinning up more concurrent containers and increasing host memory pressure. If local RAM is tight or upstream model APIs are already rate-limited, blindly raising concurrency makes every task slower. Whenever evaluating concurrency settings, log each task's start time, finish time, and host resource levels side by side.

Experiment 10-3 submits three real tasks—two revenue summaries and a bug-fix job—to compare queuing, model waiting, and end-to-end delivery under one versus two execution slots.

> <strong>[Experiment 10-3: Sharing Execution Slots Across Real Tasks.](../../../code/chapter10/10-3_task_scheduling/README.md)</strong>
>
> Submit weekday revenue summary, booking-app bug fix, and weekend revenue summary back to back. Run the identical batch with one execution slot and with two execution slots, keeping inputs, submission order, model, request cap, and verification criteria unchanged.
>
> Verify all three deliverables first, then compare queuing, model-request, tool-execution, and submission-to-delivery durations. If adding a slot does not speed up completion, trace the timeline to see where waiting occurred. If it finishes faster, confirm whether verification outcomes or call consumption changed as well.
>
> See the accompanying [Experiment Guide](../../../code/chapter10/10-3_task_scheduling/README.md) for run instructions, timing breakdowns, and scheduler code.

These three experimental tasks exercise the workbench's full scheduling and delivery pipeline and can be inspected directly in the UI afterward. Run the two configurations sequentially rather than overlapping them so they do not compete for local resources or API quotas. Also remember that a small three-task comparison exposes bottleneck mechanics cleanly, yet cannot by itself predict steady-state throughput at production scale.

### 10.4.2 Model Request Queuing and Retries

Even after a task secures an execution slot and boots its container, it can still stall waiting on the remote model API. Figure 10-6 illustrates a common bottleneck: the local host offers two execution slots, while the remote model service permits only one concurrent request. Tasks A and B boot their containers in parallel, after which Task B must wait for Task A's model call to return. Meanwhile, Task C waits in the local queue until Task A finishes delivery and frees its slot.

![Two distinct waiting queues formed by task execution slots and model request concurrency limits](../../assets/chapter10/zh/10-6_%E4%BB%BB%E5%8A%A1%E4%B8%8E%E6%A8%A1%E5%9E%8B%E7%AD%89%E5%BE%85-7be7075c.png)

<em>Figure 10-6 Waiting across execution slots and model requests. Horizontal bars share a common time axis with schematic widths rather than measured durations; each task shows a single model-and-tool cycle, and the delivery segment includes worker exit and slot release.</em>

The diagram makes one lesson unmistakable: spinning up extra local containers cannot shorten Task B's wait because the bottleneck sits at model API capacity rather than local sandboxes. Systems should therefore maintain dedicated concurrency limits and queues for model calls while respecting provider quotas for requests per minute (RPM) and tokens per minute (TPM).

When a model request hangs, callers must enforce explicit timeouts instead of waiting indefinitely. Disconnecting after a timeout, however, ends only local waiting—it does not guarantee that remote inference stopped. Retrying model requests blindly can double billing, and retrying external tool calls blindly risks duplicate writes, so always verify operation safety before retrying.

For transient failures where retries are safe (such as rate limits or brief network blips), standard practice applies exponential <strong>backoff</strong> with random jitter: lengthening the delay exponentially after each failure while adding small random offsets so synchronized tasks do not stampede the backend all at once. Always cap both maximum retry attempts and total wait time,<sup>[11]</sup> and trim each request timeout to fit within the task's remaining deadline—if only 10 seconds remain before deadline, never set a 100-second timeout on the next call. Section 10.6 folds remaining time and attempt counts into unified budget control.

### 10.4.3 Task-Aware Scheduling

Another core scheduling challenge is priority ordering: when several tasks wait in queue, which runs next? Simple first-in, first-out (FIFO) lets a single massive task block a line of quick jobs behind it; conversely, always letting short jobs jump ahead can starve long tasks indefinitely. The right policy depends on whether a platform optimizes average wait time, tail latency, or cross-user fairness.

Agent workloads add another layer of complexity: writing a web page, inspecting it, and fixing defects belong to one business task, yet issue a dozen separate model requests over time. If an underlying inference server treats every API request as an isolated stranger, it has no visibility into how much compute that task has already consumed or how many downstream steps are waiting on its next output. Task-aware scheduling brings that task-level context into scheduling decisions.

Two complementary optimization approaches have emerged. The first exposes dependencies across calls explicitly: <strong>Parrot</strong> introduces semantic variables to label inputs and outputs of model requests, linking multiple calls from the same agent application into a directed dataflow graph.<sup>[12]</sup> Knowing that a generated page feeds directly into a downstream review call allows the serving engine to prioritize requests and reuse caches intelligently.

The second accumulates task-level scheduling signals dynamically at runtime. Many agent paths cannot be predicted up front (for instance, extra revision turns trigger only if form checks fail). For such dynamic workflows, <strong>Autellix</strong> tags each request with its parent task ID and tracks cumulative service time already consumed by that task. Along serial execution paths, subsequent requests inherit the task's accumulated model execution time so the scheduler favors tasks with lower cumulative compute,<sup>[13]</sup> preventing a job that has already consumed 20 seconds from perpetually starving newly arrived tasks (parallel sub-branches additionally account for critical-path duration).

Once scheduled, inference engines also trim compute latency internally. <strong>SGLang</strong> introduces RadixAttention to reuse KV caches across shared prompt prefixes in multi-turn conversations and branching calls,<sup>[14]</sup> while <strong>DistServe</strong> disaggregates compute-bound input prefill from memory-bandwidth-bound token decoding onto separate compute nodes to eliminate interference between the two phases.<sup>[15]</sup> These optimizations live inside the model serving engine, at a different architectural layer from the workbench's container and queue management.

When an application calls models over external APIs, developer-controlled levers focus on request concurrency, timeout and retry policies, and keeping prompt prefixes stable—whereas GPU scheduling and KV-cache reuse rest with the serving provider. Knowing where that boundary sits ensures you pick the right lever when diagnosing slowness. Seeing clearly which layer caused a delay requires the observability mechanisms covered next.

## 10.5 Observability and Delivery Evaluation

Once the workbench is running smoothly, objective data must answer three engineering questions: does the delivered web page truly work as specified? Which stage is slowing down a sluggish task? Did adding an execution slot genuinely speed up the platform overall? Only by pairing <strong>final deliverable outcomes with internal runtime traces</strong>—diagnosing per-task waits and errors first, then comparing batch delivery rates and costs—can optimization rest on solid evidence.

### 10.5.1 Pinpointing Bottlenecks from Where Time Goes

<strong>Observability</strong> is the ability to infer a system's internal state from structured signals emitted during execution. Watching the "Agent Computer" desktop by eye rarely reveals whether a pause comes from container startup, model latency, or a slow script. Stitching together timestamps, return statuses, and errors across every stage under one task ID makes post-run diagnosis exact.

Consider an actual timing breakdown from Experiment 10-3. Under the two-slot configuration, the weekend revenue summary took roughly 97.2 s from submission to delivery, distributed by operation category as follows:

```text
Waiting for execution slot    34.8 s
Preparing workspace           2.7 s
Model requests                54.1 s
Tool operations               3.6 s
Delivery check & packaging    1.4 s
```

Model requests and tool operations interleaved throughout execution; the table aggregates durations by category (omitting negligible internal scheduling overhead). Looking only at the 97.2 s total offers no clear tuning target, whereas expanding the breakdown makes the bottleneck plain: queue wait (34.8 s) and model calls (54.1 s) account for almost the entire duration. In the single-slot run, the exact same task spent roughly 121.8 s waiting in queue, confirming directly that adding a second slot cut local queuing sharply. Of course, model generation turns vary across runs, so the entire end-to-end difference should not be attributed solely to concurrency.

Stage breakdowns turn tuning into targeted action: if local queue wait dominates while host RAM and model quotas have headroom, add execution slots. If tasks hold containers already yet stall on API rate limits, adding containers only queues more jobs against the same bottleneck. If raising concurrency lengthens individual browser actions noticeably, CPU or memory contention has set in on the host, calling for lower concurrency or more hardware. After every configuration tweak, re-check per-stage timings to verify that waiting genuinely disappeared rather than shifting from local queues to model APIs.

Linking all stage operations of a single task chronologically and hierarchically produces a <strong>trace</strong>. Each timed unit recording a single model call or tool run is a <strong>span</strong>, capturing start time, duration, and outcome. Together with detailed error logs and aggregated batch metrics, traces form the three pillars of modern observability, with <strong>OpenTelemetry</strong> providing the open industry standard for collecting, correlating, and exporting all three signals.<sup>[16]</sup>

The pseudocode below wraps a tool call in a span, recording failure status on exceptions before re-raising so instrumentation never swallows the underlying error:

```python
span = observations.begin(task.id, phase="tool")
try:
    result = execute_tool(request)
except Exception:
    # Record where failure occurred while letting upper layers handle the exception
    observations.end(span, outcome="error")
    raise
else:
    observations.end(span, outcome="ok")
```

When reading traces, pay close attention to nested versus sequential spans: if a parent "delivery check" span takes 3 s and encloses a 2 s child "browser load" span, total elapsed time is 3 s—not 5 s. Operations missing end timestamps due to crashes should be recorded explicitly as unknown duration rather than filled in with zeros. Propagate trace IDs across service boundaries to keep end-to-end chains intact, and scrub API keys and sensitive user data before logging so telemetry never becomes a data leak.

### 10.5.2 Verifying Deliverables Against Task Requirements

An all-green runtime trace does not prove that a delivered web page works. Imagine the "Weekend Screening Room" page loads cleanly, yet clicking Submit with an empty email field still displays "Registration Successful." Checking file existence and HTTP 200 misses that defect completely. Executable functional checks must be derived straight from task requirements: submitting with an empty email must block submission, prompt for an email, and display no success banner.

Structuring the test action, observed outcome, and expected behavior yields crisp, actionable revision feedback:

```json
{
  "action": "Leave email blank and click Register",
  "actual_result": "Displayed registration success",
  "expected_behavior": "Prompt for missing email and show no success message"
}
```

Passing this structured report back to the agent alongside the current page lets it fix the bug and re-run the exact same check to confirm resolution. Even then, one negative test alone is insufficient—a broken submit button that rejects every click would pass it too. Always pair negative checks with a positive happy-path check: entering a valid name and email, picking the second screening session, and submitting must display confirmation naming the second session accurately.

Any deliverable verification suite can follow this three-part template: one canonical happy path, one invalid-input rejection path, and one data-consistency invariant. Applied to CSV order summaries, that means checking valid paid-order totals, verifying unpaid or malformed entries are excluded, and reconciling grand totals against raw line items. Lock every acceptance criterion before the model starts generating, and keep it fixed through revisions so thresholds never drift silently downward to accommodate weak outputs.

Equally critical, bind every verification verdict strictly to the exact file version packaged for delivery. If the agent edits HTML after passing checks, the earlier "pass" immediately goes stale. Compute a content hash digest during verification and compare it again before final packaging; any byte-level change triggers mandatory re-verification. Subjective qualities like visual polish or tone remain separate human-review items, displayed distinctly from automated pass/fail checks in the UI.

### 10.5.3 Comparing Effective Delivery Against Runtime Cost

Before comparing two system configurations side by side, turn vague "good performance" into a measurable target—for example, passing all functional checks and packaging deliverables within 10 minutes of submission at a specified long-term reliability target. Quantified service-quality commitments like this are called <strong>Service Level Objectives (SLOs)</strong>, measured against actual on-time pass rates.<sup>[17]</sup>

In controlled experiments, fix input tasks, submission order, model, and call budgets identically; always measure total elapsed time starting from submission, and count every failed or retried attempt in the totals. Reporting latency solely on final successful retries dramatically understates real wait times and resource spend. The pseudocode below formalizes strict on-time qualified delivery rate:

```python
on_time = 0
for task in submitted_tasks:
    # Verification pass, completed workflow, and deadline must all hold simultaneously
    if task.status == "completed" and task.delivery_check.passed:
        elapsed = task.completed_at - task.submitted_at
        if elapsed <= target_seconds:
            on_time += 1

# Failed and unfinished tasks remain in the denominator; never cherry-pick passes
on_time_rate = on_time / len(submitted_tasks) if submitted_tasks else None
```

Table 10-1 summarizes measurements from Experiment 10-3 across one and two execution slots. Both batches submitted "weekday revenue summary → booking-app fix → weekend revenue summary" in identical order, capped at 12 model calls per task and a 600 s deadline from submission. Revenue tasks independently verified grouped totals and re-ran generated scripts, while the booking-app fix ran seven public unit tests.

<em>Table 10-1 Actual delivery metrics for the same task batch under two concurrency settings.</em>

| Metric | One Execution Slot | Two Execution Slots |
| --- | ---: | ---: |
| Submitted tasks | 3 | 3 |
| Completed workflow and passed checks on time | 2 | 3 |
| Stopped after exhausting request budget | 1 | 0 |
| Mean delivery time of completed qualified tasks | 98.8 s | 62.3 s |
| Known total token usage across all tasks | 129,101 | 74,893 |
| Requests with unknown token usage | 0 | 0 |

The two batches achieved on-time qualified rates of 2/3 and 3/3 respectively. Even though two slots yielded both a higher pass rate and fewer total tokens in this run, resist claiming that "higher concurrency saves tokens." Model exploration trajectories vary stochastically between runs, so individual traces must be inspected to separate scheduling effects from model-path variation.

Pay special attention to denominators when reading "mean delivery time": 98.8 s averages 2 completed tasks in the one-slot run, whereas 62.3 s averages 3 tasks in the two-slot run. Because the two sets differ, dividing 98.8 by 62.3 to claim an overall speedup is invalid. Combined with the timing breakdown in Section 10.5.1, what we can state firmly is that local queuing for the weekend revenue task dropped from roughly 121.8 s to 34.8 s—without overclaiming that concurrency alone explains the pass-rate or token differences.

At larger service scales, simple averages also hide severe tail stragglers; pair them with the <strong>95th percentile (p95)</strong> of completion time (the threshold below which 95% of sorted samples fall). And whenever reporting latency over completed tasks only, always list unfinished and failed task counts alongside it—never omit failures from the report.<sup>[17]</sup> With just three tasks per batch in Table 10-1, inspecting each task individually is far more informative than estimating percentiles.

For cost accounting, because input tokens, output tokens, and cached tokens carry different unit prices, raw token counts do not map directly to dollar spend. Once actual billing numbers are available, a far more meaningful business metric is "total spend across all submitted tasks ÷ on-time qualified tasks delivered," amortizing wasted spend from failures and budget stops onto useful output (undefined when zero tasks pass). Track local container compute and persistent file storage costs separately as well.

For continuous task-processing platforms, monitor <strong>on-time qualified throughput</strong>—qualified tasks delivered within deadline per unit window (tasks per minute)—echoing the "goodput" metric used in LLM serving research to measure effective throughput within latency SLAs.<sup>[15]</sup> Raising concurrency truly boosts platform capacity only when on-time qualified output per minute increases (always noting in-flight tasks still open when the measurement window closes).

### 10.5.4 Turning Failure Locations into Engineering Fixes

The single-slot weekend revenue task in Table 10-1 that stopped upon exhausting its request budget makes an illuminating diagnostic case. Inspecting its logs reveals that before hitting the 12-call cap, the agent had already written the summary files and passed an independent revenue check—yet the outer loop insisted on one more model call to produce a final wrap-up reply, hitting the budget ceiling and aborting delivery (even though valid files remained on disk).

This single incident contains three separate facts: the deliverable files passed verification, the control loop failed to close cleanly, and the platform therefore did not count the job as a qualified delivery. Lumping all three into a vague "task failed" label easily misleads developers into blaming model capability and swapping models unnecessarily.

Following the evidence step by step leads to the real fix: verify first that no files changed after passing checks, then ask why the termination condition requires an extra wrap-up model turn. Once core requirements pass and file hashes remain unchanged, the control loop can be improved to confirm delivery directly, decoupling optional prose summaries from core delivery status. Naturally, that change must be implemented and tested properly—never retroactively rewrite past failures as passes merely because valid files happened to sit on disk.

Validating this termination fix calls for at least three boundary tests: first, inject a model API failure right after file checks pass to confirm valid deliverables still package and deliver cleanly; second, intentionally fail a file check to confirm invalid artifacts are never waved through just to wrap up; third, modify a file after checks pass to confirm the stale verdict invalidates and triggers re-verification. Boundary tests like these exercise "when delivery is allowed" far more thoroughly than re-running a smooth happy path.

The same diagnostic discipline applies across all runtime faults: broken form validation points to frontend code and verification feedback; persistent queuing points to execution slots and contention; duplicate file generation after restart points to missing persistence or broken recovery reuse. <strong>Identify which objective requirement failed first, then isolate the exact component responsible</strong>—that is how observability turns into targeted engineering work. After every fix, re-run both the failing reproducer to confirm resolution and the healthy regression suite to confirm zero side effects.

Whenever upgrading models, swapping tools, or revising the UI, also verify that the workbench still honors its core infrastructure contracts. Table 10-2 collects five infrastructure regression checks spanning this chapter's experiments; paired with task-specific quality checks, they form a complete pre-release checklist.

<em>Table 10-2 Acceptance checks for core Agent Workbench runtime contracts.</em>

| Verification Scenario | Expected Observable Outcome |
| --- | --- |
| Resubmit with identical request key and specification | Returns the original task without creating a duplicate |
| Crash right after saving a tool result | Reuses the saved result and continues subsequent steps |
| Crash after dispatching an operation, before saving its result | Enters review-required state instead of blindly retrying |
| Submit more tasks than available execution slots | Excess tasks queue and start only after exiting workers free slots |
| Restart service after budget exhaustion | Used attempts and deadline stay unchanged; saved files remain downloadable |

The final row of Table 10-2 surfaces a practical handoff gap: when a task halts because its budget ran out, users can download the unfinished draft files, yet have no clear way to tell whether those files render properly, which checks already ran, or what a human needs to inspect next. The integrated design in Section 10.6 fills that handoff gap cleanly.

## 10.6 Integrated Design: Generating a Handoff Note for Stopped Tasks

Web code already sits on disk, yet the task stopped early upon hitting its request budget. Although draft files remain in the download archive, whoever picks up the work faces immediate questions: does the page render? Was the registration form tested? What remains unfinished? A bare "Execution Failed" banner offers almost nothing useful for human handoff.

The Agent Workbench already includes persistent budget enforcement and draft packaging on stop. This section first uses Experiment 10-4 to examine how budget interception and draft retention work in practice, then guides you through designing and implementing a <strong>stopped-task handoff note</strong> that pulls together stop reason, preserved file inventory, hash-matched verification status, and prioritized human next steps—displayed directly in the workbench UI and bundled inside the download archive. Crucially, the runtime generates this note deterministically from persisted state alone, making zero additional model calls and never resetting task budgets.

### 10.6.1 Persisting Budgets with the Task

Strict budget control begins with an unambiguous definition of "one attempt": every outgoing model call—including retries after errors—consumes one unit of budget. Budget state belongs to the task itself and must persist to disk rather than living solely in controller memory. The JSON below illustrates core persisted budget fields:

```json
{
  "task_id": "web-01",
  "max_attempts": 6,
  "attempts_used": 2,
  "deadline_at": "2026-11-15T10:05:00+08:00"
}
```

This configuration caps the task at 6 model requests; with 2 already spent, even a full service restart leaves strictly 4 remaining. Likewise, once the absolute deadline `deadline_at` is set, it never shifts—queuing delays, manual pauses, or server downtime do not extend it (an absolute deadline bounds latest wall-clock stop time; if an application also wants to cap cumulative active runtime, maintain a separate active-time accumulator).

Concurrent budget deductions must also guard against race-induced overspending: if only 1 attempt remains and two concurrent workers both read "1 left" before sending requests, actual usage exceeds the cap. Accordingly, <strong>remaining-budget checks and deductions must execute atomically inside one database transaction</strong>, using concurrency locks so at most one worker claims the last unit. Follow "deduct and persist before dispatching" as well, and do not auto-refund attempts whose outcomes remain unconfirmed after a crash—otherwise repeated crash-restart cycles could bypass cost ceilings.

Finally, once a deadline passes, the local controller can immediately block new requests and cancel local waits via request timeouts and container teardown, yet it cannot guarantee that an already-dispatched remote inference call halts instantaneously in the cloud. Keep unknown statuses and potential billing usage for such in-flight canceled requests recorded honestly in runtime logs.

### 10.6.2 Bridging Termination and Delivery

Stopping on budget exhaustion does not erase prior work: page files may already be complete, lacking only final automated checks. When triggering a budget stop, the platform must package existing workspace files reliably while stating plainly what finished, why execution stopped, and what checks remain—never passing unverified drafts off as approved deliverables.

Setting a tight request cap on the event web-page task lets you observe budget interception and draft packaging firsthand. Always distinguish exact stop causes when investigating: exhausting request quota, hitting a deadline, sustained external API errors, and passing normal verification each carry completely different operational meanings.

> <strong>[Experiment 10-4: Inspecting Budget Stops and Draft Preservation.](../../../code/chapter10/10-4_runtime_budget/README.md)</strong>
>
> Run the event web-page task under a tight task budget. The agent saves an initial draft first, then adds interactivity and checks. Observe exactly when the quota blocks new model requests and confirm that generated files remain preserved and downloadable.
>
> Reopen the task record, verify attempt counts and deadline, and attempt to resume. Once quota is exhausted, resuming must never grant fresh budget. If the task finishes within budget instead, interpret the outcome from actual delivery checks rather than assuming a partial draft must always result.
>
> See the accompanying [Experiment Guide](../../../code/chapter10/10-4_runtime_budget/README.md) for run instructions, budget code, and extension entry points.

### 10.6.3 Structuring Information Needed for Handoff

Organize the stopped-task handoff note around the four questions a human taking over cares about first: why did it stop, which files were saved, have those exact files been checked, and what should be inspected next? Every field must draw strictly from persisted facts: stop reason from the state machine and budget log, file list from the actual archived directory tree, and check status from the latest verification record whose file digest matches the current archive. If no check ever ran, state "Not checked"; if files changed after a check ran, state "Files changed; re-check required." Never infer functionality from filenames alone.

Structurally, split the feature into one pure data-assembly function feeding two presentation surfaces: the assembler takes task state, archive manifest, and verification record to build a consistent handoff payload, which is then rendered on the workbench task page and written as a note inside the downloaded zip archive. The pseudocode below shows this assembly logic without altering existing stop or recovery state machines:

```python
def handoff_note(task, artifact, check):
    # Only a verification bound to the exact current files reflects this draft's status
    if check is None:
        review = "Not checked"
    elif not matches_files(check, artifact):
        review = "Files changed; re-check required"
    else:
        review = describe_check(check)

    return {
        "stop_reason": task.stop_reason,
        "saved_files": artifact.files,
        "check_status": review,
        "handoff_actions": next_review_actions(task, review),
    }
```

Note that the baseline workbench packaging metadata does not yet store timestamps and file digests for every intermediate check. When building the extension, start by adding check timestamp, bound file digest, and pass/fail evidence to the persisted schema (reporting "Unconfirmed" honestly whenever evidence is missing). Generated handoff actions must likewise respect existing platform invariants: instruct the operator to inspect side effects first when unconfirmed operations exist, state clearly that exhausted-budget tasks cannot resume directly, and note explicitly when a workspace contains no files to hand off.

With the specification locked, hand requirements and acceptance tests to a coding agent in three clear steps: build the deterministic assembler first, wire it into the task detail UI second, and bundle it into the download archive third. During verification, refresh the page and download the archive repeatedly for the same stopped task, confirming zero additional model calls and unchanged budget counters. Then test all four edge cases: empty workspace with no files, saved files never checked, failed verification, and files modified manually after passing checks. Finally, restart the workbench service and reopen the task to confirm that the handoff note, raw files, and budget counts match identically. The exact same transparent handoff design transfers cleanly to code fixes, data analysis, and long-running research jobs.

## 10.7 Summary

Agent Infra supplies the foundational capabilities—model and tool access, isolated execution, durable state, resource scheduling, and observability—that keep agents reliable in production. Focusing on task runtime infrastructure through the browser-based "Agent Computer," this chapter unpacked five core engineering designs:

- <strong>Where does a task run?</strong> Derive paths, tools, network access, and resource limits from concrete task actions under least privilege, verifying both allow and deny cases to enforce workspace, sandbox, and quota boundaries together.
- <strong>How does a task recover after a crash?</strong> Walk through "register ID → dispatch call → receive response → persist result" to analyze every crash window. Reuse saved results directly, and handle unconfirmed operations carefully via idempotency, remote status queries, or human review.
- <strong>How do multiple tasks share resources?</strong> Use trace breakdowns to separate local queue waits, model rate-limit waits, and local tool contention before adjusting execution slots, request concurrency, or task-aware scheduling—then verify stage timings after every change.
- <strong>How do we measure whether execution is healthy?</strong> Derive happy-path, invalid-input, and data-consistency checks from requirements and bind verdicts to file hashes. Evaluate platform health across quality pass rates, deadline SLOs, and full costs, keeping failures and unknowns in the denominator.
- <strong>When and how should a task stop?</strong> Persist attempt caps and deadlines with the task, deduct budget atomically inside database transactions so restarts never reset spend, block new requests cleanly upon exhaustion, preserve drafts, and generate an evidence-backed handoff note.

These infrastructure principles extend far beyond web-page creation to bug fixing, data pipelines, and long-horizon research workflows. Scaling a local single-machine workbench into a shared multi-user, multi-node service builds directly on this foundation—adding multi-user authorization, distributed scheduling with fencing, and data retention governance, followed by full security and crash-recovery regression testing.

## Exercises

> <strong>Tip:</strong> Several exercises below have no single fixed answer; ground your reasoning in concrete task requirements.

1. After submitting a web-page task and closing the browser, why does work continue in the background? If the controller process versus the execution container exits unexpectedly, what does recovery depend on in each case?
2. In Experiment 10-1, both identically named summary tables compute the exact right totals—why is that still insufficient proof of task isolation? If the download API serves files by task ID alone, can separate containers stop another user from fetching someone else's deliverables?
3. A task waits 30 seconds for a model response. Compare the trade-offs of keeping the browser container running versus stopping and restarting it. What runtime information cannot be recovered from the workspace volume alone?
4. The server created a task, yet the client never received the response. What should a retry carrying the same `request_key` return? What should happen if the caller modifies the task specification while reusing that key?
5. A pause request arrives while a tool is actively writing a file. Sketch the state transitions from receiving the request until the task can resume, explaining why the UI must not display "Paused" immediately.
6. An append-write operation crashes either right before or right after its result is persisted; in both cases the file contains one line. Why do recovery decisions differ? What new crash hazard arises if you mark "completed" before appending? How do those decisions change if the operation is a full-file overwrite instead?
7. Three tasks hold execution slots, yet the model API allows only one concurrent request. Sketch the two layers of waiting across tasks and requests, and explain whether adding more containers helps.
8. Referring to Table 10-1, why is dividing the two mean delivery times an invalid speedup calculation? When a task passes file verification yet stops due to budget exhaustion, how should content verification and task delivery be reported separately? If you modify the loop to deliver immediately once checks pass, which conditions must still be verified?
9. Design both file-level and content-level checks for "summarize CSV and write a report." Give an example of a deliverable with every required file present yet wrong calculations, and show how your checks catch it.
10. Add the stopped-task handoff note to Experiment 10-4. How should the note change if files are edited after passing verification? How should it present an empty workspace or an unconfirmed operation? State which persisted records drive each branch, and verify that generating the note adds zero model calls and leaves the budget unchanged.

## References

[1] AMAZON WEB SERVICES. Amazon Bedrock AgentCore: Overview[EB/OL]. [2026-11-15]. [https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html).

[2] NOVNC CONTRIBUTORS. noVNC: VNC client web application[CP/OL]. [2026-11-14]. [https://github.com/novnc/noVNC](https://github.com/novnc/noVNC).

[3] MARTIN L, CEMAJ G, COHEN M. Scaling Managed Agents: Decoupling the brain from the hands[EB/OL]. (2026-04-08) [2026-11-14]. [https://www.anthropic.com/research/managed-agents](https://www.anthropic.com/research/managed-agents).

[4] TRIVEDY V. The Anatomy of an Agent Harness[EB/OL]. (2026-03-10) [2026-11-14]. [https://www.langchain.com/blog/the-anatomy-of-an-agent-harness](https://www.langchain.com/blog/the-anatomy-of-an-agent-harness).

[5] DOCKER. Docker Engine documentation[EB/OL]. [2026-12-02]. [https://docs.docker.com/engine/](https://docs.docker.com/engine/).

[6] AGACHE A, BROOKER M, FLORESCU A, et al. Firecracker: Lightweight Virtualization for Serverless Applications[C]//17th USENIX Symposium on Networked Systems Design and Implementation. 2020: 419-434.

[7] OPENSANDBOX CONTRIBUTORS. OpenSandbox[CP/OL]. [2026-11-14]. [https://github.com/opensandbox-group/OpenSandbox](https://github.com/opensandbox-group/OpenSandbox).

[8] FEATONBY M. Making retries safe with idempotent APIs[EB/OL]. [2026-11-15]. [https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

[9] LANGCHAIN. LangGraph documentation[EB/OL]. [2026-12-02]. [https://docs.langchain.com/oss/python/langgraph/overview](https://docs.langchain.com/oss/python/langgraph/overview).

[10] TEMPORAL TECHNOLOGIES. Temporal Platform documentation[EB/OL]. [2026-12-02]. [https://docs.temporal.io/](https://docs.temporal.io/).

[11] AMAZON WEB SERVICES. Timeouts, retries, and backoff with jitter[EB/OL]. (2019-12-05) [2026-11-15]. [https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

[12] LIN C, HAN Z, ZHANG C, et al. Parrot: Efficient Serving of LLM-based Applications with Semantic Variable[C]//18th USENIX Symposium on Operating Systems Design and Implementation. 2024: 929-945.

[13] LUO M, SHI X, CAI C, et al. Autellix: An Efficient Serving Engine for LLM Agents as General Programs[EB/OL]. (2025-02-19) [2026-11-14]. [https://arxiv.org/abs/2502.13965](https://arxiv.org/abs/2502.13965).

[14] ZHENG L, YIN L, XIE Z, et al. SGLang: Efficient Execution of Structured Language Model Programs[EB/OL]. (2024-06-06) [2026-11-14]. [https://arxiv.org/abs/2312.07104v2](https://arxiv.org/abs/2312.07104v2).

[15] ZHONG Y, LIU S, CHEN J, et al. DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving[C]//18th USENIX Symposium on Operating Systems Design and Implementation. 2024: 193-210.

[16] OPENTELEMETRY AUTHORS. Observability primer[EB/OL]. [2026-11-14]. [https://opentelemetry.io/docs/concepts/observability-primer/](https://opentelemetry.io/docs/concepts/observability-primer/).

[17] JONES C, WILKES J, MURPHY N, et al. Service Level Objectives[EB/OL]//Site Reliability Engineering. [2026-11-15]. [https://sre.google/sre-book/service-level-objectives/](https://sre.google/sre-book/service-level-objectives/).
