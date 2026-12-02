"""Real Git worktree regressions for the documented Cohort boundary.

These tests exercise Git's actual merge behavior and Cohort's lease fencing
separately. Cohort does not currently create or merge Git worktrees itself.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from cerbere_cohort import LeaseError, Workspace


pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git CLI is required")


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=check,
        capture_output=True,
        text=True,
    )


def commit(cwd: Path, message: str) -> str:
    git(cwd, "add", "-A")
    git(cwd, "commit", "-m", message)
    return git(cwd, "rev-parse", "HEAD").stdout.strip()


def create_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Cohort E2E")
    git(repo, "config", "user.email", "cohort-e2e@example.invalid")
    (repo / "service.py").write_text('STATUS = "base"\\n', encoding="utf-8")
    (repo / "README.md").write_text("base documentation\\n", encoding="utf-8")
    commit(repo, "initial state")
    return repo


def test_two_agent_worktrees_merge_disjoint_file_changes_without_loss(tmp_path):
    repo = create_repo(tmp_path)
    agent_a = tmp_path / "agent-a"
    agent_b = tmp_path / "agent-b"
    git(repo, "worktree", "add", "-b", "agent-a", str(agent_a), "main")
    git(repo, "worktree", "add", "-b", "agent-b", str(agent_b), "main")

    (agent_a / "service.py").write_text('STATUS = "ready"\\n', encoding="utf-8")
    (agent_b / "README.md").write_text("agent B documentation\\n", encoding="utf-8")
    commit(agent_a, "agent A updates service")
    commit(agent_b, "agent B updates docs")

    git(repo, "merge", "--no-ff", "--no-edit", "agent-a")
    git(repo, "merge", "--no-ff", "--no-edit", "agent-b")

    assert (repo / "service.py").read_text(encoding="utf-8") == 'STATUS = "ready"\\n'
    assert (repo / "README.md").read_text(encoding="utf-8") == "agent B documentation\\n"
    assert git(repo, "status", "--porcelain").stdout == ""


def test_same_line_worktree_changes_produce_explicit_git_conflict(tmp_path):
    repo = create_repo(tmp_path)
    agent_a = tmp_path / "agent-a"
    agent_b = tmp_path / "agent-b"
    git(repo, "worktree", "add", "-b", "agent-a", str(agent_a), "main")
    git(repo, "worktree", "add", "-b", "agent-b", str(agent_b), "main")

    (agent_a / "service.py").write_text('STATUS = "approved"\\n', encoding="utf-8")
    (agent_b / "service.py").write_text('STATUS = "rejected"\\n', encoding="utf-8")
    commit(agent_a, "agent A changes status")
    commit(agent_b, "agent B changes status")

    git(repo, "merge", "--no-ff", "--no-edit", "agent-a")
    winning_head = git(repo, "rev-parse", "HEAD").stdout.strip()
    merge = git(repo, "merge", "--no-ff", "--no-edit", "agent-b", check=False)

    assert merge.returncode != 0
    assert "CONFLICT" in merge.stdout
    assert git(repo, "rev-parse", "HEAD").stdout.strip() == winning_head
    conflicted = (repo / "service.py").read_text(encoding="utf-8")
    assert "<<<<<<<" in conflicted and "=======" in conflicted and ">>>>>>>" in conflicted

    git(repo, "merge", "--abort")
    assert (repo / "service.py").read_text(encoding="utf-8") == 'STATUS = "approved"\\n'
    assert git(repo, "status", "--porcelain").stdout == ""


def test_expired_cohort_lease_cannot_publish_after_takeover(monkeypatch):
    import cerbere_cohort.lease as lease_module

    now = [1_000_000.0]
    monkeypatch.setattr(lease_module.time, "time", lambda: now[0])

    workspace = Workspace(require_leases=True)
    workspace.seed({"deployment/status": "base"})
    first_lease = workspace.acquire_lease("agent-a", "deployment/status", 1)
    stale_branch = workspace.create_branch("agent-a", "agent-a-deployment")
    stale_branch.set("deployment/status", "agent-a-value")

    now[0] += 2
    replacement = workspace.acquire_lease("agent-b", "deployment/status", 30)
    assert replacement.fencing_token > first_lease.fencing_token

    head_before = workspace.head.version_id
    with pytest.raises(LeaseError) as exc:
        workspace.commit("agent-a", stale_branch)

    assert exc.value.code == "lease_fenced"
    assert workspace.head.version_id == head_before
    assert workspace.head.data["deployment/status"] == "base"
    assert any(event.action == "lease.acquire" for event in workspace.get_events())
