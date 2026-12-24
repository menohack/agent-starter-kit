"""Pre-push hook: refuse to push a commit whose content has not passed `task presubmit`."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _presubmit  # noqa: E402
import _repo  # noqa: E402


def pushed(stdin: str) -> list[tuple[str, str]]:
    """(local ref, commit) for each ref being pushed; a deleted ref has a commit of zeros and is left out."""
    rows = [line.split() for line in stdin.splitlines() if line.strip()]
    if any(len(row) != 4 for row in rows):
        raise _repo.GateError("cannot read what git is pushing")
    return [(row[0], row[1]) for row in rows if row[1].strip("0")]


def main() -> int:
    passed = set(_presubmit.passed(_presubmit.record_path()))
    problems = [f"{ref} ({sha[:12]}): this content has not passed presubmit" for ref, sha in pushed(sys.stdin.read())
                if _presubmit.tree_of(sha) not in passed]
    return _repo.report("presubmit-passed", problems, "commit everything, run `task presubmit`, then push",
                        escape="ALLOW_UNCHECKED_PUSH")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("presubmit-passed", main))
