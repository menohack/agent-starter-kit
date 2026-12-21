"""Classify repo paths as source or test, from the "tests" section of gates.json."""
from __future__ import annotations

import fnmatch
import re

import _repo

POLICY = _repo.kit_path(".claude/rules/testing-policy.md")
_TRAILER = "Test-Exception"


def _any(path: str, globs: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, g) for g in globs)


def kind(path: str, tests_cfg: dict) -> str | None:
    """'test', 'source', or None for a path neither glob set claims or one that is excluded."""
    if _any(path, tests_cfg.get("exclude", [])):
        return None
    if _any(path, tests_cfg.get("test_globs", [])):
        return "test"
    if _any(path, tests_cfg.get("source_globs", [])):
        return "source"
    return None


def exception_reason(message: str) -> str | None:
    """The reason in a commit message's `Test-Exception: <reason>` trailer, if it has one."""
    match = re.search(rf"(?im)^{_TRAILER}:[ \t]*(\S.*)$", message)
    return match.group(1).strip() if match else None
