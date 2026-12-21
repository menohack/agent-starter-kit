"""Refuse a markdown relative link to a missing file, and a `task <name>` that Taskfile.yml does not define."""
from __future__ import annotations

import posixpath
import re
import sys
from pathlib import Path
from typing import Callable
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

_TASK_KEY = re.compile(r"""^  ['"]?([A-Za-z0-9_][\w:.*-]*)['"]?:""")
_INLINE_TASK = re.compile(r"`task ([A-Za-z0-9_][\w:.-]*)")
_FENCED_TASK = re.compile(r"^\s*(?:\$\s*)?task ([A-Za-z0-9_][\w:.-]*)")
_LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def task_names(taskfile: str) -> set[str]:
    names: set[str] = set()
    in_tasks = False
    for line in taskfile.splitlines():
        if re.match(r"^tasks:\s*$", line):
            in_tasks = True
        elif in_tasks and re.match(r"^\S", line):
            in_tasks = False
        elif in_tasks:
            match = _TASK_KEY.match(line)
            if match:
                names.add(match.group(1))
    return names


def task_exists(name: str, names: set[str], gate_exists: Callable[[str], bool]) -> bool:
    if name in names:
        return True
    for defined in names:
        if defined.endswith("*") and name.startswith(defined[:-1]) and len(name) >= len(defined):
            return gate_exists(name[len("verify:"):]) if defined == "verify:*" else True
    return False


def problems(md_path: str, text: str, exists: Callable[[str], bool], task_ok: Callable[[str], bool]) -> list[str]:
    found = []
    in_fence = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        refs = _FENCED_TASK.findall(line) if in_fence else _INLINE_TASK.findall(line)
        found += [f"{md_path}:{line_no}: no task named {ref}" for ref in refs
                  if not ref.endswith(":") and not task_ok(ref)]
        if in_fence:
            continue
        for target in _LINK.findall(line):
            if target.startswith(("#", "<")) or _SCHEME.match(target):
                continue
            target = unquote(target.split("#")[0].split("?")[0])
            if not target:
                continue
            resolved = posixpath.normpath(target.lstrip("/") if target.startswith("/")
                                          else posixpath.join(posixpath.dirname(md_path), target))
            if resolved.startswith(".."):
                found.append(f"{md_path}:{line_no}: link points outside the repo: {target}")
            elif not exists(resolved):
                found.append(f"{md_path}:{line_no}: broken link: {target}")
    return found


def all_task_names(taskfile: str, kit_taskfile: str, kit_path: str) -> set[str]:
    """The Taskfile's own tasks, plus the kit's when it includes the kit's Taskfile."""
    included = re.search(rf"^\s+taskfile:\s*(?:\./)?{re.escape(kit_path)}\s*$", taskfile, re.M)
    return task_names(taskfile) | (task_names(kit_taskfile) if included else set())


def main() -> int:
    kit_taskfile = _repo.KIT / "Taskfile.yml"
    names = all_task_names(_repo.read_text("Taskfile.yml") or "", kit_taskfile.read_text(encoding="utf-8"),
                           _repo.kit_path("Taskfile.yml"))

    def gate_exists(gate: str) -> bool:
        return any((root / "tools" / "verify" / f"{gate.replace('-', '_')}.py").is_file()
                   for root in (_repo.KIT, _repo.ROOT))

    found: list[str] = []
    for path in _repo.repo_files():
        if path.endswith(".md"):
            text = _repo.read_text(path)
            if text is None:
                raise _repo.GateError(f"cannot read {path}")
            found += problems(path, text, lambda p: (_repo.ROOT / p).exists(),
                              lambda n: task_exists(n, names, gate_exists))
    return _repo.report("doc-links", found, "fix the link or the task name, or add the missing task to Taskfile.yml")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("doc-links", main))
