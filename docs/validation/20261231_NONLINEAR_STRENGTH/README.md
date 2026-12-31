# Finished Trial 3 runs against the real strength of the members

On 31 December 2026 the user asked for every factor of a nonlinear run to use confined strength, and for a review of the beams, columns, shear walls, braces, dampers, coupling beams and steel plates. No nonlinear run was started for this step.

[Word report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NONLINEAR_STRENGTH/Nonlinear_Strength_M0-M6.docx) · [Excel tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NONLINEAR_STRENGTH/Nonlinear_Strength_M0-M6.xlsx) · [Overview](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NONLINEAR_STRENGTH/README.md)

## Result

All seven layouts have one finished run: M0 and M4 with Loma Prieta XY, M2 with Kocaeli XY, M1, M3, M5 and M6 with Gorkha XY. Every member is inside its limit.

| Member | Compared with | Highest | Run |
| --- | --- | --- | --- |
| Beams | Hoops at their yield strength, shear with torsion | 0.77 | M1 |
| Beams | Strain limit of the confined concrete | 0.46 | M1 |
| Columns | Confined strength for bending in both directions with axial force | 0.73 | M1 |
| Shear walls | Plate alone, with the safety factors of ACI 318-25 Appendix A | 0.76 | M5 |
| Shear walls | Vertical concrete strain 0.005 | 0.41 | M0 |
| Steel plates | Vertical strain 0.005 and 0.01 | 0.41 | M0 |
| Coupling beams | Rotation at the start of strength loss | 0.22 | M0 |
| Braces | Limit of ANSI/AISC 342-22 for the shortening after buckling | 0.34 | M1 |
| Dampers | Rated force with margins | 0.88 | M2 |
| Storeys | Drift 2.5 % | 0.39 | M1 |

Hoops make concrete stronger in compression and bending. The codes give no higher shear strength for it. Shear is therefore compared with the hoops at their real yield strength, without any share of the concrete (ACI 318-25 §18.6.5.2, p. 333, and §18.7.6.2.1, p. 340). With the safety factor 0.75 of Table A.11.2, p. 630, beam 287 of M1 reaches 1.03 with the four hoop legs of the runs and 0.84 with the six legs chosen since. ASCE/SEI 7-22 Eq. 16.4-1, p. 190, also multiplies the mean of all records by 1.3. Its exception 2 drops the 1.3 where yielding limits the force. Every beam above 0.58 of the hoop strength has yielded in bending at one end or more. With one record for each layout no mean exists yet.

## Columns: moments in both directions

The first check added the moments of both directions and compared the sum with the strength about one axis. This straight line is safe and simple. At the top of column 193 in storey 25 of M1 it gave 1.006, because both moments are almost equal there (4,099 and 4,439 kNm).

`bend_both` in `confined_columns.py` bends the same section in the real direction of the moment. The 20 Ø36 cage carries 8,225 kNm in that direction, not about 6,020 kNm as the straight line says. The use is 0.73, and the highest of all runs. The bars yield there for a moment, and the confined concrete reaches 0.16 of its strain limit. No column needs a new size or more bars. The added value stays in the tables as a reference.

## Why the beam estimate was wrong

`estimate_beams.py` gave 0.85 for the beams, and M5 reached 0.91 of the design strength in beam 287 of storey 13.

1. The script compared only beams with a new size. Beam 287 kept 950 × 1,150 mm and was skipped.
2. Its bars were much weaker in the Trial 1 run of M5. The confined bending strength at the column rose from 3,118 to 7,303 kNm.
3. A stronger beam yields later and so takes more shear. The recorded shear rose from 2,188 to 3,284 kN with the same earthquake.

M1 and M3 with the same earthquake go higher than M5: 0.98 and 0.95 of the design strength in the same beam. With six hoop legs instead of four the use falls from 0.98 to 0.90 in M1 and from 0.91 to 0.82 in M5, and the hoops carry 5,831 instead of 4,779 kN at yield. If the beam yielded fully at both ends beside a buckled brace, the shear would be 5,912 kN. No run came near it. The user chose six legs on 31 December 2026, see [Six hoop legs](../20261231_SIX_LEGS/README.md). The finished runs have four.

## Do the drawn ties hold the beam cores?

[Review 60](../20261231_REVIEW60/MethodsConfinement60.md) found that the model counts more tied places than some beams have bars. `tied_sections` and `beam_ties` give the effect. The recorded core strain stays and its limit is computed again:

| Ties that count | Highest confined strength | Largest core strain over its limit |
| --- | --- | --- |
| As in the model, a tie at every hoop leg and side bar | 58 MPa | 0.46 |
| Only legs that hold a bar | 58 MPa | 0.46 |
| Also no tie at the side bars | 43 MPa | 0.48 |

The beams hold either way. In 770 beam zones the outer layer has fewer bars than the hoop has legs. Review 60 counts 682 zones by the sum of all tied places. On the drawing every leg needs a bar in its corner.

## Braces

- Every layout with braces has braces that buckle and yield. The limit of Table C3.4 in ANSI/AISC 342-22, p. 38, is 50.3 mm of shortening after buckling. A brace shortens 9.3 mm before it buckles.

| Run | Braces | Past the buckling load | At tension yield | Largest shortening | After buckling | Over the limit | Force left |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1 Gorkha | 20 | 13 | 7 | 26.3 mm | 16.9 mm | 0.34 | 65 % |
| M3 Gorkha | 56 | 9 | 3 | 23.1 mm | 13.8 mm | 0.27 | 69 % |
| M4 Loma Prieta | 36 | 6 | 2 | 15.1 mm | 5.7 mm | 0.11 | 79 % |
| M5 Gorkha | 112 | 13 | 3 | 20.1 mm | 10.8 mm | 0.22 | 73 % |
| M6 Gorkha | 72 | 4 | 1 | 12.5 mm | 3.2 mm | 0.06 | 87 % |

M1 is the hardest case, because it has only 20 braces. An earlier issue compared the whole shortening of M5, 20.1 mm, with the 50.3 mm. The use of 0.22 in the tables was right.
- `brace_test.py` pushes and pulls one brace alone in the same model and compares it with the fit of Tremblay (2002) to cyclic tests, Eq. 5 and Table 4, p. 688.

| Shortening | Model, second cycle | Tests | Model over tests |
| --- | --- | --- | --- |
| 16.7 mm | 5,743 kN | 6,066 ± 586 kN | 0.95 |
| 25.1 mm | 4,794 kN | 4,118 ± 503 kN | 1.16 |
| 41.8 mm | 3,700 kN | 2,876 ± 302 kN | 1.29 |

The model fits the tests up to about 17 mm and is about 16 % too strong at 25 mm, because it has no local buckling and cannot break. In M1 one brace reaches 26 mm, so its force there is somewhat too high in the run. The shortening keeps two thirds of its limit in reserve. ANSI/AISC 341-22 §F2.3, p. 9.1-69, counts at most 0.3 of the expected strength after buckling.

The automatic Word reports of M5 and M6 said that no brace came near its strength. `run_report.py` searched for the word "buckling", which round tubes no longer use since 29 December. It now counts the forces, and a test covers it.

## Steel plates

The 1.50 of M2 compared axial force, bending and shear with 0.9 × 345 MPa. With the real yield strength of 1.1 × 345 MPa (ANSI/AISC 341-22 Table A3.2, p. 9.1-6) it is 1.07: the plate yields at the wall foot. Its strain is at most 0.0020. It yields at 0.0017, and the wall limits are 0.005 in compression and 0.01 in tension (ACI 318-25 §A.11.3.2.1(c) and (d), p. 630). The model plate has no hardening, so the reserve up to 450 MPa is not counted.

## Would a thicker brace or plate help?

The user asked on 31 December 2026 for braces 1 mm thicker, or a thicker plate, if a member does not pass. No member of the seven finished runs needs it. **The braces stay 406.4 × 20 mm and the plates 55 and 36 mm.**

- A finished run of M5 with braces of 406.4 × 21 mm (`B21`) has the same earthquake and beam sizes as the Trial 1 run with 20 mm. The shortening falls from 0.25 to 0.20 of its limit. Walls, plates and drift change by less than 0.01, and the design shear of the beams grows from 0.75 to 0.79. The brace is 4.7 % heavier and needs hoops at 75 mm in 74 zones of storey 25.
- With the final bars the 20 mm brace reaches 0.22 in M5 with the same earthquake.
- A plate of 80 mm instead of 55 mm makes the wall 14 % stiffer and would lower the strain at its foot from 0.20 to about 0.18 %. It would still yield. This is an elastic estimate at the same wall force (`thicker_plates`), not a run.

## Wall and diagonal bars

| Item | Before | Now |
| --- | --- | --- |
| Different bar sets in the walls | 20 | 2 |
| Smallest clear gap between vertical mesh bars | 80 mm | 125 mm |
| Length the diagonals of storeys 1 to 17 need | 2,138 mm | 1,901 mm, inside the 2,000 mm pier |
| Length a wall end bar needs in storeys 1 to 5 | 1,267 mm | 1,426 mm |
| Highest bending use of the walls, linear | 0.998 | 0.718 |
| Steel of walls and diagonals | 317 t | 395 t |

A thicker bar needs a longer development length, not a shorter one: 39.6 bar diameters for Fe550, NBC 105:2025 Annex A Table 4.3, p. 74. Only the diagonals became shorter, because they went from 36 to 32 mm. The benefits are fewer sets, wider gaps, more bending reserve and slightly smaller wall strains.

## Steps

1. `../20261230_CONFINED_STRENGTH/confined_columns.py <outputs> <column tables> T3` compares all column ends with the confined strength.
2. `review_runs.py <outputs> <column tables> <report folder>` reads the finished runs and writes Excel, Word, figures and tables. It takes about 15 seconds and includes `brace_test.py`.
3. `../20261230_FINAL_SIZES/final_sizes.py` reads `Use_By_Storey.csv` for the nonlinear column of the final sizes and of the live form.

## Limits

- Short windows in one direction. NBC 105:2025 main code §9.3.2.3(c), p. 47, also asks for the other direction.
- NBC 105:2025 has no strength rule for nonlinear runs, so the supervisor has to confirm the use of confined and real strengths.
- Plate and concrete share their strain without slip. Studs and welds have to make this true.

## Sources

- ACI 318-25 Appendix A, pp. 624–630, §18.6.5.2, p. 333, §18.7.6.2.1, p. 340, §22.4.2, p. 440, §22.5.1.2, p. 442
- ANSI/AISC 341-22 Table A3.2, p. 9.1-6, §F2.3, p. 9.1-69, Eq. H6-1, p. 9.1-126; ANSI/AISC 342-22 Table C3.4, pp. 38–39
- ASCE/SEI 7-22 §16.4.2.1, p. 190
- NBC 105:2025 main code §9.3.3.2, p. 48; Annex A Table 4.3, p. 74, and §5.5(3), p. 79
- Mander, Priestley and Park (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804)
- Tremblay (2002), Inelastic seismic response of steel bracing members, J. Constr. Steel Res. 58, 665–701, doi:10.1016/S0143-974X(01)00104-3 (project paper L324)
- Uriz and Mahin (2008), PEER 2008/08 (L053); Naish et al. (2013), Table 5

Research result. Not a design approval.
