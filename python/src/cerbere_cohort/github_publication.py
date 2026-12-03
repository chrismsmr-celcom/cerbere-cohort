"""GitHub GraphQL ref publication using compare-and-swap semantics."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any


class GitHubPublicationError(RuntimeError):
    def __init__(self, message: str, *, code: str = "github_publication_error", status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


class GitHubRefPublisher:
    """Update an existing GitHub commit ref with GraphQL's beforeOid CAS.

    The proposed commit object must already exist in the target repository.
    This class never performs an unconditional ref update.
    """

    GRAPHQL_URL = "https://api.github.com/graphql"
    REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

    def __init__(self, token: str, *, timeout: float = 10.0):
        if not token or not token.strip():
            raise ValueError("GitHub token is required")
        if not 1 <= timeout <= 30:
            raise ValueError("GitHub request timeout must be between 1 and 30 seconds")
        self._token = token.strip()
        self._timeout = timeout

    @classmethod
    def from_env(cls) -> "GitHubRefPublisher":
        token = os.getenv("COHORT_GITHUB_TOKEN", "").strip()
        if not token:
            raise GitHubPublicationError(
                "GitHub publication is not configured",
                code="github_publication_not_configured",
                status_code=503,
            )
        try:
            timeout = float(os.getenv("COHORT_GITHUB_TIMEOUT_SECONDS", "10"))
        except ValueError as exc:
            raise GitHubPublicationError(
                "COHORT_GITHUB_TIMEOUT_SECONDS must be numeric",
                code="invalid_github_timeout",
                status_code=503,
            ) from exc
        try:
            return cls(token, timeout=timeout)
        except ValueError as exc:
            raise GitHubPublicationError(
                str(exc), code="invalid_github_configuration", status_code=503
            ) from exc

    @staticmethod
    def allowed_repositories() -> set[str]:
        raw = os.getenv("COHORT_GITHUB_ALLOWED_REPOSITORIES", "")
        return {item.strip().lower() for item in raw.split(",") if item.strip()}

    def publish_ref(
        self,
        repository_id: str,
        target_ref: str,
        expected_old_sha: str,
        new_sha: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        if not self.REPOSITORY_PATTERN.fullmatch(repository_id):
            raise GitHubPublicationError(
                "repository_id must use owner/name format",
                code="invalid_github_repository",
                status_code=422,
            )
        allowed = self.allowed_repositories()
        if not allowed or repository_id.lower() not in allowed:
            raise GitHubPublicationError(
                "Repository is not allowlisted for Cohort Git publication",
                code="github_repository_not_allowed",
                status_code=403,
            )
        if not target_ref.startswith("refs/heads/"):
            raise GitHubPublicationError(
                "Only branch refs can be published",
                code="invalid_publication_ref",
                status_code=422,
            )

        owner, name = repository_id.split("/", 1)
        query = """
        query CohortPublicationTarget($owner: String!, $name: String!, $ref: String!, $newSha: GitObjectID!) {
          repository(owner: $owner, name: $name) {
            id
            ref(qualifiedName: $ref) { id target { oid } }
            object(oid: $newSha) { oid }
          }
        }
        """
        target = self._graphql(query, {
            "owner": owner, "name": name, "ref": target_ref, "newSha": new_sha,
        })
        repository = target.get("repository")
        if not repository:
            raise GitHubPublicationError(
                "GitHub repository was not found or is inaccessible",
                code="github_repository_not_found",
                status_code=404,
            )
        ref = repository.get("ref")
        if not ref:
            raise GitHubPublicationError(
                "Target branch does not exist on GitHub",
                code="github_ref_not_found",
                status_code=404,
            )
        if not repository.get("object"):
            raise GitHubPublicationError(
                "Proposed commit object is not present in the GitHub repository",
                code="github_commit_not_found",
                status_code=422,
            )

        current_sha = ref["target"]["oid"].lower()
        expected = expected_old_sha.lower()
        proposed = new_sha.lower()
        if current_sha == proposed:
            return {
                "provider": "github",
                "status": "already_applied",
                "repository_id": repository_id,
                "target_ref": target_ref,
                "new_sha": proposed,
            }
        if current_sha != expected:
            raise GitHubPublicationError(
                "Remote branch moved since the expected base commit",
                code="github_ref_conflict",
                status_code=409,
            )

        mutation = """
        mutation CohortPublishRef($repositoryId: ID!, $refId: ID!, $beforeOid: GitObjectID!, $afterOid: GitObjectID!, $clientMutationId: String) {
          updateRefs(input: {
            repositoryId: $repositoryId
            refUpdates: [{
              refId: $refId
              beforeOid: $beforeOid
              afterOid: $afterOid
            }]
            clientMutationId: $clientMutationId
          }) {
            refs { name target { oid } }
            clientMutationId
          }
        }
        """
        try:
            result = self._graphql(mutation, {
                "repositoryId": repository["id"],
                "refId": ref["id"],
                "beforeOid": expected,
                "afterOid": proposed,
                "clientMutationId": idempotency_key,
            })
        except GitHubPublicationError as exc:
            # A concurrent update can win after the read. Never retry with a
            # weaker unconditional write; surface the CAS loss as a conflict.
            if exc.status_code in {409, 422} or exc.code == "github_graphql_error":
                raise GitHubPublicationError(
                    "GitHub rejected the compare-and-swap; the branch may have moved",
                    code="github_ref_conflict",
                    status_code=409,
                ) from exc
            raise

        updated = result.get("updateRefs", {}).get("refs") or []
        if not updated or updated[0].get("target", {}).get("oid", "").lower() != proposed:
            raise GitHubPublicationError(
                "GitHub did not confirm the requested ref update",
                code="github_ref_update_unconfirmed",
                status_code=502,
            )
        return {
            "provider": "github",
            "status": "published",
            "repository_id": repository_id,
            "target_ref": target_ref,
            "expected_old_sha": expected,
            "new_sha": proposed,
        }

    def _graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
        request = urllib.request.Request(
            self.GRAPHQL_URL,
            data=body,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github+json",
                "User-Agent": "Cerbere-Cohort-Git-Publication",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Do not include response bodies: they can contain provider details.
            raise GitHubPublicationError(
                f"GitHub API returned HTTP {exc.code}",
                code="github_http_error",
                status_code=409 if exc.code in {409, 422} else 502,
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise GitHubPublicationError(
                "GitHub API request failed or timed out",
                code="github_unavailable",
                status_code=502,
            ) from exc
        errors = payload.get("errors") or []
        if errors:
            messages = " ".join(str(item.get("message", "")) for item in errors).lower()
            code = "github_ref_conflict" if any(
                marker in messages for marker in ("expected", "beforeoid", "reference", "ref update")
            ) else "github_graphql_error"
            raise GitHubPublicationError(
                "GitHub GraphQL rejected the publication request",
                code=code,
                status_code=409 if code == "github_ref_conflict" else 502,
            )
        data = payload.get("data")
        if not isinstance(data, dict):
            raise GitHubPublicationError(
                "GitHub returned an invalid GraphQL response",
                code="github_invalid_response",
                status_code=502,
            )
        return data
