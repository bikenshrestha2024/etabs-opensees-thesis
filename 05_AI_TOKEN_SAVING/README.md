# 05 — AI agents, low-token context and edit tracking

Start with the repository's read-first and cross-agent rules. Open the skill or adapter for the tool in use. [AGENTS.md](../AGENTS.md) · [Core rules](../engineering/rules/CORE_RULES.md) · [Tool and skill index](../engineering/topics/AI_AGENTS.md)

Give the agent a bounded prompt with the goal, source file or function, relevant decision, test, expected artifact, missing native evidence and edit limits. Search the current module registry and existing symbols before adding a file. For an exact commit inventory, generate discovery evidence and search only the relevant paths or symbols. [Prompt templates](../docs/rtfc/README.md) · [Canonical module registry](../engineering/registry/CANONICAL_MODULES.csv)

```powershell
python tools/repository_semantic_discovery.py --root . --project "D:/Thesis/PrivateExport"
```

Each invocation creates a new manifested run under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/REPOSITORY_SEMANTIC_DISCOVERY/`. For temporary standalone or CI reports, use `--out` with a fresh directory. The inventory identifies committed paths and symbols to review and records semantic and engineering acceptance separately. [Source discovery guide](../docs/source/tools/repository_semantic_discovery.py.md)

Keep `DISCOVERY_SUMMARY.json` with the six CSVs and `READ_ME_FIRST.md` when sharing a review bundle. Verify the copied files before using their path and symbol lists.

```powershell
python tools/repository_semantic_discovery.py --verify-bundle "$resultsFolder"
```

Record the actual editor, observed model if available, tested revision, inspected scope, remaining checks and next action in `engineering/agent_edits/`. [Attribution rules](../engineering/rules/AI_ATTRIBUTION.md) · [Folder review and findings](../engineering/agent_edits/2026-12-07/05-source-discovery-output.json)
