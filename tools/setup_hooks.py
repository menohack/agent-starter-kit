"""Point git at tools/git-hooks, which holds the partial-commit guard and the presubmit-before-push check."""
from __future__ import annotations

import subprocess
import sys

import _repo

if __name__ == "__main__":
    sys.exit(subprocess.run(["git", "config", "core.hooksPath", _repo.kit_path("tools/git-hooks")],
                            cwd=_repo.ROOT).returncode)
