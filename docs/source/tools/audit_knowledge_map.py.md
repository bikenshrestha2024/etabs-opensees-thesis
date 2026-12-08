# tools/audit_knowledge_map.py — source guide

**What:** offline 5W1H knowledge register checker for `KNOWLEDGE_BASE/01_WORKFLOWS/WORKFLOW_CARDS.csv`.

**When:** after adding a workflow, changing its canonical source or guide, and before merge.

**Why:** keep documentation pointers discoverable and preserve canonical modules, avoiding untested import/file relocations.

**How** Run `python tools/audit_knowledge_map.py` with Python 3.12. The audit checks that the CSV contains cards, required fields, unique IDs and local source and guide files. Malformed or unreadable registers use the same result fields as successful audits. Exit codes are `0` for `PASS_NAVIGATION_ONLY`, `1` for `INVALID`, and `2` for an argument or report destination error.

**Where** Add `--json-out audit/knowledge-map.json` to keep a local copy of the stdout JSON. The shared output writer publishes the file atomically and rejects linked output paths. The CLI protects the register and its referenced source and guide files from being overwritten. [Output contract](../components/inputs/output_contract.py.md) · [Regression tests](../../../tests/test_knowledge_map.py)

**Which:** exact source paths, guides and owner roles from workflow CSV, not arbitrary external paths.

**Who:** software maintainer maintains code/schema; researcher updates workflow descriptions; structural engineer verifies physical statements.

**Limitations:** a valid index does not mean source-code semantic audit, numerical convergence, material calibration, ETABS equivalence or NBC acceptance. Current root-relative paths remain immutable for backwards compatibility.

**Reference:** [knowledge base](../../../KNOWLEDGE_BASE/README.md) and [repository governance](../../../engineering/rules/CORE_RULES.md).
