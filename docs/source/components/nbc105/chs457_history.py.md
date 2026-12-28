# Coupling beam rotation in the saved R84 trials

[Reader](../../../../components/nbc105/chs457_history.py) · [Tests](../../../../tests/test_chs457_history.py) · [Hinge parameters](../sections/coupling_beam_hinge.py.md) · [History inventory](p28_run_index.py.md)

The reader takes the R84 study and a separate output directory. Use `build(root, out)` or run from the repository in the project Conda environment.

```powershell
python -B -m components.nbc105.chs457_history ../outputs/Common480_SHS350x16_R84x15_P28 ../outputs/CHS457/History
```

This reads existing manifests under the study's parent directory. It does not solve a model. The folder name CHS457 labels the comparison project. None of these R84 measurements establish the response of a circular tube, a deeper beam or another outrigger location.

## Why a result can display 0.07

The M1 Kocaeli XY ULS window starting at 2.125 s has 701 accepted states over 3.5 s of a 29.99 s pair. Beam 841 above bay W42 on storey 7 provides a worked example.

| Quantity | Value | Interpretation |
|---|---:|---|
| Peak absolute shear slip | 5.113733 mm | Raw deformation envelope, local first channel |
| Clear length | 2,000 mm | Physical opening span |
| Reported rotation | 0.0025568665 rad | Slip divided by clear length, or 2.557 mrad |
| Reference rotation a | 0.035 rad | Plastic rotation at onset of softening |
| Rotation divided by a | 0.0730533 | Displays as 0.07 to two decimals, or 7.31% of a |
| Reference rotation b | 0.055 rad | End of the descending branch |
| Rotation divided by b | 0.0464885 | Separate dimensionless ratio |

The elapsed peak time is 2.13 s. The accepted-step history gives 5.11373 mm at printed precision. The comparison rejects disagreement with the saved peak beyond text precision. The report follows the existing [rotation check](../../../../components/nonlinear_time_history/wall_coupling_checks.py) and uses total slip divided by span. Its denominator comes from the plastic reference. For beam 841, a times span is also **0.070 m**. The actual positive material envelope adds the initial yield slip of 0.33405 mm to both breakpoints. Softening starts at 70.33405 mm and reaches the residual point at 110.33405 mm. The reader preserves both conventions. It applies no clipping to rotations or ratios.

A separate constant of 0.07 multiplies clear span divided by depth in the stiffness expression. The project coefficient for these 2.0 m by 1.5 m openings is 0.09333 of gross flexural rigidity. The equation and its 0.30 maximum concern stiffness. See [PEER 2017/06, Table 4-3, printed p. 4-24](https://peer.berkeley.edu/publications/2017-06) and [the implemented backbone](../../../../components/sections/coupling_beam_hinge.py).

The project uses the low-aspect-ratio diagonal-beam rows in Naish, Fry, Klemencic and Wallace (2013), Table 5, printed p. 1074, as documented in the [hinge guide](../sections/coupling_beam_hinge.py.md). The reference varies by beam. The current TESTED material reconstructs a pinched envelope with all fifteen additional unloading stiffness, displacement and strength degradation coefficients set to zero. This permits envelope softening while omitting those cumulative deterioration effects. See the [OpenSees Pinching4 parameter definitions](https://opensees.berkeley.edu/OpenSees/manuals/usermanual/1152.htm). No coupling-beam concrete fibre damage history follows from this hinge.

## Reading the five tables

- **Runs.csv** distinguishes completed short windows, verified full records, legacy evidence without a start time, failed runs and attempts lacking a receipt. A NO_COMPLETION file can be active or stale. The progress modification time is UTC. Use the issue column to spot inconsistent evidence. The largest angle and highest ratio can occur at different beams.
- **Hinges.csv** contains all 100 hinges for each usable set. HISTORY_AND_PEAK checks R84 local slip history, deformation envelope, measured span and saved checks together. PREFIX contains only complete live recorder rows up to the observed progress. PEAK_AND_SPAN checks the archived envelope with available length data. REPORTED_ANGLE preserves a legacy result without an independently recovered span. Peak times are elapsed from the window start. The history hash covers the numeric prefix, including time, in NumPy float64 format.
- **Layouts.csv** separates M0–M6 R84 attempts from older archived tables. Repeated attempts of a record are separate rows. They must not be counted as independent earthquakes.
- **Flags.csv** retains individual R84 over-limit member checks from the completed run and its own design. The side column preserves the project distinction between primary and sensitivity checks. A single short window cannot establish suite-level acceptance.
- **Damage.csv** counts observed material events for R84 beam segments, columns and wall shells. It preserves separate core and cover sample counts. Older archived storey summaries use the member-prefixed state columns. A blank field means unavailable. A yielded frame segment is not necessarily a distinct physical member.

## Snapshot limitations

The first scan covered 250 manifests on 26 December 2026. It retained 94 completed or legacy hinge tables. Two older SLS13 Kobe XY ULS sets were excluded. M0 had a failed receipt. In an incomplete M6 attempt the saved angle disagreed with the archived slip envelope. The seven historical full Kobe gates belong to the earlier SLS13 study and lack explicit record start. The highest archived ratio was 0.13070 in M3 SHS350×20 Loma Prieta. The largest angle was 0.00533555 rad in a different M1 Kocaeli half-stiffness sensitivity.

The first completed R84 Kocaeli window had 94 of 100 coupling beams at or above the project's yield screen and zero beyond the onset reference. The recorded steel-yield counts were 1,302 of 3,300 beam segments, two of 450 columns and eleven of 3,200 wall shells. No cover-loss or core-crushing event appeared in the recorded channels. Primary flags remained on brace shortening in members 1229, 1232 and 1239 and on the storey-2 X6 central pier. Consult the refreshed files for later runs.
