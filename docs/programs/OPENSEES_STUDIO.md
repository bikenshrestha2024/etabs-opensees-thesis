# 37 — OpenSees Studio

Run [`37_OPENSEES_STUDIO.py`](../../37_OPENSEES_STUDIO.py) as its own module,
then select the saved export folder for your ETABS conversion. The **Model**
tab in Module 01 also opens Module 37 with the current export selected. Module
35 runs the independent B01–B12 benchmarks. [Verification Studio](35_VERIFICATION_STUDIO.md)

```sh
python 37_OPENSEES_STUDIO.py
python 37_OPENSEES_STUDIO.py --export "path/to/saved-export"
```

## Open a converted case

1. Complete the normal ETABS export and OpenSees assembly, or select an
   existing assembled model directory. Module 37 reads the saved model,
   validates its configuration fingerprint, and shows its assembly identity.
   Select an explicit rebuilt model to inspect that version of the assembly.
2. Choose **View converted model in Studio**. The installed Windows Studio
   opens a native `.ospj` review project with literature-based review materials
   and any source-bound FVDs assigned to their saved brace endpoints. The attached viewport is
   also available and supports selecting a saved node or element by tag.
3. In the attached viewport, choose **Numbered workflow operations** to return to Module 37
   with the same export path and assembly fingerprint. Open the existing
   Gravity, Modal, ESM, MRSM, Linear Time History or Nonlinear Time History
   window for that case. Each analysis window retains its inputs, readiness
   gates and output ownership. Select a saved result using its stage tools.

**Find saved runs for this model…** lists runs whose case manifest records the
selected assembly SHA-256. For existing results with legacy or script-only
provenance, open the stage folder or the native analysis window and check that
run's case identity before using it. A shared stage folder can contain results
for several model versions.

The viewer converts coordinates from metres to millimetres for Studio's
viewport. The assignment inspector displays saved source numbers in the
thesis kN–m–s conventions. Saved restraint flags refer to the selected
assembly. The gravity analysis applies its own explicit support-case policy.
The source-bound analysis windows handle solver operations and evidence.
[Thesis acceptance gates](../00_THESIS_ACCEPTANCE_GATES.md)

## Installed Windows Studio material review

The installer places Studio in `%LOCALAPPDATA%\Programs\OpenSees Studio`.
Module 37 detects the `.ospj` build through its companion executable. An
explicit `OPENSEES_STUDIO_EXE` setting should point to the desired installation.
The handoff goes in the selected export's `09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio` folder.

- The `.ospj` file preserves source dimensions, shell thickness, connectivity,
  and element tags in kN–mm–tonne units. Its frame and shell review tangents
  come from the PEER 2015/12 Appendix B.3 material transfer. Conventional
  braces use the 200 GPa steel-profile modulus in Guerrero Bobadilla et al.
  (2025), Table 5. The material table also contains Steel02 rebar and BRB
  previews. [PEER report](https://peer.berkeley.edu/publications/2015-12) ·
  [Guerrero Bobadilla et al.](https://doi.org/10.1016/j.soildyn.2025.109700)
- For the Storey 13 study, select the saved candidate case that contains
  `OpenSees_Element_Overrides_V125.json`. Studio replaces the verified brace
  segments with axial Maxwell dampers under **Devices**, using their existing
  endpoints. In the saved Storey 13 case this gives 20 FVD links and 92
  conventional braces. The source override file stays in its saved state.
  [Storey 13 configuration](../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md)
- The `.materials.py` companion can be run in a fresh OpenSeesPy domain, including
  Studio's Script Console. It creates full Concrete01 and Steel02 definitions
  for the three existing RC fiber templates, the PEER wall web
  ConcreteCM/SteelMPF/FSAM card, the complete Guerrero BRB Steel02 core card,
  and the saved Maxwell materials in kN–m–s. The RC fiber templates retain the
  documented assumed bar layouts.
- The `.materials.json` file links Studio assignments to the ETABS source objects,
  records the source assembly fingerprint and identifies the research profiles,
  assumptions and unrepresented analysis inputs.

The `.ospj` project is for material and geometry review. Use the numbered thesis
workflows for full gravity, the NBC seismic mass and paired NLTHA. They retain
the source, device and material qualification gates. [Installed project adapter](../source/components/ui/opensees_studio_project.py.md)

## FVD device overrides in the viewport

In the attached source viewport, selecting a diagonal with an FVD entry shows
its Cd, K, alpha, review flag and citation. The installed Studio project shows
verified FVDs as devices and exports their `ViscousDamper` and `twoNodeLink`
commands. Use the thesis run outputs to assess device demand and convergence.
[Source guide](../source/components/ui/opensees_studio_fvd.py.md)

## Set up the attached Studio viewport

Use the referenced Studio source checkout and a separate Python 3.12
environment prepared using Studio's development instructions. Set
`OPENSEES_STUDIO_ROOT` to the folder containing `app/main.py` and
`OPENSEES_STUDIO_PYTHON` to that environment's Python executable. Clear
`OPENSEES_STUDIO_EXE` when using source mode. Launch Module 37 from the shell
or IDE that has these settings. [Studio source at the reference revision](https://github.com/bikenshrestha2024/OpenSeesStudio/tree/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de#development--packaging)

In PowerShell, set the paths for your prepared Studio environment.

```powershell
$env:OPENSEES_STUDIO_ROOT = 'C:\Engineering\OpenSeesStudio'
$env:OPENSEES_STUDIO_PYTHON = 'C:\Engineering\OpenSeesStudio\.venv\Scripts\python.exe'
Remove-Item Env:OPENSEES_STUDIO_EXE -ErrorAction SilentlyContinue
python 37_OPENSEES_STUDIO.py --export 'D:\Thesis\Saved export'
```

If a case fails to open, first check its model/configuration match and the
assembly report. A completed older assembly can be available for viewport
inspection even when its stage launchers are unavailable. The stage controls
report the available case context. Reopen the case after rebuilding to use its
new fingerprint. [Case reader contract](../source/components/ui/opensees_studio_case.py.md)

## Use the Windows portable Studio build

For OpenSees Studio 0.0.93, choose **Select Studio executable…** in Module 37
and select `OpenSeesStudio.exe` inside the extracted folder. The workbench
remembers the installation for this Windows account. An explicit
`OPENSEES_STUDIO_EXE` or source configuration takes precedence.

With the portable build selected, **View converted model in Studio** saves a
geometry inspection project under `09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio`,
starts Studio, and copies the project's path. In Studio, press **Ctrl+O** and
paste the path. The `.osmodel` file identifies the selected assembly by
SHA-256. It carries nodes, frame and shell connectivity, saved restraints and
diaphragms in metres. Use Module 37 for source assignments, analysis setup and
saved results. The geometry project has no solver sections, materials, loads
or analysis cases.

## Numbered operations from Studio

In Module 37, open **Numbered operations** to find any workflow launcher from
01 through 37. Search by module number, name, or launcher filename. The Inputs
column shows whether the operation uses the selected export or assembly, opens
independently, or needs inputs you supply.

- Input readiness, material tools, analysis windows, and results open their
  existing controls. The six main analysis windows and the building trial
  keep the checked assembly selection. Export operations are available before
  assembly when their inputs exist.
- Command-line operations show their own help. Enter each flag or value on a
  separate line and choose **Run command**. Use **Open latest command log** to
  inspect its output. With an export selected, logs go under its diagnostics
  folder. The direct nonlinear command takes the selected assembly as its
  model folder. Its separate package and matrix modes remain available through
  its canonical launcher.
- Independent benchmarks open in Module 35. The portable Studio viewport
  stays in its own window while Module 37 keeps the workflow controls and
  selected export.

## Work on native Studio projects

Module 37 can also launch the full Studio editor with an existing `.ospj`
project, or copy an existing portable `.osmodel` path for **Ctrl+O** in Studio.
The standard Windows installer is detected at
`%LOCALAPPDATA%\Programs\OpenSees Studio\OpenSeesStudio.exe`. For a custom
installation, set `OPENSEES_STUDIO_EXE` to the full executable path. The same
commands support source mode. [Upstream Windows release](https://github.com/sumonrh/OpenSeesStudio/releases/tag/v1.0.34-alpha)

```sh
python -m components.ui.opensees_studio
python -m components.ui.opensees_studio "path/to/model.ospj"
```

For compatible Tcl files in the native editor, use **File → Import Tcl** and
review Studio's import log. Its importer supports a subset of model commands.
Studio's internal units are kN, mm, tonne and seconds. Use the attached case
viewport for direct inspection of a thesis assembly. [Studio Tcl import](https://github.com/bikenshrestha2024/OpenSeesStudio/tree/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de#script-console--tcl-import)

Studio is an alpha release for noncommercial research and education. Case
files are read locally. [Studio license](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/LICENSE.txt) · [Studio disclaimer](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/DISCLAIMER.md)
