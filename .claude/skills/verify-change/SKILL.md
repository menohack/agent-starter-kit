---
name: verify-change
description: Use when an implementation is finished, before reporting it done, handing it off or committing. Runs the checks, finds what they cannot see, and decides what still needs testing.
---

# Verify a change before calling it done

1. Run `task check` and read the whole output. Don't summarize a run you didn't read.
2. For each behaviour you changed, name the test that proves it. If none does, write one ([testing policy](../../rules/testing-policy.md)). A change left untested says why under Limits in the done-note.
3. List what your checks cannot see, and close each gap or report it:
   - you removed or softened a reference: incremental builds keep the stale output, so run `task build:clean`;
   - you built one configuration and CI ships others: run `task presubmit`;
   - code inside a debug-only or platform-only block;
   - you tested on one machine or client class, and the path runs on another.
4. Exercise the changed path once in the running build, headless if possible. Unit tests passing is not the game working.
5. Read the logs from that run. A new warning or error is a failure even when every test passes.
6. Run `task docs:affected` and re-read each doc it lists.
7. If something cost you time, turn it into a gate (`.claude/skills/add-gate/SKILL.md`), or at least one line in the nearest `AGENTS.md`.
8. Report what ran, with real output; what failed; what you skipped and why. For a hand-off, use `.claude/skills/done-note/SKILL.md`.
