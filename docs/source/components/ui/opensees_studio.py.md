# opensees_studio.py source guide

The [launcher](../../../../components/ui/opensees_studio.py) starts the external OpenSees Studio desktop GUI for the thesis workbench menu and `python -m components.ui.opensees_studio`. It forwards an optional existing `.ospj` file using Studio's `--open` argument. The workbench launches Studio as a child process with its own application working directory. User-initiated project saves and results are owned by Studio.

Executable mode uses `OPENSEES_STUDIO_EXE` or the standard per-user Windows installation. Source mode requires both `OPENSEES_STUDIO_ROOT` and `OPENSEES_STUDIO_PYTHON` and runs Studio's `app.main` with the configured interpreter. Choose one mode. The launcher uses the local installation and requires only the Python standard library. Studio handles its own dependencies, project units, and modeling rules. [Setup and usage](../../../programs/OPENSEES_STUDIO.md) · [Reference entry point](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/app/main.py)

`launch_case_view` uses the configured Studio source checkout to run the
[converted-case viewport](opensees_studio_view.py.md) in a separate process.
It passes the local export directory, expected assembly SHA-256 and thesis
interpreter. Studio resolves its own modules from the source working directory.
The child can resolve thesis modules through the launcher-controlled Python
path. The upstream executable remains available for standalone `.ospj` projects.

`configure_executable` remembers a custom executable for the current Windows
account. `write_portable_case_project` serializes the verified assembly's
geometry to the portable 0.0.93 `.osmodel` schema in the owning export's
software diagnostics folder. The schema requires a section ID for display
elements. That ID has no section definition in the copy, so it cannot run as
a thesis model. The workbench passes the path to the user for Studio's
**File → Open** dialog.

`case_project_suffix` routes the installed build with its MCP companion to the native `.ospj` material review project. Source mode continues to use the attached viewport. [Project writer](opensees_studio_project.py.md)

Verify command dispatch for both installation modes, paths containing spaces,
existing `.ospj` projects, expected assembly fingerprints and configuration
errors. Validate the packaged executable on Windows with a Studio project.
Engineering interpretation requires independent source and numerical checks.
[Thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)
