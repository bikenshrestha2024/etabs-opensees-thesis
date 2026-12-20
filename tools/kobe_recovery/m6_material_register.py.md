# M6 material register and test evidence

The [register](m6_material_register.py) reads the paired **Direct** receipts. It produces one local JSON snapshot and an offline HTML view. Neither imports OpenSees nor contacts an active solver. Both Studio editions and the desktop monitor can open the same record. Keep all private receipts, HTML, JSON, Excel, Word and preview files outside version control.

## Start with the evidence

1. Identify the project requirement and state which test defines it. Check the material grade, specimen type and age, source drawing, axis, units and sign. Trace each coefficient to an equation, table or explicit project assumption. The verified source library and the register serve different purposes. A paper describing an element does not automatically supply the project's property.
2. Reproduce a published example with its original model. Then test the actual model call against its intended response. The web exercise below illustrates the risk when a value changes meaning between models.
3. Establish a physically justified interval for each uncertain input. Run one-factor tests and selected interactions at fixed gravity, geometry, damping and forcing. Reserve independent loading histories or test specimens. Compare stiffness, strength, unloading, cyclic work, degradation, strain capacity, mesh dependence and numerical equilibrium. Preserve failed tests and unverified bounds.
4. Test a pier, an opening and the connected frame before the tower. Check the full force path, time refinement and sensitivity to offsets, restraint and joint flexibility. Freeze a separate candidate only after the checks. Compare a fresh XY/YX pilot against the same checkpoint, then qualifying full histories and the wider matched suite.

## What the December 20 checkpoint supports

* The V161 project assignment gives a concrete compression magnitude of 45 MPa. The current web instead uses a PEER Appendix B.3 specimen value as a 55.779 MPa damage-law input. The free-lateral simulation peaks at 99.278 MPa. Substituting the target directly into that argument would leave the actual peak unchecked. The trial fit peaks at 45.000 MPa and strain magnitude 0.002683. This does not establish equivalence between concrete test conventions or validate the cyclic response.
* [NBC 105:2025, Annex A](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf), Eqs. 5.5.2(a) and (b), printed pp. 78–79, reproduce the archived stress thresholds and assumed diagonal areas for all 100 openings. Eighty exceed the trigger. At roof opening 573, using 1,655.33 kN, 500 MPa and 33° gives 3,493.48 mm² per diagonal. Check factored earthquake effects, confinement, anchorage (Fig. 5-1) and additional bars around all four opening edges (§5.6). Modal proxies and assumed dimensions cannot resolve those checks.
* Seven diagnostic fits match 3,000 panel assignments. Two families were exercised in the local joint trials. The trial and the existing material use different mechanisms. [Wall and frame evidence](M6_CORE_JOINT_EVIDENCE.md) and the [connected test](m6_joint_trial.py.md) detail the limitations.
* The paired tower observation stops at 3.45 of 40.94 s. All original intervals reached target after 136 XY and 80 YX rejected attempts during 2.45–3.45 s. These are separate from the 31 local joint runs and 30 wall runs. The fitted Krylov–Newton trial saved about 36% relative to Direct Newton on a completed small reversal. No nominal-stiffness higher reversal completed. There is no qualified tower speed estimate from this test.
* Confirm bars around openings, diagonal layout and axial restraint, ultimate compression strain, frame joint detailing, brace imperfections and gussets, and device pins. The [frame](m6_register_frame.py.md) and [walls](m6_register_walls.py.md) guides cover the source limitations. Do not infer a safe bound from a blank field.

## Rebuild locally

Use the reviewed checkout as the current directory. The December register requires the archived inputs, comparisons, sensitivity results, paired recorder checkpoint CSVs and window studies. The full report also requires the seven calibrated families and the Joint_Cycles figure from the same edition. Run Node with @oai/artifact-tool available, and the reporting Python environment with python-docx and lxml. The reporting scripts are independent of the worker environment.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT "Load_Path/Step_Trials/Direct"
$env:M6_REGISTER_DIRECT = $direct
python -B -m tools.kobe_recovery.m6_material_register $direct
python -B -m pytest -q -p no:cacheprovider tests/test_m6_material_register.py tests/test_m6_register_frame.py tests/test_m6_register_walls.py tests/test_m6_direct_view.py
node tools/kobe_recovery/materials/build_workbook.mjs $direct
python -B tools/kobe_recovery/materials/finish_workbook.py $direct
python -B tools/kobe_recovery/materials/build_report.py $direct
```

The [workbook export](materials/build_workbook.mjs) stages previews and a source workbook under outputs/M6_Research/proof. [Finalization](materials/finish_workbook.py) requires a matching snapshot, verifies the exported values and cached calculations, and adds filters, frozen columns and external source relationships. The [report](materials/build_report.py) documents the dated findings, assumptions and references. Both publications are specific to this checkpoint. Update the narrative and tests before publishing a different study. Verify the edition hashes, actual source locators and Word pagination after regeneration.

For display deployment follow the [Studio and desktop guide](m6_direct_view.py.md#material-register-in-both-studio-editions). Install both files before opening the register. The offline page includes source locators, paper identifiers, cross-links, filterable member schedules and an export of the current selection. It never changes the material assignment.

## Reading a record

The ID includes the discipline and a three-digit number. Two-digit IDs refer to the bibliography. In the workbook join Parameters and Basis by ID. Look up each Source ID under Sources. Openings lists the local backbone by wall object. Cages and Panels link source walls to section tags. Links preserves actual and historical bay labels. Sensitivity lists tested contrasts separately from spatial variation and open questions. A locator can identify a section, command argument, code path or table. Project values and online commands may have no DOI or printed page. An indirect locator is labeled as such.

The direct register covers the M6 research inputs and hypotheses below the 25-storey analysis. It does not certify an ETABS conversion or an unverified foundation reaction. Preserve 32 physical supports and 44 transfer joints. Keep the D + 0.30L preload separate from D + L and the NBC weight calculation.
