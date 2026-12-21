"""Refuse comments that carry no lasting meaning: issue and plan references, history, notes to a reviewer, banners and commented-out code. Checks only lines added since the base revision."""
from __future__ import annotations

import fnmatch
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

HASH_EXTS = {".py", ".sh", ".bash", ".ps1", ".psm1", ".yml", ".yaml", ".toml", ".gd", ".rb", ".pl", ".tf", ".hcl"}
SLASH_EXTS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".inl", ".cs", ".java", ".kt", ".js", ".jsx", ".ts",
              ".tsx", ".go", ".rs", ".swift", ".glsl", ".hlsl", ".usf", ".ush", ".shader", ".compute", ".zig", ".dart"}
DASH_EXTS = {".lua", ".sql"}

_HASH = re.compile(r"(?:^|\s)#(?!!)\s?(.*)$")
_SLASH = re.compile(r"(?:^|\s)//+\s?(.*)$")
_BLOCK = re.compile(r"^\s*(?:/\*+|\*(?=\s|$))\s?(.*?)\s*(?:\*/)?\s*$")
_DASH = re.compile(r"(?:^|\s)--\s?(.*)$")

_C_CODE_END = re.compile(r"[;{}]\s*$")
_C_CODE_CHAR = re.compile(r"[=(){}]")
_PY_CODE = re.compile(r"^(?:(?:def|class)\s+\w+.*:|import\s+[\w.]+(?:\s+as\s+\w+)?|from\s+[\w.]+\s+import\s+.+|print\(.*\))\s*$")


def build_patterns(issue_prefixes: list[str]) -> list[tuple[str, re.Pattern]]:
    patterns: list[tuple[str, re.Pattern]] = []
    if issue_prefixes:
        alternatives = "|".join(re.escape(p) for p in issue_prefixes)
        patterns.append(("issue reference", re.compile(rf"\b(?:{alternatives})-\d+\b")))
    patterns += [
        ("tracker link", re.compile(r"linear\.app/|atlassian\.net/browse/", re.I)),
        ("plan reference", re.compile(r"\b(?:phase|milestone)\s+\d+\b|\bstep\s+\d+\s*/\s*\d+\b", re.I)),
        ("history", re.compile(
            r"\b(?:we|I)\s+(?:now|changed|switched|added|removed|moved|no longer)\b"
            r"|\b(?:this|the|that)\s+(?:commit|PR|CL)\b"
            r"|\bas of (?:19|20)\d\d\b|\b(?:19|20)\d\d-[01]\d-[0-3]\d\b"
            r"|\b(?:fixed|fixes)\s+(?:a|the)\s+(?:bug|crash|regression)\b"
            r"|\bpreviously,", re.I)),
        ("note to a reviewer", re.compile(
            r"\bas requested\b|\bper (?:the |your )?(?:user|request|review)\b|\b(?:claude|copilot|chatgpt)\b", re.I)),
        ("banner", re.compile(r"^[-=*#/~_+]{4,}|[-=*#/~_+]{4,}$")),
    ]
    return patterns


def comment_text(path: str, line: str) -> tuple[str, str] | None:
    """The comment part of a source line and its kind (hash, slash, block, dash), or None."""
    ext = Path(path).suffix.lower()
    if ext in HASH_EXTS:
        match = _HASH.search(line)
        return (match.group(1), "hash") if match else None
    if ext in SLASH_EXTS:
        match = _BLOCK.match(line)
        if match:
            return match.group(1), "block"
        match = _SLASH.search(line)
        return (match.group(1), "slash") if match else None
    if ext in DASH_EXTS:
        match = _DASH.search(line)
        return (match.group(1), "dash") if match else None
    return None


def looks_like_code(path: str, kind: str, text: str) -> bool:
    if kind == "slash":
        return bool(_C_CODE_END.search(text) and _C_CODE_CHAR.search(text))
    if kind == "hash" and Path(path).suffix.lower() == ".py":
        return bool(_PY_CODE.match(text.strip()))
    return False


def problems_in(path: str, line_no: int, line: str, patterns: list[tuple[str, re.Pattern]]) -> list[str]:
    found = comment_text(path, line)
    if not found:
        return []
    text, kind = found
    shown = line.strip()[:120]
    labels = [label for label, pattern in patterns if pattern.search(text)]
    if looks_like_code(path, kind, text):
        labels.append("commented-out code")
    return [f"{path}:{line_no}: {label}: {shown}" for label in labels]


def main() -> int:
    cfg = _repo.config()
    patterns = build_patterns(cfg.get("issue_prefixes", []))
    exempt = cfg.get("exempt_globs", [])
    problems: list[str] = []
    for path, line_no, line in _repo.added_lines(_repo.base()):
        if not any(fnmatch.fnmatchcase(path, glob) for glob in exempt):
            problems += problems_in(path, line_no, line, patterns)
    return _repo.report("comments", problems,
                        f"rewrite or delete these comments ({_repo.kit_path('AGENTS.md')}, Comments); history goes in the commit message",
                        escape="ALLOW_COMMENT_PATTERNS")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("comments", main))
