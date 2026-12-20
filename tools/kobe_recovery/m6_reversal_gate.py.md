# Header 829 recovery controls

[m6_reversal_gate.py](m6_reversal_gate.py) checks archived trials from [m6_beam829.py](m6_beam829.py.md) before a separate fallback diagnostic. It runs no solver. Its sole private output is `Load_Path/FallbackPair/Controls.json`. The flag `eligible` applies to that diagnostic only.

## Run the check

Set `M6_OPENING_ROOT` to the absolute private `M6_Edge_Kobe` directory. From the repository root run

```powershell
python -B tools/kobe_recovery/m6_reversal_gate.py "$env:M6_OPENING_ROOT"
python -B -m pytest -p no:cacheprovider -q tests/test_m6_reversal_gate.py
```

The candidate `FallbackPair/Modal_96` directory must already contain its model, verified demand and cyclic summary. The check first compares these files with the actual staged XY model, native assembly, thin-floor trial and demand receipts. It checks the archived input digests, node attachment variant, native version, reference slip and nominal shear. No existing differing control receipt is replaced. A failed check exits with an error. If a prior receipt exists, a failed refresh leaves it untouched.

The four archived inputs live under `Load_Path`. The recovery histories come from the two runs of `m6_beam829.py` with `--fallback`, one with the additional `--smooth` option. At every step the driver tries ordinary Newton first. After an unsuccessful step it checks clock rollback, tries Newton with `-initialThenCurrent`, then tries NewtonLineSearch if needed. The decision column records the method that accepted the step.

| Recovery directory | Reference directory | Motion |
| --- | --- | --- |
| `Reversal829_recovery` | `Reversal829_2`, or `Reversal829_1` when the second directory is absent | Linear ramps |
| `Reversal829_recovery_smooth` | `Reversal829_smooth` | Sampled half cosines |

Only complete `initial_current` reference histories are compared. The other single-method experiments include interrupted trials and serve a separate purpose. The output's `histories` object contains exactly the two recovery CSV hashes with paths relative to `FallbackPair`. The reference history and all four receipt hashes appear in `other_evidence`.

## What passes

Each motion has six static and eight transient combinations. The static runs have 10, 40 or 100 steps per leg. The transient runs have 40, 80, 160 or 320 steps per leg. Both include the slab-attached and bare configurations. Each trial must contain four complete legs through 0, +5, −5, +5 and 0 mm. The check rejects incomplete histories, nonfinite fields, changed trial identities, incorrect decision counts, summary mismatches, shifted samples and incorrect reversal signs.

The check reconstructs cumulative spring work from signed second-end shear and the increment of relative vertical slip. The arithmetic tolerance is 10⁻¹⁰ kJ per sample. The absolute static vertical reaction sum, reported vertical residual and free-force and free-moment residuals must each be below 10⁻⁸ in kN or kN·m. The dynamic residual already subtracts inertia in the original recorder. The archived CSV lacks separate node accelerations, so a second independent inertia calculation is unavailable.

The following absolute comparison limits are local numerical checks on otherwise identical trials at the same time grid. They do not prescribe physical acceptance limits.

| Quantity | Limit | Maximum observed difference |
| --- | ---: | ---: |
| Time (s) and imposed displacement (m) | 10⁻¹⁰ each | 0 |
| Signed shear (kN) | 2 × 10⁻⁵ | 1.504 × 10⁻⁵ |
| Left and right vertical reactions (kN) | 2 × 10⁻⁵ each | 1.129 × 10⁻⁵ |
| Slip (m) | 10⁻¹¹ | 5.970 × 10⁻¹² |
| RY (rad) | 10⁻¹¹ | 2.159 × 10⁻¹³ |
| Cumulative work (kJ) | 4 × 10⁻⁹ | 3.003 × 10⁻⁹ |

All 28 archived trials completed. Ordinary Newton accepted 11,768 of 12,000 steps. The first retry accepted 185 linear-ramp and 47 smooth-path steps. No step required the final line search. The maximum recorded vertical residual in those trials was 5.273 × 10⁻¹² kN.

The comparison addresses recovery on the chosen local histories. The [time-step comparison](m6_beam829.py.md) shows that changing the grid can substantially change transient shear. The control receipt cannot establish time-step accuracy, full-building convergence, physical calibration, strength or design adequacy.
