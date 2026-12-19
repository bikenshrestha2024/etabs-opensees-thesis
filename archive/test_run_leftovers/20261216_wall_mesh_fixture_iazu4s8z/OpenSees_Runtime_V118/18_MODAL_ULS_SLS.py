"""Open ULS/SLS modal analysis and reporting.

Owner: components/modal/gui_and_reports.py
Inputs and outputs: Use the selected model and limit-state settings in the modal workbench.
Limitations: Periods and mass participation require source-matched native verification.

Workflow ID: modal_uls_sls
[REF docs/programs/11_MODAL_ULS_SLS.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    runpy.run_path(str(ROOT / 'OpenSees_Modal_GUI_NBC105_V111.py'), run_name='__main__')
