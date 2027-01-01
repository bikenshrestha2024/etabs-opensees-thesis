"""[REF docs/source/docs/validation/20261231_REVIEW63/supplement63.py.md]
Cross-check the other PMM surfaces, cover and beam capacity factor against published T3 tables.
"""

import csv
import math
import sys
from pathlib import Path
from compare63 import ROOT, _rows


def _extra(folder):
    jobs = _rows(ROOT / "REVIEW_57/T3_Inputs57.csv")
    columns = _rows(ROOT / "FINAL_SIZES/Column_Strength.csv")
    (hoops,) = (
        r
        for r in _rows(ROOT / "NONLINEAR_STRENGTH/Members.csv")
        if r["member"] == "Beams" and "torsion" in r["compared"]
    )
    strains = _rows(ROOT / "REVIEW_60/Strains60.csv")
    for m in ("M1", "M3"):
        p = folder / (m + "Strains63.csv")
        strains += _rows(p if p.exists() else folder / "Review" / m / p.name)
    assert len(jobs) == len(columns) == 7 and len(strains) == 42
    data = []
    for group, check, kind, note in [
        (
            "Column",
            "Directional P–M–M",
            "Sampled",
            "Interpolated axial and biaxial bending surface for the confined section. The linear sum is reported separately.",
        ),
        (
            "Column",
            "Design P–M–M",
            "Reference",
            "Original design comparator at concurrent sampled actions. The governing column can differ from the axial maximum.",
        ),
        (
            "Beam",
            "Plain cover / 0.006",
            "Sampled",
            "Peak sampled compression divided by the plain concrete marker. Cover and core have different limits.",
        ),
        (
            "Beam",
            "Hoop shear / 0.75",
            "Sensitivity",
            "Expected hoop strength with a 0.75 factor on the four-leg model. The six-leg revision has no matched NLTHA.",
        ),
    ]:
        data.append(dict(group=group, check=check, kind=kind, note=note))
    for i in range(7):
        m = f"M{i}"
        (j,) = (x for x in jobs if x["layout"] == m)
        (c,) = (x for x in columns if x["run"] == j["job"])
        assert float(c["ends"]) == 900
        (cover,) = (
            x
            for x in strains
            if x["layout"] == m and x["region"] == "BEAM" and x["material"] == "plain"
        )
        assert math.isclose(
            float(cover["sampled_max_compression"]) / 0.006,
            float(cover["max_over_limit_strain"]),
            abs_tol=1e-7,
        )
        (shear,) = (float(hoops[k]) for k in hoops if k.startswith(m + " "))
        for r, v in zip(
            data,
            (
                c["both_axes_use"],
                c["design_use"],
                cover["max_over_limit_strain"],
                shear / 0.75,
            ),
        ):
            assert math.isfinite(float(v)) and float(v) >= 0
            r[m] = f"{float(v):.6f}"
    return data


if __name__ == "__main__":
    data = _extra(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
