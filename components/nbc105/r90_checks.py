"""Retained R90 reinforcement and independent linear sensitivities.
[REF docs/validation/R90_FIXED_SECTIONS.md]
"""

import collections
import csv
import math
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from components.model import core_review as core
from components.nbc105 import rc_section_design as rc
from components.sections import retained_fvd
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


@lru_cache(None)
def options(size, fy):
    """Generate column trial curves. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    from components.nbc105.size480_cages import transfer_options

    return [
        (
            area,
            label,
            rc.interaction(
                size,
                size,
                [(size / 2 + y, rc.bar_area(2 * r)) for x, y, r in pts],
                45,
                fy,
            ),
            gap,
        )
        for area, label, pts, curve, gap in transfer_options(size)
    ]


def attempts(a, payload, *, factor=core.AMPLIFICATION, faces=None):
    """Replay flagged elements. Only the default 2.75 represents the full screen. [REF NBC 105:2025 Annex B §6.2 p.94]"""
    from components.nonlinear_time_history.designed_reinforcement import beam_bars

    ids = [i for i, k in enumerate(a.names) if k.startswith("ESM_ULS_") or i == 0]
    act = SimpleNamespace(
        frame_g=a.frame_g[ids],
        frame_e=a.frame_e[ids] * (factor / core.AMPLIFICATION),
        signed=np.array(a.signed)[ids],
    )
    if faces is None:
        faces = core._beam_cuts(payload)
    groups = collections.defaultdict(list)
    for i, b in enumerate(a.frames):
        j = int(b["tag"]) - FRAME_SOLVER_TAG_BASE
        if b["category"] == "BEAM" and j not in faces:
            continue
        if (b["category"] == "BEAM" and b["section"] != "Beam 480*1000") or (
            b["category"] == "COLUMN"
            and b["section"] not in {"Col 1100*1100", "Col 1250*1250"}
        ):
            raise ValueError("Check the retained sections")
        v, _, _ = core.amplified_vectors(act, i, faces.get(j, (0.0, 1.0)))
        groups[b["category"], b["object"], b["section"]].extend(v)
    result = []
    for (family, member, section), vs in groups.items():
        v = np.array(vs)
        row = {
            "layout": a.selection["layout"],
            "family": family,
            "member": member,
            "section": section,
            "tension_kN": round(v[:, 0].max(), 3),
        }
        for fy in (500, 550):
            if family == "COLUMN":
                size = int(section.split("*")[-1])
                checks = []
                for area, label, curve, gap in options(size, fy):
                    u = rc.column_use(
                        SimpleNamespace(area=area),
                        -v[:, 0],
                        v[:, 1],
                        v[:, 2],
                        size=size,
                        edge=56,
                        fck=45,
                        fy=fy,
                        height_mm=3800,
                        curve=curve,
                    )
                    checks.append((max(u), label))
            else:
                checks = []
                for n, db in [(12, 32), (14, 32), (10, 36), (12, 36)]:
                    if (
                        n * rc.bar_area(db) > 0.025 * 480 * 1000
                        or (480 - 82 - n / 2 * db) / (n / 2 - 1) < db
                    ):
                        continue
                    bar = rc.Face(n, db, 2)
                    bars = beam_bars(480, 1000, [n, db, 2], [n, db, 2], [2, 16], 41)
                    weak = rc.interaction(
                        1000, 480, [(240 + y, w) for y, _, w in bars], 45, fy
                    )
                    strong = rc.beam_curve(480, 1000, bar, bar, 41, 45, fy)
                    u = rc.use(
                        abs(v[:, 1]), rc.moment_capacity(strong, -v[:, 0])
                    ) + rc.use(abs(v[:, 2]), rc.moment_capacity(weak, -v[:, 0]))
                    checks.append((max(u), f"{n} D{db} each face"))
            use, label = min(checks)
            row[f"trial_{fy}"] = label
            row[f"use_{fy}"] = float(use)
        result.append(row)
    return result


def shear_rows(layout, actions, beams):
    """ULS tension in any combination fixes the pier limit across methods.
    [REF IS 16700:2023 §8.5.8 p.13, IS 456 Table 20; docs/validation/R90_FIXED_SECTIONS.md]
    """
    from components.nbc105.reinforcement_design import core_limits

    spans = {b["beam"]: b for b in beams}
    members = collections.defaultdict(list)
    for at, w in enumerate(actions.walls):
        members[w["kind"], w["member"]].append(at)
    if len(members) != 325 or len(spans) != 100:
        raise ValueError("Incomplete R90 wall cut set")
    names = actions.names
    uls = [
        i
        for i, n in enumerate(names)
        if n == "ULS_GRAVITY" or n.startswith("MRSM_ULS_")
    ]
    full = [i for i, n in enumerate(names) if "_SLS_" not in n]
    for (kind, key), indices in members.items():
        w = actions.walls[indices[0]]
        beam = kind == "COUPLING_BEAM"
        g, e = actions.wall_g[:, indices], actions.wall_e[:, indices]
        axial = (
            None if beam else float((-g[uls, ..., 0] - np.abs(e[uls, ..., 0])).min())
        )
        shear = (np.abs(g[..., 1]) + np.abs(e[..., 1])).max(axis=(1, 2))
        width = 1000 * float(w["thickness_m"])
        height = 1000 * (
            float(w["z_high_m"]) - float(w["z_low_m"]) if beam else float(w["length_m"])
        )
        depth = 0.8 * height
        if beam:
            angle = math.radians(spans[key]["diagonal_angle_deg"])
            depth = (height + 1000 * float(w["length_m"]) * math.tan(angle)) / 2
        limit = core_limits(
            fck=float(w["material"].removeprefix("M")),
            width=width,
            depth=height,
            force=float(shear.max()),
            axial_min=axial,
            wall_length=None if beam else height,
        )["is_limit_MPa"]
        # Keep the governing selection distinct from a comparison including ESM.
        all_tension = (
            not beam and (-g[full, ..., 0] - np.abs(e[full, ..., 0])).min() < 0
        )
        strict = limit / 2 if all_tension and axial >= 0 else limit
        ceiling = limit * width * depth / 1000
        for method, state, count in (
            ("Gravity", "ULS", 1),
            ("ESM", "ULS", 8),
            ("MRSM", "ULS", 8),
            ("ESM", "SLS", 4),
            ("MRSM", "SLS", 4),
        ):
            picks = [
                i
                for i, n in enumerate(names)
                if (
                    n == "ULS_GRAVITY"
                    if method == "Gravity"
                    else n.startswith(f"{method}_{state}_")
                )
            ]
            if len(picks) != count or not np.isfinite(shear).all():
                raise ValueError("Incomplete or invalid shear records")
            i = max(picks, key=shear.__getitem__)
            ratio = shear[i] / ceiling
            yield {
                "layout": layout,
                "state": state,
                "method": method,
                "kind": kind,
                "member": key,
                "pair": names[i],
                "V_kN": shear[i],
                "d_mm": depth,
                "limit_MPa": limit,
                "gross_beam_or_pier_use": ratio * depth / height if beam else ratio,
                "all_uls_tension_use": ratio * limit / strict,
                "depth_use": ratio,
                "drop_pct": 100 * (1 - 1 / ratio) if ratio > 1 else 0.0,
            }


def at_same_end(actions, beam, angle, area):
    """Match shear, equivalent moment and axial envelopes at one end in one load pair.
    [REF NBC 105:2025 Annex A §5.5(2), printed pp. 78–79] [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    from components.nbc105.reinforcement_design import diagonal_forces

    at = next(i for i, v in enumerate(actions.walls) if v["member"] == beam["beam"])
    total = np.abs(actions.wall_g[:, at]) + np.abs(actions.wall_e[:, at])
    return float(
        rc.diagonal_steel_mm2(*diagonal_forces(total, beam["span_m"]), fy=500, angle_deg=angle).max()
        / area
    )


def replay(root, review, output):
    """Repeat the checks from verified linear records in a fresh folder.
    [REF docs/validation/R90_FIXED_SECTIONS.md]
    """
    from pathlib import Path

    from components.nbc105 import combination_checks as cc
    from components.nbc105 import reinforcement_design as rd
    from components.ui.opensees_studio_case import load_case

    def rows(name):
        with (review / name).open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    cases, trials = rows("Combinations.csv"), rows("TrialBars.csv")
    totals, shear, bars, factors = [], [], [], []
    for layout in (f"M{i}" for i in range(7)):
        case = load_case(root / layout)
        sel = retained_fvd.selection(case)
        if not sel:
            raise ValueError(f"Unrecognized layout {layout}")
        folders = {
            q["case"]: Path(q["file"]).parent
            for q in cases
            if q["layout"] == layout and q["status"] == "SOLVER_OUTPUT"
        }
        if len(folders) != 49 or not all(
            path.resolve().is_relative_to(case.root.resolve())
            for path in folders.values()
        ):
            raise ValueError(f"Check the 49 source folders for {layout}")
        actions = rd.Actions(folders)
        if len(actions.names) != 25 or actions.names[0] != "ULS_GRAVITY":
            raise ValueError("Incomplete signed pairs")
        walls = rd.design_walls(actions)
        chosen = rd.design_coupling_beams(actions, walls)
        if (
            len(walls) != 225
            or len(chosen) != 100
            or any(b["reason"] or not np.isfinite(b["use"]) for b in chosen)
        ):
            raise ValueError("Missing walls or an unresolved diagonal group")
        individual = cc._coupling_beams(None, chosen, actions, None)
        for b, uses in zip(chosen, individual, strict=True):
            bars.append(
                {
                    "layout": layout,
                    "beam": b["beam"],
                    "interaction": b["use"],
                    "paired_case_max": float(max(uses)),
                    "same_end": at_same_end(
                        actions, b, b["diagonal_angle_deg"], b["diagonal_provided_mm2"]
                    ),
                    "required": int(b["diagonals_required"]),
                }
            )
        shear.extend(shear_rows(layout, actions, chosen))
        flagged = {
            (q["family"], q["member"])
            for q in trials
            if q["layout"] == layout and q["method"] == "ESM" and q["result"] == "FLAG"
        }
        indices = [
            i
            for i, q in enumerate(actions.frames)
            if (q["category"], q["object"]) in flagged
        ]
        actions.frames = [actions.frames[i] for i in indices]
        actions.frame_g, actions.frame_e = (
            actions.frame_g[:, indices],
            actions.frame_e[:, indices],
        )
        actions.selection = sel
        faces = core._beam_cuts(case.payload)
        for multiplier in (1.0, 1.375, 2.0, core.AMPLIFICATION):
            attempts_here = attempts(
                actions, case.payload, factor=multiplier, faces=faces
            )
            factors.extend(dict(factor=multiplier, **v) for v in attempts_here)
        if len(attempts_here) != len(flagged):
            raise ValueError("Unmatched Annex B members")
        totals.extend(attempts_here)
        print(layout, "checked", flush=True)
    if len(bars) != 700 or len(shear) != 11375 or len(totals) != 46:
        raise ValueError("Wrong review inventory. Use the retained R90 snapshot.")
    output.mkdir(parents=True, exist_ok=False)
    for name, values in [
        ("AnnexBTrials", totals),
        ("BraceFactors", factors),
        ("ShearBounds", list(sensitivity_bounds(shear))),
        ("ShearChecks", shear),
        ("Interactions", bars),
    ]:
        with (output / (name + ".csv")).open("x", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=values[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(values)


def sensitivity_bounds(shear):
    """Even full section depth is only an upper bound, not a design.
    [REF docs/validation/R90_HISTORY_LINKS.md]
    """
    groups = collections.defaultdict(list)
    for row in shear:
        gross = float(row["gross_beam_or_pier_use"])
        # Pier screen uses d = 0.8L. Beam gross ratio already uses full height.
        if row["kind"] == "PIER":
            gross *= 0.8
        groups[row["layout"], row["method"], row["state"], row["kind"]].append(
            (gross, row["member"], float(row["depth_use"]))
        )
    for (layout, method, state, kind), values in sorted(groups.items()):
        peak, worst, _ = max(values)
        yield dict(
            layout=layout,
            method=method,
            state=state,
            kind=kind,
            checked=len(values),
            flagged=sum(v[2] > 1 for v in values),
            over_gross=sum(v[0] > 1 for v in values),
            gross_peak=peak,
            worst=worst,
            minimum_drop_pct=100 * max(0, 1 - 1 / peak) if peak else 0,
        )


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "review", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    replay(args.root.resolve(), args.review.resolve(), args.output.resolve())
