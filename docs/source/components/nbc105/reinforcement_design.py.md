# Reinforcement design

The [pinned CHS model](../../../validation/20261228_TAPER17/BraceBasis/README.md) uses `chs_moduli` and `chs_resistance` for a consistent workpoint length, steel modulus, design resistance and nominal reference. Tagged trials use the full 2.75 adjacent-member comparison and a separate apex screen with expected tensile yield and zero residual compression credit. Earlier beam-face lengths, force caps and assumed residual shares apply only to untagged studies.

The steel design retains the assembled leg pattern in `brace_layout`. Older common-size reports use the original X convention. Rolled SHS capacity uses the existing IS 800:2007 curve a assumption. Check the actual product before relying on that curve. The [separate §6.2 calculation](../model/core_review.py.md) never overwrites these designs.

Before reshaping, the reader checks ordered I+/J−, bottom/top and left/right pairs and verifies subsequent files against the same cuts, including the 1D + 0.5L capacity-design file. Both signs of each selected seismic pair are required. Use [SectionRanges](../model/recorder_audit.py.md) for traceability. Signed bounds do not constitute simultaneous design vectors. The coupling steel calculation compares shear and an equivalent end-moment shear. Check axial interaction, out-of-plane actions, torsion and anchorage independently. Review the wall boundary and confinement decisions before nonlinear use.

[Source](../../../../components/nbc105/reinforcement_design.py) · [Section rules](rc_section_design.py.md) · [Wall forces](wall_section_actions.py.md) · [Use in the nonlinear model](../nonlinear_time_history/designed_reinforcement.py.md) · [Check table](case_check.py.md)

Chooses bars and hoops for every beam zone, column storey, wall pier and coupling beam from the saved ULS and SLS combinations. It also checks joints and steel braces.

```powershell
python -m components.nbc105.reinforcement_design "<export>"
```

Run the load combinations of both limit states first, or use **Run all checks**, which does both.

- **Demand.** 1.2D + 1.5L, and the static and response-spectrum combinations of ULS and SLS. The spectrum forces are scaled to the static base shear. N, V, M and T are taken together at each end. Spectrum values have no sign, so every sign set is tried. `--spectrum-only` leaves the static cases out.
- **Capacity design.** Beam and column shear come from the bending strength of the chosen bars at 1.4, with the gravity shear of 1.0D + 0.5L.
- **Floor mesh.** The bars of a beam are chosen for 0.5% more moment (`MESH_MOMENT`), because the 1.5 m mesh gives 96% of the gravity moment at the column face. The [mesh table](../shared/shell_actions.py.md#floor-element) shows it. Hoops are chosen for 2% more shear (`MESH_SHEAR`): the load within 0.75 m of a column centre goes straight into its node, and the column face is 0.55 m away.
- **Walls with a plate.** Strength counts the concrete beside the plate, 564 mm of 600 mm. The bars keep their area. See [wall steel plates](../nonlinear_time_history/wall_steel_plates.py.md).
- **Materials.** Concrete grade of the export and Fe500.
- **Result.** `Reinforcement_Design.json`, one CSV per member type and four figures in `09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/<time>`.

`use` is demand over strength. `reason` names each rule that the largest listed bars cannot meet.

## Limits

- `approved` is always false. This is a calculated design and not a project drawing.
- Floors are rigid diaphragms in this analysis, so beams carry no axial force. The horizontal pull of an outrigger brace on the beam and joint is not in the beam bars. The vertical pull after one brace buckles is, see [beams above the braces](#beams-above-the-braces). `floor_pull_kN` lists the horizontal part of the raised brace force, up to yield, and `floor_steel_mm2` the extra steel it needs along the beam line in the beam and slab. The beams above the braces are checked for it with their installed bars in [Final sizes](../../../validation/20261230_FINAL_SIZES/README.md#force-along-the-beams-above-the-braces).
- Foundations and anchorage lengths are not designed. [Slab panels](slab_design.py.md) and [dampers](../sections/damper_sizing.py.md) have their own rules. Each brace lists the force its connection must carry, and plates and welds are not designed.
- `length_over_thickness` is the ratio of one pier, for review.

The public command links here for the selection procedure. Compare any failed capacity checks alongside the [linear placement results](../model/linear_layout_matrix.py.md).


## Braces with ribs

A tube with welded ribs carries the area of tube and ribs. Its buckling strength uses column curve b instead of a. IS 800:2007 Table 10, printed p. 44, gives curve a for a hot rolled hollow section and curve b for a welded box section, because welding leaves stresses in the steel. It asks for curve c when the welds are thick, so the ribs need ordinary fillet welds. The table does not show a tube with ribs, so this choice needs the approval of the supervisor. The ribs also raise the yield force, so the force on the connection and the limit of the raised force on beams and columns beside the brace grow with the area.

`brace_curve` holds this choice. A round tube also takes curve b, so its strength holds for a cold formed and for a hot finished tube.

The ribs also keep the wall of the tube from buckling early. The widths of wall and rib against ANSI/AISC 341-22 Table D1.1a, printed p. 9.1-16, are in [ribs on the tube](../nonlinear_time_history/buckling_braces.py.md#ribs-on-the-tube).

## Buckling length of the braces

`brace_free_lengths` uses the actual workpoint length for tagged CHS legs. Older studies assumed rotational freedom at the beam faces and deducted the distance inside each beam. The assumed location of restraint has no supporting connection detail.

- NBC 105:2025 Annex B §1, printed p. 82, defines the effective length between points of effective restraint. It gives no number for the part inside a joint.
- ASCE/SEI 41-17 §9.5.2.3.2, printed p. 125, doi 10.1061/9780784414859, takes a V or chevron brace with gusset plates from end to end of the brace. For ends welded rigidly it allows 0.7 of the distance between work points.
- Here each end loses half of the 1,000 mm beam: 4.841 m × 2.8 / 3.8 = 3.567 m. That is 0.74 of the full length, so it stays above the 0.7 rule.
- A beam across the plane of the brace does not count, because the brace buckles past it.
- The revised Annex B §6.1.1 screen and time-history model use the same full length. The shorter lengths below are historical comparisons.

## Members beside braces

Braces must yield or buckle before the beams and columns beside them, NBC 105:2025 Annex B §6.1, printed p. 93. Eqs. 6.2.1–2, printed p. 94, check these members with G ± 1.1 γov θ E, where γov is 1.25 and θ is 2.0, so the factor is 2.75. A brace pushes along its own vertical plane. A beam that lies across that plane takes neither axial force nor bending from it, so `beside_braces` leaves such a beam on the ordinary combinations. Every column at a brace joint and every beam along the plane keeps the raised force.

In untagged studies `brace_factors` caps θ using nominal yield. A hardening model can exceed that reference. The tagged trial retains 2.75 for the earthquake part of adjacent axial force and moment. `full_rule_use` records this comparison separately.

Annex B §1, printed p. 81, covers steel structures. Here it is a capacity check of concrete members beside steel braces. IS 800:2007 §12.2.3, p. 87, uses 2.5 E for steel frames.

`connection_kN` is 1.1 × 1.25 × yield force, Annex B Eq. 3.1, printed p. 87. Full penetration butt welds are deemed to satisfy the rule, §3.1(b).

## Beams above the braces

The following 0.54 calculation documents the earlier trial. The tagged CHS model uses `EXPECTED_TENSION_ZERO_COMPRESSION_SCREEN` to identify the revised beam check.

Two steel braces of an inverted V meet in the middle of a beam. In the elastic combinations one pushes as much as the other pulls, so the beam gets no vertical force there. In a strong earthquake one brace buckles. It then pushes less than the other still pulls, and the rest pulls the beam down. NBC 105:2025 Annex B §6.1, printed p. 93, asks that the beams do not yield before the braces yield in tension or reach their strength after buckling. Until 26 December 2026 no combination held this pull. In the earthquake runs of M1 the beams bent down by 11 to 22 mm at the braces, and about a third of the brace shortening came from that.

`brace_pulls` finds every beam point where two active braces meet from below, away from a column or wall. Braces that dampers replace are not in the solved model and give no pull. `_carry_pull` then sizes the beam:

- **Pull.** (1 − 0.54) × yield force × sine of the brace angle = 3,024 kN for the common brace. `BUCKLED_SHARE` is 0.54. It is 1 less the largest pull in the short trials of M1 with the round tube 406.4 × 20 mm: 0.46 of the yield force in Northridge (4.84 s) and in Gorkha (4.00 s), 0.41 in Loma Prieta. At that moment one brace holds 0.97 to 0.99 of its yield force and the buckled one 0.51 to 0.53. In a cyclic test of the single brace the round tube keeps 0.54 at 36 mm and 0.495 at its limit of 43.9 mm. Until 26 December 2026 the value was 0.60, from the ribbed 350 × 16 mm brace, which may shorten less.
- **Strength.** The beam carries the pull with hinges at the braces and at both column faces: bending strength at the braces (bottom bars) and at the faces (top bars) together. Gravity is 1.0D + 0.5L.
- **Bars.** The bottom bars of both beam pieces beside the braces grow first, 3 m in total. If the largest bars there are not enough, the top bars at the beam ends grow in steps of 5%. The steel limit stays 2.5% (Annex A §4.1.2(c), printed p. 60).
- **Hoops.** Half of the pull is added to the gravity shear for the whole beam, and the hoops beside the braces are as close as in a hinge zone.
- **All layouts.** The [common design](common_design.py.md) takes the largest pull of any layout, so the beams at storeys 13 and 25 have the same bars in M0 to M6.

`brace_pull_use` measures the beam check. The historical field `brace_pull_code_use` scales 0.30 against nominal yield. ANSI/AISC 341-22 §F2.3 instead limits residual compression against expected compression strength. The tagged model omits that legacy field. The reason `SECTION_TOO_SMALL_FOR_BRACE_PULL` identifies a beam that cannot carry the calculated pull.

`brace_pulls(payload, place, residual=0.3)` applies ANSI/AISC 341-22 §F2.3(b), printed p. 9.1-69, to pinned round braces: the pulled brace has R<sub>y</sub>F<sub>y</sub>A and the pushed one keeps 0.3 of the smaller of R<sub>y</sub>F<sub>y</sub>A and F<sub>ne</sub>A / 0.877. R<sub>y</sub> is 1.25, NBC 105:2025 Annex B §2.2, printed p. 86. For 406.4 × 20 mm the pull is 5,752 kN. Without `residual` it stays 8,218 kN, the upper sensitivity. The [outrigger beam trials](../../../validation/20261230_OUTRIGGER_BEAMS/README.md) use the rule and compare it with recorded pulls.

Sway shear of the frame is not added to the shear of the pull. The nonlinear runs hold both together, and their beam shear is checked there.

## Length of a wall with openings

`connected_lengths` joins piers and coupling beams on one line. Annex A §5.1(3), printed p. 76, is then checked with the length of the whole wall, 12 m in X and 6 m in Y. §5.6(1), printed p. 79, treats openings as part of a wall and asks for the shear check at each opening, which stays on each pier. NBC does not define the length for a wall with openings in words, so the ratio of a single pier stays visible as `REVIEW` in the [check table](case_check.py.md).

A coupling beam is only the part of the wall above a door. It is designed with its own clear span and depth, never with the length of the wall. `wall_line` and `opening_m` say where it is. `joined_wall_mm` lists the thickness of the piers at both ends. A beam that is wider than either pier, or that has a wall at one end only, fails (§5.5(1), printed p. 78). `width_matches_wall` is true when the beam and both piers have one thickness.

## Axial force in the coupling beams, 25 December 2026

Until 25 December the diagonal bars were chosen for the shear and the bending only. NBC 105:2025 Annex A §5.5(2), printed p. 79, also asks them to carry the axial compression. The bars now carry the shear, or 2M / span if larger, together with the axial force of the same combination at the same beam end (`diagonal_forces`). The combination that needs the most steel decides. See the [section rules](rc_section_design.py.md) for the formula and the cages.

- `N_kN` and `design_shear_kN` are the largest values of each force. `diagonal_case`, `diagonal_V_kN` and `diagonal_N_kN` are the combination and the two forces that decide the bars. Until the evening of 25 December the two largest values were added, although they belong to different combinations. That asked for up to 37% more steel.
- `diagonal_angle_deg`, `diagonal_columns`, `diagonal_cage_mm` and `diagonal_hoops_mm` describe the cage. The last one holds diameter, spacing and hoops per layer.
- `wall_bar_face_mm` is the depth that cover, horizontal and vertical wall bars need on each side. The thickest bars of the piers beside, below and above the beam count. Two cages and the gap between them fit in the rest.
- `wall_plate_mm` is the steel plate in the middle of these piers, or 0. The diagonals run on into the piers for their anchorage, so each cage stays on its own side of the plate with a clear gap of one bar, 25 mm at least. With the 28 mm plate this leaves 162 to 181 mm for a cage, and all coupling beams still pass at the same size.
- `anchorage_mm` is 1.5 times the development length (§5.5(3), printed p. 79). Only bars that reach this length inside `seat_lengths_mm`, with cover and hoop, are used. The longest is 1,728 mm for a 32 mm bar.
- `design_strength_kN` is 1.74 Asd fy sin α without any axial force. The nonlinear hinge uses it.

A beam without a group that fits gets the reason `NO_DIAGONAL_BAR_CHOICE`, and the CSV names it in place of a use ratio. The straight bars of the top storey need a roof detail, because no wall stands above the beam.

## Column bars in pairs

A column that needs more bars than fit singly may use pairs in contact, IS 456:2000 §26.1.1, up to the 4 % limit of Annex A §4.2.2, printed p. 65.

Whole rows of pairs stop at about 3.7% steel in the 1,100 and 1,250 mm columns. A third bar in each corner, on the inner side of the pair, brings them to 3.99% and 3.91%. It is used only when no lighter cage is enough: beside the braces at storey 12 of M5 and M6, and in the same columns below. The saved row names it `corner_bars`, `rc_section_design.saved_cage` reads it back, and the nonlinear model gives the corner fibre the area of three bars. Check on the drawings that three bars in contact fit at the corners and that the laps stay below 4%.

## Linear core trials

The [core section screen](../model/core_review.py.md) records the shear case and face independently of bending, axial tension and the IS 16700 §8.5.8 limit. The separate moment-equivalent shear remains a reinforcement-sizing demand. Gross-depth coupling stress is a lower bound. A clean numerical screen leaves actual joint design open.

NBC 105:2025 Annex A decides. `reason` and `use` hold only Annex A results: length over thickness (§5.1(3)), wall shear up to 0.62√fck (§5.2(3)–(4)), bending, end zones, joints and the diagonal steel of coupling beams (§5.5.2). `reference_flags` lists an exceeded IS 16700 §8.5.8 limit, or a coupling beam stress above the wall limit. Both are comparisons and fail no member.

## Column hoop selection and results

Filter longitudinal cages through the hoop and shear checks before vertical continuity, strength and joint checks. NBC 105:2025 Annex A §4.2.3(d), printed p.65, distinguishes leg centres from the outer link dimension under §4.3(c), pp.68–69. In the 1250 mm square example with 40 mm cover, five positions and a 12 mm link give (1170 − 12)/4 + 12 = 301.5 mm. Six positions give 243.6 mm. Verify arrangement, tie alignment, hooks, cover and clear spacing on drawings. If no cage works the failed reason remains visible and the CSV reports unavailable utilization. Write the design JSON after all tables and figures succeed.

## ULS and SLS together

NBC 105:2025 §5.3.2.2, printed p. 31, gives no ductility reduction at SLS, and the SLS model is stiffer. SLS forces therefore govern part of the beams and coupling beams. The design takes both limit states when both are saved. Without the SLS combinations it covers ULS only, prints a note and lists `ULS` alone in `limit_states`. The [load combination check](combination_checks.py.md) shows each combination by itself.

## Frames without the walls and braces, 25 December 2026

NBC 105:2025 §1.3, printed p. 3, calls a building a dual system when its moment frames alone can resist at least 25% of the design base shear. The [check of the independent frames](frame_quarter.py.md) showed that the earlier beam bars did not reach this in any layout: 168 to 284 of 500 beams were short, by up to 1.70 times. The columns were strong enough.

`design(..., frame_alone=<case folder>)` now solves the same frame under 25% of the larger ULS base shear of the static and spectrum method and adds its forces, with the gravity forces of the whole building, as extra combinations `FRAME25_…`. A second set, `FRAME25_PD_…`, has the floor loads acting on the swayed frame. `run` does it whenever the static combinations are part of the design. Beams, columns, hoops and joints are therefore sized for both. `frame_alone` in the design file holds the two shears, the members and the force error.

With the sizes of 24 December M5 needs 145 t of beam bars instead of 132 t. All 500 beams then pass the independent check, the largest use is 1.00, the most top steel is 1.23% of a beam, and no column or joint fails. No section had to grow. Second-order effects of the frame alone, anchorage and collectors are not part of this check.

## Horizontal wall bars for the earthquake shear, 25 December 2026

Every pier gets the horizontal bars for the largest shear its section may take, 0.62√fck of NBC 105:2025 Annex A §5.2(3), printed p. 77. The NBC checks of the section keep the analysis shear, so no use ratio changes. `horizontal_steel_shear_kN` holds the shear used for the bars.

The ULS forces are divided by the ductility factor, but a wall that stays strong in bending takes more shear in the earthquake. Until 24 December the bars followed three times the ULS shear, the upper limit of `Ve = Ωv ωv Vu` in ACI 318-19 Eq. 18.10.3.1. The short Kobe trials then asked for up to 1.26 times the provided bars in storeys 22 and 23, where higher modes act and the ULS shear is small. With bars up to the stress limit no earthquake can need more, unless the wall is above the limit itself. The bars grow from about 91–94 t to 106–108 t for the whole building, mostly in the upper third.

`--wall-shear-factor 3` gives the earlier rule and `--wall-shear-factor 1` the NBC minimum.

## Inverted-V centre wall study

Use the saved column grade for the longitudinal interaction curve and joint flexural strength. Links and beam reinforcement retain their own grade. The catalogue SHS trials use IS 800 curve c pending supplier confirmation. Do not transfer the original yield-limited adjoining-member factor to the uncapped comparison. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

## Exported-size control and coupling check

The Fe500 anchorage rule follows NBC 105:2025 Annex A Table 4.3 (p.74) and §5.5(3) (p.79). Record available horizontal seat on each side. A shared pier allocates half its length to each opening for this geometric trial.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

## Same bars in M0 to M6, 25 December 2026

This command designs one layout alone. The study compares outrigger positions, so all layouts have to share their bars. Run the [common design](common_design.py.md) after it. It uses the same functions with the forces of all layouts, and `layout_design` and `save` write its result into each layout.

## One bar setup for all shear walls, 25 December 2026

All five shear walls have the same bars in M0 to M6. `SAME_WALL_BARS` holds the setup and `design_walls(..., setup=SAME_WALL_BARS)` uses it. Only the wall ends change above storey 5. The sizes stay.

| Storeys | Web bars, both faces | Wall ends, per 400 mm of length | Horizontal bars, both faces | Hoops of the wall ends |
|---|---|---|---|---|
| 1–5 | 20 mm at 100 mm | 12 bars of 32 mm (4.0%) | 20 mm at 100 mm | 16 mm |
| 6–25 | 20 mm at 100 mm | 18 bars of 16 mm (1.5%) | 20 mm at 100 mm | 12 mm |

The change at storey 5 is a design choice. One setup over the full height would need 4% in the wall ends up to the roof.

A setup is a choice, so `design_walls` does not make it larger. It checks every pier with the chosen bars: bending with axial force and the end zones (Annex A §§5.3–5.4, printed p. 78), the shear stress and horizontal bars (§5.2, printed pp. 76–77), the construction joints (§5.7, printed p. 80) and the elastic time histories (§8.1.3, printed pp. 42–43). `reason` names a pier for which the bars are too few, with `HORIZONTAL_BARS` for §5.2(4). The practical limit of 4% vertical steel in a wall end is in §5.3(4), printed p. 78.

## Piers under the elastic time histories

A saved [elastic member check](../linear_time_history/member_check.py.md) adds one more demand to the vertical bars of the wall piers. X and Y act at the same instant there, which a spectrum combination does not show. On 25 December this added bars to one pier of M3 and two piers of M5. `elastic_history_use` is the use of the pier with the chosen bars, and `ELASTIC_TIME_HISTORY` marks a pier that the largest bars cannot help.

## Same coupling beam model in every combination, 25 December 2026

`combination_folders` compares the coupling beam model of the saved combinations with the model of the case. Shell panels gave higher forces than the beam elements, so older results stop the design with a message. Run the combinations again. See the [validation note](../../../validation/20261225_COUPLING_BEAMS_AS_BEAM_ELEMENTS.md).

## Steel plates in the walls, 26 December 2026

When the exported model has steel plates, `gather` reads their thickness and `design_walls` adds four values to each pier: `plate_mm`, `plate_shear_kN`, `plate_shear_use` and `plate_use`. The bars are designed for the force in the concrete wall. The plate is checked for its own part by ANSI/AISC 341-22 Eq. H6-1, printed p. 9.1-126, and by its plastic strength. A plate that is too weak gives the reason `STEEL_PLATE_SHEAR` or `STEEL_PLATE`. See the guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md).
