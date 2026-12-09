# AI collaborators and token efficiency
Start with [AGENTS.md](../../AGENTS.md) and the [core rules](../rules/CORE_RULES.md). Use the relevant adapter and skill for the tool in use.

| Tool | Repository instructions |
| --- | --- |
| Codex | [Token-efficient thesis skill](../../.agents/skills/token-efficient-thesis/SKILL.md) |
| Claude Code | [CLAUDE.md](../../CLAUDE.md) and [token-saving skill](../../.claude/skills/token-saving/SKILL.md) |
| GitHub Copilot | [Copilot instructions](../../.github/copilot-instructions.md) and applicable scoped instructions |
| ChatGPT Work | [Manually supplied project context](../../ai/chatgpt/PROJECT_CONTEXT.md) |
| DeepSeek | [Manually supplied project rules](../../ai/deepseek/PROJECT_RULES.md) and [bounded task template](../../ai/deepseek/TASK_TEMPLATE.md) |

Keep prompts focused on the task, canonical source, exact evidence, tests, edit boundary, expected result and next action. Pin source-discovery inventories to a Git revision and record the actual editor and tests for each change. [Manual briefs and shared handoff](../../ai/README.md) · [Folder workflow](../../05_AI_TOKEN_SAVING/README.md) · [Edit attribution](../rules/AI_ATTRIBUTION.md)
Literature-based values and NLTHA runs: [LITERATURE_VALUES_AND_NLTHA](../rules/LITERATURE_VALUES_AND_NLTHA.md); skill copies `.agents/skills/literature-values-nltha/SKILL.md` (Codex) and `.claude/skills/literature-values-nltha/SKILL.md` (Claude Code) must stay identical (a test checks it).
