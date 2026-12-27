# Installed OpenSees Studio project adapter

The [CHS457 comparison](chs457_export.py.md) uses its own verified receipt and separates inherited FVD parameters from qualification. The portable review carries nodal masses even before spectra are available. Earthquake patterns still require the matching case results.

For current R90 models see the [beam workflow](studio_line_beams.py.md). Earlier shell counts and linked design reports apply to the shell reference.

Shells receive nonzero review section IDs grouped by thickness. The shell thickness and material still define their properties. Regenerate old projects containing section 0. The review representation cannot supply nonlinear calibration.

[Source](../../../../components/ui/opensees_studio_project.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

`write_case_project` takes a verified assembled-case snapshot and publishes
the requested Studio project after its OpenSeesPy script and source trace.
A supplied portable project name sets the display title and the project, script and evidence file stems.
The Studio review keeps saved dimensions, connectivity and element tags.
It converts metres to millimetres, m² to mm², and m⁴ to mm⁴. For the established
thesis export it preserves the 32 physical supports. Return nodes follow the selected mesh plan.

The preferred `.osmodel` stores review sections and materials in the
native thesis units (kN, m, tonne and seconds). Its ElasticSection gives the
frame tangent and its elastic plate section gives the shell tangent. Saved
frame orientations translate to ogunc's local-axis angle. Automatic
frame meshing is disabled to preserve the source segment identities.
Axial Maxwell links use the original metre-based K and Cd.
The portable material catalog includes the Concrete01 reference and Steel02
previews. The full BRB isotropic hardening terms live in the accompanying
script. [ogunc project schema](https://github.com/ogunc/opensees-studio/blob/v0.0.93/src/opensees_studio/core/project.py) ·
[ogunc element axes](https://github.com/ogunc/opensees-studio/blob/v0.0.93/src/opensees_studio/core/geometry/local_axes.py) ·
[ogunc links](https://github.com/ogunc/opensees-studio/blob/v0.0.93/src/opensees_studio/core/geometry/links.py)

The material table takes its RC review tangents and rebar preview from
`PEER_2015_12_SINGLE_SOURCE`. The frame stiffness is the Concrete01 initial
tangent and the shell stiffness is the ConcreteCM web modulus. Guerrero
Bobadilla et al. Table 5 supplies the conventional steel profile modulus and
the separate BRB core Steel02 reference. The report identifies the transfers
and the assumed Poisson ratios. [Load and motion inputs](opensees_studio_inputs.py.md)
transfer from the verified export. [Earthquake cases, node masses and sized dampers](opensees_studio_cases.py.md)
come from saved results of the same model.
[PEER Appendix B.3, pp. 90–91](https://peer.berkeley.edu/publications/2015-12) ·
[Guerrero Bobadilla et al., Table 5, p. 5](https://doi.org/10.1016/j.soildyn.2025.109700)

The native companion reuses the existing RC fiber templates and changes their
material inputs to the PEER transfer. It also defines the exact PEER wall web
card and Guerrero numerical BRB core card. Its units are kN–m–s. The template
bar layouts and Concrete01 post-peak values remain documented assumptions.
The Studio review uses elastic RC member displays. OpenSeesPy creates the
reinforced fiber templates and the wall card from the companion.

FVDs use native Studio devices at the saved brace endpoints, including staged
assignments. The adapter validates their source binding before replacing the
corresponding brace in the review copy. For kN–mm–s, it divides spring stiffness
by 1,000 and divides Cd by 1,000 raised to alpha. The device acts along the
brace chord and exports as a `ViscousDamper` and an axial `twoNodeLink`. The
provenance report records both unit systems, the original activation flag,
the replaced source section and any failed binding. The selected case and
its native analysis overrides are read-only. [OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

A checked placement link adds selectable groups for individual bays as well as
the four level-and-axis groups. The individual material names in the portable
project include the checked storey, bay and solver element tag. The Tcl-capable
adapter shows the element's Maxwell parameters beneath **Materials**.

The review omits native wall-edge transfer, complete frame releases,
reinforced frame assignments, and nonlinear wall and BRB assemblies. The
linked GUI controls open the thesis analyses with their original solver inputs.

The project and its source trace reference the case's shared
[results report](opensees_studio_runs.py.md). A Studio-only FVD review link
retains both source and display EDB hashes when separately converted
assemblies have the same configuration and input values. Only the order of
the self-weight audit's pattern rows may differ.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

See the [M5 R90 linear column replay](../nbc105/r90_columns.py.md) for the revised cage, archived demand and separate Annex B sensitivity.

## Common R90 bars

Run **More tools → M0–M6 member checks** and **Open bar schedule and flags** in the direct controls. Save both Studio projects again to include the matching report paths in the materials files and the project index. See [opening reinforcement and separate sensitivities](../nbc105/r90_fixed_detail.py.md). Proposed bars stay outside the active solver models.

See [exact member selection](studio_member_groups.py.md) and the [fixed-size follow-up](../nbc105/r90_followup.py.md).

## R90 member sizes and wall mesh

The R90 export replays the linear wall splits before assigning the eight size groups. Evidence records the wall parents and connector counts. The review projects omit solver-only edge connectors. See the [mesh guide](../model/r90_wall_mesh.py.md).

## Coupling beams

`_coupling_beams` takes the beam elements above the doors from the [coupling beam module](../model/lintel_beam_hinge.py.md). Each beam shows its true section, 600 × 1500 mm in the size study, and the effective inertia of PEER Table 4-3 (printed p. 4-24). The wall panels above the doors are left out. Element tags are those of the solver. The spring at midspan is rigid in the linear model, so both halves share one node here. The end ties and the reduced shear stiffness are not in the Studio project, and its audit file says so.

## Steel plates and steel stiffness, 26 December 2026

Both Studio files show the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md) as shells of their own on the nodes of the walls, in the group `WALL STEEL PLATE`, with the element numbers of the solver.

The reference modulus of the brace steel is stored in MPa. The writer read it as GPa, so steel braces outside the retained study came out 1,000 times too stiff in the Studio files. The solver runs of this project never used that number. The writer now takes the modulus from the braces of the saved model.

Both Studio files show the floors as `ShellDKGQ` and the walls as `ShellMITC4`, like the analysis ([reason](../shared/shell_actions.py.md#floor-element)).

## Walls with a plate

The wall shells get the thickness of the concrete beside the plate, 564 mm, and the plate is a shell of 36 mm on the same nodes. So the space of the plate counts once.

## Current floor schedule

Project sections retain their model dimensions. Compare the 14 file digests against Build/StudioViews.csv before using review geometry.
