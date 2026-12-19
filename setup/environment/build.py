"""Build setup.sh from template.sh and hooks/, so the script you paste is one readable file.

    python setup/environment/build.py            write setup.sh
    python setup/environment/build.py --check    exit 1 if setup.sh is out of date
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "setup.sh"
HOOKS = ("thread_brief.py", "friction_nudge.py", "report_gate.py")
DELIMITER = "THREADS_FILE"
MAX_BYTES = 64 * 1024  # the size limit of the environment dialog's Choose file button


def embed(name: str) -> str:
    body = (HERE / "hooks" / name).read_text(encoding="utf-8")
    if DELIMITER in body:
        raise ValueError(f"{name} contains the heredoc delimiter {DELIMITER}")
    return f"cat > \"$HOOKS_DIR/{name}\" <<'{DELIMITER}'\n{body.rstrip()}\n{DELIMITER}"


def render() -> str:
    template = (HERE / "template.sh").read_text(encoding="utf-8")
    script = template.replace("@@HOOKS@@", "\n".join(embed(name) for name in HOOKS))
    if len(script.encode("utf-8")) > MAX_BYTES:
        raise ValueError(f"setup.sh would be over {MAX_BYTES} bytes")
    return script


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    args = parser.parse_args(argv)
    script = render()
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != script:
            print("setup.sh is out of date: run python setup/environment/build.py", file=sys.stderr)
            return 1
        print("setup.sh is up to date")
        return 0
    TARGET.write_text(script, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET} ({len(script.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
