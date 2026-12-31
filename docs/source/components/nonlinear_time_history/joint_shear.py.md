# Shear of the beam-column joints in a nonlinear run

[Module](../../../../components/nonlinear_time_history/joint_shear.py) · [Script that calls it](../../../validation/20261231_FINAL_RUNS/check_runs.py) · [Tests](../../../../tests/test_joint_shear.py)

The linear design gives a joint the largest pull that its beam bars can have. A nonlinear run has the real forces at every saved moment, so the joint can be checked with them.

## Demand

A horizontal cut through the middle of the joint divides it. Below the cut act the lower halves of the beams and the column below. Their sum is the shear in the joint:

`V = Σ (M / z ± N / 2) − V column`

- `M` and `N` are the end moment and axial force of each beam in the direction of the check. Beams on both sides count with their signs, so sway adds and gravity cancels.
- `z` is 0.9 of the smaller effective depth, from the real bars. Side bars do not count.
- The upper end of a brace pushes on the middle of a beam and its lower end on the top of a joint, so no brace force acts below the cut.
- The highest value of all saved moments decides, for X and Y separately. A moment is saved every 0.02 s.

## Strength

`V limit = V concrete + A hoops × fy`, NBC 105:2025 Annex A §4.4.1.1, p. 70, and §4.4.1.3, p. 72. The concrete part is 1.5, 1.2 or 1.0 √fck times the joint area with beams on four, three or fewer faces, and fck is 45 MPa. Confinement adds no shear strength in the codes, so none is counted. Both parts come from the row of the same joint in the linear check.

NBC takes `1.25 fy As` as the pull for design, §4.4.1.2, p. 71. That design check stays in gravity, ESM and MRSM, where the highest joint use is 0.94.

## Proof on real runs

In M0, M3 and M5 Chi-Chi YX the pull of the beams and the shear of the column act against each other (correlation −0.995 to −0.998), as they must. The shear from the upper halves of the beams and the column above agrees with the one from below (median correlation 0.999 to 1.000). It differs only at joints with little force or with a brace on top.

A result below 1 is a screen of a short trial and no design approval. Bond of the beam bars in the joint is not part of it.
