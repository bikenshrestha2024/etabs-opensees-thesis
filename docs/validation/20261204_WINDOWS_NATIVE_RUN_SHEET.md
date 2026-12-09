# Windows native run sheet for the ten open engineering gates (2026-12-04)

**What this is.** One page that maps the ten open limitations to the repository's own commands, the evidence file each produces, and what a green result does and does not prove. It adds no new tool and no new gate. It extends [the NLTHA V&V register](20261202_NLTHA_VV_REGISTER.md) and [the full-NLTHA runbook](20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md); where those already give the steps, this sheet links to them instead of repeating them.

**Status.** Every command below exists in this checkout and its `--help` was run in a container on 2026-12-04. None of them was run against your ETABS model, so **all ten gates remain PENDING**. A solver pass, a hash match or a green dashboard is not ETABS equivalence and not NBC 105:2025 acceptance (`AGENTS.md`, `engineering/rules/ENGINEERING_GATES.md`).

**How to hand results back.** Send the small evidence files listed in the last column (JSON, CSV, logs). Do not send the `.EDB`, the exported workbooks or the model folders; they carry private data and are not needed to read the results. Absolute paths inside reports may be edited out first.

See the [6 December handoff findings](20261206_ETABS_OPENSEES_HANDOFF_FINDINGS.md) for the later static gravity controls, remaining force checks, assignment review and ESM reproducibility results.

## 0. Do once before any gate

1. `git pull` on `main`, then `git rev-parse HEAD` and keep the hash.
2. Python 3.12 from conda-forge, Spyder environment as in `AGENTS.md`.
3. `certutil -hashfile "<your .EDB>" SHA256` and the same for the model workbook. Record the two hashes and the exact run case (gate G00); do not put private source files in the repository.
4. `python -m pytest tests -q -p no:cacheprovider --deselect tests/test_material_result_display_recovery.py`. The container skipped 64 tests because `tkinter` is missing; on Windows they run. Send the last line.

## The ten gates

| # | Limitation | Register / gate | Commands (from the repo root) | Send back | Green means / does not mean |
|---|---|---|---|---|---|
| 1 | Combined NLTHA acceptance gate | S12, G10 | After gates 3 and 9: `python 34_THESIS_EVIDENCE_DASHBOARD.py --manifest "<thesis_evidence.json>" --output-dir "<dir>" --png` and `python -m components.nbc105 --audit` | dashboard JSON and CSV; the audit output | Green is source identity only. `--audit` currently prints `NOT_CERTIFIED_SOURCE_AND_NATIVE_EVIDENCE_OPEN`; that stays until a reviewer signs the limits (S12 needs your decision). |
| 2 | First-step nonlinear wall failure | S05, G05 | `python 26_NLTHA_TRIAGE.py --config "<RunConfig.json>" --output "<new dir>"` then run each probe config it lists in a fresh process (ZERO, X, Y, XY); `python tools/run_native_wall_probes.py --config "<RunConfig.json>" --output "<new dir>"` then `... --manifest "<manifest>" --execute --research-only`; on a failed run `python 25_TRACE_FAILED_ELEMENT.py "<failed run folder>" --tag 110280 --output "<json>"`; rerun the failing case with `--first-step-focus-tags 110280 112778` | `01_WALL_PROBE_REVIEW.json`, the trace JSON, the failing step's log | The 2026-12-02 container run did not reproduce the failure, so a Windows rerun on your exact export is the evidence. Tags 110280 and 112778 (AREA:354 and AREA:482) were seen after the failure and are clues, not proven starting points. |
| 3 | One genuine full-duration building NLTHA | S09, G07 | Follow steps 1 to 5 of the [runbook](20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md): `python tools/run_nltha_headless.py preflight "<model folder>"`, short trial, `plan`, then `run` (add `--allow-long` only after reading the plan). For the gated variant use `components.nonlinear_time_history.direct_existing_model` with `--check-only`, then `--trial-duration-s 1`, then the full record | `Run_Manifest.json`, the progress log tail, the completion-gate JSON | `COMPLETED_FULL_RECORD` still needs accepted states and a step-refinement check. Container estimate: about 16.7 h per orientation at dt 0.01 s, 33 h at 0.005 s; your machine will differ. |
| 4 | 768.045 kN gravity reaction discrepancy | S02, G02 | Run the experiments in the order given in [the residual audit](20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md) ("Most discriminating native experiments"). The attribution step is `python tools/gravity_reaction_attribution.py --supports "<Gravity_All_Support_Nodes.csv>" --applied "<applied loads>" --core-box <x0> <y0> <x1> <y1> --export-dir "<export case root>"` (see `--help` for the optional displacement files) | attribution JSON, the rebuilt run's `native_end_offset_coverage` block | The residual belongs to the rebuilt ETABS-elastic case; 3041.266 kN belongs to the old gross-shell case. Do not compare across them. Total balance does not accept it. |
| 5 | Native floor translational mass and rotational inertia | S02/S03, G02/G03 | `python tools/REGISTER_CURRENT_ETABS_TABLES.py --export-root "<case root>" --assembled-mass-model "<model json>" --mass-source-config "<config>" --etabs-reference-g <value>` (see `--help` for the connectivity and modal-shape options). It calls `compare_etabs_story_mass` against ETABS "Assembled Joint Masses" | the table-index output and the mass comparison JSON | Needs the ETABS mass table in kg, ton-m² and metres, one record per story master. Centroid agreement and conserved polar inertia are bookkeeping, not proof of the same dynamic response. |
| 6 | Rigid-end zones and mesh force transfer | S01/S05, G02 | `python tools/audit_shell_gravity_transfer.py --model-json "<OpenSees_Complete_Model_Data_V118.json>" --out "<new .json>"`; the rigid-zone coverage audit runs inside the rebuild and logs `[ETABS SOURCE RIGID END-ZONE COVERAGE]` | the audit JSON; the coverage log lines | The audit refuses to overwrite and never invents offsets. 1200 source frames carry rigid ends (750 beams, 450 columns); coverage is a source check, not a force match. |
| 7 | Six-component ETABS–OpenSees force equivalence | S02, G02 | Build the input JSON described in the header of `components/validation/reaction_common_cut.py` (source hashes, common origin, mapped ETABS and OpenSees reactions, groups `PRIMARY_32`, `WALL_TRANSFER_44`, `EXTRA_21`), then `python components/validation/reaction_common_cut.py "<source.json>" "<output dir>"` | the output directory's report | Fx, Fy, Fz, Mx, My, Mz about one origin. A missing solver reaction is never replaced by zero. Needs solved results for the same source and case on both sides. |
| 8 | Project-specific confined wall boundary | S04/S05, G04/G05 | Write `Wall_Boundaries.json` from your drawings (format in [wall_boundary_mapping guide](../source/components/nonlinear_time_history/wall_boundary_mapping.py.md)), then the Stage 38 CLI with `--material-basis PEER_2015_12_SINGLE_SOURCE --wall-boundary-manifest Wall_Boundaries.json --check-only`. Columns: `--column-core-confinement` and `--column-confinement-ecu-coefficient` (0.6 or 1.4); case pair in `20261202_COLUMN_CONFINEMENT_CASE_PAIR.md` | the `--check-only` output; the manifest with drawing references | This is your data decision (S04). Without a source-bound manifest the walls stay `UNCONFINED_WEB`; the repo will not fill boundary reinforcement from a paper. |
| 9 | Execute and validate M0–M6 | S11, G09 | `python 29_SOIL_C_NLTHA_PREFLIGHT.py --matched-dir "<matched records>" --output "<new report.json>"`, then `python 30_SOIL_C_NLTHA_RUN_MATRIX.py --models-json "<M0_M6_Directories.json>" --matched-dir "<matched records>" --output-dir "<dir>"` (8 pairs × M0–M6 × ULS/SLS configs), run each case, then `python 33_COMPARE_OUTRIGGERS.py "<manifest.json>" --output "<M0_M6_Research_Comparison.json>"` | the comparison JSON and the manifest | The comparison fails closed on a missing or mismatched case. Needs identical geometry, mass, motion-set and settings hashes across the seven variants. This is the largest compute item: 8 pairs × 7 variants × 2 limit states. |
| 10 | NBC 105:2025 engineering acceptance | S12, G10 | `python -m components.nbc105 --audit` and `--clause N` for any clause you want shown | the audit output | Cannot be closed by a command. It needs your reviewed acceptance limits and the evidence from gates 1 to 9. |

## Command trios for the gates that run the NLTHA

Gates 2, 3 and 9 are the only gates with a short and a full-record variant. Gates 1, 4, 5, 6, 7, 8 and 10 are one-shot checks with no 1 s or full-record form. Replace `<model folder>` with your model folder. Flags are those printed by `--help` in the repo; run `--help` first if a flag is rejected.

| Stage | Command | What it proves |
|---|---|---|
| Check only | `python 31_DIRECT_EXISTING_NLTHA.py --matrix-config "<matrix>/configs/M0/ULS/Kobe.json" --check-only --output-dir "<fresh preflight folder>"` | Verifies source and section evidence; no native model build or analysis is run. |
| 1 s trial | `python 31_DIRECT_EXISTING_NLTHA.py --model-folder "<model folder>" --x-path "<registered A>" --y-path "<registered B>" --output-dir "<fresh trial folder>" --event Kobe --variant-id M0 --limit-state ULS --dt-s 0.005 --trial-duration-s 1` | Native diagnostic only; preserve failed steps. |
| Full record | `python 31_DIRECT_EXISTING_NLTHA.py --matrix-config "<matrix>/configs/M0/ULS/Kobe.json"` | Only after reviewed source preflight and the short trial; uses the planned fresh output directory. A full paired numerical screen is not NBC 105:2025 acceptance. |

Module 31 on `main` includes the matrix adapter. The M0 commands in the table are examples for an independently identified M0 case. For the Storey 3/25 conventional reference, determine the variant from the reviewed original model identity. The worker receipt binds the EDB and assembly report. Retain the reviewed material, solver and motion options across the preflight, trial and full run. [Stage 38 guide](../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md)

For the reference case, reuse the completed Windows transfer or inspect the latest saved attempt first. In the repository root, set `$exportRoot` to the private transfer root and `$sourceVariant` to its verified variant ID. Confirm that the Kobe checkout files match the register before running the following commands. Add any reviewed, source-bound wall manifests to `$sourceArgs` for all three calls. [Matched waveform runbook](../ground_motions/seismomatch_20261104/RUNBOOK.md#tracked-waveform-checkout)

```powershell
$py = 'D:\condaenvs\etabs_env312\python.exe'
if (!(Test-Path -LiteralPath $py)) { throw 'Thesis Python is unavailable' }
& $py -c "import sys, openseespy.opensees as ops; print(sys.executable, sys.version); print(ops.version())"
if ($LASTEXITCODE -ne 0) { throw 'OpenSeesPy import failed' }
& $py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'The thesis Python environment has dependency errors' }
$sourceArgs = @(
    '--model-folder', $exportRoot,
    '--x-path', 'Input_Records_V141/RSN1120_KOBE_TAK000/X.txt',
    '--y-path', 'Input_Records_V141/RSN1120_KOBE_TAK000/Y.txt',
    '--output-dir', $exportRoot,
    '--event', 'Kobe', '--variant-id', $sourceVariant,
    '--limit-state', 'ULS', '--dt-s', '0.005',
    '--require-single-source', '--component-history', 'all'
)
& $py 31_DIRECT_EXISTING_NLTHA.py @sourceArgs --check-only
```

After reviewing the preflight report, run the 1 s diagnostic. The transfer-root destination creates a separate managed case for each invocation. Keep the failure log and last accepted step if the diagnostic stops.

```powershell
& $py 31_DIRECT_EXISTING_NLTHA.py @sourceArgs --trial-duration-s 1
```

After reviewing the diagnostic, start a fresh full record.

```powershell
& $py 31_DIRECT_EXISTING_NLTHA.py @sourceArgs --response-package auto
```

Once both 40.940 s endpoints verify, set `$resultsDir` to the successful run's reported `output_dir` and verify its archive and receipt.

```powershell
& $py 31_DIRECT_EXISTING_NLTHA.py --verify-package-results "$resultsDir"
```

Send back the files the runbook names for each stage; the results are read from those files, not from the console.

## Order that wastes the least compute

`0` → `4`, `6`, `5`, `7` (gravity and mass; minutes to an hour each) → `2` (short wall probes) → `8` (your data) → `3` (one full record, hours) → `9` (matrix) → `1` and `10`.

## What I need back to read it

For each gate, the file named in the sixth column plus the git hash and the two source hashes from section 0. I can then compare against the register, update the gate status in `docs/validation/` honestly (`PASS`, `FAIL` or `INCONCLUSIVE`, never upgraded by string), and list what is still open.


## 2026-12-05 — Modules 01–06 verification checkpoint

At main `e16e4c97b772afad7d98503374014a620f924e6d`, all seven post-merge workflows passed, including [headless tests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47466500259): 3717 passed, 10 skipped, 2342 subtests passed, 213 warnings. This closes the prior software CI item only. The source tree matches the pre-merge verified tree. Module 05's V10.7 workbook was independently inspected read-only outside the repository; formula caches are absent, and the shifted target-base-shear layout requires labelled import. Source workbook bytes, EDB paths and project data are not published here. Neither a saved mathematical scaling PASS nor workbook arithmetic establishes a post-scaling native analysis.

The existing ten native gates above retain their previous statuses. In particular, complete current-blob transitive semantic review is not established by the discovery queue; actual Windows ETABS v23, EDB-bound workbook registration/recalculation, project confinement/material/device evidence and a completed step-refined full-record NLTHA remain open. Do not upgrade physical gate status on the basis of this software checkpoint. Use the current canonical program index rather than historical stage numbers when selecting launchers.
