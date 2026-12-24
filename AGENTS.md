# AGENTS.md

Engineering standards for everyone who changes this repository, people and agents alike. A
directory with its own `AGENTS.md` adds rules for that tree: read it before changing files there.
When this file and the code disagree, trust the code and fix this file in the same change.

## Invariants

<!-- In a copy, replace these with the project's own. As a submodule, the host lists its own in its CLAUDE.md. One line each, naming the gate that enforces it. -->
1. Never print, log or commit a secret. Secrets live in the vault and reach a machine only through ignored env files.
2. Anything you launch that does not clean itself up is yours to clean up.
3. Every workflow runs through `task`.
4. Agents never bring in software we didn't write without a person's yes: list what, which version and from where, then wait. That is any download, whatever the tool and wherever it lands (a container, a build or a temp folder too): images, packages, modules, crates, source, binaries, scripts. Each one is a way in for a supply chain attack. Every tool, go-task included, lives in the dev container: propose the pinned change to it.
5. Main is always releasable: everything merges through `task presubmit` in CI.

## Working here

- `task` lists every workflow. Add a capability as a task that calls a Python script under `tools/`. Write every script in Python, never shell: a task runs Python or another task, nothing else. Before writing a task or script read [scripts.md](.claude/rules/scripts.md).
- Setup, build speed, pinning, main-branch stability and logs: read [dev-environment.md](docs/dev-environment.md) before changing the container, dependencies, CI or logging.
- Done means observed done: you ran it and read the output. Quote real output. Say plainly what failed or was skipped.
- Finish every change with `.claude/skills/verify-change/SKILL.md`. In Claude Code a Stop hook also runs `task check` and blocks finishing while it fails.
- Before a merge or hand-off, run `task presubmit`: everything CI runs.
- Never weaken, skip or delete a check to get a change through, and never commit with `--no-verify`. If a check is wrong, fix it and its test in the same change, and say so.
- Ask before anything irreversible or outward-facing: deleting data, deploying, publishing, messaging people.
- Ask before adding a dependency, a container or a service. Each one is upkeep for everyone, forever. Being asked to build something is not a yes to what it downloads.
- Before editing several files or services, state the plan and its assumptions.
- When a request is ambiguous, or a good solution seems to need breaking an invariant, stop and ask. Don't decide it silently.

## Designing a change

- Fix the root cause, not the symptom. For a race or a distributed bug, write down the sequence of events that produces it before proposing a fix.
- Make an invariant hold by construction (a constraint, an idempotency key, a check-and-set, one transaction), not by timing, retries or hoping two things don't race.
- Before adding a component (a poller, a cache, a queue, a service), check whether a constraint or an existing flow already solves the problem.
- A change that crosses a process boundary answers the failure questions in the [design review checklist](docs/microservices.md#design-review-checklist) before it is done. Write the answers that aren't obvious where the code lives.
- Keep the diff to what was asked: no drive-by refactors, renames or reformatting. Report unrelated problems instead of fixing them.
- No speculative generality: no interface, option or config knob for a need nobody has. A few similar lines beat a premature helper; an existing helper beats a second version of it.
- No hacks: no sleep that hides a race, no swallowed error, no hard-coded ID, time or hostname. Fix a warning; never silence it. If a hack is the only fix you can find, stop and report it.
- A deliberate shortcut is allowed when it is named where it lives, with what a full solution would do.

## Turn lessons into tools

When something costs you time (a footgun, an ordering requirement, a silent failure), change the
tooling so it cannot happen again, in this order of preference:

1. a gate that refuses fast and prints the exact fix (`.claude/skills/add-gate/SKILL.md`);
2. a loud warning that names the consequence and the command that fixes it;
3. one line in the nearest `AGENTS.md`, naming the gate if there is one.

A lesson that lives only in an agent's memory is unfinished work. Delete a doc line once a gate covers it.

## Checks

- `task lint` runs every gate directly in `tools/verify/` and every `*_test.py` under `tools/`, each under a time cap (and a memory cap on POSIX).
- Gates that need test output live in `tools/verify/after-tests/` (run by `task check`); slow ones in `tools/verify/presubmit/`.
- Every gate has a test covering what it refuses and what it passes (`verify:gates-tested`).
- A gate fails closed, prints the fix, and finds what it checks by behaviour, so new files are covered without registering them.
- A deliberate exception uses the escape variable the refusal names (`ALLOW_<THING>=1`). Say why in the commit message.
- Know what a fast check cannot see. An incremental build keeps outputs nothing references any more; a local debug build compiles code the shipping build does not. Run the clean or CI-identical task when your change depends on the difference.

## Code

- Before designing a service or changing its API, schema or calls to other services, read [microservices.md](docs/microservices.md).
- Names say what code does. Comments are rare; see below.
- Shared helpers raise; only a program's entry point exits the process.
- Side effects that are not the job (chat posts, metrics, log shipping) are best-effort and never fail the job.
- Anything that deletes fails closed: when the in-use set is empty or unreadable, delete nothing.
- Retention keeps what is in use, never a fixed count of the newest items.
- An ID that several agents may mint at once (migrations, generated files) is a timestamp plus a random suffix, never a shared counter.
- Confirm the effect, not the return code. When an outside system reports success, read back the state you changed: "accepted" or "queued" can look like "done".
- Query live systems through a task that checks names and types against the schema before it sends anything. A typo sent raw becomes a production error in the logs.
- A scheduled job records that it ran, so its absence can be noticed.
- A design that takes more than a day to build starts from [templates/DESIGN.md](templates/DESIGN.md).

## Comments

Write one only when a future reader needs it to avoid breaking the code:
- an invariant the code relies on that reading it does not show;
- a constraint from outside the code (a platform rule, a vendor bug, a protocol quirk);
- why something that looks removable or simplifiable is load-bearing.

Test: would it still be true and useful in a year, to someone who never saw this change?
Never write comments that restate the code, narrate history ("now uses", "changed to fix"), name
plans, phases or issue IDs, draw banners, keep commented-out code, or speak to a reviewer.
`verify:comments` refuses the patterns a regex can catch; review catches the rest.

## Commits

- One purpose per commit, small enough to review.
- The message holds the why: the problem, what was tried and rejected, the trade-offs, what it supersedes. An issue reference goes on its own line as a trailer: `Fixes: PROJ-123`.
- Code, config and docs never name issue IDs or plans; only commit trailers do.
- Stage the whole change. The pre-commit hook refuses when a file beside a staged one is modified but unstaged, untracked, or edited again after staging (`task setup:hooks` installs it).

## Docs

- Terse. Each fact once; link instead of repeating; one sentence of why per rule.
- Describe how things work today. History belongs in commit messages.
- Name things exactly as the code spells them.
- Update docs in the same change as the behaviour. `task docs:affected` lists docs that name a file you touched: re-read each. `verify:doc-links` proves links and task names resolve, not that the prose is still true.
- Line budgets are in `tools/verify/gates.json` (`verify:doc-budget`). Split a file that outgrows its budget instead of raising it.
- More in `.claude/rules/docs.md`.

## Tests and logs

- Every behaviour change ships with a test that fails without it. Before changing code read the [testing policy](.claude/rules/testing-policy.md); before writing tests, [tests.md](.claude/rules/tests.md). They apply to everyone, not only Claude.
- Zero-error policy: a new warning or error line in CI or a test run fails it, even when the tests pass.
- Fix log spam in the change that notices it. Logs are for reading.
- A check that finds nothing says so loudly ("0 servers reporting") instead of passing.

## Long and non-interactive runs

- A harness can kill background children when a turn ends. Run anything over two minutes with `task detach:run -- <name> <command...>`, then `task detach:wait -- <name>`.
- Pass the non-interactive flag (`--yes`). A prompt nobody answers usually defaults to No and cancels silently.
- Variables already set in your shell override env files. Run tools through `task`, which loads the right environment.

## Handing off

- Use `.claude/skills/done-note/SKILL.md`: Symptom, Root cause, Fix, Deploy, Verified, Limits, Follow-ups filed.
- A hand-back to a person asks one specific question. Agents recommend; people decide.
