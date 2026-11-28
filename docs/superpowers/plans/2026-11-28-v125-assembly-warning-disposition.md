# V125 assembly-warning disposition — implementation plan

**Goal:** Turn the eleven warnings printed for the assembled V125 OpenSees model into a verified disposition: each is either resolved with evidence, tied to a checked literature reference, or left open with the exact missing native input. No engineering acceptance is claimed.

**Spec (source of truth):** user request 2026-11-28 ("fix this with all references and latest literatures available") plus the V125 audit workbook `OpenSees_Property_Element_Load_Audit_V125.xlsx` (sheets Scope, Nodes, Solver elements, Elements and mappings, Pattern ledger, Properties) and the ETABS six-lot export already audited (`docs/validation/20261128_ETABS_LOT_CONSISTENCY_AUDIT.md`).

## Verified facts the tasks build on (measured 2026-11-28, do not re-derive differently)

* Assembled ledger: total downward 286,419.758 kN = Floor Finish 18,000 + Live 14,400 + Partition 18,000 + Wall 26,100 + Self Weight 209,919.758. Live 14,400 = 0.3 x ETABS Live 48,000 kN: the as-configured SEISMIC profile, not full gravity.
* ETABS Joint Reactions (THIRD lot), sum FZ: Dead 263,367.314 kN, Live 48,000.000 kN, `1. DL + LL` 311,367.314 kN.
* OpenSees dead (total - live) = 272,019.758 kN; gap to ETABS Dead = 8,652.444 kN.
* Beam end-offset reconstruction from the workbook geometry: 750 beam objects, 1,500 ends, 1,250 ends at a column joint, total offset 721.25 m, weight sum(A x gamma x offset) = 8,652.444 kN (ratio to the gap 1.00000004). Offset = half the square column side divided by max(|dx|,|dy|) of the beam direction.
* 112 BRACE solver elements, 55 UNASSIGNED beams excluded, 3,300 beam segments, one beam section 600x800, one wall 600, slab 150.

## Global Constraints

* Read-first contract applies: 32 physical supports + 44 inert wall-mesh points; full gravity is 1.0D+1.0L, seismic weight is NBC 105:2025 Table 5-1, never conflated; never claim native ETABS/OpenSees acceptance; project g stays 9.81.
* Do not modify `components/model/assembly.py`, any solver path, any source workbook or EDB. New code is read-only diagnostics.
* No absolute paths, raw rows or native files in committed output. Every new Python module has a `docs/source/**.py.md` guide and `[REF ...]` tags on public symbols; module registered in `engineering/registry/CANONICAL_MODULES.csv` and linked from its package README.
* Citations: follow `LITERATURE/CITATION_AND_PDF_POLICY.md`: verified bibliographic data only, paraphrase, at most one short quote per source, no PDF copies, unverified claims marked `pending verification`.

### Task 1: Verified literature note for the eleven warnings

Research with WebSearch/WebFetch and write ONE file, `LITERATURE/Codes_Standards/V125_ASSEMBLY_WARNING_REFERENCES_20261128.md`. For each topic list only references you actually opened (title, authors/body, year, edition, DOI or official URL, what it supports in one paraphrased sentence, any numeric value it gives); mark anything you could not open as `pending verification`.
Topics: (1) effective stiffness factors for beams, columns, walls (cracked and uncracked) and slabs: ACI 318-19 Table 6.6.3.1.1(a), ASCE 41-17 and ASCE 41-23 Table 10-5, LATBSDC and PEER TBI current editions, IS 16700:2023, and whatever NBC 105:2025 (Nepal) states; (2) CSI documentation on frame end offsets, rigid-zone factor and which length self weight and mass use; (3) CSI documentation on wall auto-mesh and joint restraints; (4) braced-frame nonlinear modelling: Uriz and Mahin (PEER 2008/08), Hsiao-Lehman-Roeder, Karamanci and Lignos, AISC 341 current edition, ASCE 41-23 chapter 9, OpenSees Steel02/Steel01/corotTruss/Fatigue documentation; (5) pinned brace end releases and torsion; (6) outrigger/belt-truss and damped-outrigger literature 2022-2026 (Smith and Willford, Dehghani and Tobber and later); (7) overlap of beam and slab self weight and T-beam flange treatment (ACI 318-19 / IS 456 or IS 16700). End with a table: topic | reference | status (verified/pending) | value or conclusion.
Files: Create `LITERATURE/Codes_Standards/V125_ASSEMBLY_WARNING_REFERENCES_20261128.md`. Touch nothing else.

### Task 2: Assembly-ledger reconciliation module, CLI and tests

Create `components/validation/etabs_assembly_ledger_reconciliation.py`, `tools/audit_etabs_assembly_ledger.py`, `tests/test_etabs_assembly_ledger_reconciliation.py`, guides `docs/source/components/validation/etabs_assembly_ledger_reconciliation.py.md`, `docs/source/tools/audit_etabs_assembly_ledger.py.md`, `docs/source/tests/test_etabs_assembly_ledger_reconciliation.py.md`; add a registry row and a `components/validation/README.md` link.
Public functions: `read_audit_tables(path)` (openpyxl read_only, reset_dimensions; sheets Nodes, Solver elements, Elements and mappings, Pattern ledger, Scope, Properties; JSON cell parsing); `beam_end_offset_weight(nodes, solver_elements)` implementing the verified algorithm (object = Solver elements `key`; end nodes = nodes used once in the object's segments; an end sits at a column joint when its rounded (4 dp) coordinates equal a COLUMN element end node; offset = column half side / max(|dx|,|dy|) with half side = sqrt(A)/2; weight = A x gamma x offset); `ledger_vs_etabs(pattern_ledger, etabs_totals)` (OpenSees dead = all patterns except Live; live ratio; dead gap; fraction of the gap explained by the offset weight; finding ids `LEDGER_IS_SEISMIC_PROFILE_NOT_FULL_GRAVITY` when live ratio is 0.3 within 1e-6 and `DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS` when the explained fraction is within 1e-6 of 1); `reconcile(audit_tables, etabs_totals)` returning the report dict with `schema` ETABS_ASSEMBLY_LEDGER_RECONCILIATION_V1, `status` REFERENCE_ONLY_NOT_ENGINEERING_ACCEPTANCE, `engineering_acceptance` NOT_VERIFIED, `native_self_weight_option` NOT_VERIFIED. CLI `--audit-workbook`, `--etabs-workbook` (stream sheet `Joint Reactions`, cases Dead/Live/`1. DL + LL`, blank Step Type, sum FZ), `--output` (never overwrite); report holds file names and SHA-256 only. Tests: tiny fixtures with hand-computable values (one 1.0 m square column pair and a 6 m beam of A=0.48, gamma=25 gives 12 kN of offset weight per end pair of 0.5 m, i.e. 0.48 x 25 x 1.0 = 12.0; a diagonal beam; a beam end at no column; ledger ratio 0.3 and not 0.3; overwrite refusal; small real .xlsx through the CLI), plus a pinned-evidence class that skips when `docs/validation/20261128_V125_ASSEMBLY_LEDGER_RECONCILIATION.json` is absent and otherwise asserts the verified facts above.
Files: the nine paths above plus registry and README edits.

### Task 3: Disposition register and evidence record

After Tasks 1-2 exist, write `docs/validation/20261128_V125_ASSEMBLY_WARNING_DISPOSITION.md`: one row per warning (11) with columns warning | what the evidence shows | reference (from the Task 1 file, verified only) | disposition (RESOLVED_WITH_EVIDENCE / REFERENCE_CHECKED / OPEN_NEEDS_NATIVE_INPUT) | exact missing input, and an engineering/agent_edits record. Use the evidence JSON and the ETABS lot audit for numbers; never state native acceptance.
Files: the register and `engineering/agent_edits/20261128_V125_WARNING_DISPOSITION.md`.
