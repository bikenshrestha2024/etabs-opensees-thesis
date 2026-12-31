"""Arithmetic only, from repo root: python -B grades61.py <fresh directory>.

[REF docs/source/docs/validation/20261231_REVIEW61/grades61.py.md]
M45 and M50 are cube grades. The project assumes fco = 0.8 fck and eps_co = 0.002.
M50 and the six-leg amendment are parameter comparisons, not computed responses.
"""

from collections import Counter
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys

for key in (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
sys.path.insert(0, str(Path.cwd()))
from components.nonlinear_time_history.designed_reinforcement import (
    confined_concrete,
    wall_end_core,
)

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
TABLES = Path("docs/validation/20261230_FINAL_SIZES/Tables")
PINS = {
    "FrameCores60.csv": "86ecccc5c3857c830c2c363a9abffdd5c2eb0f79859bd6ac1b887aa32f268233",
    "WallZones60.csv": "66bf52b4d72e280b8554c9ec0716842cdcc6d0b0e7f0bae98f9d34e847412324",
    "Wide_Beams.csv": "4c3ed6c3bfeba4f00750c70fb9d3e31a31580fd73111a81ea57f7dade434bce1",
    "Sections.csv": "840dbe733dbd3a149059fba40ab19fc0684bd2f9eb4e79330cbac615184565fb",
    "Map.csv": "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
}


def _rows(path):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINS[path.name], path
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def _key(row, actual):
    fields = (
        "width_mm",
        "depth_mm",
        "cover_mm",
        "hoop_mm" if actual else "link_mm",
        "pitch_mm",
        "restrained_bar_mm" if actual else "tie_bar_mm",
    )
    return (*[float(row[f]) for f in fields], int(row["legs_y"]), int(row["legs_z"]))


def _change(frame):
    """Prove equivalence of the confinement inputs after undoing just the S13 change."""
    receivers = {
        r["beam"]
        for r in _rows(BASE / "FINAL_SIZES/Wide_Beams.csv")
        if r["storey"] == "13" and r["braces_in"] != "none"
    }
    assert len(receivers) == 28
    sections = {r["id"]: r for r in _rows(TABLES / "Sections.csv")}
    old, before, after, revised = Counter(), Counter(), Counter(), Counter()
    for loc in _rows(TABLES / "Map.csv"):
        if loc["kind"] != "BEAM":
            continue
        row = sections[loc["matched_id"]]
        assert float(row["fck_MPa"]) == 45 and float(row["fy_MPa"]) == 550
        key, pieces = _key(row, False), len(json.loads(loc["indices"]))
        revised[key] += pieces
        if loc["member"] in receivers:
            assert key[:5] == (950, 1150, 25, 16, 100) and key[6] == 6
            after[key] += pieces
            key = (*key[:6], 4, key[7])
            before[key] += pieces
        old[key] += pieces
    expected = Counter()
    for row in frame:
        if row["family"] == "BEAM":
            expected[_key(row, True)] += int(row["elements"])
    assert old == expected and sum(old.values()) == 3300 and sum(before.values()) == 124
    return before, after, revised


def _verify(props, row):
    for key, prop in (("fcc_MPa", "fcc"), ("eps_cc", "ecc"), ("eps_cu", "ecu")):
        assert math.isclose(float(row[key]), props[prop], rel_tol=2e-10, abs_tol=1e-12)
    assert float(row["plain_MPa"]) == 36


def _main(target):
    frame = _rows(BASE / "REVIEW_60/FrameCores60.csv")
    walls = _rows(BASE / "REVIEW_60/WallZones60.csv")
    assert len(frame) == 172 and len(walls) == 6
    before, after, revised = _change(frame)
    out = []
    for grade in (45, 50):
        assert grade <= 50
        plain = grade * 0.8
        args = plain, 0.002, 550.0, 0.6

        def add(family, scope, records, pieces, update=False):
            fcc, peak, limit = ([p[k] for p in records] for k in ("fcc", "ecc", "ecu"))
            gap = [u - p for p, u in zip(peak, limit, strict=True)]
            assert min(gap) > 0 and min(peak) > 0 and min(fcc) > plain
            if family != "Wall ends":
                assert all(
                    2 * plain / 0.002 > f / p for f, p in zip(fcc, peak, strict=True)
                )
            out.append(
                dict(
                    cube_MPa=grade,
                    cube_limit_MPa=50,
                    cylinder_factor=0.8,
                    plain_MPa=plain,
                    eps_co=0.002,
                    hoop_fy_MPa=550,
                    ecu_factor=0.6,
                    family=family,
                    scope=scope,
                    evidence=(
                        "Review 60 reproduced"
                        if grade == 45 and not update
                        else "Parameters only"
                    ),
                    pieces_or_piers=pieces,
                    min_fcc_MPa=min(fcc),
                    max_fcc_MPa=max(fcc),
                    min_eps_cc=min(peak),
                    max_eps_cc=max(peak),
                    min_eps_cu=min(limit),
                    max_eps_cu=max(limit),
                    min_paired_gap=min(gap),
                    cutoff_at_or_before_peak=0,
                )
            )

        for family in ("BEAM", "COLUMN"):
            chosen = [r for r in frame if r["family"] == family]
            props = [confined_concrete(*_key(r, True), *args) for r in chosen]
            if grade == 45:
                for r, p in zip(chosen, props, strict=True):
                    _verify(p, r)
            add(
                family.title(),
                "All reviewed sections",
                props,
                sum(int(r["elements"]) for r in chosen),
            )
        for scope, sections in (
            ("S13 receivers, four legs", before),
            ("S13 receivers, six legs", after),
            ("All beams with six legs only at 28 S13 receivers", revised),
        ):
            add(
                "Beam",
                scope,
                [confined_concrete(*k, *args) for k in sections],
                sum(sections.values()),
                sections is not before,
            )
        ends = []
        for r in walls:
            width = float(r["plate_mm"]) + float(r["net_RC_mm"])
            assert width == 600 and float(r["cover_mm"]) == 40
            wall = dict(thickness_mm=width, end_zone_mm=float(r["end_length_mm"]))
            hoops = dict(
                hoop_mm=float(r["hoop_mm"]),
                spacing_mm=float(r["pitch_mm"]),
                link_mm=float(r["link_grid_mm"]),
            )
            core = wall_end_core(wall, float(r["bar_mm"]), hoops, *args)
            if grade == 45:
                _verify(core, r)
            ends.append(core)
            add(
                "Wall ends",
                f"S{r['storeys']}, {float(r['length_mm']):g} mm pier",
                [core],
                int(r["piers"]),
            )
        add(
            "Wall ends",
            "All six pier families",
            ends,
            sum(int(r["piers"]) for r in walls),
        )
    target.mkdir(parents=True, exist_ok=True)
    with (target / "GradeEnvelope61.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep verification assertions enabled.")
    _main(Path(sys.argv[1]))
