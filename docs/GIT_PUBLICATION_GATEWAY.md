# Git publication gateway

## Purpose

Cohort already coordinates task ownership, resource leases, fencing tokens,
workspace branches, and conflict-aware commits. Its current guarantees stop at
the Cohort workspace commit boundary: it does not intercept arbitrary Git
commands, filesystem writes, or remote pushes.

This document defines the integration boundary required before Cohort can
claim that a stale coding agent is prevented from publishing Git changes.

## Security requirement

A publication is accepted only when all of the following are true at the
publication authority:

- The authenticated principal is the agent assigned to the task.
- The task is active and its lease has not expired.
- The supplied task fencing token equals the current durable token.
- Every protected resource lease required by the change is active and its
  fencing token is current.
- The target ref still matches the expected base (compare-and-swap).
- The publication passes the configured repository and branch policy.

A local hook or client-side wrapper is useful for feedback, but is not a
security boundary: an agent can bypass it by invoking Git directly or using a
different client. Strict enforcement requires the remote publication
authority to reject writes that do not carry valid Cohort authorization.

## Architecture decision

Use a provider-neutral publication contract with provider-specific enforcement
adapters:

1. **Agent adapter** — Codex, Claude Code, or another client obtains the task
   ID, authenticated agent identity, task fencing token, and resource lease
   tokens from Cohort. It works in an isolated Git worktree.
2. **Publication client** — submits the repository, target ref, expected
   current commit, proposed commit, task identity, fencing token, and
   idempotency key to a Cohort-controlled publication path.
3. **Cohort authorization** — validates task ownership, expiry, fencing token,
   resource leases, idempotency, and repository policy using durable state.
4. **Provider enforcement adapter** — performs the ref update through an
   authority that can reject direct unauthorized writes. The adapter must
   preserve compare-and-swap semantics and report conflicts without force
   overwriting another agent's work.
5. **Audit trail** — records accepted, rejected, and conflicting publication
   attempts with agent, task, token, repository, ref, expected commit, and
   resulting commit identifiers. Never log credentials.

## Enforcement modes

### Mode A: managed remote provider

For GitHub or another hosted provider, Cohort must publish through an
authenticated app/service identity and the repository must prevent agents from
writing directly around that path. Repository permissions and branch
protection/rulesets must make the gateway the enforced publication route.
The provider adapter must use a ref update with an expected old SHA (CAS).
A preflight token check followed by an unrestricted direct push is not
sufficient because it has a time-of-check/time-of-use race.

### Mode B: self-hosted Git receiver

For a self-hosted bare repository, a server-side receive hook can validate the
publication at the receiver. The hook must fail closed when Cohort cannot be
reached, must validate every updated ref, and must coordinate token validation
with the ref transaction so a takeover cannot race between validation and
acceptance. Client-side hooks alone do not satisfy this requirement.

### Local-only wrapper

A `cohort git publish` client wrapper may be added for usability and local
testing. It must be labelled as a workflow guard, not a security guarantee,
unless direct remote writes are independently blocked.

## Proposed request contract

The first provider-neutral request should contain:

- `repository_id`: stable Cohort/provider repository identity.
- `target_ref`: fully qualified ref, such as `refs/heads/feature`.
- `expected_old_sha`: exact remote ref SHA observed before work.
- `new_sha`: commit SHA proposed for publication.
- `task_id`: Cohort task being completed.
- `agent_id`: authenticated agent identity; never trusted from request body
  when it differs from the authenticated principal.
- `task_fencing_token`: token returned by `task_claim`.
- `resource_fencing_tokens`: resource-to-token mapping for protected paths
  or logical resources.
- `idempotency_key`: stable key for safe retries.

The authenticated identity must come from the credential/session. Body fields
are assertions to compare against that identity, not a way to impersonate an
agent.

## Required behavior

| Condition | Required result |
| --- | --- |
| Current owner and current token | Continue to ref CAS |
| Expired task lease | Reject; no ref update |
| Superseded task token | Reject as fenced; no ref update |
| Wrong authenticated agent | Reject as unauthorized |
| Missing required resource lease | Reject; no ref update |
| Resource token superseded | Reject as fenced; no ref update |
| Remote ref differs from expected SHA | Conflict; no force update |
| Same idempotency key and same request | Return original result |
| Same idempotency key and different request | Reject with idempotency conflict |
| Cohort authorization unavailable | Fail closed; no ref update |

## Implementation status

The first core slice now provides a transaction-locked task publication guard.
It validates the active task owner and fencing token, checks supplied resource
lease tokens against durable lease state, persists idempotent publication
results, and emits a `task.git_published` audit event.

The provider callback executes while the Cohort transaction lock is held. This
prevents another Cohort task claim from replacing the owner between
authorization and the remote ref update. The callback is required to use a
provider-side compare-and-swap and a bounded network timeout. It must also
treat a retry where the target already equals the requested new SHA as
idempotent, covering the failure window where the provider update succeeds but
the local database commit does not.

The coordinator primitive is now used by an authenticated GitHub publication
endpoint. The endpoint uses a GitHub App installation token (or a configured
fine-grained token), verifies a task-scoped staging ref, and applies a
compare-and-swap update to the target ref. It still does not upload Git objects
or block direct pushes by itself. Cohort must not claim mandatory remote Git
publication protection until the repository rulesets and real stale-agent
tests are deployed and verified.

## GitHub adapter (first implementation)

The API exposes:

```http
POST /api/tasks/{task_id}/publish/github
Authorization: Bearer <Cohort agent credential>
X-Organization-ID: <workspace id>
Idempotency-Key: <stable publication key>
Content-Type: application/json
```

Request body:

```json
{
  "repository_id": "owner/repository",
  "target_ref": "refs/heads/feature",
  "expected_old_sha": "<40-character SHA>",
  "new_sha": "<40-character SHA>",
  "fencing_token": 7,
  "resource_fencing_tokens": {
    "src/app.py": 3
  }
}
```

The agent identity is taken from the authenticated Cohort credential, never
from the request body. The endpoint accepts agent credentials only. Cohort
checks the task and resource fencing tokens before invoking the provider.

The GitHub adapter uses GraphQL `updateRefs` with `RefUpdate.beforeOid`,
`afterOid`, and `force: false`. GitHub documents that `beforeOid` must
match the current ref before the update and that `updateRefs` applies its
updates atomically. The adapter reads the ref before and after the mutation,
handles retries where the new SHA is already present, and never falls back to
an unconditional update.

### Required Render environment

Preferred authentication is a GitHub App installation:

- `COHORT_GITHUB_APP_ID`
- `COHORT_GITHUB_APP_PRIVATE_KEY` (PEM; newlines may be literal or escaped as `\\n`)
- `COHORT_GITHUB_APP_INSTALLATION_ID`
- `COHORT_GITHUB_ALLOWED_REPOSITORIES` (comma-separated `owner/repository` allowlist)
- `COHORT_GITHUB_ALLOWED_REFS` (comma-separated fully qualified branch refs or glob patterns, e.g. `refs/heads/main,refs/heads/release/*`)

Set the GitHub App installation permissions to **Contents: Read and write**
and install it only on repositories Cohort is allowed to publish to. The
adapter mints and caches short-lived installation tokens. A fine-grained
`COHORT_GITHUB_TOKEN` is supported as a fallback, but a long-lived PAT is not
the preferred production credential.

Optional: `COHORT_GITHUB_TIMEOUT_SECONDS` (default 10, allowed 1–30).

### Important deployment boundary

The proposed commit object must already exist in the GitHub repository before
the endpoint can move the target ref. This adapter does not upload Git objects
or create commits. The next slice must add a controlled staging/object-ingest
path for agent-produced commits.

The adapter alone does not make itself mandatory. Before enabling it on a
real repository:

1. Remove direct write access from coding-agent identities.
2. Configure a repository ruleset for protected target branches so only the
   Cohort GitHub App can update them.
3. Keep agent-pushed staging refs outside the protected target pattern; the
   App must be able to read the staged commit object.
4. Test that a normal direct push by an agent is rejected, while the Cohort
   publication endpoint succeeds.
5. Test an expired agent token after a replacement agent has acquired a
   higher fencing token; the stale publication must leave the protected ref
   unchanged.

Do not enable this endpoint as a production security boundary until those
repository permissions and end-to-end tests are in place.

## Integration sequence

1. Implement and test the provider-neutral request model and authorization
   contract. Reuse the existing task and lease coordinators; do not duplicate
   fencing logic. (Implemented.)
2. Implement a hosted-provider adapter with enforceable repository permissions.
   GitHub is the first provider; the authenticated endpoint now requires a
   verified task-scoped staging ref. Mandatory repository enforcement and the
   stale-agent end-to-end test remain.
3. Add concurrency tests where agent A's lease expires, agent B receives a
   higher token, and A's publication is rejected at the receiver.
4. Add CAS tests for stale remote refs, idempotent retry tests, and failure
   injection proving rejected/failed publication never advances the ref.
5. Connect one real Codex client and one real Claude Code client through the
   same publication path. Test both direct bypass attempts and the enforced
   path.
6. Document precisely which repository settings are required to make the
   gateway mandatory.

## Explicit non-goals for the first integration

- Intercepting arbitrary local filesystem writes.
- Treating a Git pre-commit or pre-push hook as tamper-proof.
- Claiming that MCP connectivity alone fences Git operations.
- Force-pushing to resolve conflicts automatically.
- Supporting every Git hosting provider in the first release.

## Acceptance criteria

The integration is not considered complete until an automated test proves
that a stale agent cannot advance the protected remote ref after another agent
has acquired a higher fencing token, even when the stale agent attempts to
publish through the normal Git client. A real-agent test must then verify the
same boundary with Codex and Claude Code.

Until those tests pass, Cohort's guarantee remains limited to commits made
through its own workspace/task coordination APIs.
