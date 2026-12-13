# test_pr_coordination_audit.py

Exercises the [PR coordination audit](../tools/audit_pr_coordination.py.md) using a GitHub API fixture and an in-memory workflow summary. It covers drafts, stacked PRs, either side of a rename, pagination, shared head commits, incomplete API results, and duplicate status prevention.

Run with `python -m pytest -q tests/test_pr_coordination_audit.py`.
