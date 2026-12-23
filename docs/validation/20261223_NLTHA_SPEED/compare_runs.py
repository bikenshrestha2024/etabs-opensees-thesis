"""Largest difference between two runs of the same case at their common times.

python docs/validation/20261223_NLTHA_SPEED/compare_runs.py RUN_A/Building_Nonlinear_history.csv RUN_B/... [--end 2.6]

Each response is reported as a share of its peak in run A. Storey responses keep the worst storey.
"""
import argparse
import csv
import re

import numpy as np

GROUPS = (("Storey drift", r"_drift_[XY]$"), ("Base shear", r"^base_shear_[XY]_kN$"), ("Floor acceleration", r"_absolute_accel_"),
          ("Storey twist", r"_RZ_rad$"), ("Wall panel strain", r"^wall_panel_strain_"), ("Tracked column force", r"^selected_frame_"))


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    head = rows[0]
    # A run that is still going can end in an incomplete line.
    return head, np.array([[float(v) if v else np.nan for v in r] for r in rows[1:-1] if len(r) == len(head)])


def compare(a, b, end=None):
    (names, first), (other, second) = load(a), load(b)
    times = np.intersect1d(first[:, 0].round(6), second[:, 0].round(6))
    times = times[times <= (end or np.inf)]
    i, j = (np.searchsorted(x[:, 0].round(6), times) for x in (first, second))
    rows = []
    for label, pattern in GROUPS:
        worst = (0., "", 0., 0.)
        for k, name in enumerate(names):
            if re.search(pattern, name) and name in other:
                x, y = first[i, k], second[j, other.index(name)]
                peak = np.abs(x).max()
                if peak > 1e-12:
                    worst = max(worst, (np.abs(x - y).max() / peak, name, peak, np.abs(y).max()))
        rows.append((label, *worst))
    return times[-1], len(times), rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs=2)
    parser.add_argument("--end", type=float)
    args = parser.parse_args()
    last, count, table = compare(*args.runs, args.end)
    print(f"{count} common times to {last:g} s")
    for label, share, name, peak, peak_b in table:
        print(f"{label:22s} {100 * share:8.3f} %   {name}: peak {peak:.5g} and {peak_b:.5g}")
