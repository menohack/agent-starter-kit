"""Run the gates for one phase, each in its own process under a time cap (and a memory cap on POSIX). Exits 1 if any fails.

    lint.py                       tools/verify/*.py, plus every *_test.py under tools
    lint.py --phase after-tests   tools/verify/after-tests/*.py: gates that read test output, such as the coverage report
    lint.py --phase presubmit     tools/verify/presubmit/*.py: gates too slow for every change, run before merge
    lint.py --gate <name>         one gate from any phase; dashes in the name become underscores

In a repo that holds the kit as a submodule, the gates are the kit's plus the repo's own in the same folders, and the
tests are the repo's own: the kit's tests run in the kit.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from _repo import KIT, ROOT

ROOTS = list(dict.fromkeys((KIT, ROOT)))
VERIFY = "tools/verify"
PHASE_DIRS = {"lint": VERIFY, "after-tests": f"{VERIFY}/after-tests", "presubmit": f"{VERIFY}/presubmit"}
TIME_LIMIT_S = {"lint": 300, "after-tests": 300, "presubmit": 3600}
MEMORY_LIMIT_MB = 1024


def is_gate(name: str) -> bool:
    return name.endswith(".py") and not name.startswith("_") and not name.endswith("_test.py")


def gates(phase: str) -> list[Path]:
    return [p for root in ROOTS for p in sorted((root / PHASE_DIRS[phase]).glob("*.py")) if is_gate(p.name)]


def find_gate(name: str) -> tuple[str, Path] | None:
    file = name.replace("-", "_") + ".py"
    return next(((phase, root / d / file) for root in ROOTS for phase, d in PHASE_DIRS.items()
                 if (root / d / file).is_file()), None)


def tests() -> list[Path]:
    return sorted(p for p in (ROOT / "tools").rglob("*_test.py") if "__pycache__" not in p.parts)


def _cap_memory() -> None:
    import resource
    limit = MEMORY_LIMIT_MB * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))


def run(path: Path, time_limit: int) -> tuple[bool, str, float]:
    extra = {"preexec_fn": _cap_memory} if os.name == "posix" else {}
    paths = [str(KIT / "tools"), os.environ.get("PYTHONPATH", "")]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in paths if p)}
    start = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, str(path)], cwd=ROOT, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=time_limit, **extra)
    except subprocess.TimeoutExpired:
        return False, (f"killed after {time_limit}s. Bound its waits by a count, "
                       "or stub the clock along with sleep."), float(time_limit)
    output = (proc.stdout + proc.stderr).strip()
    if proc.returncode < 0 or "MemoryError" in output:
        output += f"\n(hit the {MEMORY_LIMIT_MB} MB cap or was killed: look for an unbounded loop or buffer)"
    return proc.returncode == 0, output, time.monotonic() - start


def _arg(argv: list[str], flag: str) -> str | None:
    return argv[argv.index(flag) + 1] if flag in argv[:-1] else None


def main(argv: list[str]) -> int:
    gate = _arg(argv, "--gate")
    if gate is not None:
        found = find_gate(gate)
        if found is None:
            print(f"lint: no gate {gate!r} in {', '.join(PHASE_DIRS.values())}")
            return 2
        phase, path = found
        items, verbose = [path], True
    else:
        phase = _arg(argv, "--phase") or "lint"
        if phase not in PHASE_DIRS:
            print(f"lint: unknown phase {phase!r}; one of {', '.join(PHASE_DIRS)}")
            return 2
        items, verbose = gates(phase) + (tests() if phase == "lint" else []), phase != "lint"
    if os.name != "posix":
        print(f"note: the {MEMORY_LIMIT_MB} MB memory cap is enforced on POSIX only")
    failed = []
    for path in items:
        name = path.relative_to(ROOT).as_posix()
        ok, output, seconds = run(path, TIME_LIMIT_S[phase])
        print(f"{'PASS' if ok else 'FAIL'} {name} ({seconds:.1f}s)")
        if not ok:
            failed.append(name)
        if (not ok or verbose) and output:
            print("    " + output.replace("\n", "\n    "))
    print(f"\n{phase}: {len(failed)} of {len(items)} failed: {', '.join(failed)}" if failed
          else f"\n{phase}: all {len(items)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
