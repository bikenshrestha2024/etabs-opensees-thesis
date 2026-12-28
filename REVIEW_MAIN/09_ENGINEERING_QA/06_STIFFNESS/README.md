# 06 — How the stiffness is calculated

**Date** 25 December 2026 · **Layouts** M0 to M6, beams 480 × 1,000 mm · **Status** research output, not a design approval

[Excel file with all formulas](../../../REPORTS/ALL_LAYOUTS/STIFFNESS/Stiffness_Basis.xlsx) · [Word report](../../../REPORTS/ALL_LAYOUTS/STIFFNESS/Stiffness_Basis.docx) · [Launcher 41](../../../docs/programs/STOREY_STIFFNESS.md) · [Q&A home](../README.md)

## Q. How is the stiffness calculated?

1. **Member.** Gross stiffness from the concrete modulus and the dimensions, times the factor for cracked concrete in NBC 105:2025 Table 3-1 (printed p. 19).
2. **Building.** OpenSees joins all members in one model on the 32 supports and adds P-Delta under the seismic weight. No storey stiffness is typed in.
3. **Storey.** The floors are pushed sideways. Storey stiffness is the storey shear divided by the movement between two floors: **K = V / δ**.
4. **Check.** A storey is soft if K is below 70% of the storey above, or below 80% of the mean of the three storeys above (NBC 105:2025 §5.4.1.2, printed p. 33).

**Correction of 26 December 2026.** M3 has soft storeys in direction X at ULS. The first version of this page found none, with 0.714 as the lowest ratio. That model had shells above the doors. The coupling beams are beam elements now and are softer, so the core is softer too, and the steel belt at storey 13 stands out more.

| ULS, direction X | Beam elements, no plate in the walls | Beam elements, 28 mm plate in the walls | Soft storeys with the plate |
|---|---|---|---|
| M0 | 1.033 / 1.067 | in work | |
| M1 | 0.848 / 0.896 | 0.886 / 0.931 | none |
| M2 | 1.033 / 1.067 | 1.036 / 1.074 | none |
| M3 | **0.656 / 0.742** | 0.709 / **0.786** | 10 and 11 |
| M4 | 0.769 / 0.844 | 0.810 / 0.878 | none |
| M5 | **0.658 / 0.741** | 0.712 / **0.785** | 10 and 11 |
| M6 | 0.770 / 0.844 | 0.812 / 0.878 | none |

First number: K divided by K of the storey above, limit 0.70. Second number: K divided by the mean of the three storeys above, limit 0.80. The load is the static load of NBC 105:2025 main code §6.3 with its accidental eccentricity averaged out, without P-Delta. Direction Y and SLS have no soft storey in M3.

What it means: a soft storey is a vertical irregularity (main code §5.4.1.2, printed p. 33). It is not a failed member. The static method alone is not allowed at ULS for an irregular building (§3.2.1, printed p. 17). The design also uses the response spectrum method, which is allowed for all types of structures (§3.2.2, printed p. 17), and the drift stays far below its limit. Dampers in place of the steel belt keep M4 and M6 above both limits without plates.

The tables and the example below belong to the first version.

![How storey stiffness is measured](Stiffness_Method.png)

## Stiffness of the members

Ec = 5000√fck = 5000 × √45 = 33,541 MPa (IS 456:2000 Cl. 6.2.3.1, printed p. 16). NBC 105:2025 gives no formula for Ec.

| Member | ULS | SLS | In the model | Source |
|---|---|---|---|---|
| Beam | 0.35 | 0.70 | I × factor | NBC Table 3-1, printed p. 19 |
| Column | 0.70 | 0.90 | I × factor | NBC Table 3-1, printed p. 19 |
| Shear wall, cracked | 0.50 | 0.70 | E × factor | NBC Table 3-1, printed p. 19 |
| Coupling beam above a door, bending | 0.093 | 0.093 | Beam element, I × 0.07 × span/depth, not above 0.30 | PEER 2017/06 Table 4-3, printed p. 4-24, as the rational analysis of NBC §3.4, printed p. 18 |
| Coupling beam above a door, shear | 1.00 | 1.00 | 0.4 EcAg | Same |
| Slab on beams, bending | 0.25 | 0.35 | E/√f and t√f | IS 16700:2023 Table 5, p. 7. Decision of the project owner |
| Slab, in its plane | 1.00 | 1.00 | E × t | Gross |
| Steel brace | 1.00 | 1.00 | E × A | NBC §3.4, printed p. 19 |
| Torsion of 42 beams | 0.10 | 0.10 | J × 0.10 | NBC §3.4, printed p. 19, compatibility torsion only |
| Damper | 0 | 0 | Left out | No stiffness under a slow load |

Example, beam 480 × 1,000 mm: I = 0.48 × 1.0³ / 12 = 0.040 m⁴. E·I = 33,541,020 × 0.040 = 1,341,641 kN·m². At ULS, 0.35 of it is 469,574 kN·m².

## Stiffness of a storey

Example, M3 at ULS in direction X:

| Storey | V (kN) | δ (m) | K = V / δ (kN/m) |
|---|---|---|---|
| 13, with the outrigger | 2,057.66 | 0.00042908 | 4,795,509 |
| 12 | 2,161.69 | 0.00063112 | 3,425,171 |

Ratio = 3,425,171 / 4,795,509 = **0.714**.

![Storey stiffness and ratio to the storey above](Stiffness_by_Storey.png)

## Lowest ratios

First number: K divided by K of the storey above, limit 0.70. Second number: K divided by the mean of the three storeys above, limit 0.80.

| Layout | ULS, X | ULS, Y | SLS, X | SLS, Y |
|---|---|---|---|---|
| M0 | 1.046 / 1.095 | 1.045 / 1.091 | 1.048 / 1.098 | 1.050 / 1.104 |
| M1 | 0.887 / 0.959 | 0.899 / 0.954 | 0.946 / 1.016 | 0.959 / 1.021 |
| M2 | 1.047 / 1.095 | 1.045 / 1.093 | 1.048 / 1.099 | 1.051 / 1.104 |
| M3 | 0.714 / 0.830 | 0.839 / 0.911 | 0.825 / 0.931 | 0.918 / 0.992 |
| M4 | 0.822 / 0.926 | 0.950 / 1.021 | 0.899 / 0.993 | 0.991 / 1.060 |
| M5 | 0.715 / 0.825 | 0.837 / 0.907 | 0.825 / 0.928 | 0.918 / 0.990 |
| M6 | 0.823 / 0.923 | 0.949 / 1.018 | 0.900 / 0.992 | 0.991 / 1.059 |

The same check at ULS with the static earthquake load of NBC §6.3 (printed p. 39) gives the same result. Single values of K change by up to 15%. The lowest ratio of a layout changes by no more than 0.008.

## Which stiffness each analysis uses

| Analysis | Stiffness |
|---|---|
| Gravity, static method, response spectrum, drift, soft storey, linear time history | Elastic model with the factors above, ULS or SLS. Coupling beams are beam elements since the evening of 25 December 2026 |
| Rayleigh period | Same elastic model (NBC §5.1.1, printed p. 28) |
| Nonlinear time history | No table factors for beams, columns, walls and coupling beams. Cracking, crushing and yielding of the materials set the stiffness at every step (NBC §9.3.1.1, printed p. 45) |

## Review comments

1. **Storey 12 of M3 and M5 is close to the limit.** The braces make storey 13 very stiff. Nothing is weak in storey 12. Heavier braces lower the ratio further, so repeat the check after every change of the braces.
2. **K depends on the load.** NBC does not name a load for this check. K also contains the tilt of the floors from the storeys below, so compare ratios and not single values.
3. **Shape of the reference load.** These runs used a straight line (k = 1), because the cases hold no saved period. NBC §6.3 gives k of about 1.6 to 1.7 here. The second load uses the NBC shape and confirms the result. The result file now records k.
4. **Walls are on the soft side.** Table 3-1 names bending only. The model puts the factor on E, so shear and axial stiffness of the wall fall too. Drift comes out larger. [Study of 21 December](../../../docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md).
5. **Beams and columns** have no shear deformation and no rigid length in the joints. The first makes the frame slightly stiffer, the second softer.
6. **Dampers add no static stiffness.** M2 therefore has almost the same storey stiffness as M0.
7. **Stiffness is not strength.** The weak storey check of NBC §5.4.1.1 (printed p. 33) needs the lateral strength of each storey. It is not part of this note.

## How it was checked

- Hand calculation of A, I and J for every section matches the model.
- Small OpenSees models confirm the slab factor, the wall factor and the brace stiffness.
- Excel recalculated all 9,210 formulas. None differs from the value of the program.
- Two different loads give the same result at ULS.
- The clauses of NBC 105:2025 were read in the official PDF.

## Sources

| Key | Title, authors and year | Place | DOI or link | Used for |
|---|---|---|---|---|
| N1 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §3.4 and Table 3-1, printed pp. 18–19 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Cracked stiffness of beams, columns and walls; 10% torsion for compatibility torsion; gross steel |
| N2 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §1.3, printed p. 5, and §5.4.1.2, printed p. 33 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Soft storey: below 70% of the storey above or below 80% of the mean of the three storeys above |
| N3 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §5.4.1.1, printed p. 33 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Weak storey. This is a strength check and is not covered by a stiffness table |
| N4 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §5.1.1 Eq. 5.1(1), printed p. 28 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Rayleigh period from the floor movements of the same model |
| N5 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §5.5.3, printed p. 37 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Storey drift must use the effective stiffness of §3.4 |
| N6 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §6.3 Eq. 6.3(1), printed p. 39 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Share of each floor in the static earthquake force, with the exponent k |
| N7 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §8.1.1.3, printed p. 42, and §9.3.1.3, printed p. 45 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | P-Delta effects in time history analysis |
| N8 | NBC 105:2025 Seismic Design of Buildings in Nepal. Department of Urban Development and Building Construction (DUDBC), Government of Nepal, 2025 | §9.3.1.1, printed p. 45 | [Open](<https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf>) | Nonlinear members must follow yield, loss of strength and loss of stiffness |
| S1 | IS 16700:2023 Criteria for Structural Safety of Tall Concrete Buildings. Bureau of Indian Standards, 2023 | Table 5, p. 7 | [Open](<https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf>) | Bending stiffness of the slab, which stands on beams: 0.25 Ig (strength) and 0.35 Ig (service). Adopted by the project owner |
| S2 | IS 456:2000 Plain and Reinforced Concrete, Code of Practice. Bureau of Indian Standards, 2000 | Cl. 6.2.3.1, printed p. 16 | – | Ec = 5000√fck. The clause expects a scatter of ±20% |
| P1 | Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03, PEER Report 2017/06. PEER Tall Buildings Initiative, 2017 | Table 4-3, PDF p. 73 | [Open](<https://peer.berkeley.edu/>) | Coupling beams of the nonlinear model: bending 0.07(ln/h) EcIg, not above 0.3, and shear 0.4 EcAg |
| P2 | A continuum mechanics based four-node shell element for general non-linear analysis. Eduardo N. Dvorkin; Klaus-Jürgen Bathe, 1984 | Engineering Computations 1(1), 77–88 | [10.1108/eb023562](<https://doi.org/10.1108/eb023562>) | ShellMITC4 element of the walls and slabs |
| P3 | Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls. Kristijan Kolozvari; Carlos N. López; Leonardo M. Massone, 2023 | Engineering Structures 294, 116700 | [10.1016/j.engstruct.2023.116700](<https://doi.org/10.1016/j.engstruct.2023.116700>) | E_SFI_MVLEM_3D wall element of the nonlinear model |
| P4 | Theoretical Stress-Strain Model for Confined Concrete. J. B. Mander; M. J. N. Priestley; R. Park, 1988 | Journal of Structural Engineering 114(8), 1804–1826 | [10.1061/(ASCE)0733-9445(1988)114:8(1804)](<https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)>) | Confined concrete inside the hoops of beams, columns and wall ends |
| P5 | Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading. Sarven Akcelyan; Dimitrios G. Lignos; Tsuyoshi Hikino, 2018 | Soil Dynamics and Earthquake Engineering 113, 488–502 | [10.1016/j.soildyn.2018.06.021](<https://doi.org/10.1016/j.soildyn.2018.06.021>) | Damper as a spring in line with a viscous dashpot |
| W1 | OpenSeesPy: Python library for the OpenSees finite element framework. Minjie Zhu; Frank McKenna; Michael H. Scott, 2018 | SoftwareX 7, 6–11. Command pages elasticBeamColumn, ElasticMembranePlateSection and ViscousDamper | [10.1016/j.softx.2017.10.009](<https://doi.org/10.1016/j.softx.2017.10.009>) | Meaning of the stiffness input of each element |
