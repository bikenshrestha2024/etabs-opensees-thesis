# Main launcher regression

**Source:** `tests/test_main_launcher_short_alias.py`. Tests the single `01_MAIN_GUI.py` entry, real fresh-child exit status, startup logs, archive Git blob hashes and generated runtime launcher. No real ETABS, desktop or solver is invoked. Run `python -m unittest discover -s tests -p 'test_main_launcher_short_alias.py' -v`.

A blocked `LATEST.txt` destination is exercised with a real fresh child returning 0 or 7; the advisory pointer failure must not mask its status or unique log. The Tk error dialog is intercepted in this test; rendered GUI behavior is not verified.

2026-12-04: five regressions cover bounded UTF-8 tail reads, missing log diagnostics, same-timestamp launch preservation, unusable and linked log directories. The blocked-pointer test additionally verifies temporary file cleanup. These fixtures do not establish a native GUI startup or engineering acceptance.

The launcher and direct callback tests check publication under `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS`. They also exercise a linked diagnostics parent and a callback log linked to existing evidence.
