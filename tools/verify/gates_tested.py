"""Refuse a gate in a tools/verify phase folder that has no <name>_test.py beside it."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402
import lint  # noqa: E402


def untested(files: list[str]) -> list[str]:
    present = set(files)
    problems = []
    for directory in lint.PHASE_DIRS.values():
        for f in sorted(files):
            folder, _, name = f.rpartition("/")
            if folder == directory and lint.is_gate(name) and f"{folder}/{name[:-3]}_test.py" not in present:
                problems.append(f"{f}: no {name[:-3]}_test.py")
    return problems


def main() -> int:
    files = _repo.repo_files()
    if _repo.ROOT == _repo.KIT and not any(f.startswith(lint.VERIFY + "/") for f in files):
        raise _repo.GateError(f"no files under {lint.VERIFY}/")
    return _repo.report("gates-tested", untested(files),
                        "write the test: what the gate refuses, what it passes, and the case that matters most")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("gates-tested", main))
