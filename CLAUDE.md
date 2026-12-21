@AGENTS.md

## Claude Code only

- Rules in `.claude/rules/` load automatically for the paths they name; skills in `.claude/skills/` load when their description fits. Other agents read the same files through the pointers in `AGENTS.md`.
- The Stop hook (set in the repository's `.claude/settings.json`) runs `task check` whenever the working tree changed since its last pass, and blocks finishing while it fails. Fix the cause. After three blocks in a row it lets the turn end with a warning: report the change as unfinished.
- Don't use background tasks for work that must finish. Use `task detach:run`.
