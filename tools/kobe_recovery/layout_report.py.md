# Paired earthquake study and current Mesh check

[Batch sessions](layout_batch.py.md) · [Mesh check](layout_mesh_view.py.md) · [Numerical model](layout_kernel.py.md) · [Inputs and outputs](layout_screen.py.md) · [Damping](layout_damping.py.md) · [Sizing](layout_sizing.py.md) · [Replay](layout_replay.py.md) · [Desktop and Studio](m6_direct_view.py.md)

## What the comparison supports

This is an elastic structural screen with nonlinear viscous links. The seven models use the same 1 m floor field with local refinement, 100 shared-node openings and 32 physical foundations. M6 gives the lowest worst-axis roof displacement and centre drift over the two Kobe assignments at the common nominal coefficient. The comparative screen cannot rank nonlinear damage or validate base shear. The two archived M6 tower attempts stopped before the full 40.94 s record. The older 99.28 MPa response and 45 MPa sensitivity are superseded by the [cube-grade trial](m6_fitted_kobe.py.md). The 45 MPa cube specification gives an assumed 36 MPa unconfined cylinder basis. None of these nonlinear assignments changes the elastic screening series. See the [material register](m6_material_register.py.md) and [joint test](m6_joint_speed.py.md).

The numbers below are separate largest component magnitudes across both assignments. They do not represent simultaneous vectors. The all-event scope includes the two sensitivities. No additional spectral factor was applied.

| Layout | Kobe roof mm | Kobe drift % | Eight roof mm | Eight drift % |
|---|---:|---:|---:|---:|
| M0 | 796.82 | 1.0428 | 938.60 | 1.2301 |
| M2 | 621.59 | 0.8118 | 695.24 | 0.9289 |
| M4 | 678.55 | 0.8689 | 694.46 | 0.8848 |
| M6 | 581.96 | 0.7934 | 587.25 | 0.8263 |

All 112 full common-duration screens have two time resolutions. The largest nominal refinement change was 0.0336%. The seven basis times sum to 19.23 min. Primary case workers recorded 3.81 min combined, including nominal checks, coefficient bounds and the mixed source trial where applicable. Separate 5,000 coefficient runs, startup, interrupted work, replay and publication are outside those timers. They measure this reduced calculation only. Testing all 160 terminal-motion histories with OpenSeesPy gave a maximum force-history difference of 0.00408% of each reference link peak under prescribed motion. That is a constitutive check.

## Inspect the latest workspace

Use the batch environment. The complete study writes `Layouts_Study/Comparison.html`. Open **Mesh check** there or use the toolbar in the new [desktop viewer](m6_direct_view.py.md). From the private One_Metre directory, the publication commands are

```powershell
python -B -m tools.kobe_recovery.layout_report
python -B -m tools.kobe_recovery.m6_response_watch --link-studios
python -B -m tools.kobe_recovery.m6_direct_view --material-links --short-links
```

The report reads the source manifest and every completed case, tests the 25 signed storey differences against the floor displacements, checks peak reproduction, and verifies each available native replay against its input and output hashes. It publishes all 112 cases, 2,800 storey rows, 336 coefficient trials and the force and travel envelopes. Reuse the same directory only with unchanged inputs. A separate study root does not inherit the registered M6 mesh automatically. Keep the Plots and Runs directories next to the page. Changing the selector loads the matching local history script. Use CSV or NPZ for full precision.

## Limits of the nonlinear comparison

Direct and the screen share 346 time stations per assignment from zero to 3.45 s. History comparisons remove intermediate cutbacks from the Direct side without interpolating. The M6 X base-shear screen overstates the Direct peaks by 105.3% in XY and 79.5% in YX. The largest roof peak discrepancy is 14.4%. In the full Kobe projection all 200 opening and assignment checks exceed a provisional plateau at some point. The largest ratio is 4.16 at opening 836 on storey 12 under XY. This flags the linear opening assumption and provisional capacities for nonlinear review. The supplied plateaus derive from trial detailing. They do not establish failure.

The [new retry profile](m6_direct_trial.py.md) is opt-in. Previous accepted full steps took at most six iterations, while smaller steps sometimes needed 24. Seven iterations on 10 ms attempts would have avoided about 23–25% of historical outer iterations only if the accepted path remained the same. The measured 30.1% Krylov speed gain concerns the small fitted-wall cut. Neither number predicts full-tower runtime. A seven-day campaign at eight hours per day and two workers requires an average below 7.04 wall seconds per 10 ms per worker for Kobe alone before setup. The previous workers exceeded this rate. The batch resumes between independent screens. Cold restarts of the nonlinear solver require replay from gravity.

## Software references

The GUI links the supplied OpenSeesPy command groups under **Model and sources**. Version 3.8.0 was observed in the worker receipts. The hosted documentation identifies its own version. The references guide command interpretation, not project values. Compare [material commands](https://openseespydoc.readthedocs.io/en/latest/src/ndMaterial.html#standard-models), [beam integration](https://openseespydoc.readthedocs.io/en/latest/src/beamIntegration.html), [analysis](https://openseespydoc.readthedocs.io/en/latest/src/analysiscmds.html), [output](https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html) and [NormDispIncr §5.4.2](https://openseespydoc.readthedocs.io/en/latest/src/normDispIncr.html) against the exact local receipts. Location checks, an energy balance and a small displacement correction cannot replace a local equilibrium check.
