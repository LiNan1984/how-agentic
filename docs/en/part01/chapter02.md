# Chapter 2 Tools and Execution

The Travel Assistant from Chapter 1 can already read documents, search the web, and make ongoing decisions from the returned results. If we want it to save the itinerary to a file, where should the new code go? The core loop can keep running in the exact same order; what really changes is the tool side—adding a save function, telling the model how to call it, and feeding the write outcome back into the loop.

Adding a new capability to a system requires both letting the model know how to invoke it and having the program validate requests, carry out the operation, and return results. This chapter first adds itinerary saving and read-back to the existing loop, then extends the same integration pattern to a map service and operational guidance.

## 2.1 The Harness and the Execution Loop

### 2.1.1 Division of Responsibilities Between the Loop and Components

The Harness is the runtime system that assembles inputs around the model, connects tools, and controls execution, while the Agent Loop is the core iterative process inside it that advances a task. The model emits tool requests or answers directly based on available information; `agent_loop` invokes the tools, appends the results, advances to the next iteration, and stops according to conditions defined by the program. Concrete tasks such as preparing inputs, sending model requests, and reading or writing files are delegated to surrounding components. Whenever a new capability is added, the first question is whether it modifies the loop's control logic or the implementation of a specific component.

Those components connect to the loop through two functions: `model(messages)` retrieves a model reply for the current message list, and `run_tool(call)` executes a tool request and returns the result. The loop cares only about their inputs and return values; which model provider sits underneath or how documents are fetched is determined entirely by those implementations.

For example, if local file reading is replaced with remote document lookup, the loop code can be reused verbatim as long as the adapter function still accepts tool requests and returns results in the expected format. Any differences in parameters or return shape can be translated at the integration boundary without touching the loop itself.

### 2.1.2 Tool Executor and Tool Registry

In the earlier implementation, `run_tool` dispatched tools through conditional branches: if the name was `read_document`, it read a file; if the name was `search_web`, it searched the web. Adding a save operation could mean adding another branch while also adding a matching definition to `TOOLS`. As the number of tools grows, maintaining two separate places quickly invites omissions and drift.

A cleaner design stores tool descriptions and executable functions together in a single tool registry, indexed by name alongside each tool's purpose, parameter schema, and handler function. Before calling the model, the program generates tool definitions from the registry. After receiving a model request, it looks up the handler by name, validates the arguments, and executes it. Adding a tool then requires updating only one registration point.

Figure 2-1 illustrates how these components collaborate. The tool registry supplies tool definitions to the model and function entry points to the tool executor, while the loop relays requests and results between them. Adding a new tool requires only implementing the function and registering it—no new conditional branches in the loop.

![The tool registry provides tool descriptions required by the model and function entry points required by the executor](../../assets/chapter02/zh/02-01_Harness%E4%B8%8E%E5%B7%A5%E5%85%B7%E7%99%BB%E8%AE%B0-76f582fa.svg)

<em>Figure 2-1 The loop and tool components inside the Harness. The registry stores descriptions, parameter rules, and functions; the model receives tool definitions while the executor invokes the underlying functions.</em>

### 2.1.3 Integrating Capabilities and Organizing Inputs

Beyond dispatching tools, the Harness also organizes what the model receives on each call. The current program places conversation history and tool results together in `messages` and sends them to the model. This chapter focuses on refining tool descriptions, execution entry points, and result feedback; input filtering for long conversations, document retrieval, and memory mechanisms are developed in subsequent chapters.

The capabilities introduced in this chapter are independent of one another and can be plugged in on demand. The save tool lets the assistant write an itinerary file, MCP lets it call a map query exposed by an external service, and a Skill brings planning instructions into model input when needed. All of them share the same execution loop, and enabling any one capability does not require enabling the others.

This chapter's codebase evolves directly from Chapter 1: `loop.py` retains the agent loop, `model_client.py` handles model requests, `registry.py` manages the tool registry, and `harness.py` assembles the capabilities. Across the experiments in this chapter, these components attach progressively to the same Travel Assistant so each tool request can be traced cleanly to its handler function.

## 2.2 Tool Interfaces and Invocation

### 2.2.1 Tool Inputs and Results

`read_document` and `search_web` are already wired into the loop. Adding a new tool likewise requires giving the model a name, description, and parameter specification, along with a backing function for the executor. The next question is what a clear tool specification must contain so the model can judge when to call it, what arguments to pass, and how to use the returned result to decide the next step.<sup>[1]</sup>

For saving an itinerary, simply saying "save file" is far from enough. The model also needs to know where the file is saved, what content should be passed, and under what conditions overwriting is allowed. Likewise, the program must return clear outcomes so the assistant can distinguish a successful write from a rejected request.

Unlike read-only operations, saving modifies an existing file and must therefore constrain what can be changed. This example permits saving only `itinerary.md` inside the current run directory and requires the save request to include the content version previously read, preventing stale plans from accidentally overwriting a newer itinerary.

Return values must likewise preserve the information needed for subsequent steps. Reading the itinerary returns the body text and its content version, while saving returns a success flag, file name, and the new version after writing. From that output, the model can read back to verify or adjust its actions if a conflict occurs.

### 2.2.2 Parameter Rules and Execution Preconditions

Parameter requirements can be expressed in JSON Schema as rules the program can verify automatically, defining fields, types, and value constraints. For example, reading a document accepts only a single non-empty string parameter named `name`:

```python
parameters = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "minLength": 1},
    },
    "required": ["name"],
    "additionalProperties": False,
}
```

Here, `properties` declares fields and their types, `required` marks mandatory fields, and `additionalProperties: False` rejects undeclared extra fields. Note that declaring a field under `properties` does not automatically make it required.<sup>[2]</sup> This schema both informs the model and powers automatic validation once a request arrives.

Passing schema validation, however, does not mean a request is safe to execute. Both `{"name": "A.md"}` and `{"name": "../.env"}` are structurally valid non-empty strings, yet the second escapes the permitted documents directory. Schema checks only parameter shape; `read_document` itself must still verify that the target path stays within the allowed directory. A tool's real constraints cannot live solely in prose descriptions—they must be enforced inside the handler function.

Similarly, even when the version field in a save request is a valid string, it may already be stale. Suppose the user manually edits the file after the assistant reads the itinerary; the executor must reject an overwrite based on the old version. Type checking cannot catch such issues—the handler must inspect the current file and compare versions.

Figure 2-2 contrasts the unchanged and modified cases. A write request carries the version obtained during reading; the executor compares it against the file's current version and writes only when the two match.

![Compare the read version against the current version before saving; write if they match, or reject and re-read if they differ](../../assets/chapter02/zh/02-02_%E7%89%88%E6%9C%AC%E6%A3%80%E6%9F%A5%E4%B8%8E%E5%86%99%E5%85%A5-74689a8d.svg)

<em>Figure 2-2 Version check and write. The file is saved only when the expected version matches the current version. This example protects the compare-and-write sequence with an in-process lock and does not provide cross-process concurrency guarantees; after a conflict, the caller must re-read before modifying.</em>

Furthermore, the version check and the write must be protected together as a single unit so another operation cannot alter the file in the gap between check and write. Section 2.3 implements this mechanism and examines how to re-read and merge changes when a version conflict occurs.

### 2.2.3 Tool Registration and Unified Execution

We now consolidate tool descriptions, parameter schemas, and handler functions into a single tool registry. `ToolRegistry` in `registry.py` registers tools via `add`, generates model-facing descriptions via `definitions`, and handles incoming requests uniformly via `execute`. The executor first enforces the call budget, then validates the request and dispatches to the matching handler:

```python
def execute(self, call):
    if self.calls >= self.max_tools:
        raise RuntimeError("已达到调用上限")  # Stop the loop and execute no further tools
    self.calls += 1
    try:
        name, arguments = parse_call(call)
        _, schema, handler = self.tools[name]  # Unregistered tool names raise an error
        validate(arguments, schema)
        result = handler(**arguments)       # Handler enforces path, version, and other preconditions
    except InvalidRequest:
        result = error("请按工具说明修正名称或参数")
    except Exception:
        result = error("执行失败，请检查连接或回读结果")
    return serialize(result)                # Return result so the model can continue deciding
```

`add` records a tool's description, parameter schema, and handler under its name without executing it immediately. `definitions` extracts names, descriptions, and schemas to produce the tool definitions required by the model API, while keeping the callable Python functions internal to the program rather than sending them to the model.

When a request arrives, `execute` parses the arguments and checks required fields and data types, invoking the handler only after validation succeeds. Domain-specific checks—such as path containment and file version matching—remain inside the handler itself.

Document reading and web search keep their existing functions. With the registry in place, adding a capability only requires registering its specification and handler; `run_tool` in the loop is replaced directly by `registry.execute`, eliminating per-tool conditional branches.

This executor already enforces a total tool-call budget and converts parameter errors and runtime exceptions into structured feedback, but it does not yet define distinct recovery strategies for different failure classes. In particular, when a write raises an exception, one cannot assume from the error alone that the file remained untouched. The execution recovery subsections below examine these cases in detail.

Registration determines where a request is dispatched. Once an operation finishes, its result must also be matched accurately back to the originating request so the model knows on the next turn what just happened. Let us trace how a single call's result returns.

### 2.2.4 Correlating Requests and Results

When planning a trip, the assistant needs to read travel preferences from `A.md` and trip constraints from `B.md`. Both requests call the same tool, yet each returned payload must correspond to the right call. Taking the read of `A.md` as an example, in the Chat Completions API this tool request takes the form:

```json
{
  "id": "call_read_1",
  "type": "function",
  "function": {
    "name": "read_document",
    "arguments": "{\"name\":\"A.md\"}"
  }
}
```

Here, `name` points to a tool in the registry, `arguments` is a JSON string to be parsed, and `id` uniquely identifies this call. Even when `read_document` is called twice in the same model reply, reading `A.md` and reading `B.md` each receive distinct identifiers so their results match the right requests. Exact field shapes follow the target model API specification.<sup>[3]</sup>

After executing the request, the program wraps the outcome in a `tool` message. Below, `call` is the original request and `registry` is the populated tool executor:

```python
result = registry.execute(call)
reply = {
    "role": "tool",
    "tool_call_id": call["id"],  # Match the original request instead of generating a new ID
    "content": result,
}
```

`content` holds the read payload or error message, while `tool_call_id` reuses `call_read_1` from the request to link the result back to it. That correlation lets the model distinguish which payload holds travel preferences and which holds trip constraints. When parallel execution is introduced later, even if tools finish out of order, results must always be matched by call ID rather than assumed by return order.

Figure 2-3 unfolds this read flow. When arguments fail validation, the executor returns an error directly; only valid requests reach the underlying function. Regardless of which branch runs, the returned message carries the original request's call ID back to the model.

![The read request for A.md passes validation into the handler, and either a success or error result is correlated with call_read_1](../../assets/chapter02/zh/03_%E8%AF%BB%E5%8F%96%E8%AF%B7%E6%B1%82%E4%B8%8E%E5%8F%8D%E9%A6%88-a36d9619.svg)

<em>Figure 2-3 Read request and feedback. When validation fails, file reading is skipped; the read handler itself may also return path or file errors. Regardless of the path taken, the returned message carries the original request's call ID.</em>

The executor must also wait until the full request has arrived before validating and executing it. This chapter's program fetches the complete model reply, checks that output was not truncated by a length limit, and only then parses tool arguments. If streaming is adopted later, execution must likewise wait until the function name and full arguments have been received, rather than starting a write the moment `save_plan` appears in the stream.<sup>[3]</sup>

Multiple requests in a single reply are not always safe to run concurrently either. Reading `A.md` and `B.md` is typically independent, whereas saving and reading back have a strict ordering dependency, and two concurrent writes to the same file contend for the same resource. The current loop executes calls sequentially; orchestrating parallel calls is covered in Chapter 6.

### 2.2.5 Execution Status and Actionable Feedback

During execution, a model saying "next I will save the itinerary" is only an intention, emitting a `save_plan` request is the action, and only after the file is actually written and its result returned do we have verified evidence of execution. Tool feedback should therefore report confirmed facts accurately: return the file body on a successful read, explain the reason when a path is rejected, and advise re-reading on a version conflict. Structured fields assist programmatic handling, while concise text helps the model choose its next action.

For example, when the itinerary file's version has changed, the save tool returns:

```json
{
  "ok": false,
  "error": "version_conflict",
  "message": "The itinerary has changed; please read it again before modifying."
}
```

This feedback both reports that the write failed the version check and indicates how to retrieve the latest state, making it far more useful for subsequent decisions than a generic "save failed." Return payloads should be designed around what the caller needs to do next, avoiding raw internal stack traces or large dumps of irrelevant detail.<sup>[1]</sup>

Another common case is when a tool actually executes, yet the caller never receives the response—for instance, the server finishes writing the itinerary but the connection drops before the response returns. A timeout must not be equated directly with a failed write; instead, the caller should first query or read back to verify actual state, a topic explored further in Section 2.3.<sup>[4]</sup>

Tool outputs should also make clear what scope the returned content covers. Web search returns titles, URLs, and length-limited snippets, meaning the model sees search summaries rather than full web pages. The absence of a detail in a snippet therefore does not prove the source page lacks that detail.

If a later judgment truly requires full text, a dedicated page-reading tool can be added. When a single result is too long, the program can save the complete output first and return a preview along with a handle to read more. Saving must occur before truncation, and the read-back tool must actually have access to that file; returning a bare path string does not automatically expose the full text to the model.

## 2.3 Tool Execution and Recovery

An itinerary written inside a model reply is not yet a locally saved file. To deliver the file reliably, the assistant must first invoke the save tool to write the content and then read it back to verify what is actually on disk. This flow ties tool registration, argument validation, and result feedback into a complete execution path.

### 2.3.1 Saving and Reading Back the Itinerary

`read_plan` and `save_plan` in `plan_tools.py` handle reading and saving the itinerary. Both share a content-versioning scheme: whichever version is obtained on read must be submitted on save. The version check and the write must run under the same lock so another save call in the same process cannot interleave between them:

```python
def save_plan(name, text, expected_version):
    path = allowed_path(name)                # Allow only the current task's itinerary file
    with plan_lock:
        current = snapshot(path)
        if current["version"] != expected_version:
            return error("version_conflict")
        temporary = write_temp(path, text)
        replace(temporary, path)             # Replace target only after full write completes
        return snapshot(path)

def read_plan(name):
    with plan_lock:
        return snapshot(allowed_path(name))  # Return empty text and version "missing" if absent
```

The current run directory is bound in advance by `register_plan_tools`, so the model never needs to supply an absolute local path. The tool still checks the file name internally and permits access only to the current task's itinerary file.

`snapshot` computes a content identifier (a hash) from the file body as its version: identical content yields the same identifier, and any change invalidates the old version. When the file does not yet exist, it returns `missing` for the initial write. Note that this identifier indicates whether content has changed, not how many times it has been edited.

Inside the lock, `save_plan` verifies the version and writes cleanly: it writes the full content to a temporary file first and then replaces the target file. This lock protects only concurrent calls within the same process and cannot stop another process or an external editor from modifying the file simultaneously. Temporary-file replacement avoids leaving half-written files after ordinary write interruptions, whereas cross-process coordination and power-loss durability require separate handling.

Registering read and save separately allows the model to combine them flexibly as the task requires. Both tools stay focused on file I/O, leaving capabilities such as route lookup to separate modules introduced later.

In Experiment 2-1, you can trace a request through `ToolRegistry.execute` into `save_plan` and observe parameter validation, version comparison, and actual disk writes in sequence. Calling `read_plan` after saving confirms what ultimately landed in the file.

With saving and read-back designed, the next step is connecting them back to the agent loop so the model can choose operations autonomously for the task.

### 2.3.2 Reconnecting to the Loop and Running

`create_registry` in `harness.py` registers search and itinerary tools first, then attaches document reading. Only the tool set changes; the agent loop preserves its exact execution order:

```python
def create_registry():
    registry = ToolRegistry()
    register_search(registry, max_searches=4)
    register_plan_tools(registry)
    return registry

registry = create_registry()
register_documents(registry)
agent_loop(messages, model, registry.execute)  # Pass registry.definitions() when calling model
```

The model now has four callable tools: document reading, web search, itinerary reading, and itinerary saving. Reconnecting to the loop changes only two entry points: model calls receive `registry.definitions()` instead of a hard-coded tool list, and `agent_loop` receives `registry.execute` as its tool executor. The loop implementation itself remains untouched. Complete model-calling and startup code is assembled in the companion [Travel Assistant program](../../../code/chapter02/travel_assistant/README.md).

Next, let the assistant plan the two-day Hangzhou trip: read the preferences and constraints, search for needed information, save the plan to `itinerary.md`, and read it back to verify. This is the default task in the companion program. After configuring services according to the [Setup Guide](../../../code/chapter02/travel_assistant/README.md), run from the example directory:

```bash
python run.py
```

On startup, the program prints the current output directory. After the run finishes, open `itinerary.md` first to verify that the plan was actually written to disk, then check the two-day schedule, return time, budget, and source links item by item. `answer.md` stores the final reply. Remember that seeing "saved" in the reply is no substitute for inspecting the actual file.

Next, inspect the tool requests and responses in `messages.json`: the initial `read_plan` call should return version `missing`, the save request should submit that version, and the subsequent read-back should return the written text. Because the model chooses the specific queries and action sequence while tools enforce validation and I/O, exact wording and search order may vary across runs.

The baseline version can now retrieve information and deliver a file. Next, we use the same tools to test two common failure scenarios: requests based on stale state, and operations that succeeded even though no response came back.

### 2.3.3 Validation Conditions and Actual Updates

Parameter validation answers "does the request match the interface contract," whereas version checking answers "is the basis for this edit still current." Even when both checks pass, the written content must still be checked against the user's requirements. Saving a revised itinerary after re-reading the latest version passes the version check cleanly, yet if the new draft omits the return time, the deliverable is still defective.

> <strong>[Experiment 2-1: Parameter Validation and Version Conflicts.](../../../code/chapter02/2-1_validation_update/README.md)</strong>
>
> Using the assistant's itinerary tools, submit in sequence a malformed body, an edit based on a stale version, and a merged update created after re-reading. Why can a request with valid parameter syntax still be rejected?
>
> Inspect the actual file to verify whether invalid requests wrote anything and whether the merged update preserved the return requirement added earlier by the user. This experiment uses the exact same registry and save function as the assistant.
>
> See the companion [Experiment Guide](../../../code/chapter02/2-1_validation_update/README.md) for environment setup, run steps, and inspection instructions.

### 2.3.4 Choosing the Next Step from Errors

When a tool call does not yield the expected result, the first step is identifying why. Schema violations call for fixing the request, itinerary version conflicts call for re-reading the latest content, and transient service outages call for retrying later. If the file saved cleanly but missed an entire day of the itinerary, that is a content defect requiring a revised draft—resending the same payload will not supply the missing day.

When an external service is temporarily unavailable, wait intervals can grow progressively with slight jitter across clients so a flood of requests does not retry at the exact same instant.<sup>[5]</sup> Still, how long to wait before retrying and whether an operation is safe to repeat are two separate questions, and both retry count and total wait time must be bounded.

When the outcome is unknown, obtain reliable evidence of execution first. Reading back a file after a remote save times out may reveal that the write already took effect. If the server updates with brief propagation delay, an initial read showing no change may not prove nothing happened either. Reliable recovery therefore relies on the query, deduplication, and consistency guarantees actually offered by the server.<sup>[4]</sup> Local files can be read back and version-checked directly, while remote services require using whatever inspection and recovery endpoints they expose.

The same timeout feedback can mask two completely different underlying states. Figure 2-4 illustrates this with "increment counter by 5": when the request never reaches the server, the counter remains 0; when the response is lost after commit, the counter is already 5. From the timeout alone, the caller cannot tell the two apart and must inspect the actual state before deciding whether to retry.

![Both a request to increment the counter that never arrives and a response lost after commit appear as a timeout to the caller, yet the actual counter is 0 versus 5](../../assets/chapter02/zh/02-04_%E6%9C%AA%E7%9F%A5%E7%BB%93%E6%9E%9C%E4%B8%8E%E6%81%A2%E5%A4%8D-9f4e7b52.svg)

<em>Figure 2-4 Timeouts and actual execution outcomes. Both scenarios start with a counter of 0 and request an increment of 5. Crosses mark dropped requests or responses, and dashed lines denote undelivered transmissions. The timeout observed by the caller does not prove that no modification occurred.</em>

### 2.3.5 Idempotency and Operation Identity

Setting a value to 5 produces 5 even when executed repeatedly, whereas adding 5 twice adds it an extra time. The first operation is <strong>idempotent</strong>: executing it multiple times produces the same intended effect as executing it once. Before retrying any operation, we must determine which category it belongs to, rather than assuming safety just because return text looks similar.

For operations that are not naturally safe to repeat, the caller can supply an <strong>idempotency key</strong> so the server recognizes retries of the same logical operation and returns the previously stored result. An idempotency key differs from `tool_call_id` in model messages: `tool_call_id` correlates a single tool request with its reply, whereas an idempotency key represents the same logical operation across multiple retries. The server must genuinely record and check the key; otherwise it is merely an inert string.<sup>[4]</sup>

Deduplication records must also stay consistent with the underlying state mutation. If the server mutates data before recording the key, a crash in between allows a retry to apply the mutation twice. If it records the key before mutating data, a crash can leave a "completed" marker with no actual state change. Within a single database, both the mutation and the deduplication record can commit inside one transaction. The key's scope, retention window, and behavior when parameters differ must also be defined explicitly by the server.<sup>[4]</sup>

> <strong>[Experiment 2-2: Unknown Outcomes and Read-Back Recovery.](../../../code/chapter02/2-2_result_recovery/README.md)</strong>
>
> Let the itinerary tool actually save the file, then intentionally drop its returned result. Compare retrying with the original arguments against reading back first: when the first call reported failure, had the file actually been saved?
>
> Move the fault to occur before saving and observe why similar failure feedback corresponds to opposite file states. Read-back confirms local file contents, but it cannot substitute for idempotent operations in external services such as payments or shipping.
>
> See the companion [Experiment Guide](../../../code/chapter02/2-2_result_recovery/README.md) for environment setup, run steps, and inspection instructions.

Recovery in this chapter operates at the granularity of individual tool calls. If the entire process crashes unexpectedly, the system also needs to persist task progress and check which operations already took effect on restart, rather than equating a process restart with re-running every operation from scratch.

With tool inputs, execution, and recovery boundaries clearly defined, the same loop can now connect to external capabilities provided by separate programs.

## 2.4 MCP and Capability Integration

### 2.4.1 MCP and Standardized Integration

All tools implemented so far run inside the same process as the assistant and are called directly after registration. Querying maps, however, requires talking to an external map service: assembling parameters in its expected format, parsing its responses, and adapting them into something the assistant can use. Connecting calendars, databases, or other services involves the same integration work. If every assistant had to write bespoke glue code for every service, duplicated effort would multiply rapidly as services grow.

<strong>MCP</strong> is an open protocol connecting AI applications with external capabilities and data. It standardizes how an application discovers what a service offers, how it formats requests, and how it receives responses. A map provider can expose route-lookup tools via MCP so any MCP-compatible assistant can fetch tool definitions and invoke them through one uniform mechanism, while route computation stays encapsulated inside the map service itself.<sup>[6]</sup>

Note that MCP standardizes the transport and interface layer; each domain service still keeps its own parameters and constraints. Route queries require origins and destinations, calendar lookups require time ranges, and external services commonly require API keys and permissions. MCP eliminates repetitive connection and message-parsing boilerplate, but it does not replace domain requirements. Local functions can still be registered directly; introducing this protocol layer pays off when sharing capabilities across programs or reusing existing services.

An MCP server can expose three kinds of primitives, each with a distinct role:<sup>[6]</sup>

- <strong>Tools</strong>: executable operations that can be requested, such as looking up a walking route between two places; tool definitions inform the application of their purpose and parameters.
- <strong>Resources</strong>: readable data, such as a travel document or calendar entries, which the application retrieves and decides how to place into model input.
- <strong>Prompts</strong>: reusable message templates—for instance, filling in destination and trip length to produce planning instructions—for user selection or application presentation.

These three primitives correspond to operations, data, and task templates, and a server may implement only a subset of them. This section follows the existing tool loop by integrating Tools: first wrapping document reading as a callable MCP tool, then connecting a map service. Although file contents could also be exposed via Resources, doing so requires separate resource-reading and context-assembly entry points and should not be conflated with Tools.

Function Calling in a model API and MCP sit at different points in the call chain. Function Calling lets the model emit a structured request stating which tool to invoke and with what arguments; MCP lets the application forward that request to another program for execution and retrieve the outcome. Even after the model requests a route lookup, the assistant application still decides whether to permit it, which server to call, and how to deliver the result back to the model.<sup>[3,6]</sup>

### 2.4.2 Communication Architecture and Service Wrapping

Tracing a single document read reveals three cooperating roles. The Travel Assistant is the <strong>host</strong>, managing model calls, tool visibility, and result assembly. The component inside the assistant speaking the MCP protocol is the <strong>client</strong>, and the independent program providing document-reading capability is the <strong>server</strong>. A server may run as a separate local process or on a remote machine—"server" describes its architectural role rather than implying a remote cloud host.<sup>[6]</sup>

One assistant can connect to multiple servers at once, typically maintaining each connection through a dedicated client instance. Document reading and map queries can therefore plug in independently while continuing to share the same agent loop. Each server only processes the call arguments it receives and never needs access to the assistant's full conversation history.

Figure 2-5 divides connection and usage into two phases: first fetching tool definitions and registering them, then invoking tools at runtime when requested by the model. The first phase informs the model which tools exist; only the second actually triggers document reading.

![The host fetches document tool definitions via the client and invokes the server's read handler](../../assets/chapter02/zh/02-05_MCP%E8%B5%84%E6%96%99%E6%9C%8D%E5%8A%A1%E6%8E%A5%E5%85%A5-75fbb12d.svg)

<em>Figure 2-5 Connecting a document service via MCP. The upper path fetches definitions and registers them after connecting; the lower path invokes tools at runtime. The client boxes on both rows represent the same connection acting in two phases.</em>

We begin by moving the existing document-reading function onto the server side. The MCP Python SDK handles the underlying protocol mechanics, and `FastMCP` lets ordinary Python functions be published directly as server tools. In `plugins/documents_server.py`, `read_local` references the original document-reading function, and a decorator exposes it on the server:

```python
server = FastMCP("travel-documents")

@server.tool()
def read_document(name: str) -> dict:
    """按相对路径读取允许访问的旅行资料。"""
    return read_local(name)
```

`@server.tool()` automatically generates the tool definition from the function's type annotations and docstring. Actual reading still delegates to the original function, so directory confinement and path validation remain fully active.

Here we use `stdio` as the transport, exchanging protocol messages over the server process's standard input and standard output. The client spawns the server process, and both sides communicate using the SDK's protocol implementation. Because standard output carries protocol traffic, the server must not print stray logs there. When connecting to a remote service, HTTP transport can be used instead, while the host side follows the same discovery, invocation, and result-forwarding steps.<sup>[7]</sup>

### 2.4.3 Registering and Integrating Server Tools

After starting the server process, the client initializes the session to agree on protocol version and capabilities, then requests the tool list. Each entry's name, description, and parameter schema map directly to our tool registry; the only difference is that the registered handler sends a call through the client to the server instead of invoking a local Python function directly.<sup>[6]</sup>

When the model later emits `read_document(name="A.md")`, the executor locates that registered entry, the client forwards the tool name and arguments to the document server, the server reads the file and replies, and the host wraps the response into the matching `tool` message for the next model turn—fitting seamlessly back into the existing agent loop.

`plugins/mcp_bridge.py` manages connection lifecycle, tool registration, and result translation. The connection must stay open across the entire agent loop until all tool calls finish:

```python
with start_document_server() as transport:
    with connect_mcp(transport) as session:
        session.initialize()
        for tool in list_all_tools(session):  # Collect all pages of the tool list
            registry.add(tool.name, tool.description, tool.inputSchema,
                         remote_handler(session, tool.name))
        agent_loop(messages, model, registry.execute)  # Keep session open during calls
# Release session and server process when exiting the context
```

At the protocol level, `tools/list` retrieves tool definitions and `tools/call` executes a tool. The Python SDK exposes `list_tools` and `call_tool`, and `list_all_tools` above paginates through every page to collect the full tool list. `registry.add` belongs to the assistant's own registry and wires remote execution into the loop. Crucially, finishing registration does not mean the connection can be closed—every subsequent call reuses that live session.<sup>[6,7]</sup>

When the server returns a response, the bridge checks the `isError` flag first and prefers structured output from `structuredContent` before handing the result back to the registry and agent loop. Fetching tool definitions, keeping the transport healthy, and successfully reading a file are three separate stages; a failure in any stage must never be silently replaced with empty content.

### 2.4.4 Connecting a Map Service

Next, we let the assistant answer "how to walk from Longxiangqiao to Broken Bridge" so the itinerary incorporates real route data. Such lookups usually take two steps: first pinpoint both locations, then query walking distance and estimated duration between them. A map service exposes place search and route planning as standard tools so the assistant does not maintain road data itself; this chapter's companion implementation retrieves this data through the official Amap (Gaode) MCP service.<sup>[8]</sup>

Because the remote map server is already hosted, `plugins/maps.py` simply connects over HTTP. Its initialization, registration, and invocation flow mirrors the local document server:

```python
with connect_map_service(config) as session:
    session.initialize()
    for tool in list_all_tools(session):     # Keep reading until no next page remains
        if tool.name in required_map_tools:
            register_remote(registry, session, tool)
    agent_loop(messages, model, registry.execute)      # Route results return to the same loop
```

`register_remote` registers only the tools needed for this task: place search, place details, geocoding, and walking directions. Each wrapper passes model arguments to `session.call_tool` and feeds the outcome back to the loop; the full implementation also handles tool-list pagination and request timeouts. Once registered, remote map tools and local file tools share the exact same invocation interface.

In practice, the assistant typically searches by place name, fetches details using the returned place ID, and plans routes from the verified coordinates. Because a single name may match the attraction itself, an entrance gate, or a nearby parking lot, the location must be verified rather than blindly taking the first search hit. Once route metrics return, the model uses them to refine and save the itinerary.

> <strong>[Experiment 2-3: Querying Real Routes via MCP.](../../../code/chapter02/2-3_mcp_connection/README.md)</strong>
>
> Starting from Hangzhou Longxiangqiao Metro Station, travel sequentially to Broken Bridge in Melting Snow (Duanqiao Canxue) and Autumn Moon over the Calm Lake (Pinghu Qiuyue). Have the assistant verify exact locations and query both walking segments, report each segment's distance, estimated duration, and total distance, and save the itinerary.
>
> Verify which locations were actually matched before tracing how route results enter the final plan. Replace one stop with a destination of your own and observe whether the assistant issues fresh lookups. Estimated walking times exclude sightseeing, queues, and walking inside scenic areas.
>
> See the companion [Experiment Guide](../../../code/chapter02/2-3_mcp_connection/README.md) for service configuration, run steps, and inspection instructions.

## 2.5 Agent Skills and Organizing Capabilities

### 2.5.1 Tools and Operational Guidance

Tools give the assistant the ability to perform concrete actions, yet they do not necessarily explain how to organize a class of tasks methodically. Even with reading, search, and save tools available, the assistant still needs to know when to verify constraints, how to handle unconfirmed items, and what to check after saving.

One could write all of these procedures directly into the system prompt, yet piling detailed instructions for every task type together forces every model call to carry large amounts of irrelevant text. A cleaner approach stores task-specific procedures separately and loads them only when needed, making them easier to maintain by category and reuse across tasks.

An <strong>Agent Skill</strong>—hereafter called a Skill—is an open format for organizing task guidance and supporting assets. A Skill takes the form of a standalone directory whose core file `SKILL.md` explains what tasks it applies to and what steps to follow, optionally accompanied by scripts, reference materials, and templates. At its core, it packages proven methodology for a class of tasks into readable material loaded into model context on demand.<sup>[9]</sup>

For example, map MCP tools return route data, while an itinerary Skill guides the assistant to confirm endpoints first, query segment by segment, and sum the total distance. Mentioning a tool name inside Skill prose does not automatically provide that tool—the runtime program must still supply the capability. MCP addresses how external services connect; a Skill addresses how to orchestrate capabilities once available. The two complement each other cleanly.

At the top of `SKILL.md`, `name` and `description` help determine whether the guidance is relevant, while the body lays out concrete steps. The travel Skill below gathers the walking-route verification workflow into a single file:

```text
---
name: travel-plan
description: Organize a travel plan, check walking distances, return constraints, and sources, then save and read back after edits.
---

# Travel Plan Organization

1. Gather user-confirmed requirements from the current conversation and call read_plan to inspect any existing itinerary; do not attempt to read nonexistent user document files, and clarify must-keep stops, return time, and walking limits.
2. When map tools are available, confirm the city and coordinates of similarly named places first, then query walking routes segment by segment. Mark unqueried distances as unknown and never substitute straight-line distances.
3. List each segment's origin, destination, distance, and estimated duration, then sum using consistent units. Note that routes exclude internal attraction walking, queues, and dwell time.
4. If total distance exceeds the limit, propose removing stops or shortening the route. Re-query the revised route and preserve both before-and-after figures; if must-keep stops make the limit impossible, explain the conflict and ask the user to choose.
5. Without map tools, organize only verified evidence and never fabricate distances or claim routes were checked. Opening hours, ticket prices, and reservations must be checked separately.
6. Read the itinerary version before writing, save to itinerary.md, and read back to verify constraints, sources, and items pending confirmation. On a version conflict, re-read rather than overwriting blindly.
```

This guidance does not hard-code a single trip; it distills general practices for reading constraints, separating verified facts from estimates, saving, and verifying, while the user task supplies specific destinations, dates, and budgets. Tools execute; Skills guide execution. Writing "read back" in a text file does not automatically trigger the read function.

### 2.5.2 Progressive Loading and Actual Adoption

Exposing only a Skill's name and brief description first, reading the full instructions only when relevant, and loading supporting references only when deeper detail is required avoids flooding every call with full documentation. This <strong>progressive loading</strong> pattern controls when information enters context.<sup>[9]</sup> Figure 2-6 shows the model loading guidance and then continuing to issue tool requests.

![The model loads the itinerary guide on demand, guidance enters subsequent inputs, and actual actions still execute through tool requests](../../assets/chapter02/zh/05_Skill%E5%8A%A0%E8%BD%BD%E4%B8%8E%E9%87%87%E7%94%A8-c3b7edf0.svg)

<em>Figure 2-6 Loading and adopting a Skill. After reading SKILL.md, the guidance enters the next turn's input as a tool result. The model chooses subsequent actions accordingly, while the executor still checks actual requests; loading the file itself does not automatically save or read back the itinerary.</em>

`plugins/skill.py` starts by connecting a single known Skill without yet introducing generic directory search. Its loading structure is:

```python
def register_skill(registry):
    registry.add("load_skill", description, schema, load_skill)
    return skill_summary                     # Expose only name and purpose upfront

def load_skill():
    return read_text("travel-plan/SKILL.md")  # Return full instructions as a tool result
```

`register_skill` returns a concise summary added to the system message by the Harness. When the model judges that the guidance applies, it issues a `load_skill` request; the executor reads the file and returns the full body as a tool result for the next turn. Notice that it shares the exact same tool registry as local file tools and MCP tools.

When evaluating real-world impact, loading and adoption must be examined separately. Seeing the Skill body in `messages.json` only proves that the model retrieved the instructions; whether it actually read back the file and verified sources must be confirmed from subsequent tool calls and the saved output. The loader itself does not enforce prose instructions—hard guarantees like version checks must still be enforced in code inside tool handlers.

Skill procedures should also match the task at hand. Merging duplicate notes makes sense when summarizing a routine trip, yet if the user asks to preserve a passage verbatim, the assistant should not condense it unilaterally. Concise descriptions help the model decide whether to load a Skill, full instructions should state applicability boundaries, and the model still exercises judgment against the active request.

Nor does operational guidance grant new permissions. Even if a Skill instructs editing a file, the executor still enforces path restrictions and version checks. Editing the Skill file on disk affects future loads only; it does not retroactively replace text already sent to the model earlier in the conversation. Thus, the loader governs how guidance is fetched, while input assembly still decides whether later turns keep it in context. Chapter 3 examines retaining, pruning, and re-reading context in detail.

### 2.5.3 Composing Capabilities and Running

File tools, MCP servers, and Skills can all be combined flexibly via configuration. `assemble` in `harness.py` wires them together so every component shares one single loop instead of spawning separate loops:

```python
with managed_connections() as connections:
    registry = create_registry()
    if config.skill:
        add_system_hint(register_skill(registry))
    if config.mcp:
        connect_documents(connections, registry)
    else:
        register_documents(registry)
    if config.maps:
        connect_maps(connections, registry)
    agent_loop(messages, model, registry.execute)  # All capabilities share one loop
# Release all open connections cleanly once the task ends
```

As shown above, document MCP swaps out the local read entry point, the maps plugin adds place and route tools, and the Skill supplies task methodology. Because their integration points do not collide, they can be enabled individually or in any combination.

`run.py` loads configuration and launches the full assistant, while `assemble` releases all external connections once the run completes. Experiment 2-4 uses this exact assembly code to test whether enabling a Skill changes the assistant's concrete actions.

Keeping the baseline configuration unchanged, you can run `python run.py --mcp` and `python run.py --skill` separately, or enable both together:

```bash
python run.py --mcp --skill
```

With both enabled, Skill instructions enter model input via tool results, document requests travel over MCP to the server, and itinerary writes still execute through local tools. The two extensions stay decoupled—neither imports the other, nor maintains its own loop. When inspecting a run, verify from the recorded tool calls that they were actually invoked rather than inferring behavior from CLI flags alone.

To query real walking routes at the same time, simply add `--maps`. Experiment 2-4 enables map capability in both comparison runs and varies only whether the Skill is offered, testing whether methodological guidance measurably changes distance checks and route adjustments.

> <strong>[Experiment 2-4: Checking a Walking Itinerary with a Skill.](../../../code/chapter02/2-4_skill_adoption/README.md)</strong>
>
> Reuse the Experiment 2-3 route from Longxiangqiao through Broken Bridge in Melting Snow to Autumn Moon over the Calm Lake, add a "3 km walking limit," and run both without the Skill and with on-demand Skill loading. Compare whether the assistant queries each segment's distance, checks the total, and re-verifies an adjusted route when the limit is exceeded.
>
> Inspect the saved itinerary first, then examine the tool trace. Seeing `load_skill` proves only that the guide was fetched; adoption must be judged from actual artifacts. Both runs may satisfy the constraints, so do not assume loading a Skill is automatically superior.
>
> See the companion [Experiment Guide](../../../code/chapter02/2-4_skill_adoption/README.md) for run steps and how to modify the guidance file.

## 2.6 Tool Selection and Composition

Once tools and operational guidance are wired in, two design trade-offs remain: how much work a single tool call should encapsulate, and which tools should be exposed to the model on each call. The first governs where the model intervenes to make judgments; the second directly affects tool-selection accuracy and prompt overhead.

### 2.6.1 Splitting vs. Combining Operations

A single tool call may perform one atomic action or chain several fixed steps together. Splitting save and read-back into two separate tools gives the model room to adapt between steps, whereas combining "save and immediately read back" into one tool lets the program connect them automatically, often saving an intermediate model turn.

Whether to split or combine depends on whether model judgment is needed between steps. Summing itemized budget figures belongs in deterministic code, whereas deciding from search snippets which expenses belong in the budget is better suited to model comprehension. Encapsulating deterministic multi-step sequences inside functions while reserving context-dependent decision points for the model is usually sounder than optimizing blindly for fewer or more tools.<sup>[1]</sup>

Alternatively, a model can generate code that combines tool invocations, filtering, and computation inside a controlled sandbox, returning only the essential result and keeping bulky intermediate data out of context.<sup>[10]</sup> That pattern requires a secure code-execution environment; for now we retain step-by-step tool calls so every request and response remains directly observable.

### 2.6.2 Exposing All Tools vs. On-Demand Discovery

When a system has only a handful of tools, passing every tool definition on every call works well. As the tool set expands, full definitions consume substantial context budget, and similarly named tools can confuse selection. An alternative lists only tool names and brief summaries upfront, loading full parameter schemas after the model selects the tools it needs—the principle behind common tool-discovery mechanisms.<sup>[11]</sup>

For a task like "look up walking routes and save the itinerary," the model first scans the catalog to find place search, walking directions, and itinerary saving tools, then loads their full schemas and invokes them. Crucially, discovering tools does not execute them, and if the save tool is missed during discovery, file delivery still fails. Evaluating on-demand discovery therefore requires checking not only how much shorter the initial prompt becomes, but also whether all needed tools are found and how much extra call overhead discovery introduces.

Tool discovery can sit directly on top of the tool registry as a visibility filter without building a second executor. A `visible` set records which tools have been loaded; `definitions()` returns full definitions only for those tools, and execution checks whether the requested tool is currently visible. When `visible` defaults to `None`, all tools remain exposed, preserving full compatibility with earlier runs.

In `plugins/discovery.py`, `discover_tools` manages loading while `ToolRegistry` tracks the visible set to filter definitions and validate requests:

```python
visible = {"discover_tools"}            # Expose only the discovery entry point initially

def discover_tools(names=None):
    if not names:
        return tool_catalog()          # Return names and brief purposes first
    visible.update(check_names(names))
    return definitions(names)          # Then return full definitions for selected tools

# Supply only loaded definitions to the model; check visibility on execution too.
```

Calling `discover_tools` with no names returns the full catalog of names and brief purposes; passing a list of names adds them to `visible` and returns their complete schemas. Subsequent actual tool calls still flow through `execute` as before. This layer governs only which tools are exposed to the model; parameter validation and business rules remain enforced by their original modules.

Finally, the tool catalog must stay synchronized with what is actually executable. In this chapter, tool definitions and handlers come from the same registry. When integrating external services, fetch up-to-date definitions promptly and honor server update notifications so the model never constructs invalid calls from stale schemas.<sup>[6]</sup>

> <strong>[Experiment 2-5: On-Demand Discovery of Travel Tools.](../../../code/chapter02/2-5_tool_visibility/README.md)</strong>
>
> Run the same map-routing task twice: once exposing all tool definitions upfront and once exposing only the on-demand discovery entry point. Let the model choose place lookup, walking route, and itinerary save tools on its own, then compare both final artifacts.
>
> Trace the interactions to see whether the on-demand run located all required tools and how many extra discovery and loading steps it took. Verify route accuracy and saved files first, then evaluate cost from actual call counts and API-reported usage—a shorter initial prompt does not automatically mean a cheaper overall run.
>
> See the companion [Experiment Guide](../../../code/chapter02/2-5_tool_visibility/README.md) for environment setup, run steps, and inspection instructions.

## 2.7 Summary

The Harness connects models, tools, and execution environments into a coherent system. Clear tool descriptions help the model construct valid requests, the tool registry dispatches requests to their handlers, the executor validates both parameter schemas and runtime preconditions, and results flow back into the loop via call IDs. Reliable tool execution rests on these links working cleanly together.

MCP provides a standardized way to integrate external capabilities, while Skills package reusable task methodologies. Both can be implemented independently and plugged seamlessly into the same registration and feedback pipeline. When execution fails, distinguishing schema errors, state conflicts, and unknown outcomes—and acting on verifiable facts—keeps recovery grounded.

Building on Chapter 1's loop, this chapter added itinerary saving and read-back and demonstrated how independent capabilities compose. Future extensions follow the same pattern: define interfaces and responsibilities first, wire them into the existing program, and verify behavior against recorded tool requests and output files. As tool results and guidance accumulate across turns, deciding what the model should see on each call becomes the next central design challenge, which Chapter 3 addresses through context management.

## Exercises

1. A tool executor can select handlers using conditional branches or a tool registry. What information must be supplied when adding a new tool, and why does `agent_loop` not need to change?
2. `{"name": "../.env"}` passes the non-empty string schema check, yet why must the document-reading tool still reject it? Where are parameter rules and actual execution preconditions each checked?
3. What distinct problems do `tool_call_id` and an idempotency key solve? Why should retries of an operation not be identified by tool name alone?
4. After adopting MCP, what new stages sit between the model call and the document-reading function? Why must the MCP connection remain open until the agent loop finishes?
5. Does finding the Skill body in `messages.json` prove that the model followed its procedure? What additional tool requests and artifacts should be inspected?
6. How does a version conflict returned by itinerary saving differ from a save-request timeout? In each case, what information should be obtained before taking the next step?
7. What separate problems do the in-process lock and temporary-file replacement in `plan_tools.py` solve? Why do they not provide transactional guarantees across multiple processes?

## References

[1] ANTHROPIC. Writing effective tools for agents — with agents[EB/OL]. (2025-09-11) [2026-09-28]. [https://www.anthropic.com/engineering/writing-tools-for-agents](https://www.anthropic.com/engineering/writing-tools-for-agents).

[2] JSON SCHEMA. Understanding JSON Schema[EB/OL]. [2026-09-28]. [https://json-schema.org/understanding-json-schema/](https://json-schema.org/understanding-json-schema/).

[3] OPENAI. Function calling[EB/OL]. [2026-10-04]. [https://developers.openai.com/api/docs/guides/function-calling](https://developers.openai.com/api/docs/guides/function-calling).

[4] FEATONBY M. Making retries safe with idempotent APIs[EB/OL]. [2026-09-28]. [https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

[5] BROOKER M. Exponential Backoff And Jitter[EB/OL]. (2015-03-04) [2026-09-28]. [https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/).

[6] MODEL CONTEXT PROTOCOL. Model Context Protocol specification: 2025-11-25[EB/OL]. [2026-12-01]. [https://modelcontextprotocol.io/specification/2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25).

[7] MODEL CONTEXT PROTOCOL. MCP Python SDK: v1.26.0[CP/OL]. [2026-12-01]. [https://github.com/modelcontextprotocol/python-sdk/tree/v1.26.0](https://github.com/modelcontextprotocol/python-sdk/tree/v1.26.0).

[8] AMAP OPEN PLATFORM (高德开放平台). MCP Server: Quick Start (MCP Server：快速接入)[EB/OL]. [2026-12-01]. [https://lbs.amap.com/api/mcp-server/gettingstarted](https://lbs.amap.com/api/mcp-server/gettingstarted).

[9] AGENT SKILLS. Agent Skills documentation[EB/OL]. [2026-09-28]. [https://agentskills.io/home](https://agentskills.io/home).

[10] ANTHROPIC. Code execution with MCP: building more efficient agents[EB/OL]. (2025-11-04) [2026-09-28]. [https://www.anthropic.com/engineering/code-execution-with-mcp](https://www.anthropic.com/engineering/code-execution-with-mcp).

[11] ANTHROPIC. Claude API documentation[EB/OL]. [2026-09-28]. [https://platform.claude.com/docs/en/intro](https://platform.claude.com/docs/en/intro).
