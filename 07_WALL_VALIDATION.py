"""Canonical isolated wall diagnostics launcher.

[REF docs/programs/07_WALL_VALIDATION.md]
"""
from pathlib import Path
import runpy


if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).resolve().parent / 'OpenSees_Wall_Validation_V147.py'),
                   run_name='__main__')
