# OpenSees Studio desktop modeler

Start `01_MAIN_GUI.py`, then choose **OpenSees Studio → Launch Studio** for the original ribbon-based 3D workspace or **OpenSees Studio → Open Studio project…** to select an existing `.ospj` file. Studio opens in its own window and works without a selected ETABS case. [Main launcher](../../01_MAIN_GUI.py)

Use Module 35 for the B01–B12 thesis benchmarks. [Verification Studio](35_VERIFICATION_STUDIO.md)

## Set up Studio

On Windows, install OpenSees Studio v1.0.34-alpha. The workbench detects the standard per-user installation at `%LOCALAPPDATA%\Programs\OpenSees Studio\OpenSeesStudio.exe`. [Upstream Windows release](https://github.com/sumonrh/OpenSeesStudio/releases/tag/v1.0.34-alpha)

For a portable or custom Windows installation, set `OPENSEES_STUDIO_EXE` to the full path to `OpenSeesStudio.exe` before starting the workbench.

For a source installation, follow Studio's development setup in a separate Python 3.12 environment. Set `OPENSEES_STUDIO_ROOT` to the folder containing `app/main.py` and `OPENSEES_STUDIO_PYTHON` to that environment's Python executable. Clear `OPENSEES_STUDIO_EXE` when using source mode. Launch the thesis workbench from the shell or IDE that has these settings. [OpenSeesStudio source at the reference revision](https://github.com/bikenshrestha2024/OpenSeesStudio/tree/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de#development--packaging)

The same configuration works from the thesis repository root in a terminal.

```sh
python -m components.ui.opensees_studio
python -m components.ui.opensees_studio "path/to/model.ospj"
```

## Work with models

- Open and save Studio projects as `.ospj`. Use the numbered thesis workflow for ETABS exports, model-bound analysis, and evidence. The launcher transfers only the Studio project you explicitly select.
- For compatible OpenSees Tcl files, use **File → Import Tcl** in Studio. Studio imports numbers in its base units of kN, mm, tonne, and seconds. Convert values from the thesis kN–m–s units before importing. The importer handles a subset of model commands and skips analysis commands and procedures. Review the import log and verify geometry, sections, supports, and loads before using the model. [Studio Tcl import](https://github.com/bikenshrestha2024/OpenSeesStudio/tree/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de#script-console--tcl-import)
- Use the alpha release for noncommercial research and education. Thesis engineering qualification follows the source-bound evidence gates. [Studio license](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/LICENSE.txt) · [Studio disclaimer](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/DISCLAIMER.md) · [Thesis acceptance gates](../00_THESIS_ACCEPTANCE_GATES.md)
