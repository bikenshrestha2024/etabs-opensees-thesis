# M5 receiver beams with no post-buckling compression credit

**Keep the 950 × 1,150 mm envelope for a steel alternative.** A closed welded box with two 90 mm flanges and two 60 mm webs cleared all the fixed-force comparisons below at all 56 receivers. This is a heavy section at 2,256 kg/m, or about 13.54 tonnes per 6 m beam before attachments. Its use would change the frame's stiffness, mass and load path. The steel section has never been installed or tested in this building model.

| CHS mm | Downward pull, kN | Horizontal force, kN | Offset case with 1,300 mm columns | Offset case with 1,400 mm columns |
|---|---:|---:|---:|---:|
| 457 × 22 | 10,176.44 | 8,034.03 | 0.92131 | 0.92262 |
| 482.6 × 21 | 10,307.87 | 8,137.79 | 0.93189 | **0.93323** |

Both rows assume zero compression in the buckled leg. Storey 13 beam 331 controls both rows. For the larger diameter and larger columns, the combined elastic stress comparison is 0.93323. The axial and flexure interaction is 0.67604. Under the same adverse offsets, the thinner 75/45 mm box reaches 1.12634 with 54 of 56 beams above one. Relying on central load application alone changes the result.

## What the saved data support

- The M5 common T1 geometry, gravity moments and elastic action envelopes come from the hash-checked Review 53 inventory. Every saved receiver axial entry in that inventory is zero. The comparison tests an independent horizontal transfer path because the zero entries cannot establish how much force actually travels through each beam.
- Review 53's B21 Gorkha XY component forces are paired at the same instant as each beam's largest downward pull. Its largest downward value was 2,650.61 kN on beam 287. These observations in `ReceiverCases54.csv` belong to the existing CHS 406.4 × 21 model. The listed horizontal components are simultaneous samples, with no claim to envelope the entire record.
- `ReceiverRC54.csv` has 224 rows for two braces, two square column sizes and 56 receivers. The tested arithmetic uses the project's 4 MPa M45 stress limit, 1.02 shear multiplier, 1.6 torsion coefficient, original gravity, 41 mm edge and an optimistic effective depth that ignores bar radius and layering. Even with this advantage, all 56 exceed unity for 1,150 mm square RC. At the largest width and depth for each span, CHS 482.6 × 21 still puts 36 above one at either column size. CHS 457 × 22 leaves 26 above with 1,300 mm columns and 36 with 1,400 mm. Increasing hoop area alone cannot remove this limit. The arithmetic uses the same reaction and torsion envelope as Review 53 and assumes unchanged forces.
- For RC the project constrains width to depth and column width, and depth to one quarter of clear span per [NBC 105:2025 Annex A §4.1.1(c)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). The shortest clear spans are 4.70 m and 4.60 m respectively. The same outside dimensions were kept for the principal steel comparison as a project constraint. Annex B §§6.1–6.2 addresses brace yielding or buckling before member failure and separate gravity plus amplified seismic axial and moment actions. The frozen envelopes lack the load decomposition and new frame response to verify those combinations.

## Why the chevron paper does not remove the zero-compression check

The supplied [Roeder et al. 2019 report](https://www.aisc.org/globalassets/aisc/research-library/190005_chevron-cbfs-roeder/aisc-frr-2019-08.pdf), printed pp. 12, 44–45 and 48–49, examines yielding beams in steel chevron frames. The tests and simulations involve specific end restraints, brace buckling and yielding mechanisms. They do not establish the restraint or residual compression of this hybrid RC outrigger. Its two projected KL/r values are 31.44 and 29.64, within the range ≤50 for which the authors reported equal beam sizes under the two methods studied. They retained axial demand when bending yields and withdrew their tentative 0.5Fy axial limit. There is no corresponding reduction in column force here.

`ReceiverLoads54.csv` lists five states per brace. Resolve the positive tension T and compression magnitude C using a 3.8 m rise, 3 m half bay and diagonal length L. Downward P = (T − C) 3.8/L and horizontal H = (T + C) 3/L. Three states use Review 53 expected strengths and respectively zero, 30% or full compression. For CHS 482.6 × 21 the full state has zero vertical imbalance but H rises to 16,275.58 kN.

- [AISC 341-22 §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) limits the post-buckling assumption to at most 30% of expected compression. For both sections the project expected compression equals expected tension after the provision's 1/0.877 factor and cap. Exception (d) therefore gives no reduction in beam demand. Zero credit is an additional project sensitivity.
- The paper's p. 12 method calculates compression as Pcre = Pye × 0.658^(Ry Fy / Fe), Fe = π² E / (KL/r)², without that 1/0.877 factor. `Research1` uses Pye and Pcre. `Research2` uses Pcre in tension and 0.3 Pcre in compression. For 482.6 × 21 these give vertical demands of 795.45 and 6,658.69 kN. They have separate rows so they cannot replace the zero case.

## Steel assumptions and scope

`ReceiverBox54.csv` has 500 rows covering two brace sizes, ten steel boxes, five brace load states and five receiver load paths. Each row reports maxima over all 56 locations at both column sizes. The governing location corresponds to the overall peak. Individual comparison maxima can occur elsewhere. `over_beams` counts unique beam IDs above unity at either column size. `ReceiverCases54.csv` gives 1,344 detailed rows for the 75/45 and 90/60 boxes with no residual compression and the full H share.

1. `Centred` assigns 0, 50 or 100% of H to one receiver path. The balance would require an independently verified second path. For CHS 482.6 × 21 with the 90/60 box, the resulting elastic interaction ratios are 0.58592, 0.62658 and 0.66803. The project assumed a 6 m simply supported centreline moment, the larger clear-span reaction, the inferred gravity line load and saved torsion. The projection takes no weight reduction from steel. It adds 1.5 times any positive line weight change.
2. `Stacked` adds the full absolute elastic moment and analysis shear envelopes at full H. This stresses the comparison by allowing double counting. It is an artificial sensitivity and carries no assertion that separated peaks coincide.
3. `Offset` adds the adverse couples for 575 mm vertical and 25 mm transverse eccentricities. They are sensitivity values, independent of any particular connection. The check adds axial force times each offset to the corresponding bending moment and its support reaction, plus P × 0.025 m in torsion. All reaction calculations use magnitudes and both tension and compression are screened.
4. The box uses full steel area, E = 200 GPa, assumed Fy = 345 MPa at each plate thickness, Poisson ratio 0.3, 0.90 resistance factors and 1.25 as a project sensitivity for Ry. [AISC 360-16 §§B4, D2, E3–E4, F7, G4, H1 and H3](https://www.aisc.org/globalassets/aisc/publications/standards/a360-16-spec-and-commentary_june-2019_linked.pdf) provides supplementary section comparisons. The unbraced length is 6 m with K = 1. Plate compactness is checked about both axes. Web shear uses clear web area and kv = 5. The code checks Lb ≤ Lp and uses gross yielding and plastic moments. The frictionless end idealization for the simple moment does not establish actual end releases. Torsional buckling uses the closed-cell estimate of J with no warping contribution. The compression amplification 1/(1 − N/Pe) gives a limited elastic sensitivity. Detailed stability analysis of the frame is still needed.
5. The supplementary elastic interaction combines extreme normal stress with peak elastic VQ/Ib web shear and closed-cell torsional shear T/(2 Am t) using von Mises stress over 0.90 Fy. This conservative combination of separated peaks is a project diagnostic. It does not predict local load introduction or warping. The HD comparisons use AISC 341-22 Table D1.1b cases 12 and 13 for major-axis flexure and compression as a stringent geometric sensitivity. AISC 341 §F2.4b continuity and lateral restraint, adjacent member loads, diaphragm transfer, cyclic response, local concentrated forces and revised drifts remain outside this arithmetic. No construction approval or system pass follows.

## Reproduction

Run from the repository with one thread and the frozen outputs tree.

```text
python -B docs/validation/20261230_REVIEW54/receiver54.py ../outputs NEW_DIRECTORY
```

The reader checks the source hashes, refuses existing result names and starts no analysis. The supplied paper SHA-256 is `c51858564ad299594e4e6902f3be803e14bce554f3366e8385ddd52faa6cb36a`.
