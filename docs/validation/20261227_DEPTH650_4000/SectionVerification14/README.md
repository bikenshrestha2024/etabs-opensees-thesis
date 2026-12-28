# Depth650 component review after 14 intervals

[Depth650 review after 15 intervals](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/SECTION_RECHECK/README.md) · [Excel](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/SECTION_RECHECK/Depth650_P36_Cages_CHS25_M0-M6_2026-12-28.xlsx) · [Word](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/SECTION_RECHECK/Depth650_P36_Cages_CHS25_M0-M6_2026-12-28.docx). Includes both Loma Prieta directions for M0–M6, the P36 recovery benchmark, revised column cages and the effect of CHS 406.4 × 25 mm on the receiving beams.

[Excel calculations](Depth650_14_windows_P36_columns_and_braces_2026-12-28.xlsx) · [Word report](Depth650_14_windows_P36_columns_and_braces_2026-12-28.docx) · [Column observations](ColumnTrials.csv) · [Pier observations](PierTrials.csv) · [Earlier 12-window study](../SizingReview12)

This is a fixed-demand review of 14 completed ULS quick checks in [Depth650](../). It preserves the earlier report and the running models. The source code used for this review is at [15f9156b](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/15f9156b6bd39069b0ef7c9e9fde8b20aafe6b96). Additional window publications on main do not change this snapshot.

## Inverted-V geometry

Across one XY model for each layout, every one of 148 CHS pairs and 40 damper pairs meets at the beam midpoint. The 6 m bay gives a 3 m horizontal run and a 3.8 m rise, hence **4.841487 m per leg**. A corner-to-corner diagonal would be 7.102112 m. M1 braces 1232 and 1233 connect nodes 1207 and 1208 at z = 48 m to the same node 3938 at z = 51.8 m. M6 braces 1308 and 1309 meet at node 10438 at z = 99.6 m.

The CHS centreline between beam faces measures 3.376300, 3.440004 or 3.503708 m depending on the two supporting beam depths. Keep workpoint length, face distance, effective buckling length and device pin spacing distinct. See the **Inverted V** and **Leg nodes** sheets and page 6 of the Word report.

## Results and limits

| Scope | Measured or calculated | Decision |
| --- | --- | --- |
| X6 at y = 6 m, x = 6–8 m | In M6 Loma Prieta XY the plate end cut at 8.435 s gives interaction 1.90237 with all six components present. The shear check at this instant is 0.22954. | Resolve the end moment and interface before changing P36. At existing actions the 55 mm sensitivity peaks at 0.94363 at 8.455 s. |
| M5 and M6 main corners | The installed C1010 cage in M5 XY leaves its curve domain. In M6 XY the I-end ratio reaches 9.266 as the available moment drops to 605 kNm. | A 1,300 mm square section with 44Ø40 + 12Ø36 gives 0.88790 and 0.81205 for these two records. Confinement, joints, splices and redistribution remain open. |
| All 450 columns per model | 234 installed observations exceed one inside the curve domain and seven leave it. The common cage schedule has a maximum sampled ratio of 0.97258, M4 XY C985. | Treat as a candidate. The 0.40 fck comparison has a different load basis and remains independent of bar area. |
| CHS | 123 of 520 observations exceed one or both nominal force indicators. Actual fibre model E = 210 GPa, independent design E = 200 GPa. | CHS 406.4 × 25 mm clears the frozen nominal markers. A stricter movement sensitivity still reaches 1.050. Verify effective length, grade and end details. |
| ASCE and AISC | ASCE 7-22 Table 12.2-1 B.14 or D.8 depends on the complete lateral system. D.8 requires a qualifying special moment frame and the 25% check. | H6 wall qualification, load path, height eligibility, component acceptance and damping-device requirements remain open. No final section release. |

## How to reproduce the comparisons

Use the layout-specific [design digests](../Build/InstalledDesigns.csv), [published run directories](../QuickResults/Runs) and the workbook **Run hashes** tab to identify the originals. Folder keys are 01 for Loma Prieta XY M0–M6, 06 for Loma Prieta YX M0–M5 and 02 for Gorkha YX M0. Hashes and response values in this review come from completed local files, independently of when the archive appeared on GitHub.

1. For each direction open the completed run’s NONLINEAR_RC folder. Read Member_History.f32 as little-endian float32 using Member_History_Index.json. Time is column zero. Each group begins at 1 + first. Match members by identifier. Keep times, ends and components together. Column N has the opposite sign to Column_Axial_History.csv.
2. For each [bar pattern](../Frame/Nominal/DirectPull/ColumnCoordinates.csv), use [interaction and column_use](../../../../components/nbc105/rc_section_design.py) with 1,300 mm sides, M45, Fe550 and the actual storey height. Each layer has depth 650 + y and area πd²/4 in mm². Evaluate both ends of every saved state. The CSV gives the highest use for each cage. Empty values mean a force outside the curve domain, including any such excursion in a window. Take the smallest cage at least as large as the installed one with maximum use ≤ 0.98. Mirror at x = 12 and y = 9 m and carry higher demands down each line. This study target is independent of code acceptance. See **Schedule** for the 450 positions.
3. For each pier and elevation use [signed cuts](../../../../components/nonlinear_time_history/wall_coupling_checks.py). Find the peak over simultaneous V, N and M from the plate channels. The axial sign convention is compression positive. In PierTrials.csv cut, time, N, M and V correspond to peak P36 interaction. Vpeak_kN is a separate absolute envelope from Wall_Pier_Section_Forces.json. The published Steel_plates.csv use field takes the greater of the 20 ms interaction and its sampled shear ratio. The companion file separates the interaction from the accepted-step shear envelope. Blank interaction fields mean the separate axial and moment channels were missing.
4. For b in mm, N and V in kN and M in kNm, set a = 1000 N / b, c = 4 × 10⁶ |M| / b² and v = 1000 V / b. Solve s = (c + √(c² + 4a²)) / 2, then t = √(s² + 3v²) / (0.9 Fy). Include the separate shear floor |v| / (0.54 Fy). Take the greatest required thickness across all recorded states and elevations. This inverts the [project equation](../../../../components/nonlinear_time_history/wall_steel_plates.py#L226-L240). It does not describe local J2 material failure. Out-of-plane and torsional actions remain separate.
5. For each brace compare Brace_Envelopes.csv to Buckling_Braces.json and the reinforcement design. The [project movement check](../../../../components/nonlinear_time_history/buckling_braces.py#L181-L218) uses assumed expected yield of 1.1 Fy. The extra no-credit screen replaces the width ratio by max(1, ratio) in the shortening allowance. The IS strength sensitivity uses curve b, α = 0.34, γ = 1.10. CHS options apply the independent maxima to each alternative and length. The **Recalculate** tab changes the selected actions only.

## Repeats and references

Retain the repeat remarks for Loma Prieta XY M0–M5 and both M0 YX windows. Only the first six lack in-plane N and M. Keep their measured shear and the other responses. No missing value is replaced with zero. Before adopting any change, rebuild the model and verify the complete suite on a consistent basis.

[ASCE/SEI 7-22](https://doi.org/10.1061/9780784415788) · [ANSI/AISC 341-22 H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) · [ANSI/AISC 342-22 Table C3.4](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=70) · [OpenSees shell integration](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ASDShellQ4.cpp#L1880-L1942)
