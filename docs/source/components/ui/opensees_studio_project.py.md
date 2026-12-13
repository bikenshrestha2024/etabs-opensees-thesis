# Installed OpenSees Studio project adapter

[Source](../../../../components/ui/opensees_studio_project.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

`write_case_project` takes a verified assembled-case snapshot and publishes
the requested Studio project after its OpenSeesPy script and source trace.
The Studio review keeps saved dimensions, connectivity and element tags.
It converts metres to millimetres, m² to mm², and m⁴ to mm⁴. For the established
thesis export it preserves the 32 physical supports and the additional 44
wall-mesh nodes.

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
and the assumed Poisson ratios. The case has no mass or load definitions.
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

The review omits native wall-edge transfer, complete frame releases, mass,
gravity and seismic cases, reinforced frame assignments, and nonlinear wall
and BRB assemblies.

For stage requests, both project formats include the originating stage in
the project title. The adjacent material trace adds `review_stage`, the
configuration SHA-256 and the source EDB SHA-256 when known (null otherwise).
The stage describes where the review was requested. It adds no solver case,
load, analysis result or evidence of acceptance.
