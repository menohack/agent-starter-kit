"""Refuse shell scripts: *.sh, *.bash, and any file whose #! line runs a shell, minus exempt_globs in gates.json.

Python is testable, runs the same on Windows, and the other gates cover it.
"""
from __future__ import annotations

import fnmatch
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

_SHELL_SHEBANG = re.compile(r"#!.*\b(?:ba|da|k|z)?sh\b")


def is_shell(path: str, text: str) -> bool:
    return path.endswith((".sh", ".bash")) or _SHELL_SHEBANG.match(text) is not None


def main() -> int:
    exempt = _repo.config().get("exempt_globs", [])
    problems = [f"{path}: a shell script" for path in _repo.repo_files()
                if not any(fnmatch.fnmatchcase(path, g) for g in exempt) and is_shell(path, _repo.read_text(path) or "")]
    return _repo.report("shell", problems, f"rewrite it in Python ({_repo.kit_path('.claude/rules/scripts.md')})")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("shell", main))
