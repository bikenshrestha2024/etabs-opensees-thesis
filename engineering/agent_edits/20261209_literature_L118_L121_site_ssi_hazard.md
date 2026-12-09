# Edit evidence: L118–L121 site, hazard and SSI literature (2026-12-09)

- Model label: Claude Sonnet 5.5 (observed). Environment: SOFTWARE_ONLY, Linux; no native ETABS/OpenSees run.
- Read-first preflight: AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, the read-first skill and LITERATURE_VALUES_AND_NLTHA.md read before editing. 32 supports + 44 shear-wall mesh points; full gravity 1.0D+1.0L is separate from NBC Table 5-1 seismic weight. Not touched.
- Files changed: components/sections/verified_source_values.py (Task 11 block, `N*m` unit), components/sections/nepal_site_and_ssi_literature.py (new), tests/test_nepal_site_and_ssi_literature_20261209.py (new), LITERATURE/MASTER_LITERATURE_INDEX.csv (L118–L121 appended, no row altered), regenerated registers and code map, docs/source page, docs/review note.
- Source EDB not modified. No model default changed. All values are NOT_PARAMETER_TRANSFER references; no verdict gate beyond SOURCE_CHECKED.
