# Six hoop legs in the storey 13 beams above the braces

The user decided this on 31 December 2026 after the review of the finished Trial 3 runs. The change is the same in M0 to M6. No size, main bar, side bar or spacing changed, and no nonlinear run was started.

[Bar tables](../20261230_FINAL_SIZES/Tables/Map.csv) · [Final sizes](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/README.md) · [Review of the runs](../20261231_NONLINEAR_STRENGTH/README.md)

## What changed

28 beams of 950 × 1,150 mm carry a brace pair on the outrigger floor in at least one layout. All their zones now have hoops of Ø16 at 100 mm with six legs instead of four. Each leg holds a bar: these beams have at least seven bars in the outer layer at the top and at the bottom, and the script stops if a zone has fewer than six.

| Check | Four legs | Six legs |
| --- | --- | --- |
| Largest recorded shear with torsion over the design strength, beam 287 in M5 | 0.91 | 0.82 |
| The same beam in M1, the largest of all seven runs | 0.98 | 0.90 |
| The same shear in M1 over the hoops at yield, with the safety factor 0.75 of ACI 318-25 Table A.11.2, p. 630 | 1.03 | 0.84 |
| Hoops of these beams in gravity, ESM and MRSM, highest of M0 to M6 | 0.98 | 0.65 |
| Members over the limit in gravity, ESM and MRSM, M0 to M6 | 0 | 0 |
| Confined strength of the beam core | 58 MPa | 59 MPa |
| Hoop steel | | 5.8 t more in each building |

The recorded shear with six legs is limited by the concrete and not by the hoops (IS 456:2000 §40.2.3 and Table 20). More legs would not bring it below 0.82 in M5 and 0.90 in M1.

## What stays valid

- Hoops do not change the stiffness or the weight of the model. The forces of gravity, ESM and MRSM are the solved ones. Only the member checks were made again.
- The finished nonlinear runs had four legs. Shear is elastic in the beam model, so six legs add strength and leave the forces almost the same. Only the confined core gets 2 % stronger.
- The files for both Studios and for Revit hold sizes and no hoops, so they did not change.

The seven Trial 3 windows keep their own four leg bars as their record, and commit 904691c80 holds the former tables. [column57.py](../20261230_REVIEW57/column57.py) is bound to the checksums of these former tables and stops with the new ones. It has to be run on that commit.

## Steps

1. `six_legs.py <outputs> <bar tables> <member check of T3_M5> <new table folder>` writes the new tables.
2. `../20261230_OUTRIGGER_BEAMS/check_trials.py` with the new tables checks every member of M0 to M6.
3. `../20261230_FINAL_SIZES/final_sizes.py` writes the report.

## Rules

- NBC 105:2025 Annex A §4.1.3, pp. 61–64: hoops of beams and the shear of a yielding beam
- IS 456:2000 §40.4 and §41.4: hoops for shear and torsion. §40.2.3 and Table 20: largest shear stress of the concrete
- Mander, Priestley and Park (1988), Eqs. 5, 22–24 and 29, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804): concrete inside hoops
