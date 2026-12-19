# Handoffs: passing work to another repository

A thread works on one repository. When its job turns up work for another, it opens an issue here, on
the threads repository, because this is the one place every thread can reach.

```bash
python3 tools/board.py handoff --for api --title "Return the order date in /orders" --body "..."
python3 tools/board.py list --for api
python3 tools/board.py claim 12 --by "API: order date"
python3 tools/board.py close 12 --evidence "api PR 34 merged as abc1234"
```

- **Write the body for a reader who has none of your context**: what you found, where, what you want
  done, and how they will know it is done.
- **Claim before you work**, under your thread's own title. If someone else holds the issue, the command says who and exits 1. Leave
  it alone and say so in your report.
- **Release a claim whose thread has stopped**: `release 12 --reason "..."`. The orchestrator decides this,
  or the owner. A thread never releases another's claim to take the work itself.
- **Close with evidence**: a merged pull request, a file, a test result. `--not-done` closes an issue
  you are dropping on purpose, with the reason.
- **Only a thread on the repository it is addressed to works on it.** The sender may close it if it is
  no longer needed. The tool does not check this.
- **The board writes only to a private repository.** On a public one anyone can read a record and comment
  on it, so the command refuses and writes nothing. If it refuses, tell the owner: only they may allow a
  public board, by setting `THREADS_PUBLIC_BOARD=1` in the environment.
- **Nothing is dispatched automatically.** A handoff waits until the orchestrator briefs a thread on
  it, or until `/start` shows it to the owner. "What is waiting?" makes the orchestrator look.
