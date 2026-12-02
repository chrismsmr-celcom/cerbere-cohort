# Coordination reliability and hardening

This document is the working acceptance checklist for the five reliability areas
that protect Cohort's coordination engine. It distinguishes implemented
mechanisms from the tests that prove their behavior. A mechanism is not treated
as a production guarantee until its regression tests pass on the supported
storage and transport paths.

## Scope

The audit covers:

1. Organization and workspace isolation.
2. Transaction atomicity for workspace, branch, lease, task, and idempotency state.
3. Lease and task fencing across expiry, renewal, takeover, and process boundaries.
4. Idempotency under retries and concurrent requests.
5. Concurrency between independent clients, threads, processes, API workers, and MCP clients.

## Current architecture

- Hosted organization data is stored in a PostgreSQL schema derived from the
  canonical organization UUID. The adapter qualifies Cohort tables with that
  schema rather than relying on the connection's `search_path`.
- Memberships and agent credentials live in the shared `public` application
  schema. Workspace state, branch records, leases, task records, task events,
  and idempotency records are routed to the organization schema.
- PostgreSQL mutations and REST branch-registry refreshes use `BEGIN IMMEDIATE`
  through the adapter. The adapter acquires a transaction-scoped advisory lock
  for the organization schema. A REST refresh reloads the event journal and
  branch rows inside that same transaction, so a worker cannot combine a
  workspace snapshot from one commit with a branch registry from another.
- Task-bound branch commits complete the task in the same database transaction
  as the workspace commit. A failed task-fencing check must roll back the
  workspace publication.
- Lease and task ownership use monotonically increasing fencing tokens. A
  token is checked at the commit/completion boundary; a lease by itself is not
  an authorization boundary for external systems.
- The API membership cache is intentionally brief. A membership revocation may
  take up to `COHORT_MEMBERSHIP_CACHE_SECONDS` (30 seconds by default) to take
  effect on REST requests. OAuth MCP membership is checked against the database
  for each request.

## Acceptance matrix

| Area | Required invariant | Existing evidence | Additional regression coverage |
| --- | --- | --- | --- |
| Tenant isolation | One organization cannot read or mutate another organization's workspace, branches, leases, tasks, events, or idempotency records. | `test_postgres_live_integration.py`, `test_postgres_tenant_isolation.py`, schema-qualified SQL translation tests. | Same task idempotency key is independent across two organization schemas. |
| Atomicity | A failed guard or database operation cannot leave a partial commit, task completion, branch status, or idempotency response. | `test_api_idempotent_commit.py`, `test_fencing_atomicity.py`, PostgreSQL task coordination tests. | SQLite failure injection after object persistence, after event persistence, and during idempotency-row insertion; verify rollback in the live instance and after reopening the database. |
| Fencing | Expired or superseded lease/task owners cannot publish writes or complete tasks. | `test_persistence_fencing_token.py`, `test_persistence_lease_handoff.py`, `test_postgres_task_coordination.py`. | Concurrent PostgreSQL lease acquisition followed by stale-writer rejection. |
| Idempotency | Repeating the same logical request returns the original result; reusing a key for a different request is rejected, including concurrent requests from independent connections. | `test_idempotency.py`, `test_api_idempotent_commit.py`, `test_postgres_task_coordination.py`. | SQLite and PostgreSQL same-key races prove one execution and one durable response; conflicting request hashes produce one winner and one conflict. |
| Concurrency | Independent clients and OS processes cannot both acquire one lease; concurrent REST/MCP writes cannot lose disjoint branch updates; conflicting cross-transport commits produce one winner and one explicit conflict. | `test_persistence_multiprocess_leases.py`, `test_postgres_task_coordination.py`, `test_postgres_live_integration.py`. | PostgreSQL OS-process lease race; REST/MCP simultaneous writes to one branch; REST/MCP simultaneous commits to the same key; independent-connection REST refresh atomicity. |

Cross-connection idempotency race coverage is in `python/tests/test_idempotency_concurrency.py`\nand `test_postgres_reliability_matrix.py`. The tests synchronize independent\nclients at the request boundary and verify a single operation execution and a\nsingle durable idempotency row.\n\nFailure-injection coverage for SQLite transaction boundaries is in
`python/tests/test_transaction_failure_atomicity.py`. It forces failures after
objects are written, after events are written, and while the idempotency record
is inserted, then verifies the live workspace and a reopened connection both
see only the last committed state.

The PostgreSQL regression tests are in
`python/tests/test_postgres_reliability_matrix.py` and
`integrations/mcp-server/tests/test_postgres_shared_registry.py`. They require
`COHORT_TEST_DATABASE_URL` and are skipped when that variable is absent. The
REST/MCP race tests use separate PostgreSQL connections and independent service
instances, synchronize both writers at the request boundary, and verify the
durable branch row and published workspace state after both operations finish.

## Idempotency authorization invariant

The commit idempotency transaction must authorize the caller against the durable
branch owner before reading a cached response. This check runs after the
transaction acquires its database lock, so a matching idempotency key cannot
be used by another agent to retrieve a stored commit result. The check must
continue to allow the owning agent to retry after the branch status becomes
merged; the original response is still returned only after ownership passes.

Regression coverage: `test_idempotent_commit_replay_does_not_bypass_agent_ownership`
in `python/tests/test_api_idempotent_commit.py`.

## Conflict granularity contract

Cohort merges JSON objects recursively, so concurrent changes to different
fields under the same root key can be combined. Conflicts are reported at the
smallest divergent JSON object path rather than automatically at the root key.
Root-level conflict names remain unchanged for API compatibility; nested paths
use RFC 6901 JSON Pointer escaping (`~1` for `/` and `~0` for `~`).

The merge remains deliberately conservative:

- JSON objects are recursively mergeable.
- Arrays are atomic. Concurrent divergent edits to the same array conflict;
  Cohort does not infer element identity, reorder entries, or merge by index.
- Scalars are atomic.
- Delete-versus-modify, null-versus-delete, and object-versus-scalar changes
  conflict rather than being guessed.
- A resolver receives the exact conflicting path. Its decision is applied to
  that path and recorded so replay reproduces the same state.
- This is JSON state merging, not Git file/hunk merging. Cohort does not claim
  to resolve concurrent edits to source files or arbitrary text documents.

Regression coverage for path escaping, nested deletion versus explicit null,
and object/scalar replacement lives in `python/tests/test_workspace.py`.
These tests complement the existing disjoint nested-field merge, same-leaf
conflict, and atomic-array tests.

## Operational boundaries to preserve

- The hosted API remains single-instance until the complete REST/MCP request
  matrix has passed with independent worker processes. PostgreSQL advisory
  transaction locks coordinate mutations, but process-local runtime caches,
  branch-cache refresh paths, and background workers still require end-to-end
  multi-instance verification. Do not enable horizontal API scaling yet.
- Each process maintains its own tenant runtime and branch cache. Durable
  PostgreSQL state and transaction-scoped advisory locks are the coordination
  boundary for supported mutations; cache correctness still depends on every
  request path reloading durable state inside the appropriate transaction.
- The per-process tenant runtime cache is bounded by
  `COHORT_MAX_TENANT_RUNTIMES` (default 64). Requests pin runtimes while active;
  only idle entries may be evicted, and eviction closes the PostgreSQL
  connection. If all entries are active, the API returns HTTP 503 rather than
  evicting an in-use runtime. This bounds connection growth but is not a
  substitute for a shared cross-process runtime.
- A PostgreSQL schema per organization isolates data namespaces; it does not
  replace membership checks, credential scopes, or authorization at each
  request boundary.
- Local SQLite HTTP mode is unauthenticated and must remain bound to loopback.
- Fencing protects writes that pass through Cohort's validated commit boundary.
  External databases, filesystems, cloud APIs, and deployment systems must
  enforce their own authorization/fencing if they accept work outside Cohort.
- Conflict detection is recursive for JSON objects but conservative for arrays
  and scalar values. It does not perform semantic merges or guarantee that an
  explicit resolver chooses a correct business value.

## Change procedure

For every reliability change:

1. Add a failing regression test before or alongside the implementation.
2. Run the focused test and the complete affected suite.
3. Run PostgreSQL integration tests with independent connections.
4. Update this matrix and the relevant concept, deployment, API, or MCP guide.
5. Update the README and deployment guide when public behavior, supported
   guarantees, configuration, or setup instructions change.
6. Add a changelog entry and verify the final CI run.

Do not describe a check as passing unless the corresponding CI job or local
test run has completed successfully.
