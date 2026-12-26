# The papers against our own numbers

> **The current building has round braces of 406.4 × 20 mm,** study `Common550_CHS406x20_P36`. [Its sizes and results](../20261226_CURRENT_BUILDING/README.md). The numbers below named *square* and *round* belong to the two studies before it.

26 December 2026 · for Claude, Codex and the thesis · research output, not a design approval

The [shared review](../../../VIVA/14_EVIDENCE.md) tells what each paper found, with its pages. This page puts the numbers of our building beside them. All 26 papers of the first list were read in full, and so were [seven more](#seven-more-papers) that came later. One paper of the list is still missing, Naish et al. (2013), Part I ([L258](../../../LITERATURE/PAPERS_STILL_NEEDED.md)).

**Building:** the [common sizes](../20261226_SHS350x16_R84x15_SIZES/README.md) with ribbed square braces, called *square* here. The M1 trial with the 457.2 × 19.05 mm tube is called *round*. Page numbers are the printed ones, or those of the PDF where the paper has none.

## Result

- **Nothing in the papers asks for a larger member or a higher grade.**
- **Wall plate: kept.** The rule we use gave less than the real strength in all 21 tests that Ji et al. compared.
- **Brace: the round tube is the better one.** On the three records that both have finished, the worst brace has a mean of 0.76 of the code limit for the round tube and 1.14 for the square one. Over all eight records the round tube of 457.2 × 19.05 mm has 0.66, and three records are above 1.00.
- **No larger tube and no thicker wall plate is needed** for the value of 1.11 in Loma Prieta. [The numbers](#larger-tube-or-thicker-plate).
- **Every record should pass by itself, not only the mean.** [Why, and what is above 1.00](#each-record-by-itself).
- **The user chose a round brace on 26 December.** The size on trial is 406.4 × 19.05 mm, 12% less steel than 457.2 × 19.05 mm. M1 passes gravity, ESM and MRSM with it. [The numbers](#a-lighter-tube).
- **All seven layouts pass gravity, ESM, MRSM and linear time history with this tube and one set of bars,** study `Common480_CHS406x19_P28`. The short nonlinear runs come next. The size list changes when they pass.
- **Each layout has its own Rayleigh period and its own forces.** [The values](#each-layout-has-its-own-period).
- **Still open: the joints.** Brace ends, steel along the plate edges, and the anchorage of plate and bars at the base. In several tests these parts failed first.

## Numbers that agree with the papers

| Part | Paper | Value in the paper | Ours |
|---|---|---|---|
| Plate, shear strength | Ji et al. 2023, L319, Table 4 | Test over the AISC rule for the plate alone: mean 1.86, lowest 1.31, 21 walls | The same rule with 0.90, concrete not added |
| Plate, share of the wall | Ji et al., pp. 5 and 6 of the manuscript | Usually 3 to 5%, at most 6.7% | 4.7% |
| Concrete beside the plate | Wang et al. 2026, L330, p. 21 | 30 mm at scale 1:3, so 90 mm | 286 mm |
| Uplift of a pier over the strength of its steel | Wang et al. 2018, L320, p. 14 | Below 0.55 | At most 0.37, in the 2 m piers at the base |
| Factor on the mean wall shear | Kim and Wallace 2022, L331, Table 5, p. 8 | 1.25 to 1.30 | 1.3 |
| Turning of the coupling beams | Tsai et al. 2026, L224 | Lowest test 4.4% before loss of strength | Our limits after yield are 3.5% and 4.5%. The runs reach 0.36% |
| Damper exponent | Miyamoto et al. 2010, L328 | 0.3 to 0.5 | 0.4 |
| Damper support stiffness | Miyamoto et al. | 175 to 525 kN/mm | 362 kN/mm, and in the model, as Xie et al. 2021 (L287) ask |
| Damper force and stroke | Miyamoto et al. | A unit of 2,000 kN and 130 mm was built and tested | Nine short runs of M2, M4 and M6: 1,918 kN and 29 mm, or 2,450 kN and 47 mm with the design margins. They had the present dampers and no wall plates yet. Assumed rating: 3,000 kN and 125 mm |
| Outrigger height | Morales-Beltran et al. 2018, L190, pp. 10 to 12 | 0.5 to 0.8 of the height, by purpose | 0.52, storey 13, and the roof |
| Force for the brace end | Fell et al. 2009, L322, p. 28 | Mean of expected yield and expected tensile strength: 12.1 MN | 12.4 to 12.5 MN from NBC 105:2025 Annex B Eq. 3.1, p. 87 |

The uplift ratio adds the share of the plate to the design force of the concrete and divides by the yield strength of plate and vertical bars. Wang et al. also saw the side stiffness of a pier in uplift fall to that of its steel (p. 10).

## Numbers that need care

| Part | Paper | What it means here |
|---|---|---|
| Force left in a buckled brace | Tremblay 2002, L324, Eq. 5 and Table 4, p. 688 | Our beams were designed for 0.60 of the yield force, and for 0.54 since the round tube of 406.4 × 20 mm. The paper gives 0.61 for the length between the beams and 0.36 for the length between the joints. See below |
| Fracture of the braces | Ashwin Kumar and Sahoo 2018, L323, Eq. 2 and 3, p. 359 | The model cannot break a brace. A new check compares each run with the paper. See below |
| Crack friction of the wall model | Orakcal et al. 2019, L332, p. 19 | The paper advises 0.5 for real walls. We use 0.8 from PEER 2015/12. See below |
| Strain at the wall ends | Kolozvari et al. 2021, L173, p. 13 | The test showed about twice the strain of the model. Our highest use is 0.50, so twice that is just 1.0 |
| Coupling beams held by the slab and walls | Tsai et al., L224 | Held beams were about 1.4 times as strong as free ones. Poudel et al. 2021 (L259, pp. 298 and 302) measured 1.15 and 1.30, and almost no axial force up to a rotation of 1%. Our beams turn by about a third of that, so the effect is small in our runs. Not in the model |
| Anchorage at the base | Wang et al. 2018, pp. 9, 10 and 14 | Walls with weak anchorage failed at a drift of 0.7 to 1.1%, the others at 1.6 to 2.9%. Strength alone was not enough, the anchor must also be stiff |
| Joint of brace and wall | Rui et al. 2022, L227, pp. 10 to 20. Nie et al. 2014, L245, pp. 8 and 9 | Where the joint failed, ductility was 1.4 and 2.0. Where the brace failed, 2.3 and 2.4. The joint must be the stronger part |
| Steel angles in the wall | Li et al. 2016, L318, pp. 7 to 9 | One anchor plate for each angle worked better than a common plate. The tests had 0.35 to 0.47 MN, our brace has 12.4 MN |
| Gusset plate | Lehman et al. 2008, L326, pp. 898 to 900 | Thin plate, free band of 8 plate thicknesses around the brace end, full-penetration weld or a fillet at least as thick as the plate |
| Dampers against wall shear | Tobber et al. 2025, L175, pp. 7 and 8 | Without outrigger the storey drift was 29 to 41% higher, but the base shear of the wall only 5 to 13% higher. **Do not expect the dampers to replace the wall plate** |
| Matched records | Al Atik and Abrahamson 2010, L329, pp. 602 and 613 to 616 | Compare the matched and the original record in velocity, displacement and energy before the full runs |

## Brace, square or round

Finished short runs of M1 so far. The limit of the code is [ANSI/AISC 342-22, Table C3.4](../../source/components/nonlinear_time_history/buckling_braces.py.md). A value above 1.00 is over the limit.

| Record | Square, code | Round, code | Square, fracture estimate | Round, fracture estimate |
|---|---:|---:|---:|---:|
| Kocaeli | 1.62 | 0.98 | 1.04 | 0.43 |
| Loma Prieta | 1.73 | 1.11 | 1.09 | 0.48 |
| Chi-Chi | 1.25 | 0.79 | 0.92 | 0.42 |
| Northridge | not run | 1.21 | not run | 0.52 |
| Kobe | not run | 0.64 | not run | 0.36 |
| Landers | not run | 0.49 | not run | 0.26 |
| Hector Mine | not run | 0.82 | not run | 0.39 |
| Gorkha | not run | 1.15 | not run | 0.47 |
| **Mean of the worst single brace, first three records** | **1.14** | **0.76** | 0.87 | 0.39 |
| **The same, all eight records** | | **0.66** | | 0.35 |

Each row shows the worst brace of that record, and this is not the same brace every time. The mean is taken for one brace over the records. The highest one counts.

The fracture estimate is the way from the longest to the shortest state of a brace over the way at which the paper expects fracture, 40.0 mm for the square and 93.6 mm for the round brace.

- The paper covers a slenderness of 50 to 200. Ours is 25 and 23, so both values are read outside its range. For short square tubes the authors call their formula very conservative. It knows no ribs. So the estimate informs, and the code limit decides.
- Both papers with tests of the two shapes found the round tube tougher. Square tubes tear at their corners, round ones buckle more evenly (Fell et al., p. 27; Ashwin Kumar and Sahoo, pp. 350 to 353).
- NBC 105:2025 main code §9.3.3, p. 47, takes the mean of more than seven records. With all eight finished it is 0.66. Three single records are above 1.00, so [the short runs do not pass by themselves](#each-record-by-itself).

## Larger tube or thicker plate?

The value of 1.11 in Loma Prieta, first reported as 1.12, is the **shortening of one brace** after it buckled: 30.2 mm against 27.1 mm. It is no wall shear.

**Where the shortening comes from** (brace 1232, storey 13, at 5.85 s): 65% from the sideways movement of the storey, 35% from the sag of the beam above. In Northridge the shares are the same.

**A thicker wall plate does not help the brace.** Four records of M1 were run without and with the first plates of 30 and 20 mm. The brace shortened by 22.4 mm on average without plates and by 23.3 mm with them. The plate works on the wall shear. There 28 mm is enough: the mean of the worst single pier is 0.88 of the limit, the highest value 1.01 in Kobe.

**A larger tube moves the problem into the beam.** Each tube was pushed alone, with the brace model of the building, to the 36.6 mm of Loma Prieta (6.5 mm up to buckling and 30.2 mm after it). The building would move a little differently with another tube.

| Tube, mm | Steel | Loma Prieta | Northridge | Pull on the beam |
|---|---:|---:|---:|---:|
| **457.2 × 19.05, trial** | | **1.11** | **1.21** | **2,414 kN** |
| 457.2 × 22.2 | +16% | 0.86 | 0.93 | +18% |
| 508 × 19.05, wider | +12% | 1.38 | 1.50 | −14% |
| 508 × 22.2 | +29% | 1.06 | 1.15 | +1% |
| 406.4 × 22.2, narrower and thicker | +2% | 0.67 | 0.73 | +33% |
| 355.6 × 25.4 | 0% | 0.41 | 0.44 | +60% |

- A wider tube with the same wall gets worse, because its wall is thin for its width.
- A thicker wall gives the brace more room, but the beam above takes more pull. In Northridge that beam is already at 0.95 of its shear strength. With 457.2 × 22.2 it would reach about 1.07.
- Neither helps both. A narrower tube with the same wall does, see [below](#a-lighter-tube).

The limit grows with the wall thickness because Table C3.4 of ANSI/AISC 342-22, pp. 38 and 39, sets no lower bound on the width ratio of hollow tubes. Without that growth the limit of the trial tube after buckling would be 20.9 mm and not 27.1 mm. The mean would then be 0.77. The supervisor should confirm this reading.

## Each record by itself

- NBC 105:2025 main code §9.3.3, p. 47, takes the mean when there are more than seven records.
- ASCE 7-22 §16.4.1.1, p. 189, adds a rule for every single record. When the records are matched to the spectrum, as ours are, none may give an unacceptable response. That means a member deformed beyond the range its model is valid for, or a force above the strength of a member that must not fail suddenly.
- For the braces that range ends at the collapse limit, *n* in Table C3.4 of ANSI/AISC 342-22, p. 38. The limit in our tables is 0.7 *n*. The worst value of 1.21 is therefore 0.84 of the collapse limit.
- Our runs cover only the strong part of each record. Damage that builds up over the full record is missing. **So the target for the short runs is below 1.00 in every record.** The mean is shown beside it.

What is above 1.00 in a single record of the round trial:

| Check | Highest | Record | What to do |
|---|---:|---|---|
| Shortening of brace 1232, storey 13 | 1.21 | Northridge, also Gorkha 1.15 and Loma Prieta 1.11 | The lighter tube below |
| Shear with torsion, roof beam 528 | 1.03 | Gorkha, also Northridge 1.01 | Nothing. The trial had the bars of M1 alone, with a strength of 548 kN. The common bars of the present study give this beam 1,736 kN, because M5 and M6 have braces under the roof. The value becomes 0.33 |
| Shear of one X pier, storey 2 | 1.17 | Gorkha, also Kobe 1.01 and Kocaeli 1.00 | Nothing. The value holds the factor 1.3, which ASCE 7-22 Eq. 16.4-1, p. 190, puts on the mean. Without it the value is 0.90. The mean with the factor is 0.89 |

## A lighter tube

Ten tubes were pushed along the recorded movement of the braces in all eight records (Gorkha up to 5.1 s, its peak came at 4.0 s). The change of the pull was then added to the shear of the beam above, half to each side.

| Tube, mm | Steel | Worst brace | Worst beam at storey 13 |
|---|---:|---:|---:|
| 457.2 × 19.05 | | 1.21 | 0.95 |
| 457.2 × 20.6 | +8% | 1.05 | 1.01 |
| 457.2 × 22.2 | +16% | 0.93 | 1.07 |
| 406.4 × 17.5 | −18% | 1.10 | 0.90 |
| **406.4 × 19.05** | **−12%** | **0.95** | **0.97** |
| 406.4 × 20 | −7% | 0.87 | 1.02 |
| 406.4 × 22.2 | +2% | 0.73 | 1.11 |
| 355.6 × 20 | −20% | 0.67 | 1.06 |

Only 406.4 × 19.05 mm keeps both below 1.00 in every record. The test takes the movement from the runs with the 457 tube. A weaker brace may let the building move more, so the building runs decide. In Loma Prieta the test gave a pull of 2,567 kN and the building run 2,604 kN. In the first 2.3 s of the building runs with the 406 tube the braces move 8 to 10% more than with the 457 tube at the same moment. If that stays so, Northridge ends near 1.04. These runs have bars chosen for M1 alone.

**M1 designed with it,** the same method as before:

| | 457.2 × 19.05 | 406.4 × 19.05 |
|---|---:|---:|
| Members that fail in gravity, ESM and MRSM | 0 | 0 |
| Highest use of the braces, length between the beams 3.567 m | 0.88 | 0.95 |
| Highest use of beams, columns, walls, coupling beams | 1.00, 0.99, 0.72, 1.00 | 1.00, 0.98, 0.72, 1.00 |
| Braces in the linear time history | 0.60 | 0.64 |
| Width over wall, limit 24.6 for A1085 and 23.6 for A500 Grade C | 24.0, and 25.8 for A500 | 21.3, and 22.9 for A500 |
| Force for each brace end, Annex B Eq. 3.1, p. 87 | 12.4 MN | 11.0 MN |

With the length between the joints, 4.842 m, the highest use is 0.999. The storey drift of ESM is 0.69% and 1.14% in ULS and 0.14% and 0.20% in SLS. The width limits are those of ANSI/AISC 341-22 Table D1.1a. The wall of A500 tubes counts with 0.93, ANSI/AISC 360-22 §B4.2.

**M0 to M6 with one set of bars.** All seven layouts pass gravity, ESM and MRSM with the round tube. No member fails, and no size changed apart from the brace. The highest use is 1.00 in the beams, 1.00 in the columns, 0.73 in the walls and 1.00 in the coupling beams. It is the same in every layout, because the bars and their governing forces are the same. The linear time history passes too:

| Layout | Rayleigh X, s | Rayleigh Y, s | Braces, ESM and MRSM | Beams | Columns | Walls | Coupling beams | Braces | Drift X, Y in % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | 1.953 | 2.437 | no steel brace | 0.74 | 0.51 | 0.61 | 0.79 | – | 0.56, 0.74 |
| M1 | 1.856 | 2.266 | 0.95 | 0.74 | 0.50 | 0.63 | 0.83 | 0.64 | 0.54, 0.70 |
| M2 | 1.954 | 2.438 | no steel brace | 0.74 | 0.51 | 0.61 | 0.79 | – | 0.56, 0.74 |
| M3 | 1.814 | 2.229 | 0.82 | 0.68 | 0.48 | 0.65 | 0.87 | 0.57 | 0.54, 0.69 |
| M4 | 1.877 | 2.359 | 0.84 | 0.74 | 0.48 | 0.63 | 0.82 | 0.49 | 0.55, 0.72 |
| M5 | 1.792 | 2.196 | 0.78 | 0.69 | 0.49 | 0.67 | 0.89 | 0.55 | 0.55, 0.67 |
| M6 | 1.869 | 2.350 | 0.80 | 0.73 | 0.48 | 0.64 | 0.83 | 0.48 | 0.55, 0.71 |

The columns from "Beams" to "Drift" belong to the linear time history. The short nonlinear runs with these bars come next, so this is not yet the final list.

## Each layout has its own period

The stiffness changes with the outriggers, so the Rayleigh period of NBC 105:2025 main code §5.1.1, p. 28, is computed for each layout. §5.1, p. 28, takes the smaller of this period and 1.25 times the empirical one (§5.1.2 and §5.1.3, pp. 28–30). The base shear of ESM follows from it. §7.5, p. 41, then raises the forces of MRSM to that base shear, with one factor for each layout and direction. Drifts of MRSM are not raised.

Present study with the ribbed square brace, ULS, no accidental torsion:

| Layout | Rayleigh X, s | Used X, s | Base shear X, MN | MRSM factor X | Rayleigh Y, s | Used Y, s | Base shear Y, MN | MRSM factor Y |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | 1.953 | 1.953 | 25.3 | 1.27 | 2.437 | 1.922 | 25.7 | 1.58 |
| M1 | 1.848 | 1.848 | 26.7 | 1.27 | 2.253 | 1.922 | 25.7 | 1.49 |
| M2 | 1.954 | 1.954 | 25.3 | 1.27 | 2.438 | 1.922 | 25.7 | 1.58 |
| M3 | 1.806 | 1.806 | 27.4 | 1.27 | 2.215 | 1.922 | 25.7 | 1.47 |
| M4 | 1.871 | 1.871 | 26.4 | 1.27 | 2.352 | 1.922 | 25.7 | 1.54 |
| M5 | 1.783 | 1.783 | 27.8 | 1.27 | 2.182 | 1.922 | 25.8 | 1.44 |
| M6 | 1.863 | 1.863 | 26.6 | 1.27 | 2.342 | 1.922 | 25.8 | 1.53 |

- In X the Rayleigh period governs. A stiffer layout has a shorter period and up to 10% more base shear.
- In Y the empirical limit of 1.922 s governs in every layout, so the base shear is almost the same. The factor for MRSM still differs.
- **One set of bars is made from the largest need of all seven layouts,** each with its own period and forces. Never take the forces of one layout for another.

## Pull on the beams above the braces

**Current value 0.54.** The round tube of 406.4 × 20 mm may shorten more than the ribbed square brace, so it keeps less force. In the three strongest trials of M1 the pull reached 0.46 of the yield force. The beams above the braces have more bottom bars for it. The table shows the two studies before.

When one brace of a pair has buckled, the other pulls the beam down. Those two studies used (1 − 0.60) × yield force × sine of the brace angle.

| | Square | Round |
|---|---:|---:|
| Design pull | 2,861 kN | 2,840 kN |
| Largest pull in the runs | 3,049 kN, Kocaeli | 2,924 kN, Northridge |
| Over the design pull | 1.07 | 1.03 |
| Force left at the shortest state, share of yield | 0.58 to 0.72 | 0.61 to 0.80 |

So 0.60 is close to what the runs show, and it is not a lower limit. The beam check of each run uses the real forces and not this rule. The largest beam shear in the finished runs is 0.94 for the square braces. For the round trial it is 1.03 at the roof in Gorkha, with torsion. That trial still has bars chosen for M1 alone.

Sen et al. 2016 (L327) and Asada et al. 2020 (L333) let beams above braces yield on purpose. Their beams were steel. Ours are concrete, so the pull stays in the design.

## Crack friction of the walls, tested

One pier of the building, M45, bars of 1.05%, pushed to both sides with the [friction check](../../source/components/validation/crack_friction_check.py.md):

| Friction | Shear at an angle of 0.05% | At 0.10% |
|---|---:|---:|
| 0.35 | 4.82 MPa | 8.20 MPa |
| 0.5, Orakcal et al. | 4.86 MPa | 9.08 MPa |
| **0.8, in use** | **6.22 MPa** | **11.80 MPa** |
| 1.0 | 6.22 MPa | 11.80 MPa |

The walls of M1 reach an angle of 0.08%. There the lower value makes a pier about 22% softer in shear. So 0.8 is on the safe side for the wall shear and not for the drift. The value stays, because one source gives all numbers of the wall model, and the difference is recorded. One run of M1 with 0.5 would show the effect on the whole building.

The table shows one more thing. The model can carry far more shear than the 5 MPa that ACI 318-25 allows for a pier. **A run that ends well does not prove the wall shear.** The ACI check after the run does.

## Seven more papers

| Paper | What it says | For our building |
|---|---|---|
| [Elchalakani et al. 2003](https://doi.org/10.1061/(ASCE)0733-9445(2003)129:4(507)), L335, pp. 508 to 512 | 20 round tubes in cyclic push and pull. Thick ones took one cycle of 15 times the yield movement without breaking. Thin ones broke at 4 to 5 times, after 6 to 13 cycles | Our tube falls into their fully ductile group: wall slenderness 33 of 50. The runs reach about 6 times. Their tubes were held at both ends and cold formed, and their strength was 0.81 of the design curves on average. **Order a hot-finished tube** |
| [Lepage et al. 2022](https://doi.org/10.17603/ds2-46wc-n185), 12NCEE paper 10806, L336, Eq. 3, p. 3. The link leads to their test data | Rotation a coupling beam can take, from its hoop spacing | 8.3% for D25 bars with hoops at 46 mm. The runs turn the hinge by 0.36% after yield |
| [Poudel et al. 2021](https://doi.org/10.14359/51732991), L259, pp. 298 to 302 | Beams held along their length were 15 and 30% stronger and could turn 2 and 9% less | No change. See the table above |
| [Qi et al. 2019](https://doi.org/10.18057/IJASC.2019.15.4.5), L338, Eqs. 3 to 7 | Pull on the studs once the plate buckles between them | Their plates were 10 to 20 mm. Our 28 mm plate with studs at 250 mm lies well below the range of their formulas and should not buckle. The studs are then needed to join concrete and plate |
| [Hall 2006](https://doi.org/10.1002/eqe.541), L280, pp. 531 to 533 and 543 | Damping from the first stiffness can grow to 46% of the building's force and hide damage | We use the last stiffness, and braces and dampers get none. The mass part is about 5% of the force in the first mode, 7% if the building softens by a third. He also warns that the last stiffness can jump. The energy error of our Northridge run is 0.01% |
| [Baker 2011](https://doi.org/10.1061/(ASCE)ST.1943-541X.0000215), L337, pp. 323 to 329 | Records matched to the whole code spectrum are on the safe side, since no real record is that strong at every period | Our records are matched this way, as NBC 105:2025 asks. Good to say in the thesis |
| [Londoño et al. 2014](https://doi.org/10.1002/eqe.2433), L339, Eqs. 6 and 7, pp. 2002 and 2003 | A soft support takes away damper force. They aim for 98% of it | About 98% in the first mode at our 1,918 kN, and 78% at a period of 0.5 s. The formula is for linear dampers. Ours were put in with their stiffness at that force. The support is in the model |

## Why Claude and Codex show different numbers

The forces agree. The question behind the number differs.

| Topic | Claude | Codex | Reason, and which to use |
|---|---|---|---|
| Force left in a buckled brace | 0.54 | 0.30 in the [joint study](../CHS457_CONNECTIONS.md) | 0.30 is the AISC 341 value. With 1.25 times the yield force it gives a pull of 6,213 kN. Use 0.30 for the joint. Use 0.54 for the beam bars and check the beam in every run. The supervisor has to confirm 0.54 |
| Wall shear at storey 13 of M3 in ESM | 2.99 of 4.16 MPa, use 0.72 | 4.56 of 4.16 MPa, use 1.10 | Claude takes the force in the concrete, Codex the force of concrete and plate over the concrete section. 2.99 × 1.51 = 4.53. NBC 105:2025 Annex A §5.2, pp. 76 and 77, knows no plate. With the plate checked by itself, 0.72 is the use of the concrete. In MRSM both pass, 0.91 in the stricter way |
| Beams and coupling beams in ESM | 1.00 | 1.01 and 1.004 | Codex put the round brace into bars that were chosen for the square one. A chosen round brace gets its own bars. Codex has [a proposal](../CHS457_DETAIL.md) with the same bars for M0 to M6. It brings both below 1, the highest at 0.99999. The runs do not have these bars yet |
| Length of the brace | 3.567 m between the beams | 4.842 m between the joints | Lehman et al., p. 899, found the true length of the brace right for its buckling load. Use 3.567 m for strength and limits. The model has 4.842 m |
| Coupling beam 0.07 | Use of the limit | The same | 2.6 mrad over 35 mrad, not an angle |

## What to do next

| No. | Step | Who |
|---|---|---|
| 1 | Run M1 with 406.4 × 19.05 mm for Northridge, Gorkha and Loma Prieta | Claude |
| 2 | M0 to M6 with this tube and one set of bars, in gravity, ESM and MRSM. Done, no member fails. Please do not start a second set | Claude |
| 3 | Review of that set, and no more detailing for the 457 tube | Codex |
| 4 | Eight records for each layout with that set of bars | Claude |
| 5 | Edge steel of the plate, brace ends for the force of the chosen tube, anchorage of plate and bars at the base | Codex, then the supervisor |
| 6 | One run of M1 with friction 0.5, and the comparison of matched and original records | Claude |

Papers and DOIs: [list for import](../../../VIVA/14_DOIs.txt) · [file ledger](../../../LITERATURE/CHS457_EVIDENCE.csv) · [ledger of the seven later papers](../../../LITERATURE/CHS457_DETAIL_EVIDENCE.csv).
