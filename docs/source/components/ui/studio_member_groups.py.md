# Select one member size in either Studio

The separate [CHS457 comparison](chs457_export.py.md) uses a circular brace group driven by the section name and outside diameter. It verifies both before populating the selector and excludes all damper hosts.

For current R90 models see the [beam workflow](studio_line_beams.py.md). Earlier shell counts and linked design reports apply to the shell reference.

In the direct R90 form, open **M0** through **M6**, then **Member groups**. The GUI checks both project hashes and compares their tag lists before displaying counts and offering **Copy element tags**. For older exports use **Save both Studio projects** or the seven-layout export. Reopen from the main GUI or use the new companion .cmd. An existing window keeps the project it already loaded.

1. Choose **Beams**, **Columns · 1100 × 1100 mm** (300) or **Columns · 1250 × 1250 mm** (150), **Braces**, **FVD**, **Shear walls**, **Coupling beams** or **Slabs** in the **Direct OpenSeesPy** dock.
2. **Select** highlights that group. **Only** hides all other sizes and families. **All** restores visibility. Absent groups show zero in the selector and are disabled.
3. Tcl Studio also provides **Structure Groups**. Double-click the group and choose **Activate**. The linked window preserves the exact element IDs when only elements are selected. The original viewport added other members whenever their ends belonged to visible nodes. Intentional node selections retain Studio’s native behavior.
4. In OpenSeesPy Studio expand **Member groups** in Model Explorer and click a row. Both editions retain the individual FVD bay groups.

Build groups after replacing damper hosts. Only existing shear-wall panels whose source objects match the complete lintel register enter the coupling-beam group. Both shell sections keep the same original material and thickness. The elastic beam formulation is also used by columns, so classification uses the source role. FVDs remain proposed devices in the review project. No change to mass, stiffness, physical members, results or force participation follows from visibility.

[Counts by layout](../../../../REPORTS/STUDIES/R90/Standalone/MemberGroups.csv) refer to elements. The 200 coupling panels represent 100 headers. The eight size groups partition all project elements. The linear wall split plan adds 175 nodes and increases the wall count from 3,200 to 3,400 panels. The 200 coupling panels are counted separately. See the [wall mesh comparison](../model/r90_wall_mesh.py.md). Individual FVD location groups overlap the FVD family by design. Linked behavior is supplied by the project adapters for sumonrh 1.0.36-alpha and ogunc 0.0.94. The installed applications remain unchanged.

## Coupling beams as beam elements

The normal review shows the coupling beams as the elastic runs model them: 200 beam elements in group 07, 600 × 1500 mm. The rigid links at the beam ends have their own group, "Coupling beam links", outside the eight size selectors. A project built with wall panels above the doors still gets the same group. See the [coupling beam module](../model/lintel_beam_hinge.py.md).

## Steel plates in the walls

A model with [wall plates](../nonlinear_time_history/wall_steel_plates.py.md) has a ninth group, "Steel plates in the walls". Its elements keep the tags of the solver. When the wall edge plan splits a wall panel, the plate on it is split in the same way. A model without plates keeps the eight groups.

## Size of the beams and walls

`beam_group` names the beam group after the beam in the model, such as `01 Beams · 550 × 1000 mm`. The current size comes from [common_sections](../model/common_sections.py.md). The archived 480 and 550 mm beams still open. Any other size, or two sizes in one model, is refused.

A plated wall is drawn as the concrete beside the plate, 564 mm, with the 36 mm plate as a shell of its own. Together they must give the 600 mm wall. The section name says `Shear walls · 600 mm, 564 mm of it concrete`.

## Name of the brace group

`brace_group` makes the name from the brace section saved in the model, such as `04 Braces · SHS 350 × 350 × 16 · ribs 84 × 15 mm`. Projects saved earlier with the text `ribs 90 × 14 mm` still open. Save them again to get the right name.

## Current floor schedule

Group the eight beam sections separately. The common column group is 1,300 mm square. Never relabel physical spans as mesh segments.

A building can have plates of several thicknesses, such as 55 mm in storeys 1 to 5 and 36 mm above. Every wall panel is checked with the plate on its own nodes.
