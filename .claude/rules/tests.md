---
paths:
  - "**/*_test.*"
  - "**/*Test*.*"
  - "**/*.test.*"
  - "**/tests/**"
  - "tools/verify/**"
---

# Writing tests

- Pull the decision out of the I/O into a pure function, and test that function with captured real data.
- One case per shape the code claims to tell apart, not one per threshold. Keep the real false positive that prompted a fix as a regression case, beside a real true positive.
- For a gate: test what it refuses, what it passes, and the case that matters most (the thing it must never touch). Pin the positive half too, so the rule can't be met by deleting the step.
- A refusal path that must not reach the outside: stub the client and assert zero calls.
- Stubbing `sleep`: stub the clock too, or bound the wait by a count. A wall-clock deadline around a no-op sleep is a busy loop.
- Name tests without fail, error, fatal, panic or crash: the log gate scores those words.
- Deterministic: no network, no real time, no state shared between cases; seed randomness.
- Test from the client class that uses the path. A probe from another host can take a different route.
- A path only people trigger needs a scheduled smoke test, or its regressions have no heartbeat.
