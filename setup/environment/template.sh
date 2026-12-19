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
@@HOOKS@@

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
