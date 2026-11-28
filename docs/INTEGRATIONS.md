# Agent and framework integrations

Cohort is designed to coordinate agents without replacing their runtime. Clients connect through one of three interfaces: the MCP server, the REST API, or the Python package.

The logos in the project README identify agent projects and clients that may be used in an MCP-based workflow. A logo is not a claim that Cohort ships a dedicated plugin, extension, or first-party adapter for that product.

## Connection methods

| Method | What it provides | When to use it |
| --- | --- | --- |
| **MCP Streamable HTTP** | Exposes workspace, branch, lease, task, and event tools to an MCP client. | Remote or shared MCP server deployments. |
| **MCP stdio** | Starts the MCP server as a local subprocess for one client process. | Local development and clients configured with stdio MCP servers. |
| **REST API** | HTTP endpoints for workspace state, branches, tasks, leases, credentials, and events. | Custom agents, backend services, and frontend applications. |
| **Python package** | Direct access to the coordination primitives from Python. | Python agents and application code. |

## MCP-compatible agent clients

The following projects are shown as examples of agent environments with MCP support. Client support and configuration syntax can change between releases; consult each project's current documentation.

| Client | Connection path | Notes |
| --- | --- | --- |
| Claude Code | MCP | Configure Cohort as an MCP server using the transport supported by your installed version. |
| OpenAI Codex CLI | MCP | Use the MCP configuration supported by your Codex CLI release. |
| Cursor | MCP | Add Cohort through Cursor's MCP server settings. |
| Gemini CLI | MCP | Use the MCP server configuration supported by the installed CLI version. |
| GitHub Copilot | MCP | Availability depends on the Copilot surface and MCP support in that environment. |
| OpenCode | MCP | Configure the Cohort MCP endpoint in the client configuration. |
| Mistral Vibe | Streamable HTTP | The current Cohort server supports static Bearer credentials; see the Vibe instructions in the MCP server guide. |
| OpenHands | MCP / application integration | Verify the transport and configuration supported by the deployment you use. |
| Hermes | MCP / application integration | Verify the transport and configuration supported by the deployment you use. |
| Goose | MCP | Configure Cohort using the MCP transport supported by your Goose version. |

This table describes connection paths, not a certification matrix. The Cohort team does not claim to test every client version on every operating system.

## What Cohort exposes over MCP

The MCP server provides tools for:

- Reading committed workspace state.
- Creating branches and reading or changing branch values.
- Committing branch changes with conflict detection.
- Acquiring and releasing resource leases.
- Creating, claiming, starting, heartbeating, completing, failing, and retrying tasks (subject to credential scopes).
- Reading coordination and task events.

The exact tool names, arguments, authorization scopes, and deployment settings are maintained in the [MCP server README](../integrations/mcp-server/README.md).

## Local connection

Install the Python package and MCP server from the repository root:

```bash
python -m pip install -e "./python"
python -m pip install -e "./integrations/mcp-server"
cerbere-cohort-mcp --transport streamable-http
```

The default endpoint is `http://127.0.0.1:8765/mcp`. Local SQLite HTTP mode is unauthenticated and must remain bound to loopback. Do not expose it to a LAN, public interface, or reverse proxy.

## Remote connection

For remote Streamable HTTP, use an authenticated deployment and a distinct credential for each agent identity. The server derives the organization and agent identity from the credential; do not share one credential among agents.

See:

- [MCP server deployment and authentication](../integrations/mcp-server/README.md#remote-streamable-http-on-render)
- [Mistral Vibe CLI configuration](../integrations/mcp-server/README.md#connect-from-mistral-vibe-cli-powershell)
- [Hosted beta deployment constraints](DEPLOYMENT.md)

## Integration boundary

Cohort coordinates shared state and work ownership. It does not:

- Execute model inference.
- Replace an agent framework or task planner.
- Sandbox arbitrary code or terminal commands.
- Authorize an agent's external tools, APIs, filesystem, or cloud permissions.
- Guarantee that a conflict resolver produces semantically correct application data.

Use Cerbere AG when you need runtime security controls around agent actions. Cohort addresses a different problem: coordination when multiple agents share mutable state and tasks.
