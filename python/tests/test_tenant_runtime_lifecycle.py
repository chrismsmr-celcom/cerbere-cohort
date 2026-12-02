"""Lifecycle tests for the bounded per-organization PostgreSQL runtime cache."""

import threading
from types import SimpleNamespace
from uuid import uuid4

import pytest

from cerbere_cohort import tenant_runtime


class FakeWorkspace:
    instances = []

    def __init__(self, *_args, **_kwargs):
        self._workspace = SimpleNamespace(_require_leases=False)
        self.closed = False
        self.__class__.instances.append(self)

    def close(self):
        self.closed = True


def test_runtime_cache_evicts_only_idle_runtimes_and_closes_connections(monkeypatch):
    FakeWorkspace.instances = []
    monkeypatch.setattr(tenant_runtime, "DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(tenant_runtime, "PostgresPersistentWorkspace", FakeWorkspace)
    monkeypatch.setattr(tenant_runtime, "_ensure_branch_table", lambda _runtime: None)
    monkeypatch.setattr(tenant_runtime, "_restore_branches", lambda _runtime: None)
    monkeypatch.setattr(tenant_runtime, "MAX_TENANT_RUNTIMES", 1)
    monkeypatch.setattr(tenant_runtime, "_registry", {})
    monkeypatch.setattr(tenant_runtime, "_registry_lock", threading.RLock())

    organization_a, organization_b = str(uuid4()), str(uuid4())
    runtime_a = tenant_runtime.acquire_runtime(organization_a)

    # A pinned runtime cannot be evicted to make room for another tenant.
    with pytest.raises(tenant_runtime.RuntimeCapacityError):
        tenant_runtime.acquire_runtime(organization_b)
    assert not FakeWorkspace.instances[0].closed

    tenant_runtime.release_runtime(runtime_a)
    runtime_b = tenant_runtime.acquire_runtime(organization_b)

    assert FakeWorkspace.instances[0].closed
    assert runtime_b.organization_id == organization_b
    assert list(tenant_runtime._registry) == [organization_b]

    # Releasing the second tenant makes it eligible for eviction as well.
    tenant_runtime.release_runtime(runtime_b)
    runtime_a_again = tenant_runtime.acquire_runtime(organization_a)
    assert runtime_a_again is not runtime_a
    assert FakeWorkspace.instances[1].closed
    tenant_runtime.release_runtime(runtime_a_again)


def test_same_tenant_requests_share_and_pin_one_runtime(monkeypatch):
    FakeWorkspace.instances = []
    monkeypatch.setattr(tenant_runtime, "DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(tenant_runtime, "PostgresPersistentWorkspace", FakeWorkspace)
    monkeypatch.setattr(tenant_runtime, "_ensure_branch_table", lambda _runtime: None)
    monkeypatch.setattr(tenant_runtime, "_restore_branches", lambda _runtime: None)
    monkeypatch.setattr(tenant_runtime, "MAX_TENANT_RUNTIMES", 1)
    monkeypatch.setattr(tenant_runtime, "_registry", {})
    monkeypatch.setattr(tenant_runtime, "_registry_lock", threading.RLock())

    organization_id = str(uuid4())
    first = tenant_runtime.acquire_runtime(organization_id)
    second = tenant_runtime.acquire_runtime(organization_id)

    assert first is second
    assert first.active_requests == 2
    assert len(FakeWorkspace.instances) == 1

    tenant_runtime.release_runtime(first)
    assert second.active_requests == 1
    assert not FakeWorkspace.instances[0].closed
    tenant_runtime.release_runtime(second)
    assert second.active_requests == 0
