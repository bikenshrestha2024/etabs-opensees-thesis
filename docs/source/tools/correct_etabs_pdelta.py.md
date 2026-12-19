# Correct the Storey 13 ETABS combinations

**Python source:** [tools/correct_etabs_pdelta.py](../../../tools/correct_etabs_pdelta.py)
**Current Git blob SHA:** 82491113bd4ef8dd1e802b62d9a8e4c032e7c686

Run from the repository root on Windows with Python 3.12, comtypes and a licensed, registered ETABS installation. Save the intended EDB first. The script reads that disk file, opens a fresh copy with a private ETABS process and closes only the process it started. It cannot see unsaved edits. Keep the output in a short, private path outside Git.

## Run from PowerShell

Replace the example EDB path. Each invocation creates a new folder. The default output parent is the source directory. Use `--output D:\ETABS_checks` to select another parent or `--exe` to specify an installed ETABS executable.

```powershell
$model = 'D:\Models\Storey 13.edb'
python tools/correct_etabs_pdelta.py $model
python tools/correct_etabs_pdelta.py $model --apply
```

The first command reports proposed edits with no combination writes. The second writes the copy, checks the terms, saves and reopens the EDB, then checks it again. Read `audit.json` in the printed folder. It records source and copy hashes, native pattern factors, initial conditions, before and after terms, verification errors and holds. Use only the path marked `verified_copy` for a reviewed correction. Discard any partial working EDB after a failed write.

The read-only audit records ETABS analysis run flags and native case status separately from the Results Setup and DatabaseTables selectors. It checks each signed earthquake case and the five affected combinations individually, then restores the private copy's output selections. Missing saved results and a failed DatabaseTables readback are reported with their own status. An output selection does not enable a case for analysis.

Review the load-case type of any separately named time-history preload. A nonlinear modal history (FNA) excludes evolving geometric nonlinearity during the history. Its modes may reflect a fixed stiffness from a separate nonlinear case. [CSI FNA load case form](https://docs.csiamerica.com/help-files/etabs/Menus/Define/Load_Cases/Time_History_Cases/Nonlinear_Modal_History_Form.htm) · [CSI Analysis Reference Manual](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf#page=434)

To repair and run in a single invocation, supply the independently approved global X and Y spectrum function names and acceleration scales in m/s². The example reads them interactively. Do not copy unverified factors from the audit into these prompts.

```powershell
$fx = Read-Host 'Approved X spectrum function'
$sx = Read-Host 'Approved X scale in m/s^2'
$fy = Read-Host 'Approved Y spectrum function'
$sy = Read-Host 'Approved Y scale in m/s^2'
python tools/correct_etabs_pdelta.py $model --apply --run --rs-x $fx $sx --rs-y $fy $sy
```

The script checks the final run flags and runs only the verified gravity, static earthquake, initial, dependent, modal and response-spectrum cases on the copy. Its run selection remains on the copy. It does not start histories or design. A static-only project without either RS case or combinations 21–24 needs no RS arguments.

## What is checked

- Verify the [project initial and linear case definitions](../components/validation/eq_pdelta_case_contract.py.md#signed-static-cases) for both signs of both axes. Validate four dead patterns and Live, the two ordinary EQ cases, nonlinear static type, zero start, P-Delta geometry, full-load control, exact signed factors and each dependent linear stiffness source. Missing or extra patterns, duplicate terms and unrecognized P-Delta cases block editing. Review any preset or unsupported API return in ETABS.
- Check the [NBC 105:2025 schedule](../components/validation/etabs_wall_combinations.py.md#storey-13-etabs-correction-schedule) for this parallel, non-storage project. Preserve combination names, IDs and existing gravity terms. Only replace EQY × −1 with EQX × −1 in 6 and change the already negative component factor from −1 to +1 in 10, 12, 18 and 20. Skip correct terms. Unexpected static definitions, nested terms or ambiguous numbers require review. No case, combination object, spectrum, pattern or member is created or deleted.
- Check 21–24 and both RS cases when present. Require the approved function and scale for each axis, global U1 or U2 at zero degrees, an eigen or Ritz modal case and a verified nonlinear stiffness source from the checked initial cases. A preset, unknown dependency, additional unverified P-Delta combination, or absent reference holds analysis. The tool never guesses the preload or recalibrates a spectrum. If the model uses a different approved modal preload, review that dependency separately.
- `AUDIT_ONLY` reports discrepancies. `COPY_VERIFIED` verifies only the static combination edits and can coexist with analysis holds. `BLOCKED` exits nonzero. `ANALYSIS_FINISHED` requires a successful API return and Finished (4) for every selected case. Review the ETABS solver log for warnings and re-export definitions, pier and spandrel tables from the same revision before use.
- The API checks the dependent case's applied patterns and initial stiffness ID. Confirm **Use Nonlinear Case (Loads at End of Case NOT Included)** in ETABS as described in the [native runbook](../../review/ETABS_EQX_EQY_PDELTA_NATIVE_VALIDATION_RUNBOOK_20261109.md). The calls do not independently establish an additional inclusion toggle, the underlying auto-seismic coefficients, spectrum ordinates, project identity or code acceptance. The initial factors use the project adoption of IS 16700:2023 §7.2(d), pending [amendment review](../../../LITERATURE/Codes_Standards/IS16700_2023_AMENDMENT_TRACKER.md).

## Implementation evidence

CSI ETABSv1 OAPI interfaces used include cLoadCases.GetTypeOAPI, cCaseStaticLinear and cCaseStaticNonlinear.GetLoads/GetInitialCase, cCaseStaticNonlinear.GetGeometricNonlinearity/GetLoadApplication, cCaseResponseSpectrum.GetLoads/GetModalCase, cCaseModalEigen/Ritz.GetInitialCase, cCombo.GetTypeCombo/GetCaseList/DeleteCase/SetCaseList and cAnalyze.GetRunCaseFlag/RunAnalysis/GetCaseStatus. Check the installed CSI API Help for your version. The [regression suite](../../../tests/test_correct_etabs_pdelta.py) uses simulated COM responses. Native Windows and project solver verification remain outstanding.
