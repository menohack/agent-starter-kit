# Microservices

How services are built here. Read this before designing a service, changing its API or schema, or
adding a call between services.

We split the system into services for four reasons, and each rule below protects one of them:

- **Independent scaling:** each service scales on its own load.
- **Best-fit storage:** each service picks the database that suits its data.
- **Failure isolation:** one service failing degrades its own features, not the whole system.
- **Independent teams:** a team ships its service without coordinating a release with anyone.

A design that gives one of these up needs a reason written in the design review.

## Boundaries and coupling

A service knows another only through that service's published API: its endpoints and the events
it emits. Everything else is private and can change without notice.

- Never read another service's database, files, caches, logs or internal endpoints.
- Never assume another service's language, database, instance count, deploy schedule or timing.
- Share only infrastructure libraries (logging, telemetry, HTTP client). Shared domain models couple
  release cycles, so each service defines its own types from the API contract.
- Draw boundaries around business capabilities. Anything that must change atomically belongs in one
  service. Two services that must update together are one service, or the boundary is wrong.
- Prefer events for propagating facts ("order placed"); use synchronous calls only when the caller
  needs the answer to respond. Each synchronous hop multiplies latency and failure.
- No call cycles. A request path that crosses more than two services is a design smell.

## Data

- **Database per service.** Only the owning service reads or writes its data.
- Other services get data through the API, or keep their own read copy built from the owner's events.
  That copy is eventually consistent, and the consumer must tolerate it being stale.
- Each service chooses its database for its workload (relational for invariants and transactions,
  key-value for hot lookups, a log store for events).
- No distributed transactions (two-phase commit) across services. They couple availability: one slow
  participant blocks all of them.
- **State is not history.** A status is where a record is now, and it changes; an event is something
  that happened, at a time, and never changes. Logic reads state from indexed columns and never
  rebuilds it from an event log. Recording a state as an event ("Running") duplicates it.

## Correctness and consistency

User data must never be left in a broken state. Customer support is not a repair mechanism.

- **Every invariant is enforced by one database transaction in one service.** If an invariant spans
  services, move the boundary.
- **No race conditions.** Concurrent requests must not be able to break an invariant:
  - Let the database enforce what it can: unique keys, foreign keys, check constraints.
  - Never check-then-act in application code. Use a conditional write (compare-and-set on a version
    column), a row lock (`SELECT ... FOR UPDATE`), or serializable isolation.
  - Concurrent updates to one entity use optimistic concurrency: a version that every write checks
    and increments. The loser gets a conflict error, never a silent overwrite.
- **Atomic operations stay atomic.** Losing about a second of recently committed data in a failover
  is acceptable when stated (asynchronous replication, batched fsync). Splitting an operation is not:
  either all of its writes survive or none do, which one transaction guarantees.
- **Every state is valid.** Model multi-step work as an explicit state machine stored with the
  entity (`pending`, `confirmed`, `cancelled`). A crash between steps leaves a known state that the
  next request can continue or undo, never a half-written one.

### Operations that must span services

Most cross-service work tolerates failure: the request fails, the user retries. When it cannot
(money charged, so the order must be fulfilled or refunded), use these, and only these:

- **Transactional outbox:** the state change and the event that announces it are written in the
  same local transaction. A relay publishes the outbox (prefer change data capture to polling the
  table). An event is never published for a change that rolled back, and never lost for one that
  committed.
- **Saga:** a sequence of local transactions, each with a compensating action. Each step is
  idempotent. The saga's state is stored, so a crash resumes it instead of stranding it.
- A stuck saga or outbox raises an alert. Silent backlogs are how data drifts.

## Idempotency

Assume every message and request can arrive more than once, and design so a repeat has no
further effect.

- Every mutating endpoint accepts an idempotency key chosen by the caller. The service stores the key
  and its response in the same transaction as the effect. A repeat returns the stored response. The
  same key with a different payload is rejected.
- Every event consumer deduplicates by event ID, recorded in the same transaction as its effect, or
  applies effects that are naturally idempotent (set a state, upsert at a version).
- Delivery is at least once. "Exactly once" is achieved by idempotent effects, never by trusting
  the transport.

## Crashing and hanging

A process can die or freeze between any two lines of code, including mid-request and mid-shutdown.

- **Crash:** every step is either inside a transaction or idempotent and resumable. Restart needs no
  manual repair.
- **Hang:** every outbound call has a timeout, and every request has a deadline that is passed on
  to the calls it makes. No unbounded waits, queues or buffers.
- **Liveness reflects progress,** not just that a port answers: a worker loop updates a heartbeat,
  and the probe fails when it goes stale, so the orchestrator restarts a frozen process.
- **Readiness** fails while the service cannot serve (starting, draining, a required dependency
  down), so traffic routes elsewhere.
- **Shutdown:** on SIGTERM stop accepting, finish in-flight work within a deadline, then exit.
  Correctness must not depend on a clean shutdown, because SIGKILL and power loss skip it.
- **Locks expire.** Use leases with a timeout and fencing tokens, so a frozen holder cannot keep or
  corrupt a resource after its lease is taken over.
- **Bulkheads:** separate connection pools and concurrency limits per dependency, so one slow
  dependency cannot exhaust the threads that serve everything else.
- **Fail fast under overload:** shed load and return an error rather than queueing work that will
  time out anyway.

## Retries and polling

Retries and polling are anti-patterns by default. They add load when a system is already failing,
hide errors, and add code paths that are rarely exercised and so rarely correct.

- Don't build machinery for rare failures. Fail cleanly, leave data in a valid state, report the
  error, and let the next user request repair or redo the work.
  Example: if the message broker is down, the request that needed it fails. Don't write a job that
  polls the database for unfinished requests to resend them.
- No retry loops inside a service. The caller decides whether to retry, and an idempotency key makes
  that safe.
- Prefer push to polling: subscribe to events instead of asking repeatedly whether something changed.
- The exception is an operation that must complete across services (see above). There the retry
  is part of the design: bounded, with backoff and jitter, idempotent, visible in metrics, and alerted
  on when it stalls.

## Observability

We must always be able to tell what the system is doing, and why.

- **Logs** are structured (JSON). Every line carries the trace ID, the request or event ID, and the
  entity IDs involved. Log every failure once, where it is handled, with enough context to diagnose
  it. No secrets or personal data.
- **Metrics** for every endpoint and consumer: request rate, error rate, latency distribution. For
  every resource: utilisation and saturation (pool usage, queue depth, consumer lag). Add business
  metrics too (orders placed per minute), because they catch failures nothing else notices.
- **Traces:** propagate trace context (OpenTelemetry, W3C `traceparent`) through every call and
  event, so one request can be followed across services.
- **Heartbeats:** a scheduled job records each run, so a job that stopped running is noticed.
- **Alerts** fire on what users feel (error rate, latency against an SLO), not on every internal
  cause. A metric that reports zero reports it loudly; silence is not health.

## Operability

Operators must be able to run the system without editing databases by hand.

- Every routine operation has a tested command or API: drain an instance, pause and resume a
  consumer, replay events from an offset, scale, toggle a feature flag, rotate a credential.
- Configuration and feature flags change without a redeploy.
- Operator actions are recorded in an audit log.
- Repair tools exist and are tested, but correctness never depends on them being run.

## Zero-downtime changes

Every deploy, schema change and data migration happens with the service serving traffic and
without losing user data.

- **Two versions run at once** during every rollout. Code must work with the current schema and the
  next one, and the API must serve old and new clients.
- **Schema changes use expand and contract**, each step deployed separately and reversible:
  1. Add the new column or table, nullable or defaulted. Old code ignores it.
  2. Write both old and new. Backfill existing rows.
  3. Read from the new. Verify they match.
  4. Stop writing the old. Drop it in a later deploy.
- **The migration runner never destroys.** It only applies pending migrations in order, records each
  with a checksum, and refuses one that was edited after it ran or that is not committed.
- **Never rename or repurpose** a field, column, endpoint or event type in place. Add the new one,
  migrate, then remove the old.
- **API and event changes are additive.** A breaking change is a new version, served beside the old
  one until no consumer uses it. Consumer contract tests show who still does.
- **Backfills** are idempotent, resumable, throttled, and run as a tracked operation.
- **Changing database engines:** replicate into the new store with change data capture, verify
  counts and checksums, switch reads, then switch writes. Keep the old store until the new one has
  proven itself.
- **Replace a system piece by piece.** Each phase ships and can be checked on its own, and the old path
  keeps working until the last phase retires it.
- Roll out by canary or blue-green, with a rollback that has been tested.

## Testing

Correctness is proven by tests, not argued in review.

- **Unit tests** for the decision logic, separated from I/O.
- **Contract tests** for every API and event schema, from the consumer's side.
- **Concurrency tests:** run many randomized operations concurrently against a real database, then
  check every invariant. A race condition is a failing test, not a code-review comment.
- **Crash tests:** kill the process at each step of each multi-step operation, restart, and check that
  the data is valid and the operation completes or undoes cleanly on the next request.
- **Idempotency tests:** deliver every request and event twice, and out of order, and check that the
  result is the same as delivering it once.
- **Migration tests:** run the old and new code against the old and new schema.
- **Load tests** before a service takes production traffic, to find its saturation point.

## Design review checklist

- Which capability does the service own, and which data?
- Which invariants does it enforce, and which transaction enforces each one?
- What state is left if the process dies after each step, and what repairs it? If it hangs?
- Which requests and events can arrive twice, out of order, or before the one they depend on, and what makes that harmless?
- What happens when two instances run this at the same moment?
- What happens when a store or the broker is down at startup, or goes away mid-run?
- Which operations span services, and why can't they simply fail?
- What does it log, measure and trace, and which alert fires when users are affected?
- How do the next schema change and the next API change roll out with no downtime?
