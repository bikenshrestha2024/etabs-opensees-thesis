# Clause and source of every check

The Trial 3 gross column limit uses the [plain cylinder strength](../../../validation/20261230_CONFINED_STRENGTH/confined_columns.py) and installed bars. The core strain and the combined bending and axial check use the confined core. See the [worked comparison](../../../validation/20261231_FINAL_RUNS/README.md) for the separate objects, times and axial limits.

[Module](../../../../components/validation/check_sources.py) · [Tests](../../../../tests/test_check_sources.py) · [Standards and papers of the project](report_sources.py.md) · [Checks of a run](../nonlinear_time_history/record_demands.py.md)

One list names the clause, page, limit and document behind each check of a nonlinear run. The form, Excel and Word read it, so they give the same source. Titles, authors and DOIs come from [report_sources](report_sources.py.md) where that list has them.

**Decides** means the check gives PASS or FAIL. **Comparison** means the value is for information and never makes a run fail. NBC 105:2025 is the main standard. Its Annex A §5.2 (pp. 76–77, wall shear) is not its main code §5.2 (p. 30, seismic weight), so each line says which one it is.

`MEANING` says in one plain sentence what each of the 26 checks of a finished run compares. The run queue, Member checks and Member review show it. Excel and Word keep the exact limit.

The stored tables of the runs keep their texts. This list is joined to them by the short name of the check. Write the page again after a change:

```powershell
python -m components.validation.check_sources
```

## List

`DECIDED_BY` gives the deciding checks of every comparison. The [run checks tab](../ui/run_checks.py.md) and the combined reports show them beside it.

| Member | Check | Role | Clause and page | Limit |
|---|---|---|---|---|
| Storeys | Drift | Decides | NBC 105:2025 main code §5.5.3, p. 37 | 2.5 % of the storey height at ULS. |
| Columns | Strain of the confined core | Decides | Shegay et al. 2019, Table 1; NBC 105:2025 main code §9.3.3.2, p. 48 | Strain at which the first hoop breaks, 0.004 + 0.6 ρ fyh εsu / f'cc, with the confined strength f'cc of Mander et al. and εsu = 0.06 as a project value. |
| Beams | Strain of the confined core | Decides | Shegay et al. 2019, Table 1; NBC 105:2025 main code §9.3.3.2, p. 48 | Strain at which the first hoop breaks, 0.004 + 0.6 ρ fyh εsu / f'cc, with the confined strength f'cc of Mander et al. and εsu = 0.06 as a project value. |
| Walls | Strain of the confined ends | Decides | Shegay et al. 2019, Table 1; NBC 105:2025 main code §9.3.3.2, p. 48 | Strain at which the first hoop breaks, 0.004 + 0.6 ρ fyh εsu / f'cc, with the confined strength f'cc of Mander et al. and εsu = 0.06 as a project value. |
| Columns | Axial force with bending in both directions | Decides | NBC 105:2025 Annex A §4.2, pp. 64–67; ACI 318-25 §A.11.3.2, p. 630 | Axial force with bending in both directions against the strength of the column with its confined core and real steel strength. |
| Columns | Axial force | Decides | ACI 318-25 §22.4.2, p. 440 | Sampled compression / (0.80 P0). P0 uses unconfined cylinder strength on concrete and installed steel at fy. Confined core strain and biaxial interaction are separate. |
| Columns | Axial compression with gravity | Comparison | IS 13920:2016 §7.1, p. 7, Amendment No. 2 | 0.40 fck Ag for factored design forces. Verify those combinations separately. The nonlinear review also checks axial capacity, confined core strain and biaxial interaction. |
| Columns | Shear | Comparison | IS 456:2000 §40, pp. 72–73 | Design shear strength of concrete and hoops. It belongs to gravity, ESM and MRSM and stands here for comparison. |
| Columns | Shear against the real strength of the hoops | Decides | ACI 318-25 §A.11.3.2, p. 630, and §18.7.6.2.1, p. 340 | The hoops alone at their real yield strength, without safety factors. The concrete does not count. |
| Beams | Shear | Comparison | IS 456:2000 §40, pp. 72–73 | Design shear strength of concrete and hoops. It belongs to gravity, ESM and MRSM and stands here for comparison. |
| Beams | Shear with the torsion of the same moment | Comparison | IS 456:2000 §41.3.1, p. 75; ACI 318-25 §22.7.3.2, p. 462 | Equivalent shear V + 1.6 T / b against the design shear strength. The torsion counts up to the cracking torque. |
| Beams | Shear and torsion against the real strength of the hoops | Decides | ACI 318-25 §A.11.3.2, p. 630, and §18.6.5.2, p. 333 | The hoops alone at their real yield strength, without safety factors. The concrete of a yielding end does not count. |
| Joints | Shear of the beam-column joint | Decides | NBC 105:2025 Annex A §4.4.1, pp. 70–72 | Shear in the middle of the joint against its concrete and its hoops, at every saved step. |
| Walls | Strain of the horizontal bars | Decides | IS 1786:2008 Table 3; NBC 105:2025 main code §9.3.3.2, p. 48 | Yield strain of the horizontal bars, 550 / 200,000 = 0.00275. |
| Walls | Strain of the diagonal concrete | Decides | IS 456:2000 §38.1(b), p. 69; NBC 105:2025 main code §9.3.3.2, p. 48 | 0.0035, the largest concrete strain of the code. |
| Walls | Shear angle of the piers | Decides | FEMA 356 Table 6-19, p. 6-52; NBC 105:2025 main code §9.3.3.2, p. 48 | 0.60 % for life safety. |
| Walls | Shear of the whole wall against its expected strength | Decides | PEER 2017/06 Eq. 4-2, p. 4-29 | Expected shear strength of a wall with small bending strains. |
| Walls | Shear of all walls of one direction | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE/SEI 7-22 Eq. 16.4-1, p. 190; ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 | 1.3 times the shear against 0.75 × 0.9 of the expected strength. The concrete alone or its steel plate alone, never both added. |
| Walls | Shear of a single pier | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE/SEI 7-22 Eq. 16.4-1, p. 190; ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 | 1.3 times the shear against 0.75 × 0.9 of the expected strength. The concrete alone or its steel plate alone, never both added. |
| Walls | Shear of all walls of one direction, as if they had no plate | Comparison | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE/SEI 7-22 Eq. 16.4-1, p. 190 | The same rule for the concrete alone, as if the wall had no steel plate. It shows why the plate is there. |
| Walls | Shear of a single pier, as if it had no plate | Comparison | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE/SEI 7-22 Eq. 16.4-1, p. 190 | The same rule for the concrete alone, as if the wall had no steel plate. It shows why the plate is there. |
| Walls | Vertical concrete strain at the wall ends | Decides | ACI 318-25 §A.11.3.2.1(c), p. 630 | 0.005. Below it the shear strength of the rule holds. |
| Walls | Vertical bar strain at the wall ends | Decides | ACI 318-25 §A.11.3.2.1(d), p. 630 | 0.01. Below it the shear strength of the rule holds. |
| Walls | Residual shear in RC and jamb links | Comparison | ACI 318-25 §A.11.3.2.1.1, p. 630 | Expected strength 1.5 (2 √f'ce + ρ fy) for the shear that the steel plate does not carry at the same moment. |
| Walls | Total demand on gross RC reference screen | Comparison | NBC 105:2025 Annex A §5.2, pp. 76–77 | 0.62 √fck of a solid concrete wall that takes the whole shear. The rule belongs to ULS design, and the steel plate carries this shear in our walls. |
| Walls | Horizontal steel, minimum only for plated piers | Decides | NBC 105:2025 Annex A §5.2, pp. 76–77 | Least horizontal steel of the wall. Piers with a steel plate need the minimum only. |
| Walls | Gross RC bar reference without plate | Comparison | NBC 105:2025 Annex A §5.2, pp. 76–77 | Horizontal steel of a solid concrete wall without a plate. |
| Steel plates | Shear in the plate itself | Decides | ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 | 0.9 × 0.6 Fy of the plate area. |
| Steel plates | Vertical strain of the plate | Decides | ACI 318-25 §A.11.3.2.1(c)–(d), p. 630 | 0.005 in compression and 0.01 in tension, the limits of the wall around the plate. |
| Steel plates | Axial force, bending and shear of the plate at the same time | Comparison | ANSI/AISC 341-22 Table A3.2, p. 9.1-6 | Real yield strength 1.1 Fy for axial force, bending and shear together. At 1 the plate yields, and then its strain decides. |
| Coupling beams | Shear | Comparison | NBC 105:2025 Annex A §5.5(2), Eq. 5.5.2(b), p. 79 | Strength of the diagonal bars, 2 Asd fy sin α, without the 0.87 of the design. A yielded beam stays at 1, and its rotation decides. |
| Coupling beams | Hinge rotation after yield | Decides | Naish et al. 2013, Table 5, p. 1074 | Rotation at which the strength starts to fall in tests of diagonally reinforced coupling beams. |
| Braces | Shortening after buckling | Decides | ANSI/AISC 342-22 Table C3.4, p. 38; NBC 105:2025 main code §9.3.3.2, p. 48 | Shortening after buckling for life safety. |
| Braces | Extension after yield | Decides | ANSI/AISC 342-22 Table C3.4, p. 39; NBC 105:2025 main code §9.3.3.2, p. 48 | Extension after yield for life safety. |
| Braces | Way from the longest to the shortest state | Comparison | Ashwin Kumar and Sahoo 2018, Eqs. 2–3, p. 359 | Expected way to fracture of hollow tubes. Our braces are shorter than the tested ones, so it only informs. |
| Braces | Tension | Comparison | ANSI/AISC 360-22 §D2(a), Eq. D2-1, p. 16.1-32 | Yield strength Fy Ag without a safety factor. Above 1 the brace yields, and then its extension decides. |
| Braces | Compression | Comparison | ANSI/AISC 360-22 §E3, Eq. E3-1, pp. 16.1-40–41 | Buckling strength without a safety factor. Above 1 the brace buckles, and then its shortening decides. |
| Dampers | Force with the design margins | Decides | Project rating 3,000 kN; margin after ASCE/SEI 7-22 §18.2.4.6, p. 207 | The larger of the recorded force and 1.15 Cd (1.3 v)^α. The rating is a project value until a maker confirms it. 130 % of the speed comes from the code. |
| Dampers | Stroke with the design margins | Decides | Project rating ±125 mm; margin after ASCE/SEI 7-22 §18.2.4.6, p. 207 | 1.3 times the stroke and 10 mm. The rating is a project value until a maker confirms it. 130 % of the movement comes from the code. |

| Document | Authors or publisher | Year | Link |
|---|---|---|---|
| NBC 105:2025 Seismic Design of Buildings in Nepal (Second Revision) | Department of Urban Development and Building Construction, Government of Nepal | 2025 | <https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf> |
| Deformation Capacity Limits for Reinforced Concrete Walls | Shegay A.V., Motter C.J., Elwood K.J., Henry R.S. | 2019 | <https://doi.org/10.1193/080118EQS193M> |
| Theoretical stress-strain model for confined concrete | Mander J.B., Priestley M.J.N., Park R. | 1988 | <https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)> |
| ACI CODE-318-25 Building Code for Structural Concrete—Code Requirements and Commentary | American Concrete Institute | 2025 | Private copy, not in the repository |
| IS 13920:2016 Ductile Design and Detailing of Reinforced Concrete Structures Subjected to Seismic Forces - Code of Practice, with Amendment No. 2 | Bureau of Indian Standards | 2016, 2020 | Private copy, not in the repository |
| IS 456:2000 Plain and Reinforced Concrete - Code of Practice | Bureau of Indian Standards | 2000 | Private copy, not in the repository |
| IS 1786:2008 High Strength Deformed Steel Bars and Wires for Concrete Reinforcement — Specification | Bureau of Indian Standards | 2008 | Private copy, not in the repository |
| FEMA 356 Prestandard and Commentary for the Seismic Rehabilitation of Buildings | American Society of Civil Engineers for the Federal Emergency Management Agency | 2000 | Private copy, not in the repository |
| Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03 | PEER Tall Buildings Initiative | 2017 | <https://peer.berkeley.edu/publications/2017-06> |
| ASCE/SEI 7-22 Minimum Design Loads and Associated Criteria for Buildings and Other Structures | American Society of Civil Engineers | 2022 | <https://doi.org/10.1061/9780784415788> |
| ANSI/AISC 341-22 Seismic Provisions for Structural Steel Buildings | American Institute of Steel Construction | 2022 | Private copy, not in the repository |
| Reinforced Concrete Coupling Beams—Part II: Modeling | Naish D., Fry A., Klemencic R., Wallace J. | 2013 | <https://doi.org/10.14359/51686161> |
| ANSI/AISC 342-22 Seismic Provisions for Evaluation and Retrofit of Existing Structural Steel Buildings | American Institute of Steel Construction | 2022 | Private copy, not in the repository |
| Fracture ductility of hollow circular and square steel braces under cyclic loading | Ashwin Kumar P.C., Sahoo D.R. | 2018 | <https://doi.org/10.1016/j.tws.2018.06.005> |
| ANSI/AISC 360-22 Specification for Structural Steel Buildings | American Institute of Steel Construction | 2022 | Private copy, not in the repository |

## Comparisons above 1

`READINGS` holds five comparisons of the member review that stood above 1 on 2 January 2027: net concrete of a wall, plate alone, whole wall at 345 MPa, coupling beam with pull, and beam cover. Each one has its clause with the page, the reason and the checks that decide. The size report, Excel, Word and the review tables use the same words. Values stand in [Readings.csv](../../../validation/20270102_PAIR_BARS/Tables/Readings.csv).
