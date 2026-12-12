"""Open the linear time history workbench.

Owner: components/linear_time_history/runner_and_gui.py
Inputs and outputs: Use the selected model, motion records and analysis settings.
Limitations: Linear histories do not establish nonlinear convergence or acceptance.

Workflow ID: linear_time_history
[REF docs/programs/14_LINEAR_TIME_HISTORY.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    runpy.run_path(str(ROOT / 'OpenSees_Linear_Time_History_NBC105_V115.py'), run_name='__main__')
