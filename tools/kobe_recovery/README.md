# Kobe analysis and free-edge slab checks

For the separate M6 edge-beam pair with 40 dampers, follow [the dedicated XY and YX workflow](M6.md). Use its own launch and progress commands to keep the prior queue idle.

Use OpenSeesPy in `D:\condaenvs\etabs_env312` for the solver. The GUI and both Studio editions read one set of results. An open Studio project does not start a second analysis. The Windows binaries live under `%LOCALAPPDATA%\Programs\OpenSees Studio` and `D:\IDM Downloads\Compressed\OpenSeesStudio-0.0.93-windows\OpenSeesStudio`.

## Current direct OpenSeesPy Kobe study

Use the [native shared-joint worker](layout_native.py.md) for the current
inverted V study. Its Python process calls the pinned OpenSees extension
through OpenSeesPy. For the verified Windows runtime and digest arguments,
follow [the isolated solver setup](wall_runtime.py.md). The direct worker
runs from the private `One_Metre` directory with the GitHub checkout on
`PYTHONPATH` and the registered worker source on `KOBE_WORKER_REPO`.
The launch commands below in “Operating the prepared Windows study” refer
to the earlier queue.

Start with the two input checks described in the native worker guide. Use
the standard geometry for M0, M1, M3 and M5 and `--inverted` for M2, M4 and M6.
For the midpoint-release experiment use `--pilot-steps 350 --terminal-audit
--upper-arm-release` with M6 XY and then M6 YX, one at a time in fresh
destinations. Check for `BOUNDED SOLVER COMPLETE`, the final committed
clock and `Terminal/Report.json` in each pilot directory. Compare both
orientations with their matching arm controls through the attained drift.
The [midpoint review](phase_release.py.md) describes the evidence and
physical connection assumptions to check before choosing a full-history model.

The direct worker has its own registered inputs, convergence checks and
research receipts. A bounded pilot covers only its simulated interval.
The standard NLTHA runner separately requires readiness approval bound to
the exact model. Keep its approval templates unchanged until that process
has the required evidence.

On a prepared study, publish the report with the
[interface review](interface_review.py.md). From `One_Metre` run:

```powershell
$py = 'D:\condaenvs\etabs_env312\python.exe'
& $py -B -m tools.kobe_recovery.m6_direct_view --material-links --short-links
& $py -B -m tools.kobe_recovery.m6_studio_inverted $nativeRunFolder
& $py -B -m tools.kobe_recovery.m6_direct_view
```

Select **Direct Kobe pilots** in the monitor or on **Linked Analysis Results**
from either verified Studio project. Use **Installed Studio** to open the
`.ospj` project. For **Portable Studio (copy path)**, press **Ctrl+O** and paste
the `.osmodel` project path. Both resolve the same published evidence,
including opening forces, wall stress repeatability, stiffness and coverage.
Refresh the results page to see a newly published snapshot.

`$nativeRunFolder` is the M6 inverted V case directory containing
`Native_Device_Assignment.json`, `Native_Assembly_And_Gravity.json` and
`Trial.json`. The publisher checks the assignment against the assembled
run and generates separate Studio geometry review projects. The new
projects display all 40 native device endpoints and their current cards.
Their frame and wall preview comes from the registered base Studio model.
The linked OpenSeesPy results supply the native nonlinear element response.

## Operating the prepared Windows study

Run from this checkout. Set the study path to the existing trusted directory. The launcher checks the interpreter, registered layouts and Studio installations, then checks for missing processes. Omit `--check` to start missing services. Omit `--queue` to run only the displays. Never run the study with assertions disabled.

```powershell
$study = Join-Path (Split-Path (Get-Location)) 'outputs\Export5_Full_Core_5s\SoilC_20261219_5s\One_Metre'
$py = 'D:\condaenvs\etabs_env312\python.exe'
& $py tools/kobe_recovery/launch.py $study --check --queue
```

The scripts beside this guide are the versioned source of the study adapters. The launcher runs the copies already staged beside the private inputs. For a new offline study stage these Python files together in its One_Metre directory. Do not overwrite an active study. This checkout alone cannot recreate proprietary data or replace the prepared study. Required inputs include the seven hash-checked Layouts, device plan and sizing workbook, matched Soil C records, ground-motion registry, modal references, project assets and the parent Run_Core, Build_Regular and Regular_M0_History drivers. The Export5_RC_Detailing folder supplies the verification and transfer adapters. paths.py checks the original mesh-grid-verified checkout. Set KOBE_WORKER_REPO to the reviewed checkout for future history workers. No running ETABS instance is needed.

| Entry point | Purpose and evidence |
|---|---|
| launch.py, paths.py | Check existing Windows services, paths and active source tree. |
| audit_all.py, participation.py, device_mass.py, modal.py | Verify layout identities and source-distributed masses. Compute undamped real modes after device replacement and separate steel CQC references. |
| queue_manager.py, history.py | Schedule Kobe XY and YX for M0 through M6, 4094 intervals of 0.01 s. Check inputs before execution, preserve terminal evidence and reserve memory. |
| recovery.py, kobe_gui.py | Show prior M0 and one-metre progress separately. Use accepted clocks, CPU, retries and receipt timestamps. Timing is provisional. Stale data and waiting cases have no reliable ETA. |
| mode_audit.py, opening_audit.py, review_modes.py | Inspect directional participation, physical intersections and floor openings. Run one isolated baseline shape audit at a time. |
| y_shapes.py, y_cuts.py, shape_report.py | Recover full nodal vectors and compare original base section actions to normalized inertia loading. The illustrated Y_Mode_Review page documents only the archived M0 reference. |
| core_patch.py, core_strip.py | Construct a matching local mesh and bracket isolated plate response with released and restrained line rotations. Check reaction balance, edge symmetry, frequencies and deflections. |

M0, M1, M3 and M5 have no FVD. M2 and M4 have 20 each and M6 has 40. The 20-device level uses eight X and twelve Y diagonals. Keep belt members steel. M6 X placements align on B–C and F–G. Source and remeshed support tags are distinct. The 32 physical supports stay fixed. The 44 legacy wall points describe the archived discretization. The one-metre study maps 23 generated base stations to physical lines and checks end coordinates. Its tied base idealization remains subject to reaction review.

## Reproduce the slab sensitivity check

From the prepared directory in a fresh worker, run `& $py core_strip.py .`. This writes Core_Slab_Convergence.csv. Run `& $py y_shapes.py M0 --refined` with available memory and a fresh Refined_Core/M0 destination. The latter rebuilds an unloaded, first-order elastic modal domain. Only this separate domain is modified. Baseline reference vectors are obtained by omitting the flag. Compare shapes and directional mass rather than assuming mode numbers persist. Use the same layout and source hashes. The production queue keeps its recorded mesh.

On every floor the central strip spans X = 8–16 m and Y = 6–12 m. The long free edges are at X = 8 and 16 m. Maintain all wall stations at X = 12 m and all existing header and wall stations on Y = 6 and 12 m. The patch replaces 48 one-metre floor panels per level with 160 quadrilaterals. The half-metre interior and free edges transition to the one-metre interfaces. Retain all 63 existing stations and add 118. Match near-grid points by unique position within the floor, leaving coordinates intact. Bilinear area integration preserves total translational mass and its first moments. Report the small change in lumped polar inertia. Added nodes follow the same floor in UX, UY and RZ. Vertical plate motion remains available.

The isolated 150 mm M45 slab uses the study seismic weight density (7.94889 kN/m²), 0.25 bending factor and zero section density. The line restraints are sensitivity cases. They are not the actual deformable building supports. The 381.547 kN check tests a distributed load, separate from full gravity 1D + 1L and NBC 105:2025 Table 5-1 seismic mass. A production remesh needs regeneration of pattern loads, mass, fingerprints, gravity verification and fresh coupled runs. Do not import these modal-only changes into a running history.

## Edge beam alternative

The assigned main beam in this export is 600 × 800 mm. Run `& $py y_shapes.py M0 --edge-beams` in a separate worker with the same free-edge reference available. Repeat the two variants for M1 to M6. The test uses 70 modes per case. The original mass audit uses 96 modes. From the prepared directory, run `& $py compare_core.py .` and `& $py compare_edges.py .`. A second argument can identify the refined folder under that directory. Compare only matching source and layout fingerprints.

edge_beams.py adds 50 members, two per floor. Each shares 13 nodes and 12 half-metre segments along the edge of the refined slab from Y = 6 to 12 m. Checks reject coincident line elements, unsupported weight policy and incompatible ULS overrides. Member stiffness follows the assembly's first-order main-beam definition with 0.35 Iy and Iz factors and the original torsion constant. The gross length convention adds 300 × 0.48 × 24.992618 = 3,598.937 kN, or 366.864 tonnes, including distributed masses at both ends of every segment. The original slab mass and 32 supports remain. Gross member weight follows the source study assumption. Review physical concrete overlap before design use.

compare_core.py matches the dominant Y shapes of the original and locally refined models. Their M0 frequencies differ by at most 0.0072%. The isolated slab check varies by at most 1.35% in its first two frequencies and 2.11% in edge deflection relative to 0.125 m panels across the two rotation assumptions and two shell types.

compare_edges.py checks each directional total with the new mass denominator. In refined M0, the 90% Y crossing changes from mode 66 to 16. The corresponding Y sway frequencies are 6.78959 and 6.75065 Hz. Their centre-displacement profiles have MAC 0.99999976. In the preceding modes, the count exceeding 99% vertical slab motion away from walls changes from 51 to 1. X still crosses at 9. At 70 modes the Y totals are 93.02647% and 93.05441%. This demonstrates a mode-ordering effect. These added beams constitute a design alternative. Their presence is unverified in the source. Do not substitute these first-order modal results for gravity or NLTHA results.

## Interpretation and limits

In the original one-metre M0, modes 41–65 concentrate over 99.9% of each mass-weighted squared displacement in vertical slab motion off the walls. Mode 66 is Y sway near 6.79 Hz. The X opening walls carry about 16.16% of first-mode Y base shear. This is a linear modal observation. It cannot identify the cause of a nonlinear rejection. Across all seven layouts 96 modes captured at least 94.28% X and 93.03% Y of project mass. No claim of 100% coverage. Combining responses after the eigenanalysis cannot increase the captured mass. Preserve CQC for the study. Grouped SRSS is a comparison of unscaled demands only.

Original M0 workers advanced beyond 1.96 s XY and 2.35 s YX after nonlinear retries. A 10 ms optional recovery branch tries smaller steps after both Newton and NewtonLineSearch exhaust iterations. It keeps the convergence test and checks rollback. Default behavior remains unchanged. A one-storey 0.24 s replay in each direction matched the prior recorder histories. A standalone 23,340-element recorder benchmark measured median times of 0.226 and 0.141 s and traced allocation peaks of 72.3 and 42.7 MiB. These figures exclude element integration and sparse solution. Full-duration convergence and engineering acceptance remain unverified.

## Saved edge-beam gravity option

The seven M0–M6 research assemblies now have matching static results in [the edge gravity workflow](edge_gravity.py.md). The separate Gravity/Gravity.html page and Gravity.csv cover five load cases per layout. Both Studio editions and the GUI share the layout-specific linked results pages. Existing solver processes and Kobe input selections keep their own model hashes.

### Reproduce from One_Metre

Use the staged scripts in this directory's private working copy with the original Layouts and Edge_Beams/M0 through M6 directories present. Set KOBE_WORKER_REPO to the reviewed checkout. Use a new output directory for each run. The worker refuses to overwrite a layout.

```powershell
$env:KOBE_WORKER_REPO = (Get-Location).Path
Push-Location $study
try {
    foreach ($n in 0..6) {
        & $py edge_gravity.py "M$n" Edge_Beams/Gravity
        if ($LASTEXITCODE) { throw "Check M$n/Failure.txt" }
    }
    & $py edge_report.py Edge_Beams/Gravity
    if ($LASTEXITCODE) { throw "Incomplete gravity checks" }
    & $py compare_edges.py . Refined_Core_04
} finally {
    Pop-Location
}
```

This run uses the project's 1 m slab, the matching refined core patch and the proposed beams. See [model derivation](edge_model.py.md) and [report checks](edge_report.py.md). The active free-edge queue stays reproducible. A future nonlinear edge run needs new demand, detailing, device and solver evidence bound to each derived model.

## References

- [NBC 105:2025, §§5.2, 7.3 and 7.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=63) covers seismic weight, modal coverage and combination.
- OpenSeesPy [modal properties](https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html), [eigenvectors](https://openseespydoc.readthedocs.io/en/latest/src/nodeEigenvector.html) and [rigid diaphragm](https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html) explain the mass and kinematic checks.
- OpenSees [Newton line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) and [displacement increment](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) document the iteration controls. A small displacement increment alone cannot demonstrate energy balance.
