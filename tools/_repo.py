"""Git, config and reporting helpers shared by the gates and hooks under tools/."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Callable, Iterator

KIT = Path(__file__).resolve().parents[1]
CONFIG = "tools/verify/gates.json"
_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


class GateError(Exception):
    pass


def find_root(kit: Path) -> Path:
    """The repository to check: KIT_HOST when set, the repo that holds the kit as a submodule, else the kit's own tree."""
    explicit = os.environ.get("KIT_HOST")
    if explicit:
        return Path(explicit).resolve()
    # Inside a git hook, GIT_DIR and GIT_INDEX_FILE name the host, so git would answer for the host and not the kit.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        proc = subprocess.run(["git", "rev-parse", "--show-superproject-working-tree"], cwd=kit, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return kit
    host = proc.stdout.strip()
    return Path(host).resolve() if proc.returncode == 0 and host else kit


ROOT = find_root(KIT)


def kit_path(path: str) -> str:
    """A kit file's path as a reader at ROOT must type it."""
    try:
        return (KIT / path).relative_to(ROOT).as_posix()
    except ValueError:
        return (KIT / path).as_posix()


def git_bytes(*args: str, cwd: Path | None = None) -> bytes:
    try:
        proc = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=cwd or ROOT, capture_output=True)
    except FileNotFoundError as exc:
        raise GateError("git is not installed") from exc
    if proc.returncode != 0:
        raise GateError(f"git {' '.join(args)}: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def git(*args: str, cwd: Path | None = None) -> str:
    return git_bytes(*args, cwd=cwd).decode("utf-8", errors="replace")


def _lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line]


def has_head() -> bool:
    try:
        git("rev-parse", "--verify", "-q", "HEAD")
    except GateError:
        return False
    return True


def base(default: str | None = None) -> str | None:
    """The revision diff-based gates compare against: the merge base with VERIFY_BASE (or the gate's default branch), else HEAD, else None before the first commit."""
    if not has_head():
        return None
    ref = os.environ.get("VERIFY_BASE") or default
    if not ref:
        return "HEAD"
    try:
        return git("merge-base", ref, "HEAD").strip()
    except GateError as exc:
        raise GateError(f"cannot find the merge base with {ref}: set VERIFY_BASE to the branch this work "
                        "merges into, or tests.base_ref in tools/verify/gates.json") from exc


def commit_messages(ref: str | None) -> list[tuple[str, str]]:
    """(sha, message) for each commit in ref..HEAD, oldest first."""
    if ref is None or ref == "HEAD":
        return []
    raw = git("log", "--reverse", "--format=%H%x1f%B%x1e", f"{ref}..HEAD")
    entries = []
    for record in raw.split("\x1e"):
        if "\x1f" in record:
            sha, body = record.split("\x1f", 1)
            entries.append((sha.strip(), body.strip()))
    return entries


def untracked() -> list[str]:
    return _lines(git("ls-files", "--others", "--exclude-standard"))


def repo_files() -> list[str]:
    tracked = _lines(git("ls-files", "--cached"))
    return sorted(p for p in set(tracked) | set(untracked()) if (ROOT / p).is_file())


def changed_files(ref: str | None = "HEAD") -> list[str]:
    """Files added, copied, modified or renamed since ref (see base()), untracked files included; every file when ref is None."""
    if ref is None:
        return repo_files()
    return sorted(set(_lines(git("diff", "--name-only", "--ignore-submodules", "--diff-filter=ACMR", ref))) | set(untracked()))


def read_text(path: str) -> str | None:
    """A repo file's text, or None for a binary or unreadable file."""
    try:
        data = (ROOT / path).read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def parse_diff(diff: str) -> Iterator[tuple[str, int, str]]:
    path: str | None = None
    line_no = 0
    in_hunk = False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            path, in_hunk = None, False
        elif not in_hunk and line.startswith("+++ "):
            target = line[4:]
            path = None if target == "/dev/null" else target[2:] if target.startswith("b/") else target
        elif line.startswith("@@"):
            match = _HUNK.match(line)
            line_no, in_hunk = (int(match.group(1)), True) if match else (0, False)
        elif in_hunk and path and line.startswith("+"):
            yield path, line_no, line[1:]
            line_no += 1
        elif in_hunk and line.startswith(" "):
            line_no += 1


def added_lines(ref: str | None = "HEAD") -> Iterator[tuple[str, int, str]]:
    """(path, line number, text) for every line added since ref (see base()), untracked files included."""
    if ref is not None:
        yield from parse_diff(git("diff", "-U0", "--no-color", "--no-ext-diff", "--diff-filter=ACMR", ref))
    for path in repo_files() if ref is None else untracked():
        text = read_text(path)
        if text is not None:
            for number, line in enumerate(text.splitlines(), 1):
                yield path, number, line


def merge(defaults: dict, overrides: dict) -> dict:
    """Overrides win key by key, at any depth; a list replaces the default list."""
    merged = dict(defaults)
    for key, value in overrides.items():
        both = isinstance(value, dict) and isinstance(merged.get(key), dict)
        merged[key] = merge(merged[key], value) if both else value
    return merged


def config(path: str = CONFIG) -> dict:
    """The kit's config file, with the host's file at the same path merged over it."""
    result: dict = {}
    for root in dict.fromkeys((KIT, ROOT)):
        file = root / path
        if root != KIT and not file.exists():
            continue
        try:
            result = merge(result, json.loads(file.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            raise GateError(f"cannot read {file.as_posix()}: {exc}") from exc
    return result


def report(gate: str, problems: list[str], fix: str, escape: str | None = None) -> int:
    if not problems:
        print(f"ok ({gate})")
        return 0
    allowed = escape is not None and os.environ.get(escape) == "1"
    print(f"{'WARN' if allowed else 'REFUSED'} ({gate}): {len(problems)} problem(s)")
    for problem in problems:
        print(f"  {problem}")
    print(f"fix: {fix}")
    if allowed:
        print(f"allowed by {escape}=1: say why in the commit message")
        return 0
    if escape:
        print(f"deliberate exception: set {escape}=1 and say why in the commit message")
    return 1


def run_gate(gate: str, body: Callable[[], int]) -> int:
    try:
        return body()
    except GateError as exc:
        print(f"REFUSED ({gate}): {exc}")
        return 1
