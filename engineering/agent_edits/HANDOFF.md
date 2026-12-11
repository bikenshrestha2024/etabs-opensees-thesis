# Multi-agent handoff board

Claude Code, Codex, ChatGPT, Gemini, GitHub Copilot and DeepSeek all edit this repository. This file is the one place to see what is in progress. It supplements, and does not replace, [AGENTS.md](../../AGENTS.md) and [CORE_RULES.md](../rules/CORE_RULES.md). Whatever the tool, a rule here applies identically.

## Protocol (every tool, every task)

1. **Read first:** AGENTS.md, the physical-model contract, this board, then the newest rows of [INDEX.md](INDEX.md). Run `git fetch` and `git log --oneline -15 origin/main`, and look at open pull requests.
2. **Search before creating:** look for an existing module, test, guide or record (CORE_RULES step 1-2). Extend it; do not add a parallel copy.
3. **Claim:** add one row under *In progress* with tool, branch, files you will touch and the task. If another row already covers a file, stop and either wait or take a different file. Do not edit a claimed file.
4. **Work on one bounded task** on your own branch. Never rewrite another tool's branch or history.
5. **Record:** add one edit record in this folder (JSON or Markdown) with the observed tool and model, or `UNKNOWN`. Never infer the tool from the Git author.
6. **Regenerate and test:** run `python tools/build_agent_edit_index.py`, then the tests for what you touched. Report only tests you ran.
7. **Release:** move your row to *Recently finished* (keep the latest 15) with the commit SHA, and list anything you left undone under *Open items*.
8. **Order of push:** fetch, merge or rebase on the latest main, retest, then push. A rejected push means someone else changed main: read their record before retrying.

## In progress

| Tool | Branch | Files or area claimed | Task | Started (UTC date) |
|---|---|---|---|---|
| Claude Code | claude/dreamy-cerf-urbr4i | LITERATURE/, docs/validation/20261211_BASELINE_FAILED_STEP_LOCALISATION.md | Literature integration and baseline failed-step localisation | 2026-12-11 |

## Recently finished

| Tool | Commit | Task |
|---|---|---|
| Claude Code | 9c2f88a2 | Read-basis wording for six rights-reserved papers |
| Claude Code | e95e8b86 | Paper digests; metadata-only for rights-reserved papers |

## Open items (no owner yet)

- Baseline YX stall near 2.48 s is not yet localised; see the failed-step localisation note above. Native Windows/ETABS checks stay PENDING.
- Wall boundary-zone lengths, FVD temperature/fatigue data, brace grade and full-record runs need user data.

- Restart from a saved state is not available: OpenSees `restore` fails on this model (see `docs/validation/20261211_OPENSEES_DATABASE_RESTART_FEASIBILITY.md`). Do not repeat that test; per-step cost is measured (`docs/validation/20261211_NLTHA_PER_STEP_SOLVER_COST_PROFILE.md`): single-threaded, element state update dominates; per-element-type timing is the next lever.

## Publisher text-and-data-mining notices

Six papers (L018, L021, L023, L176, L177, L178) reserve text and data mining and AI-training rights. Do not copy their text, numbers or summaries into the repository, prompts or code. See `LITERATURE/PAPER_DIGESTS/`.
