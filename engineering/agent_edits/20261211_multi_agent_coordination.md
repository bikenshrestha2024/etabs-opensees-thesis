# Multi-agent coordination board and edit index

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user: Codex, ChatGPT, Gemini and Copilot also edit this repository; one tool's changes must be visible to the others without duplication.
- Searched first: AGENTS.md, CORE_RULES.md, AI_ATTRIBUTION.md, `.github/copilot-instructions.md`, `ai/`, and the 265 Markdown and 396 JSON records already in this folder. Records existed, but no single index, no claim board and no Gemini entry file.
- Added `tools/build_agent_edit_index.py`, `tests/test_agent_coordination.py`, guide `docs/source/tools/build_agent_edit_index.py.md`, `engineering/agent_edits/HANDOFF.md`, `INDEX.csv`, `INDEX.md`, `GEMINI.md`.
- Edited the entry files of every tool (AGENTS.md, CLAUDE.md, copilot-instructions, ai/chatgpt, ai/deepseek, ai/README, CORE_RULES step 9) to point to the board. No engineering rule changed.
- 144 older records name no editor; they stay `UNKNOWN` by the attribution rule.
- Limit: this is a convention plus a test. It cannot force a tool that never reads the repository, and GitHub web edits can bypass it.

## Live GitHub handoff follow-up

- Follow-up by OpenAI Codex desktop. Exact model identifier unknown. Based on `4408cf3704f3cca1a3f4585939f262c239272372` after incorporating the updated solver-cost handoff.
- The previous handoff board held a branch-only claim with no open PR and no commits ahead of main at review time. The shared protocol now points to current GitHub issues, PRs and main history. Agent entry files use the same protocol.
- The PR template records the reviewed base, scope, overlap check and next handoff. The existing repository audit runs the coordination tests. Integration covers repository workflow and documentation.

## Automatic open PR coordination

- Follow-up by OpenAI Codex desktop. Exact model identifier unknown. Based on `f4c2dc6ecf6325158d6cff912cbef17e155da420`.
- The [Open PR coordination workflow](../../.github/workflows/pr-coordination.yml) checks every open PR for shared paths and missing commits from `main`. The [source guide](../../docs/source/tools/audit_pr_coordination.py.md) documents status behavior, refresh triggers, and verification.

## PR activity trigger

- Follow-up by OpenAI Codex desktop. Exact model identifier unknown.
- The initial audit passed on a main push. GitHub's default public-repository event policy blocked the PR activity run. The [unprivileged signal](../../.github/workflows/pr-coordination-signal.yml) now triggers the [audit on main](../../.github/workflows/pr-coordination.yml) through its completion event. [GitHub run annotation](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/48804490360)
