"""Failure-injection tests for durable workspace transaction atomicity."""

import sqlite3

import pytest

from cerbere_cohort.persistence import PersistentWorkspace


@pytest.mark.parametrize("failure_point", ["objects", "events"])
def test_commit_failure_during_persistence_rolls_back_everything_and_recovers(
    tmp_path, monkeypatch, failure_point
):
    db = tmp_path / f"atomic-{failure_point}.db"
    store = PersistentWorkspace(db)
    store.seed({"document": "stable"})
    branch = store.create_branch("agent-a", "atomic-publication")
    branch.set("document", "new value")

    before_head = store.head.version_id
    before_events = store._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    before_objects = store._conn.execute("SELECT COUNT(*) FROM objects").fetchone()[0]

    method_name = "_save_new_objects" if failure_point == "objects" else "_save_new_events"
    original = getattr(store, method_name)

    def persist_then_fail():
        original()
        raise RuntimeError(f"injected failure after {failure_point} persistence")

    monkeypatch.setattr(store, method_name, persist_then_fail)

    with pytest.raises(RuntimeError, match="injected failure"):
        store.execute_idempotent(
            "document", f"write-{failure_point}", "request-hash",
            lambda: {
                "head": store._workspace.commit("agent-a", branch).version_id,
                "ok": True,
            },
        )

    # The live instance must also be restored after the transaction rollback.
    assert store.head.version_id == before_head
    assert store.head.data["document"] == "stable"
    assert store._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == before_events
    assert store._conn.execute("SELECT COUNT(*) FROM objects").fetchone()[0] == before_objects
    assert store._conn.execute("SELECT COUNT(*) FROM idempotency_records").fetchone()[0] == 0
    store.close()

    # A fresh process must observe exactly the last committed state.
    reopened = PersistentWorkspace(db)
    assert reopened.head.version_id == before_head
    assert reopened.head.data["document"] == "stable"
    assert reopened._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == before_events
    assert reopened._conn.execute("SELECT COUNT(*) FROM objects").fetchone()[0] == before_objects
    assert reopened._conn.execute("SELECT COUNT(*) FROM idempotency_records").fetchone()[0] == 0
    reopened.close()


def test_idempotency_record_insert_failure_rolls_back_workspace_commit(tmp_path):
    db = tmp_path / "atomic-idempotency-insert.db"
    store = PersistentWorkspace(db)
    store.seed({"counter": 0})
    branch = store.create_branch("agent-a", "atomic-idempotency")
    branch.set("counter", 1)

    before_head = store.head.version_id
    before_events = store._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    store._conn.execute(
        """
        CREATE TRIGGER reject_idempotency_insert
        BEFORE INSERT ON idempotency_records
        BEGIN
            SELECT RAISE(ABORT, 'injected idempotency persistence failure');
        END
        """
    )
    store._conn.commit()

    with pytest.raises(sqlite3.IntegrityError, match="injected idempotency persistence failure"):
        store.execute_idempotent(
            "counter", "atomic-write", "request-hash",
            lambda: {
                "head": store._workspace.commit("agent-a", branch).version_id,
                "ok": True,
            },
        )

    assert store.head.version_id == before_head
    assert store.head.data["counter"] == 0
    assert store._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == before_events
    assert store._conn.execute("SELECT COUNT(*) FROM idempotency_records").fetchone()[0] == 0
    store.close()

    reopened = PersistentWorkspace(db)
    assert reopened.head.version_id == before_head
    assert reopened.head.data["counter"] == 0
    assert reopened._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == before_events
    assert reopened._conn.execute("SELECT COUNT(*) FROM idempotency_records").fetchone()[0] == 0
    reopened.close()
