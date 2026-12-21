# <Title>: design

<One paragraph: what this changes, for whom, and why now.>

## Goal

- <What is true when this is done, stated so it can be checked.>
- Non-goals: <what this deliberately does not do>.

## Design

<How it works: the data it owns, the APIs and events it exposes, the invariants and which transaction
enforces each one. Read docs/microservices.md first.>

## Failure

<What happens if each step crashes or hangs, and which requests can arrive twice.>

## Rollout

1. <Each phase ships and can be checked on its own, and the old path keeps working until the last one.>

## Testing

<Which tests prove it: unit, contract, concurrency, crash, migration.>

## Decided in review

- <Decision, and the alternative that was rejected, with the reason.>

## Still open

- <Question, and who decides it.>

## Context for a cold reader

<What someone, or an agent, picking this up with no other context needs: the files, the commands,
where the evidence lives.>
