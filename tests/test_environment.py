"""The environment: the generated setup script and the three hooks."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ENVIRONMENT = ROOT / "setup" / "environment"
HOOKS = ENVIRONMENT / "hooks"


def run_hook(name: str, home: Path, event: dict | str, cloud: bool = True) -> dict | None:
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home)}
    env.pop("CLAUDE_CODE_REMOTE", None)
    if cloud:
        env["CLAUDE_CODE_REMOTE"] = "true"
    text = event if isinstance(event, str) else json.dumps(event)
    done = subprocess.run([sys.executable, str(HOOKS / name)], input=text, env=env,
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout) if done.stdout.strip() else None


def set_kind(home: Path, kind: str) -> None:
    folder = home / ".claude" / "state" / "threads"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "kind").write_text(kind + "\n", encoding="utf-8")


def transcript(tmp_path: Path, text: str) -> str:
    path = tmp_path / "transcript.jsonl"
    path.write_text(text, encoding="utf-8")
    return str(path)


# --- the setup script -------------------------------------------------------------------------

def test_setup_script_is_up_to_date() -> None:
    done = subprocess.run([sys.executable, str(ENVIRONMENT / "build.py"), "--check"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_setup_script_is_plain_and_small() -> None:
    raw = (ENVIRONMENT / "setup.sh").read_bytes()
    assert len(raw) < 64 * 1024
    assert b"\r" not in raw
    assert b"@@" not in raw
    assert raw.decode("utf-8").rstrip().endswith("exit 0")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_setup_script_parses() -> None:
    # The full path: on Windows a bare "bash" can start the WSL launcher instead.
    done = subprocess.run([shutil.which("bash"), "-n", "setup.sh"], cwd=ENVIRONMENT,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def registration_code() -> str:
    script = (ENVIRONMENT / "setup.sh").read_text(encoding="utf-8")
    match = re.search(r"<<'THREADS_PY'[^\n]*\n(.*?)\nTHREADS_PY\n", script, re.S)
    assert match
    return match.group(1)


def test_registration_keeps_existing_settings_and_is_idempotent(tmp_path: Path) -> None:
    settings = tmp_path / "settings.json"
    mine = {"hooks": [{"type": "command", "command": "mine"}]}
    settings.write_text(json.dumps({"model": "x", "hooks": {"Stop": [mine]}}), encoding="utf-8")
    command = [sys.executable, "-c", registration_code(), str(settings), "/hooks"]
    subprocess.run(command, check=True)
    once = settings.read_text(encoding="utf-8")
    subprocess.run(command, check=True)
    assert settings.read_text(encoding="utf-8") == once
    data = json.loads(once)
    assert data["model"] == "x"
    assert data["hooks"]["Stop"][0] == mine
    assert set(data["hooks"]) == {"SessionStart", "PostToolUseFailure", "Stop"}


def test_registration_survives_an_empty_settings_file(tmp_path: Path) -> None:
    settings = tmp_path / "settings.json"
    settings.write_text("", encoding="utf-8")
    subprocess.run([sys.executable, "-c", registration_code(), str(settings), "/my hooks"], check=True)
    stop = json.loads(settings.read_text(encoding="utf-8"))["hooks"]["Stop"]
    assert stop[0]["hooks"][0]["command"] == "python3 '/my hooks/report_gate.py'"


@pytest.mark.parametrize("text", ["{not json", "[]", "null"])
def test_registration_leaves_broken_settings_alone(tmp_path: Path, text: str) -> None:
    settings = tmp_path / "settings.json"
    settings.write_text(text, encoding="utf-8")
    done = subprocess.run([sys.executable, "-c", registration_code(), str(settings), "/hooks"],
                          capture_output=True)
    assert done.returncode != 0
    assert settings.read_text(encoding="utf-8") == text


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_the_secret_scan_keeps_a_repositorys_own_hooks(tmp_path: Path) -> None:
    """The whole script in a throwaway home, with a stand-in gitleaks that refuses on demand."""
    home, tools, work = tmp_path / "home", tmp_path / "bin", tmp_path / "work"
    for folder in (home, tools, work):
        folder.mkdir()
    fake = tools / "gitleaks"
    fake.write_text('#!/bin/sh\n[ ! -f refuse ]\n', encoding="utf-8", newline="\n")
    fake.chmod(0o755)
    if shutil.which("python3") is None:
        pytest.skip("needs python3")
    env = {**os.environ, "HOME": home.as_posix(), "USERPROFILE": str(home),
           "PATH": str(tools) + os.pathsep + os.environ["PATH"]}
    env.pop("GIT_CONFIG_GLOBAL", None)
    subprocess.run([shutil.which("bash"), "setup.sh"], cwd=ENVIRONMENT, env=env, check=True,
                   capture_output=True)

    def git(*args: str) -> int:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.test"]
        return subprocess.run(["git", *identity, *args], cwd=work, env=env,
                              capture_output=True).returncode

    assert git("init", "-q") == 0
    own = work / ".git" / "hooks" / "commit-msg"
    own.parent.mkdir(exist_ok=True)
    own.write_text("#!/bin/sh\ntouch own-hook-ran\n", encoding="utf-8", newline="\n")
    own.chmod(0o755)
    assert git("commit", "--allow-empty", "-m", "first") == 0
    assert (work / "own-hook-ran").exists()
    (work / "refuse").touch()
    assert git("commit", "--allow-empty", "-m", "second") != 0

    # A merge commit runs pre-merge-commit, not pre-commit, and is scanned as well.
    (work / "refuse").unlink()
    assert git("checkout", "-q", "-b", "side") == 0
    assert git("commit", "--allow-empty", "-m", "on the side") == 0
    assert git("checkout", "-q", "-") == 0
    (work / "refuse").touch()
    assert git("merge", "--no-ff", "--no-edit", "side") != 0
    (work / "refuse").unlink()
    assert git("merge", "--abort") == 0
    assert git("merge", "--no-ff", "--no-edit", "side") == 0


# --- thread_brief -----------------------------------------------------------------------------

def test_a_thread_is_an_orchestrated_thread_by_default(tmp_path: Path) -> None:
    out = run_hook("thread_brief.py", tmp_path, {"hook_event_name": "SessionStart"})
    assert "ORCHESTRATED THREAD" in out["hookSpecificOutput"]["additionalContext"]
    assert (tmp_path / ".claude" / "state" / "threads" / "brief-fired").exists()


def test_start_makes_it_a_session_thread(tmp_path: Path) -> None:
    set_kind(tmp_path, "session")
    out = run_hook("thread_brief.py", tmp_path, {})
    assert "SESSION THREAD" in out["hookSpecificOutput"]["additionalContext"]


def test_an_unknown_kind_falls_back(tmp_path: Path) -> None:
    set_kind(tmp_path, "nonsense")
    out = run_hook("thread_brief.py", tmp_path, {})
    assert "ORCHESTRATED THREAD" in out["hookSpecificOutput"]["additionalContext"]


@pytest.mark.parametrize("hook", ["thread_brief.py", "friction_nudge.py", "report_gate.py"])
def test_hooks_do_nothing_outside_the_cloud(tmp_path: Path, hook: str) -> None:
    event = {"error": "command not found", "session_id": "s", "transcript_path": "/none"}
    assert run_hook(hook, tmp_path, event, cloud=False) is None
    assert not (tmp_path / ".claude").exists()


@pytest.mark.parametrize("hook", ["friction_nudge.py", "report_gate.py"])
def test_hooks_survive_bad_input(tmp_path: Path, hook: str) -> None:
    assert run_hook(hook, tmp_path, "not json") is None
    assert run_hook(hook, tmp_path, "[]") is None


# --- friction_nudge ---------------------------------------------------------------------------

@pytest.mark.parametrize("error,kind", [
    ("bash: shellcheck: command not found", "missing_tool"),
    ("ModuleNotFoundError: No module named 'x'", "missing_tool"),
    ("Unknown skill: start", "missing_skill"),
    ("curl: (22) The requested URL returned error: 403", "network_block"),
    ("HTTP 401 Unauthorized", "missing_secret"),
])
def test_friction_is_recognised(tmp_path: Path, error: str, kind: str) -> None:
    out = run_hook("friction_nudge.py", tmp_path, {"error": error, "session_id": "s"})
    assert f"kind {kind}" in out["hookSpecificOutput"]["additionalContext"]


def test_friction_is_offered_once_per_kind(tmp_path: Path) -> None:
    event = {"error": "x: command not found", "session_id": "s"}
    assert run_hook("friction_nudge.py", tmp_path, event) is not None
    assert run_hook("friction_nudge.py", tmp_path, event) is None
    assert run_hook("friction_nudge.py", tmp_path, {**event, "session_id": "t"}) is not None


@pytest.mark.parametrize("error", [
    "2 tests failed", "app.py: line 401: assertion failed",
    "HTTP 403: GraphQL is not available (https://api.github.com/graphql)",
])
def test_an_ordinary_failure_is_not_friction(tmp_path: Path, error: str) -> None:
    event = {"error": error, "tool_input": {"command": "grep 'command not found' log"}}
    assert run_hook("friction_nudge.py", tmp_path, event) is None


# --- report_gate ------------------------------------------------------------------------------

def test_an_unreported_stop_is_blocked_once(tmp_path: Path) -> None:
    event = {"session_id": "s", "transcript_path": transcript(tmp_path, "work")}
    assert run_hook("report_gate.py", tmp_path, event)["decision"] == "block"
    assert run_hook("report_gate.py", tmp_path, event) is None


def entry(kind: str, text: str) -> str:
    return json.dumps({"type": kind, "message": {"content": [{"type": "text", "text": text}]}})


def test_a_reported_stop_passes(tmp_path: Path) -> None:
    lines = entry("user", "go") + "\n" + entry("assistant", "## Thread report\nResult: DONE")
    event = {"session_id": "s", "transcript_path": transcript(tmp_path, lines)}
    assert run_hook("report_gate.py", tmp_path, event) is None


def test_the_last_message_counts_before_the_transcript_is_written(tmp_path: Path) -> None:
    event = {"session_id": "s", "transcript_path": transcript(tmp_path, "work"),
             "last_assistant_message": "## Thread report\nResult: DONE"}
    assert run_hook("report_gate.py", tmp_path, event) is None


def test_reading_the_resolve_skill_is_not_a_report(tmp_path: Path) -> None:
    lines = entry("user", "the file says: ## Thread report")
    event = {"session_id": "s", "transcript_path": transcript(tmp_path, lines)}
    assert run_hook("report_gate.py", tmp_path, event)["decision"] == "block"


def test_session_threads_and_repeated_stops_pass(tmp_path: Path) -> None:
    event = {"session_id": "s", "transcript_path": transcript(tmp_path, "work")}
    assert run_hook("report_gate.py", tmp_path, {**event, "stop_hook_active": True}) is None
    set_kind(tmp_path, "session")
    assert run_hook("report_gate.py", tmp_path, event) is None


def test_an_unreadable_transcript_never_blocks(tmp_path: Path) -> None:
    event = {"session_id": "s", "transcript_path": str(tmp_path / "missing")}
    assert run_hook("report_gate.py", tmp_path, event) is None
