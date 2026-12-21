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
- Unit tests are deterministic: no network, no real time, no state shared between cases; seed randomness.

## Checks against a running system

- Check invariants, not only status codes: totals balance, an effect happens exactly once, nothing is left stuck, a copy agrees with its source.
- Never use a fixed sleep as synchronization. Poll for the expected state with a bounded timeout, then fail with what was last seen.
- Give each run its own identifiers, so the check passes on a system that already has data, and passes when run twice.
- Restore anything global the check changes, even when it fails.
- Exit non-zero on any failed expectation. A check that can't fail is not a check.
- Exercise a change to messaging, idempotency or a multi-step operation under failure too: the cases are in [microservices.md](../../docs/microservices.md#testing).
- Test from the client class that uses the path. A probe from another host can take a different route.
- A path only people trigger needs a scheduled smoke test, or its regressions have no heartbeat.
