# Wall shear in the nonlinear time history, 25 December 2026

**Decision of 25 December 2026, evening.** The nonlinear runs are now judged by the wall shear rule of ACI 318-25 Appendix A (§A.11.3.2.1, p. 630) with the margin of ASCE 7-22 (Eq. 16.4-1, p. 190). NBC 105:2025 names no such rule for the nonlinear time history. Its 0.62√fck limit stays the rule for ESM and MRSM, and all walls pass it there. [Rule, units and choices](../../source/components/nonlinear_time_history/aci_wall_shear.py.md).

**Result.** M1 does not pass with the present sizes. On the mean of seven short trials all X walls together are at 1.34 and the worst single pier at 1.65 of the allowed shear. The concrete sets the limit, so bars cannot change it. [What would make it pass](#what-would-make-it-pass).

**Units.** ACI prints its formulas in psi. The code works in N, mm and MPa with 1 psi = 4.4482216152605 / 25.4² MPa. A test repeats the whole check in lb, in and psi and gets the same ratio to 12 digits. In MPa the factors 2, 12 and 15 on √f'c are 0.166, 0.996 and 1.245.

**Earlier versions of this note** first recommended to judge wall shear by deformation alone, and later called the ACI check a side reference. Both are replaced.

**Check with the ribbed 350 × 16 brace, evening of 25 December.** In seven finished short trials of M1 no whole wall reaches its expected shear strength, and the mean shear angle of every pier stays below 0.60%. Single piers go over their own expected strength in 7 of 1,575 cases, by up to 24%, but not on the mean. The mean stress of the worst wall is 1.50 times the design limit. [Numbers](#present-m1-seven-records).

## What the code says

| Source | Rule | Applies to |
|---|---|---|
| NBC 105:2025 Annex A §5.2, printed pp. 76–77 | Shear stress at most 0.62√fck = 4.159 MPa for M45, otherwise redesign the wall section | Factored shear force of the design (ESM and MRSM) |
| NBC 105:2025 §9.3.3.1, printed p. 48 | Storey drift within §5.6 | Nonlinear time history |
| NBC 105:2025 §9.3.3.2, printed p. 48 | Inelastic deformation within the limits of the material standards | Nonlinear time history |
| NBC 105:2025 §9.3, printed p. 45 | The analysis verifies that response stays within the limits assumed in design | Nonlinear time history. A strict reader can include the shear stress here |
| [FEMA 356](https://www.nehrp.gov/pdf/fema356.pdf) (2000) Table 6-19, p. 6-52 | Drift of a shear wall at most 0.60% for life safety and 0.75% for collapse prevention, primary members. Axial load at most 0.15 Ag f'c, otherwise the wall is checked by force | Nonlinear procedures, walls governed by shear |
| NBC 105:2025 §2.4, printed p. 15 | Capacity design. Plastic zones get the strength for the largest likely actions | Ductile structures. No number for wall shear |
| [PEER 2017/06](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) Eq. 4-2, p. 4-29 | Expected shear strength 1.5 (2√f'ce + ρ fye), at most 15√f'ce, in psi | Slender walls with mean largest strains up to 0.005 in the concrete and 0.01 in the vertical bars |
| [PEER 2017/06](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) §6.8.3, pp. 6-9 to 6-12 | Wall shear is a critical force. 1.3 times the mean peak must stay below the reduced strength | Tall buildings in the United States, at the larger MCE_R shaking |

## Results of the finished trials

Ten trials with the 350 × 20 brace: M1 and M4 with three records, M3 with four. NBC §9.3.3 takes the mean only when there are more than seven records, so these means are provisional.

| Check | Limit | M1 | M3 | M4 |
|---|---:|---:|---:|---:|
| Highest wall shear use in ESM and MRSM | 1.00 | 0.80 | 0.96 | 0.78 |
| Storey walls above 0.62√fck on the mean, of 125 | screen | 22 | 31 | 28 |
| Highest mean stress divided by 0.62√fck | screen | 1.52 | 1.95 | 1.57 |
| Horizontal bars needed / provided, mean | 1.00 | 0.95 | 0.89 | 0.93 |
| Strain of the horizontal bars, mean | 1.00 | 0.78 | 0.77 | 0.81 |
| Strain of the diagonal concrete, mean | 1.00 | 0.82 | 0.77 | 0.80 |
| Highest mean shear angle of a pier | 0.60% | 0.58% | 0.58% | 0.61% |
| Highest mean shear angle of a whole wall | 0.60% | 0.46% | 0.43% | 0.45% |

The shear angle is the recorded shear displacement of an element divided by its height. The value of a pier is the length-weighted mean of the element peaks. FEMA 356 limits the total drift of the wall segment, which also contains bending, so the comparison is approximate. The highest pier is the 2 m pier at X = 16–18 m, Y = 12 m, in storey 3. In M4 it is 1% over the life safety value and below the collapse prevention value. In Northridge alone the same pier reaches 0.73–0.76%. The gravity stress of the 12 m walls at the base is about 0.15 of 36 MPa, which is at the axial limit of the FEMA table.

The stress is highest in the lowest three storeys and, with steel brace outriggers, at storey 13. With dampers at storey 13 (M4) the highest mean there falls from 1.95 to 1.30.

## Present M1, seven records

Common bars of 25 December, 17:49, with horizontal bars of 20 mm at 125 mm. Short trials of Gorkha, Northridge, Loma-Prieta, Kobe, Chi-Chi, Kocaeli and Landers, in one orientation. Hector-Mine is not finished, and NBC §9.3.3 takes the mean only above seven records. The mean is therefore provisional.

| Check | Limit | Mean of the largest value of each record | Largest record |
|---|---|---:|---:|
| Strain of the horizontal bars | yield, 0.0025 | 0.86 | 1.15, Kocaeli |
| Strain of the diagonal concrete | 0.0035 | 0.88 | 1.10, Kocaeli |
| Shear angle of a pier | 0.60% | 0.88 | 1.20, Kocaeli (0.72%) |
| Shear of a whole wall against its expected strength | 7.99 MPa on the net area | 0.69 | 0.83, Kocaeli |
| Shear stress against 0.62√fck (screen) | 4.159 MPa on 0.8 of the net area | 1.66 | 1.98, Kocaeli |

The worst single wall is the X wall at Y = 12 m in storey 2. Its own mean stress is 1.50 times 0.62√fck. 32 of 125 storey walls are above this limit on their own mean.

The strength formula applies here. The largest strains of the vertical bars have a mean of 0.004 in tension and 0.003 in compression. The strength uses f'c = 0.8 fck, the factor 1.3 for the expected concrete strength (Table 4-2, p. 4-22) and 500 MPa for the bars.

PEER also asks for a margin, 1.3 times the mean below 0.75 × 0.9 of the expected strength, so about half of it (0.52). With the bars of 20 mm at 125 mm the worst wall is at 1.20 of this value. Bars of 20 mm at 100 mm raise the strength to the concrete limit of 8.52 MPa and give 1.13 for the same shear. More bars do not raise it further. PEER uses the larger MCE_R shaking, and the trials use C(T)/Ωu of NBC §9.3.2.2(a), printed p. 46, so the margin is not proven.

## What other standards say

NBC 105:2025 has no rule for wall shear in a nonlinear time history. These documents do. f'c is taken as 0.8 fck.

| Document | How wall shear is judged in a nonlinear time history | M1, mean of 7 records |
|---|---|---:|
| ACI 318-25 Appendix A, §A.7.3.4, p. 625, and §A.11, pp. 629 and 630 | Strength. Wall shear is not in the list of deformation-controlled actions, so it is a critical force. Limit 0.75 × 0.9 × Vne, with Vne = 1.5 (2√f'ce + ρ fye) | All X walls together 1.34, worst pier 1.65 |
| ASCE/SEI 7-22 §16.4.2.1, Eq. 16.4-1, p. 190 | Strength. Gives the demand side, 1.3 times the mean. Exception 2 leaves wall shear out of the relief for yielding members | Used with ACI above |
| LATBSDC 2023 with 2024 supplements, Table 4, p. 36, Eq. 5a, p. 71, Appendix B, p. 107 | Strength. Same equation, B = 1.35 plain and up to 1.60 with a compression flange (§A.1.1, p. 95), limits of 8 and 10√f'c raised by at most 1.2 (Eq. D1, p. 116) | Plain 1.34 and 1.65. With flanges 0.94 and 1.34 |
| PEER 2017/06 Eq. 4-2, p. 4-29, and §6.8.3, pp. 6-9 to 6-12 | Strength. Critical force | 1.20 for the worst whole wall |
| ASCE/SEI 41-23 §7.4.1.1.2 and Table 7.4.1.1.2, pp. 127 to 129 | Deformation, for walls that fail in shear and whose shear is modelled as nonlinear. Strength loss of a plain wall starts at a shear drift of 0.6 to 1.5% at low axial load. The standard is for existing buildings | 0.41% mean, 0.72% largest |
| IS 16700:2023 §8.5.8, p. 13 | Stress limit of IS 456 Table 20 for the factored design loads, half of it for walls in tension | Design check only |
| IS 16700:2023 Annex B-5.2(c), pp. 27 and 28 | The nonlinear run confirms the behaviour set in the design basis report. Storey drift at most 3% at MCE. It is required for structures with energy dissipating devices. No wall shear limit | Drift 0.66% in Kocaeli |

ACI 318-25 sets the limit on two levels (§A.11.3.2.1.2, p. 630). For all walls that share one storey force Vne is at most 12√f'c, and for one pier 15√f'c, in psi. The printed code leaves √f'c out of the first value. It is read as 12√f'c here, because it is 1.5 times the 8√f'c of §18.10.4.4, p. 354, as 15 is 1.5 times 10. The formula needs mean strains below 0.005 in the concrete and 0.01 in the bars, and M1 has 0.003 and 0.004.

| Level | Largest mean stress | Allowed mean | Use | Above 1.0 |
|---|---:|---:|---:|---:|
| All X walls together, storey 2 | 4.15 MPa | 3.10 MPa | 1.34 | 11 of 50 storey directions, X in storeys 2 to 11 and Y in storey 2 (1.03) |
| Pier X = 10 to 14 m at Y = 12 m, storey 2 | 6.41 MPa | 3.88 MPa | 1.65 | 39 of 225 piers |

An earlier version of this note put the limit of the whole storey on each wall alone and gave 1.13 to 1.61. The two levels above replace it. The storey force contains about 4% from the cross walls.

The core is a closed box, so every X wall has a flange at both ends. Its overhang of about 2.7 m is 0.34 of the web area, above the 0.20 that B = 1.60 of LATBSDC needs. The middle piers have no flange. ACI 318-25 gives no flange factor in Appendix A.

The American documents use MCE_R shaking and at least 11 records. The trials use C(T)/Ωu of NBC §9.3.2.2(a), which is smaller, and 7 records. The check is therefore less strict than a full ACI design.

## Why the design passes and the nonlinear run does not

The mean shear of the X walls in storeys 2 to 5 is 1.55 to 1.64 times the design shear, which already is the largest of all seven layouts. ACI 318-25 expects this. Its §18.10.3.3, pp. 351 and 352, multiplies the wall shear of a linear analysis by 1.5 for the real bending strength and by 0.8 + 0.09 hn^(1/3) for higher modes, with hn in feet. For 95 m this is 1.41, so 2.1 together. NBC 105:2025 Annex A §5.2 has no such factor.

Research agrees that this is a common problem of tall core walls and not a fault of one model:

| Study | Finding | Read |
|---|---|---|
| Kim (2016), UCLA thesis, [eScholarship](https://escholarship.org/uc/item/2vv3w1nn), p. ii and pp. 181 to 182 | Core walls of 20 and 30 storeys bend as intended, but shear often governs their design. In 143 tests with f'c below 8 ksi the measured strength is 1.67 times the ACI value on the mean. A demand factor of 1.5 gives 94% reliability | Abstract and conclusions |
| Kim and Wallace (2022), Engineering Structures 252, 113492, [doi](https://doi.org/10.1016/j.engstruct.2021.113492) | Journal paper on the same subject | Title only |
| Rojas-León, Wallace, Abdullah and Kolozvari (2024), ACI Structural Journal 121(1), [doi](https://doi.org/10.14359/51739187) | New shear strength equations from a large test database. ACI 318-25 cites this work for its flange factor, pp. 353 and 354 | Abstract |
| Godínez, Álvarez and Restrepo (2024), Bulletin of Earthquake Engineering, [doi](https://doi.org/10.1007/s10518-024-02064-y) | Mean core shear 56% above the code value in a 36-storey building | Abstract |
| Munir and Warnitchai (2012), Earthquake Engineering & Structural Dynamics 41(15), 2195–2214, [doi](https://doi.org/10.1002/eqe.2182) | Higher modes raise the shear, because yielding at the base does not limit them | Abstract |
| Dehghani and Tobber (2025), Structures, [doi](https://doi.org/10.1016/j.istruc.2025.110897) | 990 outrigger buildings in nonlinear time history. Wall and outrigger strength have to be chosen together | Abstract |

## More vertical bars raise the shear

Test on M1 with the same bars in every wall, Kocaeli, up to 2.6 s and past both shear peaks.

| Largest shear of all walls together, MN | Storey 1 | Storey 2 | Storey 3 | Storey 13 |
|---|---:|---:|---:|---:|
| X, bars of 17:49 | 28.3 | 43.6 | 41.2 | 10.4 |
| X, same bars in every wall | 30.1 | 44.7 | 43.9 | 9.6 |
| Y, bars of 17:49 | 21.2 | 28.7 | 26.3 | 28.9 |
| Y, same bars in every wall | 21.4 | 32.0 | 27.5 | 27.7 |

Stronger wall ends bend later and let more shear through, 3% more in X and 11% more in Y in storey 2.

The strains of the horizontal bars now stay within yield. Setup A has horizontal bars of 20 mm at 100 mm, setup B has 25 mm at 125 mm in storeys 1 to 5. The vertical bars are the same.

| Kocaeli, up to 2.49 s, largest use | Bars of 17:49 | Setup A | Setup B |
|---|---:|---:|---:|
| Strain of the horizontal bars | 1.15 | 0.90 | 0.74 |
| Strain of the diagonal concrete, storey 1 | 1.10 | 1.06 | 1.07 |
| Shear of all X walls in storey 2 | 43.6 MN | 44.7 MN | 45.3 MN |

Setup A is taken. B does not help the concrete, needs more steel and draws slightly more shear. The mean of the records decides the concrete strain.

## Same bars in every wall, first two records

Setup A in Kocaeli and Landers. The other six records are running.

| Level | Old bars, 7 records | Setup A, 2 records | Limit |
|---|---:|---:|---:|
| All X walls together, storey 2 | 1.34 | 1.41 | 1.00 |
| Worst single pier | 1.65 | 1.64 | 1.00 |

At the shear peak of Kocaeli the X walls carry 43.1 MN in storey 2. The wall at Y = 12 m takes 31.6 MN of it, and its 4 m pier between the doors 20.8 MN, 8.7 MPa. Two of the three piers of the wall at Y = 6 m are in tension at that moment, and this wall takes only 11.4 MN. The strains at the wall ends stay at 0.0039 in the concrete and 0.0043 in the bars, below the 0.005 and 0.01 of the rule.

## What would make it pass

Elastic screen of M1 with all eight records in the trial windows and 5% damping. It changes the model in memory only. The elastic wall shear of the present M1 is 0.93 to 1.03 of the nonlinear mean in storeys 2 to 10. The use of a variant is the nonlinear use of the present M1, times the change of the elastic stress, times the change of the limit. The weight of thicker walls is left out. A nonlinear trial has to confirm any choice.

| Walls of M1 | All walls of a direction | Single pier | Piers above 1.0 |
|---|---:|---:|---:|
@@ROWS@@

"One door closed" means that each 12 m X wall keeps one 2 m door in every storey, at opposite ends. The coupling beam above a closed door becomes part of the wall.

- No single change is enough.
- Thinner walls make it worse.
- A higher grade helps less than its strength, because stiffer walls attract more shear.
- Closing one door per X wall lowers the X shear stress by about 16% and joins the 4 m middle pier with an end pier.

| Other options | Effect |
|---|---|
| More horizontal or vertical bars | No change of the limit, because the concrete decides. Stronger wall ends draw more shear |
| Bars of 36 or 40 mm | Less crowded wall ends, same shear strength |
| Dampers at the outrigger storey | Lower the peak at storey 13 only, not in storeys 2 to 11 |

The common sizes are unchanged until one option is chosen.
