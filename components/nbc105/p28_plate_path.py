"""P28 four-edge and close-group sensitivity. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from threadpoolctl import threadpool_limits

from components.nbc105 import p28_connectors as c
from components.nbc105 import p28_transfer as tr
from components.nbc105.p28_linear import require, rows, save

# 341 H6.6c and 360 Table J2.5 / J4.2. Matching CJP, one continuous web.
NOMINAL = c.expected(1) / c.h.RY
TRIALS = ("B75P75", "B75P90", "B90P75", "B90P90", "P28")


def perimeter(width, x, z, mask, stud=100.0, edge=40000.0, refine=1):
    """Transfer to a finite perimeter in a prescribed affine shear field (N, mm). [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    require(
        mask.shape == (2, len(z), len(x))
        and mask.dtype == bool
        and mask.any()
        and np.isfinite([edge, stud]).all()
        and min(stud, edge) > 0
        and refine in (1, 2),
        "perimeter inputs",
    )

    def axis(points, length):
        p = np.r_[0.0, points, length]
        require(np.all(np.diff(p) > 0), "grid axes")
        return np.interp(
            np.arange((len(p) - 1) * refine + 1) / refine, np.arange(len(p)), p
        )

    a, b = axis(x, width), axis(z, c.H)
    n = len(a)
    plate = c._sheet(a, b, c.h.ES, 0.3, c.T)
    line = np.zeros((len(b), n))
    # Every perimeter segment contributes half its length to each end.
    line[[0, -1], :] = np.diff(np.r_[0.0, (a[1:] + a[:-1]) / 2, width])
    line[:, [0, -1]] += np.diff(np.r_[0.0, (b[1:] + b[:-1]) / 2, c.H])[:, None]
    require(np.isclose(line.sum(), 2 * (width + c.H)), "perimeter weights")
    weights = line * edge
    weights[refine:-1:refine, refine:-1:refine] += 1000 * stud * mask.sum(axis=0)
    diag = np.repeat(weights.ravel(), 2)
    imposed = np.zeros(len(diag))
    imposed[::2] = np.repeat(b / c.H, n)
    u = spsolve(plate + sparse.diags(diag, format="csc"), diag * imposed)
    transfer = diag * (imposed - u)
    # Work conjugate to unit simple shear measures the plate-average shear cut.
    force = imposed @ (plate @ u)
    ideal = c.h.ES / 2.6 * c.T * width / c.H
    residual = (
        max(
            np.linalg.norm(plate @ u - transfer),
            np.linalg.norm(transfer.reshape(-1, 2).sum(axis=0)),
        )
        / force
    )
    require(
        0 < force <= ideal * (1 + 1.0e-8) and residual < 1.0e-7, "plate equilibrium"
    )
    movement = 1000 * c.expected(width) / force
    slip = np.linalg.norm((imposed - u).reshape(len(b), n, 2), axis=2) * movement
    gap = slip[refine:-1:refine, refine:-1:refine]
    mx = np.where(mask.any(axis=0), gap, -1.0)
    j, i = np.unravel_index(mx.argmax(), mx.shape)
    q = np.where(line > 0, slip * edge / 1000, 0)
    return {
        "stud_kN_mm": stud,
        "edge_kN_mm_m": edge,
        "mesh": refine,
        "upper_kN": c.expected(width),
        "shear_efficiency": force / ideal,
        "top_mm": movement,
        "upper_slip_mm": gap[j, i],
        "upper_stud_use": gap[j, i] * stud / c.V,
        "at_u_mm": x[i],
        "at_z_mm": z[j],
        "upper_edge_kN_mm": q.max(),
        "top_bottom_kN_mm": q[[0, -1]].max(),
        "vertical_kN_mm": q[:, [0, -1]].max(),
        "balance_error": residual,
    }


def weld(fu):
    """Pure shear per mm. Gross and net thickness assumed equal with no holes. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    require(fu >= c.h.FY, "material strength")
    rupture = 0.75 * 0.6 * fu * c.T / 1000
    return {
        "plate_Fu_MPa": fu,
        "nominal_kN_mm": NOMINAL,
        "shear_rupture_kN_mm": rupture,
        "nominal_use": max(1.0, c.h.FY / (0.75 * fu)),
        "required_Fu_MPa": c.h.FY / 0.75,
        "release": "OPEN",
    }


def receiver(edge, fu, t):
    """One receiving plate in pure shear, intact section, matching CJP only. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    require(edge > 0 and t > 0 and fu >= c.h.FY, "receiving section")
    per_mm = 0.6 * min(c.h.FY, 0.75 * fu) / 1000
    need = max(edge, NOMINAL)
    return {
        "Fu_MPa": fu,
        "receiver_mm": t,
        "available_kN_mm": t * per_mm,
        "expected_edge_kN_mm": edge,
        "nominal_edge_kN_mm": edge / c.h.RY,
        "required_nominal_kN_mm": max(NOMINAL, edge / c.h.RY),
        "required_receiver_mm": need / per_mm,
        "expected_receiver_use": need / (t * per_mm),
        "termination_at_web": "YIELD / REVIEW" if edge > c.T * per_mm else "REVIEW",
        "release": "OPEN",
    }


def bow_limit(pull):
    """Smallest single-head bow threshold over all positive sinusoid pitches. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    require(0 <= pull <= c.P, "pull outside limit")
    # T = 2 q sqrt(2) s * sin(atan(pi a/s)). Large pitch governs.
    return pull / (2 * np.pi * np.sqrt(2) * c.expected(1))


def anchors(x, z, mask, pull):
    """Screen centred single-bay load sharing on adjacent studs in each leaf. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    xx, zz = np.meshgrid(x, z)
    count = close = isolated = wide = 0
    min_dist = np.inf
    max_dist = 0.0
    for face in mask:
        p = np.c_[xx[face], zz[face]]
        require(len(p) > 1, "empty leaf")
        nearest = cKDTree(p).query(p, k=2)[0][:, 1]
        count += len(p)
        close += int((nearest < 3 * c.LENGTH).sum())
        min_dist = min(min_dist, nearest.min())
        max_dist = max(max_dist, nearest.max())
        # Elastic strip 4d wide bridging two heads. Reject overlapping strips
        # as a simultaneous mechanism. Only one concentrated bow is tested.
        span_limit = 4 * (4 * c.STEM) * c.T**2 * c.h.FY / 6 / (1000 * pull)
        isolated += int((nearest > span_limit).sum())
        wide += int((nearest > span_limit * 2.5).sum())
    area = np.pi * 16**2 / 4
    # Two orthogonal U bars per head. Illustrative 40d legs and 8d inside
    # diameter only. No developed bar or breakout credit is taken.
    length = 2 * 40 * 16 + np.pi * 4.5 * 16
    return {
        "heads": count,
        "nearest_min_mm": min_dist,
        "nearest_max_mm": max_dist,
        "pitch_4d_flags": int(min_dist < 4 * c.STEM - 1.0e-6),
        "below_3h_count": close,
        "isolated_bow_span_limit_mm": span_limit,
        "insufficient_strip_count": isolated,
        "wide_strip_count": wide,
        "required_strip_mm": 4 * c.STEM * max_dist / span_limit,
        "projected_2D16_area_mm2": 2 * area,
        "needed_per_direction_mm2": np.pi * c.STEM**2 / 4 * c.h.FU / 500,
        "U_outer_mm": 10 * 16,
        "available_beyond_cap_mm": (600 - c.T) / 2 - c.LENGTH,
        "pair_U_net_kN": count * 2 * length * area * 1.0e-9 * (c.STEEL - 24.992618),
        "release": "OPEN",
    }


def interaction(use, pull):
    """Single head and ideal two-head split at the same in-plane demand. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    return {
        "interaction_1mm": c._index(use, pull[0]),
        "interaction_2mm": c._index(use, pull[1]),
        "interaction_2mm_pair": c._index(use, pull[1] / 2),
        "max_pull_kN": c.P * max(0.0, 1 - use ** (5 / 3)) ** (3 / 5),
    }


def projections(records, lookup, mapping, steel):
    """One peak per layout/trial/state/method, validating the supplied extent. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    grouped = {}
    for r in records:
        method = "ESM" if steel else r["method"]
        key = r["layout"], r["trial"], r["state"], method
        group = grouped.setdefault(key, {})
        m = r["member"]
        require(
            m in mapping
            and m not in group
            and (not steel or r["pattern"] == mapping[m]),
            "cut mapping",
        )
        value = float(r["steel_kN" if steel else "V_kN"])
        require(np.isfinite(value), "invalid load")
        item = lookup[mapping[m]]
        ratio = abs(value) / item["upper_kN"]
        group[m] = {
            "layout": key[0],
            "trial": key[1],
            "state": key[2],
            "method": method,
            "member": m,
            "case": r["pair" if steel else "case"],
            "kN": value,
            "stud_use": ratio * item["upper_stud_use"],
            "edge_kN_mm": ratio * item["upper_edge_kN_mm"],
            "slip_mm": ratio * item["upper_slip_mm"],
            "release": "OPEN",
        }
    wanted = {
        (layout, trial, state, method)
        for layout in tr.PINS
        for trial in TRIALS
        if trial in ("B90P90", "B75P75")
        or (not steel and (trial == "P28" or layout in ("M1", "M6")))
        for state in ("ULS", "SLS")
        for method in (
            ["ESM"] if steel else ["ESM", "MRSM"] + ["Gravity"] * (state == "ULS")
        )
    }
    require(wanted == grouped.keys(), "incomplete building actions")
    result = []
    for key, group in sorted(grouped.items()):
        require(group.keys() == mapping.keys(), "incomplete panel actions")
        top = max(group.values(), key=lambda r: r["stud_use"])
        edge = max(group.values(), key=lambda r: r["edge_kN_mm"])
        slip = max(group.values(), key=lambda r: r["slip_mm"])
        result.append(
            dict(
                **top,
                checked=len(group),
                max_edge_member=edge["member"],
                max_edge_kN_mm=edge["edge_kN_mm"],
                max_slip_member=slip["member"],
                max_slip_mm=slip["slip_mm"],
            )
        )
    return result


def edge_ifc(panels, out):
    """Centreline coordination proxies in the same storey coordinates as Studs.ifc. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    from components.ui import r90_revit as rev

    lines = {}
    for p in panels:
        axis = "XY".index(p["axis"])
        start = np.zeros(3, int)
        start[axis] = int(p["u_start_mm"])
        start[1 - axis] = int(p["wall_axis_mm"])
        start[2] = int(p["z_start_mm"])
        for d, length, span, span_len in (
            (axis, int(p["width_mm"]), 2, c.H),
            (2, c.H, axis, int(p["width_mm"])),
        ):
            for offset in (0, span_len):
                a = start.copy()
                a[span] += offset
                b = a.copy()
                b[d] += length
                lines.setdefault((tuple(a), tuple(b)), []).append(p["panel"])
    model = rev.Ifc("P28_Edges")
    result = []
    for i, ((a, b), names) in enumerate(sorted(lines.items()), 1):
        key = f"PATH-{i:04d}"
        level = min(25, a[2] // c.H + 1)
        delta = np.subtract(b, a)
        length = np.linalg.norm(delta)
        origin = np.array(a) / 1000.0
        origin[2] -= (level - 1) * c.H / 1000
        cylinder = model.cylinder("STUD", origin, delta / length, 0.008, length / 1000)
        gid = model.product(
            rev.Part("STUD", key, level, "Coordination axis only", ()), [cylinder]
        )
        result.append(
            {
                "tag": key,
                "global_id": gid,
                "panels": "|".join(names),
                "x1_mm": a[0],
                "y1_mm": a[1],
                "z1_mm": a[2],
                "x2_mm": b[0],
                "y2_mm": b[1],
                "z2_mm": b[2],
                "length_mm": length,
                "release": "OPEN",
            }
        )
    text = model.finish()
    require(
        len({r["global_id"] for r in result}) == len(lines)
        and set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text)),
        "IFC paths",
    )
    (out / "Edge_paths.ifc").write_text(text, encoding="ascii")
    save(out / "Edge_paths.csv", result)
    return result


def build(root, out):
    """Research screens only. No changes to building composition or selected design. [REF docs/source/components/nbc105/p28_plate_path.py.md]"""
    root, out = Path(root).resolve(), Path(out)
    b = tr._saved(root)
    joint = b.parent / "P28_joint"
    receipt = json.loads((joint / "Evidence.json").read_bytes())
    require(
        receipt["pins"] == {k: list(v) for k, v in tr.PINS.items()}
        and all(
            tr.sha256_file(joint / f) == receipt["files"][f]
            for f in ("Plate_cuts.csv", "Net_wall.csv")
        ),
        "unverified joint forces",
    )
    panels = rows(b / "Connectors/Panels.csv")
    geometry = {p: ("XY"[a], w, u, v, z) for p, a, w, u, v, z in c._geometry(root)}
    require(
        len(geometry) == len(panels) == 225
        and geometry
        == {
            r["panel"]: (
                r["axis"],
                int(r["width_mm"]),
                int(r["u_start_mm"]),
                int(r["wall_axis_mm"]),
                int(r["z_start_mm"]),
            )
            for r in panels
        },
        "plate coordinates",
    )
    mapping = {p["panel"][4:]: p["pattern"] for p in panels}
    inventory = tr._inventory(rows(b / "Connectors/Patterns.csv"), panels)
    tension = rows(b / "Connectors/Tension.csv")
    pull = [
        max(float(r["pull_kN"]) for r in tension if float(r["assumed_bow_mm"]) == a)
        for a in (1, 2)
    ]
    elastic = {
        r["pattern"]: float(r["use"]) for r in rows(b / "Connectors/Elastic.csv")
    }
    require(inventory.keys() == elastic.keys() and len(mapping) == 225, "pattern set")
    data = []
    bars = {}
    selected = {}
    checks = []
    with threadpool_limits(limits=1):
        for key, (width, x, z, m) in sorted(inventory.items()):
            bars[key] = dict(pattern=key, width_mm=width, **anchors(x, z, m, pull[1]))
            options = []
            for edge in (40000.0, 70000.0):
                for stud in (100.0, 400.0):
                    item = perimeter(width, x, z, m, stud, edge)
                    row = dict(
                        pattern=key,
                        width_mm=width,
                        **item,
                        **interaction(item["upper_stud_use"], pull),
                        upper_edge_over_nominal=item["upper_edge_kN_mm"] / NOMINAL,
                        release="OPEN",
                    )
                    data.append(row)
                    if edge == 70000.0:
                        options.append(row)
            selected[key] = {
                k: max(v[k] for v in options)
                for k in (
                    "upper_kN",
                    "upper_stud_use",
                    "upper_edge_kN_mm",
                    "upper_slip_mm",
                )
            }
        for width in c.h.WIDTHS:
            subset = [
                r
                for r in data
                if r["width_mm"] == width and r["edge_kN_mm_m"] == 70000.0
            ]
            for criterion in ("upper_stud_use", "upper_edge_kN_mm"):
                old = max(subset, key=lambda v: v[criterion])
                tag = old["pattern"]
                new = perimeter(*inventory[tag], old["stud_kN_mm"], 70000, 2)
                checks.append(
                    dict(
                        pattern=tag,
                        criterion=criterion,
                        coarse=old[criterion],
                        refined=new[criterion],
                        change_pct=100 * (new[criterion] / old[criterion] - 1),
                        **new,
                    )
                )
    paired = projections(rows(joint / "Plate_cuts.csv"), selected, mapping, True)
    actions = projections(rows(joint / "Net_wall.csv"), selected, mapping, False)
    summary = []
    for layout in tr.PINS:
        block = [r for r in actions if r["layout"] == layout]
        upper = max(v["upper_stud_use"] for v in selected.values())
        summary.append(
            dict(
                layout=layout,
                checked=sum(r["checked"] for r in block),
                stud_use=max(r["stud_use"] for r in block),
                edge_kN_mm=max(r["max_edge_kN_mm"] for r in block),
                slip_mm=max(r["max_slip_mm"] for r in block),
                paired_steel_stud_use=max(
                    r["stud_use"] for r in paired if r["layout"] == layout
                ),
                upper_stud_use=upper,
                upper_edge_kN_mm=max(v["upper_edge_kN_mm"] for v in selected.values()),
                **interaction(upper, pull),
                collective_fixture_use=max(elastic.values()),
                extra_studs_kN=sum(float(r["net_kN"]) for r in panels),
                close_group_heads=sum(
                    bars[k]["below_3h_count"] for k in mapping.values()
                ),
                strip_flags=sum(
                    bars[k]["insufficient_strip_count"] for k in mapping.values()
                ),
                wide_strip_flags=sum(
                    bars[k]["wide_strip_count"] for k in mapping.values()
                ),
                rejected_pair_U_net_kN=sum(
                    bars[k]["pair_U_net_kN"] for k in mapping.values()
                ),
                release="OPEN",
            )
        )
    line = max(
        max(v["upper_edge_kN_mm"] for v in selected.values()),
        max(r["refined"] for r in checks if r["criterion"] == "upper_edge_kN_mm"),
    )
    receiver_rows = [
        receiver(line, fu, t) for fu in (450, 460, 480) for t in (28, 30, 32)
    ]
    for r in summary:
        r.update(
            nominal_edge_kN_mm=line / c.h.RY,
            receiver_min_460_mm=receiver(line, 460, 30)["required_receiver_mm"],
            receiver_30_use=receiver(line, 460, 30)["expected_receiver_use"],
            single_bow_limit_mm=bow_limit(r["max_pull_kN"]),
        )
    out.mkdir(parents=True, exist_ok=True)
    save(out / "Receiver.csv", receiver_rows)
    edge_ifc(panels, out)
    for title, records in (
        ("Perimeter", data),
        ("Anchors", list(bars.values())),
        ("Weld", [weld(f) for f in (450, 460, 480)]),
        ("Mesh", checks),
        ("Wall_actions", actions),
        ("Steel_actions", paired),
        ("Summary", summary),
    ):
        save(out / (title + ".csv"), records)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    root = cli.parse_args().root.resolve()
    build(root, tr.reports_root(root / "M0") / tr.TOGETHER / "P28_detail" / "Plate")
