# ChatGPT / ChatGPT Work repository context

Attach this context manually when working on `bikenshrestha2024/etabs-opensees-thesis`. Before editing, read the repository instructions, the physical-model contract and the preflight skill. [AGENTS.md](../../AGENTS.md) · [Physical-model contract](../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md) · [Preflight skill](../../.agents/skills/etabs-opensees-read-first/SKILL.md)

Find the active implementation before changing or adding code. Read the relevant source guide, decision and tests. Preserve original EDB and Excel provenance, and report only observed test and native run results. Identify the actual editor when recording changes. [Repository navigation](../../engineering/README_START_HERE.md) · [Core rules](../../engineering/rules/CORE_RULES.md) · [Shared handoff and output locations](../README.md)

For literature-based nonlinear values and NLTHA, use the verified source values module, keep one source per component and record conflicting papers. [Literature and NLTHA rules](../../engineering/rules/LITERATURE_VALUES_AND_NLTHA.md)

**Multi-agent coordination (all tools):** read `engineering/agent_edits/HANDOFF.md` and the newest rows of `engineering/agent_edits/INDEX.md` before editing, claim your files on the board, record your edit, and run `python tools/build_agent_edit_index.py`. Do not duplicate work another tool has claimed or finished.
