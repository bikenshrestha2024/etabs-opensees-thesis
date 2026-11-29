# 01 — Main GUI

Open [`01_MAIN_GUI.py`](../../01_MAIN_GUI.py) in Spyder and run it, or execute `python 01_MAIN_GUI.py` from the complete repository. This is the sole supported main workbench launcher.

The launcher starts a fresh process using the current Python interpreter, preserves exit status, and dispatches the internal V116 facade to `components/ui/application.py`. Importing it does not open the workbench. Original startup entries are retained in the [archive](../../archive/launchers/README.md).

The latest startup log is recorded in the local `Startup_Logs/LATEST.txt` pointer. A process-start failure or a Tk callback exception records its original traceback in the log. Opening the workbench is separate from running ETABS import or verifying a structural model.

**Inputs:** Existing ETABS EDB, source workbook registration and output folder; no inputs are baked into this launcher. Do not mix old exported runtime modules with current repository code.

Import targets the original export root. Project-dependent tools use the selected export, including when the workbench also contains a previously opened case.

Run `python -m pytest -q tests/test_main_launcher_short_alias.py` to check startup and archival integrity. On Windows, set `OPENSEES_STARTUP_SMOKE=1` before running `01_MAIN_GUI.py` to open the Tk window briefly and verify startup.
