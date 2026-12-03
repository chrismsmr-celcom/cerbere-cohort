import pytest
from fastapi import HTTPException

from cerbere_cohort import api
from cerbere_cohort.github_publication import GitHubRefPublisher


def _request():
    return api.GitPublicationRequest(
        repository_id="owner/repo",
        target_ref="refs/heads/feature",
        staging_ref="refs/heads/cohort-staging/task-123/attempt-1",
        expected_old_sha="a" * 40,
        new_sha="b" * 40,
        fencing_token=7,
        resource_fencing_tokens={"src/app.py": 3},
    )


def test_github_publish_endpoint_uses_authenticated_agent_and_fencing(monkeypatch):
    captured = {}

    class Publisher:
        def publish_ref(self, *args, **kwargs):
            captured["provider_args"] = args
            captured["provider_kwargs"] = {"staging_ref": kwargs.get("staging_ref")}
            return {"provider": "github", "status": "published"}

    class Coordinator:
        def publish_with_fencing(self, **kwargs):
            captured.update({key: value for key, value in kwargs.items() if key != "publish_ref"})
            return kwargs["publish_ref"](
                kwargs["repository_id"],
                kwargs["target_ref"],
                kwargs["expected_old_sha"],
                kwargs["new_sha"],
                kwargs["idempotency_key"],
            )

    monkeypatch.setattr(api, "_task_coordinator", lambda: Coordinator())
    monkeypatch.setattr(GitHubRefPublisher, "from_env", classmethod(lambda cls: Publisher()))

    result = api.publish_github_ref(
        "task-123",
        _request(),
        {"principal_type": "agent", "agent_id": "agent-a"},
        "publish-key",
    )

    assert result["status"] == "published"
    assert captured["task_id"] == "task-123"
    assert captured["agent_id"] == "agent-a"
    assert captured["fencing_token"] == 7
    assert captured["resource_fencing_tokens"] == {"src/app.py": 3}
    assert captured["provider_args"] == (
        "owner/repo", "refs/heads/feature", "a" * 40, "b" * 40, "publish-key"
    )
    assert captured["provider_kwargs"]["staging_ref"] == "refs/heads/cohort-staging/task-123/attempt-1"


def test_github_publish_endpoint_rejects_workspace_user(monkeypatch):
    monkeypatch.setattr(
        api,
        "_task_coordinator",
        lambda: pytest.fail("coordinator must not run for a workspace user"),
    )
    with pytest.raises(HTTPException) as exc:
        api.publish_github_ref(
            "task-123",
            _request(),
            {"principal_type": "user", "user_id": "user-1"},
            "publish-key",
        )
    assert exc.value.status_code == 403


def test_github_publish_endpoint_requires_idempotency_key():
    with pytest.raises(HTTPException) as exc:
        api.publish_github_ref(
            "task-123",
            _request(),
            {"principal_type": "agent", "agent_id": "agent-a"},
            None,
        )
    assert exc.value.status_code == 422


def test_github_publish_endpoint_rejects_staging_ref_for_another_task(monkeypatch):
    monkeypatch.setattr(
        GitHubRefPublisher,
        "from_env",
        classmethod(lambda cls: pytest.fail("publisher must not be initialized")),
    )
    body = _request().model_copy(update={
        "staging_ref": "refs/heads/cohort-staging/another-task/attempt-1"
    })
    with pytest.raises(HTTPException) as exc:
        api.publish_github_ref(
            "task-123", body,
            {"principal_type": "agent", "agent_id": "agent-a"},
            "publish-key",
        )
    assert exc.value.status_code == 422
