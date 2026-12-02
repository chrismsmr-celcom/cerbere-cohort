"""Request-scoped PostgreSQL runtime registry for multi-tenant Cohort."""
from __future__ import annotations

import contextvars
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from .postgres import PostgresPersistentWorkspace
from .workspace import Branch
from .tasks import ensure_task_schema

DATABASE_URL = ""
REQUIRE_LEASES = True
_current_runtime: contextvars.ContextVar["TenantRuntime | None"] = contextvars.ContextVar(
    "cohort_tenant_runtime", default=None
)
_registry: dict[str, "TenantRuntime"] = {}
_registry_lock = threading.RLock()
MAX_TENANT_RUNTIMES = max(1, int(__import__("os").getenv("COHORT_MAX_TENANT_RUNTIMES", "64")))


class RuntimeCapacityError(RuntimeError):
    """Raised when every cached tenant runtime is currently in use."""


@dataclass
class TenantRuntime:
    organization_id: str
    workspace: PostgresPersistentWorkspace
    branches: dict[str, dict[str, Any]] = field(default_factory=dict)
    lock: threading.RLock = field(default_factory=threading.RLock)
    active_requests: int = 0
    last_accessed: float = field(default_factory=time.monotonic)


def _ensure_branch_table(runtime: TenantRuntime) -> None:
    conn = runtime.workspace._conn
    conn.execute(
        "CREATE TABLE IF NOT EXISTS api_branches ("
        "branch_id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, branch_name TEXT NOT NULL, "
        "base_version TEXT NOT NULL, current_data_json TEXT NOT NULL, intents_json TEXT NOT NULL, "
        "fencing_tokens_json TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL, "
        "conflicting_keys_json TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    conn.execute(
        "ALTER TABLE api_branches ADD COLUMN IF NOT EXISTS "
        "fencing_tokens_json TEXT NOT NULL DEFAULT '{}'"
    )
    conn.commit()
    ensure_task_schema(conn)


def _restore_branches(runtime: TenantRuntime) -> None:
    workspace = runtime.workspace
    conn = workspace._conn
    committed = {
        (event.agent_id, event.payload.get("branch_name"))
        for event in workspace.get_events()
        if event.action == "workspace.commit"
    }
    for row in conn.execute("SELECT * FROM api_branches").fetchall():
        if (row["agent_id"], row["branch_name"]) in committed:
            conn.execute(
                "UPDATE api_branches SET status = 'merged', conflicting_keys_json = '[]' "
                "WHERE branch_id = ?", (row["branch_id"],)
            )
            continue
        base = workspace._workspace._snapshots.get(row["base_version"])
        if base is None:
            continue
        branch = Branch(
            row["branch_name"], base, workspace._workspace._lease_manager,
            row["agent_id"], workspace._workspace._require_leases,
        )
        branch.current_data = json.loads(row["current_data_json"])
        branch.intents = json.loads(row["intents_json"])
        branch.fencing_tokens = json.loads(row["fencing_tokens_json"] or "{}")
        runtime.branches[row["branch_id"]] = {
            "branch": branch,
            "agent_id": row["agent_id"],
            "status": row["status"],
            "conflicting_keys": json.loads(row["conflicting_keys_json"]),
            "created_at": row["created_at"],
        }
    conn.commit()


def _get_or_create_runtime_locked(org_id: str) -> TenantRuntime:
    runtime = _registry.get(org_id)
    if runtime is not None:
        runtime.last_accessed = time.monotonic()
        return runtime
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required for workspace-scoped runtime")
    workspace = PostgresPersistentWorkspace(
        DATABASE_URL, require_leases=REQUIRE_LEASES, organization_id=org_id
    )
    try:
        workspace._workspace._require_leases = REQUIRE_LEASES
        runtime = TenantRuntime(org_id, workspace)
        _ensure_branch_table(runtime)
        _restore_branches(runtime)
    except Exception:
        workspace.close()
        raise
    _registry[org_id] = runtime
    return runtime


def get_runtime(organization_id: str) -> TenantRuntime:
    """Return a cached runtime; request handlers should use acquire_runtime()."""
    org_id = str(UUID(organization_id))
    with _registry_lock:
        return _get_or_create_runtime_locked(org_id)


def acquire_runtime(organization_id: str) -> TenantRuntime:
    """Pin a tenant runtime for one request, evicting only idle cached runtimes."""
    org_id = str(UUID(organization_id))
    with _registry_lock:
        runtime = _registry.get(org_id)
        if runtime is None and len(_registry) >= MAX_TENANT_RUNTIMES:
            idle = [
                candidate for candidate in _registry.values()
                if candidate.active_requests == 0
            ]
            if not idle:
                raise RuntimeCapacityError(
                    "Tenant runtime capacity is temporarily full; retry the request"
                )
            victim = min(idle, key=lambda candidate: candidate.last_accessed)
            try:
                victim.workspace.close()
            finally:
                _registry.pop(victim.organization_id, None)
        runtime = _get_or_create_runtime_locked(org_id)
        runtime.active_requests += 1
        runtime.last_accessed = time.monotonic()
        return runtime


def release_runtime(runtime: TenantRuntime) -> None:
    """Release a request pin so the runtime can be evicted when idle."""
    with _registry_lock:
        cached = _registry.get(runtime.organization_id)
        if cached is not runtime:
            return
        if runtime.active_requests <= 0:
            raise RuntimeError("Tenant runtime released without an active request")
        runtime.active_requests -= 1
        runtime.last_accessed = time.monotonic()


def set_current_runtime(runtime: TenantRuntime):
    return _current_runtime.set(runtime)


def reset_current_runtime(token) -> None:
    _current_runtime.reset(token)


def current_runtime() -> TenantRuntime:
    runtime = _current_runtime.get()
    if runtime is None:
        raise RuntimeError("No authenticated workspace runtime is bound to this request")
    return runtime


class WorkspaceProxy:
    def __getattr__(self, name):
        return getattr(current_runtime().workspace, name)


class BranchesProxy:
    def __getattr__(self, name):
        return getattr(current_runtime().branches, name)

    def __getitem__(self, key):
        return current_runtime().branches[key]

    def __setitem__(self, key, value):
        current_runtime().branches[key] = value

    def __delitem__(self, key):
        del current_runtime().branches[key]

    def __iter__(self):
        return iter(current_runtime().branches)

    def __len__(self):
        return len(current_runtime().branches)

    def items(self):
        return current_runtime().branches.items()

    def get(self, key, default=None):
        return current_runtime().branches.get(key, default)

    def values(self):
        return current_runtime().branches.values()


class LockProxy:
    def __init__(self):
        self._held = contextvars.ContextVar("cohort_held_tenant_locks", default=())

    def __enter__(self):
        lock = current_runtime().lock
        lock.acquire()
        self._held.set(self._held.get() + (lock,))
        return self

    def __exit__(self, exc_type, exc, tb):
        held = self._held.get()
        if not held:
            raise RuntimeError("Tenant lock released without being acquired")
        self._held.set(held[:-1])
        held[-1].release()
        return False
