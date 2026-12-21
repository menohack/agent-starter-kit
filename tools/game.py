"""Run one engine step with the command set for it in the repo's tools/game.json, or refuse while that command is empty.

    game.py <step>    steps: see STEPS
"""
from __future__ import annotations

import subprocess
import sys

import _repo

CONFIG = "tools/game.json"
STEPS = {
    "test": "run the unit tests and write a coverage report to a path in tests.coverage.reports "
            "(tools/verify/gates.json); when TEST_FILES is set, run only those test files",
    "integration": "run the in-engine integration tests",
    "e2e": "launch the packaged build and play a headless match",
    "build_ci": "build every configuration CI ships",
    "build_clean": "do a clean, non-incremental build and cook",
    "nightly": "run the soak, long fuzzing and mutation tests",
}


def command_for(step: str, config: dict) -> str:
    """The configured command; raises ValueError naming the fix when the step is unknown or unset."""
    if step not in STEPS:
        raise ValueError(f"unknown step {step!r}; one of {', '.join(STEPS)}")
    command = str(config.get(step, "")).strip()
    if not command:
        raise ValueError(f'"{step}" is empty in tools/game.json. Set it to a command that does this: {STEPS[step]}.')
    return command


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        command = command_for(argv[0], _repo.config(CONFIG))
    except (_repo.GateError, ValueError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    return subprocess.run(command, shell=True, cwd=_repo.ROOT).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
