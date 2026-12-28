# CHS457 M45 frame beam reinforcement

[Members](../../REPORTS/STUDIES/CHS457/BeamBars/Members.csv) · [Bar marks](../../REPORTS/STUDIES/CHS457/BeamBars/Marks.csv) · [Section checks](../../REPORTS/STUDIES/CHS457/BeamBars/Schedule.csv) · [End details](../../REPORTS/STUDIES/CHS457/BeamBars/Ends.csv) · [Action summary](../../REPORTS/STUDIES/CHS457/BeamBars/Summary.csv)

**Research section schedule for M0–M6. Anchorage, joint routing and bar transitions remain open.** Use one row per physical beam and one bar mark per zone in all seven layouts. Coupling beams are a separate family. No nonlinear history or new structural solve is included.

## Reading the schedule

Look up the beam or plan endpoints in Members. Read the start, middle and end marks in the model direction, then use Marks for quantities, diameters, layers and links. The counts on each face are totals, equally divided across the indicated layers. The side bars are additional. Blank middle means the two end zones cover the modelled beam. Schedule gives model stations and the governing force sets, with M in kN m, V in kN and dimensions in mm. Stations identify analysis zones. Curtailment and development require separate lengths beyond those zones.

Thirty plan locations repeat over 25 levels. Each ordinary band has one mark per location over its full span. Levels 12, 13, 24 and 25 retain independent end and middle choices because the transfer actions change there. Overall, 658 of 750 spans have a single mark throughout. The 1,786 zones use 50 face combinations and 61 marks including link pitch.

| Ordinary storeys | Mean top plus bottom area, mm² per span | Closed vertical links |
|---|---:|---|
| 1–11 | 7,441 | 4 legs Ø12 at 100 |
| 14–18 | 6,362 | 4 legs Ø12 at 100 |
| 19–23 | 4,886 | 4 legs Ø12 at 100 |

Use the scheduled 4 legs Ø12 at 75 throughout transfer spans. All beams are 480 × 1000, M45 with Fe500 bars. The trial uses 29 clear cover to the link, retaining the 41 mm model inset to the inside of the link. Confirm cover against exposure and fire requirements. Set the first link within 50 of the face. The trial 135° return is 72. Engage peripheral steel and alternate cross ties as applicable. Add two Ø16 per side at depths 350 and 650 from the top, reflected in both moment capacities. Verify availability and ductility certification, including for Ø36 and Ø40. No bar bundles have been used.

## Force basis and limits

The builder verifies the seven archived CHS457 M45 domains, their geometry, reference cages and force files. Earlier SHS reinforcement areas, moment resistances, brace-pull and action floors constrain the search. Force columns labelled measured come from the target CHS457 records. A carried floor can exceed those readings. The 266 signed and bounded cases cover full gravity, factored gravity, ESM and scaled MRSM at ULS and SLS. The eight IS initial stability cases per layout, Annex B amplification and the separate wall shear sensitivity remain outside this envelope. The ULS ESM comparison is included. No force is inferred from a support reaction alone.

* Apply [NBC 105:2025 Annex A §§4.1.1–4.1.3, printed pp. 60–64](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=82) to span and reinforcement limits, face continuity and reversed plastic-end shear. Require half the top area at each bottom end and one quarter of the larger end top area through the span. Use both moment directions and the larger opposing pair times 1.4 divided by clear span. Deduct the half column width or 300 mm wall allowance at the beam ends. Envelope released gravity shear from the recorded 1D + 1L, 1.2D + 1.5L and 1D + 0.3L cases. Two linear estimates of 1D + 0.5L use (2 full + 5 preload)/7 and 3 full − 5 strength/3. Include the larger and preserve prior floors. These are linear reconstructions.
* Check flexure at the saved cut stations using concurrent signed actions or independent MRSM bounds. The recorded beam axial component is zero under the diaphragm assumptions. The reader rejects a nonzero axial change above numerical tolerance. The action summary peak covers these section moments including equivalent torque. The separate transverse peak includes capacity shear, retained pull, maximum analysis shear and torque, using both effective depths. The section model uses IS 456:2000 §§26.3, 26.5, 38, 40 and 41, including Table 20, outer torsion legs and an extra link check neglecting concrete shear resistance. [Calculation basis](../source/components/nbc105/rc_section_design.py.md)
* Highest flexural use is 0.991234 at beam 1088 START, level 19, M2 ESM ULS. Highest equivalent shear is 3.995837 MPa against 4.0 MPa at beam 387 START, level 13. This includes the retained 1,649.896 kN brace-pull allowance. The 0.998959 ratio has very little margin. The separate link-only ratio peaks at 0.965932. No linear section exceedance was found. SLS values here are demand comparisons. Crack widths and deflections require their own checks.

## Unresolved details

[Annex A §§4.4.2–4.5.1, printed pp. 72–75, Figs. 4-11 and 4-12, Table 4.3](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=94) govern development and splices. Printed Eq. 4.4.2(b) shows ≮. The trial uses the larger of the formula and the column depth less 40 mm, with 12-diameter tails. The 8-diameter inside mandrel is a trial assumption. Straight length is 36 diameters for Fe500 in M45.

* The individual projected lanes clear the proposed column verticals at 1,250 ends. The smallest gap is 11 mm and 982 ends have less than the 25 mm coordination target. The lane test allows each face to move independently through an equally spaced 40-bar column perimeter. It excludes orthogonal beam bars, actual tie bends, coincident cages, placement tolerances and plate connectors. A positive lane gap alone cannot release a joint.
* All 550 exterior ends have a possible confined stub projection of 225–400 mm in the two-dimensional bending check. At level 13 the rectangular bounds for beams 287, 295, 321 and 331 overlap. In the 400 mm projection, stagger the vertical returns of the single 4Ø40 layers at 210 and 305 beyond the far column face. Use 180 centre-line bend radii and 480 tails. With x along the beam and z down from the top, the near path has x + z ≤ 210 + 721. The far quarter circle lies beyond its chord x + z = 305 + 759. The diagonal separation is at least 133/√2 mm. The two straight far segments are at least 95 and 218 mm away respectively. Subtract 40 for a lower bound of 54.0 mm clear between opposing hooks. The coordinated bar paths through the entire cage remain open.
* At 25 kN/m³, the 550 full-width projections would contribute 2,062.2 kN of dead load before overlap deductions. The saved analysis excludes that weight. Any adopted stub needs a confined load path and a revised mass and force run.
* Of 700 interior ends, 456 face a different bar pair across the support. The 250 wall ends require verified development past the wall reinforcement, plate and connectors. Confirm the continuity of each transition and recheck shifted bar centroids.
* No beam lap is scheduled. The simplified clear window is shorter than the largest straight development length in 540 spans. Even where it fits, avoid joints, hinge zones and the applicable end exclusion lengths. Detail staggered continuity and qualified mechanical connections before release.

[Builder and reproduction](../source/components/nbc105/chs457_beam_bars.py.md) · [Column and joint checks](CHS457_COLUMN_BARS.md) · [Archived frame basis](CHS457_DETAIL.md)
