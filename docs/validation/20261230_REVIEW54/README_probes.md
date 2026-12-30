# Paired stress and strain probes

`probes54.py` is an optional **future reader** for a small set of selected locations. It has no solver import, analysis call, registration hook or queue access. Running the file directly exercises an in-memory fake domain only. The synthetic checks establish the CSV and validation logic. The installed solver response paths and their cost still need verification before any use on a building. No missing historical values can be recovered by this helper.

## Reading one accepted state

Use one `PairedProbes` instance per immutable domain, with the domain owner as the only caller. Supply a fresh exclusive text stream opened with UTF-8 encoding and `newline=""`, a unique run ID, the earthquake time at domain zero, and the selected targets. The job manifest must resolve that ID to the exact motion, orientation, model, units, element tags, local axes and reinforcement assignments.

- `Wall(member, storey, plate, rc, panels)` describes one three-layer plate on an E-SFI-MVLEM-3D wall with the same four nodes in the same order. Supply the FSAM panel count from the built element. A split wall needs a verified pair for each child.
- `Fibre(member, storey, family, tag, section, y_m, z_m, material)` describes a beam, column or fibre brace at an actual local integration fibre. Supply the assigned uniaxial material tag and exact section coordinates in metres. For a circular tube use the discretized cell centroid. A geometric corner or tube extremity can point to a different fibre.

Call `committed(step, time_s, return_code=result)` immediately after a successful single step with its original integer return code, the independent accepted-state sequence number starting at zero and the time read directly from the domain. Include each successful subdivision. Do not call during trial iterations, skipped states or failed attempts. [OpenSeesPy eleResponse](https://openseespydoc.readthedocs.io/en/latest/src/eleResponse.html) reads the current state and accepts the element-specific response tokens. It cannot identify the last converged state independently. The caller must establish that a commit occurred.

The CSV uses domain seconds and record seconds equal to domain time plus the supplied offset. Stresses are kN/m² in the project units, strains are dimensionless, tension is positive and local shear signs are preserved. Blank components are inapplicable. Each accepted state has 12 rows per plate plus the stated panel count plus one row per selected fibre. Check row counts and times against independent accepted-state receipts before relying on an export. A mismatched sequence or clock, failed return code, ambiguous fibre, malformed vector or nonfinite response raises an error before that state is written. A write or flush failure can leave a partial file. Quarantine it.

## Response paths and limits

| Target | Tokens after element tag | Values |
| --- | --- | --- |
| Plate | `material gp fiber layer stress` and `material gp fiber layer strain` | 11, 22, 12, 23, 31 |
| RC macro-panel | `RCPanel panel panel_stress` and `RCPanel panel panel_strain` | 11, 22, 12 |
| Frame or brace | `section sectionNumber fiber y z materialTag stressStrain` | Axial stress, then strain |

[ASDShellQ4](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ASDShellQ4.cpp#L1554-L1569) delegates Gauss points 1–4 to the section. [LayeredShellFiberSection](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/section/LayeredShellFiberSection.cpp#L290-L309) delegates a **one-based** layer number. The current project uses three layers. [PlateFiberMaterial](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/PlateFiberMaterial.cpp#L530-L544) exposes the adapter's own stress and strain. Its [five entries](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/PlateFiberMaterial.cpp#L243-L262) follow the [J2 tensor order](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/J2Plasticity.cpp#L647-L680) with component 33 removed. A six-entry vector from a different adapter is rejected.

The [E-SFI-MVLEM-3D authors](https://github.com/kkolozvari/E-SFI-MVLEM-3D#recorders) specify one-based RC panels. [FSAM](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/FSAM.cpp#L2468-L2478) returns committed panel vectors. A panel averages a macro-fibre region. A plate Gauss point samples a different location. Ordered nodes and time establish the common wall cell only. Never equate a panel number to a Gauss point, or sum their stresses to infer load sharing. Use compatible axes, integration areas and independent signed section cuts to check force balance.

[OpenSeesPy element recorders](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html) use one-based beam integration sections and select the nearest fibre at the requested material. On the first accepted state the helper checks for one unique point within 1e−10 m in the section's [fiberData2 inventory](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/section/FiberSection3d.cpp#L1318-L1335). Its stress and strain must agree with the [uniaxial response](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/UniaxialMaterial.cpp#L345-L349). This requires a compatible 3D fibre section. Unsupported sections, changed meshes or coincident fibres of the same material need a separate reviewed mapping.
