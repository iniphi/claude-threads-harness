#!/bin/bash
# The thread environment's setup script.
#
# Paste this whole file into the Setup script box of a Claude Code cloud environment.
# It is generated from setup/environment/: edit template.sh or hooks/, run build.py, paste again.
#
# What it does, as root, before Claude Code launches:
#   1. installs the tools you list below
#   2. writes three small hooks to ~/.claude/hooks/threads/
#   3. registers those hooks in ~/.claude/settings.json, keeping everything already there
#   4. installs gitleaks and a git hook that refuses a commit when gitleaks finds a secret in it
#
# Its result is cached and reused by later threads for about two days, so nothing here may depend
# on which thread is starting. It must exit 0: a failing setup script can stop a thread starting.
# Never put a secret in this file. Use the environment's Network secrets instead.
set -uo pipefail

CLAUDE_DIR="$HOME/.claude"
HOOKS_DIR="$CLAUDE_DIR/hooks/threads"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
warn() { echo "threads-setup: WARNING $*" >&2; }

# --- 1. Your tools -----------------------------------------------------------------------------
# Add what your threads keep missing. Friction records tell you what that is. Examples:
#   python3 -m pip install -q --break-system-packages pytest || warn "pytest not installed"
#   apt-get update -q && apt-get install -y -q shellcheck    || warn "shellcheck not installed"

# --- 2. The hooks ------------------------------------------------------------------------------
mkdir -p "$HOOKS_DIR"
cat > "$HOOKS_DIR/thread_brief.py" <<'THREADS_FILE'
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
THREADS_FILE
cat > "$HOOKS_DIR/friction_nudge.py" <<'THREADS_FILE'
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
THREADS_FILE
cat > "$HOOKS_DIR/report_gate.py" <<'THREADS_FILE'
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
THREADS_FILE

# --- 3. Register them --------------------------------------------------------------------------
python3 - "$CLAUDE_DIR/settings.json" "$HOOKS_DIR" <<'THREADS_PY' || warn "hooks not registered"
import json
import os
import shlex
import sys

path, hooks_dir = sys.argv[1], sys.argv[2]
EVENTS = (
    ("SessionStart", "thread_brief.py"),
    ("PostToolUseFailure", "friction_nudge.py"),
    ("Stop", "report_gate.py"),
)
try:
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
except FileNotFoundError:
    text = ""
settings = json.loads(text) if text.strip() else {}
if not isinstance(settings, dict):
    sys.exit("settings.json is not a JSON object: left as it is")
hooks = settings.setdefault("hooks", {})
for event, script in EVENTS:
    command = f"python3 {shlex.quote(f'{hooks_dir}/{script}')}"
    groups = hooks.setdefault(event, [])
    if not any(h.get("command") == command for g in groups for h in g.get("hooks", [])):
        groups.append({"hooks": [{"type": "command", "command": command}]})
with open(path + ".new", "w", encoding="utf-8") as handle:
    json.dump(settings, handle, indent=2, ensure_ascii=False)
    handle.write("\n")
os.replace(path + ".new", path)
THREADS_PY

# --- 4. The secret scan ------------------------------------------------------------------------
# The version is pinned and its checksum is checked. The scan is set up only if gitleaks installed,
# so a failed download never blocks your commits. Setting git's global core.hooksPath would switch
# off every repository's own .git/hooks, so each hook written here passes on to the repository's.
# A repository that sets its own core.hooksPath (husky does) uses that instead, and is not scanned.
GITLEAKS_VERSION="8.30.1"
install_gitleaks() {
  local arch sha name
  case "$(uname -m)" in
    x86_64)  arch="x64";   sha="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb" ;;
    aarch64) arch="arm64"; sha="e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080" ;;
    *) return 1 ;;
  esac
  name="gitleaks_${GITLEAKS_VERSION}_linux_${arch}.tar.gz"
  curl -fsSL --connect-timeout 10 --max-time 90 -o "$WORK/$name" \
    "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/${name}" || return 1
  (cd "$WORK" && echo "$sha  $name" | sha256sum -c - >/dev/null) || return 1
  tar -xzf "$WORK/$name" -C "$WORK" gitleaks || return 1
  install -m 0755 "$WORK/gitleaks" /usr/local/bin/gitleaks
}
if command -v gitleaks >/dev/null 2>&1 || install_gitleaks; then
  mkdir -p "$HOME/.config/git/hooks"
  for name in pre-commit pre-merge-commit prepare-commit-msg commit-msg post-commit pre-rebase \
              post-checkout post-merge post-rewrite pre-push; do
    cat > "$HOME/.config/git/hooks/$name" <<'THREADS_HOOK'
#!/bin/sh
name="$(basename "$0")"
case "$name" in
  pre-commit | pre-merge-commit) gitleaks git --pre-commit --staged --no-banner --redact || exit 1 ;;
esac
own="$(git rev-parse --git-common-dir)/hooks/$name"
if [ -x "$own" ]; then exec "$own" "$@"; fi
exit 0
THREADS_HOOK
    chmod 0755 "$HOME/.config/git/hooks/$name"
  done
  git config --global core.hooksPath "$HOME/.config/git/hooks"
else
  warn "gitleaks not installed: commits will not be scanned for secrets"
fi

echo "threads-setup: done"
exit 0
