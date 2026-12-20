"""Recheck the prior Export 5 floor screen from paired nodal results.

[REF tools/kobe_recovery/tower_diaphragm_review.py.md]
Run as python -m tools.kobe_recovery.tower_diaphragm_review <study directory>.
"""

import argparse
import csv
import json
import math
import re
from itertools import product
from pathlib import Path

from components.nbc105.clause_02_general_principles import rigid_diaphragm_check

SLABS = ("ShellDKGQ", "ShellMITC4")
CASES = tuple(axis + str(offset) for axis in "XY" for offset in (0, 1, -1))


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def matched_load(rigid, semi, tags):
    """Compare signed displacements at the same physical positions and load."""
    force = rigid["total_kN"]
    require(
        finite(force) and force > 0 and force == semi["total_kN"],
        "Changed lateral load",
    )
    for r in (rigid, semi):
        require(set(r["u"]) == set(tags), "Different joint inventory")
        for key, bound in (("ferr_kN", 1e-3), ("merr_kNm", 1e-2)):
            require(finite(r[key]) and 0 <= r[key] < bound, "Unbalanced lateral case")
    u, v = ([d["u"][tag] for tag in tags] for d in (rigid, semi))
    require(
        all(
            finite(x) and finite(y) and abs(x) > 1e-9 and x * y > 0
            for x, y in zip(u, v, strict=True)
        ),
        "Ambiguous sign or near-zero baseline",
    )
    result = rigid_diaphragm_check(v, u)
    peak = max(result["points"], key=lambda p: p["excess_over_rigid"])
    return {
        "node": tags[peak["point"]],
        "nodes_checked": len(tags),
        "nodes_over_10pct": len(result["flagged_points"]),
        "excess_percent": 100 * peak["excess_over_rigid"],
        "total_load_kN": force,
    }


def review(study):
    """All 28 archived solutions, with six load patterns per rigid and flexible pair."""
    root = study / "Diaphragm_Tower"
    rows = {}
    models = {}
    for layout, slab in product(("M" + str(n) for n in range(7)), SLABS):
        a, b = (
            json.loads((root / f"{layout}_{slab}_{mode}.json").read_bytes())
            for mode in ("Rigid", "Semi")
        )
        header = {k: v for k, v in a.items() if k not in ("rigid", "cases")}
        require(
            a["rigid"] is True
            and b["rigid"] is False
            and header == {k: v for k, v in b.items() if k not in ("rigid", "cases")},
            "Different model or roles",
        )
        require(
            a["layout"] == layout
            and a["slab"] == slab
            and a["status"] == "FIRST_ORDER_DIAGNOSTIC_ONLY"
            and a["support_count"] == 32
            and a["walls"] == 3800
            and a["slabs"] == 7000
            and a["excluded_maxwell_hosts"]
            == {"M2": 20, "M4": 20, "M6": 40}.get(layout, 0),
            "Different study",
        )
        for key in ("model_sha256", "profile_sha256"):
            require(
                re.fullmatch("[0-9a-f]{64}", a[key])
                and models.setdefault((layout, key), a[key]) == a[key],
                "Changed study identity",
            )
        require(
            set(a["cases"]) == set(b["cases"]) == set(CASES),
            "Incomplete loading matrix",
        )
        tags = sorted(a["cases"]["X0"]["u"], key=int)
        require(
            len(tags) == 9425 and len(set(map(int, tags))) == 9425,
            "Unexpected prior mesh",
        )
        for case in CASES:
            key = (layout, slab, case[0], int(case[1:]) * 5)
            rows[key] = matched_load(a["cases"][case], b["cases"][case], tags)
    with (study / "Tower_Diaphragm_Cases.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        checked = set()
        for row in csv.DictReader(stream):
            key = (row["layout"], row["slab"], row["axis"], int(row["offset_pct"]))
            require(key in rows and key not in checked, "Unexpected or repeated result")
            checked.add(key)
            for field, value in rows[key].items():
                require(
                    math.isclose(float(row[field]), value, rel_tol=1e-11, abs_tol=1e-10)
                    if isinstance(value, float)
                    else str(value) == row[field],
                    f"Changed {key} {field}",
                )
        require(checked == set(rows), "Missing comparison")
    return rows


def peak_table(rows):
    for n in range(7):
        layout = "M" + str(n)
        yield [layout] + [
            max(rows[layout, slab, axis, o]["excess_percent"] for o in (0, 5, -5))
            for slab in SLABS
            for axis in "XY"
        ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    for layout, *values in peak_table(review(parser.parse_args().study)):
        print(layout, *(f"{v:.3f}" for v in values))
