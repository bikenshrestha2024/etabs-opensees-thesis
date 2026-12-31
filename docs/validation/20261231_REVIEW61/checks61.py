"""Envelope full precision member screens and references without deleting beam segments.
[REF docs/source/docs/validation/20261231_REVIEW61/checks61.py.md]
"""

import csv
from collections import Counter, defaultdict
import math
from pathlib import Path
import sys

SOURCE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
CASES = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}


def _rows(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _audit(layout, number):
    group = defaultdict(list)
    base = SOURCE / f"REVIEW_{number}" / layout
    segments = {
        r["beam"]: int(r["segments"])
        for r in _rows(base.with_name(layout + f"Beam{number}.csv"))
    }
    assert len(segments) == 750 and sum(segments.values()) == 3300
    for r in _rows(base.with_name(layout + f"Checks{number}.csv")):
        d, c, u = [float(r[k]) for k in ("demand", "limit", "use")]
        assert (
            all(math.isfinite(x) for x in (d, c, u)) and d >= 0 and c > 0 and d / c == u
        )
        group[r["check"]].append(r)
    pieces = {"beam_core", "beam_shear", "beam_shear_torsion"}
    assert pieces <= group.keys()
    for check, rows in sorted(group.items()):
        (role,) = {r["role"] for r in rows}
        assert role in ("Reference", "Screen")
        repetitions = len(rows) - len({tuple(r.values()) for r in rows})
        if check in pieces:
            assert Counter(r["member"] for r in rows) == segments
        else:
            assert repetitions == 0
        peak = max(rows, key=lambda row: float(row["use"]))
        yield dict(
            layout=layout,
            review=number,
            check=check,
            role=role,
            records=len(rows),
            same_values=repetitions,
            scope="Mapped segments" if check in pieces else "Recorded rows",
            over=sum(float(r["use"]) > 1 for r in rows),
            peak_use=peak["use"],
            storey=peak["storey"],
            member=peak["member"],
            demand=peak["demand"],
            limit=peak["limit"],
            unit=peak["unit"],
            basis="0.9 Fy interaction" if check == "plate_use" else "Original T3",
            peak_status=(
                "Over"
                if float(peak["use"]) > 1
                else "Within" if role == "Screen" else "Reference within"
            ),
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        sys.exit("Enable assertions and give a fresh output CSV path")
    result = [r for case, n in CASES.items() for r in _audit(case, n)]
    assert sum(x["records"] for x in result) == 147716
    assert sum(x["same_values"] for x in result) == 3
    with Path(sys.argv[1]).open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=result[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    print(
        len(result),
        "group maxima. Screen and reference exceedances",
        {
            role: sum(x["over"] for x in result if x["role"] == role)
            for role in ("Screen", "Reference")
        },
    )
