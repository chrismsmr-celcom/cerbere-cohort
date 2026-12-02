# Git worktree coordination regression

This regression suite adds a real Git layer to Cohort's existing coordination
tests. It uses temporary repositories and independent Git worktrees; no remote
repository, model API, or external agent runtime is required.

## Run

From the repository root:

```bash
python -m pip install -e "./python[dev]"
python -m pytest python/tests/test_git_worktree_e2e.py -q
```

The tests require the Git CLI.

## Scenarios covered

1. **Disjoint file edits:** two worktrees start from the same base commit, edit
   different files, and merge sequentially. Both changes must be present and
   the resulting main worktree must be clean.
2. **Same-line edits:** two worktrees edit the same line differently. The
   second merge must fail with an explicit Git conflict; HEAD must remain at
   the first agent's merge. Aborting the merge must restore the winning file
   content and a clean worktree.
3. **Stale Cohort publisher:** an agent edits a lease-protected workspace key,
   its lease expires, and another agent acquires a higher fencing token. The
   stale agent's Cohort commit must fail with `lease_fenced` and leave HEAD
   unchanged.

## Guarantee boundary

These are deliberately separate checks:

- Git owns file-level merge behavior, including clean merges and textual
  conflicts.
- Cohort owns workspace branch coordination and rejects a stale publisher at
  its validated commit boundary.
- Cohort does **not** currently create Git worktrees, run Git merges, or
  intercept arbitrary filesystem writes and `git push` operations.

Passing this suite is evidence for the tested Git and Cohort primitives. It is
not yet evidence that live Claude Code, Codex, Cursor, or other agents are
automatically fenced when they write to a checkout. That requires a real
agent/client integration which routes publication through Cohort and is
validated separately.
