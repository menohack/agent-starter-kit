"""Claude Code SessionStart hook: say so when this session's rules are missing, older than the merged ones, or when a merged
worktree was left behind. A missing import loads nothing and prints nothing, so nobody notices on their own.

It compares with the last fetched state of the merged branch and never fetches.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

BASES = ["origin/HEAD", "origin/master", "origin/main"]
RULES = ["CLAUDE.md", "AGENTS.md", ".claude"]
_IMPORT = re.compile(r"^@(\S+)\s*$", re.M)


def missing_imports(root: Path, start: str = "CLAUDE.md") -> list[str]:
    """Files that CLAUDE.md imports, directly or through another import, and that are not there."""
    missing, queue, seen = [], [root / start], set()
    while queue:
        file = queue.pop()
        if file in seen:
            continue
        seen.add(file)
        try:
            text = file.read_text(encoding="utf-8")
        except OSError:
            missing.append(file.relative_to(root).as_posix())
            continue
        queue += [(file.parent / name).resolve() for name in _IMPORT.findall(text) if not name.startswith("~")]
    return sorted(missing)


def submodule_paths(gitmodules: str) -> list[str]:
    return re.findall(r"^\s*path\s*=\s*(\S+)", gitmodules, re.M)


def merged_worktrees(listing: str, base_line: set[str], is_merged) -> list[str]:
    """Worktrees whose branch was merged. One whose commit is on the merged branch's own line has not started yet."""
    found = []
    for block in listing.split("\n\n")[1:]:
        fields = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
        head = fields.get("HEAD", "")
        if "branch" in fields and head not in base_line and is_merged(head):
            found.append(fields["worktree"])
    return found


def is_merged(cherry: str | None) -> bool:
    """From `git cherry <base> <commit>`: no commit whose change the merged branch lacks, rebased copies included."""
    return cherry is not None and not any(line.startswith("+") for line in cherry.splitlines())


def _try_git(*args: str) -> str | None:
    try:
        return _repo.git(*args).strip()
    except _repo.GateError:
        return None


def problems(root: Path) -> list[str]:
    found = []
    if missing := missing_imports(root):
        found.append(f"rules not loaded, because these files are missing: {', '.join(missing)}. "
                     "Run `git submodule update --init` and restart the session")
    base = next((ref for ref in BASES if _try_git("rev-parse", "--verify", "-q", f"{ref}^{{commit}}")), None)
    if base is None:
        return found + ["cannot tell whether these rules are current: there is no origin branch to compare with"]
    modules = root / ".gitmodules"
    paths = RULES + (submodule_paths(modules.read_text(encoding="utf-8")) if modules.exists() else [])
    if stale := _try_git("diff", "--name-only", f"HEAD...{base}", "--", *paths):
        found.append(f"this checkout's rules are older than {base}: {', '.join(stale.splitlines()[:6])}. Read them with "
                     f"`git show {base}:<file>`, and ask the user to update the checkout")
    moved = [line.split()[1] for line in (_try_git("submodule", "status") or "").splitlines() if line.startswith("+")]
    if moved:
        found.append(f"submodules are not at the commit this checkout names: {', '.join(moved)}. Run `git submodule update`")
    line = set((_try_git("rev-list", "--first-parent", "-n", "2000", base) or "").splitlines())
    left = merged_worktrees(_try_git("worktree", "list", "--porcelain") or "", line,
                            lambda sha: is_merged(_try_git("cherry", base, sha)))
    if left:
        found.append(f"merged, and never cleaned up: {', '.join(left)}. Tell the user; remove one only if it is yours")
    return found


def main() -> int:
    found = problems(_repo.ROOT)
    if found:
        text = "Rules check: " + "; ".join(found) + "."
        print(json.dumps({"systemMessage": text, "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
