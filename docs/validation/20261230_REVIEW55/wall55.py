"""Review 55. Read closed, signed M5 and common wall records without importing a model.
[REF docs/source/docs/validation/20261230_REVIEW55/wall55.py.md]
[REF README_wall.md, ../20261230_REVIEW52/sizing52.py]
"""

import csv
import hashlib
import io
import math
import sys
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parents[1] / "20261230_REVIEW53"),
    str(Path(__file__).resolve().parents[3]),
]
from coupling53 import check, np, read, rev, root, sha

from components.nbc105 import rc_section_design as rc

PINS = {
    "REVIEW_52/Windows": "7f9c61b8a787fd41cebd6baa023a5bce9167d96e36c6d88cf51d1094ed0da74b",
    "REVIEW_52/WallLevels52": "b521d20d6e367837c91c56a6475848d62570c78bf0bec7858191f7cf96229341",
    "REVIEW_54/HistoryInputs54": "ce9ae9a89d49e68c7d66774923b743a23fbc4d7ae2ba7f9e15d7caed0855c85a",
}
GRID = [80, 70, 65, 55, 55, 40, 40] + [36] * 18
PLATE = [145, 110, 75, 55, 55] + [45] * 9 + [36] * 11
GRADE = [70] * 5 + [65] * 7 + [45] * 13
FY = 550
TIE = 20
TRANSVERSE = 415
PITCH = 50
COVER = 40
DIA = 22
TOLERANCE = 1e-6


def table(name):
    data = (rev / (name + ".csv")).read_bytes().replace(b"\r\n", b"\n")
    check(hashlib.sha256(data).hexdigest() == PINS[name], name)
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def snapshots():
    pins = {
        r["job"]: r["sha256"]
        for r in table("REVIEW_54/HistoryInputs54")
        if r["relative"] == "../../SignedCuts/Actions.f64"
    }
    jobs = [w for w in table("REVIEW_52/Windows") if w["job"] in pins]
    check(len(jobs) == len(pins) == len({w["job"] for w in jobs}) == 9, "jobs")
    for w in jobs:
        job = w["job"]
        d = root(w)
        directory = d / "SignedCuts"
        file = directory / "Actions.f64"
        check(
            sha(d.parent / "Finished.json") == w["finished_sha256"]
            and not (d / "Failed.json").exists(),
            job,
        )
        done = read(d.parent / "Finished.json")
        check(
            sha(d / "Completed.json") == done["completed_sha256"]
            and sha(d.parent / "Identity.json") == done["identity_sha256"],
            job,
        )
        receipt = read(directory / "Receipt.json")
        identity = read(d.parent / "Identity.json")["binding"]
        check(
            receipt["identity"] == identity
            and identity["job"] == job
            and identity["inputs_sha256"] == sha(d / "Inputs.json"),
            job,
        )
        digest = done.get("cuts", done.get("signed"))
        check(
            sha(file) == receipt["data_sha256"] == pins[job] == digest["data_sha256"],
            job,
        )
        channels = receipt["channels"]
        check(
            channels[:3] == ["V_kN", "N_kN", "M_kNm"]
            and channels[6:9] == ["V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm"]
            and channels[12:15] == ["RC_V_kN", "RC_N_kN", "RC_M_kNm"]
            and channels[18:21] == ["LINK_V_kN", "LINK_N_kN", "LINK_M_kNm"],
            job,
        )
        raw = np.memmap(file, mode="r", dtype="<f8").reshape(-1, 9001)
        check(
            len(raw) == receipt["states"] == int(w["states"])
            and raw[0, 0] == 0
            and np.all(np.diff(raw[:, 0]) > 0)
            and abs(raw[-1, 0] - identity["duration_s"]) < 1e-7
            and len(receipt["cuts"]) == digest["peak_matches"] == 375,
            job,
        )
        time = raw[:, 0] + identity["start_s"]
        actions = raw[:, 1:].reshape(-1, 375, 24)
        walls = {r["pier"]: r for r in read(d / "Reinforcement_Design.json")["walls"]}
        levels = sorted({r["z_m"] for r in walls.values()})
        check(
            len(levels) == 25
            and len(walls) == 225
            and set(walls) == {p for p, _ in receipt["cuts"]}
            and len(set(map(tuple, receipt["cuts"]))) == 375,
            job,
        )
        check(np.all(actions[0, :15, 1] > 0), job + " compression sign at gravity")
        for k, (p, z) in enumerate(receipt["cuts"]):
            r = walls[p]
            i = levels.index(r["z_m"]) + 1
            check(
                r["plate_mm"] == (55 if i <= 5 else 36)
                and r["plate_mm"] + r["net_mm"] == 600
                and r["fck_MPa"] == 45,
                job,
            )
            slab = actions[:, k, :].copy()
            err = abs(slab[:, :6] - slab[:, 6:12] - slab[:, 12:18] - slab[:, 18:]).max()
            check(err < TOLERANCE, job)
            yield (
                {
                    "job": job,
                    "storey": i,
                    "pier": p,
                    "cut": k,
                    "z_m": z,
                    "length_mm": int(r["length_mm"]),
                    "states": len(time),
                    "max_closure": err,
                },
                time,
                slab,
            )


def bars(L):
    # Four Ø22 bars per 2x2 hoop, one independent cage in each RC leaf.
    zone = L // 5
    groups = zone // 200
    n = groups
    x0 = COVER + TIE + DIA / 2
    starts = np.linspace(COVER, zone - COVER - 145, n)
    positions = [v for x in starts for v in (x + x0 - COVER, x + 145 - (x0 - COVER))]
    check(
        min(np.diff(starts)) - 145 >= 25 and min(np.diff(positions)) - DIA >= 25,
        "boundary clearance",
    )
    web = np.arange(zone + 50, L - zone, 100)
    y = np.array(positions + list(web) + [L - v for v in reversed(positions)])
    A = np.array(
        [4] * len(positions) + [2] * len(web) + [4] * len(positions)
    ) * rc.bar_area(DIA)
    check(
        25 <= min(np.diff(y)) - DIA and max(np.diff(y)) <= min(0.2 * L, 450),
        "bar spacing",
    )
    return y, A


@lru_cache(None)
def cage(L, t, fc):
    b = 600 - t
    leaf = b / 2
    zone = L // 5
    h = leaf - 100
    count = zone // 200
    end = 8 * count * rc.bar_area(DIA)
    clear_hoops = (zone - 80 - 145 * count) / (count - 1)
    area = zone * leaf
    core = (zone - 80) * h
    ash = PITCH * max(145, h) * fc / TRANSVERSE * max(0.18 * (area / core - 1), 0.05)
    _y, A = bars(L)
    ratio = end / (zone * b)
    check(
        math.isclose(A.sum(), end * 2 + (L - 2 * zone) / 100 * 2 * rc.bar_area(DIA)),
        "bar count",
    )
    pitch_limit = min(100, 8 * DIA, leaf / 4, zone / 4)
    check(
        0.008 <= end / (zone * 600) <= ratio <= 0.04 and DIA <= 40 and DIA <= leaf / 10,
        "bar area",
    )
    check(
        ash <= rc.bar_area(TIE) and PITCH <= pitch_limit and max(145, h) <= 300, "hoop"
    )
    check(
        min(clear_hoops, PITCH - TIE, h - 2 * TIE - 2 * DIA, 145 - 2 * TIE - 2 * DIA)
        >= 25,
        "clear gap",
    )
    provided = 2 * rc.bar_area(20)
    # No concrete contribution in this conservative horizontal steel check.
    shear_limit = 0.62 * math.sqrt(fc)
    bar_limit = 0.87 * TRANSVERSE * provided / (75 * b)
    check(
        min(2 * rc.bar_area(DIA), provided) / (100 * 600) >= 0.0025
        and bar_limit >= shear_limit,
        "web",
    )
    short = (0.4 * fc * (b * zone - end) + 0.67 * FY * end) / 1000
    tail = max(6 * TIE, 65)
    check(tail / math.sqrt(2) < min(145, h) - 2 * TIE, "tail projection only")
    return {
        "length_mm": L,
        "gross_mm": 600,
        "plate_mm": t,
        "net_rc_mm": b,
        "leaf_mm": leaf,
        "fck_MPa": fc,
        "bar_grade": FY,
        "shear_credit_MPa": TRANSVERSE,
        "zone_mm": zone,
        "bars_per_end": 8 * count,
        "end_bar_mm": DIA,
        "end_pct": 100 * end / (zone * 600),
        "end_net_pct": ratio * 100,
        "web_vertical": "22 at 100",
        "web_horizontal": "20 at 75",
        "vertical_mm2": A.sum(),
        "tie_mm": TIE,
        "tie_pitch_mm": PITCH,
        "pitch_limit_mm": pitch_limit,
        "groups_per_leaf_end": count,
        "tie_width_mm": 145,
        "tie_depth_mm": h,
        "cover_mm": COVER,
        "gap_to_plate_mm": COVER,
        "group_gap_mm": clear_hoops,
        "vertical_gap_mm": PITCH - TIE,
        "mesh_outer_face_mm": 40,
        "tie_outer_face_mm": 60,
        "tail_mm": tail,
        "web_corridor_mm": leaf - 60 - DIA - 50,
        "outer_row_mm": 60 + TIE + DIA / 2,
        "inner_row_mm": leaf - COVER - TIE - DIA / 2,
        "web_gap_to_plate_mm": leaf - 60 - DIA,
        "Ash_required_mm2": ash,
        "Ash_provided_mm2": rc.bar_area(TIE),
        "Ash_use": ash / rc.bar_area(TIE),
        "end_capacity_kN": short,
        "bar_shear_MPa": bar_limit,
        "cap_MPa": shear_limit,
        "RC_Vcap_kN": shear_limit * 0.8 * b * L / 1e3,
    }


@lru_cache(None)
def envelope(L, t, fc, steel_limit, div=200):
    # Plane sections, compression positive. Interpolate the inverse radial N–M resistance.
    y, A = bars(L)
    z = (np.arange(div) + 0.5) * L / div
    axis = L * np.geomspace(0.001, 1e3, div + 1)[:, None]
    slope = np.where(
        axis <= L, 0.0035 / axis, 0.002 / np.maximum(axis - 3 * L / 7, 1e-8)
    )

    def strain(x):
        return np.vstack(
            [np.full(len(x), -0.01), slope * (axis - x), np.full(len(x), 0.002)]
        )

    def conc(e):
        return rc.CONCRETE_FACTOR * fc * (1 - (1 - np.clip(e / 0.002, 0, 1)) ** 2)

    e = strain(z)
    es = strain(y)
    bar = (rc.steel_stress(es, FY) - conc(es)) * A
    mat = (conc(e) * (600 - t) + np.clip(200000 * e, -steel_limit, steel_limit) * t) * (
        L / div
    )
    n = mat.sum(1) + bar.sum(1)
    m = (mat * (0.5 - z / L)).sum(1) + (bar * (0.5 - y / L)).sum(1)
    m[[0, -1]] = 0
    # Split the interpolated segment at pure bending before using |N| as a coordinate.
    cross = int(np.flatnonzero(n > 0)[0])
    m = np.insert(
        m, cross, np.interp(0, n[cross - 1 : cross + 1], m[cross - 1 : cross + 1])
    )
    n = np.insert(n, cross, 0.0)
    q = (abs(n) + m) / 1e3
    x = n / 1e3 / q
    check(
        np.all(m >= -1e-6) and np.all(np.diff(x) >= 0),
        (L, t, fc, steel_limit, "curve", np.diff(x).min()),
    )
    return x, 1 / q


def radial(L, t, fc, n, m, v, fy, div=200):
    # Round concurrent available plate normal stress DOWN in 5 MPa bins.
    stress = 1000 * abs(v) / (t * L)
    available = np.sqrt(np.maximum(0, (0.9 * fy) ** 2 - 3 * stress**2))
    bins = 5 * np.floor(available / 5).astype(int)
    demand = abs(n) + 1000 * abs(m) / L
    x = n / np.maximum(demand, 1e-15)
    result = np.zeros_like(demand)
    for lim in np.unique(bins):
        ix = bins == lim
        result[ix] = demand[ix] * np.interp(x[ix], *envelope(L, t, fc, int(lim), div))
    return result


def plate_index(L, t, v, n, m, fy=345.0):
    tau = 1000 * abs(v) / (t * L)
    available = np.sqrt((0.9 * fy) ** 2 - 3 * tau**2)
    check(np.isfinite(available).all(), "shear exhaustion")
    return np.maximum(
        tau / (0.54 * fy),
        (1000 * n / (L * t * available)) ** 2 + 4e6 * abs(m) / (L**2 * t * available),
    )


def evaluate(info, time, a):
    i, L = info["storey"] - 1, info["length_mm"]
    t, fc, old = PLATE[i], GRADE[i], 55 if i < 5 else 36
    cfg = cage(L, t, fc)
    V, N, M = a[:, :3].T
    vp, n, mp = a[:, 6:9].T
    vr, nr, mr = a[:, 12:15].T
    vl, nl, ml = a[:, 18:21].T
    # The full cut and the panel excluding the link are different free bodies.
    vweb, nweb, mweb = V - vl, N - nl, M - ml
    old_RC = abs(vr) * 1000 / (0.8 * L * (600 - old) * 0.62 * math.sqrt(45))
    RC = abs(vr) / cfg["RC_Vcap_kN"]
    boundary = (nr * 0.2 + abs(mr) * 1e3 / (0.8 * L)) / cfg["end_capacity_kN"]
    joint = (
        0.92 / FY * np.maximum(0, abs(vr) * 1e3 / 0.8 - nr * 1e3) / cfg["vertical_mm2"]
    )
    capped = np.clip(vr, -cfg["RC_Vcap_kN"], cfg["RC_Vcap_kN"])
    transfer = vr - capped
    moved = vp + transfer
    check(np.max(abs(moved + capped + vl - V)) < 1e-6, "shear reassignment")
    cut_plate = plate_index(L, old, vp, n, mp)
    grid = GRID[i]
    added = (
        sum(
            (PLATE[j] - (55 if j < 5 else 36)) * (3.8 if j in (12, 24) else 4.0)
            for j in range(i, 25)
        )
        * L
        * 52
        / 1e6
    )
    grid_plate = plate_index(L, grid, 1.05 * vp, 1.05 * n, 1.05 * mp, 335)
    grid_comp = radial(L, grid, fc, N, M, V, 345)

    def composite_end(thickness, factor, steel):
        peak = 0.2 * N + abs(M) * 1e3 / (0.8 * L)
        cap = cage(L, thickness, fc)["end_capacity_kN"]
        strip = 0.2 * L * thickness / 1e3
        gravity = 0.2 * 1.5 * added if factor > 1 else 0.0
        return (factor * peak + gravity) / (
            cap
            + strip
            * np.sqrt(
                (0.9 * steel) ** 2 - 3 * (factor * V * 1e3 / (L * thickness)) ** 2
            )
        )

    grid_end = composite_end(grid, 1, 345)
    actual_end = composite_end(t, 1, 345)
    stress_end = composite_end(t, 1.05, 335)
    end_k = int(stress_end.argmax())
    saved = plate_index(L, t, vp, n, mp)
    stress = plate_index(L, t, 1.05 * vp, 1.05 * n, 1.05 * mp, 335)
    moved_ref = plate_index(L, t, moved, n, mp)
    shear = 1000 * abs(V) / (0.54 * 345 * t * L)
    within = radial(L, t, fc, N, M, V, 345)
    adverse = np.maximum(
        radial(L, t, fc, 1.05 * N, 1.05 * M, 1.05 * V, 335),
        radial(L, t, fc, 1.05 * N + 1.5 * added, 1.05 * M, 1.05 * V, 335),
    )
    panel = radial(L, t, fc, nweb, mweb, vweb, 345)
    baseline = radial(L, old, 45, N, M, V, 345)
    same_rc = radial(L, t, fc, nr, mr, np.zeros_like(vr), 0)
    p = int(np.argmax(within))
    refine = radial(L, t, fc, N[p : p + 1], M[p : p + 1], V[p : p + 1], 345, div=400)[0]
    check(
        abs(refine - within[p]) < 0.002,
        ("section grid tolerance", info, refine, within[p]),
    )
    j = int(np.argmax(RC))
    k = int(np.argmax(boundary))
    return {
        **info,
        "added_kN_above": added,
        "plate_mm": t,
        "fck_MPa": fc,
        "old_plate": cut_plate.max(),
        "new_plate": saved.max(),
        "plate_s": time[saved.argmax()],
        "plate_N_kN": n[saved.argmax()],
        "plate_M_kNm": mp[saved.argmax()],
        "plate_V_at_NMV_kN": vp[saved.argmax()],
        "plate_stress": stress.max(),
        "shear_alone": shear.max(),
        "same_bars_old_geometry": baseline.max(),
        "grid_plate": grid_plate.max(),
        "grid_NM": grid_comp.max(),
        "grid_end": grid_end.max(),
        "comp_end": actual_end.max(),
        "end_stress": stress_end.max(),
        "end_s": time[end_k],
        "end_V_kN": V[end_k],
        "end_N_kN": N[end_k],
        "end_M_kNm": M[end_k],
        "NMV": within.max(),
        "NMV_stress": adverse.max(),
        "panel_NMV": panel.max(),
        "NMV_refined": refine,
        "NMV_s": time[p],
        "V_kN": V[p],
        "N_kN": N[p],
        "M_kNm": M[p],
        "old_rc_shear": old_RC.max(),
        "new_rc_shear": RC.max(),
        "rc_over_states": int((RC > 1).sum()),
        "rc_peak_s": time[j],
        "rc_V_kN": vr[j],
        "plate_V_kN": vp[j],
        "link_V_kN": vl[j],
        "total_V_kN": V[j],
        "transfer_kN": abs(transfer[j]),
        "transfer_plate": moved_ref.max(),
        "moved_plate_V_kN": moved[j],
        "capped_rc_V_kN": capped[j],
        "rc_NM": same_rc.max(),
        "boundary": boundary.max(),
        "boundary_s": time[k],
        "rc_N_kN": nr[k],
        "rc_M_kNm": mr[k],
        "joint": joint.max(),
        "rc_end_excess_kN": max(0.0, (boundary.max() - 1) * cfg["end_capacity_kN"]),
        "abs_transverse_V_kN": abs(a[:, 3]).max(),
        "abs_transverse_M_kNm": abs(a[:, 4]).max(),
        "abs_torsion_kNm": abs(a[:, 5]).max(),
    }


def aggregate(group):
    def high(k):
        return max(row[k] for row in group)

    result = {
        k: high(k)
        for k in (
            "old_plate",
            "grid_plate",
            "new_plate",
            "plate_stress",
            "old_rc_shear",
            "new_rc_shear",
            "transfer_kN",
            "transfer_plate",
            "shear_alone",
            "same_bars_old_geometry",
            "grid_NM",
            "NMV",
            "NMV_stress",
            "panel_NMV",
            "rc_NM",
            "boundary",
            "grid_end",
            "comp_end",
            "end_stress",
            "joint",
            "rc_end_excess_kN",
        )
    }
    result.update(
        cuts=len(group),
        rc_shear_flags=sum(r["new_rc_shear"] > 1 for r in group),
        rc_end_flags=sum(r["boundary"] > 1 for r in group),
        rc_NM_flags=sum(r["rc_NM"] > 1 for r in group),
    )
    for name, field, time in (
        ("shear", "new_rc_shear", "rc_peak_s"),
        ("NM", "NMV", "NMV_s"),
        ("edge", "end_stress", "end_s"),
    ):
        winner = max(group, key=lambda r: r[field])
        for key, value in (
            ("job", "job"),
            ("pier", "pier"),
            ("z_m", "z_m"),
            ("time_s", time),
        ):
            result[name + "_" + key] = winner[value]
    return result


def run():
    raw = [evaluate(*v) for v in snapshots()]
    check(len(raw) == 3375, "number of cuts")
    locations = {(x["job"], x["cut"]) for x in raw}
    check(len(locations) == len(raw), "duplicate")
    summary = []
    cages = []
    windows = []
    for r in table("REVIEW_52/WallLevels52"):
        j = int(r["storey"])
        items = [x for x in raw if x["storey"] == j]
        t, fc = PLATE[j - 1], GRADE[j - 1]
        total = aggregate(items)
        check(
            len(items) == 135
            and math.isclose(total["old_plate"], float(r["ref"]), abs_tol=1e-6)
            and math.isclose(
                total["grid_plate"], float(r["grid_stress"]), abs_tol=1e-6
            ),
            "Check 52",
        )
        h = 3.8 if j in (13, 25) else 4.0
        gross_added = 34 * h * 52 * (t - float(r["installed_mm"])) / 1000
        summary.append(
            dict(
                storey=j,
                installed_plate_mm=r["installed_mm"],
                grid_mm=GRID[j - 1],
                plate_mm=t,
                fck_MPa=fc,
                added_kN_floor=gross_added,
                **total,
            )
        )
        for length in (2000, 4000, 6000):
            cages.append(dict(storey=j, **cage(length, t, fc)))
    for job in dict.fromkeys(x["job"] for x in raw):
        subset = [x for x in raw if x["job"] == job]
        check(len(subset) == 375, job)
        windows.append(dict(job=job, states=subset[0]["states"], **aggregate(subset)))
    check(sum(x["states"] for x in windows) == 23972, "state count")
    check(len(cages) == 75 and len(summary) == 25 and len(windows) == 9, "coverage")
    return {"Cages": cages, "Levels": summary, "Windows": windows, "Checks": raw}


def save(folder, tables):
    files = {k: folder / f"Wall{k}55.csv" for k in tables}
    check(
        not any(file.exists() for file in files.values()), "choose a fresh destination"
    )
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with files[name].open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            for r in rows:
                check(
                    all(math.isfinite(x) for x in r.values() if isinstance(x, float)),
                    name,
                )
                writer.writerow(r)
        print(files[name].name, len(rows), sha(files[name]))


if __name__ == "__main__":
    save(Path(sys.argv[1]), run())
