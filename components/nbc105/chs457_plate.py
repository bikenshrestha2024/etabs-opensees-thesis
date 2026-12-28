"""Connection trials on existing CHS457 cuts. No model edits or solver runs.
[REF docs/validation/CHS457_PLATE.md]
"""

import json
from math import sqrt
from pathlib import Path

import numpy as np

from components.nbc105 import chs457_walls as walls
from components.nbc105 import p28_connectors as stud
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file
from components.nbc105.p28_move_members import _cases
from components.nbc105.wall_section_actions import WALL_COMPONENTS

# Geometry of the retained nine piers per floor. The plate is absent in the openings.
FLOOR = {("X", y, x, end) for y in (6, 12) for x, end in ((6, 8), (10, 14), (16, 18))}
FLOOR.update(("Y", x, 6, 12) for x in (6, 12, 18))
EDGE = 1.5 * stud.LENGTH
ANCHORS = ((1500, 150), (2400, 150), (2400, 125), (3000, 150), (3000, 125))


def qi_replay():
    """Two controls for Qi et al. (2019), printed pp. 345–347. No P28 extrapolation.
    [REF docs/validation/CHS457_PLATE.md]
    """
    for name, pitch, table_f, table_m in (
        ("N4-B", 750, 52.5, 256.6),
        ("N6-B", 500, 15.9, 164.4),
    ):
        t, tc, fy, d = 15, 140, 235, 16
        delta = t**0.1 * pitch**0.9 / tc  # Square panel, Eq. (3).
        force = pitch * t * fy / 1000
        if delta >= 2.53:
            beta = 0.009 + 0.003 * delta  # Eq. (7), check against Eq. (5).
            other = 0.003 + 0.009 * delta
            moment = 0.27 * d**2.8 * t**0.2 * fy / 1000  # Eq. (13).
        else:
            beta = other = 0.004 + 0.002 * delta  # Eq. (6).
            moment = 0.475 * pitch * t**2 * fy * (d / tc) ** 2 / 1000  # Eq. (11).
        yield {
            "specimen": name,
            "delta": delta,
            "F_eq6_or_7_kN": force * beta,
            "F_eq1_and_4_or_5_kN": force * other,
            "table2_Fb_kN": table_f,
            "M_eq11_or_13_kNmm": moment,
            "table3_Mb_kNmm": table_m,
        }


def development():
    """Separate inch-pound ACI 318-25 comparison. No assumed conversion of Fe500.
    [REF docs/validation/CHS457_PLATE.md]
    """
    # Normalweight 5000 psi, Grade 60, bare, ideal confinement ratio 2.5.
    for size, db in ((5, 0.625), (8, 1.0)):
        for top in (False, True):
            scale = 60000 * db / sqrt(5000)
            hook = max(6, 8 * db, scale / 65)  # §18.8.5.1, confined core
            ld = max(
                12,
                3 / 40 * scale * (1.3 if top else 1) * (0.8 if size == 5 else 1) / 2.5,
            )  # §25.4.2.4
            joint = (3.25 if top else 2.5) * hook  # §18.8.5.3
            yield {
                "US_bar": size,
                "top_cast": top,
                "bar_mm": db * 25.4,
                "ACI25_straight_mm": ld * 25.4,
                "ACI18_straight_mm": joint * 25.4,
                "confined_straight_mm": max(ld, joint) * 25.4,
                "ACI18_hook_mm": hook * 25.4,
                "leaf_mm": (600 - stud.T) / 2,
                "beyond_head_mm": (600 - stud.T) / 2 - stud.LENGTH,
            }


def grid(width, depth, pitch, *, foundation=False):
    """Centred regular pairs, with a setback all around. Dimensions in mm.
    [REF docs/validation/CHS457_PLATE.md]
    """

    def count(span):
        return int((span - 2 * EDGE) // pitch) + 1

    nx, nz = count(width), count(depth)
    # Only X6 and X12's middle pier extensions cross Y12 at their midpoints.
    # Put that perpendicular web between two columns, keeping the grid uniform.
    if foundation and width == 4000:
        nx -= nx % 2
        require((pitch - stud.T - stud.HEAD) / 2 >= stud.CLEAR, "Y12 head clearance")
    require(min(nx, nz) >= 2 and 4 * stud.STEM <= pitch <= 32 * stud.STEM, "stud grid")
    return nx, nz


def connector(width, height, pitch):
    """AISC 341-22 D2.8 and H6.6d. Upper web target and equal-share steel only.
    [REF docs/validation/CHS457_PLATE.md]
    """
    nx, nz = grid(width, height, pitch)
    n = 2 * nx * nz
    target = stud.expected(width)
    shear = target / n
    reserve = stud.P * max(0, 1 - (shear / stud.V) ** (5 / 3)) ** (3 / 5)
    # Qi (2019) Eq. (3) uses both leaves combined. Its calibration excludes P28.
    delta = stud.T**0.1 * pitch**0.9 * (height / width) ** 0.25 / (600 - stud.T)
    return {
        "width_mm": width,
        "clear_height_mm": height,
        "pitch_mm": pitch,
        "nx": nx,
        "nz": nz,
        "studs": n,
        "edge_x_mm": (width - (nx - 1) * pitch) / 2,
        "edge_z_mm": (height - (nz - 1) * pitch) / 2,
        "spacing_ge_3h": pitch >= 3 * stud.LENGTH,
        "delta_Qi": delta,
        "tension_from_Qi": "OUTSIDE DOMAIN",
        "nominal_edge_kN": target / stud.h.RY,
        "expected_plate_kN": target,
        "shear_ceiling_kN": stud.V,
        "tension_ceiling_kN": stud.P,
        "target_per_stud_kN": shear,
        "steel_ratio": shear / stud.V,
        "spare_heads_at_zero_tension": n - int(np.ceil(target / stud.V)),
        "tension_room_steel_only_kN": reserve,
        "status": "OPEN",
    }


def _group_matrix(width, depth, pitch, axis, *, corners=True):
    """Map all six cuts to an elastic pair grid in the embedded plate extension.

    One matrix per point. The pair shares both in-plane components, with normal
    tension assigned to one head. Local signs follow wall_section_actions._terms.
    [REF docs/validation/CHS457_PLATE.md]
    """
    require(axis in ("X", "Y"), "axis")
    nx, nz = grid(width, depth, pitch, foundation=True)
    n = nx * nz
    z0 = -depth / 2
    # Second moments of the *complete* grid about its centroid, mm².
    xx = n * (nx**2 - 1) * pitch**2 / 12
    zz = n * (nz**2 - 1) * pitch**2 / 12

    def offsets(count):
        x = (np.arange(count) - (count - 1) / 2) * pitch
        return x[[0, -1]] if corners else x

    x, z = (a.ravel() for a in np.meshgrid(offsets(nx), offsets(nz)))
    p, v, w, t, m, b = np.eye(6)
    eta = 1 if axis == "X" else -1
    # Transport the six resultants from the base cut, in kN and kNm.
    moment = (1000 * m + z0 * v) / (xx + zz)
    u = v / n - z[:, None] * moment
    vertical = -p / n + x[:, None] * moment
    normal = (
        w / n
        + x[:, None] * (eta * 1000 * t / xx)
        + z[:, None] * ((-eta * 1000 * b - z0 * w) / zz)
    )
    return x, z + z0, np.stack((u / 2, vertical / 2, normal), axis=1)


def _records(study, info, *, net45=False):
    name = info["layout"]
    run = study / "Run" / name
    _, model = walls._identity(run, name,net45=net45)
    archive = study / "Walls" / name / "Signed.npz"
    require(
        info["model"] == model
        and info["signed_cases"] == "36"
        and sha256_file(archive) == info["archive_sha256"],
        "static identity",
    )
    with np.load(archive, allow_pickle=False) as data:
        require(
            list(data["cases"]) == walls._cases()
            and list(data["layers"]) == ["RC", "plate", "corner"]
            and list(data["faces"]) == ["bottom", "top"]
            and tuple(data["components"]) == WALL_COMPONENTS,
            "cut axes",
        )
        actions = data["actions"]
        require(
            actions.shape == (36, 3, 375, 2, 6) and np.isfinite(actions).all(),
            "static cuts",
        )
        signed = dict(zip(data["cases"], actions[:, 1], strict=True))
        members, z = data["members"], data["z_m"]
    groups = _cases(json.loads((run / "complete.json").read_bytes())["inputs"])
    folder = study / "Modes" / name
    audit = rows(folder / "Audit.csv")
    expected = {k for g, val in groups.items() if g.startswith("MRSM") for k in val}
    require(
        len(audit) == 12 and {r["case"] for r in audit} == expected, "spectrum count"
    )
    spectra = {}
    for row in audit:
        k = row["case"]
        path = folder / (k + "_pier.npy")
        require(
            row["layout"] == name
            and row["trial"] == model
            and sha256_file(path) == row["file"],
            "modal identity",
        )
        x = np.load(path, allow_pickle=False)
        require(
            x.shape == (4, 375, 2, 6) and np.isfinite(x).all() and x.min() >= 0,
            "modal cuts",
        )
        spectra[k] = x[1]
    # Preload is already contained in each signed static case. For spectra
    # retain the signed centre, then project the unsigned component radii.
    for group, keys in groups.items():
        modal = group.startswith("MRSM")
        centre = np.stack([signed[k[:3] + "_preload" if modal else k] for k in keys])
        radius = (
            np.stack([spectra[k] for k in keys]) if modal else np.zeros_like(centre)
        )
        yield group, keys, centre, radius, members, z


def _panels(members, z):
    require(members.shape == (375,) and z.shape == (375, 2), "row count")
    found = set()
    for i in np.flatnonzero(abs(z[:, 0] - 3.8 * np.rint(z[:, 0] / 3.8)) < 1e-7):
        label = str(members[i])
        field, vertical, span = label.split("_")
        a, b = map(int, span[1:].split("-"))
        geom = (field[0], int(field[1:]), a, b)
        floor = round(z[i, 0] / 3.8)
        require(
            geom in FLOOR and 0 <= floor < 25 and (geom, floor) not in found,
            "pier identity",
        )
        found.add((geom, floor))
        idx = np.flatnonzero(members == label)
        limits = 3.8 * floor + np.array([0, 2.3, 3.8] if field[0] == "X" else [0, 3.8])
        require(vertical == f"Z{limits[0]:g}-{limits[1]:g}", "pier level")
        require(
            len(idx) == len(limits) - 1
            and idx[0] == i
            and np.allclose(
                z[idx], np.column_stack([limits[:-1], limits[1:]]), atol=1e-7, rtol=0
            ),
            "row geometry",
        )
        yield label, idx, (b - a) * 1000, floor + 1
    require(len(found) == 225, "panel coverage")


def _envelope(values):
    return np.unravel_index(values.argmax(), values.shape)


def _anchor(key, keys, width, centre, radius, depth, pitch):
    x, z, f = _group_matrix(width, depth, pitch, key["pier"][0])
    # Absolute of each projected static action plus its worst modal increment.
    response = abs(centre @ f.transpose(0, 2, 1)) + radius @ abs(f.transpose(0, 2, 1))
    v = np.hypot(response[..., 0], response[..., 1])
    t = response[..., 2]
    use = (v / stud.V) ** (5 / 3) + (t / stud.P) ** (5 / 3)
    point, case = _envelope(use)
    nx, nz = grid(width, depth, pitch, foundation=True)
    return {
        **key,
        "embed_mm": depth,
        "pitch_mm": pitch,
        "nx": nx,
        "nz": nz,
        "case": keys[case],
        **{
            f"centre_{k}": v for k, v in zip(WALL_COMPONENTS, centre[case], strict=True)
        },
        **{
            f"radius_{k}": v for k, v in zip(WALL_COMPONENTS, radius[case], strict=True)
        },
        "x_mm": x[point],
        "z_mm": z[point],
        "shear_kN": v[point, case],
        "tension_kN": t[point, case],
        "steel_interaction": use[point, case],
        "status": "OPEN",
    }


def _layout(study, info, *, net45=False):
    name = info["layout"]
    for group, keys, c, r, members, z in _records(study, info,net45=net45):
        cuts = []
        base = []
        for label, idx, width, level in _panels(members, z):
            key = {"layout": name, "action": group, "pier": label, "storey": level}
            centre, radius = c[:, idx], r[:, idx]
            p, v, _, _, m, _ = np.moveaxis(centre, -1, 0)
            dp, dv, _, _, dm, _ = np.moveaxis(radius, -1, 0)
            # Linear in-plane stress block across the full gross plate length.
            # The positive edge normal result is a tension intensity, kN/mm.
            pull = (p + dp) / width + 6000 * (abs(m) + dm) / width**2
            shear = abs(v) + dv
            peak = _envelope(pull)
            case, row, face = peak
            cuts.append(
                {
                    **key,
                    "width_mm": width,
                    "pull_case": keys[case],
                    "row": idx[row],
                    "face": ("bottom", "top")[face],
                    "z_m": z[idx[row], face],
                    "P_centre_kN": p[peak],
                    "P_radius_kN": dp[peak],
                    "M_centre_kNm": m[peak],
                    "M_radius_kNm": dm[peak],
                    "peak_edge_kN_mm": pull[peak],
                    "shear_case": keys[_envelope(shear)[0]],
                    "peak_abs_V_kN": shear.max(),
                    "web_shear_index": shear.max()
                    / (0.9 * stud.expected(width) / stud.h.RY),
                }
            )
            if level == 1:
                for depth, pitch in ANCHORS:
                    base.append(
                        _anchor(
                            key,
                            keys,
                            width,
                            c[:, idx[0], 0],
                            r[:, idx[0], 0],
                            depth,
                            pitch,
                        )
                    )
        for depth, pitch in ANCHORS:
            trial = [
                x for x in base if x["embed_mm"] == depth and x["pitch_mm"] == pitch
            ]
            worst = max(trial, key=lambda x: x["steel_interaction"])
            peak = max(cuts, key=lambda x: x["web_shear_index"])
            yield (
                {
                    "layout": name,
                    "action": group,
                    "embed_mm": depth,
                    "pitch_mm": pitch,
                    "cases": len(keys),
                    "panels": len(cuts),
                    "base_piers": len(trial),
                    "over_steel_ceiling": sum(
                        int(x["steel_interaction"] > 1) for x in trial
                    ),
                    "critical_base": worst["pier"],
                    "case": worst["case"],
                    "steel_interaction": worst["steel_interaction"],
                    "web_shear_index": peak["web_shear_index"],
                    "critical_web": peak["pier"],
                    "max_edge_kN_mm": max(x["peak_edge_kN_mm"] for x in cuts),
                    "status": "OPEN",
                },
                trial,
                cuts if (depth, pitch) == ANCHORS[0] else [],
            )


def build(study: Path, out: Path, *,net45=False):
    """Verify the seven receipts and export postprocessing tables, no solver.
    [REF docs/validation/CHS457_PLATE.md]
    """
    study, out = Path(study), Path(out)
    require(
        all(
            not out.resolve().is_relative_to((study / s).resolve())
            for s in ("Run", "Walls", "Modes")
        ),
        "separate output",
    )
    index = rows(study / "Walls/Index.csv")
    require([r["layout"] for r in index] == list(NAMES), "M0–M6 required")
    summary, base, cuts = [], [], []
    for info in index:
        for row, anchors, web in _layout(study, info,net45=net45):
            summary.append(row)
            base.extend(anchors)
            cuts.extend(web)
    require(
        len(cuts) == 7 * 7 * 225 and len(base) == 7 * 7 * 9 * len(ANCHORS), "coverage"
    )
    save(out / "Summary.csv", summary)
    save(out / "Cuts.csv", cuts)
    save(out / "Anchorage.csv", base)
    save(
        out / "Connectors.csv",
        (
            connector(w, 2300 if w < 6000 else 3800, p)
            for w in (2000, 4000, 6000)
            for p in (480, 220, 175, 150)
        ),
    )
    save(out / "Qi.csv", qi_replay())
    save(out / "Development.csv", development())
    return summary
