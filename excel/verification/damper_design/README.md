# Taylor fluid viscous dampers and NBC 105:2025 wall review

[Open the Excel workbook](Taylor_FVD_Design.xlsx). Download a working copy before filling the blue fields. Amber examples are synthetic. They do not represent the 25-storey model. This workbook does not assign devices, change the OpenSees domain or open ETABS.

## Sizing and placement

1. Use **Bay plan** and **Locations** to review the paired positions. The ETABS plan has lettered grids A, B, C, D, F, G and H. X dampers cross A–B and G–H on numbered grids 3 and 4. Y dampers lie on C, D and F between numbered grids 2–3 and 4–5. Check the endpoint and slope of each diagonal on Storeys 12–13 and repeat at 24–25. Obtain the export and solver IDs from the selected model.
2. In **Sizing** use a separate column per level and axis. A force target is the group force per diagonal at a specified **piston** speed. Establish it from a response study. The sheet inverts the power law, divides the group target among identical independent parallel assemblies and selects the next available metric coefficient for α = 0.40. Review the resulting force excess. The Taylor coefficient list and model numbers are independent.
3. Use **Catalog** to compare units. The first candidate meets the force and stroke screens only. The smaller of the metric and converted imperial force labels is a conservative comparison convention. Obtain the exact configuration and its test data from Taylor. Check clearances, actual stiffness and the complete connection force path separately. Model 17210 has no entry in the supplied stiffness table.
4. Provide the verified extender stiffness in row 14 or calculate it from E, A and flexible length in rows 48–51. An equivalent group link uses the parallel sum of each independent assembly's series stiffness. A shared extender needs its own mechanical model. Check lower, nominal and upper properties through coupled analyses. Update travel, force and velocity envelopes and repeat. Each unit must accommodate the entire stroke.
5. In **Walls** and **Coupling**, check one governing section at a time. Archive the input case, section, actions and output together. Use gross elastic compression for boundary triggers and compatible section analysis for axial force and bending. Check critical planes through openings explicitly.

## NBC shear-wall findings

Government of Nepal, Department of Urban Development and Building Construction, *NBC 105:2025, Seismic Design of Buildings in Nepal*, second revision, Annex A. The printed and PDF page numbers differ by 23 in this copy.

| Printed / PDF | Clause of Annex A | Application |
|---|---|---|
| 76 / 99 | §5.1 | Special walls require 150 mm minimum thickness, increased to 300 mm for buildings with coupled shear walls. Check length/thickness ≥ 4, distributed steel ≥ 0.25% each way, bar diameter, spacing, curtain triggers and continuity to foundations. |
| 77 / 100 | §5.2 | Use the actual web and effective depth. The workbook uses the rectangular approximation 0.8 lw. Above 0.62√fck MPa the section needs redesign. Equality is flagged for review. |
| 78 / 101 | §§5.3–5.4 | Provide boundaries on both sides when extreme compression exceeds 0.20 fck. An existing boundary may stop below 0.15 fck. Use 0.20 lw at each end when required. For a confirmed continuous 12 m wall this gives 2.4 m on each side. Verify the appropriate wall or pier extent before assigning zones around openings. |
| 78–80 / 101–103 | §5.5 | Check the earthquake stress trigger separately from factored shear. When triggered, diagonal reinforcement must carry all specified actions. Eq. 5.5.2(b) gives area along each diagonal. Verify 1.5 Ld anchorage and §4.3 confinement. |
| 79 / 102 | §5.6 | Check shear on critical planes through openings and restore interrupted reinforcement at all four edges, including vertical continuity and horizontal development. |
| 80 / 103 | §§5.7–5.9 | Check the construction joint with compression positive, horizontal anchorage and splicing under §4.5. |

**Spacing discrepancy.** The §5.5.2(b) text on printed page 79 limits special confining transverse reinforcement spacing to 100 mm. Figure 5-1 on printed page 80 labels 350 mm measured perpendicular to the diagonal axis. The adopted project spacing is 100 mm. Check §4.3 separately for any stricter requirement. Do not infer permission to use 350 mm from the drawing.

## Evidence and reproducibility

The **Sources** tab identifies publication titles, issuers, page locators, equations, figures and tables. The code and manufacturer publications have no stated DOI. Hashes identify the reviewed copies. No PDFs are distributed here.

| Key | Reviewed copy | SHA-256 |
|---|---|---|
| T1 | Metric dimensions, Rev 2-2025 | 18332872bb975997f91facb36402918aa757b425cf2a8055cd1e4b32e9cfb781 |
| T2 | FVD brochure, Imperial 2.25 | 2437da84f4974291230c6234a7d7f71a9e4bb9c50d9804ddc308b1f0166b7169 |
| T3 | General Guidelines for Engineers, 3-24 digital | ee1f2fd779d24afa7a03abdb7181533b2d1815bcce54c4d08743f54be65458a4 |
| T4 | Gusset-to-Gusset, Imperial 7.25 | ba78d9b8bef726c6bd9032df44a08d442acecce15bbddc5b61cccf5a98a0da1e |
| T5 | Structural capabilities, Imperial 3.26 | e30f9041596eee313b93aa99db47186d5e454381f3090bae2de0a85229d531e3 |
| N1 | NBC 105:2025, second revision | 9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e |

Recheck the public file with `python -m pytest tests/test_excel_publication.py`. The example expects C = 2,378 kN/(m/s)^0.4, 94 mm required half-stroke and a 17170 screening candidate. The wall example intentionally flags a horizontal steel shortfall. No hardware, design action or wall section is approved by those examples.

## OpenSees workflow

Open **Load path and devices → Taylor Excel** or **NLTHA → Taylor Excel** to save an editable copy, preview groups C–F and stage an inactive candidate. The source export must have its actual outrigger at Storey 13 and the cap at 25. The public workbook has no private placement IDs. A completed independent review enables a separate scenario. The 20-link Storey 13 option is a different case.

The [staging and result guide](../../../docs/source/components/nonlinear_time_history/taylor_case.py.md) covers model binding, CLI commands, coefficient bounds and how to review the force, speed and stroke envelopes. The [wall review guide](../../../docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md) describes the standalone NBC checks for both the piers and shell headers. The Walls and Coupling worksheets are independent section checks. They cannot supply a complete set of model-wide reinforcement or demand evidence.
