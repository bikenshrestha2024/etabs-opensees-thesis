"""[REF docs/source/docs/validation/20261231_REVIEW63/project63.py.md]
Select the original seven jobs from the expanding Trial 3 results table."""

import csv
from pathlib import Path
import math
import sys
from compare63 import ROOT, _rows


def _project():
    jobs = {x["layout"]: x["job"] for x in _rows(ROOT / "REVIEW_57/T3_Inputs57.csv")}
    all_rows = _rows(
        Path("docs/validation/20261231_FINAL_RUNS/QuickResults/Sizes/Checks.csv")
    )
    rows = []
    for i, n in enumerate((22, 24, 24, 24, 26, 24, 26)):
        m = f"M{i}"
        selected = [r for r in all_rows if r["run"] == jobs[m]]
        assert len(selected) == len({r["check"] for r in selected}) == n
        for r in selected:
            assert r["part"] == "1" and r["layout"] == m and r["direction"] == "XY"
            assert 0 <= float(r["use"]) and math.isfinite(float(r["use"]))
        rows.extend(selected)
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data = _project()
    with Path(sys.argv[1]).open("x", encoding="utf8", newline="") as file:
        writer = csv.DictWriter(file, list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
