# Engineering standards starter kit

Engineering standards, and the checks that enforce them. They cover how anyone, person or agent,
writes, tests, verifies, commits and documents code. Add them to a repository as a submodule, or copy
them in; this file is for you, and a copy deletes it after installing.

## What is not here

The kit holds only rules that would hold in a repository with no game engine and no cloud.

- **Platform** (builds, deploys, environments, monitoring, access, cost): intentionally excluded from starter kit.
- **Game and engine** rules start from `templates/AGENTS.game.md`. The engine commands go in
  `tools/game.json`, which is where the game plugs into the platform's build system.

## Install as a submodule

Each repository pins one reviewed kit commit, and a fix to the kit goes back as a pull request. Copying
is for a repository that will diverge from the kit.

1. Run `git submodule add https://github.com/menohack/agent-starter-kit.git kit`. Clone with `--recurse-submodules`; in an existing clone run `git submodule update --init`.
2. Start the repository's `CLAUDE.md` with `@kit/CLAUDE.md`, then write its own rules below: its invariants, and only what the kit does not say. Say that `kit/` is empty until the submodule is initialised, because a missing import loads nothing and says nothing.
3. Where a kit rule does not fit, say so in the repository's `CLAUDE.md`, which wins over the kit.
4. Override config in the repository's own `tools/verify/gates.json` and `tools/game.json`: name only the keys that differ. Objects merge, lists replace.
5. Include the tasks from the repository's `Taskfile.yml`. `flatten` keeps the names the rules use; list a task in `excludes` to define it yourself:

   ```yaml
   includes:
     kit:
       taskfile: kit/Taskfile.yml
       dir: kit
       flatten: true
       excludes: [default]
   ```

6. Add `.devcontainer/devcontainer.json`, with `"build": { "dockerfile": "../kit/.devcontainer/Dockerfile" }` and `"remoteUser": "dev"`. A repository that needs more tools has its own Dockerfile, with those tools pinned too. Run `task setup` inside the container.
7. Copy `.claude/settings.json` and point its hooks at `kit/tools/hooks/`. Claude Code reads settings only from the repository's own `.claude/`; `verify:settings-synced` refuses a copy that lacks something the kit's has. The Stop hook needs `task`, so run Claude Code inside the dev container, or leave that hook out and name `stop_gate` in `settings_exempt` in `gates.json`.
8. Put the repository's own gates in its `tools/verify/`. They run with the kit's.

Rules under `kit/.claude/rules/` do not load by path in the host. The pointers in `AGENTS.md` lead to them;
import the ones the repository always needs, such as `@kit/.claude/rules/tests.md`.

To change the kit from inside a host, branch and commit in `kit/`, and run its own checks there with
`KIT_HOST=. python3 tools/lint.py`. Without `KIT_HOST` the tools check the host.

## Install as a copy

1. Copy everything here except this file and `LICENSE` into the new repository's root.
2. Add the engine toolchain to `.devcontainer/Dockerfile`, pinned by hash (`verify:pinned-deps`). Then run `task setup` inside it.
3. Adapt:
   - `AGENTS.md`: replace the example invariants with the project's own.
   - Copy `templates/AGENTS.game.md` to the game code's root directory as `AGENTS.md`, and fill it in.
   - `tools/game.json`: the engine commands. Each task refuses until its command is set; an empty `test` also makes the Stop hook block. `test` must write a Cobertura or LCOV coverage report to a path in `tests.coverage.reports`, and run only the files in `TEST_FILES` when that is set (regression proof uses it).
   - `tools/verify/gates.json` `tests`: the source and test globs, `base_ref` (the branch work merges into), and coverage excludes for code no unit test reaches.
   - `tools/verify/gates.json`: set `issue_prefixes` to your tracker's key (for example `GAME`), and adjust the doc budgets.
   - `.claude/settings.json`: the hook runs `python3`. Change it to `python` on a machine that only has `python`.
4. Run `task lint` and commit.
5. Protect the main branch: require the CI `task presubmit` job, merge through a merge queue, and allow no bypass. In CI, run `task presubmit` with `VERIFY_BASE=origin/main`, so the diff-based gates see the whole branch and not just uncommitted work. Schedule `task nightly`.

Test tiers and their requirements: [testing policy](.claude/rules/testing-policy.md).

## What each piece is

| Path | What | Read by |
|---|---|---|
| `AGENTS.md` | The always-loaded rules | every harness |
| `CLAUDE.md` | Imports `AGENTS.md`, plus Claude-only notes | Claude Code |
| `.claude/rules/*.md` | Testing, scripts and docs rules, loaded by path | Claude automatically; others via pointers in `AGENTS.md` |
| `.claude/skills/*/SKILL.md` | Procedures: verify a change, add a gate, write a done-note | Claude on demand; others via pointers |
| `.claude/settings.json` | Runs the hooks below; denies reading `.env` files; asks a person before the common install commands | Claude Code |
| `.devcontainer/` | The dev container: go-task, Python and git, pinned by hash | editors that open dev containers; `docker build` |
| `docs/microservices.md`, `docs/dev-environment.md` | Design rules for services, and for setup, pinning, main-branch stability and logs | agents via `AGENTS.md`; people |
| `templates/AGENTS.domain.md` | Skeleton for a directory's own `AGENTS.md` | you |
| `templates/AGENTS.game.md` | The game and engine rules, to fill in | you |
| `templates/DESIGN.md` | Design-doc skeleton, ending with context for a cold reader | anyone writing a design |
| `Taskfile.yml` | The single interface; every command calls Python or another task | everyone |
| `tools/game.json`, `tools/game.py` | The engine commands, and the runner that refuses an empty one | `task test`, `build:*`, `test:*`, `nightly`; regression proof |
| `tools/lint.py` | Runs one phase folder of gates (`tools/verify/`, `after-tests/`, `presubmit/`), or one gate by name, each under a time cap (and a memory cap on POSIX); the lint phase also runs every test | `task lint`, `task check`, `task presubmit` |
| `.claude/rules/testing-policy.md` | Test tiers, which test to write, exceptions | Claude when editing source; others via `AGENTS.md` |
| `tools/verify/**/*.py` | The gates, each with a `_test.py`; the folder is the phase | `task lint`, `task verify:<name>` |
| `tools/hooks/stop_gate.py` | Stop-hook logic: skips when nothing changed, gives up after 3 blocks in a row | Claude Code |
| `tools/hooks/ask_first.py` | Asks a person before a command that downloads software or switches off a check | Claude Code |
| `tools/hooks/rules_loaded.py` | Says at session start when rules are missing or older than the merged ones, or a merged worktree is left over | Claude Code |
| `tools/hooks/presubmit_passed.py` | Refuses to push content that has not passed `task presubmit`, from the record `tools/presubmit_record.py` keeps | git pre-push |
| `tools/hooks/partial_commit.py` | Refuses commits that leave siblings behind | git pre-commit |
| `tools/detach.py` | Long runs that survive the agent's turn | `task detach:*` |
| `tools/docs_affected.py` | Docs that name the files you changed | `task docs:affected` |

## The gates

| Gate | Refuses | Escape |
|---|---|---|
| `verify:comments` | issue IDs, tracker links, plan references, history, notes to a reviewer, banners and commented-out code, in added lines only | `ALLOW_COMMENT_PATTERNS=1` |
| `verify:doc-budget` | a markdown file over its line budget | none: split the file |
| `verify:doc-links` | a broken relative link, or a `task` name that does not exist | none |
| `verify:task-wiring` | a script under `tools/` that no task or hook runs | none |
| `verify:gates-tested` | a gate without a test | none |
| `verify:settings-synced` | a host whose `.claude/settings.json` lacks one of the kit's permission rules or hooks | `settings_exempt` |
| `verify:pinned-deps` | a container image without a digest (Dockerfile, Compose, dev container), an unchecked download or `ADD <url>`, a pipe into a shell, an unpinned apt, pip or npm install, a requirements line without a hash, a submodule following a branch | none: pin it |
| `verify:task-commands` | a Taskfile command that is not `{{.PY}} tools/<script>.py` or a task | none: move it into Python |
| `verify:shell` | a shell script: `*.sh`, `*.bash`, or any file with a shell `#!` line | `exempt_globs` |
| `verify:diff-coverage` (after tests) | changed source lines under 80% covered, a changed file missing from the report, a stale or missing report | `tests.coverage.exclude` globs |
| `verify:regression-proof` (presubmit) | a `Fixes:` commit with no test, or whose tests pass on its parent | `Test-Exception: <reason>` trailer |
| pre-push | a commit whose content has not passed `task presubmit` | `ALLOW_UNCHECKED_PUSH=1` |
| pre-commit | a modified, untracked or re-edited file beside a staged one | `ALLOW_PARTIAL=1` |
