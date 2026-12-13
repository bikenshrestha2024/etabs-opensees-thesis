# lintel_diagonal_design.py — Diagonal-reinforcement rule for the lintels

**Python source:** [components/sections/lintel_diagonal_design.py](../../../../components/sections/lintel_diagonal_design.py)
**Current Git blob SHA:** 08aa9b6912a7ad1a84d07c92e122043c7b89cd68
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Converts a given lintel design shear Vu into the code diagonal reinforcement and the hinge strength. The trigger is NBC 105:2025 Annex A 5.5.2(a) p.78 (the repository's `coupling_beam_diagonal_required`, same rule as IS 13920:2016 Cl. 10.5.2, L078): diagonal bars alone resist the actions when tau_ve > 0.1 sqrt(fck) ln/D. For the 2.0 x 1.5 x 0.6 m lintels with fck 55.8 MPa that is 0.996 MPa, about 896 kN. Above it: Asd = Vu / (1.74 fy sin alpha) (IS 13920 Cl. 10.5.2(a)), and the nominal strength used by the hinge is Vn = 2 Asd fy sin alpha = Vu / 0.87 (1.74 = 2 x 0.87). `hinge_for_demand` passes Vn to `coupling_beam_hinge.shear_hinge_backbone` (Naish 2013 Table 5).

## Explicit assumptions and known deficiencies
- **Vu and the diagonal angle alpha are inputs.** The ETABS spandrel/pier shear envelope per lintel and the bar layout are not in the repository. Nothing is designed or invented; the functions convert a demand you supply.
- The trigger can only say "diagonals required" once a real Vu is supplied; the building has not been checked against it.
- fy and alpha in examples are illustrative; no value is registered as a model input and nothing is applied to the building model.
- Per-diagonal-group area, anchorage (1.5 x development length, Cl. 10.5.3) and confinement are not checked.

## Illustration (fck 55.8, fy 500, alpha 35 degrees; examples only, not design values)
Vu 1500 kN: diagonals required, Asd 3006 mm2, Vn 1724 kN; Vu 2500 kN: Asd 5010 mm2, Vn 2874 kN; Vu 3500 kN: Vn 4023 kN, shear ratio 7.2 so the Table 5 rotations interpolate toward the high-stress row (a 0.039, b 0.059).
