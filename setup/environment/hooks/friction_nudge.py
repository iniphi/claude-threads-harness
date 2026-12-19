"""PostToolUseFailure hook: when a known environment failure appears, ask for a friction record.

A thread that meets a missing tool or a blocked host often works round it and says nothing, so
the next thread meets it again. This hook recognises the common signatures in the tool's error
and reminds Claude to record them (contracts/friction.md). It offers each kind once per session,
changes nothing itself, and is silent outside a cloud session and on any error of its own.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

# (kind, pattern, what it is). The first match wins, so order matters.
SIGNATURES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("missing_skill", re.compile(r"unknown skill", re.I),
     "a skill the thread expected is not loaded"),
    ("missing_tool", re.compile(r"ModuleNotFoundError|No module named|command not found", re.I),
     "a tool or Python module is not installed"),
    ("missing_secret", re.compile(
        r"(HTTP|error:?|status:?) 401\b|401 Unauthorized|api[_ -]?key.{0,40}(missing|not set|not configured)|"
        r"KeyError: '[A-Z_]*(KEY|TOKEN|SECRET)'", re.I),
     "a key the call needs is not available"),
    ("network_block", re.compile(
        r"blocked by (the )?network|no rule allows host|returned error: 403|HTTP 403|"
        r"access restricted by network policy", re.I),
     "the network refused a request"),
)

# Cloud threads always refuse `gh issue` and `gh pr`. docs/traps.md has the way round it.
KNOWN_LIMIT = re.compile(r"graphql", re.I)

MESSAGE = (
    "This failure looks like environment friction ({kind}: {what}). If it costs this job "
    "anything, record it once as contracts/friction.md describes, with kind {kind} and the "
    "workaround you used, then carry on or stop. Do not work round it silently."
)


def classify(event: dict) -> tuple[str, str] | None:
    """Judge the error text only: a command that merely mentions '403' is not a failure."""
    error = event.get("error")
    if not isinstance(error, str) or KNOWN_LIMIT.search(error):
        return None
    for kind, pattern, what in SIGNATURES:
        if pattern.search(error):
            return kind, what
    return None


def already_offered(home: Path, session: str, kind: str) -> bool:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", session or "nosession")[:80]
    path = home / ".claude" / "state" / "threads" / "friction" / f"{safe}.json"
    try:
        seen = set(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        seen = set()
    if kind in seen:
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(seen | {kind})), encoding="utf-8")
    return False


def main() -> int:
    if os.environ.get("CLAUDE_CODE_REMOTE", "").lower() != "true":
        return 0
    try:
        event = json.loads(sys.stdin.read() or "{}")
        hit = classify(event) if isinstance(event, dict) else None
        if hit is None or already_offered(Path.home(), str(event.get("session_id", "")), hit[0]):
            return 0
    except Exception:  # a hint fails open
        return 0
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUseFailure",
        "additionalContext": MESSAGE.format(kind=hit[0], what=hit[1])}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
