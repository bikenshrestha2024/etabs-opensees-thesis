# ETABS to OpenSeesPy - NBC 105:2025 thesis research

**Current research model, 31 December 2026: Trial 3.** [Sizes and results](docs/validation/20261230_FINAL_SIZES/README.md). The study is `OutriggerBeamsT3` and its models are in `OutriggerBeams/T3/Cases`. The configuration of each layout holds the width and depth of all 750 beams. The beams are 650 × 1,050 mm, 650 × 950 mm in storeys 14 to 24, and 950 × 1,150 mm for 20 beams of storey 12, all 30 of storey 13 and 28 of storey 25, the floors of the braces and dampers. Columns are 1,300 mm square. Walls are 600 mm thick with a steel plate of 55 mm in storeys 1 to 5 and 36 mm above. Coupling beams are 600 × 1,500 mm. Slabs are 140 mm, `ShellDKGQ`. Braces are CHS 406.4 × 20 mm without ribs. Bars are Fe550. Concrete is M45, **cube** strength 45 MPa and **cylinder** strength 36 MPa. Storeys 13 and 25 are 3.80 m high and the other 23 are 4.00 m high. The roof is at 99.60 m. Local connections are idealized and hardware masses are excluded. Retain direct forces and the nominal inverted-V imbalance. Report the extra 2.75 factor on adjacent RC seismic actions only as a sensitivity, per the thesis assumption. This is not a code exemption or design approval.

**Former model.** `Depth650_4000/Cases` had one plate of 36 mm in all storeys and no 650 × 950 mm beams. Its [schedule and results](docs/validation/20261227_DEPTH650_4000/README.md) stay readable with `ScreenWidths.json`, `Depths.json`, Frame/Nominal/DirectPull and EnvelopeLinks.csv. Its 56 shared beam-zone and four column flags belong to it alone. New runs on it are refused.

**Cube or cylinder.** NBC 105, IS 456 and IS 13920 use the cube strength fck. ACI 318, ASCE 7 and 41, PEER and Mander use the cylinder strength f'c. Name the kind beside every strength. Convert only with `cylinder_strength` and `cube_strength` of [concrete_grade.py](components/sections/concrete_grade.py). The [guide](docs/source/components/sections/concrete_grade.py.md#cube-or-cylinder) lists every source and formula.

Choose **Saved results** in the GUI or a Studio to view all 25 floor plans without another analysis. Earlier links below describe prior studies.

**[Why R84 forces and strengths differ](docs/validation/P28_MOVE.md#why-two-reported-strengths-or-forces-differ)** · [Common reinforcement](REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Common_checks.csv) · [Separate flags](REPORTS/STUDIES/R90/Standalone/Plate28/Move/R84/Separate_flags.csv)

**[P28 CHS and transfer floors](docs/validation/P28_MOVE.md)** · [Offline report](REPORTS/STUDIES/R90/Standalone/Plate28/Move). In the GUI or either Studio choose **P28 · Whole building → CHS results, R84 & Revit**. The 35 mm tube retains M1 axial flags. The connector and anchorage options remain research alternatives.

**[Northridge XY and verification of schedule 235303](docs/validation/20261227_NORTHRIDGE_550/README.md)** · All seven linear checks are recorded. M6 startup covers 0.020 s. Full histories and connection acceptance remain open.


**Analysis limits.** Match all model, configuration and load digests. The uniform 900 mm comparison and all previous histories are separate. Check direct actions, brace imbalance and the uncapped amplified comparison separately. Earthquake peaks remain conditional on complete acceptance, including wall mesh and transfer verification.

**P28 member design** · [Read the sizing and confinement checks](docs/validation/P28_DETAIL.md) · [Get the offline tables](REPORTS/STUDIES/R90/Standalone/Plate28/Detail). Open **P28 · Whole building → Sizes & confinement** in the GUI or either Studio. Saved motions exceed the revised beam screen and the combined design remains open.

**P28 ribs and connectors** · [Read the M0–M6 load-path study](docs/validation/P28_JOINT.md) · [Download the dashboard and trial schedules](REPORTS/STUDIES/R90/Standalone/Plate28/Joint). In either Studio or the GUI choose **P28 · Whole building → Ribs & connectors**. The proposed frame reinforcement clears the tested envelopes with very little reserve. Brace and wall connections remain open.

**28 mm plate and 90 × 14 ribs** · [M0–M6 whole-building results](docs/validation/P28_LINEAR.md) · [Downloadable study](REPORTS/STUDIES/R90/Standalone/Plate28). The 70 × 18 comparison keeps axial area unchanged. Partial nonlinear histories and connector sensitivity still flag the system.

**Current model and separate comparison** · [R90 with an existing 28 mm plate](REVIEW_MAIN/09_ENGINEERING_QA/08_WALL_STEEL_PLATES/README.md) · [Revit files with the current sizes](docs/source/components/ui/common_revit.py.md) · [Revit links by plate size](docs/validation/R90_REVIT.md). The 25 mm boundary trial below starts from the unplated reference. Never overlay the two.

**R90 / P25 embedded boundary study** · [Placement, loads and limits](docs/validation/P25_BOUNDARY.md) · [M0–M6 force and coordination results](REPORTS/STUDIES/R90/Standalone/Plate25/Boundary/README.md)

[25 mm plate sensitivity and AISC H6](docs/validation/P25_H6.md) · [Roof and pier studies](REPORTS/STUDIES/R90/Standalone/Plate25/Details/index.html) · [Plate viva](VIVA/12_PLATE_DEFENCE.md)

**P25 · 26 December 2026** · [M0–M6 results](VIVA/PLATED_RESULTS.md) · [Viva preparation](VIVA/README.md) · [Schedules and comparison tables](REPORTS/STUDIES/R90/Standalone/Plate25/README.md) · [Reproduce the plate study](docs/validation/P25.md) · [Revit coordination](docs/validation/R90_REVIT.md)

In the direct workflow, open **Run scripts → Wall → 25 mm plate** for one layout or select **Run M0–M6 + member checks (Py)** under the plate heading. The proposed bars clear the recorded force checks. Separate geometry and design issues remain open.

**R90 | 25 December 2026** · [M5 columns 90 and 110](docs/source/components/nbc105/r90_columns.py.md) · [Open the M0–M6 workflow](docs/source/components/sections/retained_fvd.py.md) · [ESM / MRSM table](REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Linear_M0_M6.csv) · [Cd 5,200 workbook](REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/FVD_R90.xlsx)


Run [Direct OpenSeesPy](tools/Direct_OpenSees.cmd) to preview or run the saved M0–M6 linear study without opening ETABS or Studio. [Command line and case selection](docs/source/components/model/run_all_checks.py.md#direct-linear-workflow)

Run [`01_MAIN_GUI.py`](01_MAIN_GUI.py) from the complete checkout to open the workbench.

- Run [`37_OPENSEES_STUDIO.py`](37_OPENSEES_STUDIO.py) to inspect an assembled ETABS-to-OpenSees case in Studio and open its thesis analysis windows. It also opens native `.ospj` projects. [OpenSees Studio setup and usage](docs/programs/OPENSEES_STUDIO.md)
- Run [`38_STIFFNESS_CONDITIONING.py`](38_STIFFNESS_CONDITIONING.py) to check an assembled model's stiffness matrix for ill-conditioning and find the nodes responsible (diagnostic, not acceptance). [Guide](docs/programs/STIFFNESS_CONDITIONING.md)
- Run [`39_NODAL_TRANSFER.py`](39_NODAL_TRANSFER.py) to check node-to-node and element-to-element force transfer after gravity preload: node balance, diaphragm transfer and the share each element family (wall, coupling beam, column, FVD) carries (diagnostic, not acceptance). [Guide](docs/programs/NODAL_TRANSFER.md)
- Run [`40_STIFFNESS_SENSITIVITY.py`](40_STIFFNESS_SENSITIVITY.py) to see how NBC/IS stiffness modifiers for walls, columns, beams and slabs (or your own coupling-beam and FVD variants) change periods, drifts, storey stiffness and the wall/frame share of base shear (diagnostic, not acceptance). [Guide](docs/programs/STIFFNESS_SENSITIVITY.md)
- Run [`41_STOREY_STIFFNESS.py`](41_STOREY_STIFFNESS.py) to plot storey stiffness against height and flag NBC 105:2025 §5.4.1.2 soft storeys, for the model or for each launcher 40 stiffness variant (diagnostic, not acceptance). [Guide](docs/programs/STOREY_STIFFNESS.md)
- Run [`42_STIFFNESS_CHANGE.py`](42_STIFFNESS_CHANGE.py) to see how much stiffness the building and each FVD or BRB keeps, cycle by cycle, through completed NLTHA runs (diagnostic, not acceptance). [Guide](docs/programs/STIFFNESS_CHANGE.md)
- Run [`43_FVD_LAYOUT_STUDY.py`](43_FVD_LAYOUT_STUDY.py) to compare damper layouts (outrigger storey, which braces, which direction) with one common FVD device set: an elastic screen ranks them by added damping, then inactive override files are written for NLTHA (research screen, not acceptance). [Guide](docs/programs/FVD_LAYOUT_STUDY.md)
- Run [`44_COUPLED_WALL_CHECK.py`](44_COUPLED_WALL_CHECK.py) to check the shear walls with openings and their coupling beams: pier forces per storey, coupling-beam shear and rotation (shell and beam-hinge lintels compared), degree of coupling and the NBC Annex A diagonal trigger (elastic screen, not acceptance). [Guide](docs/programs/COUPLED_WALL_CHECK.md)
- Run [`45_MY_OWN_CHECKS.py`](45_MY_OWN_CHECKS.py) to check the project yourself: where every saved NLTHA run stands, the NBC 105 result table, the wall material, the solver, the braces and the software tests. The same checks are in tab 7 of the workflow window in the main GUI and both Studios. See the [guide](docs/programs/MY_OWN_CHECKS.md).
- Run [`46_MAIN_NLTHA_RUN.py`](46_MAIN_NLTHA_RUN.py), or double-click `46 MAIN NLTHA RUN.cmd`, for the nonlinear runs of the final building M0 to M6 in one form: queue, members and bars, results, and every check with its clause. [Guide](docs/programs/MAIN_NLTHA_RUN.md)
- Open [47 NBC 105 Calculation Book](docs/programs/NBC_CALCULATION_BOOK.md) from Form 46 or double-click `47 NBC CALCULATION BOOK.cmd`. Compare the published nonlinear checks with saved gravity, seismic weight, period, ESM and MRSM calculations for M0–M6.
- Use one set of intervals for every quick nonlinear check of M0 to M6: [peak times and intervals of the eight earthquakes](REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx), XY and YX. Press **Quick check M0–M6** in the damped NLTHA form of the main GUI or either Studio. [Guide](docs/source/components/nonlinear_time_history/peak_window.py.md)
- Find every Excel, Word, PDF and table report in [REPORTS](REPORTS/README.md). On your computer the same folder stands beside the cases M0 to M6. [Guide](docs/source/components/validation/report_folder.py.md)
- Open **Reports & sources** in the main GUI or either Studio for the saved reports, curves and layout comparisons, and for the [clauses and papers](docs/source/components/validation/report_sources.py.md) behind every check.
- Every nonlinear run of M0 to M6 writes its building as one plain OpenSeesPy script, with each node, mesh shell, element, damper and load as a direct command. [Guide](docs/source/components/model/direct_script.py.md)
- For setup, analysis prerequisites and current launchers, use the [workflow start page](00_READ_FIRST_RUN_ORDER.md) and [program index](docs/programs/00_PROGRAM_INDEX.md).
- For saved commands that use older filenames, use [launcher compatibility](launchers/README.md).
- For source files and project conventions, use the [engineering navigation](engineering/README_START_HERE.md), [component index](components/README.md), [organization guide](docs/00_REPOSITORY_ORGANIZATION.md), [thesis knowledge base](KNOWLEDGE_BASE/README.md) and [Excel workbook index](excel/README.md).

For the Storey 3/25 project, use the [thesis workflow and evidence index](docs/00_THESIS_DELIVERY_INDEX.md) to find the completed source transfer, short-run evidence, full-record milestone, comparison outputs and literature. The [thesis acceptance gates](docs/00_THESIS_ACCEPTANCE_GATES.md) track engineering qualification.

Launcher 26 generates isolated ZERO/X/Y/XY probes, checks accelerogram quality and records full-record evidence gates. See the [NLTHA triage guide](docs/programs/21_NLTHA_TRIAGE.md).

## Research source documentation

- [Active component source guides](docs/source/00_SOURCE_GUIDE_INDEX.md)
- [Uniform output-folder standard](docs/OUTPUT_FOLDER_STANDARD.md) and read-only layout audit `tools/audit_output_layout.py`
- [Scientific reference and citation register](docs/00_RESEARCH_REFERENCES.md)
- [Research modeling basis](Research_Components/02_MODELLING_BASIS.md)
- [Contributor / ChatGPT / Codex instructions](AGENTS.md)

This documentation does not certify native solver convergence or project-specific material calibration.

## Stage 01–06 NLTHA implementation (Nov 2026)

The exploratory runner now includes physical wall geometry preflight (stage 01), opt-in source-approved frame reinforcement mapping (02), declared wall opening occupancy checks (03), accepted-step FVD/BRB recorder demand channels (04), chronological full-duration evidence gates (05), and a fail-closed M0–M6 research comparison executable (06). See docs/programs/22_WALL_FAILURE_AUDIT.md through 27_M0_M6_OUTRIGGER_COMPARISON.md. These are engineering validation capabilities **not** a claim that the first-step X wall solver failure is resolved or that all seismic records and variants converged.


[Six-stage NLTHA implementation and validation guide](docs/00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md) covers executed code changes, source inputs and unsolved physical validation tasks.

## Historical version organization

Use the repository archive index to find historical launchers, release records and research notes. The move register records the original Git blobs and the two compatibility facades still consumed from the root. [Repository archive index](archive/README.md) · [Historical version move register](archive/previous_versions/README.md)

- For the November 15 baseline, see the [integrated audit](REVIEW_MAIN/08_SOFTWARE_SECURITY/20261115_V31_INTEGRATED_REPOSITORY_AUDIT.md), [findings CSV](docs/review/ledger/20261115_V31_INTEGRATED_FINDINGS.csv) and [root layout review](docs/review/20261115_ROOT_LAYOUT_AND_COMPATIBILITY_AUDIT.md).
- For the November 22 baseline, see the [CI findings](REVIEW_MAIN/08_SOFTWARE_SECURITY/20261122_VERIFIED_CI_AUDIT_READOUT.md), [migration and engineering audit](REVIEW_MAIN/08_SOFTWARE_SECURITY/20261122_INTEGRATED_ENGINEERING_AND_MIGRATION_AUDIT.md), [module integration audit](docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [output ownership review](docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md).
- For preserved material, see the [archived launchers](archive/launchers/README.md), [historical research notes](archive/previous_versions/HISTORICAL_NOTES/README.md), [V167 handoff](START_HERE_V167.md), [November 12 delivery workboard](docs/review/20261112_THESIS_DELIVERY_WORKBOARD.md) and [publication decisions](docs/review/EXCEL_AND_LAUNCHER_PUBLICATION_DECISIONS.md).


The [expanded visual material workbench](docs/programs/06_MATERIAL_DEVICE_VALIDATION_EXPANDED.md) retains V149 Concrete01/Steel02/FVD/BRB plots and adds Concrete02/ConcreteCM/SteelMPF/E-SFI panels plus full research catalog and calibration tools.

## Evidence-based nonlinear model readiness

The main ETABS workflow **OpenSees nonlinear readiness / calibration status** button opens the [model-bound readiness dashboard](docs/programs/02_NONLINEAR_READINESS_EVIDENCE_DASHBOARD.md) instead of a static nine-item warning. Evidence presence, reviewer sign-off and numerical validation are different categories; no automatic analysis approval is granted.

Step-by-step for the "uncompleted readiness TEMPLATE" dialog: [NLTHA readiness workflow](docs/NLTHA_READINESS_WORKFLOW.md).

NBC 105:2025 clause modules, matrices and project declarations: [clause register](docs/nbc105/README.md), [project declarations](docs/nbc105/PROJECT_DECLARATIONS.md), [wall grouping (Aw) method](docs/nbc105/WALL_GROUPING_AW_METHOD.md).


**2026-11 research update:** [Verified NBC 105:2025 NLTHA clauses, OpenSees implementation and recent research evidence](docs/00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md). The new optional strict metadata precheck does not approve real model behavior or a completed earthquake analysis.


Launcher 20 screens paired records, computes separate X/Y spectral candidate factors and selects the smaller when valid. See the [NBC 105:2025 pair-spectrum audit guide](docs/programs/32_NBC105_PAIR_SPECTRUM_AUDIT.md).


**Bidirectional earthquake setup:** [NBC 105:2025 XY/YX, vertical-action scope and exact OpenSees acceleration scaling](docs/programs/33_NBC105_XY_YX_VERTICAL_AND_SCALE_GUIDE.md). Horizontal XY/YX inputs remain 3D structural NLTHA; §4.3 vertical triggers require separate documented review.


**Matched SeismoMatch waveform import:** already matched Acc(g) records use `scale=1.0` in OpenSees, with Path unit conversion `9.81`. The source-header and source-hash audit prevents a second spectrum multiplier. This is NOT independent confirmation of original SeismoMatch component scale factors: see [input provenance guide](docs/source/components/nonlinear_time_history/seismomatch_audit.py.md).


[2026-11-04 SeismoMatch numeric source double-verification](docs/00_SEISMOMATCH_MATCHED_RECORDS_AUDIT_20261104.md): six original Library matched X records checked against thesis PGAs, one unresolved Gorkha mismatch, scale1.0 import and missing original component scaling logs documented.


## All eight SeismoMatch earthquake pairs verified at input-file level

The latest [16-component, eight-pair SeismoMatch record audit](docs/ground_motions/seismomatch_20261104/README.md) supersedes the preliminary six-X-component document. It includes matched sample intervals, PGAs, source SHA256 fingerprints, conditional 5%-damped response-spectrum discrepancy statistics, source processing anomalies, and NBC 105:2025 clause checks. See the [16-file register](docs/ground_motions/seismomatch_20261104/matched_component_register.csv) and [offline reproducible source verifier](tools/verify_matched_waveforms.py).

The repository includes the 16 matched exports in `Input_Records_V141/`. Keep the original PEER/KATNP inputs and SeismoMatch sessions in private storage. The original component scaling-factor logs remain unavailable. Import matched `Acc(g)` files with `scale=1.0` and a Path unit conversion factor of `9.81`. [Tracked waveform verification](Input_Records_V141/README.md)


[Complete eight-pair SeismoMatch source verification runbook](docs/ground_motions/seismomatch_20261104/RUNBOOK.md) now covers both original PEER AT2 and matched SeismoMatch source fingerprints, safe parsing, explicit pair synchronization, output schema, OpenSees scaling and NBC 105 evidence gates.


### Two NBC105:2025 target spectra (RC shear-wall dual system)

Launcher 19 generates separate Soil C and D spectra from Eq. 4.1(2) and the RC dual-system Table 5-2 (R_mu=3.5, Omega_u=1.4, Omega_s=1.2). Review each soil case with its actual site category, Z/I and matched record set. The implementation refuses unreviewed extrapolation beyond 6 s. See the [Soil C and D target guide](docs/programs/34_NBC105_RC_DUAL_SOIL_C_D_TARGETS.md).


## Soil C primary full NLTHA research workflow (2026-11-04)

**Start with the [NBC 105:2025 Soil C source and analysis runbook](docs/programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md)**. All eight actual matched A/B earthquake pairs in Soil C are tracked by original uploaded SHA256 in [source register](docs/ground_motions/seismomatch_20261104/matched_component_register.csv); matches are **already spectral-matched Acc(g)**. Extra OpenSees spectrum scale is **1.0**, acceleration unit Path factor **9.81** for kN-m-s. Run **both simultaneous XY and YX orientations** per pair, with full 3D model and a separate gravity/preload state. Six near-field and two far-field classifications follow study grouping and still need seismological source-distance evidence.

Use [launcher 29 for Soil C preflight](29_SOIL_C_NLTHA_PREFLIGHT.py) to audit all 16 source hashes and modal input limits. Use [launcher 30 to generate the run matrix](30_SOIL_C_NLTHA_RUN_MATRIX.py) of 112 planned configurations (M0–M6 × ULS/SLS × eight earthquakes) and 224 intended XY/YX analyses. The [matrix instructions](docs/programs/36_SOIL_C_M0_M6_RUN_MATRIX.md) and [acceleration recorder documentation](docs/source/components/nonlinear_time_history/ground_acceleration.py.md) describe the code and output schemas.

**Open reviews** include Gorkha's SeismoMatch processing history, Loma Prieta's one-sample endpoint effect on full-record response, the 0.05–6 s matching interval versus the verified modal `sqrt(R_mu)*T1`, original SeismoMatch factors (0.33–3.0 and the lower-of-two pair rule), site Vs30 and nonlinear core, opening, reinforcement and device validation. The archived X-only first-step wall failure remains a separate native check. The reviewed Gorkha and Loma Prieta source decisions apply to the short diagnostic. [Ground-motion source review](docs/validation/20261207_STOREY3_NLTHA_SHORT_EARTHQUAKES.md#gorkha-and-loma-prieta-source-review)


**NLTHA JSON evidence schema (reference document, not launcher 37):** [All Soil C motion, OpenSees recorder, source review and M0–M6 aggregation JSON fields](docs/programs/37_SOIL_C_NLTHA_JSON_SCHEMA.md). This documents actual units, code clauses, reviewer/source-hash evidence and the difference between source preflight, numerical screen and design acceptance.


### RTFC AI engineering workflow

For new Codex, ChatGPT and GitHub coding tasks, use the [numbered RTFC (ROLE–TASK–FORMAT–CONSTRAINTS) prompt library](docs/rtfc/README.md). The [engineering change issue form](.github/ISSUE_TEMPLATE/engineering_rtfc.yml), [pull request checklist](.github/pull_request_template.md) and [AGENTS.md](AGENTS.md) keep engineering assumptions, source data, NBC clauses, tests and deliverables consistent. The templates organize review but never certify a nonlinear analysis.


## Engineering review and safe work-order navigation (2026-11)

Start with the [thesis engineering evidence and workflow review](docs/review/03_THESIS_REVIEW_2026_11_04.md) for the distinction between modal coverage, numerical screening and validated nonlinear response.

For the asymmetric high-rise RCC-core/damped-outrigger thesis, use [the active-source engineering review](docs/review/00_ACTIVE_CODE_ENGINEERING_REVIEW.md) and [canonical 00–09 verification order](docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md) rather than treating launcher display numbers as mandatory analysis dependencies. A [static source compilation and inventory utility](tools/audit_active_repository.py) inventories active code, symbol lines, SHA, syntax status, missing source guides and numbered alias collisions. It **does not** claim native solver convergence or a line-by-line semantic review of all archived files.


### P0 RCC core wall / nonlinear material source review

The [first-step wall orientation, opening geometry and material qualification review](docs/review/01_WALL_GEOMETRY_MATERIALS_FIRST_STEP.md) now tests E-SFI bottom-edge width versus vertical edge height in both assembled geometry and the model preflight. Production-labelled `THESIS_NLTHA` is explicitly **blocked** while the existing PEER-web/M30 research templates remain the active concrete/FSAM/Fe500 constitutive implementation, or while the user has no verified wall opening schedule. This protects against treating assumed materials and passing source geometry as calibrated project physics. The earlier X-only first-step wall failure remains unresolved; diagnostic probes and numerical experiments are still available.


### Software-error remediation

See [the current fix-and-open-issues register](docs/review/02_SOFTWARE_ERROR_REMEDIATION.md). Both active NLTHA response-history paths now reject nonfinite accepted recorder values before writing outputs, and time-step comparisons require matching source hashes and true finer accepted steps. Project-specific E-SFI wall instability and experimental reinforcement/material calibration remain P0 open issues, not CI-passing software bugs.



## 2026-11 ETABS EQX/EQY P-Delta case verification

The user's native ETABS v23 screenshot shows **EQX+ P Delta Initial** as Nonlinear Static, zero-initial-state, P-Delta, with 1.2 × (Self Weight, Floor Finish, Partition, Wall), 0.5 × Live and +1.5 × EQX. Its **EQX+ P-Delta** dependent Linear Static case uses the preceding nonlinear case's stiffness, **excludes its loads**, and applies EQX × 1.0. Native Y definitions, negative initial branches and response steps require separate extraction.

Start with [the detailed source-bound verification runbook](docs/review/ETABS_EQX_EQY_PDELTA_NATIVE_VALIDATION_RUNBOOK_20261109.md). The new read-only Spyder tool [`tools/ETABS_EQX_EQY_PDELTA_EXPORT.py`](tools/ETABS_EQX_EQY_PDELTA_EXPORT.py) captures saved native case names, all available base-reaction steps and story tables without running analysis or changing the EDB. An upload-ready ZIP contains source hashes and missing-table status. The [four-case input template](examples/EQ_PDelta_4Case_Input_TEMPLATE.json) intentionally leaves unverified results blank. The offline matrix compares signed raw base shear, recovered story shear, roof/master displacements and drift only with compatible source IDs, P-Delta tangent, eccentricity, case definitions and steps.

**Not yet verified:** corrected 32-support gravity reactions, independent full native EQX/EQY results, OpenSees equivalent tangent-state reuse, wall section-cut story shear, matched ULS/SLS stiffness and 5% eccentricity. Existing ESM story shear is an integrated assigned-force *input*, not verified internal section shear. No EQX/EQY results have been fabricated or seismic factors silently changed.

### CHS 457.2 × 19.05 mm and P28

[Linear study and limitations](docs/validation/CHS457.md) · [M0–M6 results](REPORTS/STUDIES/CHS457/) · [Connection checks](docs/validation/CHS457_CONNECTIONS.md) · [Thesis papers](VIVA/13_READING_LIST.md)

## CHS457 detail trials

[Review the common reinforcement and remaining wall, anchor and connection checks](docs/validation/CHS457_DETAIL.md) · [M0–M6 results](REPORTS/STUDIES/CHS457/index.html) · [Thirteen supplied files](LITERATURE/CHS457_DETAIL_EVIDENCE.csv). The GUI and both Studio panels use the CHS457 dashboard. Keep R84 histories separate.

[CHS457 reruns and M60 wall comparison](docs/validation/CHS457_RECHECK.md) · [Paired M0–M6 runs](REPORTS/STUDIES/CHS457/Recheck/Matched.csv) · [Wall checks](REPORTS/STUDIES/CHS457/Recheck/WallCases.csv) · [Anchorage trial](docs/validation/CHS457_SPLIT.md)

[Wall reinforcement from analysis](docs/validation/CHS457_RECHECK.md#wall-reinforcement-from-analysis) · [225 pier schedules](REPORTS/STUDIES/CHS457/Recheck/Horizontal_Piers.csv) · [Reactions](docs/validation/CHS457_REACTIONS.md)

[M45 common rebar by storey · M0–M6](docs/validation/CHS457_BARS.md) · [Beam marks](REPORTS/STUDIES/CHS457/BeamBars/Marks.csv) · [Column types](REPORTS/STUDIES/CHS457/ColumnBars/Types.csv) · [Wall bands](REPORTS/STUDIES/CHS457/WallBars/Bands.csv) · [Coupling diagonals](REPORTS/STUDIES/CHS457/CouplingBars/Schedule.csv)

## Net wall study of Codex (19.05 mm, closed)

[Study](docs/validation/CHS406.md) · [Schedules](REPORTS/STUDIES/CHS406/README.md). It stays as an archive. With 19.05 mm four braces of M1 are over the limit at full length, with 20 mm none. New work uses the current study above.
