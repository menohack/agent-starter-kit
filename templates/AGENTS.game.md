# AGENTS.md: game

Rules for the game and engine code. They add to the root `AGENTS.md`.

## Working here

- Engine commands are in `tools/game.json`: `test`, `integration`, `e2e`, `build_ci`, `build_clean`, `nightly`.
- <How to open the editor, run one test, and play a local match, as task names.>

## Builds

- CI builds every shipped configuration. Code inside a debug-only block compiles in one and not another: `task presubmit` builds them all.
- Removing or softening the last reference to an asset: run `task build:clean`. An incremental cook still packages the asset; a clean one drops it, and the game fails at runtime.
- Check what actually ships (the packaged manifest), not an intermediate file list.
- Every local engine modification lives in a versioned patch series, with a gate that fails when an engine upgrade reverts it.
- Every change gets a headless run: a server plus headless clients playing a match. It must finish with no new error or warning lines.

## Logs

- Reclassify benign engine noise once, at the source, for every build. Never hide it in a downstream allowlist, which only one reader applies.
- A player's machine is identified by a salted hash, never by its name or another personal value.

## Pitfalls

- <One line each, naming the gate that now catches it.>
