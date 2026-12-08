# Stage 38 — Direct NLTHA from the existing OpenSees thesis model (literature-based research baseline)

**Status:** operational source/solver orchestration, NOT an assertion that the user's nonlinear 25-storey building has converged or been experimentally calibrated. **Owner:** `components/nonlinear_time_history/`. **Primary single-file runner:** `tools/run_existing_nltha.py`. **Engineering source-of-truth:** `AGENTS.md`, `engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md`, and NBC105:2025. This is intentionally **not** a new ETABS converter or an independently invented model.

Stage 38 runs the existing 25-storey research model and reports source and solver evidence. The two CLI entry points are `31_DIRECT_EXISTING_NLTHA.py` and `tools/run_existing_nltha.py`. Both call `components/nonlinear_time_history/direct_existing_model.py`. Engineering acceptance depends on the [thesis acceptance gates](../00_THESIS_ACCEPTANCE_GATES.md) and the [physical-model contract](../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md).

## 1. Thesis intent and source identity

**Research question:** time-history assessment of damped/conventional outrigger systems M0–M6 in an asymmetric plan RC high-rise with shell wall openings. Use the user's **already exported** `OpenSees_Complete_Nonlinear_Model.py`, the corresponding `OpenSees_Complete_Model_Data_V118.json`, `OpenSees_Complete_Model_Config_V118.json`, and the *current* repository builder `components/model/assembly.py`. The runner uses `building_exploratory.py::run` which itself calls `build_complete_model(... mode='nonlinear', preload=True, research_profile='LITERATURE_BUILDING_NL_V161')`; it does not create substitute geometry.

**Uploaded local evidence inspected (2026-11-22):** MESH_04 has 11,072 nodes, 3,300 beams, 450 columns, 112 braces, 7,000 floor shell elements, 3,400 wall shell elements. MESH_08/MESH_16 are alternate discretizations; do not switch mesh between variants without recording it as an independent convergence study. Current source configuration has `nonlinear_materials_file=''`, `nonlinear_wall_fsam_tags={}`, `nonlinear_parameters_reviewed=false`. It is therefore capable of *paper-baseline research probes*, **not** justified project-specific nonlinear constitutive acceptance. The published source model also records 76 mapped supports, 32 actual foundations + 44 wall-mesh points. **Do not use 76 as foundation reactions.**

**No confidential file relocation to GitHub:** project EDB, native story/geometry JSON, reinforced design drawings, matched acceleration files, absolute local Windows paths and design workbooks stay on the research workstation. Run output remains in an isolated user-selected folder, not this public repository.

## 2. Authoritative nonlinear sections and academic attribution

| Original source section | Solver section | Literature model | What is assumed versus verified |
| --- | --- | --- | --- |
| `Beam 600*800` | `RC_BEAM_600x800_FIBER` | 3D fiber section with nonlinear concrete and reinforcing-steel uniaxial materials; forceBeamColumn/beam integration | Exact geometry from source. Current bar sizes/count, confinement, steel grade are **illustrative template inputs**, not source reinforcement. |
| `Col 1100*1100` | `RC_COLUMN_1100x1100_FIBER` | Same fiber-section approach, 3D axial–biaxial bending and necessary torsional stiffness | Source size only verified; flexural cyclic, axial ratio, confinement, hinge regularization must be checked |
| `Col 1250*1250` | `RC_COLUMN_1250x1250_FIBER` | Same fiber section approach | Same source/research distinction |
| `350*350*16 SHS` | `SHS_350x350x16_STEEL_FIBER` / connected ordinary brace idealization | Existing source steel section + current brace law | Pin-ended ordinary steel diagonal transfer is provisional; **not** a qualified BRB or calibrated connection |
| `Wall 600` | nonlinear `E_SFI_MVLEM_3D` panel with `FSAM` | Kolozvari et al. (2023), shear-flexure and axial interaction | Source wall 600 mm, source M45 material geometry. FSAM web/boundary rho, ConcreteCM/SteelMPF and local axes are literature-derived **research transfers**, not actual construction schedule |

Source count and source original names are read at run time from local JSON. No hardcoded M0/M4 geometry or artificial replacement section dimensions. `NLTHA_Literature_Section_Basis.json` explicitly inventories every mapped section, source wall material, 3D fibers and uncalibrated assumptions; original source and model SHA256 are written into independent local manifests. **Source ETABS M45 is not automatically the same as the illustrative M35/Fe550 frame fiber card**. Do not silently relabel a paper's concrete-strength parameter or rebar to claim equality.

**Formulation sources (not proof of this building's calibration):**
- **R01:** Kolozvari, Orakcal & Wallace, *Shear–Flexure Interaction Modeling of Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading*, PEER Report 2015/12, specifically the paper's appendix material constants and ConcreteCM, SteelMPF, FSAM cyclic panel formulations. https://peer.berkeley.edu/publications/2015-12 ; https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf
- **R02:** Kolozvari, López & Massone, *Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls*, Engineering Structures 294 (2023) 116700; https://doi.org/10.1016/j.engstruct.2023.116700 ; https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html
- **R03:** Ji, Sun, Wang and Kolozvari (2024), *Seismic behavior and modeling of T-shaped reinforced concrete walls under high axial force ratios*, Earthquake Engineering & Structural Dynamics 53(3), 1085–1106. [Research reference register](../00_RESEARCH_REFERENCES.md) · [DOI record](https://doi.org/10.1002/eqe.4060)
- **R10:** Nepal NBC 105:2025, especially §5.2 and §9.3; https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf
- Reference: https://github.com/nirajkyadav/Framework_for_Seismic_Assessment_of_RC_Buildings (MIT). Its nonlinear RC frame/time-history structure informs run sequencing; its arbitrary fallback time steps, 2020 NBC and low-rise reinforcement details are **not** transplanted.

### Why the papers cannot set every project rebar automatically

PEER specimen bars, axial loads, confinement, cyclic degradation, mesh widths, crack/shear transfer, and steel transition laws were established for particular measured specimens. In this application the original model reports RC member physical dimensions but does **not** provide an approved building-specific bar schedule, wall-boundary confinement and FSAM regions. This stage uses an explicitly labeled **research baseline** so the native software can be diagnosed, with separate later verification against project drawings, ETABS design and wall specimen tests. Calibration of the actual physical building is not asserted. `THESIS_NLTHA` qualification remains blocked until reviewed materials are supplied, even if an exploratory whole-building record completes.

## 3. Required local source files and internal handoffs

All six are **required and SHA-verified** by `source_model_handoff.py::stage_existing_model_sources`: `OpenSees_Complete_Model_Data_V118.json`, `OpenSees_Complete_Model_Config_V118.json`, `OpenSees_Complete_Export_Report_V118.json`, `OpenSees_Load_Conversion_Audit.json`, `OpenSees_Source_Model_Metadata_V118.json`, and **`OpenSees_Element_Connectivity.json`**. Optional original story masters, scenario overrides and element map are transferred without changes.

**Fixed source-disconnect defect:** legacy `building_exploratory.py` copied geometry/config but omitted `OpenSees_Element_Connectivity.json` before the solver attempted primary-32 physical-support selection. The stage now copies it without changing original files. **Fixed reaction audit defect:** record base shear using `build_complete_model`'s **actual returned 32 solver support tags**, validate with the shared `support_case_contract.require_runtime_support_case`; never sum the 76 exported source support rows. `NLTHA_Active_Foundation_Supports.json` records selected case/tags and explicitly marks native wall edge/MPC transfer **NOT_VERIFIED**. These changes DO NOT resolve the historical 768.045 kN per-support ETABS–OpenSees reaction discrepancy.

**Load-purpose firewall:** full gravity **benchmark** `1.0D+1.0L`, NBC 105:2025 Table5-1 **seismic weight** and production nonlinear **P-Delta initial-state combinations** are independent. Source config might have reduced live factors; `AS_CONFIGURED` is NOT interchangeable with a verified full-gravity test, nor proof of required signed EQ initial P-Delta. A native research run must label source gravity assumptions and cannot be upgraded to code-compliant response history from numerical convergence.

## 4. Running NLTHA immediately on the existing exported model

### Transfer the reference model once

ETABS supplies the reference model and authored assignments. The Windows conversion worker reads a private copy of the EDB through the ETABS API and writes the connected OpenSees model and its source audits. Historical FNA output is optional comparison evidence. Use `--include-live` to include the ordinary live-load assignments in the transfer audit. From the repository root in PowerShell, set `$sourceEdb` to the reference EDB and `$exportRoot` to a new private folder.

```powershell
$envPrefix = 'D:\condaenvs\etabs_env312'
conda run --no-capture-output -p $envPrefix python -c "import openseespy.opensees as ops; print(ops.version())"
if ($LASTEXITCODE -ne 0) { throw 'OpenSeesPy import failed' }
conda run --no-capture-output -p $envPrefix python tools/etabs_conversion_worker.py `
  --edb "$sourceEdb" --output "$exportRoot" --include-live --categorize
if ($LASTEXITCODE -ne 0) { throw 'ETABS model transfer failed' }
```

Keep `01_ETABS_EXPORT/00_MANIFEST/IMPORT_COMPLETION.json` and use `$exportRoot` as `--model-folder`. Stage 38 rejects an export marked incomplete and checks any colocated completion receipt against the SHA-256 of the selected assembly report. Keep the geometry, restraint, diaphragm, section and load evidence with the exported inputs. OpenSeesPy performs the connected model build, gravity preload, modal extraction, XY/YX integration and response recording using the reviewed export and ground motions. [Conversion worker guide](../source/tools/etabs_conversion_worker.py.md)

### Run OpenSeesPy on the transferred model

From the current GitHub checkout, use the Windows Conda prefix directly. Start with a short paired trial using the registered Kocaeli components.

```powershell
$envPrefix = 'D:\condaenvs\etabs_env312'
conda run --no-capture-output -p $envPrefix python tools/run_existing_nltha.py `
  --model-folder "D:\Thesis\OpenSees_Exports\CURRENT_MODEL_RUN" `
  --x-path "D:\Thesis\GroundMotions\Matched_RSN1165_KOCAELI_IZT090(1).txt" `
  --y-path "D:\Thesis\GroundMotions\Matched_RSN1165_KOCAELI_IZT180.txt" `
  --output-dir "D:\Thesis\OpenSees_Exports\CURRENT_MODEL_RUN\07_NONLINEAR_TIME_HISTORY\Kocaeli\ULS\SHORT_TRIAL" `
  --event Kocaeli --variant-id UNVERIFIED --limit-state ULS --dt-s 0.005 --trial-duration-s 0.05
```

Substitute the actual local paths and source variant. The script executes the source geometry through the research nonlinear builder, with separate fresh OpenSees model builds for XY and YX. For a full-record case use a fresh solver output directory and omit `--trial-duration-s`. The expected completed status under the PEER research-transfer basis is `EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN`.

For a lightweight read-only input/section audit (does not solve):

```powershell
conda run --no-capture-output -p $envPrefix python tools/run_existing_nltha.py --model-folder "D:\Thesis\OpenSees_Exports\CURRENT_MODEL_RUN" --x-path "D:\Thesis\GroundMotions\Matched_RSN1165_KOCAELI_IZT090(1).txt" --y-path "D:\Thesis\GroundMotions\Matched_RSN1165_KOCAELI_IZT180.txt" --output-dir "D:\Thesis\NLTHA_Check\Kocaeli" --event Kocaeli --variant-id UNVERIFIED --check-only
```

The runner independently checks the finite, ordered XY and YX histories through the requested endpoint before it records `EXPLORATORY_TRUNCATED_TRIAL_ONLY`. Evidence check 8 can show **Paired research trial complete**. Full-duration numerical results and engineering acceptance have separate evidence checks.

### Publish one run and its response package together

For a source-attributed run, point `--output-dir` at the ETABS transfer root and add `--response-package auto`. Stage 38 creates a fresh managed run. Its `02_RESULTS` holds the solver data and package receipt. The archive goes in the sibling `07_EXPORT_ZIP/NLTHA_Response.zip`. Both the explicit source command and `--matrix-config` accept these options. For custom result locations, use `--response-package "$comparisonZip"` with a new `.zip` in an existing directory outside the solver results. The default package lot is `conventional`. Select `--response-lot fvd` or `--response-lot brb` when the source has the corresponding active device overrides. To publish all reviewed Storey 3/25 responses, also pass `--study-role-review "$roleReview"`. That option selects all eligible component recorders and requires the source CO, BT and CT assignments to match the review.

For a new full conventional Kobe ULS run, use the actual `$exportRoot` and `$sourceVariant` from the selected transfer. Run from the repository root with the registered Kobe checkout files. Reuse the same source-bound wall opening or boundary options that were checked in preflight. The command requests the full **40.940 s** in each orientation.

```powershell
conda run --no-capture-output -p $envPrefix python tools/run_existing_nltha.py `
  --model-folder "$exportRoot" --output-dir "$exportRoot" `
  --x-path 'Input_Records_V141/RSN1120_KOBE_TAK000/X.txt' `
  --y-path 'Input_Records_V141/RSN1120_KOBE_TAK000/Y.txt' `
  --event Kobe --variant-id "$sourceVariant" --limit-state ULS --dt-s 0.005 `
  --component-history all --response-package auto
```

Stage 38 checks the selected lot and any reviewed roles before starting OpenSees. It gives Module 33 the actual output directory only after both orientations pass accepted-history verification. The ZIP contains the recorder coverage, building, component and device histories, device demands and normalized curves. Full and short runs keep their existing evidence statuses. `NLTHA_Response_Package.json` in the actual results folder links the ZIP and verified solver status by SHA-256. [Response package and accepted channels](../source/components/nonlinear_time_history/lot_comparison.py.md#export-all-checked-response-tables)

For FVD or BRB lots, use the ETABS frame ID for a single unsegmented brace. Review and save solver-tag selections against the current assembled export to capture their frame, ordered nodes, section and model fingerprint. The package preflight uses the same active roster resolver as the native model builder, so it catches a missing, shadowed or stale replacement before solving. [Device placement checks](../source/components/nonlinear_time_history/device_recording.py.md#input-contract-and-failure-gate)

For the transferred conventional model's generic brace categories, append the following options to the run command. `$roleCandidates` points to the source-bound CSV for the transferred model.

```powershell
--response-package auto --brace-role-candidates "$roleCandidates" --include-wall-base-cut
```

Stage 38 checks the ordered brace IDs and wall-base geometry before solving and selects all eligible component recorders in both orientations. The package labels the 20 outrigger, 36 belt-truss and 56 cap-truss groups as topology candidates. Use `--study-role-review` in place of `--brace-role-candidates` when the reviewed role IDs are available. The wall cut sums signed wall actions about global `(0, 0, base_z_m)` and the building history carries the separate support reactions. [Role and cut definitions](../source/components/nonlinear_time_history/lot_comparison.py.md#export-topology-candidates-and-the-wall-base-cut)

### Publish a completed run from saved results

If the solve already finished, or if export failed before the receipt was written, point Stage 38 to the actual `02_RESULTS` directory. `auto` uses the same managed location after checking the case manifest and matching its model digest to the verified solver status. Supply a fresh `$comparisonZip` path outside the results directory for an older or custom-layout run.

```powershell
python tools/run_existing_nltha.py --package-results "$resultsDir" --response-package auto
```

This command reads the saved status, verifies the accepted histories with Module 33, and writes the same linked receipt. It selects full-record or short-trial scope from the saved status and rejects an active, incomplete or already linked run. The archive and receipt are prepared before publication. If receipt preparation fails, retry with the same destination and saved histories. Use `--response-lot` for an FVD or BRB run. The same role options and `--include-wall-base-cut` apply to saved runs. For the wall cut, the saved histories must cover all six actions at every base panel on every accepted step. A run with representative component recording can still be published at its saved coverage when the complete cut or study histories are unnecessary.

After copying a published package, keep `DIRECT_EXISTING_NLTHA_STATUS.json` and `NLTHA_Response_Package.json` together in the saved results directory. Give the verifier the current ZIP path if it moved.

```powershell
python tools/run_existing_nltha.py --verify-package-results "$resultsDir" --response-package "$comparisonZip"
```

The verifier checks both receipt digests and the archive's model, ground-motion and accepted-history identities against the saved XY/YX endpoints. It reports the saved scope and achieved time in each orientation. The original ZIP path in the receipt is used when `--response-package` is omitted. Verification reads existing files and leaves the run and publication receipt intact.

For a short trial without Kobe, select another registered A/B pair, such as Northridge, and set `--event Northridge --trial-duration-s 0.05 --dt-s 0.005`. The archived configuration and waveform hash preflight can pass even when the native build rejects the saved mass ledger. Reassemble the corresponding source audits in a fresh directory with the current exporter and rerun the same checks. Keep the full gravity benchmark and the seismic preload and mass calculation documented by purpose. Use `Component_Force_Displacement.png` to inspect the accepted response path and its source IDs. Establish RC, brace or BRB yielding from matched material or section evidence. Global base shear versus roof travel alone cannot locate yielding. [Verified non-Kobe building and isolated trials](../validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#short-non-kobe-recorded-motion-windows) · [Device benchmark](29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md#short-cyclic-response-review)

Stage 38 uses `NormDispIncr=1e-6` by default. Append `--strict-tolerance` for `1e-7` at every attempt. Run strict and relaxed comparisons in separate output folders and verify the applied value in `RunConfig.json`. `NormDispIncr` measures the displacement-increment norm. Reserve reviewed production execution for a source-approved model.

For a recovery study, `--recovery-strategy BISECTION_FIRST` subdivides after a rejected Newton step before trying the other algorithms at the subdivision limit. The default `EARLY_ALTERNATIVES` tries alternate algorithms at the original step before subdividing. Use fresh output folders for each strategy and compare the accepted histories through the same record endpoint.

Select the transfer root or its `07_NONLINEAR_TIME_HISTORY` directory as `--output-dir` to create a fresh run under `07_NONLINEAR_TIME_HISTORY/RUNS/<state>/<run-id>/02_RESULTS`. The case manifest records the assembled model digest and any EDB digest recorded by the worker, and distinguishes a published input check, a verified paired short trial and a full exploratory pair. Read `02_RESULTS/DIRECT_EXISTING_NLTHA_STATUS.json` for the detailed outcome, history fingerprints and any verified import receipt fingerprint. A path below the stage or outside the project remains a custom destination. Use a fresh destination when starting a solver run after `--check-only`.

Use `--wall-openings-manifest` for ETABS-derived or drawing-derived geometry. Supply an object with `assembled_model_sha256` and a nonempty `wall_openings` list in the geometry schema used by `wall_topology.py`. The preflight checks the declarations against the selected mesh and records the manifest digest. The native runner checks that digest again before the same geometry screen. This evidence covers the declared voids. Coupling beam reinforcement, wall boundary details, and cyclic calibration require their own sources.

Current default `dt_s=0.005 s` is only a preliminary selection and is rejected if greater than the actual matched record's digitization interval. A modal `T1/100` or `Tn` smaller than this also governs; confirm NBC §9.3.2.4 with actual nonlinear modal values. No auto doubling/re-matching or secondary scaling: already spectrum-matched inputs have nominal additional scale `1.0` and require independent original SeismoMatch factor evidence. Actual source waveforms must be available and distinguishable by SHA before an executable case begins.

## 5. Full analysis sequence and outputs

1. **Source and paper section provenance:** compute source/config/connectivity hashes; verify original 32 support tags and all four source frame-to-fiber section mappings; count and audit shear-wall panel thickness/material. Compare explicit assumed literature cards against actual project grade/drawings.
2. **Matched record preflight:** two actual, distinct source horizontal components, sampling interval, source SHA, input unit `g` versus `m/s²`, source SeismoMatch scaling and XY/YX pair orientation. No invented sample, no double scale.
3. **Isolated nonlinear model:** copy source files read-only and reconstruct existing beams/columns/SHS, diaphragms, RC slab shells, wall opening shells and E-SFI wall macro-fibers. Check `OpenSees_Complete_Element_Map_V118.json` when diagnosing historical tag 110280/112778.
4. **Gravity and foundation handoff:** solve and freeze gravity with `loadConst('-time',0)`, preserve P-Delta design-basis qualification separately, verify actual physical 32 solver support tags, and snapshot model/element identity. Never fix 44 shear-wall mesh points independently.
5. **Initial nonlinear modes and damping:** solve modes from the fresh gravity-preloaded nonlinear tangent, inspect 90% X/Y participation, Rayleigh calibration and potential FVD double counting. No global damping override to hide first-step singularities.
6. **Bidirectional nonlinear response:** build a **fresh** OpenSees model for XY and another for YX, apply simultaneous two-component matched input, 3D Newmark integration and existing bounded Newton/line-search/Krylov/ModifiedNewton + adaptive subdivision. Use actual accepted step clock and finite snapshot guards.
7. **Engineering recorder outputs:** per accepted step store displacements, interstory drift, signed base shear, acceleration, floor torsion, tracked force/deformation, wall panel stress–strain where supported, device stroke and dissipated energy where modeled, total input/strain/damping/device energy when enabled, plus convergence algorithm/substep statistics. Missing channels are missing, not zeros.
8. **Failure evidence:** first-step wall/connected node, last accepted time, element map, original solver error, failed-stage JSON; do **not** classify postfailure NaN localForce as initiating cause. Mandatory ZERO/X/Y/XY/YX clean-domain A/B probes for the historic X-wall nonfinite if whole model fails.
9. **Full record gate:** verify valid monotonically increasing accepted states to exact requested motion end, independent input/element audit, XY/YX case identities, source hashes and no truncated trial. Numerical completion is not model, experimental or NBC design acceptance.
10. **Thesis comparisons:** repeat per independently exported **M0–M6** variant with identical mass, source, case and material assumptions except controlled outrigger/damper configuration. The intended 224 analyses require independently executed case manifests and full duration for each. Draw performance comparisons only from scientifically qualified, same-basis results.

### Output structure (per run)

A managed Stage 38 run uses the following layout. Custom destinations keep the solver files together in the selected folder and use an explicit package path.

```text
07_NONLINEAR_TIME_HISTORY/
  RUNS/<LimitState>/<RunId>/
    00_INPUT_SOURCE/CASE_MANIFEST.json
    02_RESULTS/
      DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json
      DIRECT_EXISTING_NLTHA_STATUS.json
      RunConfig.json
      NLTHA_Isolated_Model_Source_Hashes.json
      isolated_model/
      XY/
        Building_Nonlinear_history.csv
        Accepted_History_Completion_Gate.json
        Case_Summary.json
      YX/                                    # same evidence from an independent model
      Exploratory_Summary.json
      NLTHA_Response_Package.json            # after publication
    07_EXPORT_ZIP/NLTHA_Response.zip        # with automatic placement
```

The case summaries link additional recorded channels and their digests. Failed and partial runs can contain `INCOMPLETE.json` or orientation-specific `First_Step_Failure_Evidence.json`. Keep the last accepted time and the original error with those files. [Canonical output standard](../OUTPUT_FOLDER_STANDARD.md)

### Evidence acceptance table

| Evidence | Required status | What does *not* prove it |
| --- | --- | --- |
| Software syntax + deterministic unit tests | CI passed at exact PR head | Source merely imported |
| Solver progressed through a complete digitized record | Two accepted-history duration gates for XY/YX | Return code zero for a single 0.005 s step |
| Nonlinear RC wall and fiber sections calibrated | Material coupon/panel tests and actual bar schedules | PEER specimen card copied |
| 32 foundation reactions equivalent to ETABS | Direct 32-location joint or common six-DOF wall-base cut comparison | Equal global FZ reactions |
| Spectral and NBC105:2025 compliance | Verified source scale, proper gravity/P-Delta, damping and code-specific response statistic | An exploratory full record |
| Thesis M0–M6 comparison | All case-matrix results source/solver matched and independently reviewed | A single model/record completed |

## 6. Storey 3/25 run status

The Windows model transfer and registered Kobe input preflight have completed. Use that saved transfer and the verified matched files for OpenSeesPy. The [thesis workflow and evidence index](../00_THESIS_DELIVERY_INDEX.md) records the available short runs and the outstanding full-pair endpoints and device evidence. [Matched waveform checkout](../ground_motions/seismomatch_20261104/RUNBOOK.md#tracked-waveform-checkout)

## Native run completion conditions — evidence gate update (2026-11-22)

For a new full Kobe ULS run, use a fresh case and the source variant ID bound to the selected transfer. Launch `tools/run_existing_nltha.py` with the complete six-file OpenSees export and the registered horizontal pair. Review source material calibration, the original SeismoMatch factors and site classification separately.

On actual completion, inspect `DIRECT_EXISTING_NLTHA_STATUS.json` and `independently_checked_case_histories`. A completed numerical screen requires both XY/YX cases and for **each** the on-disk:
- `Case_Summary.json`, `Accepted_History_Completion_Gate.json`, `Building_Nonlinear_history.csv`;
- full duration, finite response values, strictly increasing accepted time from 0 through exact record end, counts matching gate;
- original source model fingerprint and identical registered component pair/limit state/model identity;
- complete native execution without any failed/written-over previous case.

The direct runner stages its preflight and initial status before publishing them to a fresh output folder. It saves the verified XY/YX status before setting a managed case manifest to `COMPLETED_SOLVER_ONLY`. A short trial retains its diagnostic status. If the solver fails, the runner attempts to record both the case manifest and the detailed failure status. The traceback retains the original solver error and identifies any failed output write.

A missing/corrupted/short response **fails closed** despite a positive runner return. The full-diagnostic output status is not a thesis engineering PASS. The 0.005-s Kobe X-wall obstacle, one-to-one 32-support gravity reaction mismatch, actual M45/steel detailing, core boundary/web FSAM, hysteresis, FVD, SeismoMatch provenance and NBC 105:2025 §9.3.3 remain mandatory distinct validations. The previous connectivity staging omission was corrected in current `building_exploratory` on `main`; this change does not duplicate staging or rebuild the user model.

**Scientific basis for acceptance separation:** NBC 105:2025 §§9.3.1–9.3.3; NIST GCR 17-917-46v1 (2017) `https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf`; Kolozvari, López and Massone (2023), DOI `10.1016/j.engstruct.2023.116700` for 3D shear-flexure nonlinear wall idealization; OpenSees `E_SFI_MVLEM_3D` official documentation for element node/recorder conventions.

- Stage 38's default full-record research config now requires the registered Soil-C earthquake components by their original byte SHA, not merely matching file names or different nonempty files. The audit is executed before source model load and the native gravity run; the X/Y pair must be registered in its original A/B order, while solver XY/YX rotations remain separate. A malformed, replaced, mislabeled or unreviewed Gorkha/Loma pair fails closed rather than producing a misleading first successful case.


## 7. Final integration and first-case source validation (2026-11-22)

One canonical numbered entry point now exists: `python 31_DIRECT_EXISTING_NLTHA.py --model-folder ... --x-path ... --y-path ... --output-dir ... --event Kobe --variant-id UNVERIFIED`. It is only a thin alias to the same direct module used by `python tools/run_existing_nltha.py`. The physical model is neither rebuilt differently nor duplicated. All current local example paths are placeholders and private user-owned inputs stay local.

Along with full saved history, `verify_full_duration_pair_outputs` inspects both saved `OpenSees_Bidirectional_Input_Commands.json` files for original A/B bytes-source path identities, correct XY/YX global DOF assignment, and recorded OpenSees Path acceleration factor. The manifest SHA and orientation mapping are written to `DIRECT_EXISTING_NLTHA_STATUS.json`. Recorded command provenance is **not** proof that the first-step X-wall nonfinite was corrected.

The archived source configuration lacks independently verified M0–M6 attribution. Accordingly, an exploratory run labeled `UNVERIFIED` can only be credited to that exact source SHA; do not place the result into a quantitative M0–M6 comparison until source-EDB/outrigger/damper variant fingerprints establish which state was run.

The [three-pass code/engineering/organization audit](../../REVIEW_MAIN/06_NONLINEAR_TH/20261122_TRIPLE_PASS_NATIVE_NLTHA_INTEGRATION_AUDIT.md) records checks, accepted results and outstanding native tests. Direct model formulation: Kolozvari et al. (2015), PEER 2015/12 and Kolozvari, López & Massone (2023), Engineering Structures 294, 116700; official OpenSees E-SFI-MVLEM-3D input syntax. These references describe the chosen idealization but cannot replace M45, bar/FSAM, P-Delta, damper and seismic input calibration.

## Source-bound production readiness versus Stage 38 numerical research (2026-11-22)

Do not treat an isolated PEER 2015/12 material-draft plot as tested source structural reinforcement; research Stage 38 does not override the separate production 21-point approval. The current model's elastic modal/MRSM success and 32 selected physical supports leave actual 44 mesh-edge MPC native equivalence, nonlinear wall calibration, X-wall first-step convergence and the first full Kobe XY/YX run unverified. Read the [21-item evidence closure ledger](../../REVIEW_MAIN/06_NONLINEAR_TH/20261122_21_BLOCKERS_CLOSURE_PLAN.md) and [per-module ZIP ownership](../architecture/20261122_CANONICAL_REVIEW_ZIP_ROUTING.md). Never upload private source data automatically.


## 2026-11-22 — direct PEER Appendix B.3 literature-baseline policy

The user's thesis uses directly cited published constitutive inputs as a **research** baseline and reports source-specific parameter sensitivity; separate project material testing is **not** a prerequisite for attempting exploratory NLTHA. The PEER RW-A15-P10-S78 web FSAM reinforcement ratios are now directly adopted as `rho_x=rho_y=0.0074`, with published `nu=0.8` and dowel `alpha=0.01`. Its **distinct** boundary values (`rho_x=0.0082, rho_y=0.0587`) remain recorded, NOT applied to arbitrary wall panels without a verified region map. In the isolated PEER research draft, the former invented `20 mm @ 200 mm` bar proxy no longer controls these web values; mixed/nominal sensitivity bases remain labeled assumptions. See [the full page-specific source/units table and methodological distinction](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/docs/engineering/20261122_DIRECT_PEER_LITERATURE_NLTHA_PARAMETERS.md).

Source-level tests: `tests/test_peer_direct_literature_fsam_transfer_20261122.py`. This does not certify that the 25-storey X-wall first step converged, establish actual M0–M6 device input, or set `approved_for_nltha=true`.

## 2026-11-29 — opt-in Stage 38 focused transition diagnostics

Append `--first-step-focus-tags 110280 112778` to the existing Stage 38 CLI only after verifying these tags against the current model map. The default is off, with no new native queries. This explicitly enables the shared `capture_transition`, `compare_first_step_stages` and `require_accepted_focused_step` functions in the exploratory runner. Each independently built XY/YX case owns `09_SOFTWARE_DIAGNOSTICS/NLTHA_FIRST_STEP/`; a preexisting directory is rejected to avoid mixing runs. Capture after the builder returns from its gravity preload (existing gravity stack freezes loads), after eigenanalysis, before excitation commands, and on the first accepted transient increment (not the initial time-zero CSV baseline). The final gate runs before ordinary response recording. A comparison is published after each stage so earlier evidence survives later failure. In focused mode failed-attempt evidence is not cleared by successful recovery; the existing failed-attempt path may be replaced by a later failed attempt. A failed native step or rejected clock that never invokes the accepted callback cannot produce FIRST_ACCEPTED_STEP evidence. The configuration remains exploratory, no solver/physics parameters changed, and unsupported response channels are not evidence of calibration. Local isolated argparse reproduction (existing declarations) rejected the new option with exit 2 before, accepted exact tag inputs after, and default stayed off. Full CLI, configuration and existing shared diagnostic tests are submitted to CI; full native execution and four-stage sequencing are not dynamically verified locally. No original source files were uploaded.


## 2026-12-02 — explicit literature baseline and execution isolation

Stage 38 accepts `--material-basis PEER_2015_12_SINGLE_SOURCE` (default), `PUBLISHED_REFERENCE` or `M30_FE500_SENSITIVITY`; the latter two are mixed reference and nominal sensitivity respectively. The preflight writes the selected material provenance rows and separately declared numerical overrides, without implying experimental calibration. `--material-overrides-json` accepts an existing local JSON object validated by the existing material override contract. `--column-core-confinement UNCONFINED` remains the deterministic CLI default; `LITERATURE_CODE_MINIMUM` is an explicit Mander/NBC assumed-detailing sensitivity with `--column-confinement-ecu-coefficient 0.6` or `1.4`. Do not silently adopt different reinforcement layouts or strength grades. For Gorkha and Loma Prieta, reviewed processing may be explicitly declared with `--engineering-reviewer` plus the existing `--gorkha-processing-reviewed` or `--loma-end-policy append_zero_reviewed` gates; no automatic approval or source editing.

Registered waveform sampling interval and trial duration are checked before reading the large model. The exploratory engine restores process-local material, confinement, support, reinforcement and gravity variables after every call, including failures. Run native domains serially in a process. No tolerance, support or gravity/mass contract changed.

First action: use the actual source-export folder and registered Kobe pair with the PEER single-source basis and existing default 1e-6 tolerance. Inspect a fresh full-run output and the four-stage wall snapshots if the live tag mapping confirms the historical suspect tags. Try the existing BISECTION_FIRST recovery in a separate run if needed, not a modified material model disguised as recovery. Do not set THESIS_NLTHA simply to bypass calibration. FVD K/Cd/alpha and BRB source geometry/material assignments must come from individually documented device selections; Karzad measured actuator stroke is not verified yielding-core strain. No building run was executed by this change.


## Opt-in modal refinement of the research time step

Append `--refine-research-dt` to Stage 38 to use the smaller of the requested step, record dt, 0.01 s, initial gravity-preloaded global T1/100 and available X/Y Tn90 periods. No resampling, scale change, convergence tolerance relaxation, or coarsening. If directional participation is incomplete it is explicitly reported; global T1 is not independently reviewed directional T1. Each orientation computes its own step from the original request, writes NLTHA_Resolved_Integration_Step.json, and uses that resolved step in the existing accepted-step interval advance. Default remains the legacy first-mode rejection policy; automatic refinement is restricted to exploratory research, not production design qualification. A smaller step may cost more runtime. Full duration and finite-state gates still apply. Literature values and source assignments remain unchanged; the first-step wall symptom remains a native execution gate.


## Concrete confinement — three preserved research options

Select `--column-core-confinement UNCONFINED` (legacy baseline), `LITERATURE_CODE_MINIMUM` (historical confined-column case, retained for reproducibility), or `LITERATURE_CONSISTENT` (new preferred confinement sensitivity). The same choices and 0.6/1.4 ultimate-strain coefficient are exposed in the exploratory GUI; the GUI also exposes modal step refinement. See [column confinement implementation](../source/components/sections/column_confinement_option.py.md) and the [historical case-pair register](../validation/20261202_COLUMN_CONFINEMENT_CASE_PAIR.md). The new option derives Mander core parameters after cover and steel overrides, uses the selected cover peak strain and aligns the concrete core fiber boundary with the hoop centreline. Explicit core overrides remain last and are exported separately. Cover, beam and wall laws are not silently changed; wall boundary confinement requires an actual region mapping. All three modes are research assumptions, not certified reinforcement or code acceptance.


## Matched concrete reference and recorder preparation

For a controlled confinement study, compare `--column-core-confinement UNCONFINED_CONSISTENT` against `LITERATURE_CONSISTENT`. Both use the hoop-centreline core partition and identical cover inputs, steel layout, gross geometry and numerical settings. The matched reference copies all four selected cover envelope inputs to the core and rejects independent core overrides. Historical UNCONFINED and LITERATURE_CODE_MINIMUM remain unchanged. The confined path still uses assumed hoop detailing and Mander-derived Concrete01 inputs, not an exact Mander constitutive law. Core and cover tangent of Concrete01 are coupled to peak stress and strain; no independent Ec is imposed by this update. See the linked [material implementation](../source/components/sections/column_confinement_option.py.md).

The exploratory runner now uses the same prepared device recorder as the standard NLTHA runner, and a shared prepared member sampler. Fixed original axes and gravity baselines are prepared once per rebuilt case; every accepted native displacement, force and fatigue response is still queried, validated and written. No response thinning, changed tolerance, altered time step, cached live solver state or missing-case substitution. The regression compares exact output mappings and query order over multiple states. No native full-building timing speedup is claimed; existing solver/capture/CSV timing measurements remain the basis for that comparison.


### Verification record, matched-reference and recorder pass

PR #358 merged at 6c54411ffed4465fc14f440d9483c5e35b015fe7 (2729 passed, 7 skipped, 1828 subtests passed; all 8 workflows successful for its tested head). PR #359 first revision ae70565391568f8f33a36f1164b33cdb08362307: 2738 tests passed, 7 skipped, one failed (generated NLTHA literature use map), 1828 subtests passed. Integrated repository audit separately detected two stale source-review ledger entries in full_record_gate.py. Compared the entire previous file (blob 2eafe598fc9eba058476b890cdb155d658f420fd) with the current blob 70dea569ee58f27cbaf50a249c79f6be1f2e6dbe: the only normalized textual change was the added module-level REF-none provenance tag. verify_accepted_history and compare_time_step_results are unchanged. Repinned those two existing attestations, without raising their evidence tier; refreshed the separate NLTHA literature map from the four changed modules.

Python-only illustrative microbenchmark (reconstructed recorder functions, mock native responses, 100000 calls per repetition, 7 repetitions, alternating order): median legacy 0.299788 s versus prepared 0.149202 s, identical representative output, about 2.01x for this isolated operation. This is not native OpenSees or whole-building runtime evidence. Prepared axes do not remove native force or displacement queries. Full registered-record execution remains pending; no physical acceptance has been inferred.

## Reconciliation of concurrent main updates (PR #359)

PR #359 passed 2739 tests, 7 skipped, 1828 subtests, and 8/8 workflows at 77b92bd331c2db4755cdf359aaacc0483d294abf. GitHub refused merge due to overlapping concurrent Concrete04 and SHA-256 deduplication changes on main b6a8350bc6095418f2d109a4e83efe875198e2ac. Replayed verified recorder and matched-unconfined changes without replacing concurrent code. The consistent confined mode also permits Concrete04 with the final selected cover tangent and rejects its nonexistent residual-strength override. All historical profiles remain available. GUI and CLI core-law selections are linked. Refreshed generated NLTHA use map. Reviewed readiness_dashboard.audit body at old blob e197b9f1d9671e37c3d3a36e3e704059c0c7b4e9 and new blob 28525a50554ee326622b09ec2714037b12da3307: identical; sole helper change is read_bytes SHA-256 to shared streamed SHA-256, which retains exact byte digest. Repinned existing attestation without increasing evidence tier. New combined revision requires fresh CI; no claim of full native NLTHA completion.

## 2026-12-02 — concrete evidence integration and native stiffness probes

PR #360 head 227d3383f9e180d7bf24028263dc5d2e7eb621e7 passed 2752 tests, 7 skipped, 1828 subtests and all eight CI workflows (run 46826515835, job 143272810767). Concurrent main 89948c2057edee6b17093fc6bfe63e1525dfbf23 introduced the concrete parameter register and native fiber effective stiffness report; both are retained. The previously verified edits are replayed on that exact revision. Source guide conflict is resolved by retaining both the parameter-register cross-reference and the matched-profile section. The stiffness tool now accepts matched research cases using the shared material helpers and delays native import until analysis. Existing archived stiffness numbers, generated reports, loading and support contracts are unchanged. [Parameter register](../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md); [native section study](../validation/20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md); [probe implementation](../source/tools/compute_fiber_effective_stiffness.py.md). Compare the matched section cases with identical cover, steel and geometry before using them in the actual building; these calculations do not establish project reinforcement, cyclic model or full-record acceptance.

## Explicit confined shear-wall boundary regions

See [wall boundary mapping](../source/components/nonlinear_time_history/wall_boundary_mapping.py.md). Generate a local unassigned inventory with `python -m components.nonlinear_time_history.wall_boundary_mapping --model-data MODEL/OpenSees_Complete_Model_Data_V118.json --output Wall_Inventory.json`. Review the actual panel i-j axes, pier/edge locations and source drawings; select intervals in a separate manifest. Pass `--wall-boundary-manifest Wall_Boundaries.json` (or GUI) with the unchanged PEER single-source material basis and full nonlinear walls. Omitting it preserves the web-only reference. Explicit regions receive the separate PEER B.3 confined ConcreteCM and vertical SteelMPF FSAM card; unlisted panels remain web. Exact source and manifest hashes are pinned across orientations. No project boundary geometry is assumed, no support/gravity/mass/tolerance changes, no automatic filling of wall openings. The boundary material is a specimen transfer, not project approval. Native mixed-panel smoke test is distinct from actual registered building NLTHA.

### Pier-level mapping (source geometry, no inferred detailing)

For many wall mesh panels, declare reviewed solid pier rectangles and start/end boundary widths by elevation range in `Wall_Piers.json`; use the `--pier-layout` option of the same inventory module to generate the panel manifest. See [pier mapping schema and example](../source/components/nonlinear_time_history/wall_boundary_mapping.py.md#pier-level-automatic-mapping-from-explicitly-declared-geometry). The mapper checks exact source panel coverage, reversed local axes, boundary width and area conservation, and rejects gaps, overlaps and partial panels. No boundary dimensions or reinforcement are inferred; no topology or load/mass changes. PR #362 head 1e8ae744ad089dbcd73c3b46bc7ef46c50992410 passed 2772 tests, 7 skipped, 1828 subtests and all ten workflows (run 46832798015 job 143293786639). It was blocked by concurrent main literature-map updates. Replayed the verified changes on current main 563587f5c3da551f38589f069157d3e4834a753f, preserving the newer concrete references. Fresh checks required for the combined pier mapper.

### Archived V156 research mapping (actual source geometry)

The source-bound local preset `--archived-v156-research` maps the historical 600 mm M45 wall model using the previously documented C12 900 mm assumed boundary widths. It refuses any other model SHA-256 and maps 225 solid pier-storey rectangles, 2150 boundary panels, and excludes 200 opening headers. The independent geometry audit found 1539 m2 confined elevation area out of 3530 m2; 750 added macro-fibers at five base fibers. This is an extensive sensitivity (including wall junctions) with the PEER B.3 specimen FSAM, not the C12 Mander material estimates or actual project detailing. Generate locally using the command in [wall boundary mapping](../source/components/nonlinear_time_history/wall_boundary_mapping.py.md#actual-historical-v156-geometry--c12-900-mm-sensitivity). Do not upload the resulting private manifest. No native building result is claimed, no alteration to mass, gravity, support, model or convergence assumptions. Use the reviewed generic layout for the current export.

## 2026-12-04 — Stage 38 completion and registered input identity

A full request requires `COMPLETED_EXPLORATORY_RECORD` for both XY and YX. An explicit short trial requires `COMPLETED_TRUNCATED_TRIAL` for both. A mismatch writes `NATIVE_NLTHA_INCOMPLETE` and exits unsuccessfully. Use `--trial-duration-s 0` for the complete record and a duration strictly below the record endpoint for a diagnostic trial.

For a full registered Soil C case, the Stage 38 evidence check recomputes the saved pair fingerprint from the registered A/B byte hashes, source digitization in seconds, `g` units, and the dimensionless multiplier of 1.0. Both command manifests must identify preprocessed matched records. The check also confirms the current input files still match the preflight hashes. Original SeismoMatch factor logs, mechanical response, and project calibration remain independent checks. See the [runner guide](../source/components/nonlinear_time_history/direct_existing_model.py.md) and [Windows native run sheet](../validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md).

The engine verifies the bytes it actually decodes for both motion arrays and rejects source drift during its input audit. Assembly uses the staged model snapshot and reports its model fingerprint. A trial at or within 1e-7 s of the registered endpoint stops in preflight before assembly. The allowance matches the accepted-history completion tolerance.

## 2026-12-04 — explicit Stage 36 single-plan handoff

Use the actual generated local JSON without retyping its model, event, state, pair or source paths:

```powershell
python 31_DIRECT_EXISTING_NLTHA.py --matrix-config "D:/Thesis/RunMatrix_Soil_C/configs/M0/ULS/Kobe.json" --check-only --output-dir "D:/Thesis/NLTHA_Check/M0_Kobe_ULS"
python 31_DIRECT_EXISTING_NLTHA.py --matrix-config "D:/Thesis/RunMatrix_Soil_C/configs/M0/ULS/Kobe.json"
```

Both paths are illustrative. The first invocation writes only input/section preflight; the second explicitly starts one planned paired research run in the reserved result directory (or a fresh explicit `--output-dir`). The adapter rejects missing/extra/duplicate keys, conflicting CLI overrides, nonfinite constants, incorrect identities, other support/physics settings, unreviewed approval flags and changed scale/orientations/duration. It fingerprints the exact plan bytes and retains its declared source metadata; the Stage 38 canonical defaults remain 32 physical supports and the uncalibrated PEER single-source research material basis, with full record and default existing solver tolerance. Gorkha and Loma review still require the existing named-reviewer and registered-pair gates. No matrix-wide auto-execution or native approval occurs. The normal explicit CLI remains the route for advanced material, trial and first-step diagnostics. Do not use the same folder for check-only and execution. Native source, waveform and solver acceptance remain required.

## 2026-12-05 — independent applied-command evidence integrity (Module 31)

The independent saved-history verifier now requires the applied-command manifest's existing integer 3D model declaration, explicit false vertical-DOF flag, integer horizontal direction and command DOF identifiers, and non-Boolean scalar scale, unit factor and sampling interval. These are checks of the existing manifest schema written by `applied_motion_manifest`, not new physical restrictions or solver commands. Finite numeric strings remain compatible for scalar values; valid input conversion, mapping, numerical tolerance, source fingerprint, completion checks and engineering flags remain unchanged. Older incomplete or contradictory saved manifests cannot qualify as verified command evidence. Regression: `tests/test_nltha_full_duration_result_verification.py`. The local replay covered 11 JSON predicate fixtures, 3/11 baseline and 11/11 corrected; production CI and actual native execution remain separate.
