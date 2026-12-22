# opensees_studio.py source guide

The [launcher](../../../../components/ui/opensees_studio.py) starts the external OpenSees Studio desktop GUI for the thesis workbench menu and `python -m components.ui.opensees_studio`. It forwards an optional existing `.ospj` file using Studio's `--open` argument. The workbench launches Studio as a child process with its own application working directory. User-initiated project saves and results are owned by Studio.

The per-edition overrides are `OPENSEES_STUDIO_PY_EXE` and
`OPENSEES_STUDIO_TCL_EXE`. Each supersedes its own saved executable.
The preference files are `studio-openseespy-executable.txt` and
`studio-tcl-executable.txt` under `%LOCALAPPDATA%\ETABS_OpenSees`.
Executable settings also accept the extracted app folder or its parent
folder containing `OpenSeesStudio`. The launcher reads the original
`ETABSOpenSeesThesis/studio-executable.txt` preference for older installs.
If a saved file has moved, it looks for the next available installation.
With no project or edition argument, the configured ogunc executable has priority. With a project path, the
extension selects the edition. `--edition` chooses a specific executable.
[Setup and usage](../../../programs/OPENSEES_STUDIO.md)

`launch_case_view` uses the configured Studio source checkout to run the
[converted-case viewport](opensees_studio_view.py.md) in a separate process.
It passes the local export directory, expected assembly SHA-256 and thesis
interpreter. Studio resolves its own modules from the source working directory.
The child can resolve thesis modules through the launcher-controlled Python
path. The upstream executable remains available for standalone `.ospj` projects.

`configure_native_source` selects a pinned source edition for in-app thesis
results. `launch_native_review` starts its verified project through the
[native analysis and results adapter](opensees_studio_native.py.md).

`configure_executable` checks the selected edition before atomically saving
its executable. The ogunc build has the `_internal/opensees_studio/data`
directory. `write_portable_case_project` delegates to the shared project
writer for the verified assembly, research materials and FVDs. ogunc 0.0.93
launches its editor without a startup project loader. The workbench copies
the path for its **File → Open** dialog. [ogunc GUI entry point](https://github.com/ogunc/opensees-studio/blob/v0.0.93/src/opensees_studio/app.py)

`case_project_suffix` routes the installed build with its MCP companion to the native `.ospj` material review project. Source mode continues to use the attached viewport. [Project writer](opensees_studio_project.py.md)

Verify command dispatch for both installation modes, paths containing spaces,
existing `.ospj` projects, expected assembly fingerprints and configuration
errors. Validate the packaged executable on Windows with a Studio project.
Engineering interpretation requires independent source and numerical checks.
[Thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

## Reopen a linked case

Choose a saved project in Module 37 or run `python -m components.ui.opensees_studio PROJECT`
with the thesis interpreter. The material receipt identifies the exact model,
configuration and source export. The command opens the configured Studio adapter
and retains the shared analysis and Results controls. Named project export on
Windows writes a matching `.cmd` launcher for each edition. Use that launcher
to open the thesis review from Explorer.
