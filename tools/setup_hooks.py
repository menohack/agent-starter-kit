"""Point git at tools/git-hooks, which holds the partial-commit guard."""
from __future__ import annotations

import subprocess
import sys

if __name__ == "__main__":
    sys.exit(subprocess.run(["git", "config", "core.hooksPath", "tools/git-hooks"]).returncode)
