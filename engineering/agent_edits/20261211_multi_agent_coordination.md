# Multi-agent coordination board and edit index

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user: Codex, ChatGPT, Gemini and Copilot also edit this repository; one tool's changes must be visible to the others without duplication.
- Searched first: AGENTS.md, CORE_RULES.md, AI_ATTRIBUTION.md, `.github/copilot-instructions.md`, `ai/`, and the 265 Markdown and 396 JSON records already in this folder. Records existed, but no single index, no claim board and no Gemini entry file.
- Added `tools/build_agent_edit_index.py`, `tests/test_agent_coordination.py`, guide `docs/source/tools/build_agent_edit_index.py.md`, `engineering/agent_edits/HANDOFF.md`, `INDEX.csv`, `INDEX.md`, `GEMINI.md`.
- Edited the entry files of every tool (AGENTS.md, CLAUDE.md, copilot-instructions, ai/chatgpt, ai/deepseek, ai/README, CORE_RULES step 9) to point to the board. No engineering rule changed.
- 144 older records name no editor; they stay `UNKNOWN` by the attribution rule.
- Limit: this is a convention plus a test. It cannot force a tool that never reads the repository, and GitHub web edits can bypass it.
