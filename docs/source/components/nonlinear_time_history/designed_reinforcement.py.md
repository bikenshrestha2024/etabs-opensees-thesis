# Designed steel in the nonlinear model

[Source](../../../../components/nonlinear_time_history/designed_reinforcement.py) · [Reinforcement design](../nbc105/reinforcement_design.py.md) · [Runner](damped_outrigger.py.md)

Builds the nonlinear sections of a run from a saved [reinforcement design](../nbc105/reinforcement_design.py.md) of the same model hash.

- **Beams and columns.** One fibre section per distinct layout, with every bar at its place and a core confined by the designed hoops (Mander et al. 1988). Columns have 16 × 16 core fibres and two cover layers. Beams have 2 × 24 core fibres (`BEAM_FIBRES`), 24 of them over the depth. A rigid floor holds both ends of every beam sideways, so the division across the width does not change the result. In the [speed and accuracy study](../../../validation/20261223_NLTHA_SPEED/README.md) this grid gave the beam response of 16 × 16 fibres within 0.2%, and two cover layers gave that of eight.
- **Walls.** Web and end-zone panels with the designed horizontal and vertical ratios. End zones use the confinement of their hoops. With `ALL_ENDS` every pier end is confined. An end that needs no zone by Annex A §5.3 keeps its web bars and gets the hoops of §4.3(c). This is more detailing than the design asks for, and the report counts these piers. The web between the ends stays unconfined.
- **Coupling beams.** The hinge strength is 2 Asd fy sin α of the designed diagonals.

Strengths are the design grades: M45 as a cylinder strength of 36 MPa, and Fe500. Only the curve shapes come from the PEER 2015/12 card. Guidelines for performance assessment use expected strengths, which are higher. No verified factor for Fe500 is on file, so none is applied.

`beam_section`, `column_section`, `frame_core` and `wall_end_core` hold the rules of the sections. The [strength tables](../nbc105/member_strengths.py.md) call the same functions. `section(..., confined=False)` gives the core plain concrete and serves the comparison only.

`section_notes` writes the notes of a run in `ASSUMPTIONS_NOT_DESIGN.json`. A run with a design names the designed sections there. Before 26 December 2026 the file listed the old templates, such as a 600 × 800 mm beam in 35 MPa concrete, although the run used the designed beams.

`Designed_Reinforcement_In_Model.json` in the run folder lists every section and panel, the section of every member, and the strain limits and material laws of the cover, core and bars. It also lists the panels at the two edges of every wall element (`save_wall_edges`). [Material states](material_states.py.md) use them. A member without a design stops the run.

NBC 105:2025 §3.4, printed p. 19, recommends 10 % of the uncracked torsional stiffness for beams with compatibility torsion only. When the elastic model of a size study reduced the torsion of such beams, `frames(payload, torsion)` gives the same beams the same share in the nonlinear model, and the report lists it as `torsion_factor`. All other beams keep their full torsional stiffness.

`column_bars(..., corner)` gives the fibre at each corner the area of the pair and the extra corner bars of the design (`corner_bars`).

## Walls with a plate

The wall strips are 564 mm thick, so the bar ratios of the panels grow by 600 / 564 and the bar area stays. A design without `net_mm` is refused. See [wall steel plates](wall_steel_plates.py.md#concrete-beside-the-plate).

## Controlled comparison

Designed RC frames now read the column and beam options separately. A plain core uses the cover law and records its actual material and strain limits. A confined core uses hoop geometry. Treat earlier unconfined requests as unverified until checked against actual material tags. The beam axial release is independent of this switch.

## Review 57

Confined frame sections reject nonfinite strengths, a cutoff at or before peak, and invalid Concrete04 tangent stiffness. An optional hoops.cross_tie_mm allows smaller internal ties. The outer two legs retain the hoop area and each interior leg contributes its actual area. Physical restraint lines stay at their original positions. The T3 baseline uses the original single diameter and passes this check.
