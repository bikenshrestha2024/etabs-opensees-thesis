# M6 confined concrete compression check

**The EastControls damage model exceeds every intended confined peak by 77.9853%.** It also reaches those peaks at 52.55–69.70% greater strain. The unmodified alternative is a numerical sensitivity study. Using it as an equivalent replacement would change the strength and deformation assumptions.

## Reproduction

From the repository root in Python 3.12, use a fresh process for the native test. The script wipes the process-local domain between coupons.

```text
python -B -m tools.kobe_recovery.m6_wall_law_trial "<M6_Edge_Kobe>"
python -B -m unittest discover -s tests -p test_m6_wall_law_trial.py -v
```

The script groups 3,000 entries from `YX/Confined_Wall_Panels.json` by intended confined strength and peak strain. It checks 80 section tags against all four [east cut receipts](m6_east_controls.py.md), including the [PEER 2015/12 Appendix B.3 web tensile strength](../../components/sections/verified_source_values.py#L6548-L6559). Both controls use only two of the seven strength cards. The check extends their [input convention](m6_east_controls.py#L35-L60) to the other five. The YX, XY_02 and SharedPair/XY panel assignments had identical file hashes when checked.

All tests use E = 33,541,020 kPa, ν = 0.2, ft = 2,315.24570953 kPa and positive fc = 1,000 × the intended strength in MPa. Compression is reported as a positive magnitude. No optional damage parameter was fitted. The [native defaults](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L46-L75) are β = 0.6, Ap = 0.5, An = 2.0 and Bn = 0.75.

## Test and outputs

Each [plane-stress quad](https://openseespydoc.readthedocs.io/en/latest/src/quad.html) is a one-metre square, one metre thick. The left edge has zero X displacement and the bottom edge zero Y displacement. For X loading the right edge moves inward and the top edge is free in Y. For Y loading the top moves inward and the right edge is free in X. Both transverse displacements are solved independently. There is no axial preload, surrounding steel, concrete cover, shell bending or inertia.

Each run advances to 2.5 times the intended peak strain. The two increments are the target strain divided by 1,000 and 2,000. Newton iteration uses a 10⁻⁷ kN unbalance tolerance. Strain comes from the measured loaded-edge displacements. The summed axial force over 1 m² gives stress in kPa. The check compares all four integration-point stresses with this result and checks transverse stress, shear, lateral freedom, force balance and initial modulus. The largest absolute discrepancy in force or stress was below 2.72 × 10⁻¹⁰ in kN or kPa, respectively.

`Load_Path/Law/Trial.json` holds the native version, source hashes, 28 run summaries and the hash of `Curves.csv`. The CSV contains all 105,000 accepted strain–stress pairs. Existing files are protected. A failed run may leave a partial CSV without a receipt.

## Native 3.8.0 results

The table shows the finer X increments. The Y peaks agreed within 1.5 × 10⁻¹⁴ MPa and had identical measured peak strains. Halving the increments changed peak stress by at most 0.000003 MPa, peak strain by 0.00000965 and stress at the intended strain by 0.01766 MPa.

| Panels | Target MPa | Target strain | Measured peak MPa | Measured peak strain | Stress at target strain MPa |
|---:|---:|---:|---:|---:|---:|
| 1,380 | 59.598 | 0.008555 | 106.076 | 0.014518 | 98.794 |
| 60 | 62.556 | 0.009377 | 111.341 | 0.015237 | 104.752 |
| 1,380 | 63.189 | 0.009552 | 112.467 | 0.015389 | 106.019 |
| 20 | 63.527 | 0.009646 | 113.069 | 0.015473 | 106.687 |
| 40 | 64.819 | 0.010005 | 115.368 | 0.015793 | 109.236 |
| 60 | 65.244 | 0.010123 | 116.125 | 0.015894 | 110.074 |
| 60 | 67.767 | 0.010824 | 120.615 | 0.016512 | 115.025 |

At the intended strain the alternative already exceeds the intended peak by 65.77–69.74%. These results apply to a free-lateral, monotonically compressed matrix. They do not establish cyclic performance, biaxial confinement, device response or building capacity.

## Independent check of the strength ratio

The v3.8.0 source uses fc in the [initial compression threshold](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L117-L126). For uniaxial compression, the [equivalent stress](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L284-L294) and threshold contain the same factor. On the active compressive branch set y = √(rn/rn₀). The [damage expression and principal stress calculation](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L459-L512) give

```text
|σ| / fc = (1 − An)y + An y² exp[Bn(1 − y)]
```

With the default An and Bn, the derivative vanishes at y ≈ 1.966744638. The resulting ratio 1.779852948 agrees with all seven measured peaks. The input strength sets a threshold and the material continues to harden beyond it.
