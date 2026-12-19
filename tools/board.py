"""The board: handoffs and friction records, kept as GitHub issues on this repository.

    python3 tools/board.py list [--for NAME] [--kind handoff|friction]
    python3 tools/board.py handoff --for NAME --title "..." --body "..."
    python3 tools/board.py friction --kind missing_tool --title "..." --body "..."
    python3 tools/board.py claim 12 --by "thread title"
    python3 tools/board.py release 12 --reason "the thread stopped before it finished"
    python3 tools/board.py comment 12 --body "Met again in api: ..."
    python3 tools/board.py close 12 --evidence "PR 34 merged as abc1234" [--not-done]

It needs the GitHub CLI and nothing else. It calls `gh api` only, because a cloud session refuses
the `gh issue` commands. Every write is read back before it is reported as done. Exit codes: 0
done, 1 refused (someone else holds the claim, the repository is public, or the write did not land),
2 could not run.

The repository is this clone's `origin`; set THREADS_REPO=owner/name to use another.

It refuses to write to a public repository, where anyone could read the record. An owner who wants a
public board sets THREADS_PUBLIC_BOARD=1; claims and releases then count only from people with access.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

FRICTION_KINDS = ("missing_repo", "missing_tool", "missing_secret", "missing_skill",
                  "network_block", "permission", "unclear_brief", "other")
CLAIMED = "claimed"
CLAIM_PREFIX = "Claimed by "
RELEASE_PREFIX = "Released from "
INSIDERS = ("OWNER", "MEMBER", "COLLABORATOR")  # GitHub's author_association for people with access


class BoardError(Exception):
    """The board could not be reached or read."""


class Refused(Exception):
    """The board was read, and the answer is no."""


def parse_repo(url: str) -> str:
    """owner/name from any remote URL, the cloud proxy's included."""
    parts = [p for p in re.split(r"[/:]", url.strip().removesuffix(".git")) if p]
    if len(parts) < 2:
        raise BoardError(f"cannot read owner/name from the remote {url!r}")
    return "/".join(parts[-2:])


def resolve_repo() -> str:
    if os.environ.get("THREADS_REPO"):
        return os.environ["THREADS_REPO"]
    root = Path(__file__).resolve().parent.parent
    done = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"],
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise BoardError("this clone has no origin remote; set THREADS_REPO=owner/name")
    return parse_repo(done.stdout)


def api(method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
    command = ["gh", "api", "--method", method, path]
    if payload is not None:
        command += ["--input", "-"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                              input=json.dumps(payload) if payload is not None else None)
    except FileNotFoundError as error:
        raise BoardError("the GitHub CLI (gh) is not installed") from error
    if done.returncode != 0:
        raise BoardError(f"{method} {path}: {done.stderr.strip() or done.stdout.strip()}")
    try:
        return json.loads(done.stdout) if done.stdout.strip() else None
    except ValueError as error:
        raise BoardError(f"{method} {path}: the reply was not JSON") from error


def labels_of(issue: dict[str, Any]) -> set[str]:
    return {label["name"] for label in issue.get("labels", [])}


def create(repo: str, title: str, body: str, labels: list[str]) -> dict[str, Any]:
    made = api("POST", f"repos/{repo}/issues", {"title": title, "body": body, "labels": labels})
    issue = api("GET", f"repos/{repo}/issues/{made['number']}")
    missing = set(labels) - labels_of(issue)
    if missing:
        raise BoardError(f"issue {issue['number']} exists but lacks labels {sorted(missing)}; "
                         "labels need push access to the repository")
    return issue


def board_issue(repo: str, number: int) -> dict[str, Any]:
    issue = api("GET", f"repos/{repo}/issues/{number}")
    if not labels_of(issue) & {"handoff", "friction"}:
        raise Refused(f"#{number} is not a handoff or a friction record")
    return issue


def add_comment(repo: str, number: int, body: str) -> None:
    made = api("POST", f"repos/{repo}/issues/{number}/comments", {"body": body})
    if api("GET", f"repos/{repo}/issues/comments/{made['id']}")["body"] != body:
        raise Refused(f"the comment on #{number} did not land as written")


def is_public(repo: str) -> bool:
    return api("GET", f"repos/{repo}")["private"] is not True


def check_writable(repo: str) -> None:
    """Refuse before anything is sent: an issue on a public repository cannot be taken back unseen."""
    if os.environ.get("THREADS_PUBLIC_BOARD") != "1" and is_public(repo):
        raise Refused(f"{repo} is public, so anyone could read this record. Nothing was written. Use a "
                      "private copy of the template, or THREADS_REPO=owner/name to name it. Only the owner "
                      "may allow a public board, with THREADS_PUBLIC_BOARD=1")


def from_insider(comment: dict[str, Any]) -> bool:
    """True for people with access, and for an app the owner installed, which comments as a bot."""
    return (comment.get("author_association") in INSIDERS
            or (comment.get("user") or {}).get("type") == "Bot")


def holder(repo: str, number: int) -> str | None:
    """Who holds the claim. The earliest claim since the last release wins, so racing threads agree."""
    comments = api("GET", f"repos/{repo}/issues/{number}/comments?per_page=100")
    if is_public(repo):  # anyone can comment there, so a stranger's claim must not count
        comments = [c for c in comments if from_insider(c)]
    held_by = None
    for body in (c["body"] for c in comments):
        if body.startswith(RELEASE_PREFIX):
            held_by = None
        elif held_by is None and body.startswith(CLAIM_PREFIX):
            held_by = body.splitlines()[0].removeprefix(CLAIM_PREFIX)
    return held_by


def cmd_list(repo: str, args: argparse.Namespace) -> int:
    wanted = {label for label in (args.kind, f"for:{args.name}" if args.name else None) if label}
    issues = api("GET", f"repos/{repo}/issues?state=open&per_page=100&sort=created&direction=asc")
    rows = [i for i in issues if "pull_request" not in i and wanted <= labels_of(i)
            and labels_of(i) & {"handoff", "friction"}]
    print(f"{len(rows)} open on {repo}" + (" (first 100 issues read)" if len(issues) == 100 else ""))
    for issue in rows:
        print(f"#{issue['number']}  {issue['title']}  [{', '.join(sorted(labels_of(issue)))}]")
    return 0


def cmd_handoff(repo: str, args: argparse.Namespace) -> int:
    issue = create(repo, args.title, args.body, ["handoff", f"for:{args.name}"])
    print(f"#{issue['number']} handed to {args.name}: {issue['html_url']}")
    return 0


def cmd_friction(repo: str, args: argparse.Namespace) -> int:
    issue = create(repo, args.title, args.body, ["friction", args.kind])
    print(f"#{issue['number']} friction recorded ({args.kind}): {issue['html_url']}")
    return 0


def cmd_claim(repo: str, args: argparse.Namespace) -> int:
    if board_issue(repo, args.number)["state"] != "open":
        raise Refused(f"#{args.number} is already closed")
    if holder(repo, args.number) is None:
        add_comment(repo, args.number, f"{CLAIM_PREFIX}{args.by}")
        api("POST", f"repos/{repo}/issues/{args.number}/labels", {"labels": [CLAIMED]})
    held_by = holder(repo, args.number)
    if held_by != args.by:
        raise Refused(f"#{args.number} is held by {held_by}")
    print(f"#{args.number} claimed by {args.by}")
    return 0


def cmd_release(repo: str, args: argparse.Namespace) -> int:
    issue = board_issue(repo, args.number)
    held_by = holder(repo, args.number)
    if held_by is None:
        raise Refused(f"#{args.number} is not claimed")
    add_comment(repo, args.number, f"{RELEASE_PREFIX}{held_by}: {args.reason}")
    if CLAIMED in labels_of(issue):
        api("DELETE", f"repos/{repo}/issues/{args.number}/labels/{CLAIMED}")
    print(f"#{args.number} released from {held_by}")
    return 0


def cmd_comment(repo: str, args: argparse.Namespace) -> int:
    issue = board_issue(repo, args.number)
    add_comment(repo, args.number, args.body)
    print(f"#{args.number} comment added: {issue['html_url']}")
    return 0


def cmd_close(repo: str, args: argparse.Namespace) -> int:
    board_issue(repo, args.number)
    verb, reason = ("Not done", "not_planned") if args.not_done else ("Done", "completed")
    add_comment(repo, args.number, f"{verb}: {args.evidence}")
    api("PATCH", f"repos/{repo}/issues/{args.number}", {"state": "closed", "state_reason": reason})
    issue = api("GET", f"repos/{repo}/issues/{args.number}")
    if issue["state"] != "closed":
        raise Refused(f"#{args.number} is still open")
    print(f"#{args.number} closed ({verb.lower()}): {issue['html_url']}")
    return 0


def one_line(text: str) -> str:
    return " ".join(text.split())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="open handoffs and friction, oldest first")
    listing.add_argument("--for", dest="name")
    listing.add_argument("--kind", choices=("handoff", "friction"))
    listing.set_defaults(run=cmd_list)
    handoff = sub.add_parser("handoff", help="hand work to another repository's next thread")
    handoff.add_argument("--for", dest="name", required=True)
    handoff.set_defaults(run=cmd_handoff)
    friction = sub.add_parser("friction", help="record what blocked or slowed this thread")
    friction.add_argument("--kind", choices=FRICTION_KINDS, required=True)
    friction.set_defaults(run=cmd_friction)
    for command in (handoff, friction):
        command.add_argument("--title", required=True, type=one_line)
        command.add_argument("--body", required=True)
    claim = sub.add_parser("claim", help="take a handoff before working on it")
    claim.add_argument("number", type=int)
    claim.add_argument("--by", required=True, type=one_line)
    claim.set_defaults(run=cmd_claim)
    release = sub.add_parser("release", help="free a claim whose thread stopped before it finished")
    release.add_argument("number", type=int)
    release.add_argument("--reason", required=True, type=one_line)
    release.set_defaults(run=cmd_release)
    comment = sub.add_parser("comment", help="add to a record that is already there")
    comment.add_argument("number", type=int)
    comment.add_argument("--body", required=True)
    comment.set_defaults(run=cmd_comment)
    close = sub.add_parser("close", help="close with the evidence that it is done")
    close.add_argument("number", type=int)
    close.add_argument("--evidence", required=True)
    close.add_argument("--not-done", action="store_true", help="dropped on purpose; say why")
    close.set_defaults(run=cmd_close)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        repo = resolve_repo()
        if args.run is not cmd_list:
            check_writable(repo)
        return args.run(repo, args)
    except Refused as error:
        print(f"board: {error}", file=sys.stderr)
        return 1
    except BoardError as error:
        print(f"board: {error}", file=sys.stderr)
        return 2
    except (KeyError, TypeError) as error:
        print(f"board: GitHub's reply was not the expected shape ({error!r})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
