"""Keep shell scripts to launchers: refuse one over MAX_LINES lines of code, then run shellcheck over all of them.

Shell scripts are *.sh, *.bash and the git hooks, minus exempt_globs in gates.json. Logic belongs in Python, which is
testable and runs the same on Windows. Refuses when shellcheck is missing and there are scripts to check.
"""
from __future__ import annotations

import fnmatch
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

MAX_LINES = 5


def shell_files(files: list[str], exempt: list[str]) -> list[str]:
    return sorted(f for f in files if (f.endswith((".sh", ".bash")) or f.startswith("tools/git-hooks/"))
                  and not any(fnmatch.fnmatchcase(f, g) for g in exempt))


def code_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#"))


def too_long(scripts: dict[str, str]) -> list[str]:
    return [f"{path}: {n} lines of shell; the limit is {MAX_LINES}" for path, text in sorted(scripts.items())
            if (n := code_lines(text)) > MAX_LINES]


def main() -> int:
    targets = shell_files(_repo.repo_files(), _repo.config().get("exempt_globs", []))
    if not targets:
        print("ok (shell): no shell scripts")
        return 0
    long_scripts = too_long({path: _repo.read_text(path) or "" for path in targets})
    if long_scripts:
        return _repo.report("shell", long_scripts,
                            "move the logic into a Python script under tools/ and leave the shell file a one-line "
                            f"launcher that execs it ({_repo.kit_path('.claude/rules/scripts.md')})")
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        return _repo.report("shell", [f"shellcheck is not installed; {len(targets)} script(s) unchecked"],
                            "install shellcheck: https://github.com/koalaman/shellcheck#installing",
                            escape="ALLOW_NO_SHELLCHECK")
    proc = subprocess.run([shellcheck, "-x", "--format=gcc", *targets], cwd=_repo.ROOT,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    findings = [line for line in proc.stdout.splitlines() if line.strip()]
    if proc.returncode != 0 and not findings:
        findings = [proc.stderr.strip() or f"shellcheck exited {proc.returncode}"]
    return _repo.report("shell", findings, f"fix each finding ({_repo.kit_path('.claude/rules/scripts.md')})")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("shell", main))
