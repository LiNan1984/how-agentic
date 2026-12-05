# Chapter 5 Agent Memory

When talking with your personal assistant, you might tell it, "Keep your answers brief and lead with the main point," or "I plan to read for twenty minutes every day." Once you start a new session, should you have to repeat those instructions all over again? And if an arrangement later changes, which conversation should the assistant rely on when answering? A personal assistant built for long-term use must be able to distill past conversations into reliable grounding for future work.

This chapter centers on Feya, a complete personal agent project. You can start by agreeing on a preference with it, then open a brand-new session to verify firsthand whether it truly remembers. Following that concrete interaction thread, we break down and design the three core components of a memory system: what should be recorded when a requirement is first stated, how records should be updated and managed when requirements change, and which exact piece of information should be retrieved before the next reply. Finally, you will design and implement a practical memory feature of your own inside the same assistant.

## 5.1 Building a Memory System for a Personal Assistant

### 5.1.1 First Conversation with Feya

Feya is the companion personal assistant project for this chapter. Once you connect your chosen model API, you can converse with it directly in a desktop or mobile browser. On the mobile interface, a small cloud companion sits alongside the chat area; you can type messages or tap the microphone in a browser that supports speech recognition to talk anytime about a paper you are reading, a coding issue you hit, or a personal plan you just revised.

After a round of conversation, opening the "Memory Drawer" shows what the assistant proposes to remember for you. These items awaiting user confirmation are called <strong>memory candidates</strong>. Next to each candidate, you can expand and inspect the original utterance; click "Keep" if the interpretation is accurate, or discard it and add a clarification if it missed the mark. Even after a memory has been saved, you can correct or disable it at any time. Figure 5-1 illustrates the two core views for chatting and confirming memories.

![Horizontal layout of Feya's chat and memory confirmation interface](../../assets/chapter05/zh/01_Feya%E6%A8%AA%E7%89%88%E5%B1%95%E7%A4%BA-846cb20c.png)

<em>Figure 5-1 Feya's conversation and memory confirmation layout. Chat on the left; inspect candidates alongside original utterances on the right and decide whether to keep them, demonstrated with constructed messages.</em>

Before getting started, follow the companion [First-Run Guide](../../../code/chapter05/feya/FIRST_RUN.md) to install and launch Feya and configure your model connection in Settings. The application runs locally on your computer and requires neither Docker nor a GPU. You can complete a text conversation in a desktop browser first, then connect an Android phone as described in the guide. For your first run, carry out one simple test: tell Feya "Keep your answers brief and lead with the main point," confirm and save the candidate in the Memory Drawer, then open a new everyday session and ask, "How do I want you to answer?"

When asking the question, do not hint that you prefer concise answers. After Feya replies, open the "Memory Used This Turn" panel and check whether that preference actually appears in the list. Even if the model happens to produce a short reply, that alone does not prove it drew on your historical preference; only by seeing that record enter the current input can you confirm that cross-session retrieval truly took place.

### 5.1.2 Feya's Memory System

Figure 5-2 captures this verification process. In a brand-new session, Feya replies "Brief, leading with the main point." Checking the preference record inside "Memory Used This Turn" lets you trace that response cleanly back to the first conversation.

![Actual screenshot of Feya from confirming a preference to reading it in a new session](../../assets/chapter05/zh/02_%E4%B8%80%E6%AC%A1%E7%9C%9F%E5%AE%9E%E7%9A%84%E8%B7%A8%E4%BC%9A%E8%AF%9D%E8%AE%B0%E5%BF%86-43c3458a.png)

<em>Figure 5-2 An actual cross-session memory lookup: after confirming the preference, a new session draws its basis for answering from saved memory.</em>

The new session never restated the preference, yet that preference arrived at the model right alongside the question. Achieving this behavior reliably in your own assistant requires designing three components systematically: how natural-language utterances are structured into well-formed memories, how they are located accurately at the right moment, and how the system improves continuously when organization or retrieval goes wrong.

The first component is <strong>memory representation</strong>. When you say "Keep your answers brief and lead with the main point," the system needs to distill that into a standalone response preference for future use while attaching the original utterance as evidence. If a specific reading plan is involved, the record must also retain the scope of the activity it belongs to. The output of this stage is a memory candidate carrying core content, applicability conditions, and its original source.

The second component is <strong>memory management</strong>. Where should a candidate live once confirmed? When requirements later change, how does a new record supersede the old one? And when a new question arrives, which records should be selected for the model? Feya's baseline architecture stores raw messages separately from organized memories, distinguishes general everyday preferences from activity-specific plans, and maintains both currently active versions and historical versions. When answering, it prioritizes applicable records and falls back to the original utterances whenever details must be checked.

The third component is <strong>memory optimization</strong>. If generated candidates repeatedly drop qualifying conditions, or if saved records routinely fail to surface during retrieval, you need to diagnose and refine the organization and reading methods. The concrete approach is to log the original utterance, the generated candidates, the actual model input, and the final reply, trace along that chain to pinpoint where the fault occurred, and then adjust extraction rules or retrieval strategies accordingly. Note the distinction: memory optimization improves the mechanism by which the system processes information, whereas updating a reading plan from twenty minutes to ten minutes remains a memory management operation.

Figure 5-3 summarizes the overall structure of Feya's memory system, and the remainder of this chapter examines each of the three components in turn.

![Feya's three-part memory design](../../assets/chapter05/zh/05_%E8%AE%B0%E5%BF%86%E7%B3%BB%E7%BB%9F%E7%9A%84%E4%B8%89%E4%B8%AA%E7%BB%84%E6%88%90%E9%83%A8%E5%88%86-88df7243.png)

<em>Figure 5-3 The three components of Feya's memory system and how they connect.</em>

Using a reading plan as an example, Table 5-1 maps each component to its core goal and verification check.

<em>Table 5-1 From memory design to functional checks</em>

| Design Component | Functional and Improvement Goal | How to Check |
| --- | --- | --- |
| Memory Representation (5.2) | Distill the reading plan from the raw utterance, preserving duration and source | Is "plan to read for twenty minutes daily" still recorded as a plan rather than a completed habit? |
| Memory Management (5.3) | Store the plan, update it when requirements change, and expose it to new sessions | After changing to ten minutes, does a new session get the new plan while the old one remains searchable? |
| Memory Optimization (5.4) | Revise organization or retrieval methods based on observed failures | Compare before and after on the same message, then test again on a different plan |

As you read through every design pattern and research method in this chapter, return to these three locations to inspect what actually changed: what the user originally said, what the system stored, and what materials the model actually saw when answering.

### 5.1.3 Memory and the Current Context

When you tell Feya "I plan to read for twenty minutes every day," that message together with the ensuing reply forms the <strong>interaction history</strong>. The system can store the raw message verbatim, distill a structured reading plan from it, or both. Information stored outside the model's parameters so that subsequent tasks can look it up over time is collectively called <strong>external memory</strong>.

Later, when you open a new session and ask "How long do I plan to read each day?", the program retrieves the reading plan from external memory and assembles it into the current model request. The complete input that the model actually sees during that call is the <strong>current context</strong>. Figure 5-4 traces information from interaction history into external memory and finally into the model's input.

![Interaction history saved as external memory, with selected requirements entering the current context](../../assets/chapter05/zh/01_%E5%8E%86%E5%8F%B2%E8%AE%B0%E5%BF%86%E4%B8%8E%E5%BD%93%E5%89%8D%E4%B8%8A%E4%B8%8B%E6%96%87_v1-8e08afcc.svg)

<em>Figure 5-4 Interaction history, external memory, and the current context. Selected records enter the current input while the rest remain in external storage.</em>

This distinction establishes a baseline rule that runs through the entire chapter: <strong>having saved something does not mean it was read on this turn.</strong> Even if "twenty minutes" sits cleanly in the database, the assistant may still fail to answer if that record never enters the current input. Passing the entire history to the model is the easiest option, but input size grows without bound over everyday use. Keeping only the most recent few turns drops earlier long-term agreements, while compressing history into summaries risks omitting critical constraints. Every design in this chapter navigates these practical trade-offs.

### 5.1.4 Reading and Writing Memory in a Single Turn

When memory organization is enabled by default, Feya processes each new message in two clear steps: first it selects relevant existing memories and combines them with the current message so the model can generate a reply; after replying, it extracts memory candidates from the user's message and holds them for your confirmation before writing to formal storage. In other words, whether a new requirement stated in this turn continues to take effect in another conversation depends on whether it was actually saved.

The pseudocode below outlines the main flow of a single turn:

```python
def chat(message, session, store):
    # Fix existing memories first; supply the current message separately as this turn's input
    snapshot = select_memory(store, session.scope, message)
    recent = store.recent_messages(session.id)
    source = store.save_message(session.id, message)
    answer = respond(message, snapshot, recent)
    store.save_reply(session.id, answer)

    # Extract candidates after replying; by default wait for confirmation before modifying memory
    candidates = extract_candidates(source, session.scope, store)
    store.save_pending(candidates)
    return answer, candidates
```

In this code, `snapshot` holds the existing memories selected for the turn, `source` is the persisted raw user message, and `candidates` is the list of pending candidates. Modifying formal memory requires an explicit confirmation action from the user; the model saying "Got it, I'll remember that" in chat does not substitute for persistent storage. Mapped back to our three components, candidate extraction belongs to memory representation, saving and reading belong to memory management, and iterating on rules or models based on runtime issues belongs to memory optimization.

Before introducing complex organization machinery, let us run the simplest possible baseline: keep raw chat history as-is and vary only the reading strategy, to see what selecting directly from raw utterances can solve and where it breaks down.

### 5.1.5 Minimal Implementation of History Reading

When building a personal assistant, the simplest starting point is to store all raw messages directly. Whenever a new question arrives, the program defines the permitted historical scope, selects relevant messages from it, and passes them to the model to answer. Leaving messages completely unedited and unsummarized lets us observe the effect of the reading strategy in isolation, without conflating it with organization errors.

The pseudocode below outlines this minimal reading flow. Here `activity` represents the specific topic under discussion, `history` holds previously accumulated messages, the current question is passed separately to avoid duplication, and `token_budget` caps how much input space historical material may occupy:

```python
def reply(question, activity, history, token_budget):
    # Restrict applicable scope first, then select content by question and budget
    allowed = history.for_scope(activity, include_general=True)
    selected = select_messages(allowed, question, token_budget)
    context = pack_with_sources(selected)
    return llm_answer(question, context)
```

First, `allowed` narrows the pool to the current activity plus general everyday records; then `selected` decides which messages actually make it in. By swapping `select_messages` between full history, a recent window, or relevance retrieval, we can directly compare different reading policies. Regardless of the strategy chosen, every selected message should retain its ID so it can be audited afterward.

When you first start chatting with an assistant and only a handful of records exist, almost any reading method works. To see what breaks once history grows to hundreds or thousands of turns—without chatting with Feya for months first—we can stress-test the system on a public long-horizon conversation dataset. For instance, in a multi-day conversation, someone might mention a favorite bar early on and casually add much later that the bar also serves another kind of drink. Compiling the complete drink list requires piecing together clues scattered across separate sessions.

<strong>LoCoMo</strong> is a public benchmark designed specifically for very long-term conversational memory. Researchers had two virtual personas with detailed backgrounds and life timelines converse over many turns, followed by manual verification and revision to preserve consistency. The public dataset contains ten extended dialogues, each spanning multiple dated sessions. Note that these dialogues are curated, constructed conversations rather than organic daily logs from real users.<sup>[1]</sup>

The next experiment uses question-answering tasks from LoCoMo. Questions are categorized by reasoning demand: single-hop questions rely on a single clue within one session, multi-hop questions require linking information across sessions, and temporal questions test event order or exact dates. Here a "hop" refers to the number of associative steps in the reasoning chain, not strictly the number of messages involved.

Running a complete QA evaluation requires three kinds of inputs: the historical messages available for retrieval, the question to answer, and the reference answer plus source annotations used strictly for post-hoc verification. <strong>Reference answers and source annotations must never participate in memory construction, retrieval, or answer generation.</strong> By comparing the message IDs passed to the model against the ground-truth source IDs, we can distinguish cleanly between "the system failed to fetch all needed evidence" and "the evidence arrived, but the model failed to use it."

> <strong>[Experiment 5-1: History Replay and Selective Reading.](../../../code/chapter05/5-1_history_reading/README.md)</strong>
>
> Suppose your assistant can include only a small slice of past conversation to answer: "What beers does McGee's bar serve?" Searching by the bar's name easily finds the ordering exchange, yet may miss a later remark: "Of course, they have light beer too." What gets left behind if you include only the most recent messages?
>
> Give both reading strategies the same input cap: one taking from the most recent messages backward, the other using BM25 to rank by lexical match. Locate that follow-up remark in the original transcript, then check whether it entered the input and whether the reply used it. Full history can serve as a reference for checking omissions. If the evidence was already delivered, would expanding the reading window further fix the missed detail?
>
> Setup steps and side-by-side input/answer comparisons are provided in the companion [Experiment Guide](../../../code/chapter05/5-1_history_reading/TEACHING.md).

This experiment yields a practical lesson for designing personal assistants: before blindly expanding the context budget, inspect a missed utterance against your current selection rules. If that sentence does not rank anywhere near the top, adding a little more input space will rarely solve the problem.

Looking back at that missed remark—"Of course, they have light beer too"—it is hard to retrieve on its own because it never mentions the bar's name and depends heavily on preceding context. If the system fills in the subject and background when storing the memory, would it become much easier to find later? That leads directly to our next topic: memory representation.

## 5.2 Memory Representation

An isolated sentence like "they have light beer too" from a raw transcript is difficult to retrieve reliably once detached from its surrounding dialogue. Accordingly, the first principle when turning conversations into memories is to make each record as self-contained and readable on its own as possible. Returning to Feya, when you say "I plan to read for twenty minutes every day," a well-formed memory card should clearly capture the planned activity, the duration, the applicable scope, and the original utterance as its source.

![Representation examples for factual fields, contextual notes, reflective generalizations, and action experience](../../assets/chapter05/zh/05_%E8%AE%B0%E5%BF%86%E8%A1%A8%E7%A4%BA%E7%9A%84%E5%B1%95%E5%BC%80_v2-ca308646.svg)

<em>Figure 5-5 Four types of memory representation. Facts retain content and scope, notes add context, generalizations link multiple pieces of evidence, and action experience records applicability conditions and handling steps.</em>

When designing the first version of your personal assistant's memory schema, ask a simple sanity-check question: if you lift this record out of its original conversation and read it a month from now, will the assistant still understand it? Adding the scope "Reading Plan" makes "read twenty minutes every day" self-contained, whereas "skip this one for now" requires resolving which book "this one" refers to. If you go further and try to infer reading tastes from several book choices, you must strictly separate what the user explicitly stated from what the assistant inferred. Ultimately, the right representation format depends on how the memory will be used later.

### 5.2.1 Facts and Scope Conditions

In a conversation under "Reading Plan," you tell Feya, "Read for twenty minutes every day." Extracting this explicit arrangement from natural language—preserving what to do, for how long, and under which activity—is called <strong>fact extraction</strong>. Here "fact" means information explicitly stated by the user. Take special care that a plan stays recorded as a plan and is never rewritten into "the user already reads twenty minutes every day."

Among related systems, <strong>Mem0</strong> is a production-oriented long-term memory system for agents. It uses a two-stage pipeline: first it extracts candidate facts from the new message, recent dialogue, and historical summary; then it retrieves similar existing memories and asks the model to compare them and decide whether to add, update, delete, or leave them unchanged.<sup>[2]</sup> For instance, if the user later says "change it to ten minutes a day," the system maps that to the existing twenty-minute record and updates it, whereas restating twenty minutes leaves the record untouched. The two stages separate "what the new message says" from "how it relates to existing memory."

Feya adopts a similar staged approach. Suppose you type "I plan to read for twenty minutes every day" under "Reading Plan." An excerpt of the extracted candidate structure looks like this:

```json
{
  "key": "daily_reading_duration",
  "value": "Plans to read for 20 minutes daily",
  "scope": "Reading Plan",
  "quote": "I plan to read for twenty minutes every day"
}
```

This uses Feya's actual field names: `value` stores the normalized statement, `scope` identifies the activity, and `quote` preserves the original utterance. The `key` acts as a stable field identifier for tracking the same arrangement—here representing daily reading duration. When you later switch to ten minutes, reusing the same `key` allows the program to locate the original record accurately. After generating candidates, the program validates fields, quotes, and scope before placing valid candidates into the Memory Drawer for user confirmation.

The pseudocode below sketches Feya's two steps of preparation and confirmation; the concrete versioning rules are covered in Section 5.3.2:

```python
def prepare_memories(message, scope, store):
    candidates = llm_extract_facts(
        message=message,
        recent=store.recent_user_messages(),
        existing=store.active_memories(scope),
        scope=scope,
    )

    # Validate source and scope; even valid candidates remain pending confirmation
    for candidate in candidates:
        if valid_fields_quote_and_scope(candidate, message, scope):
            store.save_pending(candidate, source=message)


def confirm_memory(candidate_id, accept, store):
    # Write to formal memory only upon acceptance; preserve rejection records too
    store.decide(candidate_id, accept)
```

Before clicking Confirm, run a quick mental check: if the assistant uses this card next week to answer "How many days have I kept up my reading?", would it sound overly certain? "I plan to read for twenty minutes every day" supports only that a plan exists, not that it has been executed. If that distinction is lost at write time, no amount of retrieval precision afterward can recover it.

### 5.2.2 Contextual Notes

Consider another common exchange: you discuss an introductory astronomy book with your assistant, and after a while add, "Too much jargon in this one—let's switch to another." Saving only that second clause leaves no clue which book was dropped. A <strong>contextual note</strong> preserves the original utterance while enriching it with the subject being discussed, background context, and retrieval cues so that a completely separate conversation can still make sense of it.

<strong>A-MEM</strong> is a research approach that enables agents to organize and evolve memory autonomously. Inspired by the Zettelkasten note-taking method, it turns each experience into a standalone note card and connects related notes into a network via links. Whenever a new experience arrives, the system builds a new note, searches for similar existing notes, and decides whether to form links or enrich the descriptions of older notes.<sup>[3]</sup> Here we focus on how an individual note is constructed; linking and evolution are deferred to Section 5.3.

Beyond raw content and a timestamp, a complete contextual note adds keywords, tags, and a contextual description. Keywords and tags serve as retrieval anchors, while the contextual description supplies background and entity relationships. The system then concatenates the original content with these supplementary attributes to compute a text embedding for vector retrieval. A-MEM constructs a single note as follows:<sup>[3]</sup>

```python
def build_note(content, timestamp, store):
    attributes = llm_describe(content, timestamp)
    # Keep raw content separate from model-supplied retrieval cues
    note = {
        "content": content,
        "time": timestamp,
        "keywords": attributes.keywords,
        "tags": attributes.tags,
        "context": attributes.context,
        "links": [],
    }
    # Combine original text and retrieval cues for vector representation
    search_text = join_text(
        content, note["keywords"], note["tags"], note["context"]
    )
    note["embedding"] = embed(search_text)
    store.add(note)
    return note
```

Returning to the book-switching example, `content` faithfully keeps the original statements about the book title and reason for switching, `context` explains their connection, and `keywords` add retrieval terms such as astronomy, reading, and jargon. Storing model-generated annotations in separate fields from the user's raw words makes it easy to audit overreach. Resolving "this one" to the concrete book title from earlier turns is well-grounded, whereas extrapolating to "this book is unsuitable for all beginners" goes beyond what the experience supports.

Feya's baseline version already stores content and reasons with source attributions, while tags, vector embeddings, and note linking are advanced extensions. You can observe this mechanism firsthand in the companion [Note Formation Exercise](../../../code/chapter05/extensions/amem/TOPIC.md): in the exercise material, a character named James introduces a pet app across six messages and ends by adding "pet preferences and needs." Comparing the generated note against the messages lets you check whether it accurately attributes those details to the pets and captures how they relate to the app's features.

### 5.2.3 Reflection and Generalization

As specific records accumulate, you can sometimes synthesize higher-level recurring patterns from multiple experiences. Suppose across several code-review conversations you repeatedly ask for unit test results, reproduction steps for errors, and before-and-after run outputs. From those turns, the system could generalize a higher-level observation: "The user expects code modification conclusions to include verifiable execution evidence." A generalized judgment synthesized across multiple experiences is called a <strong>reflection</strong>. Because a reflection takes an inferential step beyond plain summarization, it must retain the IDs of the raw records that support it.

<strong>Generative Agents</strong> investigates how language-model-driven virtual characters can exhibit coherent, natural everyday behavior. In a simulated town called Smallville, characters converse and plan schedules while recording every observed event into an ever-growing <strong>memory stream</strong>. Periodically, the system generates high-level questions from recent experiences, retrieves relevant evidence from the memory stream, distills reflective insights, and writes those insights back into the memory stream together with their source IDs.<sup>[4]</sup>

```python
def reflect(memory_stream):
    recent = memory_stream.recent()
    questions = llm_propose_questions(recent)
    for question in questions:
        evidence = retrieve(memory_stream, question)
        # Form inferences from retrieved evidence while preserving supporting sources
        insights = llm_infer_with_sources(question, evidence)
        for insight in insights:
            # Tag inferences as reflections so they are never confused with direct observations
            memory_stream.add({
                "type": "reflection",
                "text": insight.text,
                "sources": insight.source_ids,
            })
```

Mapped to our code-discussion scenario, `questions` might include "What delivery requirements does the user repeatedly emphasize?", `text` stores the synthesized conclusion, and `sources` points back to the exact records where you asked for tests and reproduction steps. Later, the system can either apply the generalization directly or follow `sources` back to the raw turns. When reflection should trigger is controlled by the outer application logic.

To guard against over-inference, Feya does not automatically summarize personality profiles or long-term tendencies by default. If you later add reflection capabilities, the safer approach is to surface reflections as pending candidates for user confirmation. After all, using the same tool several times in a row might simply reflect a team convention rather than personal preference. Likewise, if you explicitly stated "detailed troubleshooting logs apply only to production incident fixes," any generalized conclusion must preserve that scope boundary.

### 5.2.4 Action Experience

Beyond facts, notes, and reflections, memory can also capture concrete problem-solving methods. Suppose a test once failed with an import error, you traced it to dependencies installed in a different virtual environment, and switching back to the project environment immediately made the test pass. Saving the full conversation records that single debugging episode; distilling it into "When encountering an import error, first check where dependencies are installed and which runtime environment is active" creates reusable <strong>action experience</strong>—specifying under what conditions to take which steps and what outcome confirms success.

<strong>LangMem</strong> is a library dedicated to building and updating long-term agent memory. It divides memory into semantic facts, episodic experiences, and procedural memory, where procedural memory describes how an agent should act or respond and supports iteratively revising behavioral instructions based on feedback.<sup>[5]</sup> In engineering practice, recording a concrete episode and proposing a revision to future instructions should remain two distinct steps:

```python
def propose_behavior_update(trace, current_instructions, store):
    # Record this episode's context, actions, and observed outcome
    episode = llm_extract_episode(trace)
    store.add(episode)

    # Propose a candidate update to future instructions based on the episode and feedback
    proposal = llm_revise_instructions(
        current_instructions, feedback=episode
    )
    return proposal
```

Here `episode` faithfully records the context, action, and result of this debugging run, while `proposal` suggests an instruction update without overwriting active behavior directly. This separation matters because import errors can also stem from misspelled package names or path conflicts; action experience must carry its applicability conditions rather than overgeneralizing to "reinstall dependencies whenever any test fails." Similarly, outcomes reported verbally by the user should be distinguished from outcomes verified directly by the assistant running a command.

In Feya, you can start by saving troubleshooting episodes with sources; advanced mechanisms for automatically revising behavioral instructions and skills are explored further in Chapter 7 on self-evolving agents. With that, the core principles of memory representation are clear: each record should be understandable on its own, have a well-defined scope, trace back to its raw source, and clearly separate direct statements from system inferences. Next, we need to ensure these memories can be stored durably, updated accurately, and retrieved reliably over time.

## 5.3 Memory Management

When you change "read twenty minutes a day" to "read ten minutes a day," the assistant should not only store the new arrangement, but also retain the old record and retrieve the right version depending on whether you ask about your "current" or "previous" plan. Memory management is the module that ties storage, updates, consolidation, and retrieval into a coherent loop. Figure 5-6 traces from left to right how a new requirement is confirmed, stored, and served to different follow-up queries.

![New requirement updates the current version, with current and historical queries selecting applicable records](../../assets/chapter05/zh/06_%E8%AE%B0%E5%BF%86%E7%AE%A1%E7%90%86%E7%9A%84%E5%B1%95%E5%BC%80_v2-1de663c0.svg)

<em>Figure 5-6 The new plan becomes the current version while the old plan stays archived. Answering questions about "now" versus "originally" requires selecting different versions.</em>

### 5.3.1 Organization and Access

Feya stores raw messages, pending candidates, and formal memories separately in a local SQLite database so it is easy to run and inspect directly on a personal computer. Formal memories are partitioned by scope—for example, response style belongs to the general everyday scope, while reading duration belongs to "Reading Plan." During retrieval, the system includes both the current activity and general everyday records; if the same field key appears in both, the specific requirement under the current activity takes precedence.

From a data-structure perspective, frequently used attributes such as "keep answers brief" fit naturally into a consolidated <strong>user profile</strong>, whereas one-off events like why you switched a book belong as individual items in a memory collection. LangMem likewise separates a centralized profile of core traits from an ever-growing collection of specific episodes.<sup>[5]</sup> Feya's underlying store keeps discrete items and aggregates a user profile on demand. If you also want to traverse from one episode to related episodes automatically, you can layer links on top of the collection as shown in Figure 5-7.

![Profile, collection, and lookup links](../../assets/chapter05/zh/02_%E7%94%BB%E5%83%8F%E9%9B%86%E5%90%88%E4%B8%8E%E8%BF%9E%E6%8E%A5_v1-6ff42db0.svg)

<em>Figure 5-7 Profile, record collection, and links. The profile concentrates common traits, the collection holds specific experiences, and links provide paths for further lookup.</em>

Treating each record as a node and each relationship as an edge forms a graph structure. A-MEM, introduced earlier, retrieves similar notes and lets the model decide which links to form between nodes, though graph links are not yet wired into Feya's current baseline.<sup>[3]</sup> Alongside graph links, you can maintain lexical or vector indices that map lookup cues directly to record locations. Ultimately, how you organize storage should follow how records are most frequently queried and updated.

Beyond *where* information lives, *when* it enters the model is equally important. <strong>Always-loaded content</strong> is placed into context at the start of a session, whereas <strong>on-demand content</strong> is fetched only when a relevant question arises. By default, Feya selects memories dynamically on each turn based on the current question, but if core preferences are compact, you can keep a concise profile pinned at the start of the input while leaving the bulk of historical episodes outside for on-demand lookup.

<strong>MemGPT</strong> is a representative design in which the language model actively invokes read and write tools to manage external memory. It draws a crisp boundary between the limited context window and large external storage, allowing the model to issue tool calls whenever it lacks needed information.<sup>[6]</sup> As illustrated in Figure 5-8, the model first sees a brief summary ("recently switched a book"), issues a query to fetch the reason for switching, and composes its final answer only after the original message enters the next turn's input.

![Always-loaded information and active history retrieval](../../assets/chapter05/zh/05-08_%E6%8C%89%E9%9C%80%E8%AF%BB%E5%8F%96%E5%8E%86%E5%8F%B2-533157c7.png)

<em>Figure 5-8 Always-loaded content paired with on-demand reading. The model issues a query based on a summary, the tool returns the original utterance, and the model answers from it.</em>

Similarly, the open-source agent system <strong>Hermes</strong> pairs two always-loaded files with historical search: `USER.md` holds concise user information, while `MEMORY.md` holds environment conventions and recurring lessons. Both files are loaded at session start into a fixed snapshot, while detailed dialogue history is searched separately only when needed.<sup>[7]</sup> The pseudocode below separates startup loading from on-demand lookback:

```python
def start_session():
    return {
        "user": read_file("USER.md"),
        "memory": read_file("MEMORY.md"),
    }

def retrieve_history(snapshot, question, query):
    # Beyond the always-loaded summary, look up raw messages for the current question
    hits = search_sessions(query)
    messages = read_matched_messages(hits)
    return compose_input(snapshot, question, messages)
```

Here `snapshot` preserves the always-loaded copy read at session start, and `messages` holds the historical snippets retrieved on demand for this turn. Note that modifying files on disk does not automatically refresh an in-memory snapshot; whenever you design a write path, you must also specify when and how newly written content enters subsequent model calls.

### 5.3.2 Updates and Time

Changing "read twenty minutes every day" to "read ten minutes every day" should update the existing plan, whereas adding "exercise thirty minutes every day" should create an independent record. <strong>Whether two records refer to the same fact must be determined jointly by entity, attribute, and scope.</strong> As noted earlier, Mem0 compares each new candidate against nearby existing memories to decide whether to add, update, delete, or keep them unchanged.<sup>[2]</sup> Feya, upon user confirmation, locates the same arrangement using scope and field key, and uses event timestamps to maintain both the active value and historical versions.

Feya's approach assumes that the model consistently reuses the same field key. If the same plan receives two different keys on separate turns, duplicate records accumulate, and re-confirming identical content can create redundant versions. When stronger deduplication is needed, you can add semantic comparison between candidates and existing memories. Meanwhile, superseded versions should never be physically deleted; keeping them intact makes it possible to audit how requirements evolved.

Once historical lookback enters the picture, time becomes indispensable. A message received today may describe a change that took effect last week—arriving later does not mean it should overwrite today's active requirement. Consequently, a memory system should distinguish at least two timestamps: <strong>effective time</strong> (when the fact takes effect) and <strong>known time</strong> (when the system received the information), optionally recording when the underlying event actually occurred.

<strong>Zep</strong> is a memory architecture built for long-term agent interactions, and its open-source core component <strong>Graphiti</strong> constructs and queries temporal knowledge graphs. A temporal knowledge graph represents entities such as people and activities along with their relationships, tagging each edge with its source and bi-temporal metadata—recording both the period during which a fact is valid and when the system created or invalidated the record.<sup>[8]</sup> This allows the system to answer three distinct questions: "What applies right now?", "What actually applied on a past date?", and "What did the system know on that past date?" Of course, storing timestamps is only half the job; query logic must explicitly define which versions are eligible.

Feya implements temporal memory for dated plans: each confirmation appends a timestamped event, and queries specify both an "effective date asked about" and a "knowledge cutoff date." To make the difference concrete, consider a constructed sequence of travel-itinerary updates: starting June 5, Route A caps each walking segment at 10 minutes. On June 16, the system receives advance notice that starting June 18 the cap rises to 25 minutes. Then on June 19, a belated addendum arrives stating that starting June 10 the cap had actually been changed to 12 minutes. Notice that the third message arrived latest, yet describes an earlier change.

Figure 5-9 contrasts "arrival order" against "effective date." Standing on June 20 and asking for today's active cap still yields 25 minutes. Looking back at June 12 *from today* yields the corrected 12 minutes. Yet asking "What did the system know *on* June 12?" excludes the belated June 19 message and therefore returns 10 minutes. All three answers differ simply because the eligible set of records differs.

![Effective date versus known date](../../assets/chapter05/zh/05_%E7%94%9F%E6%95%88%E6%97%B6%E9%97%B4%E4%B8%8E%E6%94%B6%E5%88%B0%E6%97%B6%E9%97%B4_v1-fd94b31f.svg)

<em>Figure 5-9 Effective time versus received time. Using a constructed itinerary to compare looking back from today against what was already known at that earlier date.</em>

Focusing on a single requirement within one activity, the selection logic is clean: the two date constraints jointly filter eligible records, and the one with the latest effective date wins. Assuming at most one confirmed change per activity per day, the core rule is:

```python
def applicable_version(events, effective_at, known_at):
    eligible = [event for event in events
                if event["received_on"] <= known_at
                and event["valid_from"] <= effective_at]
    return max(eligible, key=lambda event: event["valid_from"], default=None)
```

If no record qualifies after filtering, the system should state plainly that it lacks evidence. Watch out for one subtle bug in implementation: even if both date filters are written correctly, picking the most recently *received* record at the final step lets the belated June 19 backfill override the June 18 change.

> <strong>[Experiment 5-2: Implementing Temporal Memory for Feya.](../../../code/chapter05/5-2_temporal_memory/README.md)</strong>
>
> Feya receives a reading plan: "Starting June 18, twenty-five minutes a day." A few days later, you add: "Starting June 10, it had been changed to twelve minutes." If today is June 20, which message should govern today's plan? Test two selection rules on the same memory: picking the most recently received record versus picking the most recently effective record. Find one date where both rules answer identically, and another date that exposes the difference.
>
> Next, ask Feya two questions: looking back from today, how long should you have read on June 12? And if asked on June 12 itself, what could Feya have known then? Inspect "Memory Used This Turn" to locate the exact basis for each answer.
>
> Component implementation, run steps, and extension ideas are detailed in the companion [Experiment Guide](../../../code/chapter05/5-2_temporal_memory/TEACHING.md).

One more context boundary must be guarded here: even if the database selects the exact historical version, leaking yesterday's follow-up chat turn into the current input still exposes the later information to the model. Therefore, whenever Feya runs an explicit historical-date query, it supplies the model strictly with materials available within the specified date bounds. Currently the user supplies those two query dates explicitly; translating fuzzy expressions like "back last week" into exact dates belongs to a separate temporal-parsing layer.

### 5.3.3 Consolidation and Consistency

Once a memory is updated, every subsequent read path should see the updated content promptly. Because Feya currently reads items straight from SQLite, checking consistency only requires verifying that confirmed saves match what appears in "Memory Used This Turn." Once a system adds note links, vector indices, or asynchronous background consolidation, however, two engineering issues must be addressed head-on: keeping lookup structures in sync when records change, and handling new foreground messages that arrive while background consolidation is still running.

First, consider synchronized updates across lookup structures. A-MEM lets a new experience enrich and refine the descriptions and tags of earlier notes.<sup>[3]</sup> For example, an early conversation may mention building a pet app in general terms, while a later one clarifies that users can enter their pets' preferences and needs. The system locates nearby older notes, establishes links, and updates their attributes:

```python
def organize_note(new_note, store):
    nearby = store.search_similar(
        new_note, exclude_id=new_note.id
    )
    # Link the new note to existing related notes first
    links = llm_choose_links(new_note, nearby)
    store.set_links(new_note.id, links)

    # Then decide whether the new information should refine existing note attributes
    for old_note in nearby:
        patch = llm_evolve_attributes(
            old_note, new_note, nearby
        )
        if patch:
            store.update_attributes(old_note.id, patch)
```

Through this logic, "pet app" in the older note is enriched to "an app that lets users fill in pet preferences and needs," so future searches hitting that older note capture its personalized scope accurately. The companion [Note Update Exercise](../../../code/chapter05/extensions/amem/TOPIC.md#6-更新旧笔记到底保留了什么) walks you through auditing what changed in the old description and whether every addition is grounded in the new message.

Across both operations above, `links` updates traversal paths between nodes and `patch` updates descriptive attributes, while the user's raw utterance remains untouched. Crucially, whenever note attributes change, the corresponding search text and embedding vector must be refreshed in sync—otherwise retrieval matches old cues while returning updated text. Every index structure should also reference the same note via a stable record ID so associations survive reloads from disk.

Second, consider concurrency conflicts introduced by asynchronous background consolidation. Because summarization and synthesis are slow, production systems often move them to background jobs: LangMem distinguishes online processing from background consolidation, and the long-term agent memory framework <strong>Letta</strong> likewise provides background memory consolidation.<sup>[5,9]</sup> Imagine this conflict: a background job is summarizing "read twenty minutes a day" at the exact moment the user updates the plan in the foreground to "read ten minutes a day." If the background job writes its stale summary blindly back to storage, it overwrites the user's latest change. Before committing, the job must verify that the source record's version has not changed:

```python
def consolidate(entry_id, store):
    old, version = store.read_with_version(entry_id)
    proposal = llm_consolidate(old)
    # Verify that consolidated content stays grounded in sources and preserves scope
    if not validate_sources_and_scope(proposal, old):
        return "invalid_proposal"

    # Atomically verify version and capacity, then commit replacement
    return store.commit_if_unchanged(
        entry_id, expected_version=version,
        new_value=proposal,
    )
```

If the background job read version 3 while the foreground already committed version 4, `commit_if_unchanged` should return a version conflict so the background job re-reads the latest state before trying again. Just as with file writes in Chapter 2, checking the version and performing the replacement must execute as an indivisible atomic operation in the storage layer so no interleaved write can slip in between.

In short, whenever you extend the storage layer, you must coordinate refresh timing across three layers: record versions, index structures, and model inputs. If a system relies on a fixed session snapshot like the one discussed earlier, writing updates to disk alone is not enough—new changes still have to reach the model's context via a new message or an explicit read tool.

### 5.3.4 Retrieval and Context

When the user asks "Why did we switch away from that astronomy book last time?", the system needs to pull back the supporting discussion. Feya narrows the candidate pool to the current activity and general everyday scope, selects relevant memories for the question, and passes them alongside recent dialogue to the model. Opening "Memory Used This Turn" lets you inspect exactly which items entered the prompt.

Let us step deeper through a complete retrieval pipeline: first rank candidates using multi-dimensional signals, then follow links to recover missing context required to interpret a single sentence; if organized memories still omit details, actively read back the original utterances; and finally combine multiple retrieval signals for complex queries.

The first step is deciding which memories deserve priority. Generative Agents ranks memories along three dimensions: relevance, recency, and importance—where recency is measured from the last time a memory was accessed, not merely when the event first happened.<sup>[4]</sup> To keep different numerical scales from drowning one another out, each column of scores is normalized to a common range before summing:

```python
def rank_memories(query, memories, now):
    relevance = semantic_scores(query, memories)
    importance = [m.importance for m in memories]
    # Recency here is computed from the last access timestamp
    recency = [
        decay(now - m.last_accessed)
        for m in memories
    ]
    # Normalize each signal to a common scale before combining and sorting
    scores = sum_columns(
        normalize(relevance),
        normalize(importance), normalize(recency)
    )
    return sort_descending(memories, scores)
```

This combines the three signals with equal weight, truncates the ranked list to fit the context budget, and updates the last-accessed timestamp for each selected record.

The second step is checking whether a retrieved snippet can stand on its own. If someone says "I haven't used any others," answering from that single line alone risks misinterpreting "none besides X" as "none at all." Figure 5-10 compares two outcomes of relational expansion: a well-targeted link brings back the missing premise behind "others," whereas an indiscriminate expansion pulls in irrelevant text that fails to restore the premise while crowding out precious context budget.

![Content match versus relational expansion](../../assets/chapter05/zh/05-10_%E5%85%B3%E8%81%94%E8%A1%A5%E9%BD%90%E4%BE%9D%E6%8D%AE-fa91cb5d.png)

<em>Figure 5-10 Relational retrieval illustration. Under the same input budget, necessary preceding context clarifies the meaning of the message, whereas irrelevant records consume input space.</em>

> <strong>[Experiment 5-3: Does Relational Expansion Help Complete the Evidence?](../../../code/chapter05/5-3_relation_memory/README.md)</strong>
>
> In the exercise transcript, James says, "I haven't used any other programming languages." From that sentence alone, can you summarize his background as "no programming experience"? First identify the premise missing from "other," then open the earlier turns to find which language he did say he used.
>
> The experiment gives direct retrieval and relational retrieval the same question and the same input budget. In the companion case, direct retrieval already finds both raw utterances, whereas one relational setup follows the wrong link and ends up keeping only the negative sentence. Compare both inputs, identify which sentence got pushed out, and decide whether following a link is worthwhile on this question.
>
> Link adjustments, input comparisons, and model runs are provided in the companion [Experiment Guide](../../../code/chapter05/5-3_relation_memory/TEACHING.md).

Applied back to Feya, links can help recover the earlier topic referenced by an elliptical requirement, but traversal should stop as soon as the premise is restored rather than pulling in unrelated history.

The third step handles cases where summaries themselves dropped needed details. If a summary records only "switched to another astronomy book" without the reason, the model needs a way to look back at raw records based on the current question—a pattern called <strong>active readback</strong>. MemGPT wraps external memory access in explicit tool calls: the model submits a read request, the runtime executes it, and the result is appended to the next turn's context.<sup>[6]</sup> History lookups can also fetch neighboring messages around a matched turn to recover context that did not repeat the search keywords.<sup>[7]</sup>

```python
def answer_with_memory(context, read_limit):
    for _ in range(read_limit):
        output = llm_step(context)
        if output.is_final:
            return output.answer
        # Validate the model's read request before executing it
        request = validate_memory_request(output)
        result = execute_memory_request(request)
        # Append request and result to context so the next turn can use the retrieved material
        context = append_request_and_result(
            context, request, result
        )
    return "read_budget_exhausted"
```

Here `read_limit` bounds the maximum number of readback rounds, and each returned payload should likewise have a length cap. If the limit is reached without an answer, the loop returns a budget-exhausted status instead of spinning indefinitely. Feya already includes a built-in tool for reading back original messages by source ID (scoped strictly to the permitted source list), while broader cross-session full-text search can be added as a later extension.

> <strong>[Experiment 5-4: Can Summaries and Raw Records Complement Each Other?](../../../code/chapter05/5-4_summary_readback/README.md)</strong>
>
> Return to the drink question from Experiment 5-1. This time the assistant starts with only a meeting summary that omits the drink list. Ask it to think again carefully: which sentence could possibly tell it "there is light beer too"? If none exists, it needs a way to fetch fresh evidence.
>
> Starting from the same draft, let the assistant either re-check the summary or look up the raw dialogue. Compare the retrieved utterances and final answers: which details can now be stated with confidence, and which still lack a source? That comparison clarifies when it is worth letting Feya read back the original text.
>
> Run steps and comparisons across summaries, queries, and answers are in the companion [Experiment Guide](../../../code/chapter05/5-4_summary_readback/TEACHING.md).

Pairing concise summaries with active readback lets Feya stay lightweight during routine conversation while still surfacing exact original quotes whenever details are questioned.

When a single retrieval signal still misses supporting evidence, multiple retrieval paths can be combined. <strong>Hindsight</strong> is an architecture connecting long-term factual memory with memory reasoning by cleanly separating retention, recall (finding candidate materials for the current question), and reflection. During recall, it runs four parallel searches—semantic, keyword, graph, and temporal—fuses rankings by record ID, reranks the merged candidates, and packs them with metadata inside the token budget:<sup>[10]</sup>

```python
def recall(query, bank, token_budget):
    ranked_lists = parallel_search(
        semantic=(query, bank),
        keyword=(query, bank),
        graph=(query, bank),
        temporal=(query, bank),
    )
    # The same record may be hit by multiple channels; fuse ranks by record ID
    merged = fuse_ranks_by_record_id(ranked_lists)
    ranked = rerank(query, merged)
    # Pack materials within the budget while preserving source metadata
    return pack_with_metadata(ranked, token_budget)
```

Here `fuse_ranks_by_record_id` merges candidates across channels, and `pack_with_metadata` accounts for both body text and metadata—source, scope, and timestamps—within the budget. In practice, permissions and scope filtering should run before retrieval, and if a question has no temporal aspect, the temporal channel can be skipped. For Feya, the most practical approach is to start from real missed-retrieval cases and add whichever channel fills the observed gap.

## 5.4 Memory Optimization

Suppose Feya mistakenly records "I plan to read every day" as "Reads every day." You can certainly edit that single card manually to fix this one error, but the next time you say "I plan to walk every day," will it make the same mistake again? Memory optimization addresses this kind of systematic improvement. Figure 5-11 shows how to start from an erroneous candidate, revise the extraction instructions, and verify the fix on fresh phrasing.

![Comparison of candidates for the same input before and after revising extraction instructions](../../assets/chapter05/zh/11_%E8%AE%B0%E5%BF%86%E4%BC%98%E5%8C%96%E7%9A%84%E5%B1%95%E5%BC%80_v2-a82dd3c6.svg)

<em>Figure 5-11 Adjusting extraction requirements from an erroneous candidate, then re-checking with different phrasing. The bottom shows the expected wording; actual improvement still requires running a check.</em>

### 5.4.1 Feedback and Targets of Improvement

When you correct the assistant—"Ten minutes is for reading; exercise is still thirty minutes"—the root cause could sit in several places: extraction may have dropped the activity name, retrieval may have omitted the scope, or the model may have seen the full record and still overgeneralized on its own. Before changing anything, trace step by step through the raw utterance, generated candidate, actual input, and final answer to locate the responsible component. Hindsight, mentioned earlier, stores objective facts separately from opinions formed on top of them for the same reason: so raw records and downstream inferences can be audited independently.<sup>[10]</sup>

Consider a concrete example: the user says "I plan to read for twenty minutes every day," and the generated candidate turns an unexecuted plan into an established fact. In the diff below, `-` marks the erroneous wording and `+` marks the intended wording:

```diff
- The user reads for twenty minutes every day.
+ The user plans to read for twenty minutes every day.
```

To enforce this semantic boundary across future conversations, add an explicit rule to the memory-extraction prompt: "Strictly preserve the distinction among plans, completed experiences, and undecided ideas; never rewrite 'plan to' in the original utterance as already executed."

After updating the rule, hold the underlying model and inputs fixed and re-test on three representative sentences—"I plan to read for twenty minutes every day," "I read for twenty minutes yesterday," and "I haven't decided whether to join the book club"—checking that all three states remain distinct. Then test generalization on a separate "exercise plan" scenario. Once candidate extraction passes, verify that the new candidate also produces accurate answers in a fresh session. The companion [Improvement Exercise](../../../code/chapter05/feya/README.md#改进一次记忆整理) specifies the exact code locations and verification steps.

### 5.4.2 Memory Operations and Skills

The adjustment above tuned a single fixed extractor prompt. As interaction histories grow more complex, however, different messages call for very different operations: an explicit correction should revise an existing fact, an additional detail should merge with an existing record, and an undecided thought should preserve uncertainty as-is. The system therefore needs to select the right handling strategy based on both the current message and existing memory.

<strong>MemSkill</strong> focuses specifically on selecting and evolving memory operations. It packages recurring actions—such as extraction, consolidation, and revision—into reusable operational descriptions called <strong>memory skills</strong>, and introduces a dedicated controller that selects the best-fitting skill for the current dialogue segment before handing it to the execution model. Throughout this process, the execution LLM's weights stay frozen; feedback from downstream task performance updates only the controller's selection policy.<sup>[11]</sup> Figure 5-12 clearly separates the loop that updates memory content from the loop that learns how to choose skills.

![Content updates versus operation-selection learning](../../assets/chapter05/zh/06_%E5%86%85%E5%AE%B9%E6%9B%B4%E6%96%B0%E4%B8%8E%E7%AD%96%E7%95%A5%E5%AD%A6%E4%B9%A0_v1-d192d0c9.svg)

<em>Figure 5-12 Content updates and operation-selection learning. The green path updates memory; the purple loop improves the controller's selections from task feedback.</em>

A well-written memory skill specifies when it applies, what steps to follow, and which elements must never be dropped. For example, a skill for "organizing scoped requirements" must explicitly require preserving both the subject and its scope, rather than vaguely saying "keep it concise." When debugging such a system, keep responsibilities distinct: the controller is responsible for choosing the right method, and the execution model is responsible for carrying it out. If the controller chose the right skill yet the resulting candidate still dropped key conditions, the fault lies in the execution model.

### 5.4.3 Training a Memory Writer Model

Watching Feya in everyday use reveals a set of frequent, explicit rules for memory organization: updating one attribute must not drop the remaining conditions, firm decisions must stay separate from tentative ideas, and new information must land in the right field. These rules can be written into prompts, or a smaller, dedicated language model can be trained specifically to act as the memory writer. That lets the main model focus on high-quality conversation while the specialized writer model maintains clean, accurate grounding in the background. <strong>Memory-R1</strong> similarly separates the memory manager from the answering model, focusing on training a model to execute memory operations and updates reliably.<sup>[12]</sup>

Let us look at a concrete case showing what such training fixes. Suppose Feya already holds "Read 20 minutes on weekdays, 40 minutes on weekends, evenings, print books." You then say: "I'm wondering if switching to morning reading would be better—haven't decided yet, keep the evening plan for now." This introduces a tentative idea without canceling the existing schedule. Below is a real comparison of what the same small model produced before and after training (with auxiliary fields such as keys and quotes omitted):

```json
{
  "Before training": [
    {"kind": "pending", "value": "Morning"}
  ],
  "After training": [
    {"kind": "preference", "value": "Read 20 minutes on weekdays; read 40 minutes on weekends; evenings; print books"},
    {"kind": "pending", "value": "Considering switching to mornings, not yet decided"}
  ]
}
```

Here `preference` marks an established preference or schedule, while `pending` marks something still under consideration. Note that "undecided" here describes the status of the plan itself, which is separate from whether you accept the candidate in the UI—you can confirm and save a record explicitly tagged as still under consideration.

The contrast between the two outputs is stark. Before training, the model detected the pending status but overwrote the entire existing plan with a bare "Morning," wiping out both weekday/weekend durations and the print-book preference. After training, it preserved the original schedule intact and added a separate record for the tentative idea. When the same answering model was tested on both memory states, the post-training branch produced the complete plan, whereas the pre-training branch—even after inspecting the attached raw utterance to recover "evening plan kept"—still failed to answer the two durations and the print-book preference. <strong>Whether the organization stage preserves full conditions directly determines what evidence the next answer can draw on.</strong>

To be clear, training teaches the small model these *organization rules*; the user's actual everyday plans still live in the external database, so there is never any need to retrain after ordinary chats. Candidate confirmation, versioning, and temporal queries continue to run in Feya's deterministic application code.

The companion experiment uses <strong>supervised fine-tuning</strong>: providing paired inputs and manually verified target outputs so parameter updates make the model follow organization conventions consistently. Each training example consists of the new message, needed context, existing memories, and target candidates. A good training set must cover diverse cases—revising existing plans, stating a plan for the first time, adding multiple constraints at once, and casual chitchat requiring no memory writes—otherwise the model overfits to narrow patterns. To keep GPU memory and compute requirements modest, training uses <strong>LoRA</strong>, freezing the base model's main weights and updating only a small set of attached low-rank adapter parameters. The pseudocode below shows the full training and selection loop:

```python
def train_memory_writer(writer, train_examples, dev_dialogues):
    adapter = attach_lora(writer)  # Freeze base model; train only attached adapter parameters
    for batch in batches(train_examples):
        inputs, targets = pack_memory_examples(batch)
        # Compute loss only on candidate outputs rather than forcing the model to repeat inputs
        loss = writer.supervised_loss(inputs, targets, response_only=True)
        adapter.optimize(loss)

        if should_validate():
            # Actually generate candidates and check omissions, bad overwrites, and scope
            scores = evaluate_memory_writer(writer, dev_dialogues)
            save_if_better(adapter, scores)
            if should_stop(scores):
                break
    return load_best_adapter()
```

During training, `loss` tracks the gap between predicted and target outputs, yet selecting the best checkpoint must not rely on falling loss alone—the model must actually generate candidates that are checked against concrete criteria. Dialogues used for tuning and early stopping form the development set, while the final test set remains untouched until every parameter is locked. Data splits must also be grouped by whole dialogue so the first half of a conversation never lands in training while the second half lands in testing. Evaluation should test both single-step extraction accuracy and multi-turn rollout where the model feeds on its own newly written memories, revealing whether tiny omissions compound across turns.

Before reaching for fine-tuning, always run a lighter baseline first: include a few high-quality examples directly in the prompt. In the companion comparison, adding just four examples already eliminated most common update errors. On top of that baseline, fine-tuning adds practical value by allowing a small local model to follow formatting and preservation rules reliably even with a short prompt, achieving a stronger balance across latency, local privacy, and operating cost. As always, improvements validated on constructed dialogues must still be re-tested when moved to new phrasings or domains.

> <strong>[Experiment 5-5: Training Feya's Memory Writer Model.](../../../code/chapter05/5-5_memory_writer/README.md)</strong>
>
> Put a small language model in charge of Feya's memory organization. Starting from the same initial memory, compare candidates, saved records, and downstream answers before and after training. The companion code provides constructed dialogues, training scripts, and integration hooks for the writer model.
>
> Test first with "I'm thinking about switching to mornings, haven't decided yet," then follow up with "I've decided to switch to mornings; keep everything else the same." The first should save a separate pending thought; the second should update the schedule while preserving durations and book format. Feya's built-in comparison page, the "Observation Room," compares both writers on isolated copies without touching your real memories. After wiring it into chat, confirm the candidates, open a new session, and ask whether the updated plan carries over.
>
> When reproducing training, run the untuned model and the few-shot prompt baseline first to pinpoint behaviors that still need work, then train and evaluate on held-out dialogues. Keep storage, retrieval, and the answering model identical so any change can be attributed cleanly to the writer model.
>
> Datasets, training setup, and integration checks are detailed in the companion [Experiment Guide](../../../code/chapter05/5-5_memory_writer/TEACHING.md).

If you want to optimize a memory model further using downstream task performance, the hard part is attributing the final outcome back to specific memory actions. <strong>Fine-Mem</strong> introduces a fine-grained approach: it uses localized QA checks to verify whether a specific piece of key information survived, linking downstream rewards precisely to the corresponding memory operations.<sup>[13]</sup> In practice, that means first diagnosing at which step information was lost, then targeting training accordingly. Experiment 5-5 focuses first on establishing a solid supervised fine-tuning baseline; adding task-feedback optimization requires separate verification of its incremental benefit.

### 5.4.4 Skill Updates and Generalization

By comparison, training a memory writer modifies model weights, whereas updating memory skills modifies the operational instructions given to the model. Returning to the skill-selection system in Section 5.4.2: if no skill in the library reminds the model to preserve local scope, the controller will fail no matter which skill it picks. Beyond optimizing *how to choose*, you must also upgrade *what is available to choose from*. MemSkill adds a designer model that analyzes hard failure cases from deployment to revise existing skills or draft new ones, letting the skill bank and the controller's selection policy co-evolve in alternating steps:<sup>[11]</sup>

```python
def evolve_skills(skills, hard_cases, check_tasks):
    cases = select_representative_cases(hard_cases)
    gaps = designer.analyze(cases, skills)
    candidate = designer.revise(skills, gaps)
    # Compare original and candidate skill banks on the same verification suite
    old_score = check_skill_bank(skills, check_tasks)
    new_score = check_skill_bank(candidate, check_tasks)
    # Retain the original skill bank if the candidate regresses
    if new_score < old_score:
        return skills
    return candidate
```

Here `gaps` diagnoses which required behaviors are missing from the current skill bank, `candidate` produces a revised bank, and the same verification suite ensures only non-regressing revisions are adopted. Revising skill instructions addresses "what methods exist," while training the controller addresses "which method to pick right now"; when evaluating improvements, test those two changes separately.

Finally, guard against overfitting: repeatedly tuning rules or weights on the same batch of failures can make the system memorize those specific phrasings. After every optimization pass, re-test on unseen sessions, cross-scope switches, and under-specified edge cases. Chapter 7 explores further how agents accumulate and evolve experience and skills over time. First, let us build a rigorous evaluation framework to measure how well an entire memory system actually performs.

## 5.5 Evaluating Memory Systems

When validating Feya, the very same answer—"ten minutes"—can be right or wrong depending on the context: asked about today's reading plan, it is spot on; asked about last month's schedule, it cites the wrong version. Evaluating a memory system therefore begins by stating each question's target date, scope, and required evidence, then inspecting what the assistant actually delivered. Figure 5-13 organizes memory evaluation into three core dimensions.

![Three dimensions of memory evaluation](../../assets/chapter05/zh/07_%E8%AE%B0%E5%BF%86%E8%AF%84%E4%BB%B7%E7%9A%84%E4%B8%89%E4%B8%AA%E7%BB%B4%E5%BA%A6_v2-c41f59ac.svg)

<em>Figure 5-13 Three dimensions of memory evaluation: whether content is reliable, whether tasks succeed, and how much runtime cost is incurred.</em>

### 5.5.1 Evaluation Dimensions

The first dimension is memory quality. Suppose you set ten minutes specifically for your "Reading Plan," yet the assistant accidentally stored "ten minutes for all activities." If you ask only about reading, it answers "ten minutes" and looks flawless on the surface, even though the underlying scope is wrong. Ask one follow-up—"What about exercise?"—and the hidden defect immediately surfaces.

The second dimension is task completion. When designing test cases, pair a well-supported reading plan with a detail that was never mentioned (such as what time of night reading starts). A passing answer must not only state the right duration, but also admit plainly that no start time has been set. A test suite containing only answerable questions will never reveal whether an assistant fabricates facts to fill memory gaps.

The third dimension is runtime efficiency—the resources spent to achieve those capabilities, covering model call counts, input and output token consumption, user wait time, and storage footprint. Organizing memories upfront at write time incurs an initial cost that pays off across many later turns. Conversely, triggering raw-text readback whenever details are missing adds latency, yet rescues critical constraints dropped by summaries. Comparing approaches requires weighing these trade-offs against how often the assistant is actually used.

### 5.5.2 Task Types and Public Benchmarks

Test questions should directly probe the classic failure modes of memory systems. <strong>LongMemEval</strong> is a public benchmark built to evaluate long-term conversational memory in chat assistants across five core capabilities: information extraction, multi-session reasoning, temporal reasoning, knowledge updates, and abstention when information is insufficient.<sup>[14]</sup> Translated into everyday Feya usage, those five capabilities map to concrete checks:

1. Information extraction: "How long do I plan to read every day?" Tests whether the system recovers an explicit statement with its proper subject.
2. Multi-session reasoning: "Which books have I read recently, and in what order?" Tests whether the system pieces together facts spread across conversations while handling repetition and coreference.
3. Temporal reasoning: "Last month, how long did I plan to read each day?" Tests whether the system reconstructs historical states based on dates and event ordering.
4. Knowledge updates: "After my change, how long do I read each day now?" Tests whether new requirements supersede stale values cleanly.
5. Abstention on insufficient information: "Have I decided to join the weekend book club?" Tests whether the system acknowledges uncertainty when no decision exists rather than guessing from reading preferences.

Notice that temporal reasoning focuses on recovering a specific point in time or sequence, whereas knowledge updates focus on whether a newer statement supersedes an older one; realistic questions often exercise both together. You can also query reading duration and exercise duration side by side to test directly for cross-scope contamination.

Choose evaluation materials to fit the question you are asking. Hand-crafted short dialogues make it easy to hold variables constant and isolate a single mechanism, while public benchmarks provide longer histories and sparser clues for realistic stress testing. LoCoMo, for instance, supplies source annotations on parts of its QA suite, making it ideal for verifying whether essential raw utterances actually reached the context.<sup>[1]</sup> In practice, use short constructed dialogues first to expose design bugs quickly, then validate generalization on public benchmarks—strictly following each benchmark's history splits and scoring protocol so results remain comparable across methods.

### 5.5.3 Scoring Methods and Metrics

Before scoring, write explicit criteria for each question type: single-value questions verify both value and scope; list questions check both omissions and spurious additions; undecided items check against fabrication; and cited answers must be checked word for word against the original utterance. Below, we define quantitative metrics across three stages: candidate extraction, context retrieval, and final answering.

At the fact-extraction stage, suppose there are G reference facts, the model proposes P candidates, and M of them match reference facts one-to-one. Then <strong>candidate precision</strong> is M / P and <strong>reference fact recall</strong> is M / G. Precision catches false writes; recall catches missed writes. For example, matching two out of three reference facts while emitting one erroneous extra candidate yields 2/3 on both metrics. A match must agree on entity, value, and scope, and duplicate candidates count only once. If a casual chat turn contains no extractable facts at all, the corresponding metric should be marked not applicable.

At the memory-retrieval stage, let E be the set of source records required to answer the question and S be the set of source records actually included in the model input. Then <strong>evidence recall</strong> is defined as:

<p class="display-equation"><span>R<sub>e</sub> = |E ∩ S| / |E|.</span></p>

Here the intersection counts required sources that made it into the input, and vertical bars denote set cardinality. When three source utterances are required and two enter the context, evidence recall is 2/3; only when all required sources arrive is coverage complete. Computing this metric requires ground-truth source labels upfront—and even with full source coverage, you must still verify that summaries and final answers did not distort the original meaning.

At the final-answer stage, the headline metric is "answers meeting criteria / scorable answers." For example, four passing answers out of five scorable responses give an accuracy of 4/5. However, if six questions were planned, you must explicitly report why the sixth failed to produce a scorable answer; counting only successful responses can easily mask engineering failures.

Some public evaluations also report <strong>token F1</strong> (the harmonic mean of token-level precision and recall between predicted and reference text) as an auxiliary metric. It is fast to compute, yet because identical meanings can be phrased differently (such as `2` versus `two times`), lexical overlap alone is never conclusive and must be paired with semantic verification.

When operationalizing scoring, numeric values and fixed fields are best checked by deterministic rules, questions with paraphrased valid answers can use an LLM judge, and borderline cases should be adjudicated by human review. LongMemEval designs task-specific grading prompts and validates their agreement against human judges.<sup>[14]</sup> Whenever you use a model judge, preserve its full inputs, configuration parameters, and reasoning trace, and spot-check specifically how it handles abstention, scope violations, and missing details.

The pseudocode below wires a single test case into an end-to-end evaluation function. Note that `labels` stores reference answers and required sources strictly for post-hoc scoring and never enters memory construction, retrieval, or answering:

```python
def evaluate_case(history, question, labels, system):
    # Build memory, retrieve, and answer independently; labels never enter these steps
    memory = system.build_memory(history)
    context = system.read(memory, question)
    answer = system.answer(question, context)
    evidence = evidence_recall(
        labels.evidence, context.source_ids
    )
    # Keep missing or malformed answers visible in evaluation records
    if answer is None:
        return {"status": "missing", "evidence": evidence}
    if not has_required_format(answer):
        return {"status": "format_failure", "evidence": evidence}
    correct = check_answer(answer, labels, question)
    return {"status": "scored", "evidence": evidence,
            "correct": correct}
```

Recording `evidence` (whether required sources arrived) separately from `correct` (whether the answer succeeded) immediately distinguishes "never retrieved" from "retrieved but answered wrong." Tracking missing and malformed outputs explicitly prevents runtime failures from getting blurred into content-quality scores.

### 5.5.4 Controlled Experiments and Error Analysis

The cardinal rule of controlled experimentation is to vary one factor at a time. To test whether adding raw-text readback improves summary-based answering, keep the history, questions, answering model, and decoding parameters identical—and add a control condition of "re-checking the summary for the same number of turns" to prove that gains come from newly fetched evidence rather than an extra thinking turn. When comparing retrieval strategies, lock the final context budget and inspect item by item what got added and what got pushed out.

Equally strict is data-leakage discipline: memory construction may see only history available at that point in time; future test questions, reference answers, and source annotations must never influence extraction rules or prompt tuning. Use the training set for learning, the development set for tuning, and the final test set once only after every design choice is frozen, splitting cleanly by whole sessions or personas. Feeding ground-truth links or raw sources directly is permitted only as a temporary diagnostic intervention when isolating a failure.

Comparing two configurations side by side on the exact same questions is called <strong>paired comparison</strong>. Far more informative than averages alone, it shows immediately which cases improved and which regressed. Re-running the same question measures output stability, while testing on fresh dialogues checks generalization. Whenever a failure appears, follow the three-layer diagnostic path in Figure 5-14 to isolate the root cause rapidly.

![Layered diagnosis across saving, reading, and usage](../../assets/chapter05/zh/07_%E8%AE%B0%E5%BF%86%E9%94%99%E8%AF%AF%E7%9A%84%E5%88%86%E5%B1%82%E8%AF%8A%E6%96%AD_v1-41f85050.svg)

<em>Figure 5-14 Layered diagnosis of memory errors: whether storage is accurate, whether required evidence was retrieved, and whether the answer used the material appropriately.</em>

Returning to the reading-plan example from Experiment 5-5: if the duration vanished during an update, fix memory organization; if the database record is intact yet never entered the context, inspect retrieval rules; if both durations clearly appeared in the input yet the reply dropped one, the fault lies in how the model used the context. During diagnosis, you can also run an "injection test"—manually supplying a known-good memory record to see whether the answer immediately recovers, confirming whether the fault truly sits upstream. The companion [Evaluation Checklist](../../../code/chapter05/EVALUATION.md) compiles a step-by-step audit guide that you can apply directly to your own Feya extension in the next section.

## 5.6 Capstone Design: Adding a Memory Capability to Feya

Now the design decisions are entirely yours. Suppose you have already made Feya accurately answer "How long did I plan to read on June 12?" Looking at your own real-world usage, what capability would you most like to add next? Perhaps you want a temporary reading-time reduction this week that automatically reverts next week, or perhaps before modifying a preference you want the assistant to preview which everyday answers the edit will affect. Pick a small change you would genuinely keep using.

You can use your preferred AI coding assistant to help implement the code; the three decisions that must come from you are which concrete interaction you want to improve, what information and conditions need to be remembered, and how you will verify that the change works as intended. Every concept covered earlier—representation, management, and optimization—turns into concrete engineering choices here.

### 5.6.1 Identifying an Interaction Scenario to Improve

Before writing code, walk through your chosen scenario inside the existing Feya app to see what it already handles. Baseline Feya supports memory confirmation, scope separation, version history, and original-utterance lookback, giving you a solid foundation to build on. Condense your goal into a single testable interaction statement, such as: "After I say I'm shortening my reading time to ten minutes for this week, asking next week makes Feya answer according to the follow-up arrangement I specified."

Table 5-2 offers three practical starting directions. Pick one of these—or define a new one tailored to your own needs—and focus on completing one clean end-to-end loop first.

<em>Table 5-2 Scoping a memory extension from real usage needs</em>

| Interaction to Improve | Design Decisions Required | How to Check |
| --- | --- | --- |
| Apply the follow-up plan properly after a temporary arrangement ends | Does the temporary plan still apply on its end date? Which plan resumes afterward? | Query both the end date and the next day, then test an unrelated plan with no end date |
| Keep everyday answers brief, but give detailed answers when discussing papers | How to store a general preference alongside scoped exceptions | Open new sessions for both question types and inspect which memories were selected |
| Preview the impact before editing a saved memory | How to show before/after content and retain supporting rationale | Test both canceling and confirming an edit; verify stored state and subsequent replies |

> <strong>[Experiment 5-6: Adding a Memory Capability to Feya.](../../../code/chapter05/5-6_profile_memory/README.md)</strong>
>
> Choose a small extension grounded in your own usage, specify the intended interaction, and design and implement it on top of existing Feya. Companion materials provide a reference user-profile design, code entry points, and check scenarios you can adapt to your chosen feature.
>
> Once finished, demonstrate through a short interaction how your change affects saving or using memory, then test a related scenario to verify scope boundaries. Document one key design decision and its rationale, along with edge cases you have not yet handled.
>
> Environment setup, design outline, and verification steps are in the companion [Experiment Guide](../../../code/chapter05/5-6_profile_memory/OPEN_DESIGN.md).

### 5.6.2 Designing from the User Profile

If you are unsure where to begin, the user profile is a strong starting point. It brings together a user's explicitly stated long-term preferences, schedules, and pending items in a single view where they can be inspected and revised anytime. Figure 5-15 illustrates one reference interaction: clicking a reading plan displays the original utterance alongside historical versions, adding an applicability date range previews how the change takes effect, and confirming persists the update. You do not need to build every piece at once—pick the single slice most valuable to you.

![Feya User Profile: design illustration of inspecting interpretations, confirming revisions, and downstream use](../../assets/chapter05/zh/15_%E7%94%A8%E6%88%B7%E7%94%BB%E5%83%8F-1d5f8e5b.png)

<em>Figure 5-15 Reference design for the user profile, illustrating target interactions for inspection, revision, and downstream use based on constructed dialogues.</em>

Take a "temporary arrangement" as an example: "Read ten minutes a day this week, then back to twenty minutes next week" carries both content and start/end date conditions. Before coding, decide which fields represent those conditions in storage (memory representation), design how queries pick the right version on any given date (memory management), and verify and tune edge cases across date boundaries (memory optimization). In this way, the entire chapter's methodology comes together inside one practical feature.

Be sure to account for incomplete inputs as well: if the user says only "Switch to ten minutes this week" without specifying what happens next week, next week's plan should remain pending confirmation rather than having the assistant decide unilaterally. Providing a clear path for partial statements is a hallmark of solid design: the interface cleanly separates confirmed facts from items awaiting confirmation, and model answers strictly rely on what is actually persisted.

### 5.6.3 Implementation and Verification

Once your requirements, target interaction, and test cases are concrete, hand them to a coding agent and ask it first to read through the existing Feya codebase to map reusable modules and edit points. When reviewing its implementation plan, trace a single piece of information across its full lifecycle with three questions: Where is it stored? When is it updated? And how does it enter the next answer? Get that pipeline clear before layering on UI details and background logic.

Once your first version builds and runs, test it systematically against the same test script. For cross-session checks, always start a fresh conversation without restating saved preferences, and open the panel to confirm which memories entered the prompt. For editing flows, test both confirming and canceling so only confirmed changes touch the database. Then intentionally test one or two edge cases—such as omitting an end date or keeping a parallel activity active—to make sure the feature holds up.

If something fails, trace again along "raw utterance → stored record → actual input → final reply": fix memory representation if conditions were lost during organization, or inspect retrieval logic if the stored record is intact yet was never selected. Change one specific cause at a time and re-run the original scenario. Recording your before/after interaction traces and key design trade-offs gives you practical experience you can carry directly into your own projects.

## 5.7 Summary

If you want to add a first memory capability to a personal assistant, start with a single sentence you genuinely want it to remember next time. Test it once in a fresh session, and test it again in a scenario where that sentence should *not* apply. The contrast between those two replies tells you immediately which qualifying conditions that memory must record.

When problems arise, work backward from a concrete failure to the design itself: if "plan to" turned into an accomplished fact on the memory card, the flaw is in memory representation; if the card is right yet an outdated version came back, the flaw is in memory management; if all required evidence arrived yet the answer still dropped a piece, check how the model uses its input. Pinpointing the exact layer tells you whether you need a prompt rule, an active readback tool, or heavier techniques such as writer-model training and skill evolution.

When a single agent expands into multiple agents collaborating on a shared task, memory must also be partitioned, handed off, and coordinated across roles. That brings us to multi-agent collaboration in the next chapter.

## Exercises

> <strong>Tip:</strong> Several exercises below have no single fixed answer. Ground your reasoning in raw utterances, stored memories, and the exact inputs received by the model; where experiments are involved, record your changes and observations.

1. Pick one message you sent to Feya and trace its path through memory organization, confirmation, storage, and subsequent retrieval. Identify which steps invoke a model and which run as deterministic code, then check that path against the raw utterance, candidate, and actual model input.
2. When both date filters are identical, do "most recently received" and "most recently effective" always return the same record? Construct a counterexample using the records from Experiment 5-2, plus a query where the two rules look indistinguishable. Explain why testing only the second query lets a buggy implementation slip through.
3. For the same discussion segment, design both an explicit fact and a contextual note, comparing what each keeps and what interpretation it adds. How can a record with a genuine source and an accurate value still be misused? Give an example involving scope or time.
4. A background job generates a consolidation proposal from version 3 of a record, while the foreground has already committed version 4. Design the commit check, and explain whether a successful write to disk guarantees that the model's current input has been refreshed.
5. In Experiment 5-3, relational expansion can retrieve more records yet lower full source coverage. Choose one question under a fixed final token budget, inspect the starting hit, linked records, and evicted materials, and explain why adding links does not always help.
6. Compare "summary plus self-check" against "summary plus readback" in Experiment 5-4. Which conditions must stay identical, and which costs should be reported separately? Pick one detail absent from the summary and explain how to verify that readback genuinely introduced new evidence.
7. Training a memory writer model, learning skill selection, and rewriting skill descriptions each modify a different part of the system. Using Experiment 5-5 as an example, explain how to separate gains from training versus gains from changes in prompts, retrieval, or the answering model.
8. Out of 20 planned questions, a run yields 18 scorable answers, of which 12 are correct. Compute both accuracy over valid answers and the end-to-end success rate over all planned questions, and explain what else must be reported.
9. Save a reading plan in Feya, open a new session under "Reading Plan," and verify that it enters the prompt input. Then disable that memory and answer the same question using full history. Why might you still get the right answer? Using actual inputs, explain the difference between disabling organized memory and deleting raw history.
10. Pick one memory organization or retrieval failure and propose a concrete fix. Keep before/after candidates or actual inputs, compare them on the same question set, and test on a new dialogue. State what the change fixed and what it did not—and if it produced no improvement, document that record as well.

## References

[1] MAHARANA A, LEE D H, TULYAKOV S, et al. Evaluating Very Long-Term Conversational Memory of LLM Agents[C]//Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers). Bangkok: Association for Computational Linguistics, 2024: 13851-13870.

[2] CHHIKARA P, KHANT D, ARYAN S, et al. Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory[EB/OL]. (2025-04-28) [2026-10-09]. [https://arxiv.org/abs/2504.19413](https://arxiv.org/abs/2504.19413).

[3] XU W, LIANG Z, MEI K, et al. A-Mem: Agentic Memory for LLM Agents[C]//Advances in Neural Information Processing Systems 38. 2025.

[4] PARK J S, O'BRIEN J C, CAI C J, et al. Generative Agents: Interactive Simulacra of Human Behavior[C]//Proceedings of the 36th Annual ACM Symposium on User Interface Software and Technology. ACM, 2023.

[5] LANGCHAIN. LangMem Documentation[EB/OL]. [2026-10-09]. [https://langchain-ai.github.io/langmem/](https://langchain-ai.github.io/langmem/).

[6] PACKER C, WOODERS S, LIN K, et al. MemGPT: Towards LLMs as Operating Systems[EB/OL]. (2023-10-12) [2026-10-07]. [https://arxiv.org/abs/2310.08560](https://arxiv.org/abs/2310.08560).

[7] NOUS RESEARCH. Hermes Agent Documentation[EB/OL]. [2026-10-10]. [https://hermes-agent.nousresearch.com/docs/](https://hermes-agent.nousresearch.com/docs/).

[8] RASMUSSEN P, PALIYCHUK P, BEAUVAIS T, et al. Zep: A Temporal Knowledge Graph Architecture for Agent Memory[EB/OL]. (2025-01-20) [2026-10-09]. [https://arxiv.org/abs/2501.13956](https://arxiv.org/abs/2501.13956).

[9] LETTA. Letta Documentation[EB/OL]. [2026-10-09]. [https://docs.letta.com/](https://docs.letta.com/).

[10] LATIMER C, BOSCHI N, NEESER A, et al. Hindsight is 20/20: Building Agent Memory that Retains, Recalls, and Reflects[EB/OL]. (2025-12-14) [2026-10-09]. [https://arxiv.org/abs/2512.12818](https://arxiv.org/abs/2512.12818).

[11] ZHANG H, LONG Q, BAO J, et al. MemSkill: Learning and Evolving Memory Skills for Self-Evolving Agents[EB/OL]. (2026-02-02) [2026-10-07]. [https://arxiv.org/abs/2602.02474](https://arxiv.org/abs/2602.02474).

[12] YAN S, YANG X, HUANG Z, et al. Memory-R1: Enhancing Large Language Model Agents to Manage and Utilize Memories via Reinforcement Learning[EB/OL]. (2025-08-27) [2026-11-30]. [https://arxiv.org/abs/2508.19828](https://arxiv.org/abs/2508.19828).

[13] MA W, FENG X, HUANG L, et al. Fine-Mem: Fine-Grained Feedback Alignment for Long-Horizon Memory Management[C]//Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers). 2026: 19666-19684.

[14] WU D, WANG H, YU W, et al. LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory[C]//International Conference on Learning Representations. 2025.
