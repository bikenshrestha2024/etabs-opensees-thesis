# Confined wall matrix fit for diagnostic replays

The [default input trial](m6_wall_law_trial.py.md) measured a 77.9853% strength excess. This independent fit matches the seven intended monotonic peaks and preserves E = 33,541.02 MPa, ν = 0.2 and ft = 2.31524571 MPa. It changes the threshold for the onset of damage and the subsequent curve. The fitted threshold falls as the intended peak increases across these cards. That is a consequence of fitting both strength and strain with this particular model family.

## Use

Run the default trial first. From the repository root use a dedicated Python 3.12 process. The native coupon helper wipes the domain between cases.

```text
python -B -m tools.kobe_recovery.m6_wall_law_calibration "<M6_Edge_Kobe>"
python -B -m unittest discover -s tests -p test_m6_wall_law_calibration.py -v
```

The script verifies the source hashes in `Load_Path/Law/Trial.json`. It writes `Calibrated.json` and `Calibrated_Curves.csv` in that directory without replacing existing receipts. The CSV records every 1% of the target strain plus the measured peak. All 210,000 steps were checked before sampling.

To use the map in a separate sensitivity study, check the case's complete `Confined_Wall_Panels.json` against `assignments_sha256`. For each saved section look up `by_section_tag[str(section_tag)]`. These 3,000 entries use **section** tags, distinct from shell element tags. Each entry gives all eight positional material inputs after the new material tag.

```text
E_kPa, nu, ft_kPa, fc_input_kPa, beta, Ap, An, Bn
```

The fourth value is the fitted positive threshold. The intended peak and exact input vector for each case are retained in `runs`. The map covers the confined matrix only. Leave explicit reinforcement, cover, thickness, wrapping and other components unchanged when isolating its effect.

## Fit

The derivation uses the [negative equivalent stress](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L284-L294), [plastic increment](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L376-L397) and [damage rule](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L459-L512) for uniaxial free-lateral compression. Let f₀ be the input threshold and y = √(rn/rn₀). In the continuous-increment limit, past the threshold,

```text
m(y) = |σ| / f₀ = (1 − An)y + An y² exp[Bn(1 − y)]
s(y) = E |ε| / f₀ = 1 + (y² − 1) / (1 − β)
```

Keep β = 0.6, Ap = 0.5 and An = 2. For each trial Bn solve m′(y) = 0 on [1, 2/Bn]. Bisect Bn in [0.5, 0.99] until s(y)/m(y) equals E·εcc/fcc using consistent units and positive magnitudes. Set f₀ = fcc/m(y). The interval brackets these seven cards. It is a numerical search choice. The optional `bn_bounds` argument allows other diagnostic intervals within [0.5, 1.5).

## Native checks

Each matrix was tested in the [free-lateral unit quad](m6_wall_law_trial.py.md) separately in X and Y. The two increment sizes divide εcc by 2,000 and 4,000. At the finer spacing the maximum strength discrepancy was 0.000000245% and the largest peak strain discrepancy was one increment, 0.025% of εcc. X and Y peaks matched. Initial slopes matched the input modulus to within 0.000002 kPa. All 28 curves stayed positive, rose to a single peak and softened monotonically to 2.5 εcc.

| Target MPa | Threshold MPa | Bn | Target strain | Fine peak strain | Stress at 2.5 εcc / fcc |
|---:|---:|---:|---:|---:|---:|
| 59.598 | 31.0217 | 0.714171 | 0.008555 | 0.008553 | 0.5929 |
| 62.556 | 30.0794 | 0.680173 | 0.009377 | 0.009374 | 0.5880 |
| 63.189 | 29.8756 | 0.673310 | 0.009552 | 0.009552 | 0.5872 |
| 63.527 | 29.7664 | 0.669694 | 0.009646 | 0.009646 | 0.5868 |
| 64.819 | 29.3481 | 0.656215 | 0.010005 | 0.010005 | 0.5854 |
| 65.244 | 29.2102 | 0.651894 | 0.010123 | 0.010123 | 0.5850 |
| 67.767 | 28.3904 | 0.627287 | 0.010824 | 0.010824 | 0.5831 |

The targets are inherited trial assumptions. The sampled softening interval is a numerical observation. No project post-peak strain, cyclic unloading, simultaneous biaxial loading, crack shear transfer, mesh objectivity or whole-building performance has been validated by this fit.
