---
name: cohort-multi-agent-coordination
description: Use Cohort to coordinate multiple AI agents working in a shared workspace. Trigger when an agent needs shared state, task ownership, resource leases, isolated branches, conflict-aware commits, or MCP coordination with other agents.
---

# Cohort multi-agent coordination skill

Use Cohort when multiple agents need to collaborate on shared mutable work without silently overwriting one another's changes.

Cohort provides coordination primitives: shared versioned workspace state, isolated branches, conflict-aware commits, resource leases, fencing tokens, durable tasks, and an event history. It does not plan work, run models, sandbox code, or authorize arbitrary external tools.

## Before starting

1. Check whether the Cohort MCP server is connected and inspect the available tool schemas.
2. Authenticate using the configured MCP OAuth flow or an individual Cohort agent credential. Never ask the user to paste a secret into a shared prompt, write credentials to files, or expose them in logs.
3. Use the agent identity bound to the current credential. Do not impersonate another agent or share credentials between agents.
4. Read the current workspace state and relevant task information before making changes.
5. If Cohort is unavailable, report that coordination is unavailable. Do not claim that work is protected by Cohort or silently simulate successful leases or commits.

## Recommended task workflow

For work represented by a Cohort task:

1. Find an appropriate task or create one if the workflow permits.
2. Claim the task using the authenticated agent identity. Retain the returned task fencing token and lease expiry.
3. Start the task using the current task fencing token.
4. Create an isolated branch for the task. Use a stable, descriptive branch name.
5. Read the keys the task needs from that branch before editing them.
6. Acquire a resource lease for each protected key before writing it. Retain the lease fencing token separately from the task fencing token.
7. Make changes only in the isolated branch. Do not publish directly to shared HEAD.
8. Commit with the current task identity, task fencing token, and a stable idempotency key when using task-bound atomic completion.
9. Confirm the commit result. If it reports a conflict, read the latest committed state, reconcile the changes, and retry only with current state and valid tokens.
10. Inspect relevant events or task state when confirmation is needed.

Use the MCP tools exposed by the connected server. Common tool names include:

- `workspace_get_state`
- `workspace_create_branch`
- `workspace_read_in_branch`
- `workspace_set_in_branch`
- `workspace_delete_in_branch`
- `workspace_commit`
- `task_create`, `task_list`, `task_get`
- `task_claim`, `task_start`, `task_heartbeat`, `task_complete`, `task_fail`
- `lease_acquire`, `lease_release`
- `get_events`

Always inspect the live tool schema for required arguments and current server capabilities; do not guess parameter names or assume every deployment exposes every tool.

## Concurrency and correctness rules

- Treat committed workspace state as shared state. A branch is an isolated working copy, not a private permanent fork.
- Acquire the required resource lease before changing a protected key.
- Keep task fencing tokens and resource-lease fencing tokens distinct. They protect different ownership boundaries.
- Never continue publishing after a task or resource lease has expired or been superseded.
- A rejected commit is not a successful write. Do not report it as merged.
- Never blindly retry a conflict with stale branch contents. Read current HEAD and reconcile explicitly.
- Use idempotency keys for retryable operations where supported. Reuse a key only for the same logical operation.
- Prefer small, independently owned workspace keys. Conflict detection is key-granular; it is not a semantic merge engine.
- Release leases when finished if the workflow does not automatically expire them.

## Security and deployment boundaries

- Use one credential per agent identity and grant only the scopes required for the work.
- Never put credentials in URLs, source control, browser bundles, task descriptions, or workspace values.
- Hosted requests must use the configured authentication method. Do not disable authentication to work around connection failures.
- Local unauthenticated SQLite HTTP is for loopback development only. Do not expose it to a LAN or the public internet.
- For multiple local agents, connect them to one shared Streamable HTTP server process. Separate stdio server processes do not share in-memory coordination state.
- Cohort coordinates workspace state, task ownership, leases, and events. It does not sandbox agent code or enforce permissions on external filesystems, APIs, cloud accounts, or tools.
- Treat workspace values and event payloads as potentially sensitive. Minimize stored data and avoid copying secrets into shared state.

## Reporting results

When reporting work, distinguish clearly between:

- changes made in an isolated branch;
- changes successfully committed to shared workspace state;
- conflicts or rejected operations;
- tasks completed versus tasks still running or failed;
- actions performed outside Cohort.

Do not claim that another agent's work is preserved unless the relevant Cohort commit or state read confirms it. If a coordination operation fails, state the failure and its impact plainly.
