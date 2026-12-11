# Manual AI project briefs

Attach the brief for the tool you are using. Give it access to the named files or supply the relevant excerpts for sessions that cannot open repository links. Use the canonical engineering instructions at the start of every brief. [ChatGPT context](chatgpt/PROJECT_CONTEXT.md) · [DeepSeek rules](deepseek/PROJECT_RULES.md) · [Gemini](../GEMINI.md) · [Handoff board](../engineering/agent_edits/HANDOFF.md) · [Repository instructions](../AGENTS.md) · [Physical-model contract](../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md) · [Preflight skill](../.agents/skills/etabs-opensees-read-first/SKILL.md)

## Task and handoff format

Use the repository’s ROLE, TASK, FORMAT and CONSTRAINTS sequence. Pin the repository, base commit, canonical owner, affected readers and permitted files. Keep source references and hashes with the task when they are available. [RTFC guidance](../docs/rtfc/README.md) · [Copyable task template](deepseek/TASK_TEMPLATE.md)

Return the findings, changed paths and reasons, source references, exact test commands and observed outcomes. Use `NOT_RUN` with a reason when you could not run a test and `NOT_VERIFIED` for engineering gates with insufficient evidence. Name the next executable check for each remaining blocker. [Engineering gates](../engineering/rules/ENGINEERING_GATES.md)

## Output locations

| Output | Location |
|---|---|
| Generated analysis artifacts | The selected export case, using the owning stage and its documented run folders |
| Findings from an actual run | `docs/validation/run_findings/`, linked to the stage and run ID |
| Edit attribution and verification | `engineering/agent_edits/`, with the actual editor and observed tests |

Include the managed run path or stage and run ID when an artifact was produced. Keep private source inputs and results in the authorized workspace and exclude their local paths from public edit records. [Output folder standard](../docs/OUTPUT_FOLDER_STANDARD.md) · [Edit attribution](../engineering/rules/AI_ATTRIBUTION.md)
