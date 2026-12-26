# Reinforced concrete section design

[Source](../../../../components/nbc105/rc_section_design.py) · [Design stage](reinforcement_design.py.md) · [Annex A checks](annex_a_rc_detailing.py.md)

Strength and bar choice for one section. It holds no project data.

| Item | Rule |
|---|---|
| N–M strength | IS 456:2000 §38.1 stress block and Fe500 curve, strain planes of §§38.1 and 39.1 |
| Beam bars | NBC 105:2025 Annex A §4.1.2: minimum, 2.5 % maximum, half the top steel at the bottom of the column face |
| Beam hoops | IS 456 §40.4 with Table 19 and §41 torsion, spacing of Annex A §4.1.3. `hoop_shear` gives the shear they were chosen for: analysis, yielding member or brace pull, whichever is largest |
| Column bars | Annex A §4.2.2, 1 to 4 %. Biaxial bending by IS 456 §39.6 |
| Column hoops | Annex A §§4.2.3 and 4.3 |
| Wall bars | Annex A §§5.1 to 5.4, end zones and construction joints included |
| Coupling beams | Annex A §5.5(2) and Eq. 5.5.2(b), diagonal bars for shear, bending and axial force |

The bar menus hold common sizes. The first menu entry that meets every rule is taken, so the result is a small choice and not an optimum.

The public section functions link to this table. The references identify the calculation basis. Confirm actual bar layouts and connection capacities separately.

## Diagonal bars of a coupling beam

`diagonal_steel_mm2` gives the area of each diagonal, `(V / sin α + |N| / cos α) / (1.74 fy)`. NBC 105:2025 Annex A §5.5(2), printed p. 79, says that the diagonal bars alone carry the shear, the bending and the axial compression. Eq. 5.5.2(b) holds only V. The second term follows from the equilibrium of two straight diagonals and is a reading for the supervisor to confirm. V is the larger of the shear and 2M / span. A tension N counts in the same way.

`diagonal_groups` lists the cages that fit. One diagonal of each direction lies on each side of the mid-plane, 2 to 4 bars side by side, with 40 mm cover, 16 mm hoops and a clear gap of at least 25 mm or one bar. The angle starts at 33° and falls in steps of 0.25° until the cage stays inside the cover at the wall face. A cage deeper than 300 mm has two overlapping hoops (Annex A §4.3, printed pp. 67–70). The [detail schedule](anchored_detail.py.md) uses the same function.

`coupling_beam_bars` takes the lightest group that carries the force and passes between the vertical bars of the wall. It accepts arrays, so that V and N of the same combination stay together. `horizontal_bars` prefers bars up to 20 mm, because a 25 mm bar pushes the vertical bars 5 mm further into this space.

## Inverted-V centre wall study

IS 456 Tables 19 and 20 now distinguish M30 and M35 from M40 and above. The optional wall cage search targets 4% after rounding bar counts, following NBC Annex A §5.3(4). See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

`saved_cage(row)` rebuilds the column cage of a saved design, with its pairs and the third bar in each corner (`corner_bars`). `bar_text(row)` writes the bars for the tables. Every reader of a saved design uses these two, so a new bar arrangement needs one change only.

## Joint routing proposal

[Size480 3D cages and IS shear](../nbc105/size480_cages.py.md) uses a separate bar layout and recomputes section resistance. An explicit column interaction curve can represent redistributed bar groups. Original layouts and the earlier report command are preserved.

## Reversing beam shear

Pass the opposite face for a reversible beam. With a common action envelope the selector evaluates each face at its own effective depth. It requires the greater total steel, greater outer-leg steel for torsion and tighter pitch, and checks maximum stress independently. The concrete contribution field corresponds to the governing total area. `both_tension_faces` identifies these rows. [Worked check and archive limits](../../../validation/20261226_FLOOR550/Hoop_review.md).
