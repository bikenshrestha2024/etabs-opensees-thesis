"""Cycle isolated wall panels with two solver sequences. Run from the repository root: python docs/validation/20261223_WALL_TANGENT/compare_solvers.py"""
import csv
from pathlib import Path
import sys

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / "tests")]
import test_wall_tangent_solver as panel  # noqa: E402
from components.nonlinear_time_history.runner_and_gui import KRYLOV_METHODS  # noqa: E402

SEQUENCES = {"Newton first": ((("Newton",), 40), (("KrylovNewton",), 40), (("NewtonLineSearch",), 40)),
             "KRYLOV_ONLY": tuple(KRYLOV_METHODS.values())}
rows = []
for width, height in ((0.4, 2.3), (1.0, 1.5), (1.2, 3.8)):
    panel.WIDTH, panel.HEIGHT = width, height
    for axial in (0.0, 3.0, 6.0):
        for name, sequence in SEQUENCES.items():
            drift, done = panel.cycles(sequence, axial, drifts=(0.0025, 0.005, 0.01, 0.02))
            rows.append(dict(width_m=width, height_m=height, axial_MPa=axial, sequence=name, finished=done,
                             stopped_at_drift_percent="" if done else round(100 * drift, 2)))
target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("Panel_Results.csv")
with target.open("w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, rows[0])
    writer.writeheader()
    writer.writerows(rows)
for name in SEQUENCES:
    print(name, sum(r["finished"] for r in rows if r["sequence"] == name), "of 9")
