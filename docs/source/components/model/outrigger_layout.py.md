# Outrigger layout variants

`round_chevrons` applies [the pinned CHS basis](../../../validation/20261228_TAPER17/BraceBasis/README.md) only to active steel legs when selected by configuration. Mass-only FVD placeholders retain their original sections. Never apply the new basis to a saved analysis.

For a V, keep both heads and move both feet to the single lower chord midpoint. Both orientations require two opposing arms of one beam. The pair has a 3 m horizontal run per leg. This trial changes no FVD attachments.

## Inverted V steel

The optional 13/25 study matches paired full X diagonals by role, plan endpoints and elevation. In a 6 m bay with 3.8 m rise, retain each foot and connect its head to the unique top chord midpoint. Require two opposite arms of one continuous beam. Reject missing pairs, unsupported or ambiguous apices and changes in the expected active count. The modified axes refer to the assembled model. Use the solver mesh readback to inspect them.

M0 and M2 have zero active conventional legs. M1, M3, M4, M5 and M6 have 20, 56, 36, 112 and 72. The designated CO bays and their corresponding roof bays in damped layouts retain the original host IDs for the separately reviewed FVDs. Omit the host stiffness, retain the previous host mass proxy and give no linear damping credit. The 450 mm option replaces only active legs. Verify the actual device and connection mass before acceptance.

Both ideal SHS sections have 20 mm walls. The sharp-corner area is 30,400 or 34,400 mm². Confirm rolled radii, production method, material test properties, local compactness and connection eccentricities. The apex work point assumes concentric attachment. Check its tie-down, local load spreading and unbalanced vertical action after one leg buckles separately.

The optional common tube study uses the M1 ideal 400 × 400 × 20 mm SHS at each source diagonal. The builder checks source inventories of 20, 56 or 112 diagonals before applying overrides. M0 remains bare. In damped cases confirm the omitted steel hosts with the [mesh readback](linear_domain.py.md). The gross tube assumption needs supplier verification.

[Source](../../../../components/model/outrigger_layout.py)

The original assembled Export 5 supplies the Storey 13 outrigger and belt
templates and the roof cap template. Member roles use explicit source
categories or reviewed frame IDs when present. The existing wall-joint
and roof-band classification supplies the roles for generic export braces.
Export 5 has 20 outrigger diagonals and 36 belt diagonals at Storey 13,
and 56 cap diagonals at Storey 25.

The outrigger is **moved**, not copied. It exists at only one storey at a
time: choose one of Storeys 3, 5, 7, 9, 11, 13, 15, 17, 19, 21 or 23 (the
source position is Storey 13), or none for M0. Selecting more than one storey
is refused. The source Storey 13 trusses are removed and the target storey
receives the same diagonals. The belt truss, when requested, moves with the
outrigger to that same storey. The cap truss is independent of the outrigger
storey and always stays in the top roof band (Storey 25). Moved diagonals preserve the plan coordinates and fractional height
within the source storey band. Both ends must match unique, connected
joints in the target band within the export's six-decimal metre coordinate
resolution. An existing coincident member, an unconnected joint, an
assigned distributed load on a changed brace or an unreviewed nonzero
template end offset stops the operation. Original chords, beams, columns,
floor and wall areas and foundation restraints are used in the derived
export. The existing builder recomputes stiffness, self-weight and the
storey mass ledger.

Belt and cap trusses are added or removed as part of the requested layout
(`--belt` or `--belt-storey N` with N equal to the outrigger storey, and
`--cap`). A change is always rebuilt from the original Export 5 template, so
the original export is never edited. The shared dialog
(`opensees_studio_outrigger.py`) has one storey selector, Belt and Cap
checkboxes and *Back to Storey 13*, *Add/Remove belt* and *Add/Remove cap*
shortcuts. It opens from the converter, OpenSeesPy Studio, Tcl Studio and the
main GUI.

The control writes a separate export, source fingerprints, member-level
template and destination IDs, and a completion receipt. The original
ETABS export stays available for future variants. The new model's geometry,
force path, demand and device sizing require their own engineering review.

| Preset | Outriggers | Belt | Cap | Device intent |
| --- | --- | --- | --- | --- |
| M0 | Off | Off | Off | Conventional |
| M1 | One storey | Off | Off | Conventional |
| M2 | One storey | Off | Off | Damped |
| M3 | One storey | On | Off | Conventional |
| M4 | One storey | On | Off | Damped |
| M5 | One storey | On | On | Conventional |
| M6 | One storey | On | On | Damped |

M2, M4 and M6 stage the host geometry and record `REVIEW_REQUIRED` for
device assignment. The original diagonals are present as conventional
braces until the new layout has a reviewed device assignment. A relocated
damper needs its own placement, load, travel, installation and parameter
review. An optional cap without a belt is identified as a custom layout.

Choi, H. S. and Joseph, L. (2012), *Outrigger System Design Considerations*,
International Journal of High-Rise Buildings 1(3), pp. 237–246. Sections
1.1–1.2 and 2.1–2.3, pp. 237–239, discuss force transfer, diaphragm
stiffness and building-dependent outrigger elevation. Figure 2 on p. 239
shows column-to-core gravity load transfer.
[CTBUH paper](https://global.ctbuh.org/resources/papers/download/1977-outrigger-system-design-considerations.pdf#page=4)

Korkmaz, Ş. and Kirçil, M. S. (2026), *A Procedure for the Estimation of the
Supplemental Damping for Design and Retrofit of RC Buildings with FVDs*,
Buildings 16(4), 711. Section 3.1 and Table 4 link damper force capacity,
damping coefficient and computed stroke demand for the analyzed layouts.
[DOI 10.3390/buildings16040711](https://doi.org/10.3390/buildings16040711)

## Round tubes

`round_chevrons` gives every steel leg one round tube without ribs. The section is named like `457.2*19.05 CHS` and carries its size in `round_m`. Dampers and the steel that stands for their weight stay as they are. This is a trial option, not the common size.

## Ribs on the braces

`resize_chevrons` takes `ribs_mm`, the depth and thickness of one flat rib along the middle of each tube face. The section is then named like `350*350*16 SHS ribs 90*14`. Its area, weight and bending stiffness include the ribs. The torsion constant stays that of the tube, because the braces are hinged. Only the steel braces of M1, M3, M4, M5 and M6 get ribs. Dampers get none, so M2 stays as it is, and M0 has no braces. See [buckling braces](../nonlinear_time_history/buckling_braces.py.md).

## Fixed core and initial analysis

The fixed-footprint trial changes the 20 M1 steel diagonals to a nominal 400 × 400 × 20 mm hollow square. The source rows remain intact. Assembly recomputes the trial area, stiffness and weight. This uses ideal sharp corners. Obtain the product properties and check buckling class, local slenderness, connection capacity and clearance. Other layouts keep their original steel and device host rules.

## Inverted-V centre wall study

The SHS 450 × 450 × 16 and 500 × 500 × 16 or 20 options use catalogue A, I and J. Device host mass remains separate. The optional grade override updates frame E and G and shell E and material assignment before assembly. It keeps source metadata and density. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

## Exported-size control and coupling check

For the exported SHS 350 × 350 × 16 baseline retain the native properties. An inverted-V leg must not inherit a temporary 400 mm trial section.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

## Beam 800 × 1,050 mm with 4.00 m storeys

The chevron height is checked against the supplied storey height. A 3 m half-bay and 4 m rise produce a 5 m analytical leg. The research comparison uses CHS 406.4 × 20 mm without ribs. See the [evidence and limitations](../../../validation/20261227_BEAM800X1050_STOREY4000/README.md).

## Current floor schedule

Check each brace axis using its own end elevations. The 3 m half-bay and 3.80 m rise give a 4.84149 m centreline.
