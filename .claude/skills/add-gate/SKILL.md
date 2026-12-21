---
name: add-gate
description: Use after a footgun, an ordering mistake or a silent failure cost time, or when asked to enforce a rule. Turns the lesson into a check in tools/verify that refuses fast and prints the fix.
---

# Turn a lesson into a gate

1. State the rule in one sentence, and the exact fix a refused author should apply.
2. Find targets by behaviour, not by a list ("any script that does X without Y"), so new files are covered without registering them.
3. Write `tools/verify/<name>.py` (stdlib only, seconds to run). A gate that reads test output goes in `after-tests/`; one too slow for every change, in `presubmit/`:
   - a pure function that takes paths or text and returns a list of problems;
   - a `main()` that gathers input with `tools/_repo.py` and returns `_repo.report(gate, problems, fix, escape=...)`;
   - `sys.exit(_repo.run_gate("<name>", main))` at the bottom;
   - fail closed: missing or unreadable input is a refusal, never a pass.
4. Write `<name>_test.py` beside it (unittest), covering:
   - every refusal shape, including the real case that prompted the gate;
   - the passing shapes it must leave alone;
   - the positive half, so the rule can't be met by deleting the step it protects.
5. Run the gate with `task verify:<name>`, then `task lint`. Both must pass on the current tree: fix what the new gate finds, or exempt it in `tools/verify/gates.json` and give the reason in the commit message.
6. If the lesson was written in a doc, replace the prose with one line naming the gate.

If no static check can see the problem, build a detector instead: a task that reports live state
and prints a loud `ZERO` row for anything reporting nothing. Or schedule a smoke test for the path.

A refusal reads:

    REFUSED (<name>): <n> problem(s)
      <path>:<line>: <what is wrong>
    fix: <the command or edit that fixes it>
