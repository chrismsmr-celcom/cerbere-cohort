# Cerbere Cohort concepts

This guide describes the current key-value coordination model. It replaces older path/document-oriented design notes that no longer describe the implementation. For exact request and response fields, use the Python source and the running API's OpenAPI document.

## 1. What Cohort coordinates

Cohort manages shared mutable state and work ownership across agents. It provides coordination primitives; it does not plan agent work, run model inference, execute external tools, or sandbox agent code.

The main objects are:

| Object | Meaning |
| --- | --- |
| **Organization / workspace** | The tenant boundary that owns shared state, agents, tasks, and coordination events. |
| **Agent identity** | The authenticated machine identity associated with an agent credential. |
| **Workspace state** | A shared key-value map with a versioned committed head. |
| **Branch** | An isolated working copy based on a known workspace version. |
| **Commit** | An attempt to publish a branch against the current workspace state. |
| **Lease** | Time-limited ownership of a resource key. |
| **Fencing token** | A monotonically increasing number used to distinguish a current lease/task owner from a stale owner. |
| **Task** | A durable unit of work with a claim, lifecycle, expiry, and event history. |
| **Event** | A structured record of a coordination action or state transition. |

## 2. Shared state and branches

The workspace stores JSON-compatible values under string keys. Agents read the committed state and create branches from a known head. A branch can be changed without immediately publishing those changes to the shared workspace.

A commit compares the branch's base with the current head:

- Changes to independent keys can be published together.
- If the current head and branch changed the same key incompatibly, Cohort reports a conflict.
- A rejected commit does not silently replace the accepted value.
- The caller must inspect the conflict and choose how to reconcile it.

Conflict detection is performed at **key granularity**. If two agents store different values under the same key, that key conflicts even if the values represent different fields within a larger object. Applications that need finer-grained updates should use smaller, independently owned keys.

### Resolution strategies

The Python library includes explicit resolver strategies such as:

- `PreferBranch` — select the branch value for a conflict.
- `PreferHead` — keep the currently committed value.
- `PreferAgent` — prefer the configured agent identity.

A resolver makes the choice explicit. It does not prove that the chosen value is semantically correct. Applications should use human review or domain-specific validation when the consequences of a wrong value are significant.

## 3. Resource leases

A lease gives one agent temporary ownership of a resource key. When lease enforcement is enabled, a branch must hold the relevant lease before it can write that key.

A lease has an owner, resource key, expiry, and fencing token. Leases can be renewed or released. The lease manager can wait for a resource with a timeout and detects cycles in its wait-for graph to report deadlocks.

### Why fencing tokens matter

A lease can expire while an agent is still running. Another agent may then acquire the resource. The old agent must not be allowed to publish a write based on its expired ownership.

Cohort records the fencing token associated with a branch write and validates it at commit time. If the lease expired or was replaced, the stale commit is rejected. A newer owner receives a higher token for that resource.

Fencing is effective only when the storage/commit boundary validates the token. Do not treat a lease as a substitute for authorization at external systems.

## 4. Durable task coordination

The task coordinator provides a lifecycle for work that agents can claim:

`pending → assigned → running → completed`

Tasks may also enter `failed` and be explicitly retried when permitted.

A successful claim binds the task to an agent and returns a fencing token with a lease expiry. The worker must present the current identity and token when starting, heartbeating, or completing the task. An expired or superseded owner is rejected.

Task creation and supported completion operations accept idempotency keys. Reusing a key with a different logical request is rejected. Task-bound branch commits can publish workspace changes and complete the task in one transaction, using the task fencing token and an idempotency key.

## 5. Persistence and event history

Cohort supports:

- **SQLite** for local development and the Community self-host path.
- **PostgreSQL** for the hosted, organization-scoped service.

The persistent workspace stores content-addressed snapshots, event records, lease state, and coordination metadata. Replay reconstructs workspace state from recorded events and stored objects; it does not re-run an agent or reproduce model behavior.

Events provide an inspectable history of workspace, branch, lease, task, and related coordination activity. JSONL export is available for downstream analysis. The Rust trace utility is an early tool for basic event-log inspection.

## 6. Connection interfaces

| Interface | Role |
| --- | --- |
| **Python package** | Use coordination primitives directly in Python applications. |
| **MCP server** | Expose coordination operations as MCP tools to compatible clients. |
| **REST API** | Integrate custom runtimes, services, and user interfaces. |
| **Dashboard** | Inspect workspaces, agents, branches, leases, tasks, and events. |

See the [integration guide](INTEGRATIONS.md) for connection paths and the [MCP server guide](../integrations/mcp-server/README.md) for transport-specific setup.

## 7. Security and operational boundaries

- Agent credentials are bound to agent identities; do not share one credential among multiple agents.
- Hosted requests are authenticated and scoped to an organization. The server derives the tenant from verified identity data rather than trusting a caller-supplied organization name alone.
- Local SQLite development mode does not provide the hosted authentication boundary. Keep unauthenticated local services bound to loopback.
- The hosted deployment has operational limits, including single-instance constraints documented in [DEPLOYMENT.md](DEPLOYMENT.md).
- Cohort does not sandbox arbitrary code or authorize an agent's external tools, APIs, filesystem, or cloud permissions.
- Workspace values and event payloads may contain application data. Apply appropriate data minimization, redaction, access controls, and retention policies.

## 8. Current implementation versus future work

The current repository includes key-value workspaces, isolated branches, conflict-aware commits, explicit resolver strategies, resource leases, deadlock detection, fencing-token validation, durable task coordination, idempotency support, persistence, a REST API, and an MCP server.

Finer-grained conflict scopes, richer shared resource types, broader runtime integrations, and more complete distributed coordination are development directions. They should not be interpreted as shipped guarantees.
