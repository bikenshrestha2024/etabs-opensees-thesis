# Coupling beams in M5 Kocaeli XY

The completed L5R40 diagnostic covers 2.125–9.625 s. All 100 assigned beams are 600 × 1,500 mm with 2,000 mm clear span, M45 concrete and Fe550 bars. The run used tested pinching and the hinge stiffness factor 20. Hinge rotation stayed within the assigned plateaus. **83 beams exceeded the diagonal design comparison at synchronized samples.** A yielding hinge and a strength comparison answer different questions.

| Assigned comparison | Largest ratio | Object | Count above 1 |
| --- | ---: | ---: | ---: |
| Elastic 96-mode CQC shear / design | 0.630407 | 844 | 0 |
| Hinge shear / nominal | 1.000025 | 593 | 77 |
| Hinge shear / design | 1.149454 | 593 | 81 |
| Rotation / plateau | 0.252176 | 593 | 0 |
| Gross shear stress / project coupling limit | 1.338312 | 593 | 60 |
| Sampled diagonal demand / nominal | 1.236196 | 463 | 80 |
| Sampled diagonal demand / design | 1.420915 | 463 | 83 |
| Upper bound / design | 1.423463 | 463 | 86 |

Object 593 on storey 5 reached 5,100.697 kN absolute shear and 17.652 mm absolute slip. The slip magnitude divided by span gives 0.008826 rad against its 0.035 rad plateau. The project classifies 77 hinges as yielded at 0.999 of nominal or above. Small shear overshoots at nominal are visible at full precision. Object 463 on storey 12 governed the simultaneous diagonal comparison at 4.325 s. Objects 576, 826 and 584 each have an upper bound over one while every recorded simultaneous sample stays below one. Their exact between-sample maxima remain open.

## Data and calculation

HeaderSources.csv pins the completed run, model identity, reinforcement, header strengths, assignments, clocks and recorder inputs. Header.csv lists each object, its hinge tag, opening, peak times, signed simultaneous forces, and separate candidate comparisons. HeaderSummary.csv gives counts and unrounded maxima. Times are seconds from the start of the motion. State zero is the gravity state at the start of this window.

The signed shear and slip series for all 100 beams match the 3,161 accepted states of the base recorder. The 376 simultaneous samples at 0.02 s use the member history index and agree with the full shear and slip series to within 0.000245 kN and 9.25 × 10⁻¹⁰ m respectively. The script checks both signs of the native spring envelopes, tag order, force and slip ranges, model hashes, the 96 modal solves and at least 90% participating mass on each axis.

For each signed sample, reconstruct face moments as Mmid ± V L/2 per report_tables.py, function _coupling. Use the larger absolute face moment to compute Veq = max(|V|, 2|Mface|/L). For L in m and M in kN m, this gives |V| + 2|Mmid|/L in kN. With angle θ and one diagonal group area A in mm², nominal shear is 2 × 0.55 × A × sin θ in kN. Design shear is 0.87 times nominal. The diagonal design ratio follows Study42/Components/check42.py and rc_section_design.diagonal_steel_mm2.

    ratio = 1000 × (Veq / sin θ + |N| / cos θ) / (1.74 × 550 × A)

The upper bound substitutes independent peak magnitudes increased by one part per million for rounded recorder output. It is a conservative bound on this expression. It has no physical time stamp. Torsion and out-of-plane forces are retained as separate magnitudes and their resistances remain unchecked.

## Separate Wall46 sensitivity

| Storeys | Width × depth, mm | Bars per diagonal | Angle | Height less depth, mm |
| --- | --- | --- | --- | --- |
| 1–12 | 700 × 1,900 | 14 D36 | 31° | 2,100 |
| 13 | 700 × 1,600 | 12 D36 | 26° | 2,200 |
| 14–25 | 650 × 1,600 | 12 D36 | 26° | 2,400 except 2,200 at 25 |

This sensitivity holds the original forces, span and material grades fixed. The widths follow the adjacent Wall46 X walls. The fit calculation allows for adjacent plates of 80 mm on storeys 1–3, 55 mm at 4–5 and 36 mm above. It uses a 92 mm face allowance and 36 mm gap to the plate. It explicitly tests D36 beyond the default bar list. The project's diagonal_groups function fits two bars across and seven or six deep with two overlapping sets of D16 hoops at 50 mm. No steel plate is added to the header.

The largest sampled ratio is 0.870078 and the upper bound is 0.918395, both on object 351. The peak bound on Veq divided by gross area reaches 0.930682 of the project's coupling limit and 0.947618 of the separate 0.62√45 MPa wall stress reference on object 470. The wall comparison is an additional stress reference only.

Only the assigned model produced forces. The alternative changes opening heights, mass, stiffness, hinge strength and wall actions. Rebuild the geometry and hinge parameters and rerun the matched model to evaluate its response. No rotation, force redistribution or system pass has been demonstrated for this alternative.

## Reproduction

From the main repository, use the completed local Study42 inputs and the Study46/Hinges folder. Assertions must be enabled. The four tests cover reversals, independent extrema, resistance factors and geometry. The second command verifies all three CSVs byte for byte. Omitting the check flag creates missing tables and compares existing ones.

```powershell
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Hinges/test_headers46.py
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Hinges/headers46.py --check
```
