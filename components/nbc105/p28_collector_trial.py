"""P28 alternative key screens. [REF docs/source/components/nbc105/p28_collector_trial.py.md]"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from components.nbc105 import p28_connectors as c
from components.nbc105 import p28_plate_path as prior
from components.nbc105 import p28_transfer as tr
from components.nbc105.p28_linear import require, rows, save
from components.nbc105.rc_section_design import (
    diagonal_groups,
    diagonal_steel_mm2,
    link_area,
)
from components.nbc105.reinforcement_design import diagonal_anchorage_mm
from components.ui.p28_anchorage import envelopes, geometry, roof_trial, schedule


def _options(row, db, count):
    width = 286 - row["wall_bar_face_mm"] - 25 - max(25, db)
    if row["z_m"] <= 93 and (db, count) == (36.0, 14) and width >= 132:
        # 2 by 7 D36, D12 closed hoops around rows 1-3, 3-5 and 5-7.
        # Same width, pitch, projection, area and leg tests as diagonal_groups.
        # Outer sets can share a plane. Separate the middle set by 18 mm.
        leg, spacing, w, h = 204, 36, 132, 492
        ash = link_area(spacing, leg, (w + 80) * (h + 80), w * h, row["fck_MPa"], 500)
        angle = np.radians(23.75)
        require(
            ash <= np.pi * 12**2 / 4
            and 2000 * np.tan(angle) + h / np.cos(angle) <= 1420,
            "D36 hoop screen",
        )
        yield angle, 2, 7, w, h, ash, spacing, leg, 3, 12.0
    for item in diagonal_groups(
        db,
        count,
        width_limit=width,
        depth=1500,
        span=2000,
        fck=row["fck_MPa"],
        fy=500,
        steepest=13.75 if row["z_m"] > 93 else 33.0,
    ):
        yield (*item, 16.0)


def alternatives(row):
    """Index against independent peak force magnitudes, with full hoops and 1.5 Ld. [REF docs/source/components/nbc105/p28_collector_trial.py.md]"""
    seed = roof_trial(row) if row["z_m"] > 93 else row
    v = max(abs(row["design_shear_kN"]), 2 * abs(row["M_kNm"]) / row["span_m"])
    axial = abs(row["N_kN"])
    choices = []
    for db in (16.0, 20.0, 25.0, 32.0, 36.0, 40.0):
        for count in range(4, 37):
            for angle, across, _, w, h, ash, spacing, _, sets, hoop in _options(
                row, db, count
            ):
                area = count * np.pi * db**2 / 4
                demand = float(
                    diagonal_steel_mm2(v, axial, fy=500, angle_deg=np.degrees(angle))
                )
                if demand > area:
                    continue
                anchor = diagonal_anchorage_mm(45, db)
                trial = row | {
                    "diagonal_angle_deg": np.degrees(angle),
                    "diagonal_bars": [count, db],
                    "diagonal_columns": across,
                    "diagonal_cage_mm": [w, h],
                    "diagonal_hoops_mm": [hoop, spacing, sets],
                    "anchorage_mm": anchor,
                    "use": demand / area,
                }
                groups = list(envelopes(trial))
                metrics = geometry(groups[0])[0]
                ends = metrics["return_gap_mm"] - h / 2 * np.sin(angle)
                half_z = abs(
                    groups[0]["b"][2] - groups[0]["a"][2]
                ) / 2 + h / 2 * np.cos(angle)
                if (
                    metrics["geometry_flags"]
                    or metrics["outer_gap_under_25"]
                    or ends < 25
                    or half_z > 1875
                ):
                    continue
                changed = int(
                    any(
                        trial[k] != seed[k]
                        for k in (
                            "diagonal_bars",
                            "diagonal_cage_mm",
                            "diagonal_columns",
                            "diagonal_hoops_mm",
                        )
                    )
                    or abs(trial["diagonal_angle_deg"] - seed["diagonal_angle_deg"])
                    > 1e-5
                )
                choices.append(
                    (
                        (changed, area, count, -angle),
                        groups,
                        {
                            "changed_from_roof_trial": changed,
                            "design_shear_proxy_kN": v,
                            "compression_proxy_kN": axial,
                            "return_clear_mm": ends,
                            "half_z_mm": half_z,
                            "required_mm2": demand,
                            "provided_mm2": area,
                            "ash_mm2": ash,
                        },
                    )
                )
    require(bool(choices), f"no candidate for {row['beam']}")
    return min(choices, key=lambda i: i[0])


@dataclass(frozen=True)
class Key:
    """Square cap over crossed solid blades welded to P28. Dimensions in mm. [REF docs/source/components/nbc105/p28_collector_trial.py.md]"""

    side: int
    blade: int
    height: int
    cap: int
    pitch: int

    def __post_init__(self):
        require(
            0 < self.blade < self.side <= self.pitch - 50
            and self.cap > 0
            and self.height > 0
            and self.height + self.cap + 14 + 40 < 300,
            "invalid key",
        )

    @property
    def steel_mm2(self):
        return (2 * self.side - self.blade) * self.blade

    @property
    def net_kN(self):
        # As in p28_connectors, subtract only displaced concrete, no weld allowance.
        return (
            (self.steel_mm2 * self.height + self.side**2 * self.cap)
            * 1e-9
            * (c.STEEL - 24.992618)
        )

    def response(self, shear, fc, bow=2):
        """Diagnostic pressure and elastic steel indices. Never design resistances."""
        require(
            np.isfinite([shear, fc, bow]).all() and shear >= 0 and fc > 0 and bow >= 0,
            "key demand",
        )
        a, t, h = self.side, self.blade, self.height
        # ACI 318-25 Tables 21.2.1 and 22.8.3.2. No bearing enhancement.
        # D2.7 seismic reduction. Use 17.11.2.1.1 depth by analogy only.
        pressure = 0.65 * 0.75 * 0.85 * fc
        bearing = pressure * (a - t) * min(h, 2 * t) / 1000
        cap_area = a * a - self.steel_mm2
        cap_bearing = pressure * cap_area / 1000
        # H6.6d local bow sensitivity. Eccentric shear at h, assumed arm a/2.
        # Superpose adverse tension. No credit for favorable clamping or adhesion.
        pull = 2 * c.expected(1) * np.sqrt(2) * np.pi * bow + 2 * shear * h / a
        z = (t * a**3 + (a - t) * t**3) / (6 * a)
        sigma = 1000 * (pull / self.steel_mm2 + shear * h * np.sqrt(2) / z)
        tau = 1000 * shear / (a * t)
        root = np.hypot(sigma, np.sqrt(3) * tau) / (0.9 * c.h.FY)
        cap_moment = 1000 * pull / cap_area * ((a - t) / 2) ** 2 / 2
        return {
            "shear_kN": shear,
            "bow_mm": bow,
            "pull_kN": pull,
            "bearing_kN": bearing,
            "cap_bearing_kN": cap_bearing,
            "bearing_use": shear / bearing,
            "cap_pull_use": pull / cap_bearing,
            "additive_pressure_index": shear / bearing + pull / cap_bearing,
            "cap_strip_use": cap_moment / (0.9 * c.h.FY * self.cap**2 / 6),
            "root_use": root,
        }

    def grid(self, panel, groups):
        """Exclude inclined cage envelopes and perpendicular web/key returns."""
        _, axis, w, origin, normal, base = panel
        r = self.side / 2
        reach = self.height + self.cap
        # Give X keys priority. Y keys stay beyond full X projection at both ends.
        inset = 14 + r + 25 + axis * reach

        def line(start, stop):
            return np.linspace(start, stop, int((stop - start) // self.pitch) + 1)

        x, z = line(inset, w - inset), line(r + 50, c.H - r - 50)
        u, v = np.meshgrid(x + origin, z + base)
        mask = np.ones((2, len(z), len(x)), dtype=bool)
        size = np.array([r, r, r])
        size[1 - axis] = reach / 2
        for coord in (6000, 12000) if axis else (6000, 12000, 18000):
            mask &= np.abs(u - coord) >= r + 14 + 25
        for g in groups:
            a, b = np.asarray(g["a"]), np.asarray(g["b"])
            if (
                min(a[2], b[2]) - g["height"] / 2 - 25 > base + c.H
                or max(a[2], b[2]) + g["height"] / 2 + 25 < base
            ):
                continue
            length = np.linalg.norm(b - a)
            require(length > 0 and a[1] == b[1], "cage orientation")
            dx, _, dz = (b - a) / length
            # Reject uncertain overlaps by projecting an enclosing rectangular solid
            # on each cage axis. This also sweeps the space behind the cap.
            along = abs(dx) * size[0] + abs(dz) * size[2] + 25
            trans = abs(dz) * size[0] + abs(dx) * size[2] + 25
            for face, sign in enumerate((-1, 1)):
                pos = normal + sign * (14 + reach / 2)
                px, py = (pos, u) if axis else (u, pos)
                s = dx * (px - a[0]) + dz * (v - a[2])
                n = -dz * (px - a[0]) + dx * (v - a[2])
                hit = (
                    (s >= -along)
                    & (s <= length + along)
                    & (np.abs(n) <= g["height"] / 2 + trans)
                    & (np.abs(py - a[1]) <= g["width"] / 2 + size[1] + 25)
                )
                mask[face] &= ~hit
        require(mask.any(axis=(1, 2)).all(), "missing key leaf")
        return x, z, mask


TRIALS = (
    Key(100, 20, 60, 14, 160),
    Key(140, 28, 75, 16, 200),
    Key(180, 40, 90, 20, 250),
    Key(220, 40, 80, 25, 310),
)


def _sources(root):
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
    actual = list(c._geometry(root))
    require(
        len(panels) == len(actual) == 225
        and set(actual)
        == {
            (
                r["panel"],
                "XY".index(r["axis"]),
                int(r["width_mm"]),
                int(r["u_start_mm"]),
                int(r["wall_axis_mm"]),
                int(r["z_start_mm"]),
            )
            for r in panels
        },
        "plate coordinates",
    )
    original = {p["panel"][4:]: p["pattern"] for p in panels}
    steel, rc = rows(joint / "Plate_cuts.csv"), rows(joint / "Net_wall.csv")
    require(
        all(r["pattern"] == original[r["member"]] for r in steel),
        "original pattern mismatch",
    )
    groups, flags = [], []
    for row in schedule(root):
        _, selected, checks = alternatives(row)
        seed = roof_trial(row) if row["z_m"] > 93 else row
        for g, old in zip(selected, envelopes(seed), strict=True):
            metrics = geometry(g)[0]
            flags.append(
                dict(
                    **{k: v for k, v in g.items() if k not in ("a", "b")},
                    **checks,
                    **metrics,
                    old_outer_gap_mm=old["wall_bar_gap_mm"],
                    old_diagonal_m3=geometry(old)[0]["steel_m3"],
                    **{
                        f"{name}_{axis}_mm": g[name][i]
                        for name in ("a", "b")
                        for i, axis in enumerate("xyz")
                    },
                    release="OPEN",
                )
            )
            groups.append(g)
    require(
        len(groups) == len(flags) == 200
        and len({(g["beam"], g["sign"]) for g in groups}) == 200,
        "cages",
    )
    return actual, groups, steel, rc, flags


def _analyse(width, x, z, mask):
    # Use the four independent elastic spring scenarios from p28_plate_path.
    # Replace the stud force normalization with the per-key force in kN.
    def solve(k, edge, refine):
        a = prior.perimeter(width, x, z, mask, k, edge, refine)
        return {
            "mesh": refine,
            "key_kN_mm": k,
            "edge_kN_mm_m": edge,
            "peak_kN": a["upper_slip_mm"] * k,
            "slip_mm": a["upper_slip_mm"],
            "edge_kN_mm": a["upper_edge_kN_mm"],
            "at_u_mm": a["at_u_mm"],
            "at_z_mm": a["at_z_mm"],
            "balance": a["balance_error"],
        }

    scenarios = [solve(k, e, 1) for k in (100.0, 400.0) for e in (40000.0, 70000.0)]
    for field in ("peak_kN", "edge_kN_mm"):
        best = max(scenarios[:4], key=lambda a: a[field])
        if any(
            r["mesh"] == 2
            and (r["key_kN_mm"], r["edge_kN_mm_m"])
            == (best["key_kN_mm"], best["edge_kN_mm_m"])
            for r in scenarios
        ):
            continue
        scenarios.append(solve(best["key_kN_mm"], best["edge_kN_mm_m"], 2))
    peak = max(r["peak_kN"] for r in scenarios)
    edge = max(r["edge_kN_mm"] for r in scenarios)
    # Positive normalization means prior.projections takes the peak of the
    # same physical force across all 225 pier cuts per layout/state/method.
    item = {
        "upper_kN": c.expected(width),
        "upper_stud_use": peak / c.V,
        "upper_slip_mm": max(r["slip_mm"] for r in scenarios),
        "upper_edge_kN_mm": edge,
    }
    return scenarios, item


def _free_path(pattern, key, w, x, z, mask, k, refine=1):
    """RC top movement, web base restraint, no perimeter springs."""
    case = c.coupon(w, x, z, mask, k, refine)
    return dict(
        pattern=pattern,
        key=f"K{key.side}",
        width_mm=w,
        k_kN_mm=k,
        refine=refine,
        face=case["face"],
        at_u_mm=case["at_u_mm"],
        at_z_mm=case["at_z_mm"],
        upper_kN=case["upper_target_kN"],
        peak_slip_mm=case["peak_slip_mm"],
        fc_MPa=25,
        **key.response(case["peak_stud_kN"], 25),
        release="OPEN",
    )


def export_sample(out, locations, free):
    """One controlling free-end panel only, in world coordinates (IFC metres). [REF docs/source/components/nbc105/p28_collector_trial.py.md]"""
    import re

    from components.ui import r90_revit as rev

    worst = max(
        (r for r in free if r["key"] == "K220"), key=lambda r: float(r["shear_kN"])
    )
    data = next(r for r in locations if r["pattern"] == worst["pattern"])
    panel = data["panel"]
    name = "K220_research_sample"
    model = rev.Ifc(name)
    z0 = int(data["base_mm"])
    level = z0 // c.H + 1
    x0, n0 = float(data["origin_mm"]), float(data["normal_mm"])
    a, t, h, cap = (
        int(data[f]) for f in ("side_mm", "blade_mm", "projection_mm", "cap_mm")
    )
    tags = []

    def xyz(u, n, z):
        return (u, n, z) if data["axis"] == "X" else (n, u, z)

    def add(tag, colour, u, n, z, width, thick, height):
        centre = xyz(x0 + u, n0 + n, z0 + z)
        size = xyz(width, thick, height)
        body = rev.Solid(tuple(np.array(centre) / 1000), tuple(np.array(size) / 1000))
        model.styles["PLATE"] = model.styles[colour]
        product = rev.Part(
            "PLATE", panel + "_" + tag, level, "K220 research only OPEN", (body,)
        )
        gid = model.add(product)
        tags.append(
            {
                "panel": panel,
                "pattern": data["pattern"],
                "tag": tag,
                "global_id": gid,
                "x_mm": centre[0],
                "y_mm": centre[1],
                "z_mm": centre[2],
                "dx_mm": size[0],
                "dy_mm": size[1],
                "dz_mm": size[2],
                "release": "OPEN",
            }
        )

    w = int(data["width_mm"])
    add("WEB", "PLATE", w / 2, 0, c.H / 2, w, c.T, c.H)
    mask = np.array([s == "1" for s in data["active_bits"]]).reshape(
        2, int(data["nz"]), int(data["nx"])
    )
    require(mask.sum() == int(data["retained"]), "IFC key count")
    for face, j, i in zip(*np.nonzero(mask), strict=True):
        sign = (-1, 1)[face]
        label = f"{'P' if sign == 1 else 'N'}{j + 1:02d}_{i + 1:02d}"
        u = float(data["x0_mm"]) + i * float(data["dx_mm"])
        z = float(data["z0_mm"]) + j * float(data["dz_mm"])
        n = sign * (c.T / 2 + h / 2)
        add(label + "_CAP", "STUD", u, sign * (c.T / 2 + h + cap / 2), z, a, cap, a)
        # One continuous blade and two butt wings. No duplicated crossing volume.
        add(label + "_VERT", "BEAM", u, n, z, t, h, a)
        for side, suffix in ((-1, "_LEFT"), (1, "_RIGHT")):
            add(label + suffix, "BEAM", u + side * (a + t) / 4, n, z, (a - t) / 2, h, t)
    text = model.finish().replace(f"R90_{name}_P25.ifc", name + ".ifc")
    require(
        len(tags) == len({r["global_id"] for r in tags}) == 1 + 4 * mask.sum()
        and set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text)),
        "IFC component references",
    )
    out = Path(out)
    save(out / (name + ".csv"), tags)
    (out / (name + ".ifc")).write_text(text, encoding="ascii")
    return tags


def build(root, out):
    """Check saved P28 demands without editing a case or releasing a detail. [REF docs/source/components/nbc105/p28_collector_trial.py.md]"""
    out = Path(out)
    panels, groups, steel, rc, flags = _sources(Path(root).resolve())
    mesh, locations, projections, receivers, summary = [], [], [], [], []
    free = []
    for key in TRIALS:
        label = f"K{key.side}"
        patterns = {}
        mapping = {}
        lookup = {}
        local = []
        grids = {}
        with threadpool_limits(limits=1):
            for p in panels:
                name, axis, w, origin, normal, base = p
                x, z, mask = key.grid(p, groups)
                ident = (w, tuple(x), tuple(z), mask.tobytes())
                if ident not in patterns:
                    code = f"{label}-{len(patterns) + 1:02d}"
                    patterns[ident] = code
                    results, lookup[code] = _analyse(w, x, z, mask)
                    if key.side >= 180:
                        grids[code] = (w, x, z, mask)
                        for k in (100.0, 400.0):
                            free.append(_free_path(code, key, w, x, z, mask, k))
                    for result in results:
                        mesh.append(dict(pattern=code, width_mm=w, **result))
                code = patterns[ident]
                mapping[name[4:]] = code
                item = lookup[code]
                n = int(mask.sum())
                local.append(
                    {
                        "trial": label,
                        "panel": name,
                        "pattern": code,
                        "axis": "XY"[axis],
                        "origin_mm": origin,
                        "normal_mm": normal,
                        "base_mm": base,
                        "width_mm": w,
                        "side_mm": key.side,
                        "blade_mm": key.blade,
                        "projection_mm": key.height,
                        "cap_mm": key.cap,
                        "pitch_min_mm": key.pitch,
                        "x0_mm": x[0],
                        "z0_mm": z[0],
                        "dx_mm": x[1] - x[0],
                        "dz_mm": z[1] - z[0],
                        "nx": len(x),
                        "nz": len(z),
                        # Row-major, lower z first, negative normal face first.
                        "active_bits": "".join("1" if a else "0" for a in mask.ravel()),
                        "retained": n,
                        "excluded": mask.size - n,
                        "net_kN": n * key.net_kN,
                        "upper_kN": item["upper_kN"],
                        "peak_kN": item["upper_stud_use"] * c.V,
                        "edge_kN_mm": item["upper_edge_kN_mm"],
                        "release": "OPEN",
                    }
                )
            for width in sorted({g[0] for g in grids.values()}):
                worst = max(
                    (r for r in free if r["key"] == label and r["width_mm"] == width),
                    key=lambda r: r["shear_kN"],
                )
                code = worst["pattern"]
                free.append(
                    _free_path(code, key, *grids[code], worst["k_kN_mm"], refine=2)
                )
        locations.extend(local)
        for steel_source, records in (
            (True, [dict(r, pattern=mapping[r["member"]]) for r in steel]),
            (False, rc),
        ):
            for r in prior.projections(records, lookup, mapping, steel_source):
                force = r.pop("stud_use") * c.V
                projections.append(
                    dict(
                        key=label,
                        source="ESM steel cut" if steel_source else "RC cut proxy",
                        **r,
                        **key.response(force, 35),
                    )
                )
        edge = max(r["edge_kN_mm"] for r in local)
        for t in (28, 30, 32, 35):
            for fu in (450, 460):
                receivers.append(dict(key=label, **prior.receiver(edge, fu, t)))
        peak = max(r["peak_kN"] for r in local)
        for fc in (25, 35):
            for bow in (1, 2):
                indices = key.response(peak, fc, bow)
                for layout in tr.PINS:
                    projected = [
                        r
                        for r in projections
                        if r["key"] == label and r["layout"] == layout
                    ]
                    summary.append(
                        dict(
                            layout=layout,
                            key=label,
                            fc_MPa=fc,
                            **indices,
                            max_steel_cut_key_kN=max(
                                r["shear_kN"]
                                for r in projected
                                if r["source"] == "ESM steel cut"
                            ),
                            max_RC_proxy_key_kN=max(
                                r["shear_kN"]
                                for r in projected
                                if r["source"] == "RC cut proxy"
                            ),
                            collective_index=max(
                                r["upper_kN"] / (r["retained"] * indices["bearing_kN"])
                                for r in local
                            ),
                            edge_kN_mm=edge,
                            retained=sum(r["retained"] for r in local),
                            excluded=sum(r["excluded"] for r in local),
                            net_kN=sum(r["net_kN"] for r in local),
                            free_end_peak_kN=max(
                                (r["shear_kN"] for r in free if r["key"] == label),
                                default="untested",
                            ),
                            cage_flags=sum(r["geometry_flags"] for r in flags),
                            old_outer_under25=sum(
                                r["old_outer_gap_mm"] < 25 for r in flags
                            ),
                            new_outer_under25=sum(
                                r["outer_gap_under_25"] for r in flags
                            ),
                            max_diagonal_use=max(r["use"] for r in flags),
                            delta_diagonals_kN=sum(
                                r["steel_m3"] - r["old_diagonal_m3"] for r in flags
                            )
                            * (c.STEEL - 24.992618),
                            release="OPEN",
                        )
                    )
    for name, items in (
        ("Summary", summary),
        ("Free_ends", free),
        ("Locations", locations),
        ("Mesh", mesh),
        ("Receiver", receivers),
        ("Saved_actions", projections),
        ("Anchorage", flags),
    ):
        save(out / f"{name}.csv", items)
    export_sample(out, locations, free)
    return summary
