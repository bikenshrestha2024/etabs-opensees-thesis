# Header 829 displacement reversals

[m6_beam829.py](m6_beam829.py) isolates the Story 19 W42 header from the shared-node M6 XY assembly. The test compares three solution algorithms on exactly the same imposed motion, with and without eight adjoining slab panels. It uses the two beam halves, the vertical shear spring and six connection arms. The top elevation is 72.2 m. The model reference slip is 0.00988677 mm and the nominal shear is 1,385.077 kN.

## Recheck saved histories without a solver

From the repository root use the project environment and set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` folder. The [tests](../../tests/test_m6_beam829.py) read `Results.json` and `History.csv` from `Load_Path/Reversal829_1`, `Reversal829_2` and `Reversal829_smooth`. The tests skip the private comparisons when the case or receipts are unavailable.

```powershell
python -B -m pytest -p no:cacheprovider -q tests/test_m6_beam829.py
```

The checks rehash the histories and staged inputs, reconstruct the clocks and displacements, compare all recorded extrema and iteration totals, recompute the static vertical reaction balance, integrate signed spring work and compare matched samples. They do not run OpenSees.

## Reproduce the native trials separately

Use a fresh destination for each invocation. The commands below use a timestamped parent to preserve existing results. These commands start independent OpenSeesPy processes and wipe only their own domains. Run from the repository root so the model modules resolve correctly.

```powershell
$study = $env:M6_OPENING_ROOT
$out = Join-Path "$study/Load_Path" ("Repeat829_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
python -B -m tools.kobe_recovery.m6_beam829 "$study" "$out/Reversal829_1"
python -B -m tools.kobe_recovery.m6_beam829 "$study" "$out/Reversal829_2"
python -B -m tools.kobe_recovery.m6_beam829 "$study" "$out/Reversal829_smooth" --smooth
$env:M6_BEAM829_ARCHIVE = $out
python -B -m pytest -p no:cacheprovider -q tests/test_m6_beam829.py
Remove-Item Env:M6_BEAM829_ARCHIVE
```

The private regression checks target the archived OpenSees 3.8.0 results. Different native versions, changed model inputs or changes to solver settings may alter these results. A failed trial leaves its accepted prefix in the CSV. Read `code` and `accepted` in the JSON before interpreting a final value.

## Boundary conditions and signs

All three left jamb nodes are fixed. All three right jamb nodes move together in global Z, with their other freedoms fixed. The command passes through 0, +5, −5, +5 and 0 mm in four equal legs. Each leg lasts 0.4 s in transient runs. The static clock is a load parameter. The linear path changes velocity abruptly at each turn. The smooth path samples a half cosine within each leg. Its time series interpolates linearly between those samples.

The slab uses the staged ShellDKGQ model on the 2 m by 2 m patch. Its in-plane translations and RZ are fixed. The transient trials use translational source masses at included nodes outside the two jambs, with Newmark γ = 0.5 and β = 0.25. The static trials use LoadControl. Every case uses Transformation constraints, RCM, BandGeneral and NormDispIncr at 10⁻⁸ with a 48-iteration limit. The model starts fresh for each combination.

Spring slip is UZ at the generated second end minus UZ at node 17106. Shear is the global Z resisting action at the second end. The script integrates the average of consecutive signed shear values times the change in slip. The work includes any change in recoverable spring energy. A return to zero commanded displacement can leave nonzero slip and shear. With the slab attached, `RY_rad` records node 24291. Its zero value in the bare case is a placeholder.

## Observed completion and repeatability

Each run covers six static combinations with 10, 40 or 100 steps per leg and eight transient combinations with 40, 80, 160 or 320 steps per leg. Each algorithm receives all 14 combinations. A complete trial has code zero and four times the specified steps per leg.

| Algorithm | Linear static | Linear transient | Smooth static | Smooth transient |
| --- | ---: | ---: | ---: | ---: |
| Newton | 0/6 | 0/8 | 2/6 | 0/8 |
| NewtonLineSearch | 0/6 | 2/8 | 4/6 | 8/8 |
| Newton with `-initialThenCurrent` | 6/6 | 8/8 | 6/6 | 8/8 |

Both linear histories contain 11,021 accepted rows and have identical SHA-256 digests. The first receipt omits the later `smooth` flag. Setting its default to false gives identical receipt content. The smooth history contains 15,417 accepted rows. The maximum accepted iteration count with `-initialThenCurrent` was four. This statistic excludes failed trials' rejected iterations. Where another method also completed the same grid, its largest same-time shear difference from `-initialThenCurrent` was below 0.00002 kN.

The maximum recomputed static absolute sum of the left and right Z reactions was 5.23 × 10⁻¹² kN. The largest recorded free-force and free-moment residuals across all accepted rows were 4.23 × 10⁻⁹ kN and 1.63 × 10⁻⁹ kN·m or less. The recorded transient vertical residual subtracts the free-node inertial resultant from the jamb reaction sum. Its maximum absolute value was 5.57 × 10⁻¹² kN. The separate acceleration and inertia histories are absent, so this last quantity can only be checked against the recorded residual. The CSV also lacks the individual jamb moments needed for a global moment balance.

## Sensitivity to the time step

For completed `-initialThenCurrent` transient runs, changing from 160 to 320 steps per leg halves the time step from 0.0025 to 0.00125 s. Each coarse sample matches every second fine sample. The work change uses the coarser final value as denominator. The last column is the greatest absolute difference of signed shear at the same time.

| Path | Slab | Work at 160 (kJ) | Work at 320 (kJ) | Work change | Maximum shear difference (kN) |
| --- | --- | ---: | ---: | ---: | ---: |
| Linear | Attached | 20.541665 | 21.851207 | +6.375% | 794.77 |
| Linear | Absent | 14.600939 | 14.894624 | +2.011% | 653.18 |
| Smooth | Attached | 21.868821 | 21.875708 | +0.0315% | 45.45 |
| Smooth | Absent | 15.286805 | 15.302783 | +0.1045% | 113.52 |

In the corresponding static comparisons, increasing from 40 to 100 steps per leg changed final work by less than 0.09% in all four combinations. Matched static shear differed by less than 2 × 10⁻¹⁰ kN.

The transient differences show why small residuals and repeatable completion alone cannot establish time-step accuracy. The two prescribed paths also have different acceleration histories. Their comparison cannot isolate an algorithm effect. These local trials exclude the rest of the building, gravity preload, global damping, earthquake excitation and fluid viscous dampers. They do not establish full-record convergence, material calibration or connection capacity.


## Second-storey opening 473

On the shared-node XY model the solver accepted 2.805 s after five line-search iterations. At that step the largest translational RHS component was −106.276 kN at node 215 in global Z. Node 215 at (10, 6, 6.1) m joins the header end to confined wall 403 panels 118470 and 118471. Its residual reached −115.255 kN at 2.81 s. The simultaneous displacement increment norm was 9.81 × 10⁻⁹. [NormDispIncr](https://openseespydoc.readthedocs.io/en/latest/src/normDispIncr.html) measures the solution increment. The residual is a separate equilibrium check. The location identifies a joint to investigate. The recordings cannot apportion the residual to individual ends there.

Run the same script and study with `--opening 473` and a new output folder for each variant. Add `--smooth` for a cosine transition or `--fallback` for recovery after Newton rejects. The floor is at 7.6 m. The model checks the actual shear spring at 16867, records slab rotation at 22228, and includes the eight adjacent slab panels in the attached tests. This is a prescribed reversal, independent of the earthquake history.

| Path | Newton | Line search | Initial tangent on iteration one | Retry after Newton rejection |
| --- | ---: | ---: | ---: | ---: |
| Linear | 0/14 | 7/14 | 14/14 | 14/14 |
| Smooth | 7/14 | 12/14 | 14/14 | 14/14 |

The retry tests covered 12,000 accepted increments. Of these, 224 needed the alternate tangent. Maximum absolute free force and vertical imbalance were below 8.4 × 10⁻⁹ and 6.4 × 10⁻¹² kN respectively. With the slab attached, halving the transient step from 2.5 to 1.25 ms changed the final hinge work from 37.83045 to 37.32510 kJ on the linear path and 38.15770 to 38.18122 kJ on the smooth path. Maximum matched-time shear differences were 282.36 and 61.25 kN. Do not infer timestep independence or full-building acceptance. These checks leave the materials, geometry, 32 supports and 40-device layout of the building untouched.
