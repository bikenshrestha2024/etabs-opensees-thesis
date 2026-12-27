# Finished quick checks of the Depth650_4000 building

[Runs](Runs.csv) · [Workbook](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_QUICK_CHECKS/Record_Demands.xlsx) · [Word report](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_QUICK_CHECKS/Record_Demands.docx) · [Interval list](../Build/QuickChecks.csv)

State of 27 December 2026, 22:10. **2 of 133 intervals are finished.** Both are the Loma Prieta XY interval of 5.5 s. They are short sizing trials and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. They are no design approval.

| | M0 | M1 |
| --- | --- | --- |
| Top storey X, Y (mm) | 554.6, 692.8 | 523.0, 657.6 |
| Time of these peaks (s) | 4.51, 2.50 | 4.49, 2.43 |
| Storey drift X, Y (%), limit 2.5 | 0.79, 0.94 | 0.72, 0.97 |
| Base shear X, Y (MN) | 56.4, 67.0 | 56.6, 65.9 |
| Wall shear, all walls and single pier, share of ACI 318-25 §A.11.3.2.1, p. 630 | 0.65, 0.75 | 0.64, 0.75 |
| Coupling beam rotation, share of its limit | 0.16 | 0.15 |
| Highest beam shear with torsion | 0.87 | 0.83 |
| Highest brace shortening | no brace | 0.61 |
| Horizontal wall bars, plate counted | 0.37 | 0.37 |
| **Highest deciding check** | **0.87** | **0.83** |

**All deciding checks of both intervals are inside their limits.**

**Horizontal bars of the wall piers.** The first reading gave 1.05 for the storey 1 pier X6_Z0-2.5_X6-8 of M0. That check left out the steel plate, and it skipped every pier above the design stress limit, 78 of 225 in M0 and 94 in M1. It now reads all piers. Where the plate alone carries the shear by the wall shear rule, a pier needs the least horizontal steel of NBC 105:2025 Annex A §5.2, p. 77 (ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, for the plate). The plate of this pier carries its shear at 0.38 of the allowed value in M0 and 0.40 in M1. Without any plate 59 piers of M0 and 75 of M1 would need more bars, up to 2.12 times the present ones. This stays visible as a side value. The rule for bars beside a plate is a project reading and goes to the supervisor.

**Side values.** The braces of M1 reach 1.06 of their buckling load and 1.02 of their yield load. They are meant to yield, and their shortening and extension decide. The wall shear stress reaches 1.95 times 0.62√fck of Annex A §5.2, which is a rule for the factored design shear. The project judges wall shear in nonlinear runs by ACI 318-25 Appendix A.

**Coupling beams.** 80 of 100 beams reach their full shear strength, a ratio of 1.00, because their hinges yield. The rotation decides and stays below 16 % of its limit.

**Full Northridge records.** They start only after all 133 intervals are finished and every deciding check is met.

Movement, drift and shear come from `BaseShear_RoofDisplacement_XY.csv` and `Building_Nonlinear_history.csv` of each run. The member checks come from [record_demands](../../../source/components/nonlinear_time_history/record_demands.py.md).
