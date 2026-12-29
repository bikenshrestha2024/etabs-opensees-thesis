# Coupling beams | Review 39

**Test candidate only. Keep new runs paused.** Revised.csv contains the preferred comparison. It keeps 600 mm width, M45 concrete and 2,000 mm clear span. Angles are measured from horizontal. Each diagonal receives the indicated number of Fe500 bars. All 100 headers per layout and all seven layouts are included.

| Storeys | Depth mm | Bars each way | Angle | Closed groups of 4 | ESM ULS | MRSM ULS | Signed / bound at 0.87 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1–10 | 1,800 | 20Ø36 | 23.2° | 5 | 0.627 | 0.613 | 0.936 / 0.943 |
| 11–17 | 1,700 | 16Ø36 | 24.8° | 4 | 0.530 | 0.477 | 0.810 / 0.872 |
| 18–24 | 1,500 | 12Ø36 | 24.5° | 3 | 0.503 | 0.441 | 0.836 / 0.840 |
| 25 | 1,600 | 12Ø36 | 10.0° | 3 | 0.659 | 0.570 | 0.905 / 0.906 |

## What changed

Review 38 missed the signed binary records. The CSV saves only shear and slip, but Member_History.f32 stores seven synchronized coupling channels. I checked the recorded column mapping, IDs, 2 m spans, SHA-256 hashes, times and component envelopes. The 42 P36 intervals supply 12,117 signed snapshots at nominal 0.02 s spacing, or 1,211,700 beam states. These cover a subset of 101,463 accepted states. Missing intermediate states remain bounded using the separate native envelopes.

At 37.935 s in M5 Chi-Chi YX, storey 6 beam 469 carried signed V = +5,100.704 kN, N = −2,828.390 kN and M = +194.955 kN·m at midspan. This is the governing sample for both the P36 cage (1.322013 nominal) and the revised group sizes (0.814080 nominal, 0.935725 at design-strength sensitivity). The independent upper bound at the revised size is 0.943382 at design-strength sensitivity, governed by M5 Loma Prieta XY beam 592. Increasing the forces by 5% gives 0.990551. The small remaining margin does not bound the response of a changed building.

## Basis of the comparison

[NBC 105:2025 Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=101) requires evaluation of diagonal steel for the short RC headers. For A in mm² in one diagonal and fy in MPa, nominal projections in kN are Vn = 2 A fy sin θ / 1000 and Nn = 2 A fy cos θ / 1000. The code shear expression uses 0.87 Vn. For screening, take max(|V|, 2|Mend|/L) / Vn + |N| / Nn. This is an engineering sensitivity to axial load and flexure, not a prescribed code interaction equation. Divide by 0.87 for the design-strength sensitivity only. Every test angle includes ±0.1°. This tolerance tests geometry and demand numerically and is not a fabrication allowance.

* **Linear.** The 343 archived Preview50 combinations yield 35,000 paired case and face records across gravity, ESM and MRSM. These retain independent maxima within each sign pair, including CQC bounds. They use the 0.87 divisor. SLS force comparisons say nothing about crack width or deflection.
* **Nonlinear.** The signed moment proxy uses midspan M ± VL/2 for each accepted sample saved in the binary file. This assumes a symmetric midspan cut with no distributed action on the half span. The larger absolute moment gives |V| + 2|M|/L in the numerator. The separate all-step maximum of each component gives a conservative bound on that proxy. Actual end responses, distributed inertial and gravity loads, out-of-plane shear, torsion and local transfer remain to be checked. These are P36 interval forces, with no common U55 demand set.
* **Interpretation.** Retaining 1,500 mm depth everywhere with segregated cages reduces the ESM bound to 0.998542, but the signed nonlinear proxy remains 1.303774 at nominal strength. The 1,700 mm trial brings the nominal bound to 0.984885 but gives 1.132052 at 0.87. The deeper trial with 1,500 mm roof reaches 0.989252 at 0.87 and 1.038715 for +5% force. The revised roof removes this sensitivity. The published all-step yield and rotation checks remain separate. None of these proxies certifies nonlinear acceptance.

## Confinement and development

The proposed arrangement separates each four-bar group into its own 136 × 136 mm closed link with four Ø36 corner bars at 72 mm centres. Stack groups normal to the diagonal with 22 mm clear between groups. At Ø12 and 32 mm pitch the straight runs leave 20 mm clear along a diagonal, replacing the previous staggered 3 mm intersection. For each group, an assumed inside bend diameter of four link diameters has a 4 mm total allowance at corners. Check actual bend radii and steel certification. The [NBC transverse rules](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88) call for 135° closures with 72 mm returns for Ø12. Those returns and staggered closures have not been routed. The straight-run clearance is not a universal gap within the cage.

Links.csv spans 25 diameter and pitch pairs. Under the [§4.3 rectangular confinement equation](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=91) using M45, Fe500, 40 mm surrounding cover, h = 136 mm and the individual group area, Ash = 107.34 mm² versus 113.10 mm² for Ø12. The alternative envelope core calculation uses the entire group stack. These applications of column provisions to separate diagonal groups require engineering confirmation. Ø10 at the same pitch produces 1.376 utilization. Larger diameters at that pitch eat into the 20 mm gap. Check placement tolerances, clear aggregate passage, concrete consolidation and confinement continuity.

[Table 4.3 and §4.4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) give 36 bar diameters of straight tension development for Fe500 in M45. The coupling multiplier gives 54 diameters, or 1,944 mm along each Ø36 bar. No extrapolation to Fe550 was used. Check [§§2.1–2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81) against mill certificates.

For each group stack of height H, the illustrative outer pier limit allows 2 m from the face, less 1.5 Ld cos θ and H sin θ / 2. The smallest end reserve is 46.09 mm at the roof, just 6.09 mm beyond the assumed 40 mm cover. At the upper face of the roof the remaining depth after projection of the sloped anchorage is 51.40 mm. A lower-storey 16Ø40 alternative at 19.5° protrudes 146.64 mm beyond the 2 m limit using this check. Straight geometric fit does not prove bond or joint capacity.

One diagonal per concrete skin leaves a 272.5 mm strip on each side of the 55 mm plate. Assuming 40 mm cover, a 12 mm wall hoop and one 32 mm curtain bar, the ideal gap on each side of the centred group is 26.25 mm. The resulting diagonal axes are 243.5 mm apart transversely. Check eccentric force transfer, anchorage through wall vertical bars and confinement zones, concrete struts, header end nodes, studs and welds, slab crossings, opening trim and shear planes under §5.6. No plate contribution was credited to the RC header. [Naish and colleagues](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51686160&m=details) studied alternate confinement in scaled specimens. [Axial restraint experiments](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51744395&m=details) address a different aspect ratio. Neither validates this exact arrangement.

## Before any release

The revised low-storey gross rectangular inertia increases by 72.8% and area by 20%. The combined projected diagonal area at midspan is about 4.10% of the gross lower header, before trim reinforcement. This is a congestion indicator. Check actual longitudinal detailing and reinforcement limits by face. Holding the floor tops fixed would leave as little as 2.1 m nominal geometric opening at storey 13 before finishes. Rebuild the openings, wall mesh, mass, hinge properties and boundary load transfer. Re-evaluate all layouts with matched actions and record simultaneous signed forces at both ends through every accepted state. The archive alone cannot provide those changed demands.

## Reproduction

Run audit.py from the repository root using Python with NumPy and, on Windows, psutil. Each command reads only existing local files. A fresh output folder is recommended. Existing results are compared byte for byte.

```
python ../outputs/Study39/Coupling/audit.py ../outputs DEST
python ../outputs/Study39/Coupling/audit.py ../outputs DEST --deeper
python ../outputs/Study39/Coupling/audit.py ../outputs DEST --roof
```

Summary.csv, Geometry.csv, Links.csv and Intervals.csv cover the initial options. Deeper.csv retains the first 1,800 mm option and Revised.csv contains the replacement roof. The corresponding interval files report nominal ratios. Rows in Signed.csv.gz and the Deeper and Roof files store the governing signed snapshot per beam-window for each alternative. The sampled_NV field peaks independently of the recorded NVM witness. Linear files retain the worst row per floor, method and layout. Storeys 1–24 are identical between the last two alternatives and are stored once, in the Deeper files. The changed roof alone is in RoofSigned.csv.gz and RoofLinear.csv.gz. No queue, solver or model edits were made.
