# claude-threads-harness

**One small repository that gives every thread in a Claude Project the same rules, the same tools and a
proper ending.**

A [Claude Project](https://code.claude.com/docs/en/claude-projects) is a conversation that hands work to
*threads*, each a coding session on its own machine. A thread starts knowing only what you give it. With
nothing, it rebuilds your context every time, works round whatever is missing without telling you, and
stops when it feels finished.

This template is the thing you give it. You copy it, add it to your Project, and paste one setup script.
It needs a GitHub account and no other service.

## Two kinds of thread

Most of the design follows from one distinction: is anybody watching?

```mermaid
flowchart LR
    You(["You"])
    O["<b>Orchestrator</b><br/>the Project's main<br/>conversation"]
    A["Orchestrated thread"]
    B["Orchestrated thread"]
    S["<b>Session thread</b>"]
    G[("GitHub<br/>pull requests, state,<br/>handoffs, friction")]

    You <-->|"plan and decide"| O
    O <-->|"brief / report"| A
    O <-->|"brief / report"| B
    O -->|opens| S
    You <-->|"/start ... /close"| S
    A --> G
    B --> G
    S --> G
    G ~~~ space[" "]
    style space fill:none,stroke:none
```

Three words you will meet often. The **orchestrator** is Claude in the Project's main conversation:
Anthropic's settings and documentation call it the **coordinator**. A **handoff** is work one thread leaves
for another repository. **Friction** is a record of something the environment lacked, such as a missing
tool or a blocked site.
Handoffs and friction are GitHub issues on your copy of this repository.

### The orchestrated thread: you never open it

The orchestrator writes a brief, and the thread does that one job and reports back. You talk only to the
orchestrator. Use it for work you can describe in advance and check afterwards.

```mermaid
%%{init: {"sequence": {"mirrorActors": false}}}%%
sequenceDiagram
    actor You
    participant O as Orchestrator
    participant T as Orchestrated thread
    participant G as GitHub

    You->>O: What you want
    O->>T: Brief: one repository, one job, "done when", limits
    Note over T: Reads the rules, the map<br/>and the repository's state
    T->>G: Does the work, opens a pull request
    opt Something is missing
        T->>G: Records the friction
    end
    Note over T: resolve: checks every ask<br/>against its evidence
    T->>O: Report: result, evidence, what is open
    O->>You: One line, or one question
```

Because nobody is watching, this thread has to prove its work. It ends with the `resolve` skill, which
checks each thing it was asked for against evidence and sends one report the orchestrator can act on. If it
tries to stop without reporting, a hook reminds it once.

### The session thread: you work in it

You ask the orchestrator to open one, then work in it yourself from start to close. Use it for work that
needs your judgement as it goes: design, writing, debugging something strange.

```mermaid
flowchart LR
    Start["<b>/start</b><br/>reads the state,<br/>offers 2 to 4 jobs"]
    Pick(["You pick one"])
    Work["You and Claude<br/>work together"]
    Close["<b>/close</b><br/>checks the evidence,<br/>rewrites the state"]
    State[("STATE.md<br/>what is true now")]

    Start --> Pick --> Work --> Close
    Close -->|writes| State
    State -->|"read by the next session"| Start
    State ~~~ space[" "]
    style space fill:none,stroke:none
```

The loop turns on one short page. `/close` leaves `STATE.md` true, so the next `/start`, tomorrow or next
month, begins from where you stopped and not from a blank page.

### Which one?

| | Orchestrated thread | Session thread |
|---|---|---|
| Who it talks to | The orchestrator | You |
| Begins with | A brief | `/start` |
| Ends with | `resolve` and a report | `/close` and a new `STATE.md` |
| Good for | Work you can check afterwards | Work you need to steer |
| Model | A smaller one, by default | The largest, because you are in it |
| If it gets stuck | Reports what blocked it | Asks you |

## Quick start

1. Select **Use this template** and make a **private** copy.
2. List your repositories in [`MAP.md`](MAP.md), and give each one a
   [`STATE.md`](templates/STATE.md).
3. Create a cloud environment and paste in [`setup/environment/setup.sh`](setup/environment/setup.sh).
4. Create a Project with that environment, your copy as its only repository, and
   [these instructions](setup/project-instructions.md).
5. Ask for a thread that runs [`check.sh`](setup/environment/check.sh). Every line should say PASS.

[**The full guide**](setup/GUIDE.md) takes about twenty minutes and explains each field.

## What is in it

| | |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | The rules every thread loads. Under a page, on purpose. |
| [`MAP.md`](MAP.md) | Your repositories, one line each. |
| [`.claude/skills/`](.claude/skills) | `/start` and `/close` for session threads, `resolve` for orchestrated threads. |
| [`contracts/`](contracts) | How to write [state](contracts/state.md), [handoffs](contracts/handoffs.md) and [friction](contracts/friction.md). Read only when needed. |
| [`setup/`](setup) | The [guide](setup/GUIDE.md), the orchestrator's [instructions](setup/project-instructions.md), and the environment: setup script, hooks and check. |
| [`tools/board.py`](tools/board.py) | Handoffs and friction as GitHub issues, from one command. |
| [`docs/`](docs) | [Traps](docs/traps.md) we met in cloud threads, and [how to keep state elsewhere](docs/stores.md). |

## The ideas behind it

- **Load little.** Every thread pays for every line it loads. The rules fit on a page, and everything else
  is opened when the work touches it.
- **One thread, one repository, one job.** A thread that finds more work hands it over.
- **Fail loudly.** A missing tool becomes a record, and the records tell you what to fix in the environment.
- **Evidence, not success messages.** A write counts once it has been read back.
- **One writer for each page.** Many threads may propose a change to the state. One makes it.

## Limits

- Projects are in public beta, and this follows the documentation as it stood in December 2026.
- Hooks installed by a setup script run in the author's Project threads, but the documentation does not
  promise it. They only remind: the rules hold without them, and `check.sh` shows whether they run in yours.
- What this saves has not been measured. Threads running side by side use your plan faster than one session.

## Make it yours

It is a starting point. Delete what you do not use, and let your friction records decide what to add. If
something here is wrong or unclear, please open an issue on this repository.

[MIT licence](LICENSE).
