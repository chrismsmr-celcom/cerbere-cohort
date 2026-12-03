"""Durable task ownership, leases, fencing, retries, and lifecycle transitions."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any


class TaskError(ValueError):
    def __init__(self, message: str, *, code: str = "task_error", status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(value: Any) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def ensure_task_schema(conn) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS agent_tasks (
            task_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('pending', 'assigned', 'running', 'completed', 'failed')),
            assigned_agent_id TEXT,
            lease_expires_at DOUBLE PRECISION,
            fencing_token BIGINT NOT NULL DEFAULT 0,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            result_json TEXT,
            result_hash TEXT,
            completion_key TEXT,
            error TEXT,
            creation_key TEXT UNIQUE,
            creation_hash TEXT,
            created_at DOUBLE PRECISION NOT NULL,
            updated_at DOUBLE PRECISION NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS agent_task_events (
            event_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            agent_id TEXT,
            action TEXT NOT NULL,
            fencing_token BIGINT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at DOUBLE PRECISION NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS git_publications (
            idempotency_key TEXT PRIMARY KEY,
            request_hash TEXT NOT NULL,
            task_id TEXT NOT NULL,
            agent_id TEXT NOT NULL,
            fencing_token BIGINT NOT NULL,
            result_json TEXT NOT NULL,
            created_at DOUBLE PRECISION NOT NULL
        )"""
    )
    conn.commit()


class TaskCoordinator:
    """Database-backed task state machine; safe across independent DB clients."""

    def __init__(self, connection):
        self._conn = connection
        ensure_task_schema(connection)

    def _begin(self):
        self._conn.execute("BEGIN IMMEDIATE")

    def _event(self, task_id, agent_id, action, token, payload=None):
        self._conn.execute(
            """INSERT INTO agent_task_events
               (event_id, task_id, agent_id, action, fencing_token, payload_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), task_id, agent_id, action, token, _json(payload or {}), time.time()),
        )

    def _row(self, task_id):
        row = self._conn.execute("SELECT * FROM agent_tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise TaskError("Task not found", code="task_not_found", status_code=404)
        return row

    @staticmethod
    def _serialize(row):
        return {
            "task_id": row["task_id"],
            "title": row["title"],
            "payload": json.loads(row["payload_json"]),
            "status": row["status"],
            "assigned_agent_id": row["assigned_agent_id"],
            "lease_expires_at": row["lease_expires_at"],
            "fencing_token": row["fencing_token"],
            "attempt_count": row["attempt_count"],
            "result": json.loads(row["result_json"]) if row["result_json"] else None,
            "error": row["error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create(self, title: str, payload: Any, idempotency_key: str | None = None):
        if not title or not title.strip():
            raise TaskError("Task title is required", code="invalid_task", status_code=422)
        payload_json = _json(payload)
        request_hash = _hash({"title": title.strip(), "payload": payload})
        task_id = str(uuid.uuid4())
        now = time.time()
        self._begin()
        try:
            if idempotency_key:
                existing = self._conn.execute(
                    "SELECT * FROM agent_tasks WHERE creation_key = ?", (idempotency_key,)
                ).fetchone()
                if existing:
                    if existing["creation_hash"] != request_hash:
                        raise TaskError(
                            "Idempotency key was reused with a different task",
                            code="idempotency_key_reused",
                        )
                    self._conn.commit()
                    return self._serialize(existing)
            self._conn.execute(
                """INSERT INTO agent_tasks
                   (task_id, title, payload_json, status, fencing_token, attempt_count,
                    creation_key, creation_hash, created_at, updated_at)
                   VALUES (?, ?, ?, 'pending', 0, 0, ?, ?, ?, ?)""",
                (task_id, title.strip(), payload_json, idempotency_key, request_hash, now, now),
            )
            self._event(task_id, None, "task.created", 0, {"title": title.strip()})
            row = self._row(task_id)
            self._conn.commit()
            return self._serialize(row)
        except BaseException:
            self._conn.rollback()
            raise

    def get(self, task_id: str):
        return self._serialize(self._row(task_id))

    def list(self, limit: int = 100):
        if limit < 1 or limit > 500:
            raise TaskError("limit must be between 1 and 500", code="invalid_limit", status_code=422)
        rows = self._conn.execute(
            "SELECT * FROM agent_tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._serialize(row) for row in rows]

    def claim(self, task_id: str, agent_id: str, lease_seconds: float = 60):
        if not agent_id or not agent_id.strip() or not 1 <= lease_seconds <= 86400:
            raise TaskError("Invalid agent or lease duration", code="invalid_claim", status_code=422)
        now = time.time()
        self._begin()
        try:
            row = self._row(task_id)
            active = row["lease_expires_at"] is not None and row["lease_expires_at"] > now
            if row["status"] in {"completed", "failed"}:
                raise TaskError("Task is terminal", code="task_terminal")
            if active:
                if row["assigned_agent_id"] == agent_id:
                    self._conn.execute(
                        "UPDATE agent_tasks SET lease_expires_at = ?, updated_at = ? WHERE task_id = ?",
                        (now + lease_seconds, now, task_id),
                    )
                    result = self._row(task_id)
                    self._conn.commit()
                    return self._serialize(result)
                raise TaskError("Task is already leased", code="task_leased")
            token = int(row["fencing_token"]) + 1
            attempt = int(row["attempt_count"]) + 1
            self._conn.execute(
                """UPDATE agent_tasks SET status = 'assigned', assigned_agent_id = ?,
                   lease_expires_at = ?, fencing_token = ?, attempt_count = ?, updated_at = ?
                   WHERE task_id = ?""",
                (agent_id, now + lease_seconds, token, attempt, now, task_id),
            )
            self._event(task_id, agent_id, "task.assigned", token, {"attempt": attempt})
            result = self._row(task_id)
            self._conn.commit()
            return self._serialize(result)
        except BaseException:
            self._conn.rollback()
            raise

    def _owned(self, task_id, agent_id, fencing_token, now):
        row = self._row(task_id)
        if row["assigned_agent_id"] != agent_id or int(row["fencing_token"]) != int(fencing_token):
            raise TaskError("Stale task owner or fencing token", code="task_fenced")
        if row["lease_expires_at"] is None or row["lease_expires_at"] <= now:
            raise TaskError("Task lease expired", code="task_lease_expired")
        return row

    def start(self, task_id: str, agent_id: str, fencing_token: int):
        now = time.time()
        self._begin()
        try:
            row = self._owned(task_id, agent_id, fencing_token, now)
            if row["status"] == "running":
                self._conn.commit()
                return self._serialize(row)
            if row["status"] != "assigned":
                raise TaskError("Only an assigned task can start", code="invalid_task_transition")
            self._conn.execute(
                "UPDATE agent_tasks SET status = 'running', updated_at = ? WHERE task_id = ?",
                (now, task_id),
            )
            self._event(task_id, agent_id, "task.started", fencing_token)
            result = self._row(task_id)
            self._conn.commit()
            return self._serialize(result)
        except BaseException:
            self._conn.rollback()
            raise

    def heartbeat(self, task_id: str, agent_id: str, fencing_token: int, lease_seconds: float = 60):
        if not 1 <= lease_seconds <= 86400:
            raise TaskError("Invalid lease duration", code="invalid_lease_duration", status_code=422)
        now = time.time()
        self._begin()
        try:
            row = self._owned(task_id, agent_id, fencing_token, now)
            if row["status"] not in {"assigned", "running"}:
                raise TaskError("Task is not active", code="invalid_task_transition")
            self._conn.execute(
                "UPDATE agent_tasks SET lease_expires_at = ?, updated_at = ? WHERE task_id = ?",
                (now + lease_seconds, now, task_id),
            )
            self._event(task_id, agent_id, "task.heartbeat", fencing_token)
            result = self._row(task_id)
            self._conn.commit()
            return self._serialize(result)
        except BaseException:
            self._conn.rollback()
            raise

    def complete_in_transaction(self, task_id: str, agent_id: str, fencing_token: int,
                                 result: Any, idempotency_key: str):
        """Complete a task inside a caller-owned transaction.

        This lets a branch commit and its task completion share one atomic
        transaction, so a stale task owner cannot publish workspace state.
        """
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise TaskError("An authenticated agent identity is required", code="invalid_agent_id", status_code=422)
        if not isinstance(fencing_token, int) or isinstance(fencing_token, bool) or fencing_token < 1:
            raise TaskError("A positive task fencing token is required", code="invalid_fencing_token", status_code=422)
        if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 200:
            raise TaskError("A completion idempotency key is required", code="invalid_idempotency_key", status_code=422)
        result_json = _json(result)
        result_hash = _hash(result)
        now = time.time()
        row = self._row(task_id)
        if row["status"] == "completed":
            if row["assigned_agent_id"] != agent_id or int(row["fencing_token"]) != int(fencing_token):
                raise TaskError("Stale task owner or fencing token", code="task_fenced")
            if row["completion_key"] == idempotency_key and row["result_hash"] == result_hash:
                return self._serialize(row)
            raise TaskError("Task was already completed with a different result", code="task_already_completed")
        row = self._owned(task_id, agent_id, fencing_token, now)
        if row["status"] != "running":
            raise TaskError("Only a running task can complete", code="invalid_task_transition")
        self._conn.execute(
            """UPDATE agent_tasks SET status = 'completed', result_json = ?,
               result_hash = ?, completion_key = ?, lease_expires_at = NULL,
               updated_at = ? WHERE task_id = ?""",
            (result_json, result_hash, idempotency_key, now, task_id),
        )
        self._event(task_id, agent_id, "task.completed", fencing_token, {"result_hash": result_hash})
        return self._serialize(self._row(task_id))

    def complete(self, task_id: str, agent_id: str, fencing_token: int,
                 result: Any, idempotency_key: str):
        self._begin()
        try:
            completed = self.complete_in_transaction(
                task_id, agent_id, fencing_token, result, idempotency_key
            )
            self._conn.commit()
            return completed
        except BaseException:
            self._conn.rollback()
            raise

    def fail(self, task_id: str, agent_id: str, fencing_token: int, error: str):
        if not error or len(error) > 4000:
            raise TaskError("A failure reason of at most 4000 characters is required", code="invalid_task_error", status_code=422)
        now = time.time()
        self._begin()
        try:
            row = self._owned(task_id, agent_id, fencing_token, now)
            if row["status"] not in {"assigned", "running"}:
                raise TaskError("Task is not active", code="invalid_task_transition")
            self._conn.execute(
                """UPDATE agent_tasks SET status = 'failed', error = ?,
                   lease_expires_at = NULL, updated_at = ? WHERE task_id = ?""",
                (error, now, task_id),
            )
            self._event(task_id, agent_id, "task.failed", fencing_token, {"error": error})
            result = self._row(task_id)
            self._conn.commit()
            return self._serialize(result)
        except BaseException:
            self._conn.rollback()
            raise

    def retry(self, task_id: str):
        """Explicitly requeue a failed task; the next claim receives a new token."""
        now = time.time()
        self._begin()
        try:
            row = self._row(task_id)
            if row["status"] != "failed":
                raise TaskError("Only failed tasks can be retried", code="task_not_retryable")
            previous_token = int(row["fencing_token"])
            self._conn.execute(
                """UPDATE agent_tasks SET status = 'pending', assigned_agent_id = NULL,
                   lease_expires_at = NULL, result_json = NULL, result_hash = NULL,
                   completion_key = NULL, error = NULL, updated_at = ?
                   WHERE task_id = ?""",
                (now, task_id),
            )
            self._event(task_id, None, "task.requeued", previous_token)
            result = self._row(task_id)
            self._conn.commit()
            return self._serialize(result)
        except BaseException:
            self._conn.rollback()
            raise

    def publish_with_fencing(
        self,
        *,
        task_id: str,
        agent_id: str,
        fencing_token: int,
        repository_id: str,
        target_ref: str,
        expected_old_sha: str,
        new_sha: str,
        idempotency_key: str,
        publish_ref,
        resource_fencing_tokens: dict[str, int] | None = None,
    ):
        """Authorize and publish a Git ref while task ownership is transaction-locked.

        The provider callback must perform a remote compare-and-swap against
        expected_old_sha. It runs before this transaction commits so another
        agent cannot acquire a replacement task token between authorization
        and the remote ref update.
        """
        if not idempotency_key or len(idempotency_key) > 200:
            raise TaskError(
                "A publication idempotency key is required",
                code="invalid_idempotency_key",
                status_code=422,
            )
        if not all(isinstance(value, str) and value.strip() for value in (
            repository_id, target_ref, expected_old_sha, new_sha
        )):
            raise TaskError("Invalid publication target", code="invalid_publication", status_code=422)
        if not target_ref.startswith("refs/heads/"):
            raise TaskError("Only branch refs can be published", code="invalid_publication_ref", status_code=422)
        branch_name = target_ref.removeprefix("refs/heads/")
        forbidden_ref_chars = set(" ~^:?*[\\\\")
        ref_parts = branch_name.split("/")
        if (
            not branch_name
            or any(not part or part in {".", ".."} or part.startswith(".") or part.endswith(".") or part.endswith(".lock") for part in ref_parts)
            or any(char in forbidden_ref_chars or ord(char) < 32 or ord(char) == 127 for char in branch_name)
            or ".." in branch_name
            or "@{" in branch_name
            or branch_name.endswith(("/", "."))
        ):
            raise TaskError("Invalid Git branch ref", code="invalid_publication_ref", status_code=422)
        for value in (expected_old_sha, new_sha):
            if len(value) != 40 or any(char not in "0123456789abcdefABCDEF" for char in value):
                raise TaskError("Commit SHA must be a 40-character hexadecimal SHA-1", code="invalid_commit_sha", status_code=422)

        if resource_fencing_tokens is not None and not isinstance(resource_fencing_tokens, dict):
            raise TaskError("Invalid resource fencing tokens", code="invalid_resource_fencing_tokens", status_code=422)
        resources = resource_fencing_tokens if resource_fencing_tokens is not None else {}
        if any(
            not isinstance(key, str) or not key.strip()
            or not isinstance(token, int) or isinstance(token, bool) or token < 1
            for key, token in resources.items()
        ):
            raise TaskError("Invalid resource fencing tokens", code="invalid_resource_fencing_tokens", status_code=422)

        request = {
            "task_id": task_id,
            "agent_id": agent_id,
            "fencing_token": fencing_token,
            "repository_id": repository_id,
            "target_ref": target_ref,
            "expected_old_sha": expected_old_sha.lower(),
            "new_sha": new_sha.lower(),
            "resource_fencing_tokens": dict(sorted(resources.items())),
        }
        request_hash = _hash(request)
        self._begin()
        try:
            existing = self._conn.execute(
                "SELECT * FROM git_publications WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                if existing["request_hash"] != request_hash:
                    raise TaskError(
                        "Publication idempotency key was reused with a different request",
                        code="publication_idempotency_conflict",
                    )
                self._conn.commit()
                return json.loads(existing["result_json"])

            row = self._owned(task_id, agent_id, fencing_token, time.time())
            if row["status"] != "running":
                raise TaskError("Only a running task can publish", code="invalid_task_transition")

            for resource_key, resource_token in resources.items():
                lease = self._conn.execute(
                    "SELECT l.agent_id, l.expires_at, c.fencing_token "
                    "FROM leases AS l JOIN lease_counters AS c USING (resource_key) WHERE l.resource_key = ?",
                    (resource_key,),
                ).fetchone()
                if (
                    lease is None
                    or lease["agent_id"] != agent_id
                    or float(lease["expires_at"]) <= time.time()
                    or int(lease["fencing_token"]) != resource_token
                ):
                    raise TaskError(
                        f"Resource lease is missing, expired, or fenced: {resource_key}",
                        code="resource_lease_fenced",
                    )

            # This callback must use a provider-side expected-old-SHA/CAS
            # primitive. A read followed by an unconditional ref update is unsafe.
            provider_result = publish_ref(
                repository_id,
                target_ref,
                expected_old_sha.lower(),
                new_sha.lower(),
                idempotency_key,
            )
            result = {
                "status": "published",
                "task_id": task_id,
                "agent_id": agent_id,
                "fencing_token": fencing_token,
                "repository_id": repository_id,
                "target_ref": target_ref,
                "expected_old_sha": expected_old_sha.lower(),
                "new_sha": new_sha.lower(),
                "provider_result": provider_result,
            }
            result_json = _json(result)
            self._conn.execute(
                """INSERT INTO git_publications
                   (idempotency_key, request_hash, task_id, agent_id, fencing_token,
                    result_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (idempotency_key, request_hash, task_id, agent_id, fencing_token,
                 result_json, time.time()),
            )
            self._event(
                task_id, agent_id, "task.git_published", fencing_token,
                {"repository_id": repository_id, "target_ref": target_ref,
                 "expected_old_sha": expected_old_sha.lower(), "new_sha": new_sha.lower()},
            )
            self._conn.commit()
            return result
        except BaseException:
            self._conn.rollback()
            raise

    def events(self, task_id: str):
        self._row(task_id)
        rows = self._conn.execute(
            "SELECT * FROM agent_task_events WHERE task_id = ? ORDER BY created_at, event_id",
            (task_id,),
        ).fetchall()
        return [{
            "event_id": row["event_id"], "task_id": row["task_id"],
            "agent_id": row["agent_id"], "action": row["action"],
            "fencing_token": row["fencing_token"], "payload": json.loads(row["payload_json"]),
            "created_at": row["created_at"],
        } for row in rows]
