# mapping_audit.py — source documentation

**Python source:** [components/sections/mapping_audit.py](../../../../components/sections/mapping_audit.py)
**Git baseline content SHA:** 49e001effb05935507adbe08b79947a2a6592a01
**Subsystem:** Sections, nonlinear walls, FVD/BRB devices
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the sections implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

### Source binding for active device segments

Saving an FVD or BRB against a `SOLVER:<tag>` records the owning ETABS frame ID, ordered end nodes, assembled section and SHA-256 of the assembled model. The active roster checks the complete binding before using the tag. Review and save the assignment against any regenerated export. For an unsegmented brace, `FRAME:<ETABS ID>` resolves by the stable source ID. [Active roster checks](../nonlinear_time_history/device_recording.py.md#input-contract-and-failure-gate)

## Research and standards
Relevant register IDs: R01 R02 R07 R08 R09 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-13 import review: Excel in-use fallback

`export_excel(folder,path=None)` retains the original path and workbook when Excel holds a Windows file lock. If saving it raises `PermissionError`, the function saves a new timestamped workbook with suffix `_OPEN_WORKBOOK_YYYYMMDD_HHMMSS_microseconds.xlsx` in the same directory and returns that *actual* path. It does not close Excel, delete the old workbook or silently claim that old and new workbooks are identical. If the output directory itself is unwritable, a clear permission error still propagates. Re-check source identity before using the alternate audit workbook in thesis results. Static tests are at `tests/test_import01_audit_and_workflow.py`.

## 2026-11-23 — post-conversion source-ID and on-demand audit fixes

The uploaded V125 workbook contains 2,092 source objects, of which 55 `BEAM / UNASSIGNED` storey-0 records have **empty solver tags**, alongside 14,262 actual assembled solver elements. These source-only objects are not automatically missing beams nor OpenSees solver elements; retain the topology until original ETABS assignments are checked. The additive `assembly_status` in the mapping/Excel sheet explicitly distinguishes `ASSEMBLED_SOLVER_ELEMENT`, `SOURCE_TOPOLOGY_ONLY_NO_SOLVER_ELEMENT` and unverified assembly. A source-only object in an otherwise completed assembly cannot be assigned a nonexistent nonlinear solver mapping. Repetitive frame-release messages are summarized only in the GUI; original full per-ID warnings remain in the untouched export report.

**ID bug fixed:** `export_id_audit` previously calculated `assembled_area` but never read it when generating the Excel/HTML table's solver-tag column. ETABS frame 1 and area 1 may coexist with distinct OpenSees tags. The exporter now selects the correct dimension-specific map for frame or area; existing columns retain their positions and the header accurately says assembled solver element tags. No source ID or real element tag is renumbered.

**Performance:** `MappingGUI.reload()` and `show_load_audit()` no longer automatically generate the large workbook. `Export / open Excel audit` remains an explicit user-requested action, keeping the locked-workbook timestamped fallback. `MappingGUI.populate()` uses indexed solver-tag/property lookup. The inline node picker starts blank, so opening the inspector no longer falsely highlights `NODE:1`. Exact Plotly source IDs and separate solver tags remain available.

Reference: [23 November source-grounded handoff report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/REVIEW_MAIN/01_ETABS_IMPORT/20261123_POSTCONVERSION_ID_MAPPING_WORKFLOW_AUDIT.md). Tests: `tests/test_postconversion_handoff_20261123.py`, `tests/verify_v125.py`, `tests/test_shared_3d_prefix_selector.py`. These checks are not a new native ETABS–OpenSees equivalence or NLTHA run.


## 2026-12-01 — reuse mapping workbook styles

The existing generated mapping-sheet formatter now constructs its header font, fill and body alignment once per sheet rather than once per cell. The width calculation still examines the same first 80 rows, including the same conversion of false/zero values; it slices the existing column tuple rather than copying it to a list. Every cell retains the original number format (six decimal places for floating values, General otherwise) and actual value. Keep all rows, source identities, selection/activation gates, warning evidence, library option, locked-workbook fallback, filters and freeze panes. Empty sheet handling is unchanged. No device properties or solver input is affected.

Actual local isolated benchmark: Linux CPython 3.13.5 / openpyxl 3.1.5, one preconstructed 11,097-data-row, 12-column sheet plus header (133,176 cells). Data row i: `[i,i*.123456789012345,-i*.23456789,i%25*3.8,'N'+str(i),'NODE',None,False,'a'*((i%40)+1),0.,i*.001,i+100000]`; both paths warmed once, five alternating repetitions of styling only. Original median 1.645455141 s; new 1.010862373 s (1.628x). Separate fresh 1,000-row sheet serialization comparison: all five internal xl/ ZIP members exactly equal. Whole ZIP metadata/timestamps not compared; peak memory, complete workbook and native Windows timing not measured. Regression in tests/test_import01_audit_and_workflow.py compares full internal xl/ members and values, including mixed types, blanks, number formats and a long value outside the original 80-row width sample.


## 2026-12-01 — case-local batch solver tag lookup

The candidate assignment function resolves assembled solver IDs through a lazily created dictionary instead of repeatedly scanning all assembled solver rows. It keeps the first matching row for duplicate tags (same original next semantics), original integer parsing, exact source FRAME/AREA namespaces, existing assignment keys and all category, source-only and activation gates. A direct source-only selection does not build the index. The index is fresh per call and does not persist across exports. Valid assembled rows contain integer solver tags and string source keys. A single solver selection may incur extra indexing work; the benchmark targets large batches, not single clicks or full assignment time. No device properties, element tags or model inputs are renumbered or changed by the optimization.

Actual local CPython 3.13.5 Linux benchmark of the original next-expression and equivalent proposed dictionary lookup including index build: 14,262 synthetic ordered solver rows with tags 100001+i, i=0..14261, source keys FRAME:(i+1) for i<1200, otherwise AREA:((i-1200)%892+1). Seed 7821; 1,000 random existing tag selections with replacement plus SOLVER:999999. Three alternating repetitions, fixture outside timing, pre-comparison warm. Median original 810.033751 ms, indexed 0.930187 ms (870.829x), all 1,001 owner results identical including missing tag. Compact JSON SHA-256 6060bb2160b04a14f320bcd7c4a2452ed790e1938f20065ff556f4088d5d4cf5. Duplicate precedence and empty rows also locally checked. Peak memory, GUI, full collect/assignment and native Windows time not measured. Regression covers first match, namespace, generator input, direct source selections and invalid identifiers. All nine legacy public reference-tag exceptions in this module resolved; citation checker unchanged. Current EDB/workbook and engineering acceptance remain NOT_VERIFIED.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L054: Mario Aguaguiña et al., *Loading protocols for qualification testing of BRBs considering global performance requirements*, doi:10.1016/j.engstruct.2019.03.094. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.

## Active device source provenance

The Library parameters sheet includes source-bound FVD values from the selected
export's device overrides, keyed by OpenSees solver tag. Each row shows its
assignment state and citation. The generic library and published benchmark rows
document the required fields and their units.

For an active FVD or BRB assignment, `parameters.source_provenance` can record a review date (`reviewed_on`, YYYY-MM-DD) and one or more `groups`. Each group supplies `source` (master ID with author or a project evidence ID), `setup` (device, specimen or numerical model), `locator` (page/table/test sheet), `use` (how the value was taken, converted or inferred), and `parameters` (the exact keys it supplies). Give every active key one group. Add a top-level `mix_reason` when multiple source setups supply values, including separate specimens or models in the same paper. Cite the calibration in the existing assignment `citation` and explicitly review device weight.

- FVD keys are `K` in kN/m, `Cd` in kN/(m/s)^alpha, and dimensionless `alpha`. Document whether the stiffness is for the device alone or the device and extenders/connections as a series assembly.
- BRB keys are `core_area` in m², `Fy` and `E0` in kN/m², and `b`, `R0`, `cR1`, `cR2`, `a1`–`a4` as ratios. When fatigue is enabled, trace `fatigue.E0`, `fatigue.m`, `fatigue.strain_min`, `fatigue.strain_max` and `fatigue.yielding_length_m`. The fatigue citation and yielding-segment review remain required.
- With `OPENSEES_REQUIRE_SINGLE_SOURCE=1`, the active device must declare one setup covering all its inputs. Outside strict mode, old assignments with a flat citation are classified as `LEGACY_UNCLASSIFIED`.
- Campaign outputs record the source frame, OpenSees element tag, values, units and review trace. The source model's brace category and existing element mapping determine eligible assignments.

See the [component literature review](../../../validation/20261207_COMPONENT_LITERATURE_INTEGRATION.md) for the source and scope of each single-paper reference card.
