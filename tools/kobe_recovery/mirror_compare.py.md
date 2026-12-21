# Mirrored single diagonals in opposing bays

[Driver](mirror_compare.py) · [Coordinates and slopes](diagonal_screen.py.md) · [Sizing rules](diagonal_rating.py.md) · [Inverted V](inverted_design.py.md) · [Numerical model](layout_kernel.py.md)

Each 6 m × 3.8 m damper bay carries one double-acting diagonal. In X, inward means the upper pin lies closer to the core on grids 3 and 4, from B up to C (/) and from G up to F (\\). Outward reverses both. Y uses the same plan-centre rule. SingleXY means X inward and Y outward. SingleYX reverses both. Every layout runs in both earthquake component orders. Steel X braces remain in their own bays.

## Run and verify

Use a clean private One_Metre working directory with the checked modal bases, M6 apex projections, source model data, registered record pairs and repository on PYTHONPATH. Keep the first two commands in separate processes with one numerical thread per process. They can run sequentially or concurrently. A new trial requires a fresh destination. Publish after both finish.

```powershell
$env:MKL_NUM_THREADS = $env:OPENBLAS_NUM_THREADS = $env:OMP_NUM_THREADS = $env:NUMBA_NUM_THREADS = '1'
python -B -m tools.kobe_recovery.mirror_compare first
python -B -m tools.kobe_recovery.mirror_compare second
python -B -m tools.kobe_recovery.mirror_compare publish
```

Open `Joint_Review/Consistency/NodePhases/Mirrored/index.html`. Each row links to geometry, the nominal work points and hashes in Trial.json and three CSV files of per-history peaks. Summary.csv adds nominal roof displacement in mm, absolute roof acceleration in m/s² and modal base shear in kN. Peaks may occur at different times. The viewer shows geometry independently of the trial coefficient. No device selections are written into tower inputs.

The optional `--previous` flag on all three commands reproduces the earlier C = 5,471 single units and one M6 inverted control at C = 2,735.5 per leg, with separate Previous.csv and Previous.html files. The regular run stores its trial folders under Mirrored/Common.

Publication checks source and record identities, basis and solver file digests, output hashes, full motion coverage, coefficient consistency, step refinement and energy imbalance. The M6 midpoint control must match the full-bay source plan and all common modal arrays exactly before changing the axial projection. Each history uses internal step sizes of 2.5 and 1.25 ms in separate runs. Peak changes must be at most 0.5% and relative energy imbalance below 0.1%. The responses use the finer pass.

## Research comparison

The 576 histories cover 12 alternatives × eight earthquakes × two assignments × three C multipliers (0.85, 1 and 1.15). The common C is 5,200 kN·(s/m)^0.4 per leg, K is 362,478.461 kN/m per leg and the velocity exponent is 0.4. The active inverted V has two legs per bay. With one leg per bay the summed C and number of springs are halved. This is a comparison at equal device specification, with different numbers of units.

The following observed ranges are per leg. The last column applies the supplemental speed test used for the [common device schedule](inverted_design.py.md) to every model and pattern.

| Layout | Nominal peak drift across the suite (%) | Force bound (kN) | Speed test (kN) |
|---|---:|---:|---:|
| M2 | 1.05080–1.05630 | 2960.70–3036.11 | 3288.30–3372.05 |
| M4 | 1.04645–1.05270 | 2713.50–2770.04 | 3013.75–3076.55 |
| M6 | 0.92793–0.93147 | 2819.47–2841.07 | 3131.45–3155.44 |

All four M6 singles remain within the unamplified force screen. Across all three models each single exceeds 3,000 kN with the supplemental 30% piston speed increase. This sensitivity calculation leaves the original earthquake motions and computed drift histories unchanged. At M6 the X-outward and Y-inward pattern has the lowest suite drift of the four singles, within 0.00015 percentage points of the all-inward variant. These are effectively tied. The selected inverted V schedule remains in force.

The force bound is the larger of the peak link force and 1.15 C times the maximum absolute piston speed raised to 0.4, pooling all three sweeps. The speed test repeats this calculation with 1.30 times that peak speed. Limits, allowance, coefficient and spread are [project screening assumptions](layout_sizing.py.md). The 96-mode elastic superstructure and nonlinear devices support relative comparisons. Actual support stiffness, beam and joint resistance, local wall equilibrium and nonlinear tower demand need separate checks.

## Technical references

- D. Lee and D. P. Taylor (2001), [Viscous damper development and future trends](https://doi.org/10.1002/tal.188), vol. 10(5), pp. 311–320. The [author copy, PDF p. 5](https://www.taylordevices.com/wp-content/uploads/65-Viscous-Damper-Dev.pdf#page=5) describes the diagonal in §6.2 referring to Fig. 8 and two damped chevron legs in §6.3 referring to Fig. 9. These support the installation concepts.
- [OpenSeesPy, ViscousDamper Material §4.14.5.4](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) defines K_el for combined brace and device flexibility. The modal kernel independently integrates the equivalent series law. Its internal energy check cannot certify the connections.
