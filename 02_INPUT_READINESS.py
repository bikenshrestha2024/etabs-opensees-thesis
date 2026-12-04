"""Canonical input readiness launcher.

[REF docs/programs/02_INPUT_READINESS.md]
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from OpenSees_Workflow_V144 import launch

if __name__ == "__main__":
    launch()
