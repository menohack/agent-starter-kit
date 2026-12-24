"""Bracket a presubmit run, so the pre-push hook can tell that exactly this content passed.

    presubmit_record.py begin   remember the committed content about to be checked
    presubmit_record.py pass    every check passed: record that content, unless it changed during the run
"""
from __future__ import annotations

import sys
from pathlib import Path

import _presubmit
import _repo


def begin(started: Path) -> None:
    tree = _presubmit.clean_tree()
    started.write_text(tree or "", encoding="utf-8")
    if tree is None:
        print("note: there are uncommitted changes, so this run will not count for a push")


def finish(started: Path, record: Path) -> bool:
    before = started.read_text(encoding="utf-8").strip() if started.exists() else ""
    started.unlink(missing_ok=True)
    if not before or _presubmit.clean_tree() != before:
        print("presubmit passed, but not for a commit: commit everything and run it again before pushing")
        return False
    _presubmit.add(record, before)
    print(f"presubmit passed for tree {before[:12]}: it can be pushed")
    return True


def main(argv: list[str]) -> int:
    if argv not in (["begin"], ["pass"]):
        print(__doc__)
        return 2
    try:
        started = _repo.ROOT / _repo.git("rev-parse", "--git-path", "presubmit-started").strip()
        if argv == ["begin"]:
            begin(started)
        else:
            finish(started, _presubmit.record_path())
    except _repo.GateError as exc:
        print(f"REFUSED (presubmit-record): {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
