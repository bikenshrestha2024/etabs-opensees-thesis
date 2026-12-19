"""Open the gravity comparison and reporting workbench.

Owner: components/gravity/gui_and_reports.py
Inputs and outputs: Use the existing gravity GUI and selected export/model inputs.
Limitations: Full gravity comparison is separate from NBC seismic mass; local reaction equivalence requires native evidence.

Workflow ID: gravity
[REF docs/programs/10_GRAVITY.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    if any(arg.split("=", 1)[0] == "--verified-edge-input" for arg in sys.argv[1:]):
        from components.gravity.native_edges import launch

        raise SystemExit(launch())
    runpy.run_path(str(ROOT / 'OpenSees_Gravity_GUI_V110.py'), run_name='__main__')
