# From Designing Agents to Researching Agents

Part I built a runnable, inspectable Travel Assistant around tools, context, retrieval, and memory. Entering Part II, we shift from "how to assemble a system" toward "which designs genuinely change an agent's capabilities, and under what conditions those gains hold."

Saving interaction logs, for instance, is straightforward — yet once records accumulate, retrieving solely by similarity easily misses a recently revised requirement, while adding a temporal dimension increases maintenance overhead. Practical tensions like these are the exact problems Part II investigates. Six focused tracks each pair a complete theme project with small, targeted experiments so you can examine every mechanism directly in code.

## Reading a Track Through Its Core Questions

Part II covers six tracks: Agent Memory, Multi-Agent Collaboration, Self-Evolving Agents, Agentic RL, Embodied Agents, and Agent Infra. Each track has its own central question, theme project, and experiment entry points. Once you have the Part I foundation, feel free to start with whichever chapter interests you most and jump back to earlier sections whenever an unfamiliar concept comes up.

In each chapter, begin by seeing where existing approaches run into friction inside the project, use the chapter-opening framework to map how different methods divide responsibilities, and then trace which specific part of the system each representative method modifies. Rather than memorizing paper details, keep asking four questions: what did it change, why might that help, what preconditions does it rely on, and which link did the experiment actually test?

**A single track can host multiple papers and practical deep dives.** The main chapter maps out problems, methods, and trade-offs, while companion topic articles dissect individual works or controlled comparisons. You can pick a chapter from the [full table of contents](../../../README_EN.md) and follow its links into hands-on practice.

## Studying Hands-On with AI Tools and Experiments

Part II emphasizes conceptual explanation alongside project dissection. While reading, **we strongly recommend studying alongside your favorite AI coding or chat tools**: whether mapping out codebases, installing dependencies, launching theme projects locally, or modifying a piece of logic and adding a small feature, AI tools cut down environment friction so you can stay focused on mechanisms and controlled verification.

Every track alternates between theory and experimentation. Once you grasp a mechanism, run a well-scoped experiment, inspect the actual inputs, state transitions, and outputs, and then vary one condition to test whether your hypothesis still holds. Full installation steps and commands live inside each experiment's code directory and can be prepared on demand.

Companion experiments fall into three scales. **Mechanism experiments** use small, transparent tasks to isolate a single design choice; **small-scale reproductions** keep the core steps of a method while scaling down data or model size; and **full reproductions** test conclusions under conditions close to the original work. Always check the declared scope before interpreting results — changing models, subsampling data, or altering scoring rules restricts conclusions to the actual test setup. Hardware and resource requirements are stated up front so you can run what your current machine supports first and scale up to training or larger comparisons later.

## From Learning to Co-Creation

Agent research extends far beyond these six tracks, and new papers and engineering patterns keep emerging inside each one. To keep incorporating fresh work, we are opening Part II to community co-creation. Whether you want to present your own paper or share a careful reproduction and engineering extension, you are welcome to participate.

Co-creation supports two pathways:

- **Contribute a topic article inside the six existing tracks.** If your work fits an existing track, you can submit a standalone topic piece — introducing your paper, reproducing another method, or analyzing a revealing controlled experiment or failure case. Authors retain full credit alongside links to the original paper and codebase.
- **Propose a new research track outside the six existing ones.** If an uncovered area already has a distinct core problem, a clear landscape of methods, and a task readers can verify hands-on, you can initiate a new track as a standalone chapter.

Both pathways share two core standards: **explain the full context clearly for beginners**, and **provide reproducible runnable materials**. Articles should introduce necessary concepts and ground innovations in concrete system changes, while companion code should document dependencies, data, launch commands, and what to inspect — using smaller-scale experiments that preserve core mechanics when compute is limited. When reporting results, separate original paper numbers from your own runs, and honestly report baselines, neutral outcomes, and failure cases.

You are welcome to submit a [Content Co-Creation Proposal](https://github.com/datawhalechina/how-agentic/issues/new?template=03-co-creation.yml) to select either a topic article or a new research track, outlining what readers will learn, what you plan to deliver, and how experiments will be verified. Proposals align scope and boundaries up front before drafting full text and code — see the [Contributing Guide](../../../CONTRIBUTING.md) for conventions.
