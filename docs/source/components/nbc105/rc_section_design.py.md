# Reinforced concrete section design

[Source](../../../../components/nbc105/rc_section_design.py) · [Design stage](reinforcement_design.py.md) · [Annex A checks](annex_a_rc_detailing.py.md)

Strength and bar choice for one section. It holds no project data.

| Item | Rule |
|---|---|
| N–M strength | IS 456:2000 §38.1 stress block and Fe500 curve, strain planes of §§38.1 and 39.1 |
| Beam bars | NBC 105:2025 Annex A §4.1.2: minimum, 2.5 % maximum, half the top steel at the bottom of the column face |
| Beam hoops | IS 456 §40.4 with Table 19 and §41 torsion, spacing of Annex A §4.1.3 |
| Column bars | Annex A §4.2.2, 1 to 4 %. Biaxial bending by IS 456 §39.6 |
| Column hoops | Annex A §§4.2.3 and 4.3 |
| Wall bars | Annex A §§5.1 to 5.4, end zones and construction joints included |
| Coupling beams | Annex A Eq. 5.5.2(b), diagonal bars |

The bar menus hold common sizes. The first menu entry that meets every rule is taken, so the result is a small choice and not an optimum.

The public section functions link to this table. The references identify the calculation basis. Confirm actual bar layouts and connection capacities separately.

## Inverted-V centre wall study

IS 456 Tables 19 and 20 now distinguish M30 and M35 from M40 and above. The optional wall cage search targets 4% after rounding bar counts, following NBC Annex A §5.3(4). See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

`saved_cage(row)` rebuilds the column cage of a saved design, with its pairs and the third bar in each corner (`corner_bars`). `bar_text(row)` writes the bars for the tables. Every reader of a saved design uses these two, so a new bar arrangement needs one change only.

## Joint routing proposal

[Size480 3D cages and IS shear](../nbc105/size480_cages.py.md) uses a separate bar layout and recomputes section resistance. An explicit column interaction curve can represent redistributed bar groups. Original layouts and the earlier report command are preserved.
