"""Refuse a script under tools/ that nothing runs: every one must be named by Taskfile.yml, .claude/settings.json or a git hook. Gates in tools/verify are found by lint, and _-prefixed modules are imported."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

SCRIPT_EXTS = {".py", ".sh", ".bash", ".ps1"}
REFERENCE_FILES = ["Taskfile.yml", ".claude/settings.json"]
REFERENCE_DIRS = ["tools/git-hooks"]


def scripts(files: list[str]) -> list[str]:
    return sorted(
        f for f in files
        if f.startswith("tools/") and not f.startswith("tools/verify/")
        and Path(f).suffix in SCRIPT_EXTS
        and not Path(f).name.startswith("_") and not f.endswith("_test.py")
    )


def unwired(candidates: list[str], references: str) -> list[str]:
    return [f"{s}: not run by any task, Claude hook or git hook" for s in candidates if s not in references]


def main() -> int:
    files = _repo.repo_files()
    references = []
    for path in REFERENCE_FILES + [f for f in files if any(f.startswith(d + "/") for d in REFERENCE_DIRS)]:
        text = _repo.read_text(path)
        if text is not None:
            references.append(text)
    if not references:
        raise _repo.GateError("found no Taskfile.yml, .claude/settings.json or git hooks to check against")
    return _repo.report("task-wiring", unwired(scripts(files), "\n".join(references)),
                        "add a task that runs the script (or delete it); a library module gets a leading _")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("task-wiring", main))
