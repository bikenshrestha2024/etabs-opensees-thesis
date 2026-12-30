# Review 51 damper envelopes

Run [envelope.py](envelope.py) from the checkout with Python 3.12 and a destination without existing DamperEnvelope or DamperSources CSVs. Only the standard library is needed. The script reads archived tables, verifies their SHA-256 values and writes two new tables. It never opens a worker folder, starts an analysis or changes an assignment.

```powershell
python -B -X utf8 docs/validation/20261230_REVIEW51/envelope.py ../outputs/Study51_reproduction
```

**DamperSources.csv** identifies 13 input tables by repository path, row count and digest. Eleven use REPORTS/INDEX.csv. Two use pinned historical digests from the [earlier reduced study](../20261227_NORTHRIDGE_550/Connections/FVD/README.md). The reader also accepts CRLF copies matching a pinned LF file.

**DamperEnvelope.csv** gives 21 rows with one distinct source, layout and level per row. The nominal numerical input is Cd 5,200 kN(s/m)^0.4, α 0.4 and series stiffness 362,478.461 kN/m per device, including both M6 levels. Each active level has 20 legs. A 13+25 row gives a single envelope over 40 legs, with no attribution to a particular floor.

| Source | Coverage and interpretation |
|---|---|
| T1 full | [Trial 1](../20261230_FVD_T1/README.md) uses 96 modes, elastic members and nonlinear devices. The script checks all 576 level rows for 432 runs, selects Cd 5,200 and includes the maxima from 26 refined rows for 19 runs. |
| P36 full | [Earlier P36](../20261230_FVD_M246/README.md) uses 144 selected runs and 18 half-step checks. Its M6 peak covers both levels. |
| T1 NLTHA | M2 Loma Prieta XY only, 4.355–9.855 s, 2,249 states and 20 histories. Piston speed comes from the inverse force law. Piston excursion is unavailable from the peak table. |
| P36 NLTHA | 520 leg histories in 20 distinct short intervals, seven each for M2 and M4 and six for M6. Both M6 level rows use the same six intervals. Piston travel is reconstructed from concurrent force and terminal displacement. |
| Legacy archive | The 144 older reduced cases used again in the Common550 review count once. The 1.20 sensitivity at fixed check speed reaches 3,065.51 kN in M2 under Kocaeli YX. |
| Legacy CHS406 P28 and Legacy SHS R90 | Earlier [CHS406](../CHS406_FVD.md) and R90 models use different sections. R90 takes the larger reading across both time steps. Keep these historical comparisons separate from the revised building. |

## How to read the columns

Records count earthquakes. Orientations count distinct earthquake and axis pairs. Each full-motion layout has eight pairs × two orientations × three coefficient factors (0.85, 1.00, 1.15). Refined steps check the original runs and do not increase the count. A maximum can come from either time step in T1 full and P36 full. The script corroborates T1 base envelopes before merging refinements.

Force, piston speed, piston stroke, work, terminal travel and terminal speed are independent maxima. Their events may differ. Work is the largest individual leg value where available. T1 NLTHA uses terminal work with unverified sign. Reduced T1 and reconstructed P36 use dashpot work. Blank fields indicate no comparable value in the source. A total over devices cannot substitute for individual leg work. Motion windows do not establish full-record maxima.

The [project screen](../../../components/sections/damper_sizing.py) takes the larger of the peak force and 1.15 × Cd × (1.30 × peak piston speed)^0.4. The travel comparison uses 1.30 × peak displacement in mm + 10 mm, with piston displacement for reduced runs and end-to-end travel including spring movement for building intervals. The force and one-sided travel denominators are 3,000 kN and 125 mm. WITHIN describes these two numerical limits only. The upper120 columns replace 1.15 with 1.20 at the same speed and compare force alone. This sensitivity leaves the simulated response unchanged.

The current reduced cases identify Kocaeli YX for storey 13 force, Kobe XY for storey 25 force, Northridge XY for piston travel and Gorkha XY for individual work. The earlier P36 nonlinear intervals give 2,684.40 kN on Kocaeli XY and 48.89 mm on Gorkha XY in M2. No common Trial 1 M4 or M6 building response is included. Neither a hardware rating nor whole-building acceptance follows from this comparison.
