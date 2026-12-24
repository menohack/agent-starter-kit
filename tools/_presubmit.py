"""The record of which trees passed `task presubmit`: written at the end of a passing run, read by the pre-push hook."""
from __future__ import annotations

from pathlib import Path

import _repo

RECORD = "presubmit-passed"
KEEP = 200


def record_path() -> Path:
    """In the shared git folder, so a run in one worktree counts when another pushes the same content."""
    return (_repo.ROOT / _repo.git("rev-parse", "--git-common-dir").strip()) / RECORD


def tree_of(revision: str) -> str:
    return _repo.git("rev-parse", "--verify", f"{revision}^{{tree}}").strip()


def clean_tree() -> str | None:
    """The committed content being checked, or None when uncommitted changes would make the run about something else."""
    return None if _repo.git("status", "--porcelain").strip() else tree_of("HEAD")


def passed(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").split()
    except FileNotFoundError:
        return []


def add(path: Path, tree: str) -> None:
    kept = [t for t in passed(path) if t != tree][-(KEEP - 1):]
    path.write_text("\n".join([*kept, tree]) + "\n", encoding="utf-8", newline="\n")
