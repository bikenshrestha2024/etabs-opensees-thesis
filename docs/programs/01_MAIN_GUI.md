# 01 — Main GUI

Open [`01.py`](../../01.py) in Spyder and run it, or execute `python 01.py` from the complete repository. Both the short entry and [`01_WORKFLOW_START.py`](../../01_WORKFLOW_START.py) forward to the canonical [`01_MAIN_GUI.py`](../../01_MAIN_GUI.py) launcher.

The canonical launcher starts a fresh process using the current Python interpreter, preserves exit status, and dispatches the internal V116 facade to `components/ui/application.py`. Importing any of the three entries leaves the workbench closed. Original startup implementations are retained in the [archive](../../archive/launchers/README.md).

The latest startup log is normally recorded in the local `Startup_Logs/LATEST.txt` pointer. If the advisory pointer cannot be written or replaced, the launcher reports the filesystem error and unique log path on stderr, still waits for its child, and preserves the actual child exit status. A process-start failure or a Tk callback exception records its original traceback in the log. Opening the workbench is separate from running ETABS import or verifying a structural model.

**Inputs:** Existing ETABS EDB, source workbook registration and output folder; no inputs are baked into this launcher. Do not mix old exported runtime modules with current repository code.

Import targets the original export root. Project-dependent tools use the selected export, including when the workbench also contains a previously opened case.

Run `python -m pytest -q tests/test_main_launcher_short_alias.py` to check startup and archival integrity. On Windows, set `OPENSEES_STARTUP_SMOKE=1` before running `01_MAIN_GUI.py` to open the Tk window briefly and verify startup.

[Startup pointer review and exact-blob inventory checkpoint](../review/ledger/20261129_B9D7210_STARTUP_POINTER.json).

## 2026-12-04 — startup evidence and failure diagnostics

The launcher reserves an exclusive unique local startup log (timestamp, process ID and random suffix), rejects a linked or unusable log directory before spawning, and enables unbuffered Python child output for timely diagnostics. The advisory `LATEST.txt` is published from a unique temporary file, cleaned on failure; a blocked pointer does not change the child exit status. Error dialogs read at most 12,000 bytes and show the last 3,000 decoded characters; unavailable logs preserve the original exit code in the diagnostic. Existing runtime copies remain standard-library-only. No model parameters, analysis gates, callback routing or archive launchers change. This is bounded I/O, not a measured startup speedup or a complete filesystem concurrency guarantee. Tests: `tests/test_main_launcher_short_alias.py`.
