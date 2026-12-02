"""Cross-connection idempotency race regressions for SQLite persistence."""
import threading
import time

from cerbere_cohort.persistence import IdempotencyConflict, PersistentWorkspace


def _race(stores, requests):
    barrier = threading.Barrier(len(stores))
    outcomes = []
    executions = []
    outcome_lock = threading.Lock()

    def worker(store, request_hash):
        barrier.wait(timeout=10)

        def operation():
            executions.append(request_hash)
            time.sleep(0.05)
            return {"request_hash": request_hash, "execution": len(executions)}

        try:
            result = store.execute_idempotent(
                "concurrent-scope", "same-key", request_hash, operation
            )
            outcome = ("ok", result)
        except IdempotencyConflict as exc:
            outcome = ("conflict", str(exc))
        with outcome_lock:
            outcomes.append(outcome)

    threads = [
        threading.Thread(target=worker, args=(store, request_hash))
        for store, request_hash in zip(stores, requests)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    assert all(not thread.is_alive() for thread in threads)
    return outcomes, executions


def test_same_key_same_request_executes_once_across_independent_connections(tmp_path):
    database = tmp_path / "idempotency-race.db"
    first = PersistentWorkspace(database)
    second = PersistentWorkspace(database)
    try:
        outcomes, executions = _race([first, second], ["payload-hash"] * 2)

        assert len(executions) == 1
        assert len(outcomes) == 2
        assert all(status == "ok" for status, _ in outcomes)
        assert outcomes[0][1] == outcomes[1][1]
        assert first._conn.execute(
            "SELECT COUNT(*) FROM idempotency_records "
            "WHERE scope = ? AND idempotency_key = ?",
            ("concurrent-scope", "same-key"),
        ).fetchone()[0] == 1
    finally:
        first.close()
        second.close()


def test_concurrent_key_reuse_with_different_requests_has_one_winner(tmp_path):
    database = tmp_path / "idempotency-conflict-race.db"
    first = PersistentWorkspace(database)
    second = PersistentWorkspace(database)
    try:
        outcomes, executions = _race([first, second], ["payload-a", "payload-b"])

        assert len(executions) == 1
        assert sorted(status for status, _ in outcomes) == ["conflict", "ok"]
        assert first._conn.execute(
            "SELECT COUNT(*) FROM idempotency_records "
            "WHERE scope = ? AND idempotency_key = ?",
            ("concurrent-scope", "same-key"),
        ).fetchone()[0] == 1
    finally:
        first.close()
        second.close()
