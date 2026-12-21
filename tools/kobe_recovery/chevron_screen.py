"""Compare V layouts on actual beam work points. [REF chevron_screen.py.md]"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import diagonal_screen as ds
from .apex_projection import axes
from .diagonal_screen import require, s
from .diagonal_select import envelope

ROOT = ds.ROOT / "Apex"


def apex(forces, pairs, nodes, inverted):
    """Concurrent damper forces acting on the shared beam node, global XYZ."""
    ends = defaultdict(list)
    for j, (i, k) in enumerate(pairs):
        tip, other = (k, i) if inverted else (i, k)
        d = np.subtract(nodes[str(other)], nodes[str(tip)])
        require(np.isclose(np.linalg.norm(d), np.hypot(3.0, 3.8)), "Wrong leg")
        ends[tip].append((j, d / np.linalg.norm(d)))
    peak = (0.0, 0, 0, 0.0, 0.0)
    for tip, legs in ends.items():
        (a, p), (b, q) = legs
        demand = forces[:, a, None] * p + forces[:, b, None] * q
        ix = np.argmax(abs(demand[:, 2]))
        v = demand[ix]
        peak = max(
            peak,
            (abs(float(v[2])), tip, int(ix), float(v[2]), float(np.linalg.norm(v[:2]))),
        )
    return peak


def compare(layout, name, root=ROOT, nominal=5471):
    basis = root / "Bases" / layout
    modes, links = s.basis(root, layout)
    meta = s.read(basis / "Basis.json")
    model = basis / "model/OpenSees_Complete_Model_Data_V118.json"
    path = basis / "Midpoints.json"
    reference, baseline = s.basis(s.ROOT, layout)
    require(
        meta["artifacts"][path.name] == s.sha(path)
        and s.sha(model) == meta["model"]
        and links == baseline
        and np.allclose(reference["periods"], modes["periods"], rtol=1e-5)
        and np.isfinite(modes[name]).all()
        and modes[name].shape == modes["axial"].shape,
        "Changed modal reference",
    )
    mesh = s.read(model)
    geometry = axes(mesh, links)
    require(geometry == s.read(path), "Changed beam midpoint")
    modes["axial"] = modes[name]
    suite = s.load_suite(s.DEFAULT_RECORDS)
    folder = root / layout / (name if nominal == 5471 else f"{name}_{nominal}")
    folder.mkdir(parents=True)
    results = []
    for cd in (float(nominal), nominal * 0.85, nominal * 1.15):
        rows = []
        for m in suite.values():
            row, r, b = ds.run(modes, list(range(len(links))), m, cd, refine=True)
            _peak, tip, index, value, horizontal = apex(
                r[0][:, 192:], geometry[name], mesh["nodes"], name == "Inverted"
            )
            row.update(
                apex=tip, t_s=index * m.dt_s, Fz_kN=value, concurrent_H_kN=horizontal
            )
            rows.append(row)
            if cd == nominal and m.event == "Kobe":
                f = folder / m.orientation
                f.mkdir()
                s.csv_table(f / "Storeys.csv", s.export(f, m, b, r))
        s.csv_table(folder / f"Cases_{cd:g}.csv", rows)
        controlling = max(rows, key=lambda r: abs(r["Fz_kN"]))
        results.append(
            dict(
                cd=cd,
                refinement=max(r["refinement"] for r in rows),
                **envelope(rows),
                apex=controlling,
            )
        )
        print(layout, name, cd, results[-1]["drift"], flush=True)
    out = {
        "layout": layout,
        "direction": name,
        "results": results,
        "source": s.sha(basis / "Basis.json"),
        "driver": s.sha(Path(__file__)),
        "inputs": [s.identity(root, layout, m) for m in suite.values()],
    }
    (folder / "Report.json").write_text(json.dumps(out, allow_nan=False, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("layout", choices=s.LINKS)
    p.add_argument("name", choices=("V", "Inverted"))
    p.add_argument(
        "--nominal",
        type=int,
        choices=(4800, 5000, 5200, 5471, 5800, 6000, 6200, 6400, 6600),
        default=5471,
    )
    args = p.parse_args()
    compare(args.layout, args.name, nominal=args.nominal)
