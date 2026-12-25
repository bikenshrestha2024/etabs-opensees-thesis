# 07 — How the dampers are sized

**Date** 25 December 2026 · **Layouts** M0 to M6 with the [common sections](../../../docs/validation/20261225_SHS350x20_SIZES/README.md) · **Status** research output, not a design approval

[Excel file](../../../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/FVD_Sizing.xlsx) · [Word report](../../../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/FVD_Sizing.docx) · [Method](../../../docs/source/components/sections/fvd_building_sizing.py.md) · [Q&A home](../README.md)

## Q. Is the damper size right for the present buildings?

**Yes, one size passes in all three damped layouts, with elastic members: Cd = 5,200 kN(s/m)^0.4, α = 0.4 and K = 362,478 kN/m for each leg.** The nonlinear trials must still confirm it.

| Layout | Damper legs | Storeys | Design force | Use of 3,000 kN | Design stroke | Use of 125 mm |
|---|---:|---|---:|---:|---:|---:|
| M2 | 20 | 13 | 2,829 kN | 0.94 | 49 mm | 0.39 |
| M4 | 20 | 13 | 2,716 kN | 0.91 | 43 mm | 0.34 |
| M6 | 40 | 13 and 25 | 2,696 kN | 0.90 | 42 mm | 0.34 |

M0, M1, M3 and M5 have no dampers. Their response under the same earthquakes is in the reports for comparison.

![Force and stroke of every tested size](../../../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/01_Sizes_Tried.png)

## Steps

1. Take the saved model of each layout with the 32 supports, cracked members, seismic gravity and P-Delta (NBC 105:2025 §5.2, printed p. 30, and §8.1.1.3, printed p. 42).
2. Solve 96 modes and connect the dampers to them as nonlinear springs and dashpots. Structural damping is 2.5% in every mode, below the 5% cap.
3. Run the eight registered earthquake pairs over their full length with both components together, in both orientations (§9.3, printed pp. 45–48).
4. Repeat with 0.85, 1.00 and 1.15 times Cd.
5. Design force: the larger of the recorded force and 1.15 Cd (1.3 v)^0.4. Design stroke: 1.3 times the stroke plus 10 mm.
6. Choose one Cd that passes in M2, M4 and M6.

## Comments for the reviewer

| Point | Comment |
|---|---|
| Which earthquake decides | The largest of the eight, not the mean. NBC 105:2025 §9.3.3, printed p. 47, allows the mean for more than seven pairs. A damper that hits its limit loses its function, so the project keeps the largest |
| Rating of 3,000 kN and 125 mm | Project assumption. A maker must confirm it |
| Margins of 15% and 30% | Project assumptions. NBC 105:2025 has no rule for dampers |
| A larger damper | Cd 5,471 also passes with 0.99 in M2. It lowers the largest drift by less than 0.01 percentage points, so the size stays |
| Elastic members | Braces and beams that yield change the forces. The nonlinear trials use the same dampers and their state is in the reports |
| Not covered | Temperature, fatigue, pins, clevises, gusset plates and the anchorage to the beam |

## References

- Department of Urban Development and Building Construction (2025). *NBC 105:2025 Seismic Design of Buildings in Nepal*. Clauses and printed pages as above.
- Akcelyan, S., Lignos, D. G., & Hikino, T. (2018). Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading. *Soil Dynamics and Earthquake Engineering*, 113, 488–502. <https://doi.org/10.1016/j.soildyn.2018.06.021>. Damper law with a spring in series.
- Building Seismic Safety Council (2015). *NEHRP Recommended Seismic Provisions*, FEMA P-1050-1, §18.2.4.6, p. 126. <https://www.wbdg.org/FFC/DHS/fema_p_1051_pt1and2_2015.pdf#page=126>. Idea of a 30% margin on the speed.
