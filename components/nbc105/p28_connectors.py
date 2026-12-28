"""P28 two-face stud sensitivities on the actual opening pattern. N and mm.
[REF docs/source/components/nbc105/p28_connectors.py.md]
"""

from __future__ import annotations

import csv
import itertools
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from threadpoolctl import threadpool_limits

from components.nbc105 import p25_h6 as h
from components.nbc105.p25 import STEEL, require

T, H, STEM, LENGTH, HEAD = 28, 3800, 19, 160, 32
# D2.8, I8.3. These are shank ceilings, subject to group, concrete and weld checks.
V, P = h.steel_limits(STEM)
CLEAR = 25


def expected(width):
    """Upper transfer target, ANSI/AISC 341-22 H6.6d(2), kN. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    return 0.6 * h.FY * h.RY * T * width / 1000


@lru_cache(maxsize=128)
def _q4(w, hgt, e, nu):
    """Bilinear unit-thickness rectangular plane stress element, full Gauss rule."""
    d = e / (1 - nu**2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    u = np.array([-1.0, 1.0, 1.0, -1.0])
    v = np.array([-1.0, -1.0, 1.0, 1.0])
    result = np.zeros((8, 8))
    for r, s in itertools.product((-1 / math.sqrt(3), 1 / math.sqrt(3)), repeat=2):
        b = np.zeros((3, 8))
        b[0, ::2] = b[2, 1::2] = u * (1 + s * v) / (2 * w)
        b[1, 1::2] = b[2, ::2] = v * (1 + r * u) / (2 * hgt)
        result += (w * hgt / 4) * (b.T @ d @ b)
    return result


def _sheet(x, z, e, nu, thick):
    nx = len(x)
    start = np.arange(nx * len(z)).reshape((-1, nx))[:-1, :-1].ravel()
    corners = start[:, None] + [0, 1, nx + 1, nx]
    dofs = np.stack((2 * corners, 2 * corners + 1), axis=-1).reshape(-1, 8)
    values = (
        np.array(
            [
                _q4(round(w, 8), round(hgt, 8), e, nu)
                for hgt in np.diff(z)
                for w in np.diff(x)
            ]
        )
        * thick
    )
    m = 2 * nx * len(z)
    return sparse.coo_matrix(
        (
            values.ravel(),
            (np.repeat(dofs, 8, axis=1).ravel(), np.tile(dofs, (1, 8)).ravel()),
        ),
        shape=(m, m),
    ).tocsc()


def coupon(width, x0, z0, mask, k=100.0, refine=1, redistribute=False):
    """Independent RC leaves with a common non-rotating loading platen.

    Three plane-stress layers, two springs at each retained point on each
    face. Unit RC top movement, scaled by the recovered horizontal force.
    No contact, bearing or adhesive bond assists the steel load path.
    [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    require(
        k > 0
        and refine in (1, 2, 4)
        and mask.shape == (2, len(z0), len(x0))
        and all(np.count_nonzero(m) >= 3 for m in mask),
        "connector mask",
    )

    def axis(arr, end):
        vals = np.r_[0.0, arr, end]
        require(np.all(np.diff(vals) > 0), "coupon axes")
        return np.interp(
            np.arange((len(vals) - 1) * refine + 1) / refine, np.arange(len(vals)), vals
        )

    x, z = axis(x0, width), axis(z0, H)
    nx = len(x)
    rc = _sheet(x, z, 33541.02 * 0.5, 0.2, (600 - T) / 2)
    steel = _sheet(x, z, h.ES, 0.3, T)
    n = rc.shape[0]
    block = sparse.block_diag((steel, rc, rc), format="csc")
    face, j, i = np.nonzero(mask)
    ids = 2 * refine * ((j + 1) * nx + (i + 1))
    a = (ids[:, None] + [0, 1]).ravel()
    b = a + np.repeat((face + 1) * n, 2)
    m = len(a)
    delta = sparse.coo_matrix(
        (
            np.r_[np.full(m, 1.0), np.full(m, -1.0)],
            (np.tile(np.arange(m), 2), np.r_[a, b]),
        ),
        shape=(m, 3 * n),
    ).tocsc()
    mat = block + k * 1000 * (delta.T @ delta)
    base = np.arange(nx * 2)
    top = np.r_[np.arange(2 * n - 2 * nx, 2 * n), np.arange(3 * n - 2 * nx, 3 * n)]
    free = np.ones(3 * n, dtype=bool)
    free[np.r_[base, top]] = False
    u = np.zeros(3 * n)
    u[top[::2]] = 1.0
    u[free] = spsolve(mat[free, :][:, free], -(mat @ u)[free])
    r = mat @ u
    applied = sum(r[top[::2]])
    require(
        applied > 0 and abs(sum(r[base[::2]]) / applied + 1) < 1e-6, "coupon reactions"
    )
    target = expected(width)
    slips = (delta @ u).reshape((-1, 2)) * target * 1000 / applied
    loads = k * slips
    require(abs(loads[:, 0].sum() / target + 1) < 1e-6, "connector equilibrium")
    peaks = np.linalg.norm(loads, axis=1)
    idx = peaks.argmax()
    peak = float(peaks[idx])
    result = {
        "k_kN_mm": k,
        "mesh": refine,
        "upper_target_kN": target,
        "peak_stud_kN": peak,
        "use": peak / V,
        "peak_slip_mm": peak / k,
        "at_u_mm": x0[i[idx]],
        "at_z_mm": z0[j[idx]],
        "face": (-1, 1)[face[idx]],
        "steel_limit_kN": target * V / peak,
        "mean_use": target / (len(i) * V),
        "nodes": len(u) // 2,
    }
    if redistribute:
        # Plastic slip sensitivity only. Reserve shear in the stud for a separate
        # local 1 mm imperfection check. No cyclic strength is inferred.
        shear_cap = 0.48 * V
        dofs = np.r_[np.flatnonzero(free), top[::2]]
        columns = np.r_[np.arange(free.sum()), np.full(len(top) // 2, free.sum())]
        transform = sparse.coo_matrix(
            (np.ones(len(columns)), (dofs, columns)), shape=(len(u), free.sum() + 1)
        ).tocsc()
        elastic = transform.T @ block @ transform
        gradient = delta @ transform
        sol = np.r_[u[free], 1.0] * target * 1000 / applied
        ix = np.arange(m).reshape(-1, 2)
        for it in range(20):
            step = (gradient @ sol).reshape((-1, 2))
            travel = np.linalg.norm(step, axis=1)
            mu = np.minimum(1.0, shear_cap / (k * np.maximum(travel, 1e-14)))
            residual = (
                elastic @ sol + gradient.T @ (step * (1000 * k * mu[:, None])).ravel()
            )
            residual[-1] -= 1000 * target
            if np.linalg.norm(residual) < 1e-7 * target * 1000:
                break
            directions = step / np.maximum(travel, 1e-14)[:, None]
            tangent = (
                1000
                * k
                * mu[:, None, None]
                * (
                    np.eye(2)[None, :, :]
                    - (
                        (mu < 1)[:, None, None]
                        * directions[:, None, :]
                        * directions[:, :, None]
                    )
                )
            )
            jac = sparse.coo_matrix(
                (
                    tangent.ravel(),
                    (np.repeat(ix, 2, axis=1).ravel(), np.tile(ix, (1, 2)).ravel()),
                ),
                shape=(m, m),
            ).tocsc()
            sol -= spsolve((elastic + gradient.T @ jac @ gradient).tocsc(), residual)
        else:
            raise ValueError("static redistribution did not converge")
        require(
            abs((step[:, 0] * k * mu).sum() + target) < target * 1e-6,
            "redistribution balance",
        )
        result.update(
            assumed_cap_kN=shear_cap,
            redistributed_studs=int((mu < 1).sum()),
            iterations=it,
            redistributed_peak_slip_mm=travel.max(),
            ductility_needed=travel.max() * k / shear_cap,
        )
    return result


def _geometry(root):
    """Check every retained shell and header. Share one physical layout only on identity."""
    from components.nonlinear_time_history.wall_boundary_mapping import (
        node_derived_pier_layout,
    )
    from components.ui import r90_plated_ifc as plated

    geometry = None
    for name in plated.PINS:
        case = plated.rev.load_case(root / name)
        require(plated._matches(case), "P28 source or damper pins changed")
        headers = plated.rev.lintel_beam_hinge_plan(
            case.payload, "TBI", with_demand=False
        )
        piers = node_derived_pier_layout(case.payload, case.model_sha256)["piers"]
        plates = plated.core(case.payload, piers, headers)
        require(len(plates) == 225 and len(headers) == 100, "P28 plate inventory")
        if geometry is None:
            geometry = plates
        require(plates == geometry, "different plate map")
    for p in geometry:
        a, b = np.rint(np.array(p.bounds()) * 1000).astype(int)
        axis = int((b - a)[0] == T)
        w = (b - a)[axis]
        require(
            w in h.WIDTHS and b[2] - a[2] == H and b[1 - axis] - a[1 - axis] == T,
            "wall axes",
        )
        yield p.key, axis, w, a[axis], a[1 - axis] + T // 2, a[2]


def axes(axis, width, pitch):
    """Set back Y shanks from intersecting X studs. Leave 25 mm around head. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    setback = 225 if axis else 60
    if pitch == 250:
        return tuple(map(np.array, h.grid.stud_grid(width)))
    n = int((width - 2 * setback) // pitch) + 1
    if width == 4000 and n % 2:
        n -= 1
    m = int((H - 120) // pitch) + 1
    return np.linspace(setback, width - setback, n), np.linspace(60, H - 60, m)


def mask_for(panel, x, z, groups, length=LENGTH):
    """Remove any 32 mm diameter stud sweep within 25 mm of a cage or return. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    _, axis, width, origin, normal, base = panel
    u, v = np.meshgrid(x + origin, z + base)
    keep = np.ones((2, len(z), len(x)), dtype=bool)
    radius = HEAD / 2 + CLEAR
    for j, sign in enumerate((-1, 1)):
        interval = np.array([normal + sign * T / 2, normal + sign * (T / 2 + length)])
        lo, hi = min(interval), max(interval)
        for line in (6000, 12000) if axis else (6000, 12000, 18000):
            keep[j] &= np.abs(u - line) >= radius + T / 2
        for g in groups:
            a, b = g["a"], g["b"]
            half = g["height"] / 2
            if (
                base + H < min(a[2], b[2]) - half - radius
                or base > max(a[2], b[2]) + half + radius
                or not axis
                and (
                    b[0] + half + radius < origin
                    or a[0] - half - radius > origin + width
                )
            ):
                continue
            if axis:
                # Bound the entire swept shank in X at each Y,Z station.
                if lo > b[0] + half + radius or hi < a[0] - half - radius:
                    continue
                relevant = np.abs(u - a[1]) <= g["width"] / 2 + radius
                dx = 0.5 * (lo + hi) - a[0]
                extent = (hi - lo) / 2
            else:
                if (
                    lo > a[1] + g["width"] / 2 + radius
                    or hi < a[1] - g["width"] / 2 - radius
                ):
                    continue
                relevant = True
                dx = u - a[0]
                extent = 0.0
            size = math.dist(a, b)
            ux, uz = (b[0] - a[0]) / size, (b[2] - a[2]) / size
            dz = v - a[2]
            along = dx * ux + dz * uz
            normal_gap = abs(dz * ux - dx * uz)
            conflict = (
                relevant
                & (along >= -radius - extent * abs(ux))
                & (along <= size + radius + extent * abs(ux))
                & (normal_gap <= half + radius + extent * abs(uz))
            )
            keep[j] &= ~conflict
    return keep


def _economy(mask):
    """Keep two dense rows along the perimeter and each diagonal reserve."""
    from scipy.ndimage import binary_dilation

    rows, cols = np.indices(mask.shape[1:])
    keep = (
        ((rows % 2 == 0) & (cols % 2 == 0))
        | (rows < 2)
        | (cols < 2)
        | (rows >= mask.shape[1] - 2)
        | (cols >= mask.shape[2] - 2)
    )
    return np.stack(
        [m & (keep | binary_dilation(~m, structure=np.ones((5, 5)))) for m in mask]
    )


def _index(use, pull):
    """I8-5 as an upper steel screen only. Closely spaced concrete checks remain."""
    return use ** (5 / 3) + (pull / P) ** (5 / 3)


def gap_matrix(x, z, mask):
    """Maximum distance between successive retained studs on a column or row. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    gap = 0.0
    for m in mask:
        for nums, grid in ((z, m.T), (x, m)):
            for lane in grid:
                if lane.sum() >= 2:
                    gap = max(gap, np.diff(nums[lane]).max())
    return gap


def proposed(width):
    """Full grid before deleting individual cage and plate conflicts. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    if width == 2000:
        return np.linspace(60, 1940, 23), np.linspace(54, H - 54, 40)
    if width == 4000:
        half = np.linspace(60, 1940, 25)
        return np.r_[half, 4000 - half[::-1]], np.linspace(54, H - 54, 47)
    require(width == 6000, "P28 width")
    return axes(1, width, 125)


def _write(out, name, rows):
    with (out / (name + ".csv")).open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _pattern(mask):
    return "|".join(
        ",".join(f"{sum((1 << i) for i in np.flatnonzero(line)):x}" for line in m)
        for m in mask
    )


def spacing(x, z, mask, width):
    """Interior Voronoi void sensitivity over continuous height, both faces separately. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    from scipy.spatial import Voronoi, cKDTree

    u, v = np.meshgrid(x, z)
    coords = np.c_[u[mask], v[mask]]
    tree = cKDTree(coords)
    dist = tree.query(coords, k=2)[0][:, 1]
    centers = Voronoi(coords).vertices
    inside = centers[
        (centers[:, 0] >= 0)
        & (centers[:, 0] <= width)
        & (centers[:, 1] >= 0)
        & (centers[:, 1] <= 25 * H)
    ]
    dist2 = tree.query(inside)[0]
    worst = dist2.argmax()
    return {
        "least_pitch_mm": dist.min(),
        "interior_void_mm": 2 * dist2.max(),
        "void_u_mm": inside[worst, 0],
        "void_z_mm": inside[worst, 1],
        "excess_count": int(np.sum(dist2 > 16 * STEM)),
        "release": "OPEN",
    }


def _layouts(panels, groups, out):
    rows = []
    continuous = {}
    unique = {}
    for panel in panels:
        name, axis, w, start, normal, z0 = panel
        x, z = proposed(w)
        mask = mask_for(panel, x, z, groups)
        exclusions = int(mask.size - mask.sum())
        if not axis:
            mask = _economy(mask)
        focus = (axis, w, start, normal)
        continuous.setdefault(focus, {})[z0] = (mask, x, z)
        old_x, old_z = axes(axis, w, 250)
        original = mask_for(panel, old_x, old_z, groups, 180)
        require(
            min(np.diff(x).min(), np.diff(z).min(), z[0] + H - z[-1]) >= 4 * STEM,
            "minimum shank pitch",
        )
        count = int(mask.sum())
        target = expected(w)
        tag = (w, mask.tobytes())
        label = unique.setdefault(tag, (f"B{len(unique) + 1:02d}", x, z, mask))[0]
        # One steel quantity ledger per tower. Proposed added steel replaces concrete.
        net = (
            (math.pi / 4 * (STEM**2 * (LENGTH - 10) + HEAD**2 * 10) / 1e9)
            * (STEEL - 24.992618)
            * count
        )
        rows.append(
            {
                "panel": name,
                "pattern": label,
                "axis": "XY"[axis],
                "u_start_mm": start,
                "wall_axis_mm": normal,
                "z_start_mm": z0,
                "width_mm": w,
                "original_shanks": original.size,
                "original_conflicts": int(original.size - original.sum()),
                "original_use": target / (V * original.size),
                "original_held_use": target / (V * original.sum()),
                "retained": count,
                "reserved": exclusions,
                "thinned": int(mask.size - count - exclusions),
                "net_kN": net,
                "upper_target_kN": target,
                "mean_use": target / (count * V),
                "one_face_mean_use": target / (min(m.sum() for m in mask) * V),
                "x_pitch_min_mm": np.diff(x).min(),
                "z_pitch_mm": np.diff(z).min(),
                "largest_row_or_column_gap_mm": gap_matrix(x, z, mask),
                "release": "OPEN",
            }
        )
    _write(out, "Panels", rows)
    patterns = []
    for key, x, z, m in unique.values():
        patterns.append(
            {
                "pattern": key,
                "u_mm": " ".join(f"{i:.6f}" for i in x),
                "z_mm": " ".join(f"{i:.6f}" for i in z),
                "minus_and_plus_hex": _pattern(m),
            }
        )
    _write(out, "Patterns", patterns)
    spans = []
    for (axis, w, start, normal), levels in continuous.items():
        require(set(levels) == set(range(0, H * 25, H)), "storey inventory")
        mask = np.concatenate([levels[z][0] for z in sorted(levels)], axis=1)
        _, x, z = next(iter(levels.values()))
        zs = np.concatenate([z + base for base in sorted(levels)])
        for i, face in enumerate((-1, 1)):
            spans.append(
                dict(
                    axis="XY"[axis],
                    u_start_mm=start,
                    wall_axis_mm=normal,
                    face=face,
                    **spacing(x, zs, mask[i], w),
                )
            )
    _write(out, "Spacing", spans)
    return rows, unique


def _buckling(unique, out):
    rows = []
    for w in h.WIDTHS:
        for order in (14, 24):
            for side, factor in (("bare", 0), ("prior", 0.01)):
                rows.append(
                    {
                        "pattern": side,
                        "shear_sign": 1,
                        "retained_points": 0,
                        **h.mode(w, T, order, restraint=factor),
                    }
                )
    for (w, _), (key, x, z, m) in unique.items():
        # Retain only paired sites. A reproducible subset gives a lower stiffness
        # within this basis. The source panel's actual perimeter remains unverified.
        shared = m.all(axis=0)
        count = 128 * (w // 2000)
        v, u = np.nonzero(shared)
        require(len(u) >= count, "too few pairs for reduced buckling screen")
        sel = np.linspace(0, len(u) - 1, count, dtype=int)
        for sign in (1, -1):
            sites = list(
                zip(x[u[sel]] if sign == 1 else w - x[u[sel]], z[v[sel]], strict=True)
            )
            for order in (14, 24):
                rows.append(
                    {
                        "pattern": key,
                        "shear_sign": sign,
                        "retained_points": count,
                        **h.mode(
                            w, T, order, restraint=0.01 * 180 / LENGTH, stations=sites
                        ),
                    }
                )
    _write(out, "Buckling", rows)
    return rows


def tributary(w, x, z, m):
    """Uniform resolved interface shear on each half. Clip cells by image points. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    from scipy.spatial import Voronoi

    u, v = np.meshgrid(x, z)
    coords = np.c_[u[m], v[m]]
    mirrors = np.vstack(
        [
            coords * sign + offset
            for sign, offset in (
                ((-1, 1), (0, 0)),
                ((-1, 1), (2 * w, 0)),
                ((1, -1), (0, 0)),
                ((1, -1), (0, 2 * H)),
            )
        ]
    )
    diagram = Voronoi(np.vstack((coords, mirrors)))
    areas = []
    for k in diagram.point_region[: len(coords)]:
        ids = diagram.regions[k]
        require(len(ids) > 2 and -1 not in ids, "open tributary region")
        a, b = diagram.vertices[ids].T
        areas.append(abs(a @ np.roll(b, -1) - b @ np.roll(a, -1)) / 2)
    require(math.isclose(sum(areas), w * H, rel_tol=1e-7), "tributary area")
    peak = int(np.argmax(areas))
    return max(areas) * expected(w) / (2 * w * H), *coords[peak]


def _compare(out, keys, elastic):
    rows = []
    for rec in elastic:
        key = rec["pattern"]
        w, x, z, m = keys[key]
        force, _u, _v, _side = max(
            (*tributary(w, x, z, a), i) for a, i in zip(m, (-1, 1))
        )
        for label, peak in (
            ("Uniform traction", force),
            ("Rigid transfer", float(rec["peak_stud_kN"])),
        ):
            share = min(1.0, V / peak)
            rows.append(
                {
                    "pattern": key,
                    "width_mm": w,
                    "path": label,
                    "target_kN": expected(w),
                    "peak_stud_kN": peak,
                    "steel_use": peak / V,
                    "stud_fraction_ceiling": share,
                    "extra_path_floor_kN": (1 - share) * expected(w),
                    "release": "OPEN",
                }
            )
    _write(out, "Transfer", rows)


def _ifc(out, keys, panels):
    """One IFC proxy per face, reusing identical horizontal rows across storeys."""
    import re

    from components.ui import r90_revit as rev

    model = rev.Ifc("P28_Studs")
    maps = {}
    rows = []
    for panel in panels:
        w, x, z, mask = keys[panel["pattern"]]
        level = int(panel["z_start_mm"]) // H + 1
        axis = "XY".index(panel["axis"])
        for sign, m in zip((-1, 1), mask):
            items = []
            for dz, line in zip(z, m):
                key = (w, sign, line.tobytes())
                if not line.any():
                    continue
                if key not in maps:
                    bodies = []
                    along = np.eye(3)[1 - axis] * sign
                    for du in x[line]:
                        base = along * T / 2
                        base[axis] = du
                        for delta, d, ht in (
                            (0, STEM, LENGTH - 10),
                            (LENGTH - 10, HEAD, 10),
                        ):
                            bodies.append(
                                model.cylinder(
                                    "STUD",
                                    (base + delta * along) / 1000,
                                    along,
                                    d / 1000,
                                    ht / 1000,
                                )
                            )
                    shape = model.entity(
                        "IFCSHAPEREPRESENTATION",
                        model.world,
                        "'Body'",
                        "'SweptSolid'",
                        rev.listing(bodies),
                    )
                    maps[key] = model.entity(
                        "IFCREPRESENTATIONMAP", model.axis(), shape
                    )
                origin = np.zeros(3)
                origin[axis] = float(panel["u_start_mm"])
                origin[1 - axis] = float(panel["wall_axis_mm"])
                origin[2] = dz
                point = model.entity(
                    "IFCCARTESIANPOINT", rev.listing(rev.real(n / 1000) for n in origin)
                )
                target = model.entity(
                    "IFCCARTESIANTRANSFORMATIONOPERATOR3D", "$", "$", point, "1.", "$"
                )
                items.append(model.entity("IFCMAPPEDITEM", maps[key], target))
            name = panel["panel"] + ("-" if sign < 0 else "+") + "YX"[axis]
            part = rev.Part("STUD", name, level, f"{m.sum()} proposed 19x160 studs", ())
            gid = model.product(part, items, "MappedRepresentation")
            rows.append(
                {
                    "tag": name,
                    "global_id": gid,
                    "studs": m.sum(),
                    "pattern": panel["pattern"],
                }
            )
    text = model.finish()
    require(
        set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text)),
        "IFC references",
    )
    require(
        sum(q["studs"] for q in rows) == sum(int(q["retained"]) for q in panels),
        "IFC stud inventory",
    )
    (out / "Studs.ifc").write_text(text, encoding="ascii")
    _write(out, "Stud_faces", rows)


def _slip(unique, out):
    elastic = []
    keys = {}
    for (w, _), (key, x, z, m) in unique.items():
        keys[key] = (w, x, z, m)
        elastic.append(
            dict(pattern=key, width_mm=w, **coupon(w, x, z, m), release="OPEN")
        )
    _write(out, "Elastic", elastic)
    _compare(out, keys, elastic)
    sweep = []
    for w in h.WIDTHS:
        worst = max((d for d in elastic if d["width_mm"] == w), key=lambda d: d["use"])
        key = worst["pattern"]
        for k, refine in ((25.0, 1), (100.0, 1), (100.0, 2), (400.0, 1)):
            result = coupon(*keys[key], k, refine, True)
            sweep.append(dict(pattern=key, width_mm=w, **result, release="OPEN"))
    _write(out, "Slip", sweep)
    return sweep


def _tension(out):
    rows = []
    for bow in (0.5, 1.0, 2.0):
        for side in (80, 125, 180):
            strip = math.sqrt(2) * side
            force = 2 * expected(strip) * math.sin(math.atan(math.pi * bow / side))
            rows.append(
                {
                    "assumed_bow_mm": bow,
                    "assumed_pitch_mm": side,
                    "pull_kN": force,
                    "steel_tension_limit_kN": P,
                    "force_over_limit": force / P,
                    "shear_cap_kN": 0.48 * V,
                    "conditional_interaction": _index(0.48, force),
                    "shank_full_development_area_per_direction_mm2": math.pi
                    * STEM**2
                    * h.FU
                    / 2000,
                    "release": "OPEN",
                }
            )
    _write(out, "Tension", rows)


def build(root, out):
    """One common coordination study for the seven source-verified layouts. [REF docs/source/components/nbc105/p28_connectors.py.md]"""
    from components.ui.p28_anchorage import cages

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    root = Path(root).resolve()
    with threadpool_limits(limits=1):
        groups = list(cages(root, revised=True))
        require(len(groups) == 200, "expected two diagonal assemblies per header")
        panels, unique = _layouts(list(_geometry(root)), groups, out)
        _ifc(out, {item[0]: (w, *item[1:]) for (w, _), item in unique.items()}, panels)
        _tension(out)
        _buckling(unique, out)
        _slip(unique, out)
    return panels


if __name__ == "__main__":
    import argparse

    from components.validation.report_folder import TOGETHER, reports_root

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    folder = (
        reports_root(args.root.resolve() / "M0")
        / TOGETHER
        / "P28_linear"
        / "Connectors"
    )
    build(args.root, folder)
    print(folder)
