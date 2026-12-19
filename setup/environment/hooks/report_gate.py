"""Stop hook: an orchestrated thread reports before it stops.

The orchestrator sees only what a thread reports back, so a thread that drifts to a stop leaves
it nothing to act on. This hook blocks the first stop of an orchestrated thread whose transcript
shows no report, with a one-line reminder. It never blocks twice, and never blocks a session
thread. It is silent outside a cloud session and lets the stop through on any error of its own.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

TAIL_BYTES = 4 * 1024 * 1024
REPORT = "## Thread report"
REASON = (
    "This is an orchestrated thread and it has not reported yet. If the job is finished or "
    "blocked, run the resolve skill and end with its report. If you are waiting for an answer, "
    "say in one line what you are waiting for and stop again."
)


def state_dir(home: Path) -> Path:
    return home / ".claude" / "state" / "threads"


def is_session_thread(home: Path) -> bool:
    try:
        return (state_dir(home) / "kind").read_text(encoding="utf-8").strip().lower() == "session"
    except OSError:
        return False


def reported(event: dict) -> bool:
    """True when Claude wrote the report. Reading the resolve skill, which quotes it, is not enough."""
    if REPORT in str(event.get("last_assistant_message") or ""):
        return True
    try:
        with open(str(event.get("transcript_path") or ""), "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - TAIL_BYTES))
            text = handle.read().decode("utf-8", "replace")
    except OSError:
        return True  # never block on a transcript that cannot be read
    return any(written_by_claude(line) for line in text.splitlines() if REPORT in line)


def written_by_claude(line: str) -> bool:
    try:
        entry = json.loads(line)
    except ValueError:  # the first line of the tail can be cut in half
        return False
    return isinstance(entry, dict) and entry.get("type") == "assistant"


def main() -> int:
    if os.environ.get("CLAUDE_CODE_REMOTE", "").lower() != "true":
        return 0
    try:
        event = json.loads(sys.stdin.read() or "{}")
        if not isinstance(event, dict) or event.get("stop_hook_active"):
            return 0
        home = Path.home()
        if is_session_thread(home):
            return 0
        session = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "nosession"))[:80]
        marker = state_dir(home) / "reminded" / session
        if marker.exists() or reported(event):
            return 0
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("reminded once\n", encoding="utf-8")
    except Exception:  # a gate that errors lets the stop through
        return 0
    print(json.dumps({"decision": "block", "reason": REASON}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
