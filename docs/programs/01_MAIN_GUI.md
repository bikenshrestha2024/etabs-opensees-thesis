# 01 — Main GUI

Open [`01_MAIN_GUI.py`](../../01_MAIN_GUI.py) in Spyder, or execute `python 01_MAIN_GUI.py` from the complete repository. Historical `01.py` and `01_WORKFLOW_START.py` commands are available through `python tools/run_workflow.py OLD_FILENAME.py`.

The canonical launcher starts a fresh process using the current Python interpreter, preserves exit status, and dispatches the internal V116 facade to `components/ui/application.py`. Importing the canonical entry leaves the workbench closed. Original startup implementations are retained in the [archive](../../archive/launchers/README.md).

The latest startup log is recorded by the local `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS/LATEST.txt` pointer under the running checkout or copied runtime. If the pointer cannot be written, the launcher reports the error and unique log path on stderr and preserves the actual child exit status. A process-start failure or a Tk callback exception records its original traceback in the log. Opening the workbench is separate from running ETABS import or verifying a structural model.

**Inputs:** Existing ETABS EDB, source workbook registration and output folder; no inputs are baked into this launcher. Do not mix old exported runtime modules with current repository code.

Import targets the original export root. Project-dependent tools use the selected export, including when the workbench also contains a previously opened case.

From **Model**, open **37 — OpenSees Studio — converted model and analyses** to
pass the selected export to the Studio workbench. [Standalone Module 37 guide](OPENSEES_STUDIO.md)

Run `python -m pytest -q tests/test_main_launcher_short_alias.py` to check startup and archival integrity. On Windows, set `OPENSEES_STARTUP_SMOKE=1` before running `01_MAIN_GUI.py` to open the Tk window briefly and verify startup.

[Startup pointer review and exact-blob inventory checkpoint](../review/ledger/20261129_B9D7210_STARTUP_POINTER.json).

## 2026-12-04 — startup evidence and failure diagnostics

The launcher reserves an exclusive unique local startup log (timestamp, process ID and random suffix), rejects a linked or unusable log directory before spawning, and enables unbuffered Python child output for timely diagnostics. The advisory `LATEST.txt` is published from a unique temporary file, cleaned on failure; a blocked pointer does not change the child exit status. Error dialogs read at most 12,000 bytes and show the last 3,000 decoded characters; unavailable logs preserve the original exit code in the diagnostic. Existing runtime copies remain standard-library-only. No model parameters, analysis gates, callback routing or archive launchers change. This is bounded I/O, not a measured startup speedup or a complete filesystem concurrency guarantee. Tests: `tests/test_main_launcher_short_alias.py`.

## Startup diagnostics

New launches write a distinct UTC-stamped log and publish `LATEST.txt` in `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS`. The pointer contains the absolute path of the last published launch log. When the GUI is launched directly, callback errors append to `callback_errors.log` in the same directory. Both writers reject linked diagnostic paths and report logging failures on stderr. This checkout ignores new startup diagnostics in Git.

If writing or flushing the startup header fails, the launcher reports the path and filesystem error on stderr, exits with `1`, and leaves the previous `LATEST.txt` pointer in place. If closing the parent log fails after the child starts, the launcher reports the error, attempts to publish the available log, and waits for the child. It returns the child's nonzero status when available, or `1` if only logging failed.

The two V155 logs in [`Startup_Logs/`](../../Startup_Logs/) preserve the older workbench behavior. One records GUI startup and the other records `FileNotFoundError` and `NameError` traces after startup. These logs contain no current native solver evidence. The old folder and legacy launchers retain their archived paths.
