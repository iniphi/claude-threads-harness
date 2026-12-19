# Keeping state somewhere else

This template keeps everything in GitHub, so it works with one account and nothing to host. You may
already keep your state in a wiki, a notes app or a database. The pattern needs four things, and each
can move on its own.

| What | Here | What its replacement must do |
|---|---|---|
| State: what is true now | `.threads/STATE.md` in each repository | One short page per repository, readable in one call |
| Handoffs | Issues labelled `handoff` | Be addressed to someone, be claimed by one thread, close with evidence |
| Friction | Issues labelled `friction` | Take a record from any thread in one command |
| Session log | `.threads/log/`, one file per session | Never make two threads write to the same place |

To move one:

1. **Pick one home for each, and only one.** If the state page moves to a wiki, delete `STATE.md`. Two
   copies will disagree, and a thread will believe the wrong one.
2. **Rewrite the contract** in `contracts/`, and the steps in the `start`, `close` and `resolve` skills
   that touch it. Then change what uses it: `tools/board.py` and `setup/environment/check.sh` for
   handoffs and friction, `CLAUDE.md` and the project instructions for the state page.
3. **Make sure threads can reach it.** They use the connectors on your claude.ai account, not an
   `.mcp.json` in the repository. An API needs its domain allowed and its key stored as a network secret.
4. **Keep the read-back.** Services report success for writes that did not land, which is why every
   contract ends by reading the target.

GitHub has one advantage worth weighing before you leave it: every version of the page is kept, and
two threads changing the same lines get a conflict. In most wikis and databases the last write wins,
and nothing says so.
