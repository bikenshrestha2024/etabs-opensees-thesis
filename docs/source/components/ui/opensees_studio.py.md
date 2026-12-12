# opensees_studio.py source guide

The [launcher](../../../../components/ui/opensees_studio.py) starts the external OpenSees Studio desktop GUI for the thesis workbench menu and `python -m components.ui.opensees_studio`. It forwards an optional existing `.ospj` file using Studio's `--open` argument. The workbench launches Studio as a child process with its own application working directory. User-initiated project saves and results are owned by Studio.

Executable mode accepts a file or extracted folder from `OPENSEES_STUDIO_EXE`. On Windows it also checks the per-user location saved by **Locate Studio…**, then the standard per-user installation. Source mode requires both `OPENSEES_STUDIO_ROOT` and `OPENSEES_STUDIO_PYTHON` and runs Studio's `app.main` with the configured interpreter. Source settings and an explicit executable override are mutually exclusive. The launcher uses the local installation and requires only the Python standard library. Studio handles its own dependencies, project units, and modeling rules. [Setup and usage](../../../programs/OPENSEES_STUDIO.md) · [Reference entry point](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/app/main.py)

`launch_case_view` uses the configured Studio source checkout to run the
[converted-case viewport](opensees_studio_view.py.md) in a separate process.
It passes the local export directory, expected assembly SHA-256 and thesis
interpreter. Studio resolves its own modules from the source working directory.
The child can resolve thesis modules through the launcher-controlled Python
path. The upstream executable remains available for standalone `.ospj` projects.

Verify command dispatch for both installation modes, paths containing spaces,
existing `.ospj` projects, expected assembly fingerprints and configuration
errors. Validate the packaged executable on Windows with a Studio project.
Engineering interpretation requires independent source and numerical checks.
[Thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)
