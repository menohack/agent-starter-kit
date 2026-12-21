---
paths:
  - "Taskfile.yml"
  - "tools/**"
  - "**/*.sh"
  - "**/*.bash"
---

# Writing scripts

Write tools in Python, stdlib only where you can: it is testable, it runs the same on Windows, and the gates cover it.

- A task runs a Python script or another task, nothing else: `'{{.PY}} tools/<script>.py <args>'` or `task: <name>`. No shell one-liners, `echo`, pipes or multi-line `|` blocks (`verify:task-commands`).
- Shell only where a host demands a shell file (a git hook, a container entrypoint), at most 5 lines, and it `exec`s Python (`verify:shell`).
- Engine commands live in `tools/game.json`, run by `tools/game.py`.
- A script under `tools/` is run by a task, a Claude hook or a git hook (`verify:task-wiring`). A shared module gets a leading `_`.
- Shared helpers raise; only the entry point exits. Pull the decision into a pure function and test it.
- Call other programs with an argument list, not `shell=True`. A command a person configures (`tools/game.json`) is the exception.

## When you must write shell

- Start with `set -euo pipefail` (`set -eu` in `sh`).
- Quote the heredoc delimiter (`<<'EOF'`) unless the body must interpolate. An unquoted body runs `$(...)` and backticks even inside `#` comments.
- `A | B && C` tests B's exit, not A's. State set inside `... | while read` is lost in the subshell.
- Don't hide failures with `2>/dev/null || true`.
- Send a multi-line script to a remote host on stdin, never inline in the SSH command.
