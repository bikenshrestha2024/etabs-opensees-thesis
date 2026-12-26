# P28 · concurrent M1 force checks

[Source](../../../../components/nbc105/p28_window_check.py) · [Tests](../../../../tests/test_p28_window_check.py) · [Reader](p28_history.py.md)

Call `build(root, out)` after the reserve beam schedule exists. The root contains M0 through M6. The output is `REPORTS/ALL_LAYOUTS/P28_detail/Window` beside `Beam/Reserve_Beams.csv`. The Apex root is the sibling with suffix `_Apex`. Keep the original reinforcement in the motion run folders. The reader verifies motion provenance, design, completion and case identity. It only writes derived results. It cannot predict the response of altered reinforcement.

## Beam shear and torsion

The reserve schedule maps 1,750 zones onto 3,300 tags using the linear model. Join by tag and verify the beam identity because the Apex reinforcement changed the zoning. Each saved zone must reproduce its static hoop utilization before comparison.

Beam.csv gives the highest utilization over simultaneous saved samples, using V = √(Vy² + Vz²) and absolute torsion. The resultant follows the project's conservative strength screen. Its use with the major-axis effective depth does not check both axes individually. The 0.02 s member samples can miss peaks. The upper columns use independently maximized components from the native all-step envelope as an upper bound. They do not represent simultaneous forces. A difference below recorder precision can reverse the last displayed digit. The static capacity shear check stays separate.

The vectorized calculation follows the existing p28_joint_bars._hoops rule with the smaller longitudinal face area, project cover and hoop allowance, and the saved bar layers. IS 456:2000 §§40–41, Tables 19–20 give the project concrete stress and transverse steel comparison. It checks equivalent shear V + 1.6T/b using kN, kNm and metres, total stirrup area, the outer legs for torsion, and the stress cap. NBC 105:2025 Annex A §4.1.3 beam detailing remains a separate requirement. The bounds are engineering sensitivities. A design-strength comparison with one nonlinear window cannot establish a code acceptance decision.

| M1 XY ULS window | Concurrent segment flags | Upper-bound flags | Beam 331 concurrent peak |
|---|---:|---:|---:|
| R90 Chi-Chi 5.5 s | 2 | 2 | 0.647 |
| R90 Kocaeli 3.5 s | 3 | 3 | 0.704 |
| Apex Kocaeli 3.5 s | 8 | 9 | 1.199 |
| Apex Northridge 6.5 s | 12 | 14 | 1.057 |

Beam 379, tag 100825, reaches 1.827 in the Kocaeli Apex window. Hoops.csv searches the existing bar, spacing and leg catalogue without reducing any zone's reinforcement. It ranks by remaining excess then steel per length. Ten of 15 flagged zones could satisfy the fixed upper force bounds with changed ties. The other five reach the concrete stress cap at beams 287, 303, 311, 321 and 331. For 331 the bound calls for 1,054.46 mm effective depth versus 926.5 mm available. Actual concurrent actions may give less than these bounds. Recheck any proposal in the structure, including torsion anchorage, congestion, joints and confinement.

## Steel plate versus whole-pier demand

Plate.csv maps 375 cuts to 225 piers and distinguishes the measured plate force from the total force at each cut. The highest whole-pier screen must reproduce the saved limit for each pier. Plate and concrete strengths are never summed. For the critical Kocaeli Apex cut of X6_Z3.8-6.1_X10-14 at elevation 6.1 m, the 1.18 s sample records 16,388.92 kN total, including 1,738.23 kN in the steel. The plate-only envelope at that cut is 2,351.76 kN. The difference between the simultaneous total and plate includes other load paths such as links.

[American Institute of Steel Construction, ANSI/AISC 341-22 §H6.5b–c, Eq. H6-1, printed p. 9.1-126](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) gives a conditional design shear of 0.90 × 0.60 × 345 × 28 × 4,000 / 1,000 = 20,865.6 kN for the actual steel web. The project applies 1.30 as a record-mean demand factor under its ACI 318-25 Appendix A and ASCE 7-22 Eq. 16.4-1 interpretation. Here 1.30 × 16,388.92 / 20,865.6 gives **1.02109** as a window sensitivity. The equivalent thickness of 28.59 mm at fixed shear does not include the effects of changing mass or stiffness. The separate plate share cannot clear the whole-shear check. Confirm boundary members, stiffening, connector action and buckling before crediting H6-1. If §H6.5c is unmet, review §F5.5 and AISC 360 §G2 as directed in §H6.5b.

History.csv records accepted window and source identities. Summary.csv preserves both independent peak bounds and concurrent sample results. Neither table contains a completed suite or an approved reinforcement schedule.
