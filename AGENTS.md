# STOP — MANDATORY READ-FIRST PROJECT CONTRACT (2026-11-22)

> **2026-11-22 SOURCE CONVERSION ACCEPTANCE:** Before claiming ETABS → OpenSees structural equivalence, read [the current converter acceptance audit](REVIEW_MAIN/02_MODEL/20261122_NATIVE_ETABS_OPENSEES_CONVERSION_AUDIT.md) and [source-point identity guide](docs/source/components/model/source_node_identity.py.md). The mesher now fails closed if two distinct ETABS source node tags occupy the same rounded XYZ: a source joint cannot be chosen by arbitrary dict overwriting. This is a source safety correction, **not** proof that the 768.045-kN 32-support joint reaction mismatch is resolved. Keep full 1D+1L gravity separate from NBC Table 5-1 seismic weight.


> **CRITICAL 768 kN REBUILD FOLLOW-UP (2026-11-22):** The *best source-provenance-checked regular gravity run* is the ETABS-elastic conversion with max 768.045 kN and sum absolute 10072.106 kN at 32 real supports, **not** the gross-shell 3041.266 kN model. [Read the verified rebuilt-conversion residual audit](docs/validation/20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md) before gravity conversion, stiffness or reaction edits. A newer uploaded MESH_04 metadata export records **1200 nonzero ETABS rigid-end-zone source assignments** across 750 beams/450 columns; the reviewed `20261121_native_gravity_uls.json` omits `end_offsets_m`, and current shear-flexible+offset combinations remain unqualified. Do not assert that all 1200 pertain to the archived 768-kN solved EDB without matching fingerprints. New `native_end_offset_coverage` reports missing inputs; static audit ≠ numerical correction.


**Before performing ANY edit, source review, refactor, file move, commit, physical-model diagnosis or documentation rewrite**, read **this root file**, [the authoritative physical-model contract](engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md), and [the full preflight skill](.agents/skills/etabs-opensees-read-first/SKILL.md). The detailed skill contains the complete engineering agent prompt and a required acknowledgement template. Do not begin edits if these files were not actually read.

Before editing or resuming work, follow the [shared handoff protocol](engineering/agent_edits/HANDOFF.md) and check the current revision and open work.

**User-confirmed loads.** **Full gravity ETABS/OpenSees comparison = 100% DL + 100% LL (`GRAVITY_1.0D_1.0L`)**. **Seismic weight is a different purpose:** **NBC 105:2025 §5.2 Table 5-1**; currently classified source patterns use dead 1.0, storage LL 0.6 where applicable, other LL 0.3, roof LL 0.0 where applicable. Never apply reduced seismic live fractions to the full gravity benchmark. Source case/EDB/workbook hashes and independent native checks are mandatory for physical equivalence.

**OpenSees analysis mesh.** The archived count of 44 wall mesh points is not required for current M0–M6 analyses. Do not request it at preflight or use it as an acceptance condition. Use the current source geometry and meshing settings to determine the mesh nodes and transfer stations. Keep the 32 physical foundation support tags. Verify continuity from the walls to those supports on the generated mesh. Historical node counts apply only to the original comparison. This rule governs current analyses wherever older preflight text specifies a fixed mesh count.

**Reaction residuals refer to different saved stiffness runs:** 3,041.266 kN maximum on `LEGACY_GROSS_SHELL`; 768.045 kN on a separately rebuilt ETABS-elastic case. Both balance global FZ and **neither** is pointwise accepted. Preserve the two X-direction 12 m shear walls with openings and current model-aligned NBC workbook; do not substitute older X-wall geometry. Agent must announce project preflight before changing source code. Static file links or a checked PR box cannot prove it actually read them.

---

# AGENTS.md — Nonlinear ETABS-to-OpenSeesPy thesis coding contract

## Export-case folder organization (2026-11-14)

Always use the selected ETABS export case as the owning root; preserve `01_ETABS_EXPORT`, `02_GRAVITY`, `03_ESM`, `04_MODAL`, `05_MRSM`, `06_LINEAR_TIME_HISTORY` and `07_NONLINEAR_TIME_HISTORY`. Follow [the canonical folder/migration review](REVIEW_MAIN/08_SOFTWARE_SECURITY/20261114_CANONICAL_STAGE_FOLDER_AND_MIGRATION_AUDIT.md). Do not move source EDB/XLSX or live legacy files to make the directory look tidy: maintain a SHA-verified categorized mirror, audit consumer paths and migrate writer plus every reader atomically only after tests. Never commit real local case folder audits (contain absolute paths/project names) or confidential model evidence. Keep `.processing.json` sidecars out of categorized source mirrors. A folder index is a navigation artifact, not an engineering acceptance gate.

## One folder for reports (user decision, 2026-12-24)

Every Excel, Word, PDF and other report belongs in `REPORTS`: beside the cases M0 to M6 on the computer, and in [REPORTS](REPORTS/README.md) of this repository. Use `components/validation/report_folder.py` for the place of a new report and `tools/publish_reports.py` for the public copy. Do not leave reports only inside a run folder. See the [guide](docs/source/components/validation/report_folder.py.md).

## Before every push

A new module needs a row in the README of its folder, a guide `docs/source/<path>.py.md` and one `[REF …]` tag in the docstring of every public function and class. A new file in REPORTS, README files of a study included, needs its row with the sha256 in `REPORTS/INDEX.csv`. Run `python tests/verify_ref_tags.py` and `python -m pytest -q tests/test_component_readme_catalog.py tests/verify_documentation_coverage.py tests/test_report_folder.py tests/test_agent_coordination.py`. All of them take less than a minute.

## One current building — the same for Codex and Claude (user decisions, 2026-12-26 and 2026-12-31)

**Current research model, 31 December 2026: Trial 3.** [Sizes and results](docs/validation/20261230_FINAL_SIZES/README.md). The study is `OutriggerBeamsT3` and its models are in `OutriggerBeams/T3/Cases`. The configuration of each layout holds the width and depth of all 750 beams. The beams are 650 × 1,050 mm, 650 × 950 mm in storeys 14 to 24, and 950 × 1,150 mm for 20 beams of storey 12, all 30 of storey 13 and 28 of storey 25, the floors of the braces and dampers. Columns are 1,300 mm square. Walls are 600 mm thick with a steel plate of 55 mm in storeys 1 to 5 and 36 mm above. Coupling beams are 600 × 1,500 mm. Slabs are 140 mm, `ShellDKGQ`. Braces are CHS 406.4 × 20 mm without ribs. Bars are Fe550. Concrete is M45, **cube** strength 45 MPa and **cylinder** strength 36 MPa. Storeys 13 and 25 are 3.80 m high and the other 23 are 4.00 m high. The roof is at 99.60 m. Local connections are idealized and hardware masses are excluded. Retain direct forces and the nominal inverted-V imbalance. Report the extra 2.75 factor on adjacent RC seismic actions only as a sensitivity, per the thesis assumption. This is not a code exemption or design approval.

**Former model.** `Depth650_4000/Cases` had one plate of 36 mm in all storeys and no 650 × 950 mm beams. Its [schedule and results](docs/validation/20261227_DEPTH650_4000/README.md) stay readable with `ScreenWidths.json`, `Depths.json`, Frame/Nominal/DirectPull and EnvelopeLinks.csv. Its 56 shared beam-zone and four column flags belong to it alone. New runs on it are refused.

**Nonlinear runs of Trial 3.** The queue of short runs has been working since 31 December 2026 on the user's go. Order and results are on the [page of the runs](docs/validation/20261231_FINAL_RUNS/README.md). Seconds, records, scale, bars and setup of all 133 runs are in the [settings tables](docs/validation/20270102_PAIR_BARS/README.md). Claude runs NLTHA. The publisher commits each finished run to main by itself, so fetch before every commit. Keep the solver, adapter, bars and setup files of the run folder unchanged. Pause runs, never stop them.

**Bars.** Sizes are final and the same in M0 to M6. The three bar sets are named earlier, latest (shown as Line bars) and paired. The paired set is the present design. Runs from Kobe on use it, and so do M4 to M6 of Hector Mine XY part 2. M0 to M3 of that interval keep the line bars. The user decided this on 2 January 2027.

**Comparison of M0 to M6.** One function and one table answer this question: [layout_effects.py](components/nonlinear_time_history/layout_effects.py) and the [comparison page](docs/validation/20261231_FINAL_RUNS/QuickResults/Sizes/Layout_Comparison.md). Compare runs only with the same earthquake, direction, seconds and bars. The user asked for the optimum configuration, so the page names the proposed layout and calls it preliminary until all eight earthquakes are finished in all layouts.

| Element | Same assignment at each location across layouts |
|---|---|
| Beams, storeys 1 to 11, and the ordinary ones of 12 and 25 | 650 × 1050 mm |
| Beams, storeys 14 to 24 | 650 × 950 mm |
| Beams at the brace and damper floors | 950 × 1150 mm: 20 in storey 12, all 30 in storey 13, 28 in storey 25 |
| Columns | 1300 mm square |
| Walls and coupling beams | 600 mm, coupling beams modelled as beams |
| Plate in every wall pier | 55 mm in storeys 1 to 5 and 36 mm in storeys 6 to 25, fy 345 MPa, none in the coupling beams |
| Studs and welds of the plate | Storeys 1 to 5: studs 19 × 160 mm at 120 mm on both faces, two 40 mm fillet welds or a full-penetration weld. Above: studs at 150 mm, two 25 mm fillet welds. Not in the analysis model ([checks](docs/source/components/nbc105/brace_end.py.md)) |
| Slab | 140 mm |
| Steel braces | **round tube 406.4 × 20 mm, inverted V, no ribs**, fy 345 MPa |
| Dampers | Cd 5,200 kN(s/m)^0.4, α 0.4, inverted V, no ribs |
| Concrete | M45: cube strength 45 MPa, cylinder strength 36 MPa |

**Cube or cylinder.** NBC 105, IS 456 and IS 13920 use the cube strength fck. ACI 318, ASCE 7 and 41, PEER and Mander use the cylinder strength f'c. Name the kind beside every strength. Convert only with `cylinder_strength` and `cube_strength` of [concrete_grade.py](components/sections/concrete_grade.py). The [guide](docs/source/components/sections/concrete_grade.py.md#cube-or-cylinder) lists every source and formula.

Use 4 kPa live load on levels 1–24, 1.5 kPa on the accessible roof and 1.5 kPa each for partition and finish. Distinguish full D + L, capacity gravity and seismic weight.

**Analysis limits.** Match all model, configuration and load digests. The uniform 900 mm comparison and all previous histories are separate. Check direct actions, brace imbalance and the uncapped amplified comparison separately. Earthquake peaks remain conditional on complete acceptance, including wall mesh and transfer verification.

Before any run or design:

```powershell
python -m components.model.common_sections "<folder with M0 to M6>"
```

A zero exit means consistent sections within the named study. Selective650_4000, U900_4000 and Depth650_4000 are for reference only. Use require_current_study for new runs. See [common sections](components/model/common_sections.py) and its [guide](docs/source/components/model/common_sections.py.md).

**Floors are `ShellDKGQ`, never `ShellMITC4`** (`FLOOR_SHELL` in [shell_actions.py](components/shared/shell_actions.py), [why](docs/source/components/shared/shell_actions.py.md#floor-element)). Until 26 December 2026 the slab took 37% of the load of a cracked beam and 81% of a yielded one, so beam forces from older gravity, ESM, MRSM and earthquake runs are too low. Do not use them for a decision.

**The concrete of a plated wall is only the concrete beside the plate**, 545 mm of 600 mm in storeys 1 to 5 and 564 mm above, in the elastic model, the nonlinear model, the strength checks and both Studios ([rule](docs/source/components/nonlinear_time_history/wall_steel_plates.py.md#concrete-beside-the-plate)). The common code does this since 26 December 2026. Do not take the plate out again with `chs457_net` or `chs406_*`. Load cases, elastic modes and designs from before the change are refused.

**Gravity loads must reach the 32 supports.** `python -m components.gravity.load_path "<case>"` follows self weight, floor finish, partition, wall and live load through slab, beams and braces ([guide](docs/source/components/gravity/load_path.py.md)). It runs with every full check.

**When a size changes,** change it there and measure again every number that belongs to it, in the same step. Example: the share of force that a brace keeps after buckling was 0.60 for the ribbed brace and is 0.54 for the round tube, which needs more bars in the beams above it.

## Environment
Windows; Spyder IDE; Python 3.12; conda-forge only. Keep source modules import-compatible and canonical numbered launchers usable. Resolve current filenames and historical aliases through `components/shared/workflow_registry.py`; use `tools/run_workflow.py` for retired external command names. Preserve engineering evidence-stage identifiers independently of launcher display numbers. No external upload of sensitive ETABS exports or internal model datasets without permission.

## Primary seismic code and exceptional supplementary sources (user design-basis decision, 2026-11-13)

All seismic loads/combinations, seismic mass, ESM, MRSM, linear time history, nonlinear time history and acceptance checks **must be sourced to NBC 105:2025**. Do not silently import IS 16700 analysis rules. An IS limit such as IS 16700 §8.5.8 may be shown as a labelled side reference. It never fails a member and is no reason to change a size (user decision, 2026-12-24). **Two project-adopted IS 16700:2023 values only:** the **COMPULSORY** EQ P-Delta initial cases `1.2 DL+0.5 IL±1.5 EL/WL` from §7.2(d), and the **REQUIRED** conventional RC slab flexural `0.25 Ig` strength / `0.35 Ig` serviceability from Table 5 (not wall or beam/column stiffness). IS may be cited for further checks where NBC is silent, strictly as `SUPPLEMENTARY_NOT_NBC`; the official 2025 BIS amendment still requires reconciliation. Read [the mandatory code-purpose matrix](KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md) before edits to any analysis method or load generator. **NBC 105:2025 §§8.1.1.3 / 9.3.1.3 require P-Delta**, with §8.1.1.2 / §9.3.1.2 requiring §5.2 gravity. Compute static initial EQ EL from NBC seismic coefficient; solve **IS 16700:2023 §7.2(d) signed X±/Y± initial cases** before P-Delta-enabled TH. The P-Delta-disabled zero-initial history is **diagnostic-only and not NBC compliant**. Do not carry held static seismic EL into a full dynamic earthquake without verified no-double-counting/state-transfer evidence. See [mandatory P-Delta review](REVIEW_MAIN/00_MODEL/20261113_NBC_IS_INITIAL_PDELTA_CODE_HIERARCHY.md). IS initial cases never replace NBC §3.6 load combinations, §5.2 seismic mass/gravity or time-history motion/spectrum requirements.

## Physical correctness
Model: nonlinear RCC beams, columns and RC core walls with openings, ordinary steel braces, possible BRBs and fluid viscous dampers, seven M0–M6 outrigger configurations, bidirectional motions and ULS/SLS.
Do not invent project reinforcement, axial load, cylinder strengths, damper parameters, seismic record pairing or material-test figures.
Record adopted kN–m–s model units, stress kN/m² and SI time step; 1 MPa = 1000 kN/m² only once. FVD Cd has fractional-exponent dimensions, not universally kN*s/m.
Distinguish nominal, experiment-reproduced and transferred values. Do not relabel smoke tests as calibration or short trials as completed NLTHA.
Quick NLTHA checks of M0–M6 use only the published intervals for the eight earthquakes, XY and YX, in their run order: [Intervals.json](REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json), `--peak-window`, [rule](engineering/rules/LITERATURE_VALUES_AND_NLTHA.md#5-running-nltha) (user decision, 2026-12-27).

## Edit requirements
Read docs/00_RESEARCH_REFERENCES.md, docs/00_THESIS_ACCEPTANCE_GATES.md and the individual docs/source guide. Cross-check imports and runtime-generated path references before moving files.
Make the smallest reversible physical-code edit. Include a failing deterministic test, then report executed test evidence and known missing native checks. Never claim unseen tests passed.
Write module/function documentation on units, source DOI/paper section, assumptions, side effects, inputs and outputs only where the source actually supports them.
Catch native solver failure at case boundary, keep original traceback/failed time/stage, identify post-failure contaminated data and use a fresh domain for retries.
Keep ETABS source read-only; write analysis to isolated output folders. Never use stale preserved V156 runtime as if it were matching active V170 code.
Ensure GUI remains responsive and native modal analysis is cancellable at process level, not just Python flag.

## Priority
P0 resolve X-only wall step failure; verify core region reinforcement/confinement, wall openings, trace, FVD/BRB qualification, and case statuses.
P1 update source geometry/section/mass mapping, tests for dt, drift/torsion, energy and full-record outputs.
P2 clean package archive, replace silent exceptions, split oversized UI components, preserve historical results as immutable evidence.

## References
Use source IDs R01–R13 in docs/00_RESEARCH_REFERENCES.md and include original DOI/source in documentation. Do not cite a 2026 paper as if it was already calibrated in an older release.

## NBC 105:2025 research implementation contract (2026-11)

Before changing seismic analysis code read docs/00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md and the official NBC 105:2025 document (DUDBC). Main governing clauses are 9.3.1 (nonlinear 3D, gravity, P-Delta, torsion and hysteresis), 9.3.2 (motion pairs, C(T)/Omega_u target, lower of two component factors, 0.33–3, XY/YX swap, integration dt bound) and 9.3.3 (response evaluation), with interstory limits in 5.5.3. Clause 9.3.3.1 erroneously cites 5.6, which is accidental eccentricity. The published 9.3.3 response-aggregation text does not specify EXACTLY seven records: require documented professional code interpretation instead of assuming a rule.

Use components/nonlinear_time_history/nbc105_2025_audit.py and components/response_spectrum/nbc_pair_spectrum_audit.py for shared conditions; do not hard-code different limits in a launcher/GUI. Existing candidate_scale_factor calculates a mean spectral-ordinate scaling estimate; this is a diagnostic, not proof of compliant spectral matching. Never auto-approve an FVD, wall specimen or project rebar from a literature card. Preserve source hashes and native failed states, and run GitHub Actions on every relevant code change.

## Soil C primary NLTHA data invariants (2026-11-04)

The study has exactly 8 matched Soil-C horizontal earthquake pairs: 6 research-classified near-field (Gorkha, Landers, Northridge, Kobe, Kocaeli, Chi-Chi) and 2 far-field (Hector Mine, Loma Prieta), all input `Acc(g)`; do not relabel as Soil D. Read the Stage 35 and Stage 36 guides. The matched record's extra spectral multiplier in OpenSees is 1.0; Path acceleration units conversion 9.81. Use original A/B source hashes to select the event, both XY/YX simultaneous orientations and full history. Do not infer original SeismoMatch scale from PGA ratio, use its session logs to review NBC 9.3.2.2. Enforce Gorkha 322.94s vs original 120s provenance and the one-sample Loma Prieta mismatch; no hidden trimming, zero padding, rematching or unlogged corrections. For eight pairs report NBC §9.3.3 average of complete accepted responses; failed/nonconverged data cannot enter accepted comparison. Current modal `T1/Tn90` verification is required; a selected 20th eigenperiod cannot be assumed to be Tn90. Use only correct project ETABS reinforcement, mass and actual core-wall geometry. Do not label elastic-wall exploratory output as full nonlinear wall verification. When changing UniformExcitation recorder logic, preserve BOTH relative and absolute acceleration fields and unit tests. Every new Python module must have an individual `docs/source/.../*.py.md` guide.


## RTFC task briefing (new AI changes)

Use [docs/rtfc/README.md](docs/rtfc/README.md) for concise **ROLE → TASK → FORMAT → CONSTRAINTS** prompts. Select a numbered prompt for the exact engineering task instead of pasting the entire repository or unrelated project memories. Preserve the hard invariants in this AGENTS file and the tested NBC/Soil C data rules. No RTFC prompt can waive source-validation or native solver checks.

## Active repository engineering review and naming safety

Read the [physical engineering code-review register](docs/review/00_ACTIVE_CODE_ENGINEERING_REVIEW.md) and [canonical work order](docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md) before structural physics or repository organization changes. Follow engineering prerequisites from the work order and use the [program index](docs/programs/00_PROGRAM_INDEX.md) for current display numbers. Run `python tools/audit_active_repository.py --strict-numbering --strict-navigation --fail-on-missing-canonical` before moving modules. Preserve import stability and data provenance. Record actual inspected source lines separately from static AST symbol discovery and base line-by-line review claims on the per-file ledger.

## Mandatory 3D E-SFI wall geometry/physics gate

Review [P0 RCC wall geometry/material source audit](docs/review/01_WALL_GEOMETRY_MATERIALS_FIRST_STEP.md) before changing `assembly.py`, `wall_diagnostics.py`, `wall_topology.py`, `research_building_materials.py` or NLTHA analysis intent. Four-node wall quads must have i→j horizontal fiber width and i→l vertical story height under the current mesh adapter; verify actual mesh, local axes and multiple wall opening positions from ETABS. Experimental PEER/nominal M30 FSAM materials remain diagnostic, not a production representation. Do not bypass the `THESIS_NLTHA` block with an approval boolean; implement and verify project-calibrated wall and frame materials and real source reinforcement first. Source SHA and material/build provenance are essential.

## Shared work list and 3D progress page

`engineering/registry/WORK_BOARD.csv` says who does what. Read it before you start and change the row when a task starts or ends. The button **3D sizes and progress** in the main GUI, Module 37 and both Studios shows this list beside the building, the size and use of every member and the state of all checks and runs. Guide: `docs/source/components/ui/progress_board.py.md`.

## Per-file semantic review ledger (Codex / ChatGPT)

Before claiming a codebase has been reviewed line-by-line, consult [the frozen Git baseline ledger](docs/review/ledger/README.md) and the [CSV review status for each active Python file](docs/review/ledger/REVIEW_LEDGER_BASELINE_20261104.csv). Mark only **actual inspected lines/functions** as reviewed; every other file remains `NOT_REVIEWED`. Automated AST inventories and passing tests do not qualify as semantic inspection. Preserve dated immutable review snapshots across releases; `python tools/validate_review_ledger.py` confirms the baseline Git blob inventory. PR #5 was merged on 2026-11-04 (merge commit 9f72cd54199dbcf3724b095d7f3bc2bbd29a82f9); do not duplicate its full-record comparison fixes. Read docs/review/ledger/CURRENT_HEAD_CHECKPOINT_20261104.md for the latest checkpoint. The baseline CSV is frozen at an older SHA, not a current-head review.

## New destination-repository governance (2026-11-10)
For the independent `etabs-opensees-thesis` repository, also follow [canonical cross-agent rules](engineering/rules/CORE_RULES.md), [engineering validation gates](engineering/rules/ENGINEERING_GATES.md), [module dependency boundaries](engineering/rules/MODULE_BOUNDARIES.md), [scientific provenance](engineering/rules/PROVENANCE.md), and [AI attribution](engineering/rules/AI_ATTRIBUTION.md). These supplement, and do not replace, the existing contract above, the `.agents` Codex skill, or the `.claude` Claude Code skill. Start from [beginner task navigation](engineering/README_START_HERE.md) and [canonical module registry](engineering/registry/CANONICAL_MODULES.csv). Before any new file or commit, search for existing functionality and check open pull requests. The OpenSees-independent solver is a migration goal, not a completed implementation.

## Literature-based values and NLTHA (2026-12-02)
For any nonlinear-model value taken from a paper or standard, and for any NLTHA run, follow [the canonical literature-values rules](engineering/rules/LITERATURE_VALUES_AND_NLTHA.md): values come from `components/sections/verified_source_values.py`, one source per component (`source_purity.py`, `--require-single-source`), conflicts between papers are recorded as `DIFFERS_DOCUMENTED` and never silently resolved, papers are marked read only when actually read, and NLTHA uses only the registered SHA256-matched A/B record pair.

## Common evidence for outrigger comparisons

Start with [our numbers against the papers](docs/validation/20261226_PAPERS_AGAINST_DESIGN/README.md). It says which number to use where the two agents differ. See [the shared M0–M6 evidence](VIVA/14_EVIDENCE.md), [paper IDs and versions](LITERATURE/CHS457_EVIDENCE.csv) and [CHS457 linear study](docs/validation/CHS457.md). R84 nonlinear histories and CHS457 linear results have different section hashes. Match the layout, reinforcement, loads, coordinate system, station and time basis before comparing demands. Keep Annex B and IS shear separate. The full-web average is a literature comparison. Preserve the design indices and connection exceptions.

The [CHS457 bar, brace and connector trial](docs/validation/CHS457_DETAIL.md) reuses the linear actions. Its changes are proposals. Keep them separate from R84 histories. Verify the CHS product, wall basis and expected yield factor before any future use in a history. The nominal A1085 check uses Ry 1.25. A generic 1.10 cannot stand in for a product certificate. The optional end stubs add weight if adopted.

The [paired CHS457 reruns](docs/validation/CHS457_RECHECK.md) compare M45 to a net M60 wall trial with the same P28 geometry. Do not merge the material cards. Three net M3 cuts need verified transfer and the split hook trial fails at 164 ends. Keep connection, pryout, short-pier and history review open. The M60 Studio views carry no analysis settings.

The original Ø20 at 100 mm web is a comparison assumption only. Refer to [the demand-derived pier schedules](REPORTS/STUDIES/CHS457/Recheck/Horizontal_Piers.csv) and [reaction reconciliation](docs/validation/CHS457_REACTIONS.md). These are proposals for the NET60 wall trial. Do not transfer them to a different model hash or count plate and concrete action twice.

Use [CHS457 all-M45 common proposals](docs/validation/CHS457_BARS.md) for the M45 reference. Keep M60 net shell results separate. Six gross ESM flags, local 2 m geometry, coupling width and anchor conflicts and joint and plate transfer checks remain open. Do not promote these schedules into the history domain without revalidation.

## Net wall study of Codex (19.05 mm, closed)

[Study](docs/validation/CHS406.md) · [Schedules](REPORTS/STUDIES/CHS406/README.md). It stays as an archive. With 19.05 mm four braces of M1 are over the limit at full length, with 20 mm none. New work uses the current study above.
