"""Collect the evidence for replacing outrigger braces with fluid viscous dampers.

[REF docs/source/components/sections/fvd_replacement_review.py.md]
Three questions need an engineer: losing the braces, the beam-midpoint joint and the damper
ratings. This module calculates the evidence and leaves every decision blank.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from components.inputs.output_contract import atomic_json

DECISION = dict(decision="", reviewer="", date="", basis="")
QUESTIONS = ("Replace the steel braces with dampers", "Beam-midpoint joint", "Damper force and stroke rating")
LEG = dict(size_mm=350.0, wall_mm=16.0, fy_MPa=345.0, E_MPa=210000.0)
BEAM = dict(width_mm=600.0, depth_mm=800.0, cover_mm=25.0, tie_mm=12.0)
SPAN_M = 6.0


def bending_strength(bars, diameter_mm, fy_MPa, fc_MPa):
    """Nominal strength of one tension face in kN m, rectangular stress block, compression bars ignored.

    [REF ACI 318-19 §22.2]
    """
    area = bars * math.pi * diameter_mm ** 2 / 4
    block = area * fy_MPa / (0.85 * fc_MPa * BEAM["width_mm"])
    depth = BEAM["depth_mm"] - BEAM["cover_mm"] - BEAM["tie_mm"] - diameter_mm / 2
    return area * fy_MPa * (depth - block / 2) / 1e6, area


def joint_rows(screen, cages):
    """Compare each layout's recorded joint forces with every beam cage on file.

    Pull is resisted by all bars over two beam halves only if the slab and both spans act together,
    so the one-face and whole-cage values bracket it. [REF tools/kobe_recovery/apex_capacity.py.md]
    """
    pull, lift = screen["peak_horizontal_kN"], screen["peak_vertical_kN"]
    rows = []
    for name, cage in cages.items():
        moment, area = bending_strength(cage["bars_per_face"], cage["diameter_mm"], cage["fy_MPa"], cage["fc_MPa"])
        whole = cage["total_bars"] * math.pi * cage["diameter_mm"] ** 2 / 4 * cage["fy_MPa"] / 1000
        rows.append(dict(
            layout=screen["layout"], cage=name, joint_pull_kN=pull, joint_lift_kN=lift, face_yield_kN=area * cage["fy_MPa"] / 1000,
            cage_yield_kN=whole, pull_over_face=pull / (area * cage["fy_MPa"] / 1000), pull_over_cage=pull / whole,
            half_pull_over_cage=pull / 2 / whole, moment_pinned_kNm=lift * SPAN_M / 4, moment_fixed_kNm=lift * SPAN_M / 8,
            bending_strength_kNm=moment, bending_ratio_pinned=lift * SPAN_M / 4 / moment,
            bending_ratio_fixed=lift * SPAN_M / 8 / moment))
    return rows


def rating_rows(review):
    """Force and stroke reserve of each sized Cd. Bounds and the 1.3 speed scenario are already inside.

    [REF tools/kobe_recovery/inverted_design.py.md]
    """
    from tools.kobe_recovery.diagonal_rating import ALLOWANCE, FORCE_LIMIT, STROKE_LIMIT

    rows = []
    for row in review["grid"]:
        rows.append(dict(layout=row["layout"], Cd=row["cd"], force_bound_kN=row["force"], force_speed_1_3_kN=row["reserve"],
                         force_limit_kN=FORCE_LIMIT, force_ratio=row["reserve"] / FORCE_LIMIT, stroke_with_allowance_mm=row["travel"],
                         stroke_speed_1_3_mm=1.3 * (row["travel"] - ALLOWANCE) + ALLOWANCE, stroke_limit_mm=STROKE_LIMIT,
                         within_limits=bool(row["eligible"]), proposed=row["cd"] == review["selected"]["Cd"]))
    return rows


def leg_check(force_kN, length_m=math.hypot(3.0, 3.8)):
    """Compression of a pinned leg made from the source 350 x 16 tube, damper body not modelled.

    [REF AISC 360-16 §E3] [REF NBC105-2025 Annex B §6.1.1, printed p. 93]
    """
    from components.nbc105.annex_b_steel_detailing import concentric_brace_slenderness

    b, t = LEG["size_mm"], LEG["wall_mm"]
    area = b * b - (b - 2 * t) ** 2
    radius = math.sqrt((b ** 4 - (b - 2 * t) ** 4) / 12 / area)
    slender = concentric_brace_slenderness(brace_type="Inverted V", brace_length_mm=1000 * length_m, effective_length_factor=1.0,
                                           radius_gyration_mm=radius, E_mpa=LEG["E_MPa"], fy_mpa=LEG["fy_MPa"])
    euler = math.pi ** 2 * LEG["E_MPa"] / slender["slenderness"] ** 2
    stress = 0.658 ** (LEG["fy_MPa"] / euler) * LEG["fy_MPa"] if LEG["fy_MPa"] / euler <= 2.25 else 0.877 * euler
    strength = 0.9 * stress * area / 1000
    return dict(length_m=length_m, area_mm2=area, slenderness=slender["slenderness"], slenderness_limit=slender["upper_inclusive"],
                design_compression_kN=strength, force_kN=force_kN, ratio=force_kN / strength)


def replacement_rows(sweep, storey):
    """Braced twin against the damped layout at one storey, both without and with the screened damping.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    pick = {(r["layout"], r["limit_state"], r["method"], r["axis"]): r for r in sweep if r["storey"] in (0, storey)}
    rows = []
    for damped, braced in (("M2", "M1"), ("M4", "M3"), ("M6", "M5")):
        for state in ("ULS", "SLS"):
            for method in ("ESM", "MRSM"):
                for axis in "XY":
                    a, b, bare = (pick[n, state, method, axis] for n in (damped, braced, "M0"))
                    after = a.get("damped_drift", a["drift"])
                    rows.append(dict(
                        layout=damped, braced_twin=braced, storey=storey, limit_state=state, method=method, axis=axis,
                        bare_drift=bare["drift"], braced_drift=b["drift"], braces_removed_drift=a["drift"], with_damping_drift=after,
                        change_percent=100 * (after / b["drift"] - 1), limit=a["limit"], limit_ratio=after / a["limit"],
                        added_damping_percent=a.get("added_damping_percent"),
                        couple_change_percent=100 * (a["outrigger_couple_MNm"] / b["outrigger_couple_MNm"] - 1)))
    return rows


def build(review, sweep, screens, cages, *, storey=13):
    """Assemble the evidence with blank decisions.

    [REF docs/source/components/sections/fvd_replacement_review.py.md]
    """
    ratings = rating_rows(review)
    chosen = [r for r in ratings if r["proposed"]]
    return dict(
        scope="EVIDENCE_FOR_ENGINEER_NOT_A_DECISION", identity=review["identity"], selected=review["selected"], storey=storey,
        replacement=replacement_rows(sweep, storey), joints=[row for s in screens for row in joint_rows(s, cages)],
        joint_missing=sorted({m for s in screens for m in s["missing"]}), ratings=ratings,
        leg=leg_check(max(r["force_speed_1_3_kN"] for r in chosen)), decisions={q: dict(DECISION) for q in QUESTIONS})


def report(data):
    """Readable summary with the open decisions at the end.

    [REF docs/source/components/sections/fvd_replacement_review.py.md]
    """
    pc = lambda v: f"{100 * v:.3f}"
    lines = ["# Damper replacement review", "", "Calculated evidence. The decisions at the end belong to the responsible engineer.", "",
             "## 1. Steel braces replaced by dampers", "", f"Outrigger at Storey {data['storey']}. Drift in percent.", "",
             "| Layout | State | Method | Axis | Bare M0 | Steel braces | Braces removed | With screened damping | Change from steel % | Limit |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['layout']} vs {r['braced_twin']} | {r['limit_state']} | {r['method']} | {r['axis']} | {pc(r['bare_drift'])} | "
              f"{pc(r['braced_drift'])} | {pc(r['braces_removed_drift'])} | {pc(r['with_damping_drift'])} | {r['change_percent']:+.1f} | "
              f"{pc(r['limit'])} |" for r in data["replacement"]]
    lines += ["", "A viscous damper has no static stiffness, so the equivalent static method shows the full loss.", "",
              "## 2. Beam-midpoint joint", "",
              "| Layout | Beam cage | Pull kN | One face yields kN | Whole cage yields kN | Pull / whole cage | Lift kN | Bending ratio pinned | fixed |",
              "|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['layout']} | {r['cage']} | {r['joint_pull_kN']:.0f} | {r['face_yield_kN']:.0f} | {r['cage_yield_kN']:.0f} | "
              f"{r['pull_over_cage']:.2f} | {r['joint_lift_kN']:.0f} | {r['bending_ratio_pinned']:.2f} | {r['bending_ratio_fixed']:.2f} |"
              for r in data["joints"]]
    lines += ["", "Gravity and frame actions act at the same time and are not in these ratios. Still missing:", ""]
    lines += [f"- {m}" for m in data["joint_missing"]]
    lines += ["", "## 3. Damper ratings", "", "| Layout | Cd | Force bound kN | At 1.3 speed kN | Limit kN | Stroke mm | At 1.3 mm | Limit mm | Within |",
              "|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['layout']} | {r['Cd']:g}{' (proposed)' if r['proposed'] else ''} | {r['force_bound_kN']:.0f} | {r['force_speed_1_3_kN']:.0f} | "
              f"{r['force_limit_kN']:.0f} | {r['stroke_with_allowance_mm']:.1f} | {r['stroke_speed_1_3_mm']:.1f} | {r['stroke_limit_mm']:.0f} | "
              f"{'yes' if r['within_limits'] else 'NO'} |" for r in data["ratings"]]
    leg = data["leg"]
    lines += ["", f"Leg tube 350 x 16, {leg['length_m']:.2f} m. Slenderness {leg['slenderness']:.0f} (limit {leg['slenderness_limit']:.0f}), "
              f"design compression {leg['design_compression_kN']:.0f} kN, ratio {leg['ratio']:.2f}. The damper body and clevis need the maker's data.",
              "", "## Decisions", "", "| Question | Decision | Reviewer | Date | Basis |", "|---|---|---|---|---|"]
    lines += [f"| {q} | {d['decision']} | {d['reviewer']} | {d['date']} | {d['basis']} |" for q, d in data["decisions"].items()]
    return "\n".join(lines) + "\n"


def save(folder, data):
    """Write both files. An existing decision is kept, never written by the program.

    [REF docs/source/components/sections/fvd_replacement_review.py.md]
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "FVD_Replacement_Review.json"
    if path.is_file():
        old = json.loads(path.read_text(encoding="utf-8")).get("decisions", {})
        for question, fields in data["decisions"].items():
            fields.update({k: str(v) for k, v in old.get(question, {}).items() if k in fields})
    atomic_json(path, data)
    path.with_suffix(".md").write_text(report(data), encoding="utf-8")
    return path
