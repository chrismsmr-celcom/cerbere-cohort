# SaaS deployment (early beta)

This guide deploys the hosted REST API and React dashboard. It describes the current beta architecture, not a horizontally scalable production control plane.

## Architecture and constraints

- **Frontend:** Vercel (React/Vite dashboard).
- **API:** one Render web-service instance, one Uvicorn worker.
- **Database:** Supabase PostgreSQL, also used for Supabase Auth membership records.
- **Authentication:** Supabase Auth access tokens verified through the project's asymmetric JWKS keys.
- **Tenant isolation:** each organization is routed to a dedicated PostgreSQL schema.

Multiple organizations can use the same API instance. The tenant runtime, branch registry, and coordination engine caches are process-local, so do not scale the API to multiple Render instances or multiple Uvicorn workers. Cross-process API/MCP writes are not coordinated. Within the single process, tenant runtimes are held in a bounded LRU cache; idle tenant connections can be evicted and restored from PostgreSQL.

Do not configure an unrelated database for the API: membership checks read `public.cohort_memberships` from the same `DATABASE_URL` used by the runtime.

## 1. Configure Supabase

1. Create a Supabase project and apply **all** files in `supabase/migrations/` in ascending filename order. The sequence currently ends at `202611220003_observability_exports.sql`; applying only the first migration leaves onboarding, credentials, invitations, audit, and organization-profile schema incomplete.
2. Configure Supabase Auth to use asymmetric JWT signing keys (ES256 or RS256). The API obtains public keys from `SUPABASE_URL/auth/v1/.well-known/jwks.json`.
3. In Auth → URL Configuration, set the dashboard production origin as Site URL and add the exact production and preview redirect URLs you use.
4. Use the project's PostgreSQL connection string as `DATABASE_URL`. Prefer a direct or session-pooler connection suitable for a long-running API; do not use transaction-pooler mode.

The API expects `public.cohort_memberships` with `organization_id`, `user_id`, `role`, and `status`. Active roles are `owner`, `admin`, and `member`; viewers are read-only. The API does not trust organization or role claims supplied by the browser.

The normal onboarding flow creates the organization and initial owner membership after the user signs in. Additional memberships must be provisioned through trusted admin tooling or the SQL Editor, not through the public browser client.

## 2. Deploy the API on Render

Create a **Web Service** from this repository:

| Setting | Value |
| --- | --- |
| Runtime | Python |
| Root directory | `python` |
| Build command | `pip install ".[postgres]"` |
| Start command | `uvicorn cerbere_cohort.api:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health check path | `/api/health` (liveness) |
| Instances | **One** |
| Uvicorn workers | **One** |

Set these environment variables:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Supabase PostgreSQL connection string |
| `SUPABASE_URL` | Supabase project URL |
| `COHORT_CORS_ORIGINS` | Exact dashboard origin(s), comma-separated, no wildcard |
| `COHORT_ENV` | `production` |
| `COHORT_REQUIRE_LEASES` | `true` for hosted beta; every agent must acquire a lease before writing a key |
| `COHORT_MAX_TENANT_RUNTIMES` | Optional; maximum cached organization runtimes, default `64` (minimum `1`). Active request runtimes are never evicted; if all slots are active, new tenant requests receive HTTP `503` and can be retried. |
| `COHORT_TELEMETRY_COLLECTOR_ENABLED` | Optional; `true` only if accepting opt-in Community installation pings |

`COHORT_ORGANIZATION_ID` is not required. Organizations are created through onboarding and selected per request after membership verification. Render provides `PORT`; do not hard-code it.

Do not set `COHORT_CORS_ORIGINS=*` in hosted PostgreSQL mode. Keep secrets in Render's environment settings; do not commit them to the repository.

### Free plan behavior

The current Render service may use the Free plan, which suspends after inactivity. A cold start can take longer than a normal API request. The dashboard's default request timeout is 90 seconds to accommodate this; it does not automatically retry timed-out writes because the server may already have applied them. For predictable beta availability, move to an always-on paid plan when budget permits.

## 3. Deploy the dashboard on Vercel

Import the repository and configure the Vite app:

- Root directory: `web`
- Build command: `npm run build`
- Output directory: `dist`

Set build-time environment variables:

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | Public Render API URL, no trailing slash |
| `VITE_SUPABASE_URL` | Same Supabase project URL used by the API |
| `VITE_SUPABASE_ANON_KEY` | Supabase publishable/anon key only |
| `VITE_API_TIMEOUT_MS` | Optional; default 90000, maximum 180000 |

Vite embeds `VITE_*` values in public browser assets. Never use a service-role key, PostgreSQL password, or any other server secret in a `VITE_*` variable.

## 4. Verify the deployment

1. Open `https://YOUR-API/api/health`. Confirm `persistence=postgresql`, `authentication=supabase`, `configuration.supabase_url_configured=true`, `configuration.cors_origins_configured=true`, and `single_instance_required=true`.
2. Open `https://YOUR-API/api/ready`. It must return HTTP 200 with `database`, `membership_table`, `application_schema`, `onboarding_trigger`, `supabase_url`, `supabase_jwks`, and `cors_origins` checks all true. The application-schema check covers the columns introduced by every committed Supabase migration.
3. Open `https://YOUR-API/docs` and inspect the actual OpenAPI schemas.
4. Sign in through the dashboard. Confirm a non-member receives 403 and an active member can read workspace state.
5. With two distinct agent credentials, create both branches from the same head before either commit. Agent A acquires the lease, writes, commits, and releases it. Agent B then acquires the lease and writes through its older branch. Its commit must report a conflict. Inspect and resolve it; verify the final state and event history.
6. Repeat the same API flow in a second organization and confirm it cannot read or mutate the first organization state.
7. Restart the API and confirm persisted workspace state and open branches are restored.
8. Confirm Render is running exactly one instance and the deployment logs show no database/JWKS or membership errors.

The readiness endpoint verifies database connectivity, required application tables and columns, the signup workspace-provisioning trigger, and the configured Supabase JWKS signing keys. It does not validate a real user's JWT or membership; the authenticated end-to-end test is still required.

## 5. Current operational limits

- One API process/instance only. Do not horizontally scale until the tenant runtime and branch registry are moved behind a shared coordination boundary.
- Multiple organizations are schema-isolated in PostgreSQL. The process-local runtime cache is bounded by `COHORT_MAX_TENANT_RUNTIMES` (default 64); only idle runtimes are evicted, and their state is reloaded from PostgreSQL on the next request. If every cache slot is active, a new tenant request receives HTTP 503 rather than evicting an in-use connection. This bounds connection growth but does not make the API horizontally scalable.
- Remote MCP Streamable HTTP authenticates every agent request and routes it to the organization schema identified by its globally unique agent credential. It can serve multiple organizations on one MCP service instance.
- The REST API and MCP server use a durable `api_branches` registry within the workspace database, including migration of legacy MCP branch records. Their runtime caches are still process-local. Keep each service at one instance and one worker, and do not scale or run multiple independent writer processes against the same workspace until the runtime coordination boundary is explicitly designed and verified.
- Agent credentials are bound to an agent identity and events distinguish the authenticated actor from the target agent. This is not external-tool authorization or sandboxing.
- Free Render hosting can sleep when idle.

Treat this as an early-beta deployment, not an enterprise-ready multi-instance coordination service.

## 6. Configure external observability export

The hosted API can forward workspace coordination events to one OTLP/HTTP logs destination per workspace.

- Apply `supabase/migrations/202611220003_observability_exports.sql` after the earlier migrations.
- Set `COHORT_EXPORT_ENCRYPTION_KEY` on the API service. The Render Blueprint now declares this as a generated secret. If you manage environment variables outside the Blueprint, generate a stable 32-byte secret (for example, `openssl rand -hex 32`) and set it manually. **Do not rotate this key after destinations have been configured** unless you first re-encrypt or remove those destinations; old credentials cannot be decrypted with a new key.
- Restart/redeploy the API after setting the key. The exporter runs in the API process; keep the existing one-instance/one-worker constraint.
- Workspace owners/admins can configure the destination in Dashboard → Setting → External observability. The API key/header is encrypted before it is stored in PostgreSQL and is never returned to the browser after save.
- Use the **Send test log** action before running agents. For Datadog, use the OTLP/HTTP logs endpoint for the account's site and the `dd-api-key` header. Other OTLP-compatible backends can use their required auth header.

The beta exporter sends logs only (not traces or metrics), retries failed batches after a short delay, and uses at-least-once delivery. Consumers should deduplicate with `cohort.event_id`. It intentionally omits workspace values, prompts, full change payloads, and credentials. Exported metadata still contains operational identifiers such as agent IDs and branch names; treat the destination with the same access controls as Cohort's event log.
