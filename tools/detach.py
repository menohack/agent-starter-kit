"""Run a long command in its own session, so it survives the shell or agent turn that started it.

    detach.py run <name> <command...>   start it at the repo root; output goes to <dir>/<name>.log
    detach.py wait <name> [seconds]     wait for it, print the log tail, exit with its code
    detach.py tail <name> [lines]       print the end of the log and its state
    detach.py list                      every run and its state

<dir> is AGENT_DETACH_DIR, else ~/.agent-detached.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import _repo

_NAME = re.compile(r"^[\w.-]+$")
_STILL_ACTIVE = 259


def state_dir() -> Path:
    path = Path(os.environ.get("AGENT_DETACH_DIR") or Path.home() / ".agent-detached")
    path.mkdir(parents=True, exist_ok=True)
    return path


def files(name: str) -> tuple[Path, Path, Path]:
    if not _NAME.match(name):
        sys.exit(f"detach: bad name {name!r}: letters, digits, '.', '_' and '-' only")
    d = state_dir()
    return d / f"{name}.log", d / f"{name}.pid", d / f"{name}.rc"


def alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return bool(ok) and code.value == _STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def status(name: str) -> str:
    _, pid_file, rc_file = files(name)
    if rc_file.exists():
        return f"exited {rc_file.read_text().strip()}"
    if pid_file.exists() and alive(int(pid_file.read_text().strip())):
        return "running"
    return "died without an exit code (killed, or the machine restarted)"


def run(name: str, argv: list[str]) -> int:
    log, pid_file, rc_file = files(name)
    if not argv:
        sys.exit("detach: run needs a command: run <name> <command...>")
    if status(name) == "running":
        sys.exit(f"detach: {name} is already running; wait for it or pick another name")
    rc_file.unlink(missing_ok=True)
    child = [sys.executable, str(Path(__file__).resolve()), "_child", name, *argv]
    with open(log, "wb") as out:
        options: dict = {"stdin": subprocess.DEVNULL, "stdout": out, "stderr": subprocess.STDOUT,
                         "cwd": _repo.ROOT}
        if os.name == "nt":
            flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            try:
                proc = subprocess.Popen(child, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
            except OSError:
                proc = subprocess.Popen(child, creationflags=flags, **options)
        else:
            proc = subprocess.Popen(child, start_new_session=True, **options)
    pid_file.write_text(str(proc.pid))
    print(f"started {name} (pid {proc.pid}); log: {log}")
    print(f"  follow: task detach:tail -- {name}")
    print(f"  wait:   task detach:wait -- {name}")
    return 0


def child(name: str, argv: list[str]) -> int:
    _, _, rc_file = files(name)
    windows = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    try:
        rc = subprocess.call(argv, stdin=subprocess.DEVNULL, stdout=sys.stdout, stderr=sys.stderr, **windows)
    except FileNotFoundError:
        print(f"detach: command not found: {argv[0]}", flush=True)
        rc = 127
    tmp = rc_file.with_suffix(".rc.tmp")
    tmp.write_text(str(rc))
    os.replace(tmp, rc_file)
    return rc


def tail(name: str, lines: int = 40) -> int:
    log, _, _ = files(name)
    if not log.exists():
        sys.exit(f"detach: no run named {name}")
    text = log.read_text(encoding="utf-8", errors="replace").splitlines()
    print("\n".join(text[-lines:]))
    print(f"[{name}: {status(name)}]")
    return 0


def wait(name: str, timeout_s: float = 3600) -> int:
    log, _, rc_file = files(name)
    if not log.exists():
        sys.exit(f"detach: no run named {name}")
    deadline = time.monotonic() + timeout_s
    while not rc_file.exists():
        if status(name) != "running":
            tail(name)
            return 1
        if time.monotonic() > deadline:
            tail(name)
            print(f"detach: {name} still running after {timeout_s:.0f}s")
            return 124
        time.sleep(1)
    tail(name)
    return int(rc_file.read_text().strip())


def list_runs() -> int:
    for log in sorted(state_dir().glob("*.log")):
        print(f"{log.stem}: {status(log.stem)}")
    return 0


def main(args: list[str]) -> int:
    if not args:
        print(__doc__)
        return 2
    verb, rest = args[0], args[1:]
    if verb == "list":
        return list_runs()
    if not rest:
        sys.exit(f"detach: {verb} needs a name")
    name, extra = rest[0], rest[1:]
    if verb == "run":
        return run(name, extra)
    if verb == "_child":
        return child(name, extra)
    if verb == "tail":
        return tail(name, int(extra[0]) if extra else 40)
    if verb == "wait":
        return wait(name, float(extra[0]) if extra else 3600)
    sys.exit(f"detach: unknown verb {verb!r}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
