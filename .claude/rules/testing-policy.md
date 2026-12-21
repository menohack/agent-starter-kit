---
paths:
  - "**/*.c"
  - "**/*.cc"
  - "**/*.cpp"
  - "**/*.h"
  - "**/*.hpp"
  - "**/*.cs"
  - "**/*.py"
  - "**/*.gd"
  - "**/*.rs"
  - "**/*.go"
  - "**/*.ts"
  - "**/*.lua"
---

# Testing policy

Every behaviour change ships with a test that fails without it.

| Tier | Run | Requires |
|---|---|---|
| `task check` | the Stop hook, every change | lint; unit tests writing a coverage report; changed source lines at least 80% covered (`verify:diff-coverage`) |
| `task presubmit` | before merge, and in CI | `check`; every `Fixes:` commit adds a test that fails on its parent (`verify:regression-proof`); every shipped build; integration tests; the packaged build launched headless and a headless match played |
| `task nightly` | on a schedule | soak with bots, long fuzzing, mutation testing of recently changed files |

## Which test to write

- Pure logic: a unit test.
- Parsers and save, replay or network formats: property-based or fuzz tests, plus golden files of old versions that must still load.
- Simulation and netcode: a determinism test (the same inputs give the same per-frame state hash).
- Gameplay that needs the engine: an integration test in a test map.
- A full loop (join, play, record the result): the end-to-end match.
- A bug fix: write the test first and watch it fail. A test that fails only because the old code does not compile proves little; call interfaces that already existed.
- How to write them: [tests.md](tests.md).

## Exceptions

- Code no unit test can reach (rendering, platform glue): add its glob to `tests.coverage.exclude` in `tools/verify/gates.json`. The reviewer sees it in the diff.
- A change with no behaviour to test (a rename, wording): a `Test-Exception: <reason>` trailer on the commit skips regression proof, not coverage.
- Never lower `min_changed_line_pct`, skip a test or weaken an assertion to pass.
