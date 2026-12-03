import pytest

from cerbere_cohort.github_publication import GitHubPublicationError, GitHubRefPublisher


EXPECTED = "a" * 40
PROPOSED = "b" * 40
STAGING_REF = "refs/heads/cohort-staging/task-123/attempt-1"


class FakeGitHubPublisher(GitHubRefPublisher):
    def __init__(self, responses):
        super().__init__("test-token")
        self.responses = list(responses)
        self.calls = []

    def _graphql(self, query, variables):
        self.calls.append((query, variables))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _repository_response(current_sha=EXPECTED, *, has_commit=True):
    return {
        "repository": {
            "id": "R_123",
            "ref": {"target": {"oid": current_sha}},
            "staging": {"target": {"oid": PROPOSED}},
            "object": {"oid": PROPOSED} if has_commit else None,
        }
    }


def test_github_publication_uses_before_oid_and_confirms_result(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([
        _repository_response(),
        {"updateRefs": {"clientMutationId": "publish-1"}},
        _repository_response(PROPOSED),
    ])

    result = publisher.publish_ref(
        "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-1", staging_ref=STAGING_REF
    )

    assert result["status"] == "published"
    query, query_variables = publisher.calls[0]
    assert "$stagingRef" in query
    assert query_variables["stagingRef"] == STAGING_REF
    mutation, variables = publisher.calls[1]
    assert "beforeOid: $beforeOid" in mutation
    assert "afterOid: $afterOid" in mutation
    assert "force: false" in mutation
    assert variables["beforeOid"] == EXPECTED
    assert variables["afterOid"] == PROPOSED
    assert variables["refName"] == "refs/heads/feature"
    assert len(publisher.calls) == 3


def test_github_publication_rejects_stale_remote_ref_without_mutation(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([_repository_response("c" * 40)])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-2", staging_ref=STAGING_REF
        )

    assert exc.value.code == "github_ref_conflict"
    assert len(publisher.calls) == 1


def test_github_publication_retry_is_idempotent_when_ref_already_advanced(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([_repository_response(PROPOSED)])

    result = publisher.publish_ref(
        "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-3", staging_ref=STAGING_REF
    )

    assert result["status"] == "already_applied"
    assert len(publisher.calls) == 1


def test_github_publication_requires_commit_object_to_exist(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([_repository_response(has_commit=False)])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-4", staging_ref=STAGING_REF
        )

    assert exc.value.code == "github_commit_not_found"
    assert len(publisher.calls) == 1


def test_github_publication_rejects_repository_outside_allowlist(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/other")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-5", staging_ref=STAGING_REF
        )

    assert exc.value.code == "github_repository_not_allowed"
    assert publisher.calls == []


def test_github_publication_reconciles_timeout_after_success(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([
        _repository_response(),
        GitHubPublicationError("timeout", code="github_unavailable", status_code=502),
        _repository_response(PROPOSED),
    ])

    result = publisher.publish_ref(
        "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-6", staging_ref=STAGING_REF
    )

    assert result["status"] == "published"
    assert len(publisher.calls) == 3


def test_github_publication_rejects_ref_outside_allowlist(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/release/*")
    publisher = FakeGitHubPublisher([])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-7", staging_ref=STAGING_REF
        )

    assert exc.value.code == "github_ref_not_allowed"
    assert publisher.calls == []


def test_github_publication_rejects_staging_ref_outside_reserved_namespace(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    publisher = FakeGitHubPublisher([])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-8",
            staging_ref="refs/heads/feature",
        )

    assert exc.value.code == "invalid_staging_ref"
    assert publisher.calls == []


def test_github_publication_rejects_staging_sha_mismatch(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    response = _repository_response()
    response["repository"]["staging"]["target"]["oid"] = "c" * 40
    publisher = FakeGitHubPublisher([response])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-9",
            staging_ref=STAGING_REF,
        )

    assert exc.value.code == "github_staging_sha_mismatch"
    assert len(publisher.calls) == 1


def test_github_publication_rejects_missing_staging_ref(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/feature")
    response = _repository_response()
    response["repository"]["staging"] = None
    publisher = FakeGitHubPublisher([response])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", "refs/heads/feature", EXPECTED, PROPOSED, "publish-10",
            staging_ref=STAGING_REF,
        )

    assert exc.value.code == "github_staging_ref_not_found"
    assert len(publisher.calls) == 1


def test_github_publication_never_targets_staging_namespace(monkeypatch):
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "owner/repo")
    monkeypatch.setenv("COHORT_GITHUB_ALLOWED_REFS", "refs/heads/*")
    publisher = FakeGitHubPublisher([])

    with pytest.raises(GitHubPublicationError) as exc:
        publisher.publish_ref(
            "owner/repo", STAGING_REF, EXPECTED, PROPOSED, "publish-11",
            staging_ref=STAGING_REF,
        )

    assert exc.value.code == "invalid_publication_ref"
    assert publisher.calls == []
