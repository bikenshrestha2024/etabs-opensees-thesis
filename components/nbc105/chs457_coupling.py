"""Screen common explicit coupling beam cages against recorded CHS457 face actions.
[REF docs/validation/CHS457_COUPLING.md]
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from components.nbc105 import chs406
from components.nbc105 import chs457_forces as forces
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file
from components.ui.p28_anchorage import envelopes, geometry

_ROOT = "Common480_SHS350x16_R84x15_P28"
_EPS = 1e-9


def _read(study, name, geometry=None, *, net45=False):
    root = study.parent / _ROOT
    info, _, _, case, current, files = forces.verify(root, study, name, geometry=geometry,net45=net45)
    path = forces.schedule(root, study, name)
    require(sha256_file(path) == info["reinforcement"], "coupling schedule identity")
    design = json.loads(path.read_bytes())
    identity_key = "model" if study.name == chs406.NET20 else "reference"
    require(
        design["model_sha256"] == info[identity_key]
        and design["steel_fy_MPa"] == 500
        and design["cover_mm"]["WALL"] == 40,
        "reinforcement identity",
    )
    actions, _, groups = forces._actions(
        root, study, name, case.payload, current, files
    )
    bars = {r["beam"]: r for r in design["coupling_beams"]}
    faces = {r["member"]: i for i, r in enumerate(actions.walls)}
    require(
        len(bars) == len(design["coupling_beams"]) == 100
        and bars.keys() == faces.keys(),
        "beam coverage",
    )
    keys = sorted(bars)
    for key in keys:
        r = bars[key]
        cut = actions.walls[faces[key]]
        require(
            cut["kind"] == "COUPLING_BEAM"
            and cut["material"] == "M45"
            and cut["axis"] == 0
            and cut["length_m"] == r["span_m"] == 2
            and cut["thickness_m"] == r["thickness_m"] == 0.6
            and math.isclose(cut["z_low_m"], r["z_m"])
            and math.isclose(cut["z_high_m"] - r["z_m"], 1.5)
            and list(cut["ends_m"]) == r["opening_m"]
            and r["fck_MPa"] == 45
            and r["seat_lengths_mm"] == [2000, 2000]
            and r["joined_wall_mm"] == [600, 600]
            and r["wall_bar_face_mm"] >= rd.wall_bar_face(design["walls"], cut)
            and math.isclose(
                r["diagonal_provided_mm2"],
                r["diagonal_bars"][0] * rc.bar_area(r["diagonal_bars"][1]),
            ),
            "beam dimensions or wall clearance",
        )
    idx = [faces[k] for k in keys]
    g, e = actions.wall_g[:, idx], actions.wall_e[:, idx]
    require(
        g.shape == e.shape == (46, 100, 2, 6)
        and np.isfinite(g).all()
        and np.isfinite(e).all()
        and (e >= 0).all(),
        "invalid face actions",
    )
    return [bars[k] for k in keys], actions.names, groups, g, e, info["trial"]


def _area(actions, angle):
    # Absolute components remain paired within the same face and case.
    return rc.diagonal_steel_mm2(
        *rd.diagonal_forces(np.abs(actions), 2.0), fy=500, angle_deg=angle
    )


def _options(r):
    # P28 is centred, with one diagonal per leaf. Keep clearance to wall bars as well as plate.
    for db in (16.0, 20.0, 25.0, 32.0):
        width = 286 - r["wall_bar_face_mm"] - 25 - max(25, db)
        for n in range(4, 37):
            if n * rc.bar_area(db) < r["diagonal_provided_mm2"] - 1e-6:
                continue
            for angle, across, _, w, h, ash, s, leg, sets in rc.diagonal_groups(
                db,
                n,
                width_limit=width,
                depth=1500,
                span=2000,
                fck=45,
                fy=500,
                steepest=13.5 if r["z_m"] > 93 else 33.0,
            ):
                yield n, db, math.degrees(angle), across, w, h, ash, s, leg, sets
    # Trial 2x8 and 2x9 D32 with three D16 hoops. Stagger the central hoop
    # by half a pitch. Extend the library's 500 mm rectangular search depth
    # only for these explicit arrangements. See the shared-row diagram in the guide.
    if r["z_m"] <= 93 and 286 - r["wall_bar_face_mm"] >= 25 + 128 + 32:
        for n, angle, h in ((16, 23.25, 512.0), (18, 21.5, 576.0)):
            ash = rc.link_area(50, 256, 208 * (h + 80), 128 * h, 45, 500)
            yield n, 32.0, angle, 2, 128.0, h, ash, 50.0, 256.0, 3


def _trial(r, actions):
    old = next(iter(envelopes(r)))
    old_detail = geometry(old)[0]
    choices = []
    for n, db, angle, across, w, h, ash, s, leg, sets in _options(r):
        provided = n * rc.bar_area(db)
        t = math.radians(angle)
        base = math.radians(old["angle_deg"])
        # Preserve both projected areas. A shallower diagonal with unchanged
        # area can lose shear strength despite improving the anchorage path.
        v_gain = provided * math.sin(t) / (r["diagonal_provided_mm2"] * math.sin(base))
        p_gain = provided * math.cos(t) / (r["diagonal_provided_mm2"] * math.cos(base))
        if (
            min(v_gain, p_gain) < 1 - _EPS
            or provided < r["diagonal_provided_mm2"] - 1e-6
            or leg > 300
            or ash > rc.bar_area(16)
            or s > min((w + 80) / 4, (h + 80) / 4, 8 * db, 100)
        ):
            continue
        use = float(_area(actions, angle).max()) / provided
        if use > 1:
            continue
        candidate = dict(
            r,
            diagonal_bars=[n, db],
            diagonal_columns=across,
            diagonal_angle_deg=angle,
            diagonal_cage_mm=[w, h],
            diagonal_hoops_mm=[16.0, s, sets],
            anchorage_mm=rd.diagonal_anchorage_mm(45, db),
            use=use,
        )
        cages = list(envelopes(candidate))
        m = geometry(cages[0])[0]
        # The inclined envelope extends past the longitudinal axis at the end.
        clearance = m["return_gap_mm"] - h / 2 * math.sin(t)
        half_height = abs(cages[0]["b"][2] - cages[0]["a"][2]) / 2 + h / (
            2 * math.cos(t)
        )
        if (
            m["geometry_flags"]
            or m["outer_gap_under_25"]
            or clearance < 25
            or half_height > 1875
        ):
            continue
        changed = (
            any(
                r[k] != candidate[k]
                for k in (
                    "diagonal_bars",
                    "diagonal_columns",
                    "diagonal_cage_mm",
                    "diagonal_hoops_mm",
                )
            )
            or abs(angle - old["angle_deg"]) > 1e-6
        )
        c = cages[0]
        choice = {
            "member": r["beam"],
            "storey": c["level"],
            "changed": int(changed),
            "baseline_count": old["n"],
            "baseline_db_mm": old["db"],
            "baseline_deg": old["angle_deg"],
            "baseline_wall_gap_mm": old["wall_bar_gap_mm"],
            "baseline_top_mm": old_detail["top_mm"],
            "count": n,
            "db_mm": db,
            "across": across,
            "deep": n // across,
            "angle_deg": angle,
            "provided_mm2": provided,
            "projected_shear_ratio": v_gain,
            "projected_axial_ratio": p_gain,
            "width_mm": w,
            "height_mm": h,
            "hoop_mm": 16,
            "spacing_mm": s,
            "Lepage_pitch_nominal": s / db * math.sqrt(500 / (60 * 6.894757293)),
            "Lepage_pitch_in_range": 2
            <= s / db * math.sqrt(500 / (60 * 6.894757293))
            <= 8,
            "sets": sets,
            "ash_mm2": ash,
            "hoop_area_mm2": rc.bar_area(16),
            "leg_mm": leg,
            "stagger_clear_mm": s / 2 - 16 if sets > 1 else s - 16,
            "anchor_mm": c["anchor_mm"],
            "plate_gap_mm": c["plate_gap_mm"],
            "wall_gap_mm": c["wall_bar_gap_mm"],
            "face_cover_mm": m["face_mm"],
            "roof_clear_mm": m["top_mm"],
            "base_clear_mm": m["bottom_mm"],
            "return_clear_mm": clearance,
            "half_height_mm": half_height,
            "peak_excluding_initial": use,
            "delta_diagonal_m3": 2 * (m["steel_m3"] - old_detail["steel_m3"]),
            "release": "TRIAL ONLY",
        }
        choices.append(((changed, provided, n, -angle), choice))
    require(bool(choices), f"No feasible diagonal trial at {r['beam']}")
    return min(choices, key=lambda c: c[0])[1]


def _peak(values, part):
    i, end = np.unravel_index(values[part].argmax(), values[part].shape)
    return int(part.start + i), int(end)


def _signed_row(name, r, label, vector, end, before, after):
    p, v, vo, t, m, mo = map(float, vector)
    return {
        "layout": name,
        "member": r["beam"],
        "case": label,
        "face": ("LEFT", "RIGHT")[end],
        "P_kN": p,
        "V_kN": v,
        "V_out_kN": vo,
        "T_kNm": t,
        "M_kNm": m,
        "M_out_kNm": mo,
        "V_equiv_kN": max(abs(v), 2 * abs(m) / r["span_m"]),
        "baseline": before,
        "trial_same_face": after,
    }


def build(study: Path, out: Path, *, geometry=None):
    """Read all seven archived layouts. Return the same tables written to out.
    [REF docs/validation/CHS457_COUPLING.md]
    """
    study, out = Path(study).resolve(), Path(out).resolve()
    require(
        out != study
        and not out.is_relative_to(study.parent / _ROOT)
        and (not out.is_relative_to(study) or out == study / "Coupling"),
        "separate output required",
    )
    data = [_read(study, name, geometry) for name in NAMES]
    bars, labels, groups = data[0][:3]
    require(
        all(item[:3] == data[0][:3] for item in data), "inconsistent common schedule"
    )
    # G is the signed state for static cases, or preload for spectra.
    # E is zero for static cases, or a nonnegative CQC component envelope.
    g, e = (np.stack([item[i] for item in data]) for i in (3, 4))
    demand = np.abs(g) + e
    include = np.ones(len(labels), dtype=bool)
    include[groups["IS_INITIAL"]] = False
    records = rows(study / "Forces" / "Coupling.csv")
    baseline = {(row["layout"], row["member"]): row for row in records}
    require(len(records) == len(baseline) == 700, "invalid comparison coverage")
    result = {"Schedule": [], "Checks": [], "Flags": [], "Summary": []}
    digests = {n: sha256_file(forces.schedule(study.parent / _ROOT, study, n)) for n in NAMES}
    for i, r in enumerate(bars):
        draw = _trial(r, demand[:, include, i])
        result["Schedule"].append(draw)
        previous = (
            _area(demand[:, :, i], r["diagonal_angle_deg"]) / r["diagonal_provided_mm2"]
        )
        trial = _area(demand[:, :, i], draw["angle_deg"]) / draw["provided_mm2"]
        require(np.all(trial <= previous + _EPS), "projected strength regression")
        for j, name in enumerate(NAMES):
            saved = baseline[(name, r["beam"])]
            item = {
                "layout": name,
                "member": r["beam"],
                "trial_sha256": data[j][-1],
                "design_sha256": digests[name],
            }
            for action, sl in groups.items():
                b, side = _peak(previous[j], sl)
                k, end = _peak(trial[j], sl)
                before = previous[j, b, side]
                require(
                    math.isclose(
                        before, float(saved[action]), abs_tol=1e-10, rel_tol=1e-10
                    )
                    and labels[b] == saved[action + "_case"],
                    "baseline mismatch",
                )
                item.update(
                    {
                        action + "_baseline": before,
                        action: trial[j, k, end],
                        action + "_case": labels[k],
                        action + "_face": ("LEFT", "RIGHT")[end],
                    }
                )
                if action == "ESM_ULS" and before > 1 + _EPS:
                    result["Flags"].append(
                        _signed_row(
                            name,
                            r,
                            labels[b],
                            g[j, b, i, side],
                            side,
                            before,
                            trial[j, b, side],
                        )
                    )
            result["Checks"].append(item)
    for name in NAMES:
        subset = [r for r in result["Checks"] if r["layout"] == name]
        for action, sl in groups.items():
            old = [r[action + "_baseline"] for r in subset]
            worst = max(subset, key=lambda r: r[action])
            result["Summary"].append(
                {
                    "layout": name,
                    "action": action,
                    "checked": len(subset),
                    "baseline_over": sum(v > 1 + _EPS for v in old),
                    "baseline_peak": max(old),
                    "trial_over": sum(r[action] > 1 + _EPS for r in subset),
                    "trial_peak": worst[action],
                    "member": worst["member"],
                    "case": worst[action + "_case"],
                    "face": worst[action + "_face"],
                    "basis": "absolute CQC component bound"
                    if action.startswith("MRSM")
                    else "signed",
                    "sizing": "separate initial stability"
                    if action == "IS_INITIAL"
                    else "included",
                    "release": "TRIAL ONLY",
                }
            )
    flagged={(r["layout"],r["member"]) for r in records if float(r["ESM_ULS"])>1+_EPS}
    require(len(result["Flags"])==len(flagged) and
            {(r["layout"],r["member"]) for r in result["Flags"]}==flagged,
            "unexpected baseline flags")
    if geometry is None:
        require(len(flagged)==6, "M45 archived flags changed")
    for title, table in result.items():
        save(out / (title + ".csv"), table)
    return result
