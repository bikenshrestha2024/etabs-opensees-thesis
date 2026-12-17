# Outrigger layout variants

[Source](../../../../components/model/outrigger_layout.py)

The original assembled Export 5 supplies the Storey 13 outrigger and belt
templates and the roof cap template. Member roles use explicit source
categories or reviewed frame IDs when present. The existing wall-joint
and roof-band classification supplies the roles for generic export braces.
Export 5 has 20 outrigger diagonals and 36 belt diagonals at Storey 13,
and 56 cap diagonals at Storey 25.

Select any subset of Storeys 3, 5, 7, 9, 11, 13, 15, 17, 19, 21 and 23.
Replicated diagonals preserve the plan coordinates and fractional height
within the source storey band. Both ends must match unique, connected
joints in the target band within the export's six-decimal metre coordinate
resolution. An existing coincident member, an unconnected joint, an
assigned distributed load on a changed brace or an unreviewed nonzero
template end offset stops the operation. Original chords, beams, columns,
floor and wall areas and foundation restraints are used in the derived
export. The existing builder recomputes stiffness, self-weight and the
storey mass ledger.

Belt trusses are chosen per outrigger storey (`belt_storeys`, CLI
`--belt-storey N`, repeatable). The legacy `--belt` flag still means every
selected storey. A belt on a subset of the outrigger storeys is labelled
`Custom`; M3–M6 keep their all-storey meaning. Adding or removing a cap or
belt truss is a change to the requested layout, always rebuilt from the
original Export 5 template, so the original export is never edited. The
shared dialog (`opensees_studio_outrigger.py`) provides *Replicate 13 to
all*, *Add/Remove belt* and *Add/Remove cap* shortcuts. It opens from the
converter, OpenSeesPy Studio and Tcl Studio.

The control writes a separate export, source fingerprints, member-level
template and destination IDs, and a completion receipt. The original
ETABS export stays available for future variants. The new model's geometry,
force path, demand and device sizing require their own engineering review.

| Preset | Outriggers | Belt | Cap | Device intent |
| --- | --- | --- | --- | --- |
| M0 | Off | Off | Off | Conventional |
| M1 | Selected storeys | Off | Off | Conventional |
| M2 | Selected storeys | Off | Off | Damped |
| M3 | Selected storeys | On | Off | Conventional |
| M4 | Selected storeys | On | Off | Damped |
| M5 | Selected storeys | On | On | Conventional |
| M6 | Selected storeys | On | On | Damped |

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
