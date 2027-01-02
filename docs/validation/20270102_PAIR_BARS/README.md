# Paired bars: door bars in the X walls and stronger beams above the braces

2 January 2027. [pair_bars.py](pair_bars.py) · [Tables](Tables) · [Values and deciding checks](Tables/Readings.csv) · [readings.py](readings.py) · [Test](../../../tests/test_pair_bars.py)

The member review of 49 finished intervals showed five ratios above 1, all marked "Open". This folder gives for each one the rule, the cause, the change and the check that decides. All sizes stay as they are, and M0 to M6 get the same bars.

## The five values

| Comparison | Highest | Rule | Change | With the new bars | Decided by |
| --- | ---: | --- | --- | ---: | --- |
| Shear in the net concrete of a wall | 1.705 | NBC 105:2025 Annex A §5.2, pp. 76–77 | none, bars have no part in this limit | 1.705 | plate alone carries 1.3 times the whole shear, 0.853 |
| Steel plate alone, N, M and V | 1.216 | AISC 341-22 Commentary §H6.3a, p. 9.1-399 | none | 1.216 | strain of the steel, 0.407, and shear of the plate, 0.310 |
| Whole wall section, plate at 345 MPa | 1.057 | ACI 318-25 §A.7.2.2(d), p. 624 | second vertical bars at both ends of every X wall pier | **0.943** at the saved forces | strains of steel and concrete, 0.412 |
| Coupling beam, shear with pull | 1.168 | ACI 318-25 §A.7.2.2(b), (e), p. 624 | none, straight bars may not be added to the diagonals, §R18.10.7, p. 364 | 1.168 | rotation, 0.406 |
| Concrete cover of a beam | 1.069 | ACI 318-25 §A.7.2.2(a), p. 624 | 8Ø36 top and bottom in four beams of storey 13 | about **0.94** at the recorded curvature | confined core, 0.465 |

The values with the new bars are calculated from runs that had other bars. They are no solved runs. Two runs with the new bars solve the same intervals again, M5 and M1 Northridge XY, started by [proof_runs.py](proof_runs.py). Their values come into this table when they are finished.

### Net concrete of a wall

The ratio takes only the shear that the concrete beside the plate carries in the run, 12,797 kN in pier X6_Z20-22.5_X10-14 of M3 in Gorkha XY. The limit is 0.62 √fck of the net concrete with 0.8 of the length, 7,506 kN. This limit belongs to ULS design, and it has no term for bars. Thicker concrete would take more shear as well. The steel plate is there for this reason. AISC 341-22 Eq. H6-1, p. 9.1-126, gives the plate the whole shear and adds no concrete, and with the factor 1.3 of ASCE/SEI 7-22 Eq. 16.4-1, p. 190, the highest ratio is 0.853. The share of the concrete in the same pier is 0.759 of its expected strength, ACI 318-25 §A.11.3.2.1.1, p. 630, without a safety factor. With the factors 1.3 and 0.9 this share alone would be about 1.10, so the wall needs its plate.

Confinement does not raise the shear strength in any of these rules.

### Steel plate alone

The ratio is the first yield of the plate without the wall around it. The commentary of AISC 341-22 wants the plate to yield first. After first yield the strain decides.

### Whole wall section

Five of 53 runs had a ratio above 1, all Northridge, at the foot of storey 1 beside a door. A door of 2 m cuts 13 vertical bars on each face. NBC 105:2025 Annex A §5.6(2)(a), p. 79, asks for the same steel beside the opening, half on each side. **These bars were missing.** They stood only in a remark of the strength study of 30 December and never came into the tables, the drawings or the model.

Now a second bar touches each of the first seven vertical bars from both ends of every X wall pier, on both faces. They run over the full storey, §5.6(2)(b).

| Storeys | Second bars at each end | Steel of the end zone, without the plate |
| --- | --- | ---: |
| 1 to 5 | 14Ø25, half of the 26Ø25 that a door cuts | 4.2 % |
| 6 to 25 | 14Ø20, half of the 26Ø20 that a door cuts | 2.1 % |

The limit for the end zone is 6 %, and 4 % is the practical value, Annex A §5.3, p. 78. Storeys 1 to 5 are slightly above the practical value, so their bars need couplers. Both ends of a pier get these bars, also the end without a door. In the governing case the outer edge is in tension, and bars beside the door alone give only 1.026. The bars of a pair touch each other along the wall, IS 456:2000 §26.1.1, and every pair has more clear distance to the next bar than the diameter of one bar with the same area, ACI 318-25 §25.6.1, p. 543. The walls get about 46 t more steel.

![Section of the pier beside a door](Pier_Section.png)

### Coupling beams

A yielding beam stands at 1.00 in shear, so any pull lifts the sum above 1. The highest pull is 2,116 kN. If the diagonals have to carry it, a line of 25 coupling beams loses at most 2.6 % of its total force. Bars at mid-depth would not help: the diagonals give the whole strength in shear and bending, and ACI 318-25 §R18.10.7, p. 364, does not cover a mix with straight bars.

### Cover of the beams

Three beam ends came above 1. Cover that spalls is no failed beam, because the core inside the stirrups carries on with at most 0.465 of its limit. The four beams 287, 295, 321 and 331 of storey 13 now have 8Ø36 instead of 8Ø32 at top and bottom and 12Ø20 instead of 12Ø28 at the sides. At the same curvature the moment changes by at most 3 %, so the shear of the beam and its joints stay nearly the same.

![Beam 321 of storey 13](Beam_Section.png)

## Checks done

| Check | Result |
| --- | --- |
| Gravity, ESM and MRSM, M0 to M6 | every ratio at most 0.979. In bending the X walls of M1 drop from 0.75 to 0.66 under ESM. The horizontal bars stay at 0.897 |
| The seven nonlinear models against the tables | 238 frame sections, 3,200 wall and plate parts and 100 coupling hinges agree in each |
| Whole wall at the saved forces | 0 of 53 runs above 1, before 5 |
| Proof runs M5 and M1 Northridge XY | not finished |

Runs of Kobe, Landers, Gorkha, Loma Prieta and Kocaeli use these bars. Chi-Chi, Northridge and Hector Mine keep the bars of 31 December, so M0 to M6 stay comparable within each earthquake. The form, Excel and Word call the three sets **earlier**, **latest** and **paired**.

## Settings of the runs, for the queue and for Codex

The runs with the paired bars keep every setting of the present queue. Only the bars change.

| Table | Contents |
| --- | --- |
| [Queue.csv](Tables/Queue.csv) | All 133 runs in their order: layout, earthquake, direction, part, start and length in the record, record in X and in Y, scale 1.00, bars, setup file by SHA-256 |
| [Settings.csv](Tables/Settings.csv) | Time step 0.0025 s, tolerance 1e-7, 2.5 % damping, 96 modes, P-Delta, confined concrete, hinges, braces, dampers and recorders of M0 to M6, with the latest and with the paired bars |

[queue_settings.py](queue_settings.py) makes both tables from the files that the run program reads. It stops when model, settings or an interval differ from the present queue. The setups of the three sets have the same model and the same settings for each layout. The prepared proof run of M5 has all 22 settings of the table.

The order stays: both directions of one earthquake together, YX before XY, M0 to M6. Hector Mine is finished with the latest bars first. In the form, the list of runs shows **paired** for the runs from Kobe on, and the proof runs at the top.

For Codex: read the set of a run from `bars` in Response.csv or in Queue.csv, and its tables from `member_details.SCHEDULES`. Never take `member_details.BARS` for a finished run, because that name follows the newest set.

## Open

- Horizontal bars that a door cuts, Annex A §5.6(2)(a) and (c). The part above a door is designed as a coupling beam, §5.5. Your supervisor can confirm that this covers the clause.
- In the four beams only five of eight bars pass straight between the column bars, as before. In the two-layer layout of [route55.py](../20270102_FORM46/route55.py) the Ø36 bars have about 4 mm to the crossing bars, and that study aims for 5 mm.
- Pull in coupling beams and the anchorage of the diagonals.
- Studs, splices and anchorage of the plate.

## Use

```powershell
python -B docs/validation/20270102_PAIR_BARS/pair_bars.py
python -B docs/validation/20261231_BEAM_BARS/column_fit.py
python -B docs/validation/20270102_PAIR_BARS/readings.py <outputs folder>
python -B docs/validation/20270102_PAIR_BARS/queue_settings.py <outputs folder>
python -B docs/validation/20270102_PAIR_BARS/proof_read.py <outputs folder>
```

[REF NBC105-2025 Annex A §5.2, §5.3 and §5.6, printed pp. 76-79] [REF ACI 318-25 §A.7.2.2, §A.11.3.2.1.1, §R18.10.7 and §25.6.1, printed pp. 624, 630, 364 and 543] [REF IS 456:2000 §26.1.1]
