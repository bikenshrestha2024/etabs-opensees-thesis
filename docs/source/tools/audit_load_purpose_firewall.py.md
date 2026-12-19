# tools/audit_load_purpose_firewall.py — source guide

**What:** read-only static audit of the load-purpose firewall. It finds every dictionary literal in tracked Python that defines code factors, compares each with the printed code value, reports duplicate definitions, near-clone files, every literal list of the 32 physical support tags, and which numbered launchers statically reach which factor-defining modules.

**When:** before any edit that touches NBC 105:2025 §5.2 Table 5-1, §3.6 lambda, IS 16700:2023 §7.2(d) or Table 5 values, and before the later duplicate-consolidation tasks.

**Why:** the same factors are retyped in several modules. A wrong copy would silently change seismic weight or the full-gravity benchmark. Values were read against the printed codes; this tool keeps that comparison repeatable.

**How:** Python 3.12 standard library plus `tools/module_import_edges.py`. It parses with `ast` and never imports or runs project code. Truth values come from `engineering/registry/CODE_VALUE_LOCATORS.csv`; the 32 support tags are parsed from the READ-FIRST contract, never retyped. Scope classes: ACTIVE (`components/`, `src/`, `tools/`, root), TEST (fixtures, listed but not judged), MIRROR_OR_ARCHIVE (`Saved_Project_V156/`, `archive/`, `TO_BE_REVIEWED/`, `Research_Components/`, test mirrors).

**Where:** source `tools/audit_load_purpose_firewall.py`; reports by `tools/load_purpose_firewall_report.py`; test `tests/test_audit_load_purpose_firewall.py`; evidence `docs/validation/20261219_LOAD_PURPOSE_FIREWALL_AUDIT/`.

**Which:** Table 5-1 maps, §3.6 lambda maps, IS 16700 §7.2(d) factor sets, slab multiplier entries, and integer literals of 20 or more IDs in 1–76.

**Who:** software maintainer; the thesis author decides each later consolidation.

**Limitations:** a MATCH means the number equals the printed page, not that the model is accepted. Duplicate families are review candidates; they are not delete orders. Launcher reach is static import reachability including conditional and deferred imports, with the workflow registry not expanded and the launcher docstring `Owner:` module followed; it is not proof of runtime use. Detection is by key names containing storage, other, roof, dead, DL, IL; a factor stored under other names is not found, and when one dictionary holds two numbers for the same category the first is used. Nothing here proves ETABS/OpenSees equivalence.

**Run:** `python tools/audit_load_purpose_firewall.py --fail-on-mismatch` or with `--json PATH --report-dir DIR [--nbc-pdf PDF --is-pdf PDF]`.

## 2026-12-19 — first version
Added with the code-value locator registry. First run: 1882 files, 76 factor literals (19 active), 0 active values differing from the printed codes, 16 active independent literals in 7 files besides the canonical owner (first published as 17 in 9 files, which wrongly counted the clause 10 component-importance table; corrected the same day), 2 duplicate families, 1 near-clone pair, 5 support-tag literals all equal to the 32-tag contract.
