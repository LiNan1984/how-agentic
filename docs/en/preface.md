# Preface

Over the past few years, large language models have introduced a new way of building software. As natural language becomes a more universal interface, more and more developers have started asking a deeper question: if a model does not merely answer questions, but can understand goals, plan steps, invoke tools, observe feedback, and keep pushing a task forward, what kind of system does it form?

Hello-Agents introduced agents from the application perspective: how to connect an off-the-shelf language model to tools, memory, protocols, and multi-agent frameworks so that it behaves like an acting agent inside an engineering system. That path primarily answers "how to use models to build agent applications."

How-Agentic takes one step further to answer a question that spans both system design and research: what mechanisms together constitute an agent system capable of sustained action, and what directions within those mechanisms remain worth exploring?

Framework APIs, prompt templates, tool registries, and workflow orchestration make it relatively fast to put together a working agent. Yet explaining why it acts the way it does, why it fails at a specific step, and how to improve it requires seeing the underlying connections among the model, context, memory, tools, and runtime system. We aim to make those relationships clear so that the design rationale behind concrete implementations becomes understandable and comparable.

At the same time, in an era where AI tools are widely available, we want How-Agentic to be a concise, actionable learning handbook. Rather than aiming for an exhaustive encyclopedia, it follows the progression of current agent technologies and representative applications, connecting core principles, design trade-offs, and hands-on experiments along a clear path. We hope this handbook helps you move from building an agent that runs to understanding its behavior and making informed design decisions of your own.

## Advice to Readers

This project balances conceptual clarity with engineering practice. Reading this handbook does not require a deep background in model training or prior familiarity with any specific agent framework. Basic Python syntax, a general understanding of large language models, and the habit of using AI tools to assist with reading code and development are all you need to get started. Beginners and readers interested in agents can start directly with Chapter 1. Developers who have already built agent applications can jump straight to specific mechanisms via the table of contents. Students, graduate researchers, and developers aiming for deeper system design can choose any track in Part II after mastering Part I.

The content is organized into two parts.

- **Part I: Agent Fundamentals.** Built around a continuously evolving Travel Assistant, this part guides you from scratch through the Agent Loop, Agent Harness and tool integration, context management, cache reuse, and RAG with memory, giving you a solid foundation for understanding and designing agent systems.
- **Part II: System Design and Practice.** Focused on six active directions — memory, multi-agent collaboration, self-evolution, Agentic RL, embodied agents, and Agent Infra — each track pairs a full theme project with focused experiments so you gain architectural insight, hands-on reproduction experience, and judgment on system trade-offs.

For hands-on practice, the `code/` directory provides complete runnable code alongside companion cloud images. Whenever you need help configuring environments, reading source code, or troubleshooting errors, we strongly encourage using AI tools to assist. As a continuously evolving open-source handbook, questions are welcome in GitHub Issues, and we welcome PRs sharing your insights and improvements to co-create this project together!
