"""Design the CHS457 NET60 wall steel from recorded cuts, without plate strength.
[REF docs/validation/CHS457_VERTICAL.md]
"""

import json
from functools import cache

import numpy as np

from components.nbc105 import chs457_net, chs457_walls
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file
from components.nbc105.p28_move_members import _cases

_FY, _FC = 500, 60
_B, _NET = 600, 572


def _forces(study, info, grade=_FC, *, net45=False):
    n = info["layout"]
    run = study / "Run" / n
    _, identity = chs457_walls._identity(run, n,net45=net45)
    chs457_net.check_grade(json.loads((run / "Trial.json").read_bytes()), grade, net45=net45, study=run.parent.parent)
    require(
        info["model"] == identity,
        "wrong pier domain",
    )
    groups = _cases(json.loads((run / "complete.json").read_bytes())["inputs"])
    archive = study / "Walls" / n / "Signed.npz"
    require(sha256_file(archive) == info["archive_sha256"], "wrong pier cuts")
    with np.load(archive, allow_pickle=False) as x:
        require(
            x["actions"].shape == (36, 3, 375, 2, 6)
            and x["members"].shape == (375,)
            and x["z_m"].shape == (375, 2)
            and list(x["components"])
            == ["P_kN", "V_in_kN", "V_out_kN", "T_kNm", "M_in_kNm", "M_out_kNm"]
            and list(x["layers"]) == ["RC", "plate", "corner"]
            and list(x["faces"]) == ["bottom", "top"],
            "wrong cut convention",
        )
        static = dict(zip(x["cases"], x["actions"].sum(axis=1), strict=True))
        members = x["members"]
        heights = x["z_m"]
    folder = study / "Modes" / n
    modal = {}
    for r in rows(folder / "Audit.csv"):
        path = folder / (r["case"] + "_pier.npy")
        require(
            path.resolve().parent == folder.resolve()
            and r["case"] not in modal
            and r["layout"] == n
            and r["trial"] == identity
            and sha256_file(path) == r["file"],
            "wrong spectrum",
        )
        a = np.load(path, allow_pickle=False)
        require(a.shape == (4, 375, 2, 6) and np.min(a) >= 0, "invalid CQC cut")
        # Total was integrated in each signed mode before CQC.
        modal[r["case"]] = a[3]
    require(len(modal) == 12 and len(static) == 36, "missing actions")
    data = []
    labels = []
    for group, cases in groups.items():
        for key in cases:
            if group.startswith("MRSM"):
                g = static[key[:3] + "_preload"]
                e = modal[key]
            else:
                g = static[key]
                e = np.zeros_like(g)
            lo = -g[..., 0] - e[..., 0]
            hi = -g[..., 0] + e[..., 0]
            v, m, w = (np.abs(g[..., k]) + e[..., k] for k in (1, 4, 5))
            data.append(np.stack((lo, hi, v, m, w), axis=-1))
            labels.append((group.removesuffix("_bound"), str(key)))
    require(len(labels) == 46 and len(set(labels)) == 46, "incomplete design actions")
    return members, heights, labels, np.array(data)


def _load(study, grade=_FC, *,net45=False):
    index = rows(study / "Walls/Index.csv")
    require([r["layout"] for r in index] == list(NAMES), "layout coverage")
    blocks = []
    first = None
    for info in index:
        names, z, labels, d = _forces(study, info, grade,net45=net45)
        if first is None:
            first = names, z, labels
        require(
            np.array_equal(names, first[0])
            and np.array_equal(z, first[1])
            and labels == first[2]
            and np.isfinite(d).all(),
            "incompatible pier cuts",
        )
        blocks.append(d)
    return (*first, np.stack(blocks))


@cache
def _cages(L, grade=_FC):
    zone = L // 5
    cages = []
    # Keep each hoop within one concrete leaf, with 40 mm nominal cover.
    for db in (16, 20, 25, 32):
        for count in range(2, 22):
            area = 4 * count * rc.bar_area(db)
            if not 0.008 <= area / (_B * zone) <= 0.06:
                continue
            for tie in (12, 16, 20):
                for sv in (70, 60, 50):
                    offset = 40 + tie + db / 2
                    pitch = (zone - 2 * offset) / (count - 1)
                    h = max(_NET / 2 - 80, pitch + db + 2 * tie)
                    if pitch - db < max(25, db) or h > 300:
                        continue
                    ag = zone * _NET / 2
                    acc = (zone - 80) * (_NET / 2 - 80)
                    ash = max(0.18 * (ag / acc - 1), 0.05) * sv * h * grade / _FY
                    if rc.bar_area(tie) >= ash:
                        cages.append((area, count, db, pitch, offset, sv, tie, h, ash))
                        break
                else:
                    continue
                break
    return cages


@cache
def _menu(L, grade=_FC):
    # The gross web fraction counts two curtains. Boundary bars replace web bars within 0.2L at each end.
    candidates = []
    center = 3 * L // 5
    for db in (12, 16, 20, 25, 32):
        for spacing in (200, 150, 120, 100):
            if center % spacing or spacing - db < max(25, db):
                continue
            ratio = 2 * rc.bar_area(db) / (spacing * _B)
            if not 0.0025 <= ratio <= 0.04:
                continue
            web_area = ratio * center * _B
            for cage in _cages(L, grade):
                boundary_area = cage[0]
                rho = boundary_area / (_B * (L // 5))
                if rho < ratio:
                    continue
                total = web_area + 2 * boundary_area
                candidates.append((int(rho > 0.04), total, ratio, db, spacing, cage))
    return sorted(candidates)


@cache
def _curves(L, choice, grade=_FC):
    _, total, _, db, spacing, cage = choice
    _, count, size, pitch, offset, *_ = cage
    strong = []
    weak = []
    web_count = (3 * L // 5) // spacing
    for j in range(web_count):
        strong.append((L / 5 + (j + 0.5) * spacing, 2 * rc.bar_area(db)))
    for y in (100, _NET - 100):
        weak.append((y, web_count * rc.bar_area(db)))
    for j in range(count):
        x = offset + j * pitch
        for a in (x, L - x):
            strong.append((a, 4 * rc.bar_area(size)))
    for y in (offset, _NET / 2 - offset, _NET / 2 + offset, _NET - offset):
        weak.append((y, 2 * count * rc.bar_area(size)))
    # Optional symmetric pair inside each concrete leaf on a 4 by 4 cage.
    if len(cage) == 10:
        extra = rc.bar_area(cage[-1])
        require(count == 4 and L == 2000, "incompatible supplemental bars")
        for x in (offset + pitch, offset + 2 * pitch):
            for a in (x, L - x):
                strong.append((a, 2 * extra))
        for y in (_NET / 4, 3 * _NET / 4):
            weak.append((y, 4 * extra))
    require(
        all(abs(sum(a for x, a in layers) - total) < 1e-5 for layers in (strong, weak)),
        "bar count mismatch",
    )
    # Collapse the central void symmetrically only for weak-axis strength.
    return rc.interaction(_NET, L, strong, grade, _FY), rc.interaction(
        L, _NET, weak, grade, _FY
    )


def _short(area, steel, grade=_FC):
    return (0.4 * grade * (area - steel) + 0.67 * _FY * steel) / 1000


def _demand(L, data):
    lo, hi, v, m, w = data.T
    # [REF NBC105-2025 Annex A §5.7, p.80] Ag cancels for tau=V/(0.8Ag).
    joint = np.maximum(0, 0.92 / _FY * 1000 * (v / 0.8 - lo))
    boundary = np.maximum(0, 0.2 * hi + 1000 * m / (0.8 * L))
    gross = 1000 * hi / (_B * L) + 6e6 * (m / (_B * L**2) + w / (L * _B**2))
    return joint, boundary, gross


def _resistance(L, choice, data, grade=_FC):
    lo, hi, _, m, w = data.T
    curves = _curves(L, choice, grade)
    # Component bounds for one cut and spectrum case only. Check both axial limits.
    out = np.zeros(len(data))
    for axial in (lo, hi):
        strong, weak = (rc.moment_capacity(curve, axial) for curve in curves)
        out = np.maximum(out, rc.use(m, strong) + rc.use(w, weak))
    return out


def _select(L, data, above, interface, grade=_FC):
    joints, boundary, _ = _demand(L, data)
    # Carry the controlling cut immediately below each schedule transition into the upper band.
    joint = max(np.max(joints), interface)
    push = max(boundary)
    tension = -min(data[:, 0])
    compression = max(data[:, 1])
    checks = []
    for choice in _menu(L, grade):
        _, area, rho, _, _, cage = choice
        if above and (rho < above[2] or cage[0] < above[5][0]):
            continue
        end_cap = _short(_NET * L / 5, cage[0], grade)
        demand = max(
            joint / area,
            push / end_cap,
            compression / _short(_NET * L, area, grade),
            tension * 1000 / (0.87 * _FY * area),
        )
        if demand > 0.98:
            continue
        peak = max(_resistance(L, choice, data, grade))
        checks.append((peak, choice))
        if peak <= 0.98:
            return choice
    raise ValueError(
        f"no vertical cage for L={L}, best {min(checks, default=None)}, joint {joint},push {push}"
    )


def _inventory(names, z):
    selected = {}
    for name in sorted(set(names)):
        pos = np.flatnonzero(names == name)
        a, b = map(int, name.split("_X")[1].split("-"))
        length = 1000 * (b - a)
        level = round(z[pos[0], 0] / 3.8) + 1
        require(
            length in (2000, 4000, 6000)
            and len(pos) == (1 if length == 6000 else 2)
            and 1 <= level <= 25
            and np.isclose(z[pos[0], 0], (level - 1) * 3.8)
            and np.isclose(z[pos[-1], 1], level * 3.8)
            and (len(pos) == 1 or np.isclose(z[pos[0], 1], z[pos[1], 0])),
            "unexpected cut",
        )
        selected[str(name)] = (level, length, pos)
    from collections import Counter

    require(
        len(selected) == 225
        and Counter((level, length) for level, length, _ in selected.values())
        == {
            (level, length): count
            for level in range(1, 26)
            for length, count in ((2000, 4), (4000, 2), (6000, 3))
        },
        "pier inventory",
    )
    return selected


def _design(inventory, labels, d, z):
    selections = {}
    # IS initial amplification is a separate diagnostic, never a bar selector.
    idx = np.array([g != "IS_INITIAL" for g, k in labels])
    x = d[:, idx]
    for L in (2000, 4000, 6000):
        above = None
        for start in (21, 16, 11, 6, 1):
            pos = np.concatenate(
                [
                    ids
                    for level, length, ids in inventory.values()
                    if length == L and start <= level < start + 5
                ]
            )
            data = x[:, :, pos].reshape(-1, 5)
            across = np.flatnonzero(
                np.isclose(z[:, 1], (start - 1) * 3.8)
                & np.isin(
                    np.arange(len(z)),
                    [
                        i
                        for level, length, ids in inventory.values()
                        if length == L
                        for i in ids
                    ],
                )
            )
            interface = (
                0
                if not len(across)
                else np.max(_demand(L, x[:, :, across, 1].reshape(-1, 5))[0])
            )
            above = _select(L, data, above, interface)
            selections[L, start] = above
    return selections


def _bars(L, start, choice, grade=_FC):
    practical, area, ratio, db, pitch, cage = choice
    edge, count, diameter, edge_pitch, offset, sv, tie, h, ash = cage[:9]
    return {
        "length_mm": L,
        "from_storey": start,
        "to_storey": start + 4,
        "web_mm": db,
        "spacing_mm": pitch,
        "web_ratio": ratio,
        "web_per_face": (3 * L // 5) // pitch,
        "zone_mm": L // 5,
        "bars_each_end": 4 * count,
        "end_mm": diameter,
        "end_ratio": edge / (_B * L / 5),
        "over_practical_4pct": bool(practical),
        "end_pitch_mm": edge_pitch,
        "end_offset_mm": offset,
        "hoop_mm": tie,
        "hoop_pitch_mm": sv,
        "hoop_h_mm": h,
        "Ash_mm2": rc.bar_area(tie),
        "Ash_required_mm2": ash,
        "each_end_mm2": edge,
        "provided_mm2": area,
        "short_end_kN": _short(_NET * L / 5, edge, grade),
        "short_wall_kN": _short(_NET * L, area, grade),
    }


def _checks(rows_for_pier, L, choice, labels, d, z, grade=_FC):
    ids = rows_for_pier
    data = d[:, :, ids]
    flat = data.reshape(-1, 5)
    joint, push, gross = _demand(L, flat)
    nm = _resistance(L, choice, flat, grade)
    short = push / _short(_NET * L / 5, choice[5][0], grade)
    axial = np.maximum(flat[:, 1], 0) / _short(_NET * L, choice[1], grade)
    results = np.stack(
        (nm, short, joint / choice[1], axial, gross, joint, push), axis=1
    ).reshape((*data.shape[:-1], 7))
    for i, name in enumerate(NAMES):
        for group in dict.fromkeys(g for g, k in labels):
            cases = [j for j, (g, k) in enumerate(labels) if g == group]
            r = results[i, cases]
            key = np.unravel_index(np.argmax(r[..., :4]), r[..., :4].shape)
            j, location, face, criterion = map(int, key)
            lo, hi, v, m, w = data[i, cases[j], location, face]
            at = np.unravel_index(np.argmax(r[..., 5]), r[..., 5].shape)
            jp = data[i, cases[at[0]], at[1], at[2]]
            yield {
                "layout": name,
                "action": group,
                "bound": group.startswith("MRSM"),
                "case": labels[cases[j]][1],
                "face": ("bottom", "top")[face],
                "z_m": z[ids[location], face],
                "controls": ("N-M", "boundary", "joint", "short_wall")[criterion],
                "P_min_kN": lo,
                "P_max_kN": hi,
                "V_kN": v,
                "M_in_kNm": m,
                "M_out_kNm": w,
                "NM_peak": r[..., 0].max(),
                "boundary_peak": r[..., 1].max(),
                "joint_peak": r[..., 2].max(),
                "short_peak": r[..., 3].max(),
                "edge_stress_MPa": r[..., 4].max(),
                "joint_required_mm2": r[..., 5].max(),
                "joint_case": labels[cases[at[0]]][1],
                "joint_P_kN": jp[0],
                "joint_V_kN": jp[2],
                "joint_z_m": z[ids[at[1]], at[2]],
                "end_demand_kN": r[..., 6].max(),
                "peak": r[..., :4].max(),
                "release": "OPEN",
            }


def build(study, out):
    """Design a common schedule for the 225 pier positions from recorded cuts.
    [REF docs/validation/CHS457_VERTICAL.md]
    """
    names, z, labels, d = _load(study)
    positions = _inventory(names, z)
    design = _design(positions, labels, d, z)
    tables = {k: [] for k in ("Bands", "Schedule", "Checks", "Summary")}
    triggered = {}
    for (L, start), choice in sorted(design.items()):
        tables["Bands"].append(_bars(L, start, choice))
    for pier, (level, L, idx) in sorted(positions.items(), key=lambda p: p[1][0]):
        start = 1 + 5 * ((level - 1) // 5)
        choice = design[L, start]
        group = [{"pier": pier, **r} for r in _checks(idx, L, choice, labels, d, z)]
        use = [r for r in group if r["action"] != "IS_INITIAL"]
        peak = max(use, key=lambda r: r["peak"])
        stress = max(r["edge_stress_MPa"] for r in use)
        stack = pier.split("_Z")[0] + pier.split("_")[-1]
        triggered[stack] = bool(
            stress > 0.20 * _FC
            or (triggered.get(stack, False) and stress >= 0.15 * _FC)
        )
        tables["Schedule"].append(
            {
                "pier": pier,
                "storey": level,
                **_bars(L, start, choice),
                "edge_stress_MPa": stress,
                "boundary_trigger": triggered[stack],
                "joint_required_mm2": max(r["joint_required_mm2"] for r in use),
                "controls": peak["controls"],
                "layout": peak["layout"],
                "action": peak["action"],
                "case": peak["case"],
                "peak": peak["peak"],
                "short_pier": L / _B < 4,
                "release": "OPEN",
            }
        )
        tables["Checks"].extend(group)
    for n in NAMES:
        for action in dict.fromkeys(g for g, k in labels):
            data = [
                r for r in tables["Checks"] if (r["layout"], r["action"]) == (n, action)
            ]
            require(len(data) == 225, "missing pier")
            worst = max(data, key=lambda r: r["peak"])
            tables["Summary"].append(
                {
                    "layout": n,
                    "action": action,
                    "positions": len(data),
                    "over": sum(r["peak"] > 1 for r in data),
                    **{
                        k: max(r[k] for r in data)
                        for k in (
                            "peak",
                            "NM_peak",
                            "boundary_peak",
                            "joint_peak",
                            "short_peak",
                            "edge_stress_MPa",
                            "joint_required_mm2",
                            "end_demand_kN",
                        )
                    },
                    "pier": worst["pier"],
                    "case": worst["case"],
                    "controls": worst["controls"],
                    "release": "OPEN",
                }
            )
    require(
        all(r["peak"] <= 0.98 for r in tables["Schedule"]),
        "vertical design exceeded search target",
    )
    for key, content in tables.items():
        save(
            out / (key + ".csv"),
            (
                {
                    k: (
                        "OUTSIDE_CURVE"
                        if isinstance(v, float) and not np.isfinite(v)
                        else v
                    )
                    for k, v in row.items()
                }
                for row in content
            ),
        )
    return tables
