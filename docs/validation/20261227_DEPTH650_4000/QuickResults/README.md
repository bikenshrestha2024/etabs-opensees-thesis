# Finished quick checks of the Depth650_4000 building

[Runs](Runs.csv) · [Workbook](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_QUICK_CHECKS/Record_Demands.xlsx) · [Word report](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/20261227_QUICK_CHECKS/Record_Demands.docx) · [Interval list](../Build/QuickChecks.csv)

**[List of all finished runs](Runs/README.md).** Every finished run gets its own page there, with values, checks, code clauses, figures and a link to its complete recorder output. The pages are written and pushed by the program that watches the queue, a few minutes after each run ends.

The runs are short sizing trials and no full records of NBC 105:2025 main code §9.3, printed pp. 45–48. They are no design approval.

**Horizontal bars of the wall piers.** The first reading gave 1.05 for the storey 1 pier X6_Z0-2.5_X6-8 of M0. That check left out the steel plate, and it skipped every pier above the design stress limit, 78 of 225 in M0 and 94 in M1. It now reads all piers. Where the plate alone carries the shear by the wall shear rule, a pier needs the least horizontal steel of NBC 105:2025 Annex A §5.2, p. 77 (ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, for the plate). The plate of this pier carries its shear at 0.38 of the allowed value in M0 and 0.40 in M1. Without any plate 59 piers of M0 and 75 of M1 would need more bars, up to 2.12 times the present ones. This stays visible as a side value. The rule for bars beside a plate is a project reading and goes to the supervisor.

**Columns.** The axial force of a storey 1 column reaches 1.16 times 0.40 fck Ag in M0 and 1.26 times in M1, with gravity. That limit of IS 13920:2016 §7.1, printed p. 7, is written for factored design forces, where the largest column force is 0.94 of it. A search of the text of NBC 105:2025 and of Appendix A of ACI 318-25 found no such limit for nonlinear runs, so it is a side value here. The strain of the confined core decides and stays at 0.21 of its limit.

**Steel plates.** The shear in the plate itself reaches 0.37 of 0.9 × 0.6 Fy of its area, ANSI/AISC 341-22 Eq. H6-1, printed p. 9.1-126. New runs also save the axial force and moment of the plate in every pier, which the studs, connectors and anchorage need.

**Side values.** The braces of M1 reach 1.06 of their buckling load and 1.02 of their yield load. They are meant to yield, and their shortening and extension decide. The wall shear stress reaches 1.95 times 0.62√fck of Annex A §5.2, which is a rule for the factored design shear. The project judges wall shear in nonlinear runs by ACI 318-25 Appendix A.

**Coupling beams.** 80 of 100 beams reach their full shear strength, a ratio of 1.00, because their hinges yield. The rotation decides and stays below 16 % of its limit.

**Disk space.** A run takes about 93 MB and 41 MB for each second of shaking. Compression in place leaves 63 % of it. The 131 open intervals need about 29 GB, the 14 full Northridge records of 39.96 s about 15 GB, and all eight full pairs in XY and YX about 244 GB. The ZIP of each finished run goes to the [result archive](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/tag/depth650-records-20261227).

**Full Northridge records.** They start only after all 133 intervals are finished and every deciding check is met.

Movement, drift and shear come from `BaseShear_RoofDisplacement_XY.csv` and `Building_Nonlinear_history.csv` of each run. The member checks come from [record_demands](../../../source/components/nonlinear_time_history/record_demands.py.md).
