"""Check a second common coefficient without changing the reference screens.

[REF layout_sizing.py.md]
"""

import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from .layout_screen import (
    CD,
    DEFAULT_RECORDS,
    LINKS,
    ROOT,
    SCALES,
    basis,
    case_id,
    csv_table,
    identity,
    read,
    require,
    sha,
    solve,
)
from .suite_inputs import load_suite

ALTERNATE = 5000.0
FORCE_LIMIT = 3000.0
STROKE_LIMIT = 125.0
ALLOWANCE = 10.0


def envelope(rows, nominal):
    """Bound rated force using the fastest piston from any tolerance run."""
    require({float(r["scale"]) for r in rows} == set(SCALES), "Missing tolerance trial")
    actual = max(rows, key=lambda r: float(r["force_kN"]))
    speed = max(rows, key=lambda r: float(r["speed_m_s"]))
    travel = max(rows, key=lambda r: float(r["piston_mm"]))
    bound = 1.15 * nominal * float(speed["speed_m_s"]) ** 0.4
    demand = max(float(actual["force_kN"]), bound)
    stroke = float(travel["piston_mm"]) + ALLOWANCE
    governing = actual if float(actual["force_kN"]) >= bound else speed

    def label(row):
        return f"{row['event']} {row['assignment']} / {row['tag']} / {row['scale']}"

    require(
        all(np.isfinite(x) and x >= 0 for x in (bound, demand, stroke)),
        "Invalid limits",
    )
    return {
        "Cd": nominal,
        "actual_kN": float(actual["force_kN"]),
        "actual_case": label(actual),
        "screen_kN": demand,
        "force_case": label(governing),
        "stroke_mm": stroke,
        "stroke_case": label(travel),
        "within": demand <= FORCE_LIMIT and stroke <= STROKE_LIMIT,
    }


def files(root, layout, m):
    dest = root / "Sensitivity" / case_id(layout, m)
    stamp = dict(
        identity(root, layout, m), sizing=sha(Path(__file__)), coefficient=ALTERNATE
    )
    return dest, stamp


def checked(dest, stamp):
    r = read(dest / "Check.json")
    require(
        r["identity"] == stamp and sha(dest / "Devices.csv") == r["sha256"],
        "Mismatched alternate study",
    )
    return r["values"]


def evaluate(root, layout, m, modes, links):
    dest, stamp = files(root, layout, m)
    if dest.exists():
        return checked(dest, stamp)
    n = min(len(m.x_m_s2), len(m.y_m_s2))
    ag = np.column_stack((m.x_m_s2[:n], m.y_m_s2[:n]))
    values = []
    rows = []
    for scale in SCALES:
        coeff = np.full(len(links), ALTERNATE * scale)
        rough, tmp = solve(modes, ag, m.dt_s, coeff, 0.0025)
        del tmp
        fine, answer = solve(modes, ag, m.dt_s, coeff, 0.00125)
        delta = float(np.max(abs(rough - fine) / np.maximum(fine, 1e-12)))
        require(delta <= 0.005, "Alternate needs refinement")
        _, u, d, b, _, f, p, v, e, *_ = answer
        for i, link in enumerate(links):
            rows.append(
                {
                    "tag": link["tag"],
                    "axis": link["axis"],
                    "bay": link["bay"],
                    "storey": link["storey"],
                    "Cd": coeff[i],
                    "scale": scale,
                    "force_kN": f[i],
                    "piston_mm": p[i] * 1000,
                    "speed_m_s": v[i],
                    "work_kJ": e[i],
                }
            )
        values.append(
            {
                "scale": scale,
                "refinement_pct": delta * 100,
                "roof_X_mm": abs(u[:, -1, 0]).max(),
                "roof_Y_mm": abs(u[:, -1, 1]).max(),
                "drift_X_pct": abs(d[:, :, 0]).max(),
                "drift_Y_pct": abs(d[:, :, 1]).max(),
                "base_X_kN": abs(b[:, 0]).max(),
                "base_Y_kN": abs(b[:, 1]).max(),
                "device_kJ": e.sum(),
                "max_force_kN": f.max(),
                "max_stroke_mm": p.max() * 1000,
            }
        )
    dest.parent.mkdir(exist_ok=True, parents=True)
    tmp = Path(tempfile.mkdtemp(dir=dest.parent, prefix="pending_"))
    csv_table(tmp / "Devices.csv", rows)
    (tmp / "Check.json").write_text(
        json.dumps(
            {"identity": stamp, "values": values, "sha256": sha(tmp / "Devices.csv")},
            allow_nan=False,
            indent=2,
        )
    )
    os.rename(tmp, dest)
    print(dest.name, flush=True)
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS)
    parser.add_argument("--layouts", nargs="+", choices=LINKS, default=list(LINKS))
    args = parser.parse_args()
    suite = load_suite(args.records)
    require(0 < ALTERNATE < CD, "Expected a smaller coefficient")
    for layout in dict.fromkeys(args.layouts):
        modal, links = basis(args.root, layout)
        for m in sorted(suite.values(), key=lambda p: p.event != "Kobe"):
            evaluate(args.root, layout, m, modal, links)


if __name__ == "__main__":
    main()
