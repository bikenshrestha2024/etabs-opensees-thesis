# Wall shear in the nonlinear time history by ACI 318-25

[Source](../../../../components/nonlinear_time_history/aci_wall_shear.py) · [Run checks](wall_coupling_checks.py.md) · [All records](record_demands.py.md) · [Report tables](report_tables.py.md) · [Tests](../../tests/test_aci_wall_shear.py.md)

NBC 105:2025 has no wall shear rule for a nonlinear time history. Since 25 December 2026 the project checks it with ACI 318-25 Appendix A. The 0.62√fck limit of NBC 105:2025 Annex A §5.2, printed p. 77, stays the rule for the ESM and MRSM design.

## The rule

| Step | Formula in the code (lb, in, psi) | Used here (N, mm, MPa) | Place |
|---|---|---|---|
| Kind of action | Wall shear is a critical force | same | ACI 318-25 §A.7.3.4, p. 625 |
| Expected concrete | f'ce = 1.3 f'c | same, with the cylinder strength f'c = 0.8 fck from the cube strength fck | Table A.9.1, p. 628. The 0.8 is the project's [conversion](../sections/concrete_grade.py.md#cube-or-cylinder) |
| Expected strength | Vne = 1.5 Acv (2√f'ce + ρ fye) | 1.5 Acv (0.166√f'ce + ρ fy) | §A.11.3.2.1.1, p. 630 |
| Highest strength, all walls that share a storey force | 12√f'c Acv | 0.996√f'c Acv | §A.11.3.2.1.2, p. 630 |
| Highest strength, one pier | 15√f'c Acv | 1.245√f'c Acv | same |
| Highest f'c that counts | 12,000 psi | 82.7 MPa | §18.10.4.1, p. 354 |
| Reduction | φs B Vn with φs = 0.75 and B = 0.9 Vne / Vn, so 0.75 × 0.9 Vne | same | §A.11.1, p. 629, Table A.11.2 and Eq. A.11.3, p. 630, Table 21.2.1(b), p. 430 |
| Demand | 1.3 times the mean of the records | same | ASCE/SEI 7-22 Eq. 16.4-1, p. 190 |

A run passes when mean stress ≤ 0.75 × 0.9 × Vne / (1.3 Acv). For M45 the concrete limit governs from about 0.7% horizontal bars on. It gives 3.10 MPa for a storey and 3.88 MPa for a pier.

The formula holds only while the mean strains at the wall ends stay below 0.005 in the concrete and 0.01 in the vertical bars (§A.11.3.2.1(c) and (d), p. 630). The [check over all records](record_demands.py.md) shows both.

## Units

The model works in N, mm and MPa. ACI prints its factors for psi, so a factor k on √f'c turns into k √(PSI) with 1 psi = 4.4482216152605 / 25.4² MPa. The steel term has no unit factor. The test repeats the whole check in lb, in and psi and gets the same ratio to 12 digits.

## Choices

| Choice | Reason |
|---|---|
| The first limit is read as 12√f'c | The printed text leaves √f'c out. 12 is 1.5 times the 8√f'c of §18.10.4.4, p. 354, as 15 is 1.5 times 10 |
| fy is the nominal 500 MPa | The model uses nominal strengths. The code allows the higher expected strength |
| The least horizontal bars of a direction count for the storey | Safe side |
| The storey force is the largest of the force history | Walls peak at different times. The sum of their peaks would be too high |
| One run shows a ratio and no verdict | ASCE 7-22 takes the mean of the suite |
| No factor for flanges | Appendix A gives none |
| Layered shell elements in place of the fiber elements of §A.11.3.2.1(a) | They give the same vertical strains, and the shear is nonlinear as well |
| Height over length of 12 m walls is 7.9 | §A.11.3.2.1 asks for at least 2 |

ACI and ASCE use MCE_R shaking and at least 11 records. The project uses C(T)/Ωu of NBC 105:2025 §9.3.2.2(a), printed p. 46, and 8 records. The check is therefore less strict than a full ACI design.

## Where it shows

- `Wall_Shear_ACI_Checks.csv` of a finished run, `aci_wall_shear` and `aci_wall_shear_use` in `Wall_Coupling_Checks.json`.
- Reports of runs that were saved before this rule work it out from their saved forces and design bars (`older_rows`). `rows_of_design` does the same for a design that is already read, and with `plates=False` as if the walls had no steel plate.
- Table **Wall shear ACI**, one tile and the row **Highest wall shear by ACI 318-25** in the Excel and Word report.
- **Wall/pier** column of the damped NLTHA form in the main window and both Studios.
- Two rows in the code check of a case.

## Sources

- ACI Committee 318 (2025), *Building Code for Structural Concrete, Code Requirements and Commentary (ACI CODE-318-25)*, American Concrete Institute.
- ASCE/SEI 7-22 (2022), *Minimum Design Loads and Associated Criteria for Buildings and Other Structures*, American Society of Civil Engineers.
- S. Kim (2016), *Reliability of Structural Wall Shear Design for Tall Reinforced Concrete Core Wall Buildings*, PhD thesis, UCLA, [eScholarship](https://escholarship.org/uc/item/2vv3w1nn), pp. 175 to 181. Background of the 1.5 factors.

## Walls with a steel plate

A wall passes with its steel plate alone or with its reinforced concrete alone. The larger strength counts and the two are never added. `decides` then says `plate`. For all walls of a direction, the plates of all their piers count together. See the guide of the [wall plates](wall_steel_plates.py.md).

## Coupling beams with diagonal bars

`coupling_beam_limit(fck)` gives the largest design shear stress: 0.85 · 10√f'c in psi, which is 0.85 · 0.83√f'c in MPa (ACI 318-25 §18.10.7.4 commentary, p. 365, and §21.2.4.4, p. 435). M45 has f'c = 0.8 · 45 = 36 MPa and a limit of 4.24 MPa. The case check shows it beside the IS 16700 §8.5.8 value of 2 MPa, which counts no diagonal bars. NBC 105:2025 Annex A §5.5 decides.

## Concrete beside the plate

The stress is the whole shear over the whole wall of 600 mm. The limit of the concrete alone therefore counts with its own part of the thickness, 564 / 600 with the plate of 36 mm. The plate alone still decides in every pier. See [wall steel plates](wall_steel_plates.py.md#concrete-beside-the-plate).
