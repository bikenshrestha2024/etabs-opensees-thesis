# P25 boundary joint sensitivities

[Python calculations](../../../../components/nbc105/p25_joints.py) · [Tests](../../../../tests/test_p25_joints.py) · [Physical sections](../../../../components/model/p25_boundary.py) · [Clause and evidence register](../../../validation/P25_BOUNDARY_CLAUSES.md)

**Decision.** All rows remain open for design. A thicker horizontal boundary element (HBE) web improves shear capacity but also raises its probable moment estimate. An intermediate Y column with two incoming beams screens below the simple strong-column criterion even before applying axial compression. Strengthening the vertical boundary elements (VBEs) helps interior ratios. It leaves end anchorage, panel zones and encasement unresolved.

## Reproduce

Run in the repository with the project Conda interpreter. Replace the output argument to retain a separate revision. The writer replaces six named CSVs inside that directory and leaves the structural models unchanged.

~~~powershell
D:/condaenvs/etabs_env312/python.exe -m pytest tests/test_p25_joints.py -q
D:/condaenvs/etabs_env312/python.exe -c "from pathlib import Path; from components.nbc105.p25_joints import write; write(Path('../outputs/Common480_SHS350x16_R90x14/REPORTS/ALL_LAYOUTS/Boundary25/Joints'))"
~~~

The common geometry provides 17 spans at each of 51 rail levels. The 867 rails have 1,734 ends. Eight X jambs and six Y intermediate columns use the JAMB section. Six BOX intersections participate in both directions. Joint counts are grouped by axis, VBE type, span and number of incoming rails. A joint with two rails has two ends. Each combination of parameters is a separate sensitivity. Adding the counts across alternative cases would duplicate the same joints. Geometry is shared by M0–M6. The calculations read no member demands from those models.

## Results and calculation basis

| File | Interpretation |
|---|---|
| Stiffness.csv | AISC 341-22 §F5.4a centreline spacing, both steel sections. Compare VBE inertia against 0.0031 t h⁴/L. Compare HBE inertia at an end with a 25 mm plate discontinuity against 0.0031 L⁴ t/h. The change at equal interior plates is zero. Peak uses are 0.4744 for VBE and 0.8995 for revised HBE. The separate 3,800 mm sensitivity loses the intermediate restraint and exceeds the VBE threshold. |
| Slenderness.csv | AISC 341-22 Table D1.1b Cases 7, 12, 13 for the primary shapes and initial HBE, including a bare-box comparison. The web floor is the lower bound across compressive axial loads for the selected case. Maximum geometric use is 0.7920. See the clause register for the filled-box limits. |
| Shear.csv | Both rail trials. AISC 360-22 §§G1–G2.1(b), I4.1(a) compare the built-up steel web against an AISC 341-22 §F5.6b estimate. Coefficient Cv1 = min(1, 1.10 √(5.34 E/Fy)/(h/tw)). Both give unity. |
| MomentRatio.csv | Revised rail. AISC 341-22 §§F5.4b and E3.4a proxy with plate actions excluded, plus separately labelled sensitivities adding web reactions to illustrate the effect of changing the shear projection. |
| VBE_Sensitivity.csv | Original cores, least steel area meeting only the chosen interior criterion, and maximum sampled sections. The thickness sweep leaves all exterior dimensions unchanged. |
| PanelZone.csv | Revised rail and each VBE scenario for I-sections only. Compare a simplified face-moment couple to AISC 360-22 §J10.6(a). The BOX needs a separate diaphragm and biaxial connection analysis. |

### Horizontal rail shear

Use mm, N and MPa internally, with moments in kN m and reactions in kN on export. The comparison assumes ASTM A572 Gr 50 plate, Fy = 345 MPa, Ry = 1.1 and E = 200,000 MPa. For the welded I-section take Mp = Fy Z and Mface = 1.1 Ry Mp. The beam-only estimate is 2 Mface / Lcf, Eq. E1-1. For a uniform 45° tensile field the vertical stress component is half of Ry Fy. Over an attached plate of thickness t and clear length Lcf, the reaction at one end of a simply supported rail is Ry Fy t Lcf / 4. Compare one such reaction with two added in the same sense. Equal actions on opposite sides can offset. Reversals, actual neighbouring plates and their boundary conditions determine the resultant. The two-panel case represents an adverse arithmetic sum.

| Web | X beam only | X plus one | X plus two | Y beam only | Y plus one | Y plus two |
|---|---:|---:|---:|---:|---:|---:|
| Initial 22 mm | 1.830 | 3.552 | 5.275 | 1.476 | 3.611 | 5.747 |
| Revised 100 mm | 0.481 | 0.860 | 1.239 | 0.388 | 0.858 | 1.328 |

These ratios divide the reaction estimate by steel web LRFD shear strength. They omit RC, gravity, collectors, torsion, force redistribution and actual joint weld paths. The initial and revised rail sections also have different flange dimensions.

### Projected moment ratios

**Only WEB_EXCLUDED_PROXY rows follow the §F5.4b exclusion of web plate effects.** For a hypothetical beam hinge at the column face, project Mface by adding V × half the VBE depth to the column centreline. Mface uses the §E1.6b(a) strength estimate as a sensitivity. Eq. E3-3 needs an independently justified Mpr from the applicable qualification route. For the column sum use Eq. E3-2 with αs = 1 and the same Pr / (Fy Ag) for each participating steel segment. The sampled fractions 0, 0.10, 0.20, 0.30 and 0.50 are hypothetical. Each alternative has its own steel Py. Equal fractions imply different absolute compression.

Give credit to both segments at interior rails, one at the top, and only the upper column at the base until the 300 mm base stub and foundation can develop the lower moment. No exception to Eq. E3-1 has been assumed. A ratio above one meets only this simplified criterion. The governing two-sided Y intermediate joint has a ratio of 0.731 without axial compression. The X two-sided box drops from 1.091 to 0.764 at 30% of steel Py.

The separate VBE sweep tries thicknesses at 5 mm intervals from the retained values to the AISC 341-22 Table A3.1(c) 100 mm ceiling. Test 208 I-sections and 13 uniform boxes. For each family choose the least steel area giving a ratio strictly above 1 at every interior joint at 30% of that core's Py. This comparison omits joint reinforcement weight and fabrication cost.

| Family | Least-area trial in mm | Interior at 30% Py | End at 30% Py | End at zero compression with 100 mm plates |
|---|---|---:|---:|---:|
| 450 × 340 I | Web 45, flanges 100 | 1.0026 | 0.5013 | 0.7650 |
| 450 × 450 box | All plates 60 | 1.0414 | 0.5207 | 1.0176 |

The 600 mm width check assumes a hypothetical 40 mm cover, D10 hoop and D28 longitudinal bar. Under AISC 360-22 §I2.1e the clear core-to-bar space needs at least 42 mm, giving 120 mm required per face. The jamb leaves 10 mm spare, the box is 45 mm short. No fabrication tolerance, diagonal bars, stud heads or bends are included. The heavier schedules have no model or as-built status.

### Joint panel shear and doubler limitations

For an I-section estimate shear as the sum of beam face moments divided by the rail flange-centroid spacing of 398 mm. This assumes a flange couple and zero column shear. Actual column shear and beam web transfer can change this estimate. Use AISC 360-22 Eqs. J10-9 and J10-10 without inelastic panel stability credit. The nominal strength is 0.6 Fy dc tw, multiplied by 1.4 − Pr/Py above 40% compression. Use ϕ = 1 at the top and base under AISC 341-22 §§F5.6b and E3.6e, and 0.90 for the interior comparison.

At the two-sided Y joint the proxy reaches 11,822.52 kN. The 45 mm web gives only 4,191.75 kN at the end for up to 40% compression. Closing the arithmetic deficit requires about 126.92 mm total effective thickness. The trial divides additional thickness equally between two doublers and rounds each up to 5 mm increments subject to Eq. E3-6 and the 6 mm minimum. This gives two 45 mm plates for the end trial. No contribution from these plates enters the reported use.

Without continuity plates, AISC 341-22 §E3.6e.3(a) requires 150 mm continuation past both beam edges. The model provides only 90 mm below the first beam and zero above the last. Review §E3.6e.3(b)(2) for doublers between engineered continuity plates. Verify load transfer to flanges, welds, bearing, access, anchorage, local instability and the foundation. An adequate total thickness cannot overcome an impossible extension detail.

The [reference register](../../../validation/P25_BOUNDARY_CLAUSES.md) identifies the reviewed printed pages of ANSI/AISC 341-22 and ANSI/AISC 360-22. This sensitivity neither changes the NBC design basis nor starts a time history.
