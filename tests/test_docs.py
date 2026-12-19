"""The documents: links resolve, the rules stay short, the skills are well formed."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MARKDOWN = sorted(p for p in ROOT.rglob("*.md") if ".git" not in p.relative_to(ROOT).parts)
PATH_IN_CODE = re.compile(
    r"`((?:setup|contracts|docs|tools|templates|\.claude)/[\w./-]*\w(?:/)?)`")


@pytest.mark.parametrize("page", MARKDOWN, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links_and_paths_resolve(page: Path) -> None:
    text = page.read_text(encoding="utf-8")
    for link in re.findall(r"\]\((?!https?://|#)([^)#]+)", text):
        assert (page.parent / link).exists(), f"broken link {link}"
    for path in PATH_IN_CODE.findall(text):
        assert (ROOT / path).exists(), f"missing path {path}"


def test_the_rules_stay_short() -> None:
    words = len((ROOT / "CLAUDE.md").read_text(encoding="utf-8").split())
    assert words <= 600, f"CLAUDE.md is {words} words: move detail to docs/ or contracts/"


def test_the_project_instructions_fit() -> None:
    text = (ROOT / "setup" / "project-instructions.md").read_text(encoding="utf-8")
    assert len(text.split("\n---\n", 1)[1]) <= 16_000


@pytest.mark.parametrize("name,typed_only", [("start", True), ("close", True), ("resolve", False)])
def test_skills_are_well_formed(name: str, typed_only: bool) -> None:
    text = (ROOT / ".claude" / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---\n")[1]
    assert f"name: {name}\n" in front and "description: " in front
    assert ("disable-model-invocation: true" in front) is typed_only


def test_the_friction_kinds_agree() -> None:
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import board
    table = (ROOT / "contracts" / "friction.md").read_text(encoding="utf-8")
    assert set(re.findall(r"^\| `(\w+)` \|", table, re.M)) == set(board.FRICTION_KINDS)
