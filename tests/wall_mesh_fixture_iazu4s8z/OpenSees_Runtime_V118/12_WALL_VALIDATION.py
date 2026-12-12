"""Open the wall-validation workbench.

Owner: OpenSees_Wall_Validation_V147.py
Inputs and outputs: Select the wall validation configuration; native runs execute in a child process.
Limitations: A wall test is not evidence of whole-building convergence.

Workflow ID: wall_validation
[REF docs/programs/07_WALL_VALIDATION.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import runpy


if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).resolve().parent / 'OpenSees_Wall_Validation_V147.py'),
                   run_name='__main__')
