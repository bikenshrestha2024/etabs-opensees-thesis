# Trial 1 member review

[Excel](T1_INTERACTION.xlsx) · [Word](T1_INTERACTION.docx) · [Interval summaries](ClosedRuns.csv) · [Checks and gaps](ClosedChecks.csv) · [Reproduce](../../../../../../docs/validation/20261230_T1_INTERACTION/README.md)

**Keep building starts held.** The next comparison should retain the common Trial 1 frame and devices, with two targeted changes. The numbers below use the existing forces. They cannot establish the response after changing sections.

| Location | Installed | Proposed for comparison | M2 installed → candidate | Highest candidate across M0–M3 |
|---|---|---|---:|---:|
| Centred plate in 600 mm wall | 55 mm S1–5 and 36 above | 75 mm S1, 65 S2, 55 S3–5, 40 S6, 36 S7–25 | 1.343425 → 0.844139 | 0.885674 |
| S25 column 193 | 1,300 mm square, 20Ø36 | Same dimensions, 28Ø36 | 1.029974 → 0.765114 | 0.767110 |
| S25 column 199 | 1,300 mm square, 20Ø36 | Same dimensions, 28Ø36 | 0.999790 → 0.743605 | 0.765322¹ |

¹ See [both ends](CommonEnds.csv) for unrounded sampled results. The M2 comparison uses 276 samples. All four intervals cover 1,104 simultaneous samples and 9,060 recorded axial states per end. The largest conservative bound for either revised column is 0.876872. Independent end moment maxima bound demand at each axial value. Exceeding that bound criterion alone is inconclusive. Of 900 installed M2 column ends, 119 have bounds above one. Only 193 J crossed one in the available simultaneous samples.

## What governs

At the M2 critical cut, plate shear was −3,666.27 kN and concrete shear was −134.98 kN at 8.445 s. Ignoring shear and setting the strength factor to one still gives a reference of 1.118606. Axial force and bending govern. The [signed results](WallEvidence.csv) show one instant per layout. They do not imply a constant composite share.

The [six schedules](WallOptions.csv) and [100 storey comparisons](WallLevels.csv) retain 600 mm gross thickness and displace concrete once. The 75/60 option with 36 mm at S6 gives 0.910450 at 345 MPa. Changing only S1 to 80 mm does not help. At 335 MPa with simultaneous forces raised by 5%, S6 reaches 1.033984. Raising S2 to 65 and S6 to 40 brings the maximum to 0.993888 and adds 240.52 kN net to the installed wall. The margin is small. Both strength and force variations are study sensitivities.

This uses the project's section reference with ideal transfer. It does not measure local multiaxial strains or demonstrate physical restraint under [AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180). It provides no building or construction approval.

## What was reviewed

The [24 rows of member evidence](Coverage.csv) distinguish common T1 elastic results, M2 Loma Prieta XY and separate damper history tests. M4 and M6 have no completed common T1 building NLTHA. The [432 isolated tests](../FVD_T1/README.md) retain Cd 5,200 and α 0.4 at both levels. See [column actions](ColumnElastic.csv), [elastic receipts](ColumnEvidence.csv), [bar positions](ColumnBars.csv), [M2 bounds](ColumnEnds.csv) and [five recorded exceedances](ColumnFlags.csv).

The six new receipts cover four common Loma Prieta XY windows and two M5 Gorkha XY windows. All 126 numerical screen entries were within limits. Reference groups and coverage gaps remain visible. Each M5 has 18 screens, 11 comparisons above one and three gaps. Column 1009 I at S2 reached 1.026672 in the original and 1.298226 in L5R40. The larger receivers did not clear that comparison. Neither M5 is a common T1 result. B21 was running at publication and is excluded.

In Studio, open **Member review** for the side-by-side tables. Under **Progress and individual sizes**, double-click a completed row to see its actual checks. The two earlier Kocaeli reports remain separate. All model and queue files were left unchanged.
