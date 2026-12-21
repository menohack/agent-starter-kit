"""List the docs that name a file changed since the base revision, so the author re-reads them."""
from __future__ import annotations

import posixpath
import sys

import _repo

GENERIC_NAMES = {"README.md", "AGENTS.md", "CLAUDE.md", "Taskfile.yml", "__init__.py", "index.md", "main.py"}


def affected(changed: list[str], docs: dict[str, str]) -> dict[str, list[str]]:
    result = {}
    for doc, text in sorted(docs.items()):
        hits = [c for c in changed if c != doc and (
            c in text or (posixpath.basename(c) not in GENERIC_NAMES and posixpath.basename(c) in text))]
        if hits:
            result[doc] = hits
    return result


def main() -> int:
    changed = _repo.changed_files(_repo.base())
    docs = {p: t for p in _repo.repo_files() if p.endswith(".md") and (t := _repo.read_text(p)) is not None}
    hits = affected(changed, docs)
    if not hits:
        print(f"no doc names any of the {len(changed)} changed file(s)")
    for doc, files in hits.items():
        print(f"{doc}: names {', '.join(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(_repo.run_gate("docs-affected", main))
