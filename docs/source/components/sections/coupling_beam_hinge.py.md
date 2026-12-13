# coupling_beam_hinge.py — Diagonally reinforced coupling-beam shear hinge (literature data)

**Python source:** [components/sections/coupling_beam_hinge.py](../../../../components/sections/coupling_beam_hinge.py)
**Current Git blob SHA:** 49dd53ac5cac31d1b87ddfd6bcec320d0bcde124
**Review status:** Source content was inspected for these specific behaviors. Table 5 values were read from the rendered page 1074 of the private Naish 2013 PDF; physical validation not executed.

## What this file currently implements
Literature data and formulas for a diagonally reinforced coupling-beam shear hinge, with no OpenSees import. Elastic stiffness: PEER TBI v2.03 Table 4-3 (L046; the repository register lists flexure 0.07 ln/h EcIg capped at 0.3 and shear 0.4 EcAg) or Naish 2013 (L112) 0.15 EcIg for full scale. Post-yield: Naish 2013 Table 5 (L112, p. 1074) plastic hinge rotations a, b and residual strength ratio c for diagonally reinforced beams with ln/h <= 2.0: a 0.045, b 0.065, c 0.30 when V/(tw lw sqrt(fc')) <= 6 and a 0.035, b 0.055, c 0.30 when >= 8, interpolated between. The hinge is rigid to Vn, plateaus at Vn to a, falls to c Vn at b, then stays at c Vn.

## Explicit assumptions and known deficiencies
- **Vn is an input.** The [lintel design module](lintel_diagonal_design.py.md) estimates it from the selected shear demand. Installed reinforcement and its capacity remain unverified.
- **Reinforcement type is stated by the user ("always diagonal, I think"), not verified.** IS 13920:2016 Cl. 10.5.2 (L078) asks for diagonal bars when tau > 0.1 sqrt(fck) ln/D; the stored demand schedule screens the trigger only.
- The Table 5 rows are for ln/h <= 2.0, which covers the 1.33 lintels, but the project ratio is outside the cited full-scale stiffness test range. Treat the stiffness transfer as a hypothesis.
- Plastic rotations a and b are chord rotations of the beam; the hinge spring displacement is rotation times ln.
- Hysteresis is the OpenSees Hysteretic model with no pinching or damage; Naish's moment-hinge model captured unloading better. Slip/extension springs are not modelled (their effect is inside the effective stiffness).
- The optional nonlinear conversion uses this candidate backbone. It has no project calibration or acceptance in the verified source register.
