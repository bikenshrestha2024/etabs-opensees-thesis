# compute_concrete_parameter_sensitivities.py — source documentation

**Python source:** [tools/compute_concrete_parameter_sensitivities.py](../../../tools/compute_concrete_parameter_sensitivities.py)
**Output:** [docs/validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md](../../validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md) and `.json`

## What it does
Quantifies three open rows of the concrete parameter register. [REF L046 PEER TBI 2017 Table 4-2] [REF L072 Niroomandi et al. 2016] [REF L071 WCEE-14 paper] [REF L077 IS 1786:2008] [REF L078 IS 13920]
- C08: confined ultimate strain eps_cu for hoop ultimate strain 0.05, 0.06 (default) and 0.10, at k = 0.6 and 1.4, for both repo column sections on the 24 MPa and primer bases.
- C03: nominal against expected strength (factor 1.3 from PEER TBI Table 4-2): confined strength, eps_cc, eps_cu, Concrete01 tangent ratio, and first-yield EI/(Ec Ig) at the real median and 90th percentile axial loads.
- C12: parametric Mander estimate for a boundary element of the M45, 600 mm building wall (f'co = 0.8 x 45 = 36 MPa) with three assumed hoop detailings, compared with the PEER 2015/12 B.3 confined card ratios.

## Limits
Section and material calculations only. The wall boundary detailing is not in the repository, so the wall cases are assumptions, not a design or an NBC 105:2025 / IS 13920 check, and nothing is applied to the building model. The 1.3 factor is a recommendation, not the project baseline. Hoop strain 0.06 is a secondary-source design value; coupon data supersede it. Not native acceptance.

[Module documentation index](../00_SOURCE_GUIDE_INDEX.md)
