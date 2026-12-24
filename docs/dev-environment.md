# Developer environment

Developer time, human or agent, is the scarcest resource we have. Build speed, a short iteration loop,
easy onboarding and a stable main branch are features, and a change that degrades them gets fixed
like any other bug.

## Onboarding

A new person or agent goes from a fresh clone to a passing `task check` with three steps:

1. Install the container runtime.
2. Open the repository in the dev container.
3. Run `task setup`, then `task check`, inside it.

Anything more is a bug in the setup. If you had to do something by hand, add it to `task setup`
or the container, and delete any doc line that described it.

## Iteration speed

- **The inner loop is seconds:** edit, build the affected module, run its tests. A gate in `task lint`
  finishes in seconds; anything slower moves to `task presubmit` or `task nightly`.
- **Builds are incremental and cached.** Share the build and asset cache between machines and CI.
  Don't break caching with timestamps, absolute paths or random values in build inputs.
- **Measure it.** CI must record build and test durations. A regression in either is a bug with an owner.
- **The same command everywhere:** CI must run the same `task` targets in the same container as a
  developer, so a local pass predicts a CI pass.

## Reproducibility

Every machine builds the same output from the same commit. That is also the defence against supply
chain attacks: nothing enters the build that a reviewer has not seen pinned in the diff.

- **All required software is in the dev container,** go-task included, at pinned versions verified by
  hash. Nothing is installed on the host except the container runtime.
- **Every `task` command runs inside the container,** for people, agents and hooks. Without an editor
  that opens dev containers, build `.devcontainer/Dockerfile` and `docker run` it with the repository mounted.
- **Pin by digest, never by name:** base images by `@sha256:`, downloads by a checked SHA-256, language
  packages from a lockfile with hashes (`pip install --require-hashes`, `npm ci`). Never `latest`, a
  floating tag, or a version range (`verify:pinned-deps`).
- **Never pipe a download into a shell.** Download, verify the hash, then run.
- **Third-party code is a git submodule** pinned to a commit, not a copied tree. A copy hides local
  edits and loses its upstream history. If we must patch it, the patch lives in our repository and
  applies on top of the pinned commit.
- **Upgrade deliberately:** one dependency per change, with its changelog read and the new hash in
  the diff.

## Installing software

Agents never bring in software we didn't write without a person's permission: packages, tools and
extensions, and also container images, Go modules, Rust crates, source archives and scripts. A download
inside a container or a build counts, because its code runs on this machine and can reach the output.

In Claude Code, `tools/hooks/ask_first.py` asks before a command that downloads. A build or container
start asks only when the branch changes a Dockerfile, Compose file, dependency list or lock file: the
merged ones were reviewed. It reads the command's text, so it cannot see a download made inside a
program or a script in another language. Say so and ask yourself; only a network limit stops those.

When you need a tool: say which one, which version and why, and propose the change to the dev
container. The person decides. A tool installed only on your machine makes the build depend on that
machine.

## A stable main branch

Main is always releasable. A broken main stops everyone, so nothing reaches it unchecked.

- **Every change merges through `task presubmit`** in CI: every gate, every test tier, every build
  configuration CI ships. Branch protection requires it, and nobody bypasses it.
- **Use a merge queue,** so each change is tested against the main it will land on, not the one it
  started from.
- **Errors and crashes are not tolerated.** A new error line, warning or crash in a build, test run or
  validation run fails the presubmit even when every test passes.
- **When main breaks anyway, revert first** and investigate after. Then add the check that would have
  caught it, so it cannot happen again.
- **Flaky tests are failures.** Fix or delete a flaky test the day it appears; never retry until it
  passes.

## Logs

Logs are for reading. A log nobody can read hides the line that matters.

- **Log spam is fixed immediately,** in the same change that notices it, not filed for later.
- A routine success logs at most one line. Repeated lines are rate-limited or summarised with a count.
- Every warning and error is actionable: it names what went wrong and what to do. If nobody would act
  on it, it is not a warning.
- A healthy build, test run or service start produces a short log. CI must track log length per job,
  and a large jump fails it like any other regression.
- Debug detail goes behind a verbosity flag, off by default.
- Structured fields: low-cardinality labels only (an ID is a field, never a label). Drop an empty field
  rather than writing `""`, which a careless query matches as a real value. Never write a blank message.
- Reclassify benign noise once, at its source, for everyone. A downstream allowlist hides it from one
  reader and leaves it loud for the rest.
- No personal data in logs. Identify a user's machine by a salted hash, never by its name.
