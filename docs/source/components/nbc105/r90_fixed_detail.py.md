# R90 opening schedules and fixed-section comparisons

From a retained layout use **More tools → M0–M6 member checks**, then **Open bar schedule and flags**. The same control is available from the linked Studio launchers. The [seven-layout summary](../../../../REPORTS/STUDIES/R90/Standalone/README.md) describes the results. These are calculations on saved linear actions. The solver and the active bar schedules stay unchanged.

## Opening schedule

Government of Nepal, DUDBC, *NBC 105:2025, Seismic Design of Buildings in Nepal*, Annex A §§5.5–5.6, pp. 78–79 and Fig. 5-1. For each edge take the larger adjoining grid estimate, rounded up to whole interrupted bars. Two curtains and half per edge cancel. Provide 3, 4 or 5 additional D36 bars **per curtain at each jamb**, over the full 3,800 mm storey. The jamb run is the minimum width occupied by this row at one diameter clear. The top and bottom face rows are each six D36 bars. Count a row once where it also serves as edge trim. Use the lower header for the sill where continuous. The base sill needs its own support detail.

The proposed face area is 6,107 mm² against 5,969 mm² estimated replacement and a 10,800 mm² limit per face. Keep 40 mm cover, 16 mm link allowance, one 36 mm bar layer and 36 mm clear before the diagonal cages. The reduced search envelope changes the diagonal angle, never the 600 × 1,500 mm concrete. Use the common design envelope including compression and the greater of shear and 2M/L. No face steel contributes to the diagonal check. The compression interaction is a research assumption. Confirm actual grid offsets, shear on critical horizontal planes, confinement, continuous bar paths and three-dimensional intersections before adoption.

## Supplier sizes and development

Panchakanya Steel (P) Ltd., *500XD Extra Ductile*, supplied Steel 500XD_leaflet_2.pdf, p. 2 lists both 36 and 40 mm with a double asterisk. Confirm availability, certification and ductility for the order. Retain design fy = 500 MPa. Bureau of Indian Standards, *IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings*, §§8.5.2, 8.5.10–11, Table 7, pp. 13–14 and *IS 456:2000, Plain and Reinforced Concrete — Code of Practice*, §26.2.1.1, pp. 42–43. For individual uncoated deformed bars in M45 use 1.25 db fy / (4 × 1.9 × 1.6) for the yielding sensitivity, rounded up in mm. Available straight seat is 2,000 − 40 − 16 − db/2. The independent NBC diagonal comparison uses 1.5 × 36 db.

| Diameter, mm | Face bars | Face extension, mm | Face margin, mm | Straight diagonal margin, mm |
|---:|---:|---:|---:|---:|
|32|8|1645|283|200|
|36|6|1851|75|−18|
|40|5|2056|−132|−236|

This is a straight plan screen. Keep diagonals at D32 or smaller. D40 remains an option in the frame trial. Verify lap, bend, bar support and joint details independently.

## Separate comparisons

* NBC Annex A §5.1 item 3, p. 76 requires a wall length to thickness ratio of at least four. The local opening segment is 2,000 / 600 = 3.333. The 12 m line gives 20. Each short segment lacks 400 mm under the local interpretation. Compare both recorded end cuts against the saved wall shear limit and retain the geometric flag independently.
* NBC Annex B §6.2, p. 94 is a separate applicability sensitivity for adjacent members. Keep gravity intact, apply 1.1 × 1.25 × 2 to earthquake components and retain correlated ESM signs and MRSM sign permutations. Use a common Fe500 option per object across every adjacent occurrence. Rank by number of MRSM flags, total flags, excess peak and area. Column steel is limited to 1–4% under Annex A §4.2.2, p. 65. Beam trials use two symmetric layers per face and an effective-depth area cap. This checks axial force and bending only. Recheck joint hierarchy, shear, ties, splices and development if changing cages.
* IS 16700 §8.5.8, p. 13 and IS 456 Table 20 give the separate shear screen. Keep 4 MPa for M45, reduced to 2 MPa for tension in any saved combination or for coupling beams. At fixed V and width, d required in mm is 1000 V in kN divided by width in mm and limit in MPa. Full concrete depth gives an optimistic lower bound on utilization. A value above one rules out a reinforcement-only solution at unchanged demand. Service results are diagnostic.

The report signature records layout, configuration, load and bar identities. The GUI checks the selected model, configuration and design file plus the linked schedule and summary files before displaying the proposal. Regenerate both Studio projects after producing a fresh report.

See the [follow-up on the 46 ESM flags](r90_followup.py.md) for revised beam, column, joint and anchorage checks.
