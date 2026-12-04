"""Open the source-input and evidence-readiness workbench.

Owner: OpenSees_Workflow_V144.py
Inputs and outputs: Select an export folder; inspect available values and evidence status.
Limitations: Readiness reports are not solver or engineering acceptance.

Workflow ID: input_readiness
[REF docs/programs/02_INPUT_READINESS.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import sys,runpy,os
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from OpenSees_Workflow_V144 import launch
if __name__ == '__main__':
    launch()
