# audit_pr_coordination.py

The [Open PR coordination workflow](../../../.github/workflows/pr-coordination.yml) runs this script on PR activity and pushes to `main`. It also refreshes hourly for changes to stacked PR targets and supports manual runs from Actions.

The [PR coordination signal](../../../.github/workflows/pr-coordination-signal.yml) listens for PR activity with an unprivileged token. Its completion starts the audit workflow on `main`, which rebuilds the report from the repository API. The signal has no checkout or artifact handoff. If GitHub delays a fork run for approval or skips a run on a conflicted PR, the next scheduled audit still includes that PR.

- File overlap uses GitHub's changed-file list for each open PR against its own target branch, including draft PRs and both sides of a rename. A shared path is a reason to check scope during review.
- Branch freshness uses GitHub's compare API to count commits on the captured `main` SHA that are missing from the PR head. This applies to stacked PRs too.
- The `coordination/open-prs` commit status describes the findings and links to the workflow runs. The latest completed run's summary lists the PRs, their targets, the missing commit counts, and up to ten paths per overlapping pair. Heads shared by several PRs receive one combined status.
- Findings are advisory and keep the status successful. A missing comparison or a changed-file list that reaches GitHub's 3,000-file limit appears as incomplete. API errors such as permission failures fail the workflow.

The workflow supplies `GITHUB_TOKEN`, `GITHUB_REPOSITORY`, `GITHUB_API_URL`, `GITHUB_SERVER_URL`, and `GITHUB_STEP_SUMMARY`. It checks out trusted `main` and reads PR metadata through GitHub's API. The token needs read access to contents and pull requests, and write access to commit statuses.

Run the network-free [regression tests](../../../tests/test_pr_coordination_audit.py) with `python -m pytest -q tests/test_pr_coordination_audit.py`.
