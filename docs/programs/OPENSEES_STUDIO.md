# 37 — OpenSees Studio

For a new conversion, use **1. Import** in Module 01. To work offline after
conversion, choose the saved case folder. Leave the EDB field blank. The
**Review in** buttons above every stage open Module 37 for the selected case
and request the chosen Studio edition after checking the assembly. To set up
either edition first, open Module 37 from **Model** or **Studio workbench** in
Module 02. You can also start Module 37 directly.

```powershell
python 37_OPENSEES_STUDIO.py --export 'D:\Thesis\Saved export'
python 37_OPENSEES_STUDIO.py --export 'D:\Thesis\Saved export' --operations
```

## Choose a Studio edition

| Module 37 name | Native project | How to open the selected case |
| --- | --- | --- |
| OpenSeesPy Studio (ogunc) | `.osmodel`, kN–m–tonne–s | Preferred. The workbench launches 0.0.93 and copies the generated path. Press **Ctrl+O** in Studio and paste it. [ogunc v0.0.93](https://github.com/ogunc/opensees-studio/tree/v0.0.93) |
| Tcl-capable Studio (sumonrh) | `.ospj`, kN–mm–tonne–s | The workbench opens the project directly. The installed Windows build provides Tcl import/export and a Python/Tcl Script Console with OpenSeesPy. [sumonrh v1.0.34-alpha](https://github.com/sumonrh/OpenSeesStudio/releases/tag/v1.0.34-alpha) |

Use **Set executable…** in each edition's row to select its own
`OpenSeesStudio.exe`. The paths are saved independently for your Windows
account. **View in preferred Studio** picks the configured ogunc build first.
Use the individual rows to choose explicitly. **Open saved Studio project…**
routes by file extension.

For ogunc, **Options → Solver** selects the OpenSeesPy engine. On Windows,
ogunc 0.0.93 uses 64-bit Python 3.12 for OpenSeesPy 3.8.0.0. For a custom
installation, you can select the compatible environment's Python executable.
The sumonrh installer is discovered under `%LOCALAPPDATA%\Programs\OpenSees Studio`.
[ogunc solver settings](https://github.com/ogunc/opensees-studio/blob/v0.0.93/src/opensees_studio/services/engines.py)

For shell launches, you can set `OPENSEES_STUDIO_PY_EXE` and
`OPENSEES_STUDIO_TCL_EXE` to override the saved paths independently.
`OPENSEES_STUDIO_EXE` is supported for older configurations.

```powershell
python -m components.ui.opensees_studio --edition openseespy
python -m components.ui.opensees_studio --edition tcl
python -m components.ui.opensees_studio 'path/to/case.osmodel'
python -m components.ui.opensees_studio 'path/to/case.ospj'
```

## Review the selected assembly and materials

The handoff is written under the selected export's
`09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio`. Both editions use the saved geometry,
element tags, the 32 physical-foundation support policy and the saved
diaphragms. Frame and shell review stiffness comes from the PEER 2015/12
Appendix B.3 material transfer. Conventional braces use the 200 GPa
steel-profile modulus in Guerrero Bobadilla et al. Table 5.
[PEER report](https://peer.berkeley.edu/publications/2015-12) ·
[Guerrero Bobadilla et al., Table 5, p. 5](https://doi.org/10.1016/j.soildyn.2025.109700)

For the Storey 13 study, select the saved candidate case that contains
`OpenSees_Element_Overrides_V125.json`. Both editions show the same 20
Maxwell FVD links at their verified brace endpoints and 92 conventional
braces. ogunc stores a `ViscousDamper` material for each `TwoNodeLink`.
sumonrh exposes the same link under **Devices** and emits Maxwell and
`twoNodeLink` commands in Tcl. The existing override keeps its saved activation
state. [Storey 13 configuration](../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) ·
[OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

The neighboring `.materials.py` defines the complete OpenSeesPy RC fiber
templates, PEER wall web materials, Guerrero BRB core and the FVD cards in
kN–m–s. Run it in a fresh domain, including the sumonrh console if desired.
The `.materials.json` records the assembly fingerprint, each device and
material assignment, units, citations, and assumptions. The RC templates use
the documented assumed bar layouts. The BRB entry is an unassigned reference.
[Project schema and citations](../source/components/ui/opensees_studio_project.py.md)

## Return to the numbered operations and results

Keep the case selected in Module 37 and use **Numbered operations** to find
launchers 01–37 by number, name, or filename. Gravity, Modal, ESM, MRSM, LTHA and
NLTHA also have direct controls under **Model and results**. Their inputs and
saved results remain with the numbered thesis workflows.

Use **Py Studio** or **Tcl Studio** beside any analysis to review the assembly
without starting the analysis. On **Numbered operations**, select a row and
choose **Review model in Studio** for the same case. The project title and
`.materials.json` identify the stage that requested the review. That label
does not certify a result or bind separate inputs such as a motion file or
a specimen to the assembly.

Module 01 is available from an unbound workbench for a new import. For a
different conversion, open Module 01 separately. Studio's Module 05 uses
saved inputs only. Run Module 05 separately for an explicit live ETABS
fallback. Native comparison actions in specialist windows remain optional.
Source checks for registered workbook or comparison evidence still apply.

The two Studio
projects are material and geometry review copies. Gravity, NBC seismic mass,
Kobe excitation and the full NLTHA setup belong to the case-bound thesis
analysis. [Program index](00_PROGRAM_INDEX.md) · [Thesis acceptance gates](../00_THESIS_ACCEPTANCE_GATES.md)

**Find saved runs for this model…** filters run manifests by the selected
assembly SHA-256. **Open latest command log** opens the output of the most
recent numbered command from the workbench. Module 35 opens the independent
B01–B12 benchmarks. [Verification Studio](35_VERIFICATION_STUDIO.md)

## Attached source viewport

The optional attached viewport uses a prepared sumonrh-derived source checkout
with `app/main.py` and `app/viewport.py`. Set `OPENSEES_STUDIO_ROOT` and
`OPENSEES_STUDIO_PYTHON` for that checkout. Clear the legacy generic
`OPENSEES_STUDIO_EXE` when configuring source mode. The viewport's
**Numbered workflow operations** action returns to Module 37 with the same
export path and model fingerprint. [Viewport source revision](https://github.com/bikenshrestha2024/OpenSeesStudio/tree/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de#development--packaging) ·
[Case reader](../source/components/ui/opensees_studio_case.py.md)
