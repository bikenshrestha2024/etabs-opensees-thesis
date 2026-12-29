# Steel braces that buckle

[Source](../../../../components/nonlinear_time_history/buckling_braces.py) · [Test](../../tests/test_buckling_braces.py.md) · [Runner](damped_outrigger.py.md) · [Brace values](../sections/steel_brace_models.py.md)

Used by the `NONLINEAR_RC` level for every steel brace that stays in the model: outrigger, belt and cap braces. Earlier runs used an axial bar that yields at the same force in tension and compression, so a brace could never buckle.

## Model

- Each brace is two force-based fibre members with three integration points each, in corotational geometry.
- Midspan camber is 0.1% of the length, the upper end of the published range. It lies out of the plane of the frame.
- The square tube is rebuilt from the area and second moment of area of the ETABS section.
- `Steel02` uses the project yield strength of 345 MPa and the assembled steel modulus. The [pinned CHS model](../../../validation/20261228_TAPER17/BraceBasis/README.md) uses 200 GPa, with full workpoint length and separate factored and nominal force references. Untagged studies retain the source modulus and historical force comparison. The shape parameters belong to one pipe specimen.
- Stiff springs join both ends to the frame and pass no bending, as the ETABS end releases do.
- Braces are placed before gravity and get no Rayleigh damping. Host braces of dampers are removed first.

Source: L053, Uriz and Mahin (2008), PEER 2008/08, chapter 4. No value comes from another paper.

## Check on one 350×350×16 brace, 7.1 m long

| Quantity | Model | Reference |
|---|---|---|
| Axial stiffness | 587,300 kN/m | EA/L 589,100 kN/m |
| Peak compression | 6,480 kN | 5,910 kN (AISC 1993 column curve, L053 Eq. 7.1) |
| Peak tension in cycles to 50 mm | 7,500 kN | Yield 7,220 kN |

After buckling the compression force falls to about 2,000 kN at 80 mm shortening. In a repeated cycle the brace no longer reaches its first buckling load. The peak is 10% above the column curve because the model has camber but no residual stress.

## How far a brace may deform

The equations and examples below describe historical checks. A tagged CHS uses the actual workpoints for the deformation comparison. It uses an expected-yield factor of 1.25 as an NBC-based sensitivity pending product-specific qualification.

`deformation_limits` gives the axial deformation at which a brace buckles and yields, and how far it may go beyond them. NBC 105:2025 §9.3.3.2, main code, printed p. 48, asks for the limits of a material standard and names none. The project uses ANSI/AISC 342-22, Table C3.4, printed pp. 38–39, rectangular tubes, life safety. Until 26 December 2026 it used FEMA 356 (2000), Table 5-7, p. 5-44. The commentary of AISC 342-22, printed p. 169, says that the older values were based on few and small tests, and that the new ones for tubes come from 69 tests.

| Quantity | Rule | Source, printed page |
|---|---|---|
| Buckling and yield stress | Column curve and yield with the expected yield stress, 1.1 × 345 = 379.5 MPa | AISC 342-22 §C3.3a.1, p. 32; AISC 360-22 §E3, pp. 16.1-40 to 41; Ry from AISC 341-22 Table A3.2, p. 9.1-6 |
| Shortening after buckling | 0.7 × n × buckling deformation, n = 3.0 (λ/λhd)⁻¹ · (Lc/r)/√(E/Fy) | Table C3.4, p. 38 |
| Extension after yield | 0.7 × n × yield deformation, n = 4.7 (λ/λhd)⁻¹ · ((Lc/r)/√(E/Fy))^0.24 | Table C3.4, p. 39 |
| Largest width λhd | 0.65 √(E/RyFy) = 14.9 for the tube wall, 0.30 √(E/RyFy) = 6.9 for a rib | AISC 341-22 Table D1.1a, p. 9.1-16 |
| Width of the tube wall | Outside width less three wall thicknesses | AISC 360-22 §B4.1b(d), p. 16.1-22 |

`Lc` is the adopted end-to-end length. The older design used 3.57 m in the example below, based on assumed rigid end zones. The revised tagged CHS rejects a design length that differs from the model workpoints.

| Tube | Widest part over its limit | Shortening after buckling | Extension after yield |
|---|---:|---:|---:|
| SHS 400 × 400 × 16 | 1.47 | 8.7 mm | 14.9 mm |
| SHS 350 × 350 × 16 | 1.26 | 11.5 mm | 18.0 mm |
| SHS 350 × 350 × 20 | 0.97 | 15.2 mm | 23.4 mm |
| SHS 350 × 350 × 16, ribs 90 × 14 mm, until 26 December 2026 | 0.93 | 15.2 mm | 24.2 mm |
| **SHS 350 × 350 × 16, ribs 84 × 15 mm** | **0.86** | **16.6 mm** | **26.3 mm** |

The common brace buckles at 6.4 mm, so it may shorten by 23.1 mm in total. The old rule with the length of the model gave 38.5 mm.

A thin wide wall buckles locally, and the model does not show that. The limit of the table stands for it.

**Connections are open.** Footnote [e] of the table lowers the limits where the gusset plate cannot turn enough. AISC 342-22 §C7.4a, printed pp. 97–98, needs no such check where the welds follow AISC 341-22 §F2.6c.4 and have tough weld metal. The project has no gusset design yet, so its drawings must ask for such welds or this check has to be added.

## Finished runs of M1 against this limit

**The brace is at its limit and not yet shown to pass.** NBC 105:2025 §9.3.3, main code, printed p. 47, takes the largest value of fewer than 7 records and the mean of more than 7. No study of M1 has eight finished records yet. The runs with the 28 mm wall plate decide.

All rows use the clear length of 3.57 m and finished runs only. The mean is the highest mean that one brace has over the records.

| Runs of M1 | Finished records | Highest mean of one brace | Braces above 1 in the mean | Largest single record |
|---|---:|---:|---:|---:|
| No wall plates | 7, Hector Mine is missing | 1.01, brace 1229 | 1 of 20 | 2.03, Chi-Chi |
| No wall plates, trial of other wall bars | 6 | 1.08, brace 1229 | 1 of 20 | 1.98, Northridge |
| Wall plates of 30 and 20 mm, Kobe with 25 mm | 4 | 1.23, brace 1229 | 2 of 20 | 1.79, Kocaeli |

The designs without wall plates do not hold the clear length, so the report over all records uses 4.84 m for them and shows 0.50 and 0.54 for the first two rows. The extension stays below 0.2 in the runs with plates.

The model shortens over the whole 4.84 m between the joints, and the limit counts from the buckling point of the clear length. This is on the safe side by 1.9 mm.

## Fracture

The model has no fracture. `fracture_range` gives the way from the longest to the shortest state of a brace at which tests of hollow tubes broke. `record_demands` compares it with every run in the row *Way from the longest to the shortest state*. The row informs, and the shortening limit above decides.

| Tube | Rule for the strain range at fracture | Clear length 3.567 m |
|---|---|---:|
| Round, D/t 24 | 0.0871 e^(−0.050 D/t), Eq. 2 with Table 7, pp. 358 and 359 | 93.6 mm |
| Square, 350 × 16 | 2 {Fy/2E + [0.046 (B/t)^−0.2 (KL/r)^0.3]²}, B/t less 4, Eq. 3, p. 359 | 40.0 mm |

Source: P. C. Ashwin Kumar and D. R. Sahoo (2018), Fracture ductility of hollow circular and square steel braces under cyclic loading, *Thin-Walled Structures* 130, 347–361, [doi:10.1016/j.tws.2018.06.005](https://doi.org/10.1016/j.tws.2018.06.005) (L323). Eq. 3 is the rule of Tremblay et al. that the paper checks against tests.

**Outside the tested range.** The paper covers a slenderness of 50 to 200. Ours is 25 and 23. For short square tubes the authors call Eq. 3 very conservative (pp. 359 and 360). Ribs were not tested. They count only in the slenderness, not in the width of the wall.

The results of the runs are in the note [papers against design](../../../validation/20261226_PAPERS_AGAINST_DESIGN/README.md#brace-square-or-round).

## Ribs on the tube

`rib_section` adds one flat rib along the middle of each face over the full length. The tube keeps its size. The model of a ribbed brace holds the whole steel area in `A`, `Iy` and `Iz` and the rib in `ribs_m` (depth, thickness). `source_tube` takes the ribs out again, so the tube is still rebuilt from its own area and stiffness, and `add_brace` puts tube and ribs in the fibres.

A rib holds the wall in the middle, so the free width of the wall runs from the corner to the rib. The rib itself is a flange with one free edge. `deformation_limits` takes the worst of wall, rib and the [whole section](../sections/strip_buckling.py.md), as footnote [f] of Table C3.4 asks for the first two. **The table does not name ribs on tubes. This reading is a judgement of the project and needs the approval of the supervisor.** The rib must be stiff enough to hold the wall and must be welded over the full length.

The table alone is not enough. It would choose a short thick rib of 70 × 18 mm, with 0.60 for the wall and 0.51 for the rib. But that rib bends easily, and the whole face then buckles in one long wave at the stress of the former rib. `whole_section_use` is the width ratio of a plain wall that buckles at the same stress. All ribs here have the same steel area:

| Ribs on SHS 350 × 350 × 16 | Table, wall or rib | Whole section | Shortening after buckling |
|---|---:|---:|---:|
| none | 1.26 | 1.40 | 11.5 mm |
| 90 × 14 mm | 0.93 | 0.92 | 15.2 mm |
| **84 × 15 mm** | 0.81 | **0.86** | **16.6 mm** |
| 79 × 16 mm | 0.72 | 0.88 | 16.3 mm |
| 70 × 18 mm | 0.60 | 0.92 | 15.6 mm |

The rib of 84 × 15 mm is the best of them. It has exactly the steel of the 90 × 14 mm rib, so weight, axial stiffness, yield force, periods and storey stiffness do not change.

The table below is the earlier comparison that led to the 16 mm tube.

| Brace | Steel area | Peak compression | Tube wall over its limit | Rib over its limit |
|---|---:|---:|---:|---:|
| SHS 350 × 350 × 20, plain | 26,400 mm² | 8,710 kN | 0.97 | – |
| SHS 350 × 350 × 20, ribs 100 × 12 mm | 31,200 mm² | 10,334 kN | 0.47 | 1.21 |
| SHS 350 × 350 × 16, ribs 100 × 14 mm | 26,976 mm² | 8,950 kN | 0.60 | 1.04 |
| SHS 350 × 350 × 16, ribs 90 × 14 mm | 26,416 mm² | 8,758 kN | 0.60 | 0.93 |

The rib of 90 × 14 mm was the only one of the three that is itself stocky enough. With a steel of Ry 1.3 its limit would fall from 6.9 to 6.3 and the rib (6.4) would be just over, so the Ry of the plate has to be confirmed. The peak compression comes from one brace driven through the movement that brace 1232 had in the Northridge record.

Ribs on the 20 mm tube make the brace 19% stronger. NBC 105:2025 Annex B §6.1, printed p. 93, asks the braces to give way before the beams and columns beside them, so those members must then carry more. In the ESM and MRSM design of M3 with that brace, 10 columns at storey 12 are too small (up to 1.25 times their strength) and one wall pier reaches 1.05. The 16 mm tube with ribs of 90 × 14 mm has the area of the plain 20 mm tube. It gives the same shortening limit and leaves the beams and columns with the same force.

The rib size is bounded on both sides. With 100 × 14 mm the storey with the braces becomes stiffer, and storey 12 of M3 falls from 0.6996 to 0.6955 of the stiffness of the storey above in the X direction (limit 0.70, NBC 105:2025 §5.4.1.2, printed p. 33). M5 also falls below the limit. With 88 × 14 mm the braces of M1 reach 1.00 of their buckling strength. A thickness of 14 mm keeps the rib itself from buckling: 90/14 = 6.4 is below 8.4 √(250/345) = 7.15, the limit of a plastic welded outstand in IS 800:2007 Table 2, printed p. 18.

## Round tube without ribs, a proposal

The frame property `round_m` holds the outer diameter and the wall of a round tube. `round_section` gives its area and second moment of area. The fibres lie in 24 parts around the tube and two through its wall. `deformation_limits` then uses the row for round tubes of ANSI/AISC 342-22 Table C3.4, printed pp. 38 to 39, with D/t over 0.053 E/(Ry Fy) = 27.9 from ANSI/AISC 341-22 Table D1.1a, printed p. 9.1-17.

One brace of the building, 4.841 m between joints and 3.567 m clear, pushed 36 mm:

| Tube | Steel (mm²) | Outer width | Force kept at 30 mm | Pull on the beam at 25 mm | Allowed shortening, whole |
|---|---|---|---|---|---|
| SHS 350 × 16 with ribs 84 × 15 | 26,416 | 518 mm with the ribs | 0.71 of yield | 1,789 kN | 23.1 mm |
| CHS 355.6 × 25 | 25,965 | 356 mm | 0.52 | 3,002 kN | 78.6 mm |
| CHS 323.9 × 35, trial of Codex | 31,766 | 324 mm | 0.44 | 4,337 kN | 161.9 mm |
| CHS 406.4 × 22.2 | 26,795 | 406 mm | 0.62 | 2,376 kN | 51.3 mm |
| **CHS 457.2 × 19.05** | 26,222 | 457 mm | 0.70 | 1,724 kN | 33.5 mm |

A small thick tube may shorten most, but it loses more force when it buckles, and the difference pulls the beam down. The 457.2 × 19.05 mm tube keeps the force of the ribbed tube and still may shorten 10 mm more. It is narrower than the 480 mm beam and has no ribs to weld.

The row for round tubes follows the data of earlier standards (commentary, printed p. 169). `shortening_at_width_limit_mm` therefore also gives the limit without extra room for a thick wall. For this tube the whole shortening is then 27.4 mm.

## Limits

- Local buckling of the tube wall and fracture are not modelled. Check the peak shortening, the [fracture row](#fracture) and the midspan strain of a run before using its brace forces.
- Two members per brace give the overall response. They do not give local strains for a fatigue check.
- Gusset plates, beam midpoint joints and connections are not modelled or designed.

`Buckling_Braces.json` in the run folder lists the size, camber, slenderness, yield force and buckling force of each brace. `Brace_History.csv` gives the axial force and the change of length between the frame joints. `--braces YIELD_ONLY` keeps the earlier axial bar.

The section reconstruction, member installation and extension functions reference this model description. The linear placement sweep uses elastic members and cannot establish buckling resistance.
