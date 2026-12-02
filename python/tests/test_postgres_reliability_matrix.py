"""PostgreSQL reliability regressions for tenant isolation and lease fencing.

These tests use independent database connections to exercise the same boundaries
used by separate API/MCP workers. They run in CI when COHORT_TEST_DATABASE_URL
is configured.
"""
import multiprocessing
import os
import threading
from uuid import uuid4

import pytest

DATABASE_URL = os.getenv("COHORT_TEST_DATABASE_URL", "").strip()
pytestmark = pytest.mark.skipif(
    not DATABASE_URL, reason="COHORT_TEST_DATABASE_URL is not configured"
)


def test_task_records_and_idempotency_keys_are_isolated_by_organization():
    from cerbere_cohort.postgres import PostgresPersistentWorkspace
    from cerbere_cohort.tasks import TaskCoordinator

    workspace_a = PostgresPersistentWorkspace(
        DATABASE_URL, organization_id=str(uuid4())
    )
    workspace_b = PostgresPersistentWorkspace(
        DATABASE_URL, organization_id=str(uuid4())
    )
    try:
        tasks_a = TaskCoordinator(workspace_a._conn)
        tasks_b = TaskCoordinator(workspace_b._conn)

        task_a = tasks_a.create(
            "Reconcile account", {"account": "A"}, idempotency_key="same-client-key"
        )
        task_b = tasks_b.create(
            "Reconcile account", {"account": "B"}, idempotency_key="same-client-key"
        )

        assert task_a["task_id"] != task_b["task_id"]
        assert [item["task_id"] for item in tasks_a.list()] == [task_a["task_id"]]
        assert [item["task_id"] for item in tasks_b.list()] == [task_b["task_id"]]
        assert tasks_a.get(task_a["task_id"])["payload"] == {"account": "A"}
        assert tasks_b.get(task_b["task_id"])["payload"] == {"account": "B"}
    finally:
        workspace_a.close()
        workspace_b.close()


def test_independent_postgres_clients_race_for_one_resource_lease_and_fence_stale_writer():
    from cerbere_cohort import LeaseError
    from cerbere_cohort.postgres import PostgresPersistentWorkspace

    organization_id = str(uuid4())
    first = PostgresPersistentWorkspace(
        DATABASE_URL, require_leases=True, organization_id=organization_id
    )
    second = PostgresPersistentWorkspace(
        DATABASE_URL, require_leases=True, organization_id=organization_id
    )
    barrier = threading.Barrier(2)
    outcomes = []

    def acquire(workspace, agent_id):
        barrier.wait(timeout=10)
        try:
            lease = workspace.acquire_lease(
                agent_id, "deployments/production", duration_seconds=60
            )
            outcomes.append((agent_id, "acquired", lease.fencing_token))
        except LeaseError as exc:
            outcomes.append((agent_id, exc.code, None))

    try:
        threads = [
            threading.Thread(target=acquire, args=(first, "agent-a")),
            threading.Thread(target=acquire, args=(second, "agent-b")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        assert all(not thread.is_alive() for thread in threads)
        winners = [item for item in outcomes if item[1] == "acquired"]
        losers = [item for item in outcomes if item[1] == "lease_held"]
        assert len(winners) == 1
        assert len(losers) == 1

        owner, _, old_token = winners[0]
        owner_workspace = first if owner == "agent-a" else second
        replacement_workspace = second if owner_workspace is first else first
        replacement_agent = "agent-b" if owner == "agent-a" else "agent-a"

        stale_branch = owner_workspace.create_branch(owner, "stale-deployment")
        stale_branch.set("deployments/production", {"version": "stale"})
        owner_workspace.release_lease(owner, "deployments/production")

        replacement = replacement_workspace.acquire_lease(
            replacement_agent, "deployments/production", duration_seconds=60
        )
        assert replacement.fencing_token > old_token

        with pytest.raises(LeaseError) as exc:
            owner_workspace.commit(owner, stale_branch)
        assert exc.value.code == "lease_fenced"

        replacement_workspace.refresh()
        assert "deployments/production" not in replacement_workspace.head.data
    finally:
        first.close()
        second.close()


def test_independent_postgres_clients_execute_same_idempotency_request_once():
    from cerbere_cohort.postgres import PostgresPersistentWorkspace

    organization_id = str(uuid4())
    first = PostgresPersistentWorkspace(
        DATABASE_URL, organization_id=organization_id
    )
    second = PostgresPersistentWorkspace(
        DATABASE_URL, organization_id=organization_id
    )
    barrier = threading.Barrier(2)
    outcomes = []
    executions = []
    outcome_lock = threading.Lock()

    def worker(workspace):
        barrier.wait(timeout=10)

        def operation():
            executions.append("executed")
            return {"execution": 1, "stable": True}

        result = workspace.execute_idempotent(
            "concurrent-scope", "same-key", "same-request", operation
        )
        with outcome_lock:
            outcomes.append(result)

    try:
        threads = [
            threading.Thread(target=worker, args=(first,)),
            threading.Thread(target=worker, args=(second,)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        assert all(not thread.is_alive() for thread in threads)
        assert len(executions) == 1
        assert outcomes == [{"execution": 1, "stable": True}] * 2
        assert first._conn.execute(
            "SELECT COUNT(*) FROM idempotency_records "
            "WHERE scope = ? AND idempotency_key = ?",
            ("concurrent-scope", "same-key"),
        ).fetchone()[0] == 1
    finally:
        first.close()
        second.close()



def _acquire_postgres_lease_from_process(database_url, organization_id, agent_id, barrier, results):
    from cerbere_cohort import LeaseError
    from cerbere_cohort.postgres import PostgresPersistentWorkspace

    workspace = PostgresPersistentWorkspace(
        database_url, require_leases=True, organization_id=organization_id
    )
    try:
        # Each child owns a fresh connection and runtime, as separate API workers do.
        barrier.wait(timeout=20)
        try:
            lease = workspace.acquire_lease(
                agent_id, "deployments/multi-process", duration_seconds=60
            )
            results.put((agent_id, "acquired", lease.fencing_token))
        except LeaseError as exc:
            results.put((agent_id, exc.code, None))
    finally:
        workspace.close()


def test_postgres_lease_exclusivity_holds_across_independent_os_processes():
    from cerbere_cohort.postgres import PostgresPersistentWorkspace

    organization_id = str(uuid4())
    # Initialize the tenant schema before spawning workers so the test isolates
    # transaction coordination rather than racing schema bootstrap.
    initialized = PostgresPersistentWorkspace(
        DATABASE_URL, require_leases=True, organization_id=organization_id
    )
    initialized.close()

    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(2)
    results = ctx.Queue()
    workers = [
        ctx.Process(
            target=_acquire_postgres_lease_from_process,
            args=(DATABASE_URL, organization_id, agent_id, barrier, results),
        )
        for agent_id in ("agent-a", "agent-b")
    ]

    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=45)

    try:
        for worker in workers:
            assert not worker.is_alive(), "PostgreSQL lease worker did not finish"
            assert worker.exitcode == 0

        outcomes = [results.get(timeout=5) for _ in workers]
        assert sum(item[1] == "acquired" for item in outcomes) == 1
        assert sum(item[1] == "lease_held" for item in outcomes) == 1

        verifier = PostgresPersistentWorkspace(
            DATABASE_URL, require_leases=True, organization_id=organization_id
        )
        try:
            leases = verifier._workspace._lease_manager.get_active_leases()
            assert len(leases) == 1
            assert leases["deployments/multi-process"].agent_id in {"agent-a", "agent-b"}
        finally:
            verifier.close()
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)
        results.close()
        results.join_thread()
