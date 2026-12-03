# Changelog

All notable changes to Cohort are documented here. The project follows Semantic Versioning; while the major version is 0, minor releases may contain breaking changes.

## [Unreleased]

### Added
- Add an authenticated agent-only GitHub publication endpoint with GitHub App installation-token support, repository allowlisting, and GraphQL ref compare-and-swap. Commit object ingestion and mandatory repository enforcement remain deployment prerequisites.

### Added
- Add transaction-locked task and resource fencing authorization for Git publication, durable idempotency records, and publication audit events. The provider callback must still enforce remote compare-and-swap; no Git provider or HTTP endpoint is enabled yet.

### Documentation
- Define the Git publication gateway security boundary, provider enforcement modes, request contract, and acceptance criteria for real-agent fencing.

### Documentation
- Added an example trace guide explaining the accepted first commit and the unresolved concurrent write that aborts the second branch; linked it from the README quick start and documentation index.

### Security
- Enforce branch ownership inside the idempotency transaction before returning cached commit responses, preventing cross-agent replay from disclosing another agent's commit result.

### Fixed
- Refresh the REST overview from the durable journal, leases, and branch registry under one PostgreSQL transaction instead of reporting stale process-local state.
- Reload the REST workspace journal and durable branch registry inside one database transaction, preventing cross-worker refreshes from combining snapshots and branch rows from different commits.

### Added
- Real Git worktree regressions proving disjoint file changes merge without loss, same-line edits produce an explicit Git conflict, and an expired Cohort lease cannot publish after fencing-token takeover.
- Git worktree E2E guide documenting the tested scenarios and the boundary between Cohort fencing and Git/filesystem operations.
- PostgreSQL concurrency tests for simultaneous REST/MCP writes to one branch, proving disjoint updates are not lost.
- Regression tests for escaped nested JSON conflict paths, null-versus-delete, and object/scalar replacement boundaries.
- PostgreSQL concurrency test for simultaneous REST/MCP commits to the same key, proving one commit wins and the other receives an explicit conflict.
- PostgreSQL multi-process lease race proving two independent OS processes cannot both acquire the same tenant resource.
- Independent-connection regression proving REST branch refresh reloads workspace state and branch metadata atomically.
- Regression test proving a different agent cannot replay an owner's committed branch response.
- Failure-injection tests proving object writes, event journal writes, workspace commits, and idempotency records roll back together when persistence fails.
- SQLite and PostgreSQL cross-connection idempotency race tests proving identical concurrent requests execute once and conflicting payloads cannot both win.

### Fixed
- Bound the hosted API's per-process tenant runtime cache, pin active request runtimes, close evicted idle PostgreSQL connections, and return HTTP 503 when all runtime slots are active.

### Added
- Tenant runtime lifecycle tests covering idle eviction, active-request pinning, connection closure, and same-tenant reuse.
- PostgreSQL reliability regressions for cross-organization task/idempotency isolation and concurrent resource-lease fencing.
- Reliability hardening acceptance matrix covering tenant isolation, atomicity, fencing, idempotency, and concurrency.

### Documentation
- Added the reliability hardening guide and linked it from the README.
- Corrected repository links and clone instructions to use the current `cohort` repository name.

## [0.1.1] - 2026-11-24

### Added
- Agent credential management in workspace settings.
- PostgreSQL integration coverage for shared branch state across REST and MCP clients.

### Changed
- Unify REST and MCP access to the durable workspace branch registry and task state.
- Preserve legacy branch data during registry migration.

### Fixed
- Serialize task operations on the shared service connection.
- Reload durable workspace state for branch reads and handle legacy branch schemas atomically.

### Notes
- Cohort remains in active development. Review the README for current capability boundaries and known limitations.

[Unreleased]: https://github.com/chrismsmr-celcom/cohort/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/chrismsmr-celcom/cohort/releases/tag/v0.1.1
