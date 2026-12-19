#!/bin/bash
# Run this inside a thread to see whether the environment works:
#   bash setup/environment/check.sh
# It writes nothing. Exit 0 when every check passes, 1 when any fails.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
HOOKS_DIR="$HOME/.claude/hooks/threads"
failed=0
pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; failed=1; }

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  pass "this is a cloud session"
else
  fail "this is not a cloud session, so the checks below describe this machine instead"
fi

for hook in thread_brief.py friction_nudge.py report_gate.py; do
  if [ ! -f "$HOOKS_DIR/$hook" ]; then
    fail "$hook is not installed: the setup script did not run, or the project uses another environment"
  elif cmp -s "$HOOKS_DIR/$hook" "$HERE/hooks/$hook"; then
    pass "$hook is installed and matches this repository"
  else
    fail "$hook is an older copy: paste setup.sh into the environment again"
  fi
done

if grep -q "hooks/threads/thread_brief.py" "$HOME/.claude/settings.json" 2>/dev/null; then
  pass "the hooks are registered in ~/.claude/settings.json"
else
  fail "the hooks are not registered in ~/.claude/settings.json"
fi

if [ -f "$HOME/.claude/state/threads/brief-fired" ]; then
  pass "the start hook fired at $(cat "$HOME/.claude/state/threads/brief-fired")"
else
  fail "the start hook has not fired in this thread: the rules in CLAUDE.md still apply without it"
fi

if command -v gitleaks >/dev/null 2>&1; then
  pass "gitleaks $(gitleaks version 2>/dev/null)"
else
  fail "gitleaks is missing: commits are not scanned for secrets"
fi

if python3 "$ROOT/tools/board.py" list >/dev/null 2>&1; then
  pass "the board answers (GitHub issues on this repository)"
else
  fail "the board does not answer: run python3 tools/board.py list to see why"
fi

exit "$failed"
