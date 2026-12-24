# Damped outrigger NLTHA timing check

24 December 2026 · M6 · Kobe ULS · OpenSeesPy 3.8.0 on Windows

## Running the study

Use **OpenSees Studio → Run damped-outrigger NLTHA with FVDs** in the main
GUI or **Run damped NLTHA** in the Direct OpenSeesPy dock of either
linked project. Open the project with its matching launcher so the dock
can verify the assembly. The standalone Studio Run command uses the review
model and does not execute this calculation.

1. Check the eight registered pairs and the inverted-V sizing receipt in
   **FVD sizing & motions**. Link the folder containing M0 through M6.
2. Select the motion and **Set all M0–M6 nonlinear**. Check ULS or SLS,
   the bar design, axial setting, damping and worker count. For one
   layout, clear **All linked M0–M6** on that case. Use a short trial first.
3. Set **Seconds (0 = full)** to 0 for the complete record, choose XY + YX,
   and press **Start**. A repeated submission skips matching active and
   finished full records. An interrupted nonlinear history restarts from
   gravity. CSVs alone cannot restore the committed material state.
4. Select a row for timing and use **Excel and Word report** for the
   response histories. Compare results only with matching inputs.

For a terminal preview, replace `LAYOUTS` with the local layout directory.
Remove `--dry-run` only when ready to start.

```powershell
python -m components.ui.studio_damped_nltha LAYOUTS --event Kobe --orientation BOTH --workers 2 --dry-run
python -m components.nonlinear_time_history.run_health LAYOUTS/M6 --out timing.csv
```

## What changed and what was measured

The earlier [held-beam Kobe XY comparison](20261224_NLTHA_XY_RESULTS/README.md)
contains seven 40.94 s histories. M6 spent 30,284.34 s in solution and
recovery, 3,004.95 s capturing results and 3.53 s writing the main CSV.
Recording accounted for 9.04% of measured transient time. These files
describe a different beam constraint. The revised queue separates histories
by the chosen beam axial share. A dry run of the eight pairs on the seven
local layouts found 112 distinct full jobs pending across XY and YX.

The test compared revision `d9b537e6` with the updated runner on assembly
`7f6069bc20f7`, configuration `a961edac4a53`, designed reinforcement
`52a73e852289`, 40 FVD legs, 2.5% inherent damping and beam axial share
0.00001. Both XY trials used fresh isolated sizing folders, the same
registered accelerograms, 0.005 s steps, Krylov current tangent, PARDISO,
the existing 0.00001 m research tolerance, all recorders and no automatic
report rendering. The gravity procedure and nonlinear equations were unchanged.

| M6 XY measurement | Original | Updated |
|---|---:|---:|
| Elastic static solves for 40 modes and two axes | 80 | 40 |
| Input card to saved coupling demand, s | 162.61 | 85.36 |
| Transient solve and recovery, s | 32.62 | 44.23 |
| Capture including main CSV, s | 6.05 | 8.14 |
| Accepted steps to 0.10 s | 20 | 20 |
| Rejected attempts | 0 | 0 |

The setup measurement includes input preparation and excludes nonlinear
gravity. A valid cached demand already avoids that work on later runs.
Concurrent machine load varied. The two short transients do **not** show a
speedup. Do not extrapolate the setup saving to an entire earthquake.

All 100 X, Y and governing CQC shears matched exactly. The modal mass check
passed on both axes. All 232 compared XY files were byte-identical across
the two runs (CSV, binary member histories, OUT files and wall section
forces). Both energy checks reported peak relative error about 0.083%.
This tests the first 0.10 s only. High drift, complete record response,
wall design flags and physical device capacities need independent review.

In a separate 0.05 s YX run, the old and updated energy samplers read each
of 11 states in original, updated, updated, original order. All snapshot
fields agreed exactly. The respective totals were 4.160 and 4.072 s for
22 reads each. That small difference is sensitive to machine load.
The instrumented run passed its energy check (0.3345% peak relative error).
The calculated reinforcement log still flagged 100 wall entries against
NBC rules. This speed change does not resolve those flags.

Time per requested interval includes solution, recovery, capture and the
main CSV, divided by the number of intervals. Committed subdivisions count
as accepted steps. The gravity snapshot is excluded from the step count.
The tracker reports elapsed costs separately from any live estimate.

## Basis

- Department of Urban Development and Building Construction, *NBC 105:2025,
  Seismic Design of Buildings in Nepal*, §§7.2–7.4, printed pp. 40–41.
  The [sizing solver](../source/components/model/lintel_demand_opensees.py.md)
  combines signed modes. The shared load pattern is a linear algebra
  optimization. This check excludes §7.5 scaling, accidental eccentricity,
  gravity shear and P-Delta from that isolated modal demand calculation.
- OpenSeesPy documentation, [response spectrum analysis](https://openseespydoc.readthedocs.io/en/latest/src/responseSpectrumAnalysis.html),
  [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html)
  and [reactions](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html).
  The implementation uses equivalent static modal loads. Reuse ends before
  the nonlinear analysis. Rayleigh reactions are still calculated separately.
- C.-M. Uang and V. V. Bertero (1990), “Evaluation of seismic energy in
  structures”, *Earthquake Engineering & Structural Dynamics* 19, pp. 77–90,
  [DOI 10.1002/eqe.4290190108](https://doi.org/10.1002/eqe.4290190108).
  See the [relative energy balance](../source/components/nonlinear_time_history/energy_balance.py.md).
  The timing figures and numerical checks here are project measurements.
