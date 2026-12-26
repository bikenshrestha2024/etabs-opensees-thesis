"""M45 only, common RC pier schedules for M0–M6. [REF docs/validation/CHS457_WALL_BARS.md]"""

from math import isclose, sqrt

import numpy as np

from components.nbc105 import chs457_horizontal as h
from components.nbc105 import chs457_vertical as v
from components.nbc105.p28_linear import NAMES, require, rows, save

GRADE = 45
BANDS = ((1, 5), (6, 13), (14, 25))


def _low_end(data, above):
    # 400 mm end zone. Two supplemental bars per leaf at mid-thickness
    # between the inner and outer rows. No splice or opening trim credit.
    for trial in v._menu(2000, GRADE):
        practical, area, ratio, db, spacing, cage = trial
        if cage[1:3] != (4, 32) or ratio < above[2]:
            continue
        extra = 4 * v.rc.bar_area(16)
        edge = cage[0] + extra
        choice = (
            practical,
            area + 2 * extra,
            ratio,
            db,
            spacing,
            (edge, *cage[1:], 16),
        )
        require(
            edge <= 0.06 * 400 * h.NET and h.NET / 4 - cage[4] - (32 + 16) / 2 >= 32,
            "mixed cage fit",
        )
        if max(v._resistance(2000, choice, data, GRADE)) <= 0.98:
            return choice
    raise ValueError("lower short pier N–M trial exhausted")


def _select(positions, labels, d, z):
    x = d[:, [g != "IS_INITIAL" for g, key in labels]]
    selected = {}
    for L in h.LENGTHS:
        above = None
        for start, last in reversed(BANDS):
            ids = np.concatenate(
                [
                    p
                    for l, length, p in positions.values()
                    if start <= l <= last and length == L
                ]
            )
            data = x[:, :, ids].reshape(-1, 5)
            joint = 0
            if start > 1:
                prev = [
                    p[-1]
                    for l, length, p in positions.values()
                    if l == start - 1 and length == L
                ]
                require(np.allclose(z[prev, 1], (start - 1) * 3.8), "wrong transition")
                joint = v._demand(L, x[:, :, prev, 1].reshape(-1, 5))[0].max()
            if (L, start) == (2000, 1):
                choice = _low_end(data, above)
            else:
                choice = v._select(L, data, above, joint, GRADE)
            above = choice
            selected[L, start] = choice, joint
    return selected


def _shear(pos, labels, d, z, L, index, name, action, pier):
    cases = [i for i, (g, k) in enumerate(labels) if g == action]
    shear = d[NAMES.index(name), :, :, :, 2][cases][:, pos]
    j, loc, face = np.unravel_index(np.argmax(shear), shear.shape)
    force = shear[j, loc, face]
    source = index[name, pier, action]
    limit = 0.62 * sqrt(GRADE)
    gross = 1000 * force / (0.8 * L * h.GROSS)
    net = gross * h.GROSS / h.NET
    require(
        isclose(gross, float(source["gross_MPa"]), abs_tol=1e-7)
        and float(source["L_mm"]) == L
        and isclose(limit, float(source["saved_limit_MPa"])),
        "wrong M45 shear record",
    )
    bonded = float(source["rc_net_MPa"])
    a = h._required(L, force, h.GROSS, GRADE)
    b = h._required(L, force, h.NET, GRADE)
    c = h._required(L, bonded * h.NET * 0.8 * L / 1000, h.NET, GRADE)
    # The steel-only reserve at a section limit is a lower bound on the
    # proposed provision. It cannot cure a concrete section exceedance.
    provision = max(
        a or 0,
        b or 0,
        c or 0,
        1e6 * force / (0.87 * 500 * 0.8 * L) if None in (a, b, c) else 0,
    )
    return {
        "shear_case": labels[cases[j]][1],
        "shear_z_m": z[pos[loc], face],
        "shear_face": ("bottom", "top")[face],
        "V_total_kN": force,
        "gross_index": gross / limit,
        "net_index": net / limit,
        "bonded_RC_index": bonded / limit,
        "gross_mm2_m": a,
        "net_mm2_m": b,
        "bonded_mm2_m": c,
        "trial_mm2_m": provision,
        "section": "GROSS LIMIT"
        if a is None
        else "TRANSFER REQUIRED"
        if b is None
        else "BONDED LIMIT"
        if c is None
        else "BELOW LIMIT",
    }


def _bands(selected, checks):
    diameter = h._diameter(
        max(r["trial_mm2_m"] for r in checks if r["action"] != "IS_INITIAL")
    )
    marks = {}
    for L in h.LENGTHS:
        keep = 0
        for start, last in reversed(BANDS):
            choice, interface = selected[L, start]
            rod = v._bars(L, start, choice, GRADE)
            extra = choice[-1][9:]
            shear = max(
                (
                    r
                    for r in checks
                    if r["length_mm"] == L
                    and start <= r["storey"] <= last
                    and r["action"] != "IS_INITIAL"
                ),
                key=lambda r: (r["trial_mm2_m"], r["V_total_kN"]),
            )
            pitch, area = h._bar(max(keep, shear["trial_mm2_m"]), diameter)
            keep = area
            require(
                pitch <= min(0.2 * L, 450, 3 * h.NET) and interface <= choice[1],
                "transition or pitch",
            )
            marks[L, start] = dict(
                **{**rod, "to_storey": last},
                extra_each_end=4 if extra else 0,
                extra_mm=extra[0] if extra else 0,
                interface_mm2=interface,
                horizontal_mm=diameter,
                horizontal_pitch_mm=pitch,
                both_faces_mm2_m=area,
                governing_web=shear["layout"],
                web_storey=shear["storey"],
                web_case=shear["shear_case"],
                web_basis=shear["section"],
            )
    return marks


def _openings(schedule):
    all_trim = list(
        h._openings(
            [
                dict(r, vertical_mm=r["web_mm"], vertical_pitch_mm=r["spacing_mm"])
                for r in schedule
            ]
        )
    )
    # Continuous vertical replacement steel, carried through all storeys.
    n = max(r["vertical_extra_25_per_edge_face"] for r in all_trim)
    # Increase the trim spacing where the denser M45 vertical web leaves
    # less than 4% total in the gross strip. Keep the opening fixed and
    # check the two projecting jamb strips fit in a 2 m end pier.
    base_ratio = max(r["web_ratio"] for r in schedule)
    pitch = next((p for p in range(50, 105, 5)
                 if base_ratio + 2*n*v.rc.bar_area(25)/((100+p*(n-1))*h.GROSS) <= .04), None)
    require(pitch is not None, "jamb trim density")
    width = 100 + pitch * (n - 1)
    require(
        width <= 1000
        and max(r["web_ratio"] for r in schedule)
        + 2 * n * v.rc.bar_area(25) / (width * h.GROSS)
        <= 0.04,
        "jamb strip",
    )
    for r in all_trim:
        nh = r["horizontal_extra_25_per_edge_face"]
        require(100 + 50 * (nh - 1) <= 1500, "head strip")
        yield dict(
            r,
            jamb_full_height_25_each_face=n,
            jamb_strip_mm=width,
            jamb_pitch_mm=pitch,
            head_sill_25_each_face=nh,
            head_strip_mm=100 + 50 * (nh - 1),
        )


def build(study, *,net45=False):
    """Read all 46 cases, return schedule and separate diagnostics. [REF docs/validation/CHS457_WALL_BARS.md]"""
    names, z, labels, d = v._load(study, GRADE,net45=net45)
    positions = v._inventory(names, z)
    selected = _select(positions, labels, d, z)
    records = rows(study / "Modes/WallChecks.csv")
    index = {(r["layout"], r["pier"], r["action"]): r for r in records}
    require(len(index) == len(records) == 11025, "pier shear coverage")
    tables = {key: [] for key in ("Bands", "Schedule", "Checks", "Summary", "Openings")}
    checks = tables["Checks"]
    for pier, (level, L, pos) in sorted(positions.items(), key=lambda p: p[1][0]):
        start = next(a for a, b in BANDS if a <= level <= b)
        for r in v._checks(pos, L, selected[L, start][0], labels, d, z, GRADE):
            shear = _shear(pos, labels, d, z, L, index, r["layout"], r["action"], pier)
            checks.append(
                dict(pier=pier, storey=level, length_mm=L, start=start, **r, **shear)
            )
    bands = _bands(selected, checks)
    tables["Bands"] = [bands[k] for k in sorted(bands)]
    triggered = {}
    per_pier = {}
    for r in checks:
        bar = bands[r["length_mm"], r["start"]]
        r["web_provision_index"] = r["trial_mm2_m"] / bar["both_faces_mm2_m"]
        if r["action"] != "IS_INITIAL":
            per_pier.setdefault(r["pier"], []).append(r)
    for pier, group in per_pier.items():
        worst = max(group, key=lambda r: r["peak"])
        largest = max(group, key=lambda r: r["gross_index"])
        L = worst["length_mm"]
        stress = max(r["edge_stress_MPa"] for r in group)
        stack = pier.split("_Z")[0] + pier.split("_")[-1]
        triggered[stack] = bool(
            stress > 0.2 * GRADE
            or (triggered.get(stack, False) and stress >= 0.15 * GRADE)
        )
        tables["Schedule"].append(
            dict(
                pier=pier,
                storey=worst["storey"],
                **bands[L, worst["start"]],
                edge_stress_MPa=stress,
                boundary_trigger=triggered[stack],
                joint_required_mm2=max(r["joint_required_mm2"] for r in group),
                **{
                    k: worst[k]
                    for k in ("controls", "layout", "action", "case", "peak")
                },
                shear_layout=largest["layout"],
                shear_case=largest["shear_case"],
                gross_index=largest["gross_index"],
                net_index=largest["net_index"],
                short_pier=L / h.GROSS < 4,
                release="OPEN",
            )
        )
    for name in NAMES:
        for action in h.STATES:
            group = [r for r in checks if r["layout"] == name and r["action"] == action]
            require(len(group) == 225, "incomplete pier group")
            largest = max(group, key=lambda r: r["gross_index"])
            fields = (
                "peak",
                "NM_peak",
                "joint_peak",
                "boundary_peak",
                "short_peak",
                "gross_index",
                "net_index",
                "bonded_RC_index",
                "web_provision_index",
            )
            tables["Summary"].append(
                dict(
                    layout=name,
                    action=action,
                    positions=len(group),
                    **{k: max(r[k] for r in group) for k in fields},
                    **{
                        k + "_over": sum(r[k] > 1 for r in group)
                        for k in (
                            "peak",
                            "gross_index",
                            "net_index",
                            "bonded_RC_index",
                            "web_provision_index",
                        )
                    },
                    shear_pier=largest["pier"],
                    shear_case=largest["shear_case"],
                    release="OPEN",
                )
            )
    tables["Openings"] = list(_openings(tables["Schedule"]))
    for key, items in tables.items():
        save(
            study / "WallBars" / (key + ".csv"),
            (
                {
                    k: (
                        "OUTSIDE_CURVE"
                        if isinstance(x, float) and not np.isfinite(x)
                        else x
                    )
                    for k, x in r.items()
                }
                for r in items
            ),
        )
    return tables
