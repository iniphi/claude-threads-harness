"""SessionStart hook: tell a thread which kind it is, every time it starts.

A thread is an orchestrated thread unless its brief or /start has recorded
"session" in ~/.claude/state/threads/kind. The kind is read here, on every start, and never in
the setup script: a setup script's result is cached and reused by later threads.

The hook also stamps the time it fired, so setup/environment/check.sh can show that hooks run.
It is silent outside a cloud session and on any error of its own.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

BRIEFS = {
    "orchestrated": (
        "Thread kind: ORCHESTRATED THREAD. The orchestrator gave you one job and reads your "
        "report; the owner is not watching. Work to the brief's done-test and end with the "
        "resolve skill. If the brief says this is a session thread, follow the brief instead."
    ),
    "session": (
        "Thread kind: SESSION THREAD. You are working with the owner, who begins with /start and "
        "ends with /close. Wait for them at each decision."
    ),
}


def state_dir(home: Path) -> Path:
    return home / ".claude" / "state" / "threads"


def thread_kind(home: Path) -> str:
    try:
        word = (state_dir(home) / "kind").read_text(encoding="utf-8").strip().lower()
    except OSError:
        return "orchestrated"
    return word if word in BRIEFS else "orchestrated"


def stamp(home: Path) -> None:
    folder = state_dir(home)
    folder.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (folder / "brief-fired").write_text(now + "\n", encoding="utf-8")


def main() -> int:
    if os.environ.get("CLAUDE_CODE_REMOTE", "").lower() != "true":
        return 0
    try:
        sys.stdin.read()
        home = Path.home()
        text = BRIEFS[thread_kind(home)]
        stamp(home)
    except Exception:  # a brief is never worth a broken start
        return 0
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
