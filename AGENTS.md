# AGENTS.md

For coding agents other than Claude Code. The rules are in `CLAUDE.md`; this file adds none.

- A **skill** is a written procedure. `/start`, `/close` and `resolve` are in
  `.claude/skills/<name>/SKILL.md`: read the file and follow its steps.
- The **hooks** in `setup/environment/hooks/` will not run for you. They only remind: say which kind
  of thread you are, record friction when a tool fails, and report before you stop.
- `tools/board.py` is plain Python over the GitHub CLI, so you can run it yourself.
