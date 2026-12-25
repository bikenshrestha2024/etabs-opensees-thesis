# Slab design

[Source](../../../../components/nbc105/slab_design.py) · [Test](../../tests/test_slab_design.py.md) · [Reinforcement design](reinforcement_design.py.md) · [Member table](member_design_table.py.md)

Bending, shear, deflection and vibration of every floor panel between the beams. The reinforcement design runs it and writes `Slab_Design.csv`.

| Check | Rule |
|---|---|
| Load | 1.2 dead + 1.5 live, NBC 105:2025 §3.6.1, printed p. 19 |
| Moments | IS 456:2000 Table 26, p. 91, with the edge case read from the neighbouring panels |
| Steel | IS 456:2000 Annex G §G-1.1, p. 96; at least 0.12% of the section, §26.5.2.1; bar spacing at most 3d or 300 mm, §26.3.3, p. 46 |
| Shear | IS 456:2000 Table 19, p. 73, times k of §40.2.1.1, p. 72 |
| Deflection | elastic plate, then cracking, creep and shrinkage of Annex C, pp. 88–89. Limits of §23.2, p. 37: span/250 in the end, and span/350 or 20 mm after the partitions stand |
| Vibration | first frequency of a hinged plate at least 3 Hz, IS 16700:2023 §5.6.3 |

NBC 105:2025 has no design rules for a floor panel, so IS 456:2000 gives them.

`plate` solves the plate equation by finite differences for the edges of each panel. The tests compare it with the textbook values 0.00406 (hinged square), 0.00126 (fixed square) and 0.00772 (hinged, sides 1 to 1.5).

The equations are solved by plain band elimination. `numpy.linalg` starts a second thread library beside the one of OpenSees, and Python then stops with OMP Error 15, for example in Spyder after a solver run. The slab design therefore needs no special settings.

## Assumptions

- Clear cover 20 mm. Creep coefficient 1.6 (loading at 28 days, §6.2.5.1) and shrinkage 0.0003 (§6.2.4.1).
- 30% of the live load stays on the floor and creeps.
- The effective second moment of area at the middle of the short span holds for the whole panel, which is on the safe side.
- The span is measured between beam faces plus the effective depth, §22.2, p. 35.
- The floor loads come from `Gravity_Source_Load_Detail_V131.csv` of the export. Without that file the slab is not designed.
- Punching, openings, floor forces between the outriggers and the walls, and bar curtailment are not checked.

## Inverted-V centre wall study

Panel concrete shear resistance uses the material grade in IS 456 Table 19. The M30 and M35 columns differ from M40 and above. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).
