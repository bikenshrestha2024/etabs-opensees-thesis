# coupling_beam_hinge.py — Diagonally reinforced coupling-beam shear hinge (literature data)

**Python source:** [components/sections/coupling_beam_hinge.py](../../../../components/sections/coupling_beam_hinge.py)
**Current Git blob SHA:** 69b6c7e9830665ea6717d372f826287e5e7e92ac
**Review status:** Source content was inspected for these specific behaviors. Table 5 values were read from the rendered page 1074 of the private Naish 2013 PDF; physical validation not executed.

## What this file currently implements
Literature data and formulas for a diagonally reinforced coupling-beam shear hinge, with no OpenSees import. Elastic stiffness: PEER TBI v2.03 Table 4-3 (L046; the repository register lists flexure 0.07 ln/h EcIg capped at 0.3 and shear 0.4 EcAg) or Naish 2013 (L112) 0.15 EcIg for full scale. Post-yield: Naish 2013 Table 5 (L112, p. 1074) plastic hinge rotations a, b and residual strength ratio c for diagonally reinforced beams with ln/h <= 2.0: a 0.045, b 0.065, c 0.30 when V/(tw lw sqrt(fc')) <= 6 and a 0.035, b 0.055, c 0.30 when >= 8, interpolated between. The hinge is rigid to Vn, plateaus at Vn to a, falls to c Vn at b, then stays at c Vn.

## Strength of the concrete

Table 5 of Naish uses V/(tw lw √f'c) with the **cylinder** strength of ACI. The parameter is `fc_cylinder_mpa`, and [`hinge_for_demand`](lintel_diagonal_design.py.md) converts the cube strength of the grade. Until 31 December 2026 the cube strength stood here, see [the correction](concrete_grade.py.md#cube-or-cylinder).

## Pinching

NBC 105:2025 §9.3.1.1, printed p. 45, asks for hysteretic pinching in the nonlinear model. `hinge_material(points, pinching)` returns the OpenSees material with it.

- `TESTED` is the start value of every building run: `Pinching4` with the same strength and rotation points. The hinge unloads to 0.15 Vn on the other side of zero, then moves in a straight line to the last peak.
- The 0.15 comes from specimen P07 in Table 2, printed p. 308, of [Koh et al. 2017](https://doi.org/10.5000/EESK.2017.21.6.303) (L304). P07 is the closest test: clear span to depth 1.5 and bars at 33°. The project beams have 1.33 and 24.5° to 33°. The other five tests of the table give −0.25 to +0.30 Vn.
- The paper sets rDisp and rForce to 1.0, so the pinch point lies on the last peak. OpenSees divides by zero at exactly 1.0, so 0.99 is used. The plateau rises by 0.01 % because `Pinching4` skips a branch with zero slope.
- One full cycle takes about 13 % less energy than without pinching. Strength, bars and sizes do not change.
- No extra strength loss per cycle is added. Table 5 of Naish comes from cyclic tests and already has it.
- `NONE` is the `Hysteretic` hinge of runs before 25 December 2026. It has no pinching.
- `TRIAL` is `Hysteretic` with pinchX 0.8 and pinchY 0.2. These numbers are an [illustration](../../../validation/R90_FIXED_SECTIONS.md#pinching-control) for a sensitivity run and come from no coupling-beam test.
- The [UCLA study](https://www.acifoundation.org/Portals/12/Files/PDFs/FEMA-P695-Final-Report.pdf) (L305), pp. 58–60, uses the same hinge with other Pinching4 values for beams with span to depth 2.4 and 3.3. In the same test cycle its two diagonal-beam sets give about the same energy as the hinge without pinching, or 12 % more. P07 gives less, so it is the cautious choice.

Checked in `tests/test_coupling_hinge_pinching.py`: first loading, reloading line at three rotations, energy, and an irregular path.

## Explicit assumptions and known deficiencies
- **Vn is an input.** The [lintel design module](lintel_diagonal_design.py.md) estimates it from the selected shear demand. Installed reinforcement and its capacity remain unverified.
- The candidate assumes diagonal reinforcement. NBC 105:2025 Annex A §5.5 requires an independent earthquake stress check. The stored ETABS combinations include gravity and cannot establish that trigger.
- The Table 5 rows are for ln/h <= 2.0, which covers the 1.33 lintels, but the project ratio is outside the cited full-scale stiffness test range. Treat the stiffness transfer as a hypothesis.
- Plastic rotations a and b are chord rotations of the beam; the hinge spring displacement is rotation times ln.
- Slip/extension springs are not modelled (their effect is inside the effective stiffness).
- The optional nonlinear conversion uses this candidate backbone. It has no project calibration or acceptance in the verified source register.

[D80_FIT](../../../validation/R90_HISTORY_LINKS.md) is a separate normalized Hysteretic fit. It leaves the TESTED Pinching4 option unchanged.
