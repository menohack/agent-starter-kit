"""Pre-commit hook: refuse a commit that leaves part of the change behind in the directories it touches."""
from __future__ import annotations

import posixpath
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402


def strays(staged: list[str], unstaged: list[str], untracked: list[str]) -> list[str]:
    dirs = {posixpath.dirname(p) for p in staged}
    staged_set = set(staged)
    found = [f"{p}: {'edited again after staging' if p in staged_set else 'modified but not staged'}"
             for p in sorted(set(unstaged)) if posixpath.dirname(p) in dirs]
    found += [f"{p}: new file, never added" for p in sorted(set(untracked)) if posixpath.dirname(p) in dirs]
    return found


def main() -> int:
    staged = _repo.git("diff", "--cached", "--name-only").splitlines()
    if not staged:
        return 0
    unstaged = _repo.git("diff", "--name-only", "--ignore-submodules=dirty").splitlines()
    return _repo.report("partial-commit", strays(staged, unstaged, _repo.untracked()),
                        "git add the files that belong to this change, or move unrelated work out of these directories",
                        escape="ALLOW_PARTIAL")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("partial-commit", main))
