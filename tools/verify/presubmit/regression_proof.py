"""Refuse a bug-fix commit (one with a `Fixes:` trailer) unless it adds or changes a test that fails without the fix.

For each such commit, `tools/game.py test` runs twice, each time in a fresh worktree with TEST_FILES set to the tests
the commit touched: on the commit, where it must pass, and on its parent with those tests copied in, where it must
fail. Passing on the parent means the tests do not reproduce the bug; failing on the commit means nothing is proven,
which also catches a broken command. A `Test-Exception: <reason>` trailer on the commit skips it.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[1])]
import _repo  # noqa: E402
import _testfiles  # noqa: E402

_FIXES = re.compile(r"(?im)^Fixes:[ \t]*\S")
TAIL_CHARS = 1500
TIMEOUT_S = 1800
TEST_COMMAND = [sys.executable, str(_repo.KIT / "tools" / "game.py"), "test"]


def fix_commits(entries: list[tuple[str, str]]) -> list[str]:
    return [sha for sha, message in entries if _FIXES.search(message) and not _testfiles.exception_reason(message)]


def touched_tests(root: Path, sha: str, tests_cfg: dict) -> list[str]:
    names = _repo.git("diff-tree", "--no-commit-id", "--name-only", "-r", "--diff-filter=AM", sha, cwd=root)
    return [p for p in names.splitlines() if p and _testfiles.kind(p, tests_cfg) == "test"]


def run_tests(root: Path, rev: str, sha: str, tests: list[str], command: list[str]) -> tuple[bool, str]:
    """(passed, output tail) for the command in a worktree of rev, with the test files as they are in sha."""
    scratch = Path(tempfile.mkdtemp(prefix="regression-proof-"))
    worktree = scratch / "tree"
    try:
        _repo.git("worktree", "add", "--detach", str(worktree), rev, cwd=root)
        _repo.git("checkout", sha, "--", *tests, cwd=worktree)
        # A fresh worktree has no submodules checked out, so the kit runs from here and is told which tree to test.
        env = {**os.environ, "TEST_FILES": " ".join(tests), "KIT_HOST": str(worktree)}
        try:
            proc = subprocess.run(command, cwd=worktree, env=env, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return False, f"`{' '.join(command)}` took over {TIMEOUT_S}s"
        except OSError as exc:
            return False, f"cannot run `{' '.join(command)}`: {exc}"
        return proc.returncode == 0, (proc.stdout + proc.stderr)[-TAIL_CHARS:]
    finally:
        try:
            _repo.git("worktree", "remove", "--force", str(worktree), cwd=root)
        except _repo.GateError:
            pass
        shutil.rmtree(scratch, ignore_errors=True)
        _repo.git("worktree", "prune", cwd=root)


def check(root: Path, entries: list[tuple[str, str]], tests_cfg: dict, command: list[str]) -> list[str]:
    problems = []
    for sha in fix_commits(entries):
        tests = touched_tests(root, sha, tests_cfg)
        if not tests:
            problems.append(f"{sha[:10]}: a Fixes: commit that adds or changes no test")
            continue
        try:
            _repo.git("rev-parse", "--verify", "-q", f"{sha}^", cwd=root)
        except _repo.GateError:
            continue
        passed_with_fix, output = run_tests(root, sha, sha, tests, command)
        if not passed_with_fix:
            problems.append(f"{sha[:10]}: {', '.join(tests)} fail even with the fix, or the command is broken; "
                            f"nothing is proven.\n    {output.strip()[-400:]}".rstrip())
            continue
        passed_without_fix, output = run_tests(root, f"{sha}^", sha, tests, command)
        if passed_without_fix:
            problems.append(f"{sha[:10]}: {', '.join(tests)} pass without the fix, so they do not reproduce the "
                            f"bug.\n    {output.strip()[-400:]}".rstrip())
    return problems


def main() -> int:
    tests_cfg = _repo.config().get("tests")
    if not tests_cfg:
        raise _repo.GateError("gates.json has no tests section")
    entries = _repo.commit_messages(_repo.base(tests_cfg.get("base_ref")))
    return _repo.report("regression-proof", check(_repo.ROOT, entries, tests_cfg, TEST_COMMAND),
                        "make the test reproduce the bug: it must fail on the commit's parent and pass with the fix "
                        f"({_testfiles.POLICY})")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("regression-proof", main))
