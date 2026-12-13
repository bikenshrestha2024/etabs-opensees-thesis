# Shared repository handoff

Use this protocol before editing or resuming work in this repository. Read [AGENTS.md](../../AGENTS.md) and its engineering preflight first. GitHub shows live work through issues and pull requests. The [generated edit index](INDEX.md) points to completed work and its verification record.

## Protocol

1. **Refresh.** Fetch `origin` and resolve `origin/main`, or read the current `main` SHA on GitHub. Review the commits since the last handoff and check the latest edits to the files in scope. Review the relevant open and recently merged PRs and the existing implementation, tests, and guides. On a resumed task, compare your branch with current `main` before continuing.
2. **Claim.** Use the existing GitHub issue or draft PR for the task. Record the actual tool and owner, base SHA, branch, exact paths or area, and next action. If the work has no tracker, use a scoped issue before edits or a draft PR once there is a diff, with authorization to publish. Put the tracker link in the PR. Check open issue scopes and PR file lists for the same outcome or overlapping paths. If there is an overlap, join the existing change or agree on distinct scopes and record the dependency before editing.
3. **Work.** Use a branch based on the reviewed SHA. Extend the current implementation and keep the task within the recorded scope. If the scope expands, update the tracker and recheck overlaps. Before publishing or marking a PR ready, refresh `main`, read changes affecting the scope, and rerun affected checks after incorporating them.
4. **Hand off.** Update the same issue or PR with the reviewed base and resulting commit, actual editor/model if observed, changed paths, executed checks, and the next action or blocker. Record edit evidence in [the edit register](README.md) and regenerate its index with `python tools/build_agent_edit_index.py` when an indexed record changes. Release the claim on the shared issue or PR when merged, closed, or handed to another owner. A local branch or chat summary is useful context once linked from the tracker.

For reader sessions, use the current GitHub revision or a supplied, commit-pinned excerpt and state the revision reviewed. Return findings to the tracked task through an authorized writer. See [manual and connector setup](../../ai/README.md).

## In progress

- [Open issues](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues) hold task claims and dependencies.
- [Open pull requests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pulls) show active diffs and reviews. Check draft PRs and the Files changed tab when comparing scope.
- The [Open PR coordination workflow](../../.github/workflows/pr-coordination.yml) publishes an advisory `coordination/open-prs` status on each open PR head. Use the [latest completed workflow summary](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/workflows/pr-coordination.yml) to find shared paths, related PRs, and commits missing from the head. Include open issue claims when checking for duplicate work.

## Recently finished

- [Recent commits on main](https://github.com/bikenshrestha2024/etabs-opensees-thesis/commits/main/) show what has landed.
- [Merged pull requests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pulls?q=is%3Apr+is%3Amerged+sort%3Aupdated-desc) provide scope, reviews, and checks.
- [Edit index](INDEX.md) links the recorded engineering evidence and follow-ups.

## Open items

- For the baseline YX stall and pending native verification, start with the [failed-step localisation note](../../docs/validation/20261211_BASELINE_FAILED_STEP_LOCALISATION.md).
- Before repeating a restart or timing diagnostic, read the [OpenSees database-restart feasibility report](../../docs/validation/20261211_OPENSEES_DATABASE_RESTART_FEASIBILITY.md) and the [solver-cost profile](../../docs/validation/20261211_NLTHA_PER_STEP_SOLVER_COST_PROFILE.md). The profile identifies element-state updates as the main measured cost and records per-element-type timing as the next check.
- The failing wall panels are the 100 lintel-type wall objects above openings (bays W21, W22, W37, W42), see the [ETABS confirmation note](../../docs/validation/20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md). L112 (Naish et al. 2013) was read and its candidate values are tabulated in the same note; none is applied to the model (lintel ln/h = 1.33 is below the tested range; reinforcement type unknown).
- Default-off elastic lintel candidate: `OPENSEES_LINTEL_ELASTIC_FACTOR=0.15` builds the 100 lintel wall objects as elastic shells (see [assembly guide](../../docs/source/components/model/assembly.py.md)). A comparison replay to 3.0 s is running (Claude session); result pending, nothing accepted.
- Wall boundary-zone lengths, FVD temperature and fatigue data, brace grade, and full-record runs remain [open evidence items](../../docs/00_THESIS_ACCEPTANCE_GATES.md).

## Publisher text-and-data-mining notices

Six papers (L018, L021, L023, L176, L177, L178) reserve text and data mining and AI-training rights. Do not copy their text, numbers or summaries into the repository, prompts or code. See [paper digest guidance](../../LITERATURE/PAPER_DIGESTS/README.md).
