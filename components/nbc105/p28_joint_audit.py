"""Audit the matched direct solutions and recover simultaneous steel and concrete actions.
[REF docs/validation/P28_JOINT.md]
"""

import itertools
import json
from collections import defaultdict
from math import isclose

import numpy as np

from components.nbc105 import p28_recorders as rec
from components.nbc105.p28_interaction import JOINT_TRIALS
from components.nbc105.p28_linear import (
    STATES,
    require,
    rows,
    save,
    schedule,
    sha256_file,
)


def panel_indices(batch, name, panels):
    """Each pier bottom edge is summed separately. Do not combine modal maxima here. [REF docs/source/components/nbc105/p28_joint_audit.py.md]"""
    xyz = {
        r["node"]: tuple(round(1e3 * float(r[k])) for k in ("x_m", "y_m", "z_m"))
        for r in rows(batch.parent / f"{name}_Nodes.csv")
    }
    buckets = defaultdict(list)
    for e in rows(batch.parent / f"{name}_Elements.csv"):
        if e["family"] not in ("SHEAR WALL", "WALL STEEL PLATE"):
            continue
        corners = [xyz[e[f"node_{k}"]] for k in range(1, 5)]
        axis = 0 if len({r[1] for r in corners}) == 1 else 1
        require(len({r[1 - axis] for r in corners}) == 1, "nonplanar pier")
        low = min(r[2] for r in corners)
        if low % 3800:
            continue
        ends = [(idx, r[axis]) for idx, r in enumerate(corners) if r[2] == low]
        require(len(ends) == 2, "invalid bottom edge")
        buckets[axis, corners[0][1 - axis], low, e["family"]].append(
            (ends, int(e["element"]))
        )
    results = []
    for panel in panels:
        axis = int(panel["axis"] == "Y")
        left = int(panel["u_start_mm"])
        width = int(panel["width_mm"])
        for k in ("SHEAR WALL", "WALL STEEL PLATE"):
            edges = buckets[
                axis, int(panel["wall_axis_mm"]), int(panel["z_start_mm"]), k
            ]
            matching = [
                (sorted(i for _, i in edge), [(tag, j * 6 + axis) for j, _ in edge])
                for edge, tag in edges
                if all(left <= i <= left + width for _, i in edge)
            ]
            intervals = sorted(pair for pair, _ in matching)
            require(
                intervals
                and intervals[0][0] == left
                and intervals[-1][1] == left + width
                and all(x[1] == y[0] for x, y in itertools.pairwise(intervals)),
                "incomplete pier strip",
            )
            results.append([p for _, terms in matching for p in terms])
    require(
        len(results) == 450
        and sum(map(len, results)) == len({p for terms in results for p in terms}),
        "duplicate or missing pier edges",
    )
    return results


def recover(folder, indices, panels, transfer, trial, name):
    """Peak lower steel-layer shear and concurrent RC value, by state, over signed ESM cases. [REF docs/source/components/nbc105/p28_joint_audit.py.md]"""
    indices_at = None
    for state, count in (("ULS", 16), ("SLS", 8)):
        paths = sorted(folder.glob(f"ESM_{state}_*_domain.npz"))
        require(len(paths) == count, "missing ESM capture")
        values = []
        for path in paths:
            with np.load(path, allow_pickle=False) as recs:
                tags, sizes = recs["tags"], recs["sizes"]
                if indices_at is None:
                    first_tags, first_sizes = tags, sizes
                    starts = dict(zip(tags, np.cumsum(sizes) - sizes, strict=True))
                    require(len(starts) == len(tags), "duplicate recorder tags")
                    groups = np.cumsum([0] + [len(items) for items in indices[:-1]])
                    width = dict(zip(tags, sizes, strict=True))
                    require(
                        all(
                            0 <= off < width[tag]
                            for items in indices
                            for tag, off in items
                        ),
                        "invalid force component",
                    )
                    indices_at = np.array(
                        [starts[tag] + off for items in indices for tag, off in items]
                    )
                require(
                    np.array_equal(first_tags, tags)
                    and np.array_equal(first_sizes, sizes),
                    "inconsistent recorder order",
                )
                val = np.add.reduceat(recs["global_end_forces"][indices_at], groups)
                require(np.isfinite(val).all(), "invalid cut shear")
                values.append(val.reshape(-1, 2))
        values = np.array(values)
        scenario = "Edge40" if trial.endswith("P90") else "Edge12"
        for idx, panel in enumerate(panels):
            key = panel["pattern"]
            coupon = transfer[key, scenario]
            j = int(np.argmax(abs(values[:, idx, 1])))
            concrete, steel = values[j, idx]
            scale = abs(steel) / float(coupon["upper_kN"])
            yield {
                "layout": name,
                "trial": trial,
                "state": state,
                "member": panel["panel"].removeprefix("P28-"),
                "scenario": scenario,
                "pattern": key,
                "pair": paths[j].stem.removesuffix("_domain"),
                "RC_kN": concrete,
                "steel_kN": steel,
                "sum_kN": steel + concrete,
                "stud_projection": scale * float(coupon["upper_stud_use"]),
                "edge_kN_mm": scale * float(coupon["peak_edge_resultant_kN_mm"]),
                "slip_mm": scale * float(coupon["upper_peak_slip_mm"]),
                "release": "OPEN",
            }


def review_direct(batch, trial, name, source, out):
    """Check one direct solution against its receipt and collect drift, plate and wall forces. [REF docs/source/components/nbc105/p28_joint_audit.py.md]"""
    folder = batch / "joint" / trial / name
    receipt = json.loads((folder / "Study.json").read_bytes())
    report = json.loads((folder / "complete.json").read_bytes())
    case, _, identity = schedule(batch.parents[2], name)
    baseline = json.loads((batch / name / "complete.json").read_bytes())
    pars = receipt["trial"]
    require(
        tuple(pars[k] for k in ("brace_E", "plate_E", "b_mm", "t_mm"))
        == JOINT_TRIALS[trial]
        and pars["trial"] == trial
        and pars["legs"] == identity["steel"]
        and pars["plate_tags"] == 3400
        and receipt["builds"] == 8
        and receipt["model"] == report["model_sha256"] == case.model_sha256
        and receipt["config"] == case.config_sha256
        and receipt["solver_source"] == rec.SCRIPTS[name]
        and report["layout"] == name
        and report["stage"] == "all"
        and report["inputs"] == baseline["inputs"]
        and report["solver"] == baseline["solver"]
        and abs(report["gravity_kN"] - baseline["gravity_kN"]) < 0.05,
        "mismatched sensitivity",
    )
    require(
        set(receipt["files"])
        == {p.name for p in folder.iterdir() if p.name != "Study.json"}
        and all(
            sha256_file(folder / k) == digest for k, digest in receipt["files"].items()
        ),
        "altered replay",
    )
    nodes, tags = rec._ids(batch, name)
    widths, _ = rec._family_widths(batch, name, nodes, tags)
    rec._modal(folder, tags, widths)
    panels = rows(source / "Connectors" / "Panels.csv")
    transfer = {
        (r["pattern"], r["scenario"]): r for r in rows(out / "Transfer/Transfer.csv")
    }
    indices = panel_indices(batch, name, panels)
    data = list(recover(folder, indices, panels, transfer, trial, name))
    response = []
    for mode in STATES:
        state = mode.lower()
        direct = report[state]
        signed = rows(folder / (state + "_static.csv"))
        initial = [r for r in signed if r["case"].startswith("IS_INITIAL")]
        require(
            len(signed) == (600 if mode == "ULS" else 200)
            and len(initial) == (200 if mode == "ULS" else 0),
            "static cases",
        )
        if initial:
            require(
                all(
                    (float(r["D"]), float(r["L"]), abs(float(r["E"])))
                    == (1.2, 0.5, 1.5)
                    for r in initial
                ),
                "initial loads",
            )
        require(
            set(direct["mrsm"])
            == {a + "_" + e for a in ("X", "Y") for e in ("E0", "Eplus", "Eminus")},
            "spectrum directions",
        )
        for key, m in direct["mrsm"].items():
            axis = key[0]
            ref = direct["reference"][axis]
            scaled = m["scaled_kN"]
            require(
                abs(max(m["raw_kN"], ref["esm_kN"]) - scaled) < 0.005
                and isclose(m["scale"] * m["raw_kN"], scaled, abs_tol=0.005)
                and m["mass_pct"] >= 90
                and np.isfinite(m["drift"]),
                "spectrum mismatch",
            )
            ratio = [
                float(r["ratio"]) for r in initial if r["axis"] == axis and r["ratio"]
            ]
            response.append(
                {
                    "layout": name,
                    "trial": trial,
                    "state": mode,
                    "direction": key,
                    "gravity_kN": report["gravity_kN"],
                    "seismic_kN": sum(report["inputs"]["weights"]),
                    "period_s": ref["period_s"],
                    "esm_kN": ref["esm_kN"],
                    "raw_kN": m["raw_kN"],
                    "scaled_kN": scaled,
                    "scale": m["scale"],
                    "mass_pct": m["mass_pct"],
                    "ESM_axis_peak_pct": 100 * direct["peak"]["ESM_" + axis],
                    "MRSM_pct": 100 * m["drift"],
                    "initial_axis_ratio": max(ratio) if ratio else "",
                    "limit_pct": 100 * direct["limit"],
                    "state_drift_ok": direct["esm_drift_ok"]
                    and direct["mrsm_drift_ok"],
                }
            )
    require(len(response) == 12 and len(data) == 450, "sensitivity scope")
    path = folder.parent.parent / "audit" / trial / name
    save(path / "Response.csv", response)
    save(path / "Plate_cuts.csv", data)
    save(
        path / "Captures.csv",
        [
            {
                "layout": name,
                "trial": trial,
                "nodes": len(nodes),
                "elements": len(tags),
                "static": 36,
                "modal": 12,
                "source": receipt["solver_source"],
                "receipt": sha256_file(folder / "Study.json"),
                "design": identity["design"],
                "model": identity["model"],
                "config": identity["config"],
            }
        ],
    )
    return path
