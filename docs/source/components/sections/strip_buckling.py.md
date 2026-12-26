# Buckling of a ribbed tube as one section

[Source](../../../../components/sections/strip_buckling.py) · [Test](../../tests/test_strip_buckling.py.md) · [Where it is used](../nonlinear_time_history/buckling_braces.py.md#ribs-on-the-tube)

A code table checks one plate at a time and takes its edges as held. A rib along the middle of a tube face holds the wall only when the rib is stiff enough. If it is too weak, wall and rib buckle together in one long wave, and the table does not see it. This module finds the lowest elastic buckling stress of tube and ribs together.

## Method

- Each face is cut into 8 strips and each rib into 4. A strip has two edge lines. Each edge line moves in three directions and turns.
- Along the brace the strip follows a sine wave. Across the strip the plate bends as a cubic and stretches in a straight line.
- For each half wave length between 60 and 1,700 mm the smallest stress that lets the section buckle is found. The lowest one is used. Longer waves are buckling of the whole brace, which the brace check covers.
- The ends of the wave are free to turn, and the load is even over the section.

The method is the finite strip method of Y. K. Cheung (1968), "The finite strip method in the analysis of elastic plates with two opposite simply supported ends", Proc. ICE 40, 1–7, doi 10.1680/iicep.1968.7709. B. W. Schafer (2008), "Review: The Direct Strength Method of cold-formed steel member design", J. Constr. Steel Res. 64, 766–778, doi 10.1016/j.jcsr.2008.01.022, describes its use for steel sections. Title and DOI of both were checked on Crossref. The papers themselves were not read, and no number comes from them. The strip was derived here and is checked against plate results.

ANSI/AISC 360-22 §E7, printed p. 16.1-49, allows the elastic local buckling stress from an analysis (Eq. E7-5).

## Checks

| Plate | Known factor | This module |
|---|---:|---:|
| Both long edges held, square wave | 4.000 | 4.000 |
| One long edge held, one free, long wave | 0.425 + (b/a)² = 0.4275 | 0.428 |
| Square tube 350 × 16 mm | 4 plates of 334 mm | within 1% |

## Limits

- Elastic buckling only. Welding stresses, initial dents and yielding are not included. The result is used as a width ratio in the seismic table, not as a strength.
- The rib is taken as welded over its full length on both sides.
- The end parts at the gusset plates are not modelled.
