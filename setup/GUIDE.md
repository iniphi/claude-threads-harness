# Setting it up

About twenty minutes. At the end, every thread in your Project starts with the same rules and the same
tools, and you can prove it.

You need a Claude plan with Projects in Claude Code ([check what your plan
has](https://code.claude.com/docs/en/claude-projects#prerequisites)), a GitHub account, and one
repository you want to work on. Projects are in public beta, so a menu may have moved since this was
written in December 2026; the links go to the current documentation.

## 1. Make your copy

Select **Use this template** on GitHub and create a **private** repository. Make it private because its
issues will describe your work; the board refuses to write to a public one. Then, in your copy:

1. Replace the example rows in `MAP.md` with your repositories. One Project can cover a group of related
   ones, and the orchestrator is more useful when it does.
2. Copy `templates/STATE.md` to `.threads/STATE.md` in each of those repositories, fill it in, and merge
   it into the default branch. Five honest lines are enough.
3. Install the [Claude GitHub App](https://github.com/apps/claude) on your copy and on each repository
   in the map. A thread cannot open a repository without it.
4. Check that **Issues** is on in your copy's settings. The board lives there.

## 2. Create the environment

The environment is the machine each thread runs on: its tools, its network and its keys. At
[claude.ai/code](https://claude.ai/code), open the environment selector under the message box, select
**New environment**, and fill in:

| Field | What to put |
|---|---|
| **Name** | `threads` |
| **Network access** | Leave it at **Limited**, with **Allow package managers** checked. Add a domain only when a friction record asks for it. |
| **Setup script** | The contents of `setup/environment/setup.sh`. **Choose file** loads it. |
| **Environment variables** | Nothing yet. Anyone who uses the environment can read these, so never a key. |
| **Network secrets** | A key for each API your threads call, with the host it belongs to. The key is added to requests after they leave the machine, so a thread can use it and never see it. |

Read the setup script before you paste it. It is plain text and does four things: installs your tools,
writes three small hooks, registers them, and scans every commit for secrets. The scan is a git hook for
the whole machine, and it passes on to a repository's own hooks.

The list of tools you install is empty to begin with. The only tool the script installs itself is
[gitleaks](https://github.com/gitleaks/gitleaks), the secret scanner, pinned to one version with its
checksum checked. Add what your threads keep missing: edit section 1 of `setup/environment/template.sh`
(it has a `pip` and an `apt-get` example), run `python setup/environment/build.py`, and paste the new
`setup.sh`.

The template needs no environment variables to run. Add one only for a setting your own tools read, and
never a key.

**Connectors.** A thread uses the connectors on your claude.ai account (Notion, Supabase and the like),
not an `.mcp.json` in a repository. Connect them in your claude.ai settings, and add each service's domain
to the network allowlist if a friction record says it is blocked. `docs/stores.md` says more.

## 3. Create the Project

In **Projects**, select **New project**, then:

1. Add **only your threads repository**. Every repository you add here is cloned into every thread, and
   its `CLAUDE.md` is loaded each time. A thread can add another to itself when its job needs one, and
   `CLAUDE.md` tells it to.
2. In **Project settings > Environment**, choose `threads`.
3. In **Project settings > General**, paste the text from `setup/project-instructions.md`, and set
   **Threads** to a smaller model. Orchestrated threads do work you have already defined, so they rarely
   need the largest. The instructions ask for a larger one when you open a session. **Coordinator**, beside
   it, is the model for the main conversation, which this template calls the orchestrator.

## 4. Check it

Ask the orchestrator:

> Start a thread that runs `bash setup/environment/check.sh` in the threads repository and reports the
> output word for word.

Every line should say PASS. If not:

- **The hook lines fail:** the setup script did not run. Check that the Project uses the `threads`
  environment, and that the thread started after you chose it.
- **The gitleaks line fails:** the download was refused or timed out. Everything else works, but commits
  are not scanned.
- **The board line fails:** Issues is off in your copy, or the Claude GitHub App is not installed on it.
- **The board says your repository is public:** it wrote nothing. Make your copy private in its settings.

Claude Code's documentation does not list hooks installed by a setup script among the things a Project
thread runs. They ran in the author's Project in December 2026, and the check tells you whether they run
in yours. They are reminders only: every rule is in `CLAUDE.md`, and it holds without them.

## 5. Try both kinds of thread

These use `website`, the example row in `MAP.md`. Use one of your own names.

**An orchestrated thread.** In the Project's conversation:

> Have a thread read the README of `website` and list anything that is out of date. Change nothing.

You should get a short report with a result and its evidence, without opening the thread.

**A session thread.** Say "open a website session", open the thread it starts, and type `/start website`.
Pick something small, do it, and type `/close`. Then look at `.threads/STATE.md` in the pull request: that
is what your next session will start from.

## Keeping it good

- **Once a week, read the friction list** (`python3 tools/board.py list --kind friction`) and fix the top
  entry.
- **Keep `CLAUDE.md` short.** Every thread pays for every line. If a line matters only sometimes, move it
  to `docs/` and point at it.
- **Watch your usage.** A Project uses your plan faster than a single session does, because threads run
  side by side. Two at once is a sensible place to start.
