"""tools/board.py against a small in-memory stand-in for the GitHub API."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import board  # noqa: E402


class FakeGitHub:
    def __init__(self) -> None:
        self.issues: dict[int, dict[str, Any]] = {}
        self.comments: dict[int, list[dict[str, Any]]] = {}
        self.drop_labels = False
        self.ignore_close = False
        self.mangle_comments = False
        self.private = True

    def __call__(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        if "/issues" not in path:
            return {"private": self.private}
        tail = path.split("?")[0].split("/issues", 1)[1].strip("/")
        if tail.startswith("comments/"):
            made = [c for group in self.comments.values() for c in group]
            return next(c for c in made if c.get("id") == int(tail.split("/")[1]))
        if not tail:
            if method == "GET":
                return [i for i in self.issues.values() if i["state"] == "open"]
            number = len(self.issues) + 1
            labels = [] if self.drop_labels else [{"name": n} for n in payload["labels"]]
            self.issues[number] = {"number": number, "title": payload["title"], "state": "open",
                                   "body": payload["body"], "labels": labels,
                                   "html_url": f"https://example.test/{number}"}
            self.comments[number] = []
            return self.issues[number]
        number = int(tail.split("/")[0])
        if tail.endswith("/comments"):
            if method == "GET":
                return self.comments[number]
            made = {"id": sum(map(len, self.comments.values())) + 1, "body": payload["body"],
                    "author_association": "OWNER"}
            if self.mangle_comments:
                made["body"] = ""
            self.comments[number].append(made)
            return made
        elif method == "DELETE":
            gone = tail.rsplit("/", 1)[1]
            kept = [item for item in self.issues[number]["labels"] if item["name"] != gone]
            self.issues[number]["labels"] = kept
            return kept
        elif tail.endswith("/labels"):
            self.issues[number]["labels"] += [{"name": n} for n in payload["labels"]]
        elif method == "PATCH" and not self.ignore_close:
            self.issues[number].update(payload)
        return self.issues[number]


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setattr(board, "api", fake)
    monkeypatch.setenv("THREADS_REPO", "me/threads")
    monkeypatch.delenv("THREADS_PUBLIC_BOARD", raising=False)
    return fake


def handoff(name: str = "api") -> int:
    return board.main(["handoff", "--for", name, "--title", "Do it", "--body", "Because"])


@pytest.mark.parametrize("url", [
    "https://github.com/me/threads.git", "https://github.com/me/threads",
    "git@github.com:me/threads.git", "http://proxy@127.0.0.1:4321/git/me/threads",
])
def test_the_repository_is_read_from_any_remote(url: str) -> None:
    assert board.parse_repo(url + "\n") == "me/threads"


def test_handoff_then_list(github: FakeGitHub, capsys: pytest.CaptureFixture[str]) -> None:
    assert handoff("api") == 0
    assert handoff("website") == 0
    capsys.readouterr()
    assert board.main(["list", "--for", "api"]) == 0
    out = capsys.readouterr().out
    assert "1 open" in out and "for:api" in out and "for:website" not in out


def test_friction_is_labelled_with_its_kind(github: FakeGitHub) -> None:
    assert board.main(["friction", "--kind", "missing_tool", "--title", "t", "--body", "b"]) == 0
    assert board.labels_of(github.issues[1]) == {"friction", "missing_tool"}


def test_list_skips_pull_requests_and_other_issues(
        github: FakeGitHub, capsys: pytest.CaptureFixture[str]) -> None:
    handoff()
    github.issues[1]["pull_request"] = {}
    github.issues[2] = {"number": 2, "title": "A bug", "state": "open", "labels": []}
    capsys.readouterr()
    board.main(["list"])
    assert capsys.readouterr().out.startswith("0 open")


def test_a_write_that_loses_its_labels_is_reported(github: FakeGitHub) -> None:
    github.drop_labels = True
    assert handoff() == 2


def test_the_second_claim_is_refused(
        github: FakeGitHub, capsys: pytest.CaptureFixture[str]) -> None:
    handoff()
    assert board.main(["claim", "1", "--by", "first"]) == 0
    assert board.main(["claim", "1", "--by", "second"]) == 1
    assert "held by first" in capsys.readouterr().err
    assert board.main(["claim", "1", "--by", "first"]) == 0


def test_the_earliest_of_two_racing_claims_wins(github: FakeGitHub) -> None:
    handoff()
    github.comments[1] = [{"body": "Claimed by a"}, {"body": "Claimed by b"}]
    assert board.holder("me/threads", 1) == "a"


def test_a_released_claim_can_be_taken_again(github: FakeGitHub) -> None:
    handoff()
    assert board.main(["claim", "1", "--by", "first"]) == 0
    assert board.main(["release", "1", "--reason", "the thread stopped"]) == 0
    assert github.comments[1][-1]["body"] == "Released from first: the thread stopped"
    assert "claimed" not in board.labels_of(github.issues[1])
    assert board.main(["claim", "1", "--by", "second"]) == 0
    assert board.main(["claim", "1", "--by", "first"]) == 1
    assert "claimed" in board.labels_of(github.issues[1])


def test_an_unclaimed_issue_cannot_be_released(github: FakeGitHub) -> None:
    handoff()
    assert board.main(["release", "1", "--reason", "x"]) == 1
    assert github.comments[1] == []


@pytest.mark.parametrize("command", [
    ["handoff", "--for", "api", "--title", "t", "--body", "b"],
    ["friction", "--kind", "other", "--title", "t", "--body", "b"],
    ["claim", "1", "--by", "a"], ["release", "1", "--reason", "x"],
    ["comment", "1", "--body", "x"], ["close", "1", "--evidence", "x"],
])
def test_nothing_is_written_to_a_public_repository(
        github: FakeGitHub, capsys: pytest.CaptureFixture[str], command: list[str]) -> None:
    handoff()
    github.private = False
    assert board.main(command) == 1
    assert "is public" in capsys.readouterr().err
    assert len(github.issues) == 1 and github.issues[1]["state"] == "open"
    assert github.comments[1] == []
    assert board.main(["list"]) == 0


def test_on_a_public_board_a_stranger_can_neither_claim_nor_release(
        github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    github.private = False
    monkeypatch.setenv("THREADS_PUBLIC_BOARD", "1")
    assert handoff() == 0
    github.comments[1].append({"id": 90, "body": "Claimed by a stranger", "author_association": "NONE"})
    assert board.main(["claim", "1", "--by", "mine"]) == 0
    github.comments[1].append({"id": 91, "body": "Released from mine: x",
                               "author_association": "CONTRIBUTOR", "user": {"type": "User"}})
    assert board.holder("me/threads", 1) == "mine"


def test_on_a_public_board_an_installed_app_can_claim(github: FakeGitHub) -> None:
    handoff()
    github.private = False
    github.comments[1] = [{"body": "Claimed by a thread", "author_association": "NONE",
                           "user": {"type": "Bot"}}]
    assert board.holder("me/threads", 1) == "a thread"


def test_close_leaves_evidence(github: FakeGitHub) -> None:
    handoff()
    assert board.main(["close", "1", "--evidence", "PR 3 merged"]) == 0
    assert github.issues[1]["state_reason"] == "completed"
    assert github.comments[1][-1]["body"] == "Done: PR 3 merged"
    assert board.main(["claim", "1", "--by", "late"]) == 1


def test_not_done_closes_as_not_planned(github: FakeGitHub) -> None:
    handoff()
    assert board.main(["close", "1", "--evidence", "superseded", "--not-done"]) == 0
    assert github.issues[1]["state_reason"] == "not_planned"


def test_a_close_that_does_not_land_is_refused(github: FakeGitHub) -> None:
    handoff()
    github.ignore_close = True
    assert board.main(["close", "1", "--evidence", "x"]) == 1


def test_a_comment_is_added_and_read_back(github: FakeGitHub) -> None:
    handoff()
    assert board.main(["comment", "1", "--body", "met again"]) == 0
    assert github.comments[1][-1]["body"] == "met again"
    github.mangle_comments = True
    assert board.main(["comment", "1", "--body", "lost"]) == 1


@pytest.mark.parametrize("command", [
    ["close", "1", "--evidence", "x"], ["claim", "1", "--by", "a"], ["comment", "1", "--body", "x"],
    ["release", "1", "--reason", "x"],
])
def test_issues_that_are_not_on_the_board_are_left_alone(
        github: FakeGitHub, command: list[str]) -> None:
    handoff()
    github.issues[1]["labels"] = []
    assert board.main(command) == 1
    assert github.issues[1]["state"] == "open" and github.comments[1] == []


@pytest.mark.parametrize("reply", ["<html>", "{}", "[1]"])
def test_an_odd_reply_is_could_not_run(
        monkeypatch: pytest.MonkeyPatch, reply: str) -> None:
    class Done:
        returncode, stdout, stderr = 0, reply, ""
    monkeypatch.setenv("THREADS_REPO", "me/threads")
    monkeypatch.setattr(board.subprocess, "run", lambda *a, **k: Done())
    assert handoff() == 2


def test_a_missing_gh_is_explained(
        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def no_gh(*args: Any, **kwargs: Any) -> None:
        raise FileNotFoundError("gh")
    monkeypatch.setenv("THREADS_REPO", "me/threads")
    monkeypatch.setattr(board.subprocess, "run", no_gh)
    assert board.main(["list"]) == 2
    assert "not installed" in capsys.readouterr().err
