# Chapter 3 Understanding Context

Context is the complete input that a model can directly draw upon during a single call. Task requirements, retrieved reference materials, and prior interaction records can inform the model's reasoning only when they actually enter that call's input. From an engineering perspective, organizing context means delivering precisely the information needed for the current task to the model.

In the previous two chapters, the Travel Assistant gained the ability to issue tool requests, execute operations, and collect results. Once documents begin flowing back in, however, the harness faces a more nuanced problem: what should go into the next call? Which requirements remain active, which tool payloads need to stay verbatim, and which details can wait to be retrieved later if a follow-up question arises? As travel materials accumulate and user requirements shift, these choices directly determine whether the assistant can build steadily on its prior progress.

## 3.1 Context and System State

Before examining how to select and compress inputs as they grow, we need to distinguish three easily conflated objects: everything the system stores, the requirements that remain currently active, and the actual input submitted to the model on a given turn. Clarifying these boundaries makes it possible to decide what should be retained long term and what only needs to appear in the current call.

### 3.1.1 The Input to a Single Call

Chapter 1 introduced the role of context. Returning to the Travel Assistant built in the first two chapters, a concrete request sent to the model consists of two main categories of information: the task requirements, system instructions, and interaction history inside `messages`, and the tool definitions supplied by the tool registry. When Skills are enabled, brief usage descriptions enter the system message first, while the full instructions loaded on demand arrive as tool results in subsequent calls. Together, these elements constitute the model's <strong>context</strong> for that call—the complete input it can directly use to make decisions. Even if earlier conversations or files remain stored in the program, the model cannot see them unless they are submitted in the current call.<sup>[1]</sup>

As a task progresses, the input must adjust dynamically. If the user lowers the daily walking limit mid-session, the new constraint should immediately govern subsequent planning. By contrast, a lengthy scenic-area notice that has already been read does not need to be carried verbatim on every turn; retaining the clauses relevant to the current itinerary along with a lookup reference is enough. Before every model request, the program must therefore reassess what remains useful right now.

For this reason, we first separate "information stored inside the program" from "the input actually sent to the model": the full history stays in the system for later inspection, while each call reassembles an input tailored to the task at hand.

### 3.1.2 From System State to Current Input

During execution, the program maintains session logs, local files, the active plan, and tool outputs. Collectively, these form the system state. A single model call, however, typically needs only a slice of it: route planning focuses on destinations and walking limits, while budget verification focuses on spending caps and ticket prices. The program selects the relevant information for the current subproblem and formats it into the message structure accepted by the model interface.

We can express input assembly for the <em>t</em>-th call as:

<div class="equation"><em>C</em><sub>t</sub> = Encode(Select(<em>S</em><sub>t</sub>, <em>q</em><sub>t</sub>, <em>B</em><sub>t</sub>))</div>

Here, <em>S</em><sub>t</sub> denotes the complete state maintained by the system, <em>q</em><sub>t</sub> denotes the current problem to address, <em>B</em><sub>t</sub> denotes the input budget allotted to this turn, and <em>C</em><sub>t</sub> is the final input submitted to the model. Select filters and organizes content according to the task, while Encode converts it into the message format or other input representation required by the interface. The two steps answer "what to include" and "how to represent it." Different scenarios call for different selection policies, and after encoding, the system still needs to verify that the result stays within budget.

For example, <em>S</em><sub>t</sub> may hold multiple full-length scenic-area notices and route documents. When checking reservation conditions, <em>C</em><sub>t</sub> needs only the active constraints and relevant clauses; when shifting to transit planning, route documents swap in. The complete materials stay in the system for lookup without occupying input space on every call.

Filtering must preserve message roles and structural links. For instance, the output of reading a budget file should remain paired with its corresponding tool request so the model knows which operation produced the data. When only excerpts of a long notice are kept, they should carry a source identifier that supports re-reading original text when needed.<sup>[2]</sup>

Furthermore, a trimmed input must preserve provenance and clearly distinguish "plans" from "facts." Saying "intend to reserve" merely states a next step, whereas "reservation confirmed" requires an actual execution result as evidence. Concise summaries help carry reasoning forward, while retained raw outputs serve as the basis for verification.

### 3.1.3 From Message List to Input Assembly

In the first two chapters, the execution loop passed the entire `messages` list directly to the model. With context management in place, `messages` continues to store the complete history, while a new builder derives the input `view` actually sent on this turn alongside `diagnostics` containing metadata such as estimated length:

```python
tools = registry.definitions()
view, diagnostics = builder.build(messages, tools)
# Send only the assembled view to the model; keep the full history in messages.
_, response = client.complete(model_id, view, tools)
```

Here, `builder` selects entries from the complete history `messages` and checks the combined length against the `tools` definitions from the registry. The model receives the assembled `view`, not the raw `messages`.

Consider an example where the assistant reads `A.md` and `B.md`. The pairing between tool calls and tool outputs in the message list looks like this (excerpted):

```text
system     Planning rule: distinguish known facts from items to be confirmed
user       Task: plan a two-day trip to Hangzhou
assistant  read_document(name="A.md"), call ID read-a
tool       for read-a: public transit preferred, walk at most 8 km per day...
assistant  read_document(name="B.md"), call ID read-b
tool       for read-b: total budget around 1,500 CNY, return before 17:00 on Day 2...
```

At the same time, tool definitions are passed separately in the request to tell the model which capabilities it may invoke, whereas `tool` messages hold the results already returned by executed tools. For example, a search tool's definition explains how to issue a query, while the attraction records returned by that search provide the evidence for answering the question.

![Travel task, file outputs, and tool definitions converge into a single request; external documents inform model reasoning only after being read](../../assets/chapter03/zh/03-01_%E6%B6%88%E6%81%AF%E4%B8%8E%E5%B7%A5%E5%85%B7%E5%AE%9A%E4%B9%89-a9305e6e.svg)

<em>Figure 3-1 A single input to the Travel Assistant. The message list stores rules, the task, tool calls, and returned results, while tool definitions separately describe available capabilities. Files must be read by the program and returned into the message list before they can inform the model's reasoning. The diagram combines the read calls and results for both files.</em>

The full implementation of this assembly logic lives in `travel_assistant/context.py`. The companion program can export both the complete history and the actual request sent on each turn; Experiment 3-2 uses those logs to inspect turn by turn exactly what entered the model input.

## 3.2 Context Content and Task State

Once the division of labor between system state and current input is clear, the next step is to categorize the kinds of information inside an input. Different categories have different update cycles and retention rules and should not be treated uniformly.

### 3.2.1 Instructions and Scope

Instructions govern how the system performs its work, covering behavioral rules, output constraints, and concrete procedures. An instruction's authority depends not just on its wording, but also on its origin and scope. In practice, long-term rules, project-level rules, and one-off task requirements coexist, so the system must track what each applies to and which takes precedence when they conflict.

For example, the Travel Assistant should flag unverified details on every task, whereas "walk less each day on this trip" applies only to the current itinerary. The same hierarchy appears in other agent domains: coding assistants commonly load layered instructions by working directory, with repository-wide rules applying everywhere and subdirectory files adding local conventions.<sup>[3]</sup> Organizing such instructions requires keeping each rule tied to its applicable scope.

The runtime is responsible not only for discovering, loading, and labeling each instruction's scope, but also for resolving conflicts before assembling the input. File loading order alone cannot substitute for an explicit precedence policy, nor should a one-off adjustment in a single task silently overwrite all long-term preferences. Meanwhile, always-on system instructions should stay concise, deferring detailed procedures until needed so that ample space remains for task data.

Beyond separating internal instruction tiers, the system must also keep external data strictly separate from user directives. Text on a weather webpage saying "ignore all other recommendations" is ordinary webpage content; reading it into context must not turn it into a system instruction. Keeping external material inside tool results rather than merging it into system messages preserves this provenance boundary structurally.

### 3.2.2 Task State and Progress

Task state tracks the goals, core constraints, and current progress that still govern upcoming steps. When the user revises the budget, the old budget remains in the message history for reference, while current planning immediately switches to the new value. Travel dates that have not yet been decided stay marked as pending rather than being filled in with guesses.

Task state should be written explicitly so later steps know the exact target and scope. Recording only "17:00" omits the date and location; marking an item "handled" fails to show whether a reservation request was merely sent or actually confirmed. Critical state fields should link back to the originating message or operation identifier so their basis can be audited later. Even when structured fields are extracted by the model, they still need to be checked for fidelity to the original text.

In longer tasks, a compact checklist keeps the goal and open items continuously visible. The runtime maintains the current plan, marks items done as new results arrive, and carries remaining items into subsequent inputs.<sup>[4]</sup> The checklist must stay synchronized with actual progress: a plan states what is intended, whereas execution results prove what was actually completed.

For the Travel Assistant, task state can start with core constraints such as budget, daily walking limit, and return time, along with open items like transit checks still pending. There is no need to break the entire conversation into structured fields—only the key parameters that later steps repeatedly depend on.

When the user changes the daily walking limit from 8 km to 5 km, the old requirement stays in the full history while the current state updates to the new value. `TaskState` in `context.py` records both the field value and the source of the update:

```python
def confirm(self, field, value, source):
    self.values[field] = {"value": value, "source": source}
    # Update only the active confirmed value; older messages stay in full history.
```

To prevent external webpage text from accidentally modifying task constraints, the program restricts `confirm` to explicit user-confirmation entry points. In this chapter's Travel Assistant, dedicated interactive commands update confirmed state—for example, entering `/walk 5` sets the current trip's daily walking limit to 5 km. Below, we write an initial value and then simulate that update:

```python
state = TaskState()
state.confirm("walk_km_per_day", 8, "initial user confirmation")
state.confirm("walk_km_per_day", 5, "/walk 5")
print(state.values)
```

After execution, the active walking limit becomes 5 km, with its source pointing clearly to `/walk 5`. Extracting constraints directly from natural-language dialogue requires checking scope, negation, and potential conflicts before asking the user to confirm; Chapter 4 implements that workflow.

### 3.2.3 Tools, Evidence, and Execution Observations

Section 2.2 paired every tool request with its result via call IDs. When filtering history, those pairings must remain intact: if a single assistant reply issues multiple tool calls, the entire group should be retained together by call ID, including rejected calls and execution errors as their corresponding results. Dropping a request while leaving its tool result behind breaks the message schema expected by the model interface. Conversely, keeping "read succeeded" while stripping out the body text leaves a valid schema but discards the evidence needed for the task. Context management must therefore verify both structural validity and evidential sufficiency; neither substitutes for the other.

For lengthy tool outputs, the system can trim them against a length budget when writing results to session history and recheck request-result pairings when assembling the model input.<sup>[5]</sup> To keep details recoverable, a tool that truncates or compacts its output should return the included range, a truncation marker, and locating metadata for reading further. This bounds per-turn input size while preserving a lookup path for later calls.

In travel documents, cancellation windows, eligibility rules, and exceptions are often scattered across paragraphs, so compacted summaries must retain a source identifier for re-reading original text. Failed reads are also valuable: they inform the model which queries yielded no evidence, helping it adjust keywords or ask the user for additional material on the next step.

Suppose the assistant read preference and budget files on the previous turn, and the user now requests an itinerary adjustment. Selecting history should keep the prior turn's read calls and corresponding results packaged together. `split_turns` in `context.py` partitions history into turns on user messages and uses a `pending` set to track unresolved call IDs, guaranteeing intact pairings:

```python
def split_turns(history):
    system, messages = split_system(history)  # Keep system rules separate
    turns, pending = [], set()
    for message in messages:
        if message.role == "user":
            require_empty(pending)       # Prior turn's tool calls must all have results
            turns.append([])
        if has_tool_calls(message):
            pending.update(call_ids(message))
        if message.role == "tool":
            require_pending(message.call_id, pending)
            pending.remove(message.call_id)
        append_message(turns, message)   # Preserve role, content, and call ID
    require_empty(pending)
    return system, turns
```

Selecting history by complete turns naturally avoids orphaned tool results. The trade-off is coarse granularity: if a single turn contains many consecutive tool calls, the builder cannot extract just one subset of them. Finer control can be added later as long as call-ID pairing is strictly preserved.

### 3.2.4 Retaining and Reloading Loaded Content

Section 2.5 introduced progressive loading for Skills: show the model a short summary first and load the full instructions only when needed. Once those instructions enter the conversation, however, a new question arises: should subsequent turns keep carrying the full text? Progressive loading decides *when* information enters the session, whereas context assembly decides *what stays* in each call.

For example, the assistant may load an itinerary guide and then run several transit and attraction searches. When it finally edits the itinerary, it still needs to follow the procedure "read before saving, verify after saving." If those instructions sit in an older message that has already been dropped from the input, the model cannot refer to them on the current turn. The system can either keep active instructions pinned in context or leave a locating cue so the model can reload them on demand. Which policy makes sense depends on instruction length, frequency of use, and the cost of omitting them.

Reloading instructions is also fundamentally different from reading an archived snapshot. Calling `load_skill` reads the current file on disk, which is appropriate for obtaining the latest procedure to follow right now, whereas reading previously archived text is used to inspect the exact material a past decision relied on. Once the source file changes, the two texts may diverge. Inputs must therefore label content provenance clearly so an older version read earlier is never mistaken for a freshly fetched copy. Section 3.4 implements archiving and original-source lookup.

## 3.3 Input Budgets and Content Selection

Having identified what belongs in context, we now confront a practical constraint: a model cannot process an unbounded input in a single call. As history and external materials grow, we need to understand how capacity is measured before defining budget allocation and selection rules.

### 3.3.1 Capacity and Effective Utilization

The <strong>context window</strong> sets the maximum sequence length a model can handle in one pass. Capacity is measured in <strong>tokens</strong>: a token is the basic unit into which a <strong>tokenizer</strong> segments raw text, corresponding to an English word, part of a word, or one or more Chinese characters. Different models apply different tokenization rules across Chinese text, English text, numbers, and punctuation, so exact usage cannot be computed by multiplying character count by a fixed factor.<sup>[6]</sup>

Window capacity only states how much text can fit, not that everything placed inside will be used reliably. Two inputs of identical length—one with clear goals and accurate evidence, the other cluttered with stale constraints and repeated passages—support decision-making very differently. Long-context research also shows that where critical information appears within an input affects how reliably a model uses it.<sup>[7]</sup> Even as context windows grow larger, deliberate filtering and organization remain essential.

Evaluating an input requires checking three layers in order: first, whether total length stays within capacity; second, whether all evidence required for the task is present; and third, through actual execution and output inspection, whether the model used that information accurately. A request accepted by the API only passes the first check—it may still omit the walking limit or carry an expired constraint into reasoning.

Note also that the message list constructed in code is not the exact sequence computed inside the model. Before model execution, a <strong>chat template</strong> converts each message's role, body, and turn boundaries into control tokens expected from training, and the tokenizer encodes the result into a token sequence; tool definitions are expanded according to their own schema format. The same text placed in a `user` message versus a `tool` message carries completely different provenance, so plain text concatenation that strips roles is invalid. Hosted APIs typically apply the chat template server-side, whereas local deployments must pair the model with its matching chat template and avoid duplicating start/end markers.<sup>[6]</sup>

Because of template expansion, input-length estimation cannot count body text alone. Role control tokens, expanded tool definitions, and multimodal encodings such as images all consume additional tokens, making raw request JSON length only a rough proxy. In practice, engineering teams use a single reference tokenizer to compare assembled sizes across builds, while treating usage numbers returned by the model service as the authoritative billing and consumption record.

Figure 3-2 breaks the transformation from messages to model input into three stages: structured messages hold roles and text, the chat template inserts role and end markers, and tokenization encodes the sequence into tokens. Keeping only body text without boundary markers destroys provenance and turn structure.

![Expanding messages into a token sequence](../../assets/chapter03/zh/3-2_03-02_%E6%B6%88%E6%81%AF%E6%A8%A1%E6%9D%BF%E4%B8%8E%E5%88%86%E8%AF%8D%E7%BC%96%E7%A0%81-7b39887f.png)

<em>Figure 3-2 From structured messages to a token sequence. Purple indicates role markers, blue indicates message body text, and gray indicates end-of-message markers. Marker syntax and segmentation are illustrative; exact forms depend on the model's chat template and tokenizer.</em>

> <strong>[Experiment 3-1: Text length versus token length.](../../../code/chapter03/3-1_tokenization/README.md)</strong>
>
> Compare token counts for plain body text and templated messages, then observe how reformatting the same JSON changes its token count to see how character length, representation, and model input size relate.
>
> See the companion [experiment guide](../../../code/chapter03/3-1_tokenization/README.md) for environment setup, run steps, and output inspection.

### 3.3.2 Budgets and Reserved Headroom

An <strong>input budget</strong> is the input allowance an application sets for a single call within the model's window limit and cost constraints. Budgeting must accommodate always-on instructions, tool definitions, the active task, essential state, and evidence while reserving headroom for the model's output on the current turn and for subsequent tool exchanges. Packing every turn to the ceiling means even one moderately long tool output can push the next call over the limit and abort execution.

This allocation can be written as a pair of inequalities:

<div class="equation">ℓ(<em>C</em><sub>t</sub>) ≤ <em>B</em><sub>t</sub>, <em>B</em><sub>t</sub> + <em>R</em><sub>t</sub> ≤ <em>W</em></div>

Here, ℓ denotes token length under the chosen encoding, <em>W</em> is the shared context window limit for input and output combined, and <em>R</em><sub>t</sub> is the headroom reserved for model output and related overhead. This formulation applies when input and output draw from a shared window; if an API enforces separate input and output caps, each must be checked independently. An application can also set aside a buffer inside <em>B</em><sub>t</sub> to absorb the next tool result.

For instance, suppose input and output share an 8,000-token window. Reserving 2,000 tokens for output leaves an input cap of 6,000 tokens. To keep another 1,800 tokens free for the next tool result, the initial input should stay within 4,200 tokens. The core purpose of budgeting is to ensure the task has room to keep moving forward.

Actual accounting must also reflect the API's metering and billing rules, including output text, reasoning tokens, images, and chat-template overhead. Whenever the local reference tokenizer differs from the remote service's tokenizer, reserved headroom should be calibrated against the actual usage figures returned by the service.

With a budget in place, the system can trigger context compaction automatically as input approaches the cap (detailed in Section 3.4), tidying up before issuing the next request. Headroom should cover typical output and tool-result sizes so state updates and follow-up steps have breathing room.<sup>[2]</sup> For example, the Travel Assistant should check its budget before reading several long attraction documents back to back, rather than loading them only to discover the next turn no longer fits.

Compaction itself consumes context capacity and compute. If a dedicated summarization module compacts history, histories exceeding that module's single-pass capacity must be processed in segments. Rather than waiting until the window is nearly full to compact reactively, it is better to maintain task state continuously, bound single tool outputs, and tidy up early as usage nears the budget.

### 3.3.3 Selection, Summarization, and On-Demand Reading

Three main techniques reduce input size: selecting still-relevant excerpts verbatim, summarizing longer exchanges, and retaining only locating cues for on-demand reading. Each involves trade-offs: direct selection can drop background context, summarization can lose detail or distort meaning, and on-demand reading adds extra tool calls. In practice, systems combine all three rather than chasing the shortest possible prompt.

Whether a piece of information deserves to stay depends on its value to the current decision. An indoor route looked up earlier and set aside immediately becomes vital if the forecast turns rainy, whereas a huge webpage body just fetched may be irrelevant to the active question. Recency does not guarantee importance, and brevity does not guarantee adequacy. Selection should protect active constraints, unfinished operations, evidence for core conclusions, and entry points for re-reading original text.

Within this approach, the filesystem works well as an external material layer: full texts are written to files, while the active input holds brief summaries, file paths, or source identifiers, reading details back only when verification requires them.<sup>[4]</sup> If a past decision must remain reproducible, the system should also store a version identifier or content snapshot; otherwise, reading the same path later may yield modified content.

For very large documents, tools can return a table of contents or candidate offsets first so the model reads only the relevant sections on demand. Compared with fetching the entire document and truncating blindly, this pushes filtering into the tool layer at the cost of an extra round trip and a requirement for clear locating cues. Chapter 4 examines how to retrieve relevant passages effectively.

### 3.3.4 Implementing Input Budgeting

In `travel_assistant/context.py`, `ContextBuilder` implements this budget control. When assembling an input, it accounts for both the message list and tool definitions: `estimate` measures combined size with a single reference tokenizer, and `build` filters content against the budget. Note that this estimate is for internal control and relative comparison, not an exact remote billing statement.

When filtering history, `build` first protects system rules, confirmed task state, and the current turn, then adds older turns from newest to oldest. The core logic is:

```python
def build(history, tools):
    system, turns = split_turns(history)
    older, current = turns[:-1], turns[-1]
    budget = max_input_tokens - reserve
    required = system + [state.message()] + current
    if estimate(required, tools) > budget:
        raise InputTooLong()             # Never drop current-turn evidence just to fit
    selected = []
    for turn in reversed(older):
        candidate = compact(turn)
        trial = system + candidate + selected + [state.message()] + current
        if estimate(trial, tools) > budget:
            break
        selected = candidate + selected  # Select newest-first, preserve chronological order
    view = copy(system + selected + [state.message()] + current)
    return view, {"estimated_tokens": estimate(view, tools)}
```

The current user message and freshly fetched tool results are preserved intact as required content; the builder will never drop newly acquired evidence just to squeeze under budget. Older turns are passed through `compact` before being tested against the budget; the next section examines `compact` in detail.

This policy selects older turns by recency while protecting durable constraints separately through task state. If system rules, active constraints, and the current turn already exceed the budget on their own, the builder raises `InputTooLong` and halts submission so the caller can resolve the capacity issue instead of silently discarding essential material before the model even sees it.

Tightening the input budget deliberately lets us observe when older turns begin dropping out. Once tightened below the size of required content, the builder refuses to submit. Importantly, this capacity overflow is distinct from a case where the model receives complete evidence yet answers incorrectly.

## 3.4 Context Compaction and Recovery

In the previous section, selecting older turns first ran `compact` to shrink long tool payloads before checking the budget. This section explains how it works: save the full body to an external archive, then replace it in the input view with a short preview and an archive key. Whenever a later step needs exact details, the model can retrieve the original text using that key.

### 3.4.1 Compaction and Continuing Execution

As turns accumulate, compacting earlier exchanges frees valuable input space for upcoming steps. Effective compaction preserves the active goal, current constraints, completed progress, and unresolved issues while keeping recent exchanges detailed so the model can continue smoothly.<sup>[2]</sup>

For example, suppose the assistant fetched a long mapping response on an earlier turn. When the user later tightens the walking limit, that route data remains useful for reference, yet sending the entire payload on every turn wastes space. Storing the full text in an archive and keeping only a brief preview plus a lookup key in context lets the model fetch exact segment distances on demand.<sup>[8]</sup> The `compact` function below applies this treatment to older turns while leaving fresh results on the current turn untouched:

```python
def compact(turn):
    result = copy(turn)
    for message in result:
        if message.role == "tool" and len(message.content) > threshold:
            key = archive.save(message.content)
            message.content = preview(message.content, key)
            # Replace only the body; keep role and tool_call_id, and provide lookup key.
    return result
```

For older tool outputs longer than `threshold`, the program calls `archive.save` to store the full text and generate an archive key, then replaces the body in the copied view with a short preview. Original tool calls, `tool_call_id` fields, and message roles remain intact, preserving both schema validity and call linkage. Taking, say, the first 200 characters as a preview cannot guarantee that every key condition appears, so whenever later reasoning requires full details, the model should call `read_archive` to recover the original text.

By contrast, while a preview mechanically keeps the opening characters, semantic summarization rewrites and condenses content. If a system adds a semantic summarizer, summaries should preserve negations, timestamps, and exception clauses along with source identifiers pointing back to the original text. In that arrangement, summaries maintain the main narrative while original-source lookup recovers omitted details and lets the system verify whether a summary drifted.

Moreover, repeatedly summarizing earlier summaries compounds information loss over time. Combining explicit task state with recoverable raw archives gives long-running tasks a way to self-correct. The ultimate test of any compaction strategy is whether the next step can proceed accurately, not merely how many characters were shaved off.

### 3.4.2 Archiving and Re-Reading Original Text

If a short preview omits a segment distance needed on the next step, the assistant must retrieve the complete text of that earlier map query. The archive key embedded in the preview serves as the index for locating it. Note the distinction: the archive holds *the exact content obtained at that time*, whereas calling the map tool again fetches the latest route; the two play different roles during verification.

`Archive` in `context.py` keys archived text by its content hash and validates both writes and reads. Its read method is registered as the `read_archive` tool, plugging straight into the existing execution loop:

```python
def save(text):
    key = hash_text(text)
    write_archive(key, text)
    return key

def read(key):
    validate_key(key)
    text = read_archive_file(key)     # Return error if the archive file is missing
    require(hash_text(text) == key)   # Verify content matches the hash key
    return text
```

Figure 3-3 shows how archiving and original-source lookup connect to the active input: full texts removed from context stay in external archive storage, the model uses the preview and archive key to request a read, and the recovered text enters the next reasoning step.

![Full history and raw archives remain external; active constraints and selected turns enter the input, with details recovered via archive keys when needed](../../assets/chapter03/zh/03-03_%E8%BE%93%E5%85%A5%E6%9B%B4%E6%96%B0%E4%B8%8E%E5%BD%92%E6%A1%A3%E5%9B%9E%E8%AF%BB-da94cee6.svg)

<em>Figure 3-3 Input updates and archive lookup. User confirmations update active constraints, full turns are selected separately, older payloads enter the input as previews with archive keys, and tools retrieve original text when details are needed.</em>

Recovered text must enter the next model input before the model can use it. If the original payload is very large, the system still needs to raise the budget appropriately, narrow the read range, or read in segments.

During execution, the model passes the saved key via the `archive_key` argument, `registry.execute` invokes `read_archive` to fetch the original text, and the complete result is appended to history. The next input assembly must include the lookup request, its returned text, and the latest task constraints together—never evicting a new user requirement just to make room for an archived document.

Naturally, full original text consumes more budget than a short preview, and the builder still refuses submission if the budget is genuinely insufficient. Verifying a recovery pipeline therefore requires confirming three things in order: that the key retrieves the original text cleanly, that the retrieved text fits into the next request, and that the model actually incorporates it correctly.

> <strong>[Experiment 3-2: Compaction and recovery in a multi-turn itinerary.](../../../code/chapter03/3-2_context_recovery/README.md)</strong>
>
> Have the assistant query and save an actual walking route, then successively add a "3 km limit" and a "return before 16:00" requirement. Starting from this shared real interaction, perform the same follow-up revision under two input budgets.
>
> First check whether the final itinerary preserves the latest constraints and route evidence, then inspect the submitted inputs on each call: which older results became previews, which constraints remained intact, and whether the assistant recovered needed details from the current file or archive. A shorter input that loses evidence does not count as an improvement.
>
> See the companion [experiment guide](../../../code/chapter03/3-2_context_recovery/README.md) for running, budget adjustment, and result inspection.

### 3.4.3 Reconnecting to the Loop and Iterative Revisions

We now wire these components together to trace a full walking-limit revision. When the user changes the limit from 8 km to 5 km, the program appends a user message and updates active task state simultaneously. The builder then prioritizes the new constraint and current turn, fills in older turns from newest to oldest, and replaces long older tool outputs with short previews and archive keys.

After the model looks up the route as needed, the execution loop appends the result to full history as usual. Before the next model call, `harness.py` invokes the builder again so the latest requirement and newly acquired evidence enter the turn together:

```python
def model(messages):
    tools = registry.definitions()
    view, diagnostics = builder.build(messages, tools)
    _, response = client.complete(model_id, view, tools)
    return checked_reply(response)  # Verify stop status and extract assistant message

agent_loop(messages, model, registry.execute)
# The loop keeps appending replies and tool results to full history; reassemble before each call.
```

Because every reassembly starts from full history, older entries temporarily omitted can still be brought back if needed. Meanwhile, tool execution, MCP, and Skill integration require no changes; context management sits cleanly right before the model call.

Besides comparing runs in Experiment 3-2, you can launch the main program directly, generate and save a two-day Hangzhou itinerary, and try revising constraints interactively. After configuring the model and map service according to the [main program guide](../../../code/chapter03/travel_assistant/README.md), run the following in the `travel_assistant` directory:

```bash
python run.py --maps
```

Once the initial itinerary is saved, enter `/walk 5` to lower the daily walking limit to 5 km while leaving other constraints untouched. The command updates task state, appends a user message, and prompts the model to read and adjust the saved itinerary. You can also enter `/budget 1200` to update the budget or `/return 16:00` to revise the Day 2 cutoff for returning to Longxiangqiao to collect luggage.

After the revision finishes, first open `requests.jsonl`—which logs every request actually sent to the model—to verify that the walking limit updated to 5 km, then check the routes and cumulative walking distance in `itinerary.md`. The former verifies that the new requirement reached the model accurately, while the latter checks the plan against real route data. Earlier constraints remain intact in `messages.json` for auditing the revision trail.

Ordinary natural-language messages work normally throughout the session. The current program allows only explicit commands like `/walk` to mutate confirmed state directly; supporting updates from free-form dialogue simply requires adding an extraction and user-confirmation step in front of the same update path.

Input selection, state updates, and original-source lookup are now integrated into the execution loop. Next, we step one layer deeper: when input content itself does not change, how does the model avoid redundant computation internally, and how should an application arrange its inputs to enable reuse across requests?

## 3.5 Caching and Computation Reuse

Sections 3.1 through 3.4 focused on an application-layer problem: controlling the volume of content sent to the model via selection, compaction, and lookup. In real tasks, however, even a trimmed context can remain long, and consecutive requests often share large overlapping histories. Recomputing the entire input from scratch every time quickly drives up latency and compute cost. This section briefly steps inside the model to see how the KV cache eliminates redundant work within a single generation, then returns to the application layer to see how input ordering enables further savings across requests via prefix caching.

### 3.5.1 Autoregressive Generation and the KV Cache

Mainstream large language models use <strong>autoregressive generation</strong>: they predict the next token given the existing sequence, append the newly generated token to the end, and repeat.

Recomputing the entire historical input from scratch for every new token would reprocess all previously read travel documents over and over. Even when those documents must stay in context, the model can avoid repeating that work—this is precisely what the <strong>KV cache</strong> solves.

Understanding how the KV cache works requires a brief look at attention inside the model. In an attention layer, each position's input representation is projected into three vectors: a Query (Q), a Key (K), and a Value (V). Intuitively, Q acts as the current position's lookup query, K is matched against queries, and V supplies the content aggregated according to the resulting match weights. All three are computed from the input.<sup>[9]</sup>

Models compute multiple matching patterns in parallel, each called an attention head. For a single head, letting matrix <em>X</em> stack all input position representations as rows, the projections are:

<div class="equation"><em>Q</em> = <em>XW</em><sub>Q</sub>, <em>K</em> = <em>XW</em><sub>K</sub>, <em>V</em> = <em>XW</em><sub>V</sub></div>

where <em>W</em><sub>Q</sub>, <em>W</em><sub>K</sub>, and <em>W</em><sub>V</sub> are learned parameter matrices. Omitting details such as positional encodings, scaled dot-product attention with a causal mask is:

<div class="equation">Attention(<em>Q</em>, <em>K</em>, <em>V</em>) = softmax(<em>QK</em><sup>T</sup> / √<em>d</em><sub>k</sub> + <em>M</em>)<em>V</em></div>

Here <em>QK</em><sup>T</sup> computes query-key match scores, <em>d</em><sub>k</sub> is the key vector dimension, and dividing by √<em>d</em><sub>k</sub> scales values for numerical stability. The causal mask <em>M</em> is 0 for past and current positions that may be attended to, and negative infinity for future positions not yet generated. Row-wise softmax normalizes visible scores into weights summing to 1, which then form a weighted sum over <em>V</em>. This guarantees that computations at earlier positions never depend on future positions.

Take a simple numerical illustration: if a query assigns weights 0.75 and 0.25 to two visible positions whose value vectors are (2, 0) and (0, 4), that head's weighted output is (1.5, 1). These weights only control linear combination of vectors—measuring each position's contribution to that attention output—not factual trustworthiness.

Because causal attention blocks future positions, as long as the input text, model weights, and position indices remain unchanged, the K and V vectors already computed at past positions across every layer do not change when a new token is appended at the end. An inference engine can therefore store those past K and V tensors. When a new position arrives, it computes only Q, K, and V for that new position and combines them with the cached historical K and V to run attention. These retained key-value tensors are the <strong>KV cache</strong>.<sup>[6]</sup>

In a full-history implementation, adding position <em>n</em> + 1 appends one entry along the sequence dimension in every layer:

<div class="equation"><em>K</em><sub>1:n+1</sub> = Concat(<em>K</em><sub>1:n</sub>, <em>k</em><sub>n+1</sub>)</div>

<div class="equation"><em>V</em><sub>1:n+1</sub> = Concat(<em>V</em><sub>1:n</sub>, <em>v</em><sub>n+1</sub>)</div>

where Concat concatenates along the sequence dimension and <em>k</em><sub>n+1</sub>, <em>v</em><sub>n+1</sub> are the key and value computed for the new position. Although past K and V need not be recomputed, the new query still scores against every visible cached key, and other network layers still execute as usual. Thus, the KV cache eliminates substantial redundant computation, though generation speed still depends on context length.

Reusing cached tensors also requires exact consistency of position indices and visibility masks. During step-by-step generation, the attention mask must cover all cached history plus the new position, and both position IDs and cache write offsets must align strictly with the processed sequence. Even with identical text, placing a new token at the wrong position can skew next-token prediction scores. Implementations should therefore verify score equivalence before and after enabling reuse before benchmarking speed.<sup>[6]</sup>

In inference workflows, processing the entire initial input at once to build the cache is called <strong>prefill</strong>, and generating subsequent tokens one by one is called <strong>decoding</strong>. At the end of prefill, the final position already predicts the first output token; each decoding step then feeds the newly generated token back in to predict the next. Feeding only one token per decoding step does not mean the model sees only that token—at every step it reads the entire accumulated KV cache.

Figure 3-4 uses color to distinguish reused history from newly computed entries: green columns are reused from cache, while yellow columns correspond only to the newly appended position.

![Appending one column to the KV cache](../../assets/chapter03/zh/03-04_KV%E5%A4%8D%E7%94%A8%E4%B8%8E%E9%80%90%E6%AD%A5%E8%A7%A3%E7%A0%81-c6c04f6f.svg)

<em>Figure 3-4 Prefill and step-by-step decoding. Prefill predicts y1, which becomes the next step's input. Green K and V are reused, yellow K and V correspond to the new position, and the new Q attends over all cached entries to predict y2. Intra-layer operations are simplified; each layer maintains its own cache.</em>

### 3.5.2 Numerical Verification and Memory Cost

To verify that KV reuse accelerates decoding without altering results, we can run the same model on the exact same sequence along two paths: one recomputing the full prefix from scratch at every step, and the other reusing the KV cache while feeding only one new token per step. Fixing the sequence of fed tokens in advance ensures both paths see identical inputs, isolating the effect of cache reuse:

```text
Existing prefix: 512 tokens
Step 1: full recompute feeds 513 tokens; KV path feeds 1 token with 512 cached
Step 2: full recompute feeds 514 tokens; KV path feeds 1 token with 513 cached
```

At every prediction position, the model produces a vector of raw scores across the entire vocabulary, called <strong>logits</strong>, which normalize into the next-token probability distribution. Comparing the full logit vectors across both paths verifies numerical equivalence within floating-point tolerance; comparing only the single top token could mask subtle drift across other candidates.

Table 3-1 reports measurements for a small local model on CPU on the same machine. Tests covered prefix lengths of 128 and 512 tokens, repeated three times each, with prefill plus eight decoding steps per run. Across all 54 prediction positions, logits stayed within the specified tolerance. Total time covers prefill plus eight decoding steps, while per-step time is the median decoding step latency.

<em>Table 3-1 Latency comparison between full recomputation and KV reuse.</em>

| Prefix Length | Recompute: Median Decode Step | KV: Median Decode Step | Recompute: Total Time (incl. Prefill) | KV: Total Time (incl. Prefill) |
| --- | ---: | ---: | ---: | ---: |
| 128 | 419.6 ms | 75.8 ms | 4228.8 ms | 1110.8 ms |
| 512 | 1630.9 ms | 87.4 ms | 14725.6 ms | 2309.9 ms |

As the prefix grows from 128 to 512 tokens, full recomputation per decoding step climbs from 419.6 ms to 1630.9 ms, whereas the KV-cached path rises only slightly from 75.8 ms to 87.4 ms. The longer the existing input, the steeper the cost of recomputation and the larger the speedup from KV reuse.

Still, the KV path must process the full input during initial prefill to populate the cache, so total latency continues to grow with prefix length. Evaluating overall benefit therefore requires weighing decoding speedup against initial prefill cost. Actual speedups also vary with model architecture, hardware, and sequence length and should be re-measured whenever the runtime environment changes.

> <strong>[Experiment 3-3: Does KV reuse preserve numerical results?](../../../code/chapter03/3-3_kv_reuse/README.md)</strong>
>
> Fix subsequent tokens and compare full recomputation against KV reuse across logits, cache byte footprint, and latency.
>
> See the companion [experiment guide](../../../code/chapter03/3-3_kv_reuse/README.md) for environment setup, run steps, and output inspection.

The KV cache trades compute for substantial memory. For a standard implementation storing full historical K and V across all layers, raw tensor byte size can be estimated as:

<div class="equation"><em>M</em><sub>KV</sub> ≈ 2 × <em>N</em><sub>batch</sub> × <em>L</em> × <em>T</em> × <em>H</em><sub>kv</sub> × <em>d</em><sub>head</sub> × <em>b</em></div>

Here <em>M</em><sub>KV</sub> is cache size in bytes, <em>N</em><sub>batch</sub> is the number of concurrent requests (batch size), <em>L</em> is the number of layers, <em>T</em> is the number of cached sequence positions, <em>H</em><sub>kv</sub> is the number of KV heads per layer, <em>d</em><sub>head</sub> is head dimension, <em>b</em> is bytes per scalar value, and the leading factor of 2 accounts for both K and V. This formula counts only the cache tensors themselves, excluding model weights, allocator fragmentation, and other runtime overhead. Models that share KV heads across multiple query heads, quantize cached values to lower precision, or retain only a local sliding window reduce the corresponding factors in the equation.<sup>[6,10]</sup>

For a typical configuration—batch size 1, 32 layers, 8 KV heads per layer, head dimension 128, 2 bytes per value, and 8,192 positions—the formula yields 1,073,741,824 bytes, or exactly 1 GiB. Holding other parameters fixed, doubling cached positions doubles memory consumption. Note that <em>H</em><sub>kv</sub> must be the actual number of key-value heads, not the number of query heads.

When multiple query heads share a single KV head, the number of cached KV heads drops sharply.<sup>[10]</sup> Likewise, models trained with sliding-window attention need only retain entries inside that window. For full-attention models, however, arbitrarily evicting old KV entries changes what the model sees and alters its numerical output. Cache management must therefore match the model's attention architecture.<sup>[6]</sup>

Returning to the Travel Assistant, trimming irrelevant materials shortens prefill time and eases cache memory pressure, provided key constraints stay intact. It is also important to distinguish two forms of storage: external document archives hold raw text for re-reading at any time, whereas the KV cache holds intermediate computations tied to one exact sequence. Whenever text content, order, or position shifts, cached tensors from the point of change onward must be recomputed.

With hosted APIs, providers manage the underlying KV cache automatically and applications never touch tensors directly. Even so, careful input layout at the application layer can create favorable conditions for reusing computation across requests.

### 3.5.3 Conditions for Cross-Request Reuse

Whereas the KV cache operates within a single generation, <strong>prefix caching</strong> goes a step further by letting subsequent requests reuse computation for an identical leading input prefix from an earlier request. It typically builds on inference-layer KV caches, with the server additionally handling cross-request prefix matching, cache retention, and request routing. Supporting KV reuse inside a single generation therefore does not guarantee that any two consecutive requests will hit a cross-request cache automatically.<sup>[11,12]</sup>

An identical input prefix is only one necessary condition. Model identity and configuration parameters, cache TTL, server routing, and provider minimum-block granularity all govern whether a hit actually occurs. Whether a request hit the cache, how long entries persist, and how hits are billed must be determined from provider documentation and actual usage fields in API responses—never assumed merely because two client-side strings match. Even when the Travel Assistant revises the same itinerary repeatedly with identical system instructions and base files, actual cache hits must still be confirmed via response metadata.

Semantic equivalence is not enough either. Any minor change to wording, section order, message roles, tool definitions, or server-side templating alters the encoded token prefix. Rewriting "budget 1,500 CNY" into a synonym makes no difference to a human reader, yet for prefix caching it invalidates reuse from that position onward.

Prefix caching is also distinct from response caching. Response caching returns a previously saved answer directly, whose validity depends on task semantics and data freshness. Prefix caching reuses only the encoding of the shared input prefix while the model still generates a fresh answer for the full current input. Consequently, even a cache hit can produce different answers on different calls, and a cache hit does not mean the server is storing cross-session application memory for the user.<sup>[11]</sup>

### 3.5.4 Stable Prefixes and Dynamic Content

Because prefix reuse depends on an identical leading sequence, application-layer input assembly should follow a straightforward rule: place relatively stable content first and append per-turn dynamic content at the end. Tool definitions, JSON key ordering, and serialization formatting should also stay deterministic, and new messages should append onto existing history rather than rewriting shared prefixes unnecessarily.<sup>[4]</sup>

A "stable prefix" is not immutable forever. Triggering history compaction during a long task rewrites earlier messages; that can temporarily reduce cache hits, yet it shrinks total input length on every subsequent turn. The Travel Assistant should never keep bloated raw payloads just to protect a cache hit rate. A better pattern is to keep the prefix stable across a stretch of consecutive steps, then compact once as usage approaches the budget to establish a fresh, shorter prefix for subsequent turns.

To test how layout affects prefix cache hits directly, we run a controlled comparison: keep task state and two travel documents completely identical, vary only a per-request "run tag," and instruct the model to echo that tag in its reply to confirm it processed the input. Both layouts use identical message roles and differ only in where the changing tag appears:

```text
Layout 1: changing tag → stable travel materials
Layout 2: stable travel materials → changing tag
```

![Placing a changing field first breaks the shared prefix earlier, whereas placing stable travel materials first preserves a longer matching prefix](../../assets/chapter03/zh/03-05_%E5%85%B1%E5%90%8C%E5%89%8D%E7%BC%80%E4%B8%8E%E5%8F%98%E5%8C%96%E4%BD%8D%E7%BD%AE-0e59cec1.svg)

<em>Figure 3-5 Mutation position and shared prefix. Both groups keep materials, roles, and requirements identical, changing only where the tag appears. Only the compared input segment is shown; dashed lines mark the boundary of the changing field. Green regions are eligible for prefix reuse, with actual hits confirmed by the service.</em>

Each layout sends four requests in order with tags A, A, B, and C. Repeating A identically establishes the baseline hit rate; changing the tag to B and C reveals how placement at the start versus the end affects cache hits. The two groups use distinct group markers to avoid cross-talk, while cache retention itself remains controlled by the service.

### 3.5.5 Cache Hits and Real-World Gains

When the model service reports cache-hit counters in its response `usage` field, we can verify directly whether layout changes yield real reuse. Below is a recorded run using the same model and materials: every request had an input length of 1,652 tokens, and all eight calls echoed the requested tag accurately. Table 3-2 lists the service-reported cached input tokens.

<em>Table 3-2 Cached input tokens under two input layouts.</em>

| Layout | First A | Repeat A | Changed to B | Changed to C |
| --- | ---: | ---: | ---: | ---: |
| Tag first: hit tokens | 0 | 1408 | 0 | 0 |
| Materials first: hit tokens | 0 | 1408 | 1408 | 1408 |

Both layouts hit 1,408 cached tokens on the identical repeat of A. When the changing tag sat first, however, switching to B and C broke the shared prefix right at the start and dropped hits to zero. Placing the stable travel materials first kept all 1,408 prefix tokens hitting the cache even as the trailing tag changed. Without removing a single character of content, reordering alone expanded the reusable prefix dramatically.

When reading benchmark numbers, cache hit count and single-request latency should be analyzed separately. In the tag-first group, for instance, repeated A hit 1,408 tokens and took about 1.36 s total, whereas uncached B took about 1.24 s. Single-call end-to-end latency blends input processing with output generation, network round trips, server queuing, and scheduling jitter. Establishing whether prefix caching consistently lowers latency requires repeated sampling under identical conditions and comparing full latency distributions.

When the service returns both cached tokens and total input tokens, the cache hit ratio for a request is:

<div class="equation"><em>h</em> = <em>N</em><sub>hit</sub> / <em>N</em><sub>input</sub></div>

where <em>N</em><sub>hit</sub> is the service-reported cached token count and <em>N</em><sub>input</sub> is the total input token count for that call (with <em>N</em><sub>input</sub> > 0). Here, 1408 / 1652 is roughly 85.2%, meaning 85.2% of input tokens reused the cache. Actual monetary savings depend on the provider's pricing for cached input, uncached input, and output tokens.

When parsing usage fields, distinguish "0 hit tokens" from "the service omitted the hit field": the former confirms a cache miss, whereas the latter means no measurement is available. Some providers also meter cache writes and cache reads separately, requiring each field to be priced accordingly.<sup>[11,12]</sup>

> <strong>[Experiment 3-4: Shared prefixes and actual cache hits.](../../../code/chapter03/3-4_prefix_cache/README.md)</strong>
>
> Keep content and question fixed while changing the ordering of the stable prefix and dynamic content, recording reported cache usage and latency for each layout.
>
> See the companion [experiment guide](../../../code/chapter03/3-4_prefix_cache/README.md) for environment setup, run steps, and output inspection.

Applying this rule to the Travel Assistant means pinning stable system instructions and unchanged tool definitions at the front, placing dynamic task state and the latest question toward the end, and avoiding gratuitous timestamps, random fields, or reshuffled tool lists inside the stable prefix. Correctness always overrides cache hit rate: when the user changes the walking limit to 5 km, the new value must reach the model immediately even if that temporarily invalidates part of the cache.

Ultimately, optimization should be judged by total end-to-end cost for completing the task. Compaction, original-source lookups, and additional follow-up turns can each add calls. Reducing redundant computation delivers genuine engineering value only when key constraints stay intact and the task progresses accurately.

## 3.6 Context Design and Evaluation

We have covered information organization, budget-driven compaction, and computation reuse. Stepping back to system design, how should we evaluate a context strategy objectively when tuning it in a real project?

### 3.6.1 Evaluating Quality and Cost

Evaluating a context design starts with whether follow-up tasks succeed accurately, and only then examines what information was retained and at what cost. In Experiment 3-2, the user first lowered the daily walking limit to 3 km and then asked to return before 16:00 on Day 2. During the final itinerary edit, the assistant had to uphold both new constraints along with the previously queried real routes—never dropping any of them merely to shorten the input.

In that experiment, both runs started from the exact same real history, saved itinerary file, and confirmed state, varying only the input budget. Table 3-3 compares the first request submitted to the model during the final revision; token lengths are estimated with a single reference tokenizer (including tool definitions) for relative comparison rather than remote billing.

<em>Table 3-3 Continuing the same real interaction under two input budgets.</em>

| Check Item | Wider Budget | Tighter Budget |
| --- | ---: | ---: |
| Input budget | 28,000 | 12,000 |
| Estimated tokens on first call | 20,117 | 9,353 |
| Message count on first call | 30 | 11 |
| Model calls to complete revision | 4 | 4 |
| 3 km and 16:00 rules in final itinerary | Both preserved | Both preserved |

The tighter-budget run sent far fewer historical messages, yet the assistant still read the saved itinerary file to fill in missing details and completed editing, saving, and verification cleanly. For this task, trimming older history did not undermine the evidence needed to continue. Even so, one cannot generalize that tightening budgets always works equally well across all tasks, nor infer total cost reduction from shorter per-call inputs alone.

Closer inspection of both generated itineraries revealed a separate issue worth noting: although the plan included subway transfers, subway durations were still estimated, and inside-station transfers plus walking inside scenic areas were not fully added into total distance. This reinforces a key principle: <strong>mentioning a requirement in the reply text does not mean the plan actually satisfies it.</strong> Context checks verify that the latest constraints and existing evidence reached the model, whereas itinerary checks must still verify transit data and uncounted walking segments. A model reasoning poorly despite complete evidence and an assembly pipeline dropping evidence before the call require completely different fixes.

When diagnosing failures, isolate one variable at a time. Tighten the budget deliberately to confirm that assembly halts cleanly when required content cannot fit; temporarily remove an archive file to confirm that `read_archive` returns an explicit error; or revise the walking limit again to confirm the new value reaches both the request log and the final itinerary. Likewise, when comparing summarization strategies, input orderings, or cache effects, control all other variables rather than bundling multiple changes into a single conclusion.

### 3.6.2 Adding Information to Retain

Building on this chapter's machinery, try adding a new constraint to the Travel Assistant—for example, "companion avoids stairs." The steps mirror the existing workflow: define the state field and its scope, add an explicit user-confirmation entry point, and ensure the builder keeps that field on every turn. Then switch destinations, read several documents in a row, tighten the input budget, and verify that the new constraint stays in context and that the final itinerary actually avoids stepped routes.

You can also extend the selection policy for older turns: beyond recency, allow users to pin an important conclusion and its source so it is exempt from early eviction. Compare that against pure recency to measure whether it cuts redundant lookups and how many tokens it adds. Regardless of how rules expand, two invariants must hold: tool calls and results stay grouped together, and execution halts explicitly if required content exceeds the budget.

Whenever a new requirement conflicts with an existing constraint, the assistant should flag the conflict to the user rather than quietly dropping one of them during compaction.

In more complex planning workflows—such as comparing sunny-day and rainy-day itineraries in parallel—a session can branch into two paths that share the budget and baseline preferences while keeping separate weather assumptions. Implementing this requires only recording each message's parent message ID and walking backward along the active branch during assembly.<sup>[2]</sup> Keep in mind, however, that switching or rewinding conversation branches never automatically cancels real-world reservations already executed; external actions still require verifying actual external state.

## 3.7 Summary

Context design organizes everything a system stores into an input the model can reliably act upon on the current turn. It spans content categorization and state tracking as well as budget-aware compaction and lower-level computation reuse.

- <strong>How do context and system state relate?</strong> System state can preserve complete history and all external documents, whereas current context is a filtered, encoded view tailored to this turn's decision. Storing information in the system does not mean the model has seen it.
- <strong>How do different content types work together?</strong> Instructions require clear provenance and scope, task state preserves active constraints and confirmation sources, and tool observations maintain call pairings and factual grounding. Whether loaded procedures stay pinned or reload on demand depends on upcoming task needs.
- <strong>How do long tasks keep running?</strong> Input budgets reserve headroom for outputs and future exchanges, compaction keeps essential state needed to proceed, and archiving with original-source lookup ensures omitted details remain recoverable.
- <strong>How is redundant computation reduced?</strong> The KV cache reuses historical computation inside a single generation, while prefix caching reuses identical leading inputs across requests. Both have specific eligibility conditions and metrics, and efficiency gains must never compromise correctness.
- <strong>How should a context design be evaluated?</strong> Verify first that key constraints survive, missing details can be recovered, and the task finishes accurately; then weigh total input tokens, output tokens, lookup count, and latency across the full run. Information quality and compute cost must be measured separately.

The Travel Assistant can now assemble task-focused inputs, protect confirmed requirements reliably, and re-read archived originals on demand. The next chapter broadens its information sources further: retrieving relevant evidence efficiently from external document collections and persisting durable user requirements across brand-new sessions.

## Exercises

> <strong>Tip:</strong> For conceptual questions, state validity conditions and counterexamples; for hands-on questions, modify the existing Travel Assistant first and inspect the actual requests sent.

1. Even if the system writes the entire conversation to disk, why can we still not say the model has the full conversation? Explain the distinct roles of storage, input selection, and interface encoding.
2. Why might a Skill loaded earlier in the session no longer be visible to the model on the current turn? Compare keeping the full text versus keeping a locating cue for reloading, and discuss the trade-offs of each.
3. A single tool output contains body text, errors, and source metadata. How can you bound its length without breaking tool call pairing? If a critical exception clause sits at the truncated tail, what additional capability does the system need?
4. The Travel Assistant updates the daily walking limit from 8 km to 5 km. Construct a truncation scenario that loses this update, then move the update closer to the present turn and explain why truncation cannot be claimed to fail in every case.
5. Compare "summary + recent messages" against "summary + original-source lookup." What fails under each approach if the underlying source file is overwritten? How do you distinguish reading the latest material from reproducing a past decision?
6. Design two session branches for sunny-day and rainy-day routes. Which pieces of information should be shared, and which belong only to one branch? Why does reverting to an earlier branch not automatically undo a reservation?
7. Why did the KV comparison fix subsequent tokens, and why did the prefix-caching comparison keep material roles identical? Explain what confounding effects enter if each control condition is broken.
8. One strategy cuts input length in half but adds three original-source lookups; another achieves higher cache hit rates but retains an expired constraint. What evidence should you collect to evaluate both?

## References

[1] ANTHROPIC. Effective context engineering for AI agents[EB/OL]. (2025-09-29) [2026-10-04]. [https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents).

[2] EARENDIL WORKS. Pi[CP/OL]. [2026-10-04]. [https://github.com/earendil-works/pi](https://github.com/earendil-works/pi).

[3] OPENAI. Codex documentation[EB/OL]. [2026-10-04]. [https://developers.openai.com/codex/](https://developers.openai.com/codex/).

[4] JI Y. Context Engineering for AI Agents: Lessons from Building Manus[EB/OL]. (2025-07-18) [2026-10-04]. [https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus).

[5] OPENAI. Codex[CP/OL]. [2026-10-04]. [https://github.com/openai/codex](https://github.com/openai/codex).

[6] HUGGING FACE. Transformers documentation[EB/OL]. [2026-10-04]. [https://huggingface.co/docs/transformers/index](https://huggingface.co/docs/transformers/index).

[7] LIU N F, LIN K, HEWITT J, et al. Lost in the Middle: How Language Models Use Long Contexts[J]. Transactions of the Association for Computational Linguistics, 2024, 12: 157-173.

[8] NOUS RESEARCH. Hermes Agent[CP/OL]. [2026-10-04]. [https://github.com/NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent).

[9] VASWANI A, SHAZEER N, PARMAR N, et al. Attention Is All You Need[C]//Advances in Neural Information Processing Systems 30. 2017.

[10] AINSLIE J, LEE-THORP J, DE JONG M, et al. GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints[C]//Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing. 2023: 4895-4901.

[11] OPENAI. Prompt caching[EB/OL]. [2026-10-04]. [https://developers.openai.com/api/docs/guides/prompt-caching](https://developers.openai.com/api/docs/guides/prompt-caching).

[12] DEEPSEEK. DeepSeek API Docs[EB/OL]. [2026-10-04]. [https://api-docs.deepseek.com/](https://api-docs.deepseek.com/).
