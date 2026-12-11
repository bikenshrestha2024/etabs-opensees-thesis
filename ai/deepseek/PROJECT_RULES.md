# DeepSeek task context (manually attach)

Attach this context manually when using DeepSeek. Before editing, read the repository instructions, the physical-model contract and the preflight skill. [AGENTS.md](../../AGENTS.md) · [Physical-model contract](../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md) · [Preflight skill](../../.agents/skills/etabs-opensees-read-first/SKILL.md)

Follow the recorded ETABS–OpenSees decisions, locate the existing implementation and preserve validated behavior. Report the exact checks run and apply the engineering gate that corresponds to each result. [Core rules](../../engineering/rules/CORE_RULES.md) · [Engineering gates](../../engineering/rules/ENGINEERING_GATES.md) · [Module boundaries](../../engineering/rules/MODULE_BOUNDARIES.md)

Use the task template with the shared handoff and output locations. For literature-based nonlinear values and NLTHA, follow the dedicated source rules. [DeepSeek task template](TASK_TEMPLATE.md) · [Shared handoff and output locations](../README.md) · [Literature and NLTHA rules](../../engineering/rules/LITERATURE_VALUES_AND_NLTHA.md)

**Multi-agent coordination (all tools):** read `engineering/agent_edits/HANDOFF.md` and the newest rows of `engineering/agent_edits/INDEX.md` before editing, claim your files on the board, record your edit, and run `python tools/build_agent_edit_index.py`. Do not duplicate work another tool has claimed or finished.
