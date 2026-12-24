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
- No shell scripts (`verify:shell`). A git hook or a container entrypoint is a Python file with a `#!/usr/bin/env python3` line and no extension.
- Engine commands live in `tools/game.json`, run by `tools/game.py`.
- A script under `tools/` is run by a task, a Claude hook or a git hook (`verify:task-wiring`). A shared module gets a leading `_`.
- Shared helpers raise; only the entry point exits. Pull the decision into a pure function and test it.
- Call other programs with an argument list, not `shell=True`. A command a person configures (`tools/game.json`) is the exception.
