"""Refuse a markdown file longer than its line budget in gates.json. The first matching pattern wins; fnmatch's * also spans directories."""
from __future__ import annotations

import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402


def budget_for(path: str, budgets: list[list]) -> int | None:
    for pattern, limit in budgets:
        if fnmatch.fnmatchcase(path, pattern):
            return int(limit)
    return None


def over_budget(counts: dict[str, int], budgets: list[list]) -> list[str]:
    problems = []
    for path, count in sorted(counts.items()):
        limit = budget_for(path, budgets)
        if limit is not None and count > limit:
            problems.append(f"{path}: {count} lines, budget {limit}")
    return problems


def main() -> int:
    cfg = _repo.config()
    budgets = cfg.get("doc_budgets")
    if not budgets:
        raise _repo.GateError("gates.json has no doc_budgets")
    exempt = cfg.get("exempt_globs", [])
    counts = {}
    for path in _repo.repo_files():
        if path.endswith(".md") and not any(fnmatch.fnmatchcase(path, g) for g in exempt):
            text = _repo.read_text(path)
            if text is None:
                raise _repo.GateError(f"cannot read {path}")
            counts[path] = len(text.splitlines())
    return _repo.report("doc-budget", over_budget(counts, budgets),
                        "cut repetition and history, or split the file; raise a budget only with the reason in the commit message")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("doc-budget", main))
