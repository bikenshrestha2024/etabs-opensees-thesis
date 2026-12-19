"""Open the reviewed-model nonlinear time history workbench.

Owner: components/nonlinear_time_history/runner_and_gui.py
Inputs and outputs: Use the existing model selection and readiness gates.
Limitations: A launch or a diagnostic run does not establish full-history engineering acceptance.

Workflow ID: nonlinear_reviewed_model
[REF docs/programs/16_NONLINEAR_REVIEWED_MODEL.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    runpy.run_path(str(ROOT / 'OpenSees_Nonlinear_Time_History_NBC105_V116.py'), run_name='__main__')
