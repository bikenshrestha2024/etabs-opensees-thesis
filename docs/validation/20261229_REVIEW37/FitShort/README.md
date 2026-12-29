# Geometry of the four storey 13 beam alternatives

The script takes an outputs root and an unused destination. It reads the frozen seven model digests, frame sections and referenced Cage17 records. It verifies both ends of each beam, the wall returns, four equal 1500 mm segments, the apex node, the exterior column cage and both exterior companion cages. It never calls a solver. Raw steel at the apex records only BRACE frame IDs in the source geometry. Device assignment and runtime replacement require separate records.

## Candidate dimensions

The 6000 mm joint spacing, the fixed wall-side transfer plane 650 mm from the wall intersection and the assumed exterior plane 650 or 675 mm from the column centre give the tested clear spans. The second exterior option reserves 25 mm beyond the 1300 mm column face. These are assumed support locations. In the absence of a designed collector they do not establish the analytical support location. The depth check uses four times D against the clear span under [NBC 105:2025 Annex A §4.1.1(c)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83). This requires confirmation of the beam classification and the connection detail. Section 4.1.2(d) requires exterior bottom anchorage to be evaluated in tension. A surface termination alone does not satisfy it.

| Alternative | Square mm | Wall / exterior plane mm | Clear span mm | Extra projection before 4D mm | Side bars on each side, top to bottom | Minimum cage clearance mm |
|---|---:|---:|---:|---:|---|---:|
| S1150 | 1150 | 650 / 675 | 4675 | 75 | Ø28, Ø28, Ø28 | 43.167 |
| S1168 | 1168 | 650 / 675 | 4675 | 3 | Ø28, Ø25, Ø28 | 44.667 |
| S1175 | 1175 | 650 / 650 | 4700 | 0 | Ø25, Ø28, Ø25 | 45.25 |

The projection budget covers both ends combined. It gives no tolerance for construction, nonplanar support surfaces or plate seating. Capacity, joint hierarchy and gravity changes require independent checks using each geometry. Cross-reference the beam strength screens using the profile, beam and end. Never infer support adequacy from the clearance table.

## Bar layout

Use u along the signed X return, v along the signed Y wall and z relative to the beam centre. Returns.csv provides orientation. Exterior.csv identifies the opposite column, the transverse beams, and the midpoint per layout. The wall intersection has v = 0. The column centre has v = −6000. All bar lengths, clearances and coordinates in Bars.csv are in millimetres. Top and bottom Ø40 centres are 76 mm from the extreme face, which allows 40 mm cover and a Ø16 link. The three side rows are at quarter-depth stations with 70 mm edge offsets. Each beam profile retains the 9/9 wall, 5/13 middle and 5/5 exterior main bars per top/bottom face used by its strength screen. Positions form a nested grid.

For S1168 the grid runs from −508 through +508 at 84.667 mm nominal pitch. Index 0 is the centre. Five positions at 0, ±3 and ±6 share the full beam length on each face. The wall nine add ±1 and ±4. The middle thirteen use all positions along the bottom. Rounding in the tables is for display. Outer links have a nominal 48 mm centre offset. This grid does not show where added bars start or stop. Check cutoffs, development, hooks, links, cross-ties, congestion at the brace or damper apex, and hardware clearances. In particular, the five common positions give no anchorage credit at the exterior column. The clear wall and column end segments before entering the middle zone measure only 850 mm and 825 mm in S1168.

## Projections and transfer still held

Dimensions.csv compares full straight extensions through the exterior column with bar axes stopped at the trial transfer plane. The former test extends through the far column face, including the side bars. Opposing X steel is projected across the joint. Each through-clash count counts a Y bar once per family with negative surface separation. Column overlap and X-bar overlap can both affect the same bar. The distances for stopped bars use conservative round envelopes at their endpoints. X bars are projected across the whole beam width. The column check uses the union of the two column bar sets. It excludes ties, embed plates, bolts, welds, slab steel and concrete cover at connector ends. All transfer zones remain held.

The table for S1168 shows 10 of 16 exterior projected Y bars intersecting column steel and 16 of 16 intersecting transverse bars under centred alignment. Shifting the top levels flush or reducing the X sections to 1175 or 1150 square leaves at least one clash. Sensitivity.csv keeps the original 126 mm X layer depth, adjusts transverse width and side bar placement and checks two vertical alignments. No companion section is changed in the model. A new X section would need its own capacity and anchorage checks.

Both receiving planes stop before the projected wall plates or column core. The wall geometry is the 55 mm uniform overlay on 36 mm source cells in a 600 mm wall. The collector at the wall must transfer actions across the X beam and into the plated return system. The exterior face must develop the tension steel and transfer shear, moment and torsion into the joint without cutting longitudinal bars or ties. Hardware.csv lists diameter bounds by geometry alone. The centre spacing is the upper diameter for two equal touching heads. At 76 mm edge distance there is room for 72 mm diameter with a 40 mm clear edge, or only 40 mm when a Ø16 link occupies that same plane. No specified anchor, plate or weld is verified. Exterior and wall face locations remain proposals. Direct development, alternate head and link planes, connection cyclic behaviour and a rerun with actual receiving stiffness remain open.
