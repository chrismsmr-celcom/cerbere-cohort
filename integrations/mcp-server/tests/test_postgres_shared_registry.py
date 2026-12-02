"""Independent PostgreSQL MCP clients share the durable REST branch registry."""
import os
import threading
from uuid import uuid4

import pytest

DATABASE_URL = os.getenv("COHORT_TEST_DATABASE_URL", "").strip()
pytestmark = pytest.mark.skipif(
    not DATABASE_URL, reason="COHORT_TEST_DATABASE_URL is not configured"
)


def test_independent_mcp_clients_share_branches_and_task_bound_publication(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    from mcp_server import CohortService

    organization_id = str(uuid4())
    first = CohortService(organization_id=organization_id, require_leases=True)
    second = CohortService(organization_id=organization_id, require_leases=True)
    try:
        created = first.create_branch("agent-a", "cross-transport")
        assert created["branch_id"].startswith("mcp-")
        second.acquire_lease("agent-a", "deployment/config", 60)
        first.write_branch(
            "agent-a", "cross-transport", "deployment/config", {"version": "v3"}
        )

        # A second independent connection resolves and reads the same api_branches row.
        assert second.read_branch(
            "agent-a", "cross-transport", "deployment/config"
        )["value"] == {"version": "v3"}

        task = first.create_task("Publish deployment config", {"service": "api"})
        claimed = second.claim_task(task["task_id"], "agent-a", lease_seconds=60)
        second.start_task(task["task_id"], "agent-a", claimed["fencing_token"])

        committed = first.commit_branch(
            "agent-a", "cross-transport",
            task_id=task["task_id"],
            task_fencing_token=claimed["fencing_token"],
            idempotency_key="cross-transport-publish",
        )
        assert committed["committed"] is True
        assert committed["task"]["status"] == "completed"

        second.workspace.refresh()
        assert second.get_state()["state"]["deployment/config"] == {"version": "v3"}
        assert second.get_task(task["task_id"])["status"] == "completed"
    finally:
        first.close()
        second.close()



def _build_independent_rest_mcp_clients(monkeypatch):
    from cerbere_cohort import api
    from cerbere_cohort.postgres import PostgresPersistentWorkspace
    from mcp_server import CohortService

    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    organization_id = str(uuid4())
    rest = PostgresPersistentWorkspace(
        DATABASE_URL, require_leases=True, organization_id=organization_id
    )
    mcp = CohortService(organization_id=organization_id, require_leases=True)
    api._ensure_api_branches_schema(rest._conn, postgres=True)
    monkeypatch.setattr(api, "DATABASE_URL", DATABASE_URL)
    monkeypatch.setattr(api, "workspace", rest)
    monkeypatch.setattr(api, "_branches", {})
    monkeypatch.setattr(api, "_lock", threading.RLock())
    context = {"principal_type": "agent", "agent_id": "agent-a"}
    return api, rest, mcp, context


def test_concurrent_rest_and_mcp_writes_to_one_branch_preserve_both_keys(monkeypatch):
    api, rest, mcp, context = _build_independent_rest_mcp_clients(monkeypatch)
    barrier = threading.Barrier(2)
    outcomes = []
    outcome_lock = threading.Lock()
    try:
        branch = api.create_branch(
            api.BranchCreate(agent_id="agent-a", name="cross-transport-race"),
            context,
        )
        mcp.acquire_lease("agent-a", "config/rest", 60)
        mcp.acquire_lease("agent-a", "config/mcp", 60)

        def rest_writer():
            barrier.wait(timeout=15)
            try:
                result = api.write_branch(
                    branch["id"],
                    api.BranchWrite(key="config/rest", value={"writer": "rest"}),
                    context,
                )
                outcome = ("rest", "ok", result)
            except Exception as exc:
                outcome = ("rest", "error", repr(exc))
            with outcome_lock:
                outcomes.append(outcome)

        def mcp_writer():
            barrier.wait(timeout=15)
            try:
                result = mcp.write_branch(
                    "agent-a", "cross-transport-race",
                    "config/mcp", {"writer": "mcp"},
                )
                outcome = ("mcp", "ok", result)
            except Exception as exc:
                outcome = ("mcp", "error", repr(exc))
            with outcome_lock:
                outcomes.append(outcome)

        workers = [
            threading.Thread(target=rest_writer),
            threading.Thread(target=mcp_writer),
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)

        assert all(not worker.is_alive() for worker in workers)
        assert len(outcomes) == 2
        assert all(item[1] == "ok" for item in outcomes), outcomes

        row = rest._conn.execute(
            "SELECT current_data_json FROM api_branches WHERE branch_id = ?",
            (branch["id"],),
        ).fetchone()
        persisted = __import__("json").loads(row["current_data_json"])
        assert persisted["config/rest"] == {"writer": "rest"}
        assert persisted["config/mcp"] == {"writer": "mcp"}

        committed = api.commit_branch(branch["id"], context=context)
        assert committed["ok"] is True
        state = mcp.get_state()["state"]
        assert state["config/rest"] == {"writer": "rest"}
        assert state["config/mcp"] == {"writer": "mcp"}
    finally:
        mcp.close()
        rest.close()


def test_concurrent_rest_and_mcp_commits_same_key_publish_one_and_report_conflict(monkeypatch):
    from cerbere_cohort.merge import ConflictError

    api, rest, mcp, context = _build_independent_rest_mcp_clients(monkeypatch)
    barrier = threading.Barrier(2)
    outcomes = []
    outcome_lock = threading.Lock()
    try:
        mcp.acquire_lease("agent-a", "release/version", 60)
        rest_branch = api.create_branch(
            api.BranchCreate(agent_id="agent-a", name="rest-release"),
            context,
        )
        mcp_branch = mcp.create_branch("agent-a", "mcp-release")

        api.write_branch(
            rest_branch["id"],
            api.BranchWrite(key="release/version", value="rest-v1"),
            context,
        )
        mcp.write_branch(
            "agent-a", "mcp-release", "release/version", "mcp-v1"
        )

        def rest_commit():
            barrier.wait(timeout=15)
            try:
                result = api.commit_branch(rest_branch["id"], context=context)
                outcome = ("rest", "committed" if result["ok"] else "conflict", result)
            except Exception as exc:
                outcome = ("rest", "error", repr(exc))
            with outcome_lock:
                outcomes.append(outcome)

        def mcp_commit():
            barrier.wait(timeout=15)
            try:
                result = mcp.commit_branch("agent-a", "mcp-release")
                outcome = ("mcp", "committed", result)
            except ConflictError as exc:
                outcome = ("mcp", "conflict", exc.code)
            except Exception as exc:
                outcome = ("mcp", "error", repr(exc))
            with outcome_lock:
                outcomes.append(outcome)

        workers = [
            threading.Thread(target=rest_commit),
            threading.Thread(target=mcp_commit),
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=30)

        assert all(not worker.is_alive() for worker in workers)
        assert len(outcomes) == 2
        assert sorted(item[1] for item in outcomes) == ["committed", "conflict"], outcomes

        state = mcp.get_state()["state"]
        assert state["release/version"] in {"rest-v1", "mcp-v1"}
        rows = rest._conn.execute(
            "SELECT branch_name, status FROM api_branches "
            "WHERE branch_name IN ('rest-release', 'mcp-release')"
        ).fetchall()
        statuses = {row["branch_name"]: row["status"] for row in rows}
        assert sorted(statuses.values()) == ["merged", "open"]
    finally:
        mcp.close()
        rest.close()
