"""Refuse a Taskfile.yml command that is not a Python script under tools/ or another task.

Each `cmds:` item must be `task: <name>`, `task <args>`, or `{{.PY}} tools/<script>.py <args>` naming a script that
exists. Logic in Python is testable, portable to Windows, and covered by the gates; logic in a shell one-liner is none
of those.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

TASKFILE = "Taskfile.yml"
_PY_SCRIPT = re.compile(r"^\{\{\s*\.PY\s*\}\}\s+(tools/\S+\.py)(\s|$)")


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def judge(command: str, files: set[str]) -> str | None:
    """None when the command is allowed, else the reason it is not."""
    if re.match(r"^task:\s*\S", command) or re.match(r"^task\s", command):
        return None
    match = _PY_SCRIPT.match(_unquote(command))
    if match is None:
        return "not a Python script under tools/ or a task"
    if match.group(1) not in files:
        return f"{match.group(1)} does not exist"
    return None


def problems(text: str, files: set[str]) -> list[str]:
    found = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        i += 1
        if not stripped.startswith("cmds:"):
            continue
        if stripped != "cmds:":
            found.append(f"{TASKFILE}:{i}: write cmds as a block list, one item per line")
            continue
        block_indent = _indent(line)
        item_is_task = False
        while i < len(lines):
            item = lines[i]
            body = item.strip()
            if body and not body.startswith("#") and _indent(item) <= block_indent:
                break
            i += 1
            if not body or body.startswith("#"):
                continue
            if body.startswith("- "):
                value = body[2:].strip()
                item_is_task = value.startswith("task:")
                if value in ("|", ">", "|-", ">-"):
                    reason = "a multi-line shell script"
                else:
                    reason = judge(value, files)
                if reason:
                    found.append(f"{TASKFILE}:{i}: {value[:80]}: {reason}")
            elif not item_is_task:
                found.append(f"{TASKFILE}:{i}: {body[:80]}: part of a multi-line command")
    return found


def main() -> int:
    text = _repo.read_text(TASKFILE)
    if text is None:
        raise _repo.GateError(f"no {TASKFILE}")
    if "cmds:" not in text:
        raise _repo.GateError(f"{TASKFILE} has no cmds: the parser no longer matches its layout")
    return _repo.report("task-commands", problems(text, set(_repo.repo_files())),
                        "move the logic into a Python script under tools/ and call it as "
                        "'{{.PY}} tools/<script>.py' " f"({_repo.kit_path('.claude/rules/scripts.md')})")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("task-commands", main))
