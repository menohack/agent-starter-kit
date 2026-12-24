"""Claude Code Stop hook: run `task check` when the working tree changed since the last passing run, and block the turn from ending while it fails.

Exit 2 sends stderr back to Claude and keeps it working. After MAX_BLOCKS blocks in a row it lets the turn end
with a warning to the user, so a check Claude cannot fix never traps the session. ALLOW_STOP_UNCHECKED=1 turns it off.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

CHECK = ["task", "check"]
MAX_BLOCKS = 3
TIMEOUT_S = 840
TAIL_CHARS = 6000


def fingerprint() -> str | None:
    """A hash of every uncommitted change, or None when the tree is clean."""
    status = _repo.git_bytes("status", "--porcelain=v1", "--untracked-files=all")
    if not status.strip():
        return None
    digest = hashlib.sha256(status)
    if _repo.has_head():
        digest.update(_repo.git_bytes("diff", "--binary", "HEAD"))
    else:
        digest.update(_repo.git_bytes("diff", "--binary", "--cached"))
        digest.update(_repo.git_bytes("diff", "--binary"))
    for path in sorted(_repo.untracked()):
        digest.update(path.encode())
        try:
            digest.update((_repo.ROOT / path).read_bytes())
        except OSError:
            pass
    return digest.hexdigest()


def decide(fp: str | None, state: dict, stop_hook_active: bool) -> str:
    if fp is None or fp == state.get("passed"):
        return "skip"
    if stop_hook_active and state.get("consecutive", 0) >= MAX_BLOCKS:
        return "give_up"
    return "run"


def after_failure(state: dict, stop_hook_active: bool) -> dict:
    previous = state.get("consecutive", 0) if stop_hook_active else 0
    return {"passed": state.get("passed"), "consecutive": previous + 1}


def state_path() -> Path:
    return _repo.ROOT / _repo.git("rev-parse", "--git-path", "agent-stop-gate.json").strip()


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run_check() -> tuple[bool, str]:
    try:
        proc = subprocess.run(CHECK, cwd=_repo.ROOT, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT_S)
    except FileNotFoundError:
        return False, "`task` is not on PATH, so `task check` cannot run: run this session inside the dev container, which has it"
    except subprocess.TimeoutExpired:
        return False, f"`task check` took over {TIMEOUT_S}s. Make it faster, or move slow steps to `task presubmit`."
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def main() -> int:
    if os.environ.get("ALLOW_STOP_UNCHECKED") == "1":
        return 0
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        payload = {}
    active = bool(payload.get("stop_hook_active"))
    try:
        fp = fingerprint()
        path = state_path()
    except _repo.GateError:
        return 0
    state = load(path)
    action = decide(fp, state, active)
    if action == "skip":
        return 0
    if action == "give_up":
        print(json.dumps({"systemMessage": f"`task check` still fails after {MAX_BLOCKS} attempts; the turn ended "
                                           "anyway. Treat the change as unfinished."}))
        return 0
    ok, output = run_check()
    path.write_text(json.dumps({"passed": fp, "consecutive": 0} if ok else after_failure(state, active)),
                    encoding="utf-8")
    if ok:
        return 0
    sys.stderr.write("`task check` fails on the current changes. Fix the cause, then finish again. "
                     "Do not weaken or skip the check.\n\n" + output[-TAIL_CHARS:] + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
