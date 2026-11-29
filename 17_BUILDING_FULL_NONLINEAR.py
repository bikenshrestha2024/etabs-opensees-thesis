"""Use the shared exploratory NLTHA launcher; select the current export explicitly."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).resolve().with_name('15_BUILDING_NONLINEAR_TRIAL.py')),
                   run_name='__main__')
