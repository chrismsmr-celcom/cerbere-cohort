import time

import pytest

from cerbere_cohort.persistence import PersistentWorkspace
from cerbere_cohort.tasks import TaskCoordinator, TaskError


REPOSITORY = "github:owner/repo"
TARGET_REF = "refs/heads/feature"
BASE_SHA = "a" * 40
NEW_SHA = "b" * 40


def _running_task(store, agent_id="agent-a", lease_seconds=30):
    tasks = TaskCoordinator(store._conn)
    task = tasks.create("Publish implementation", {})
    claimed = tasks.claim(task["task_id"], agent_id, lease_seconds=lease_seconds)
    tasks.start(task["task_id"], agent_id, claimed["fencing_token"])
    return tasks, task["task_id"], claimed["fencing_token"]


def _publish_args(task_id, token, agent_id="agent-a", key="publish-1"):
    return {
        "task_id": task_id,
        "agent_id": agent_id,
        "fencing_token": token,
        "repository_id": REPOSITORY,
        "target_ref": TARGET_REF,
        "expected_old_sha": BASE_SHA,
        "new_sha": NEW_SHA,
        "idempotency_key": key,
    }


def test_publication_calls_provider_and_persists_idempotent_result(tmp_path):
    store = PersistentWorkspace(tmp_path / "git-publication.db")
    tasks, task_id, token = _running_task(store)
    calls = []

    def provider(repository_id, target_ref, expected_old_sha, new_sha, idempotency_key):
        calls.append((repository_id, target_ref, expected_old_sha, new_sha, idempotency_key))
        return {"updated": True, "commit": new_sha}

    args = _publish_args(task_id, token)
    first = tasks.publish_with_fencing(**args, publish_ref=provider)
    retry = tasks.publish_with_fencing(**args, publish_ref=provider)

    assert first["status"] == "published"
    assert retry == first
    assert len(calls) == 1
    assert tasks.events(task_id)[-1]["action"] == "task.git_published"
    store.close()


def test_publication_rejects_stale_task_token_before_provider_call(tmp_path):
    store = PersistentWorkspace(tmp_path / "git-publication-stale.db")
    tasks, task_id, token_a = _running_task(store, lease_seconds=1)
    time.sleep(1.05)
    owner_b = tasks.claim(task_id, "agent-b", lease_seconds=30)
    tasks.start(task_id, "agent-b", owner_b["fencing_token"])
    called = False

    def provider(*_args):
        nonlocal called
        called = True
        return {"updated": True}

    with pytest.raises(TaskError) as exc:
        tasks.publish_with_fencing(
            **_publish_args(task_id, token_a), publish_ref=provider
        )

    assert exc.value.code == "task_fenced"
    assert called is False
    store.close()


def test_publication_idempotency_key_cannot_be_reused_for_another_ref(tmp_path):
    store = PersistentWorkspace(tmp_path / "git-publication-key.db")
    tasks, task_id, token = _running_task(store)
    provider = lambda *_args: {"updated": True}
    args = _publish_args(task_id, token)
    tasks.publish_with_fencing(**args, publish_ref=provider)

    changed = {**args, "target_ref": "refs/heads/another-branch"}
    with pytest.raises(TaskError) as exc:
        tasks.publish_with_fencing(**changed, publish_ref=provider)

    assert exc.value.code == "publication_idempotency_conflict"
    store.close()


def test_publication_requires_current_resource_fencing_tokens(tmp_path):
    store = PersistentWorkspace(tmp_path / "git-publication-resource.db")
    tasks, task_id, token = _running_task(store)
    now = time.time()
    store._conn.execute(
        "INSERT INTO leases (resource_key, agent_id, expires_at, acquired_at) VALUES (?, ?, ?, ?)",
        ("src/app.py", "agent-a", now + 30, now),
    )
    store._conn.execute(
        "INSERT INTO lease_counters (resource_key, fencing_token) VALUES (?, ?)",
        ("src/app.py", 2),
    )
    store._conn.commit()
    called = False

    def provider(*_args):
        nonlocal called
        called = True
        return {"updated": True}

    with pytest.raises(TaskError) as exc:
        tasks.publish_with_fencing(
            **_publish_args(task_id, token),
            resource_fencing_tokens={"src/app.py": 1},
            publish_ref=provider,
        )

    assert exc.value.code == "resource_lease_fenced"
    assert called is False
    store.close()


@pytest.mark.parametrize(
    ("target_ref", "expected_sha", "new_sha", "code"),
    [
        ("refs/tags/v1", BASE_SHA, NEW_SHA, "invalid_publication_ref"),
        ("refs/heads/.hidden", BASE_SHA, NEW_SHA, "invalid_publication_ref"),
        (TARGET_REF, "not-a-sha", NEW_SHA, "invalid_commit_sha"),
    ],
)
def test_publication_rejects_invalid_git_targets_before_provider_call(
    tmp_path, target_ref, expected_sha, new_sha, code
):
    store = PersistentWorkspace(tmp_path / f"git-publication-invalid-{code}.db")
    tasks, task_id, token = _running_task(store)
    args = {
        **_publish_args(task_id, token),
        "target_ref": target_ref,
        "expected_old_sha": expected_sha,
        "new_sha": new_sha,
    }
    with pytest.raises(TaskError) as exc:
        tasks.publish_with_fencing(
            **args, publish_ref=lambda *_args: pytest.fail("provider must not be called")
        )
    assert exc.value.code == code
    store.close()
