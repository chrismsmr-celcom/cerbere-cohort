<div align="center">

<img src="docs/cohort-logo.png" alt="Cerbere Cohort" width="200" />

# Cohort build by cerbere

### Coordination infrastructure for multi-agent systems

**Give every agent shared state, explicit ownership, and a safe way to publish concurrent work.**

Cohort is a coordination layer for AI agents that need to work on the same workspace. It provides isolated branches, conflict-aware commits, resource leases, durable task claims, fencing tokens, and an inspectable event history.

It works alongside your existing agents and frameworks through a Python SDK, REST API, and MCP server. Cohort does not replace your agent runtime or decide what work agents should perform.

<br/>

![Open Source](https://img.shields.io/badge/Open%20Source-MIT-4c9a6a?style=flat-square)
![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?style=flat-square)
![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-0b0b0c?style=flat-square)
![Status](https://img.shields.io/badge/Status-Early%20Beta-e8845a?style=flat-square)
[![License](https://img.shields.io/github/license/chrismsmr-celcom/cohort?style=flat-square)](LICENSE)
[![Tests](https://img.shields.io/github/actions/workflow/status/chrismsmr-celcom/cohort/ci.yml?style=flat-square&label=tests)](https://github.com/chrismsmr-celcom/cohort/actions/workflows/ci.yml)

</div>

<p align="center">
  <a href="https://github.com/anthropics/claude-code"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/claudecode-color.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/claudecode-color.png" width="24" height="24" alt="Claude Code" title="Claude Code"></picture></a>&nbsp;&nbsp;
  <a href="https://github.com/openai/codex"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/codex-color.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/codex-color.png" width="24" height="24" alt="Codex CLI" title="Codex CLI"></picture></a>&nbsp;&nbsp;
  <a href="https://github.com/google-gemini/gemini-cli"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/geminicli-color.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/geminicli-color.png" width="24" height="24" alt="Gemini CLI" title="Gemini CLI"></picture></a>&nbsp;&nbsp;
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/cursor.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/cursor.png" width="24" height="24" alt="Cursor" title="Cursor"></picture>&nbsp;&nbsp;
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/githubcopilot.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/githubcopilot.png" width="24" height="24" alt="GitHub Copilot" title="GitHub Copilot"></picture>&nbsp;&nbsp;
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/opencode.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/opencode.png" width="24" height="24" alt="OpenCode" title="OpenCode"></picture>&nbsp;&nbsp;
  <a href="https://github.com/OpenHands/OpenHands"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/openhands-color.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/openhands-color.png" width="24" height="24" alt="OpenHands" title="OpenHands"></picture></a>&nbsp;&nbsp;
  <a href="https://github.com/NousResearch/hermes-agent"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/hermesagent.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/hermesagent.png" width="24" height="24" alt="Hermes" title="Hermes"></picture></a>&nbsp;&nbsp;
  <a href="https://github.com/aaif-goose/Goose"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/goose.png"><img src="https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/light/goose.png" width="24" height="24" alt="Goose" title="Goose"></picture></a>
</p>
<p align="center"><sub>Connect compatible clients through MCP. The icons identify agent projects; they do not imply a separate native integration for each client. See <a href="docs/INTEGRATIONS.md">integration notes</a>.</sub></p>

<div align="center">

<img src="docs/cohort-dashboard-active.png" alt="Cerbere Cohort coordination demo" width="860" />

*Coordinate shared work without silently overwriting another agent's changes.*

</div>

[Quick start](#quick-start) · [How it works](#how-it-works) · [Core capabilities](#core-capabilities) · [MCP](#connect-through-mcp) · [Deployment](#deployment) · [Documentation](#documentation)

---

## The coordination problem

Parallel agents increase throughput only when they can safely share work.

Imagine Claude Code changing an authentication module while Codex updates the same files and a third agent publishes an older snapshot. Without coordination, one agent can overwrite another agent's work, duplicate effort, or continue using stale ownership.

Cohort provides the shared coordination primitives around those agents:

- **Shared state** gives agents a common, versioned workspace.
- **Isolated branches** let agents prepare changes without immediately publishing them.
- **Conflict-aware commits** reject overlapping changes instead of silently overwriting the current state.
- **Resource leases** coordinate temporary ownership of shared keys.
- **Task claims and fencing tokens** prevent an expired worker from completing work with an obsolete claim.
- **Event history** makes coordination activity inspectable.

Cohort coordinates state and ownership. Your agent framework remains responsible for planning, model calls, and tool execution.

## Core capabilities

| Capability | What it provides |
| --- | --- |
| **Shared workspace** | A common key-value state that agents can read and update. |
| **Isolated branches** | Independent working copies created from a known workspace version. |
| **Conflict detection** | Rejects commits when concurrent changes overlap incompatibly. |
| **Explicit resolution** | Supports resolver strategies such as `PreferBranch`, `PreferHead`, and `PreferAgent`. |
| **Resource leases** | Temporary ownership for keys and shared resources, with expiry and handoff. |
| **Fencing tokens** | Monotonically increasing tokens distinguish current lease/task owners from stale workers. |
| **Durable task coordination** | Task lifecycle: `pending → assigned → running → completed/failed`. |
| **Idempotent operations** | Stable idempotency keys make supported retries safe against duplicate commits. |
| **Event history** | Structured events can be inspected and exported as JSONL. |
| **Persistence** | SQLite for local use and PostgreSQL for the hosted multi-tenant service. |
| **Observability export** | Hosted workspaces can export coordination logs to an OTLP/HTTP destination. |

Conflict detection currently operates at key granularity. A conflict resolver makes a decision explicit; it does not guarantee that the selected value is semantically correct.

## How it works

Agents connect through the interface that fits their environment. Each request reaches Cohort's coordination layer, which manages branches, leases, tasks, snapshots, and events.

```mermaid
flowchart TD
    A["Agent runtimes"] --> P["Python SDK"]
    A --> M["MCP server"]
    A --> R["REST API"]
    P --> C["Cohort coordination layer"]
    M --> C
    R --> C
    C --> B["Branches and conflict-aware commits"]
    C --> L["Leases and fencing tokens"]
    C --> T["Durable task coordination"]
    C --> S["Shared state and snapshots"]
    C --> E["Structured event history"]
```

### A typical multi-agent workflow

1. Register a distinct identity and credential for each agent.
2. Claim a task and retain its fencing token.
3. Create a branch from the current workspace state.
4. Read the keys required for the task and acquire leases before protected writes.
5. Make changes on the isolated branch.
6. Commit with the task identity and current fencing token.
7. If the commit conflicts, inspect the latest state and reconcile explicitly.
8. Inspect the event history to understand what happened.

## Quick start

### Requirements

- Python 3.10+
- Git
- An MCP-compatible client (for MCP usage)

### 1. Install the Python package from source

```bash
git clone https://github.com/chrismsmr-celcom/cohort.git
cd cohort
python -m pip install -e "./python"
```

### 2. Run a minimal coordination example

```python
from cerbere_cohort import ConflictError, Workspace

workspace = Workspace()
workspace.seed({"spec/auth": "initial"})

claude = workspace.create_branch("claude-code", "auth-update")
codex = workspace.create_branch("codex", "auth-fix")

claude.set("spec/auth", "updated by Claude Code")
codex.set("spec/auth", "updated by Codex")

workspace.commit("claude-code", claude)

try:
    workspace.commit("codex", codex)
except ConflictError as exc:
    print("Conflict detected:", exc.conflicting_keys)

print(workspace.head.data)
```

Both agents started from the same state and changed the same key. Cohort accepts the first commit and rejects the conflicting commit rather than silently replacing the accepted value.

For a recorded event-by-event example of this outcome, see the [example trace guide](docs/EXAMPLE_TRACE.md). It explains why the first commit is accepted and the second branch is aborted until the conflicting key is explicitly resolved.

For a runnable SDK example, see [two-agent conflict example](examples/01_two_agents_conflict/README.md).

### 3. Run the test suite

```bash
python -m pip install -e "./python[dev]"
python -m pytest python/tests
```

## Connect through MCP

The MCP server exposes Cohort coordination tools to compatible clients. It supports Streamable HTTP for remote clients and stdio for local single-client setups.

Install from the repository root:

```bash
python -m pip install -e "./python"
python -m pip install -e "./integrations/mcp-server"
```

Start a local Streamable HTTP server:

```bash
cerbere-cohort-mcp --transport streamable-http
```

The default local endpoint is:

```text
http://127.0.0.1:8765/mcp
```

Keep the server on loopback for unauthenticated local SQLite use. Do not expose it directly to a network or the public internet.

For remote deployment, authentication, environment variables, available tools, and client-specific setup, read the [MCP server guide](integrations/mcp-server/README.md).

## Use the interface that fits your environment

| Interface | Best suited for |
| --- | --- |
| **Python SDK** | Add coordination directly to Python applications and agent workflows. |
| **MCP server** | Expose shared coordination tools to MCP-compatible agent clients. |
| **REST API** | Integrate a frontend, backend, or custom agent runtime. |
| **Dashboard** | Inspect workspaces, agents, branches, leases, tasks, and events. |
| **SQLite** | Local development and single-machine self-hosting. |
| **PostgreSQL** | Hosted beta persistence and organization-scoped workspaces. |

Cohort is framework-independent at the protocol boundary. A client needs a compatible MCP transport or an application-level integration with the REST API/SDK. See [supported connection paths](docs/INTEGRATIONS.md).

## Deployment

- [Hosted beta deployment](docs/DEPLOYMENT.md) — Vercel, Render, Supabase, environment variables, and deployment verification.
- [Self-hosting](docs/SELF_HOSTING.md) — local Docker Compose and SQLite.
- [MCP server](integrations/mcp-server/README.md) — local and remote MCP configuration.
- [Closed beta tester guide](docs/TESTER_GUIDE.md) — account setup, credentials, the multi-agent test workflow, and known limits.

## Documentation

| Guide | Description |
| --- | --- |
| [Integration guide](docs/INTEGRATIONS.md) | Agent clients, connection methods, and integration boundaries. |
| [Concepts](docs/CONCEPTS.md) | Workspace, branches, conflicts, leases, fencing, and event history. |
| [Example trace](docs/EXAMPLE_TRACE.md) | Read the sample JSONL event trace and its expected conflict/abort outcome. |
| [Git publication gateway](docs/GIT_PUBLICATION_GATEWAY.md) | Security contract and acceptance criteria for fencing Git publication from real agents. |
| [Reliability hardening](docs/RELIABILITY_HARDENING.md) | Acceptance criteria and regression coverage for tenant isolation, atomicity, fencing, idempotency, and concurrency. |
| [MCP server](integrations/mcp-server/README.md) | MCP transports, authentication, tools, and client setup. |
| [Deployment](docs/DEPLOYMENT.md) | Hosted beta architecture and deployment steps. |
| [Self-hosting](docs/SELF_HOSTING.md) | Local Community deployment and security boundary. |
| [Tester guide](docs/TESTER_GUIDE.md) | Beta onboarding and validation scenarios. |
| [Privacy](docs/PRIVACY.md) | Telemetry and data-handling details. |
| [Changelog](CHANGELOG.md) | Release history. |

The FastAPI service also exposes interactive OpenAPI documentation at `/docs` when running.

## Current status and limitations

Cohort is an early beta under active development. The repository currently includes a key-value workspace, isolated branches, conflict-aware commits, resolver strategies, resource leases, deadlock detection, content-addressed snapshots, event replay, SQLite persistence, a PostgreSQL adapter, a FastAPI REST service, and an MCP server.

Important operational boundaries:

- **Local SQLite mode is for trusted local use.** It does not provide the hosted authentication boundary; keep unauthenticated local services bound to loopback.
- **Hosted deployment is not yet a horizontally scalable control plane.** It uses a bounded per-process tenant runtime cache (`COHORT_MAX_TENANT_RUNTIMES`, default 64); idle runtimes may be evicted and restored from PostgreSQL, while active runtimes are pinned. Follow the single-instance and worker constraints in the deployment guide.
- **REST and MCP deployment topologies have operational constraints.** Follow the transport-specific guidance and avoid mixing writers until the shared-runtime boundary is verified for your deployment.
- **Conflict detection is key-based.** Cohort does not perform semantic code review or guarantee that a resolver's chosen value is correct.
- **Cohort is not a sandbox or external tool authorization system.** It coordinates shared state, leases, tasks, and events; it does not contain arbitrary agent code or authorize every external action.
- **The Rust trace analyzer is an early utility** for basic JSONL analysis.

Read the [deployment guide](docs/DEPLOYMENT.md) and [self-hosting security boundary](docs/SELF_HOSTING.md) before exposing any service.

## Roadmap

Areas under development include finer-grained coordination scopes, stronger shared-runtime boundaries across deployment topologies, richer shared resources, broader integration examples, and improved trace analytics. Roadmap items are not presented as shipped capabilities.

## Contributing

Bug reports, integration feedback, and pull requests are welcome.

- Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.
- Report security issues privately using [SECURITY.md](SECURITY.md).
- For beta product feedback, use the [beta feedback issue template](https://github.com/chrismsmr-celcom/cohort/issues/new?template=beta-feedback.yml).

## License

Cerbere Cohort is released under the [MIT License](LICENSE).
