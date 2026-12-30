"""Check archived actions against offset and mirrored diagonal groups. No solver.
[REF docs/source/docs/validation/20261230_REVIEW56/diagonal56.py.md]
"""

import math
import os
import sys
from functools import cache
from pathlib import Path

for key in (
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "OMP_NUM_THREADS",
):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20261230_REVIEW55"))
import diagonal55 as prior
from coupling55 import L, archive, check, np, out, pd, rev
from diagonal55 import TOL, area, check_level
from wall56 import COVER, FCK, FY, FYV, HORIZ, PITCH, PLATE, SPACING, TIE, cage

q = out / "Study56/Review"
depths = (1500, 1600, 1700, 1800, 1900, 2000, 2100, 2200, 2300, 2400)
diameters = (8, 10, 12, *prior.BARS)
gap = 25
side_allowance = COVER + 10 + 12 + gap
span_width = 600 - 2 * side_allowance


def write(name, data):
    dst = q / f"Diagonal{name}56.csv"
    content = (
        pd.DataFrame(data)
        .to_csv(index=False, float_format="%.11g", lineterminator="\n")
        .encode()
    )
    if dst.exists():
        check(dst.read_bytes() == content, dst)
    else:
        with dst.open("xb") as stream:
            stream.write(content)
    print(dst.name, len(data))


def jamb(story):
    t = PLATE[story - 1]
    vertical = 22 if story <= 2 else 25
    row = cage(2000, t, vertical)
    leaf = row["leaf_mm"]
    clear = row["inner_row_mm"] - row["face_row_mm"] - vertical
    slot = clear - 2 * gap
    web = row["web_corridor_mm"]
    height = 3800 if story in (13, 25) else 4000
    # Keep both 1500 mm datum and 2 m width when reserving replacement bars.
    horiz = math.ceil((height - 1500) / SPACING)
    per = math.floor((web + gap) / (HORIZ + gap))
    layers = math.ceil(horiz / (2 * per))
    top = COVER + 10 + layers * (HORIZ + gap)
    edge = math.ceil(2000 / (55 if vertical == 22 else 75))
    check(leaf - 2 * COVER - HORIZ - 2 * TIE - 2 * vertical == clear, story)
    check(slot < 4 * (gap + 8) and PITCH - TIE == 29 and TIE == 16, story)
    return {
        "storey": story,
        "plate_mm": t,
        "leaf_mm": leaf,
        "vertical_mm": vertical,
        "face_centre_mm": row["face_row_mm"],
        "inside_centre_mm": row["inner_row_mm"],
        "web_lane_mm": web,
        "row_clear_mm": clear,
        "jamb_lane_mm": slot,
        "d25_row_clear_sensitivity_mm": clear - 2 * (25 - vertical),
        "tie_clear_mm": PITCH - TIE,
        "straight_mirrored_each_mm": (slot - gap) / 2,
        "span_4way_each_mm": (span_width - 3 * gap) / 4,
        "vertical_edge_bars_reference": edge,
        "edge_vertical_mm2": edge * area(vertical),
        "d25_per_edge": horiz,
        "trim_mm2": horiz * area(HORIZ),
        "d25_per_leaf_row": per,
        "trim_rows": layers,
        "reserve_mm": top,
        "storey_mm": height,
        "status": "Jamb rows and ties obstruct path",
    }


def recheck(jambs):
    frame = pd.read_csv(rev / "REVIEW_55" / "DiagonalLevels55.csv")
    check(len(frame) == 450, "Review 55 schedule")
    result = []
    for x in frame.itertuples():
        j = jambs[x.storey - 1]
        req = x.Ash_required_mm2 * FCK / x.fck_MPa * x.tie_credit_MPa / FYV
        check(
            math.isclose(
                req,
                x.pitch_mm
                * x.hoop_leg_mm
                * FCK
                / FYV
                * max(
                    0.05,
                    0.18
                    * (
                        (x.width_mm + 80)
                        * (x.stack_mm + 80)
                        / (x.width_mm * x.stack_mm)
                        - 1
                    ),
                ),
                rel_tol=1e-8,
            ),
            x.plan,
        )
        theta = math.radians(x.angle_deg) + TOL
        face = 1000 * math.tan(theta) + x.stack_mm / (2 * math.cos(theta))
        result.append(
            {
                "prior": x.plan,
                "storey": x.storey,
                "depth_mm": x.depth_mm,
                "old_plate_mm": x.plate_mm,
                "new_plate_mm": j["plate_mm"],
                "each_n": x.each_n,
                "db_mm": x.db_mm,
                "angle_deg": x.angle_deg,
                "hoop_mm": x.hoop_mm,
                "pitch_mm": x.pitch_mm,
                "pitch_core_limit_mm": x.pitch_core_max_mm,
                "width_mm": x.width_mm,
                "Ash_old_mm2": x.Ash_required_mm2,
                "Ash_50_415_mm2": req,
                "Ash_provided_mm2": x.Ash_provided_mm2,
                "Ash_ratio": req / x.Ash_provided_mm2,
                "new_web_margin_mm": j["web_lane_mm"] - x.width_mm,
                "new_jamb_margin_mm": j["jamb_lane_mm"] - x.width_mm,
                "new_trim_margin_mm": x.depth_mm / 2 - j["reserve_mm"] - face,
                "sample": x.sample,
                "independent": x.independent,
                "elastic": x.elastic,
                "box_ratio": x.box_ratio,
                "M_weak_old_kNm": x.diagonal_weak_M_kNm,
                "T_old_kNm": x.diagonal_T_kNm,
                "status": "Blocked at revised jamb",
            }
        )
    check(max(a["new_jamb_margin_mm"] for a in result) < 0, "prior clearance")
    return result


@cache
def angles(D, top, H, d, roof):
    edge = D / 2 - COVER if roof else (3800 - (max(depths) - min(depths)) / 2) / 2

    def tip(a):
        return 1000 * math.tan(a) + H / (2 * math.cos(a)) + 59.4 * d * math.sin(a)

    vals = []
    for lo, hi in prior.angles(D, top, H, d, roof):
        if tip(lo + TOL) > edge:
            continue
        if tip(hi + TOL) > edge:
            a, b = lo, hi
            for _ in range(30):
                mid = (a + b) / 2
                if tip(mid + TOL) <= edge:
                    a = mid
                else:
                    b = mid
            hi = a
        vals.append((lo, hi))
    return vals


def width(d, t, ncol, H, cell, pitch, bend, allowance):
    # Lower bound for one row stack. For one column, even allow the hook to turn along H.
    w = max(ncol * d + (ncol - 1) * max(gap, d) + 2 * t + bend, 4 * pitch - allowance)
    hook = max(65, 6 * t)
    if ncol == 2:
        w = max(w, hook + 2 * t)
    elif H < hook + 2 * t:
        return None
    coeff = pitch * FCK / FYV
    avail = area(t) / coeff
    if w < cell:
        # For fixed cell length h, Ash falls with width, until w = h.
        x = avail / (0.18 * cell) - 80 / H
        w = cell if x <= 0 else min(cell, max(w, math.ceil(80 * (1 + 80 / H) / x)))
    h = max(w, cell)
    req = coeff * h * max(0.05, 0.18 * ((w + 80) * (H + 80) / (w * H) - 1))
    if req > area(t) or h > 300 or pitch > min(100, 8 * d, (min(H, w) + allowance) / 4):
        return None
    return w, req, h


@cache
def grid(D, top, roof, ncol, allowance):
    result = []
    for d in diameters:
        step = d + max(gap, d)
        for t in (8, 10, 12, 16):
            if d > 32 and t < 10:
                continue
            bend = max(4, math.ceil(2 * max(0, 2 * t - d / 2) * (1 - math.sqrt(0.5))))
            cell = d + step + 2 * t + bend
            pitch = (
                gap + t
            )  # Optimistic exact value, without rounding to a fabrication increment.
            for k in range(4 // ncol, 80):
                H = d + (k - 1) * step + 2 * t + bend
                if H >= D - 2 * top:
                    break
                info = width(d, t, ncol, H, cell, pitch, bend, allowance)
                if info is None:
                    continue
                w, req, h = info
                for lo, hi in angles(D, top, H, d, roof):
                    result.append((w, ncol * k, d, t, H, lo, hi, pitch, req, h))
    return result


def option(D, j, ncol, allow, copies, inputs):
    story = j["storey"]
    dynamic, static, _, _, (vo, to, mo) = inputs
    peak = np.maximum(dynamic.max(axis=0), static.max(axis=0))
    delta = (D - 1500) / 2000
    v, n = max(peak[0], peak[2] + delta * peak[1]), peak[1]
    opt = math.atan((v / max(n, 0.00001)) ** (1 / 3))
    top = j["reserve_mm"]
    mirror = copies == 2
    pool = grid(D, top, story == 25, ncol, allow)
    scores = []
    for row in pool:
        w, count, d, t, H, lo, hi, pitch, req, h = row
        a = min(hi, max(lo, opt))
        cap = 1.74 * FY * count * copies * area(d) / 1000
        vr, nr = cap * math.sin(a - TOL), cap * math.cos(a + TOL)
        ratio = v / vr + n / nr
        scores.append((w, ratio, d, t, a, vr, nr, count, H, pitch, req, h))
    check(len(scores), (D, story, ncol, allow))
    # Best action ratio at the smallest width clearing the box, else best possible ratio.
    meets = [x for x in scores if x[1] <= 1]
    chosen = min(meets) if meets else min(scores, key=lambda x: (x[1], x[0]))
    w, ratio, d, t, a, vr, nr, count, H, pitch, req, h = chosen
    lane = copies * w + (copies - 1) * gap
    cross = 2 * lane + gap
    in_web = [
        x for x in scores if copies * x[0] + (copies - 1) * gap <= j["web_lane_mm"]
    ]
    in_span = [
        x for x in scores if 2 * copies * x[0] + (2 * copies - 1) * gap <= span_width
    ]
    least_lane = copies * min(scores)[0] + (copies - 1) * gap
    check(least_lane > j["jamb_lane_mm"], story)
    ext = 59.4 * d
    theta = a + TOL
    face = 1000 * math.tan(theta) + H / (2 * math.cos(theta))
    proj = max(
        ext * math.cos(x) + H / 2 * math.sin(x)
        for x in (a - TOL, theta, min(theta, max(a - TOL, math.atan2(H / 2, ext))))
    )
    vert = face + ext * math.sin(theta)
    edge = D / 2 - COVER if story == 25 else 1675
    side = math.ceil((D - 112) / 200) + 1
    check(
        proj <= L + 1e-4
        and face <= D / 2 - top + 1e-4
        and vert <= edge + 1e-4
        and 2 * side * area(12) >= 0.001 * 600 * D,
        (story, D),
    )
    summary = {
        "storey": story,
        "plate_mm": j["plate_mm"],
        "depth_mm": D,
        "opening_mm": j["storey_mm"] - D,
        "trim_mm": top,
        "arrangement": "Mirrored" if mirror else "Offset",
        "columns": ncol,
        "pitch_basis": "Gross sensitivity" if allow else "Core",
        "each_slope_total": copies * count,
        "per_packet": count,
        "db_mm": d,
        "angle_deg": math.degrees(a),
        "hoop_mm": t,
        "pitch_mm": pitch,
        "link_cell_mm": h,
        "Ash_required_mm2": req,
        "Ash_provided_mm2": area(t),
        "side_d12_per_face": side,
        "packet_mm": w,
        "H_mm": H,
        "lane_required_mm": lane,
        "min_lane_any_mm": least_lane,
        "web_margin_mm": j["web_lane_mm"] - lane,
        "jamb_margin_mm": j["jamb_lane_mm"] - lane,
        "crossing_width_mm": cross,
        "span_margin_mm": span_width - cross,
        "wall_width_for_lane_mm": 600 + 2 * (lane - j["jamb_lane_mm"]),
        "anchorage_mm": ext,
        "seat_projection_mm": proj,
        "shared_tip_gap_mm": 4000 - 2 * proj,
        "vertical_extent_mm": vert,
        "vertical_margin_mm": edge - vert,
        "face_margin_mm": D / 2 - top - face,
        "peak_V_kN": peak[0],
        "peak_N_kN": n,
        "peak_M_shifted_kNm": v,
        "V_capacity_kN": vr,
        "N_capacity_kN": nr,
        "box_ratio": ratio,
        "least_box_any": min(x[1] for x in scores),
        "least_box_web": min((x[1] for x in in_web), default=None),
        "least_box_span": min((x[1] for x in in_span), default=None),
        "transverse_V_kN": vo,
        "transverse_T_kNm": to + delta * vo,
        "transverse_M_kNm": mo,
        "status": "Jamb blocked" if ratio <= 1 else "Jamb and demand",
    }
    summary.update(check_level(story, summary, D, inputs))
    # Ideal equal mirrored sharing cancels offset actions. For an impossible width,
    # keep the offset only as a demand indicator against a hypothetical wider section.
    e = (j["plate_mm"] / 2 + COVER + TIE + j["vertical_mm"] + gap + w / 2) / 1000
    emax = e + ((w + gap) / 1000 if mirror else 0)
    summary.update(
        inferred_M_weak_kNm=0 if mirror else e * peak[0] / math.tan(a),
        inferred_T_kNm=0 if mirror else e * n * math.tan(a),
        unbalance_55_45_ratio=1.1 * ratio if mirror else None,
        unbalance_M_bound_kNm=0.1 * emax * (n + peak[0] / math.tan(a))
        if mirror
        else None,
        unbalance_T_bound_kNm=0.1 * emax * (peak[0] + n * math.tan(a))
        if mirror
        else None,
    )
    return summary


def collect():
    check(
        (FCK, FY, FYV, HORIZ, SPACING, COVER, L) == (50, 550, 415, 25, 75, 40, 1920),
        "Review 56 basis",
    )
    jambs = [jamb(i) for i in range(1, 26)]
    previous = recheck(jambs)
    data = []
    for s, *inputs in prior.cases(*archive()):
        for D in depths:
            for copies, ncol in ((1, 2), (2, 1), (2, 2)):
                for allow in (0, 80):
                    data.append(option(D, jambs[s - 1], ncol, allow, copies, inputs))
    check(len(data) == 1500 and max(r["jamb_margin_mm"] for r in data) < 0, "coverage")
    return jambs, previous, data


if __name__ == "__main__":
    tables = collect()
    for label, data in zip(("Jamb", "Prior", "Levels"), tables):
        write(label, data)
