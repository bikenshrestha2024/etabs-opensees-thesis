"""Compatibility entry point for the canonical ETABS–OpenSees workbench."""
from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("01_MAIN_GUI.py")), run_name="__main__")
