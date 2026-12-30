"""Review 56. Closed-history RC frame audit. No model or solver calls.

[REF docs/source/docs/validation/20261230_REVIEW56/frame56.py.md]
[REF README_frame.md]
"""

import argparse
import math
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path

for var in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[var] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
for review in (54, 55):
    sys.path.insert(
        0, str(Path(__file__).resolve().parents[1] / f"20261230_REVIEW{review}")
    )
import axial54 as ax
from frame55 import LINEAR, PUBLIC, A, audit, checked, code, hoop, np, old, rd, save

B55 = "bdddf9b80fdd8f7b802d89bec85c5e883a95e49992ea53c275fb68b1d59108f0"
C55 = "33f9e888dcf8b22516eae67be7b866f8050c66056ca87a325643b577dc99b307"
A54 = "46dd087386ff94050db4a8a4b2756d0e8a00fd8679feb62b96d7d3df6c42da76"
S55 = "139189544cd10f675e63f0ce9a489b5cff4f8767eb262de29c21399adf946cf8"


def layout(level, n=56):
    return (1400, n, 50) if level <= 12 else (1300, 52 if level <= 14 else 28, 45)


def envelope(outputs, columns):
    # Same frozen histories, compression sign, FZ offsets and clocks as Review 54.
    base53 = [r for r in ax.previous("ColumnBase53") if r["option"] == "1400-56Ø40"]
    prior = {
        int(q["storey"]): q
        for q in checked(PUBLIC / "REVIEW_54/AxialSchedule54.csv", A54)
    }
    records = checked(PUBLIC / "REVIEW_55/FrameSources55.csv", S55)
    definitions = {
        k: ax.curves(*k)
        for k in {(1400, 56, 50), (1400, 60, 50), (1300, 52, 45), (1300, 28, 45)}
    }
    cases = []
    member = defaultdict(list)
    for case in old.sources(outputs):
        assert (
            psutil.virtual_memory().available > 4.25 * 2**30
            and shutil.disk_usage(outputs).free > 18 * 2**30
        )
        job = case["job"]
        loaded = old.load(outputs, case)
        _, g, _, full, _, _, matrix, _, _, start, h = loaded
        (row,) = [q for q in records if q["job"] == job and q["family"] == "Column"]
        audit.sha(h / row["filename"], row["sha256"])
        audit.sha(h / "Full_Recorder_Index.json", row["index_sha256"])
        assert row["finished_sha256"] == case["finished_sha256"]
        levels = np.array([1 + full["storey_of"][str(t)] for t in g["tags"]])
        refs = {r["column"]: r for r in base53 if r["job"] == job}
        base = ax.reactions(h, matrix[:, 0], refs)
        for level in range(1, 26):
            idx = np.where(levels == level)[0]
            n = matrix[:, 1 + idx]
            assert n.shape[1] == 18
            for k in (56, 60) if level <= 12 else (56,):
                opt = layout(level, k)
                row = ax.one(loaded, job, level, idx, base, refs, opt, definitions[opt])
                row.update(
                    saved_floor_excess_kN="",
                    saved_floor_record_s="",
                    saved_floor_flagged="",
                    saved_peak_floor_mean_kN="",
                    plus_floor_excess_kN="",
                    plus_floor_record_s="",
                    plus_floor_flagged="",
                    plus_peak_floor_mean_kN="",
                    layout=case["layout"],
                    variant=case["variant"],
                    motion=case["event"],
                    axis=case["axis"],
                    part=1,
                )
                cases.append(row)
                if k == 56:
                    limit = 0.4 * opt[2] * opt[0] ** 2 / 1000
                    stress = 1.05 * (n + row["added_kN"])
                    # The floor excess is summed at ONE instant across the column lines.
                    for prefix, a in (("saved", n), ("plus", stress)):
                        excess = np.maximum(a - limit, 0).sum(axis=1)
                        imax = int(excess.argmax())
                        row.update(
                            {
                                prefix + "_floor_excess_kN": excess[imax],
                                prefix + "_floor_record_s": start + matrix[imax, 0],
                                prefix + "_floor_flagged": int((a[imax] > limit).sum()),
                                prefix + "_peak_floor_mean_kN": a.mean(axis=1).max(),
                            }
                        )
                    for j, src in enumerate(idx):
                        name = g["members"][src]
                        assert int(columns[name]["storey"]) == level
                        member[name].append(
                            (job, n[:, j].min(), n[:, j].max(), n[0, j])
                        )
        print(job, "checked", flush=True)
    assert (
        len(cases) == 333
        and len(member) == 450
        and all(len(v) == 9 for v in member.values())
    )
    summaries = []
    for level, count in sorted({(q["storey"], q["bars"]) for q in cases}):
        selected = [q for q in cases if q["storey"] == level and q["bars"] == count]
        assert len(selected) == len({r["job"] for r in selected}) == 9

        def largest(key, selected=selected):
            return max(selected, key=lambda a: a[key])

        top = largest("compression_kN")
        b, _, fc = opt = layout(level, count)
        tie = definitions[opt][-1]
        assert math.isclose(
            top["compression_kN"], float(prior[level]["compression_kN"])
        )
        if level > 12:
            assert math.isclose(largest("pmm")["pmm"], float(prior[level]["pmm"]))
        val = {
            "storey": level,
            "size_mm": b,
            "bars": count,
            "fck_MPa": fc,
            "bar_mm": 40,
            "steel_pct": tie["steel_pct"],
            "clear_mm": tie["clear_mm"],
            "legs": tie["legs"],
            "link_mm": 16,
            "pitch_mm": 75,
            "h_mm": tie["h_mm"],
            "Ash_mm2": tie["Ash_mm2"],
            "ash_use": tie["ash_use"],
            "compression_kN": top["compression_kN"],
            "job": top["job"],
            "column": top["axial_column"],
            "limit_kN": 0.4 * fc * b * b / 1e3,
            "ref040": top["ref040"],
            "ref040_plus": top["ref040_plus"],
            "sample_max": largest("sample_max")["sample_max"],
            "samples": sum(q["samples"] for q in selected),
            "base_max": largest("base_max")["base_max"],
            "base_states": sum(q["base_states"] for q in selected),
            "other_bound": largest("other_bound")["other_bound"],
        }
        for key in ("pmm", "pmm_002", "pmm_002_plus"):
            r = largest(key)
            val[key], val[key + "_job"] = r[key], r["job"]
        r = largest("pmm")
        foot = level == 1 and r["base_max"] >= r["other_bound"]
        val.update(
            pmm_column=r["base_column"] if foot else r["bound_column"],
            pmm_end="I" if foot else r["bound_end"],
        )
        summaries.append(val)
    primary = [s for s in summaries if s["bars"] != 60]
    assert (
        sum(r["samples"] for r in primary) == 2595600
        and sum(r["base_states"] for r in primary) == 431496
    )
    for r in primary:
        group = [
            q for q in cases if q["storey"] == r["storey"] and q["bars"] == r["bars"]
        ]
        for prefix in ("saved", "plus"):
            key = prefix + "_floor_excess_kN"
            peak = max(group, key=lambda q: q[key])
            for k in ("_floor_excess_kN", "_floor_record_s", "_floor_flagged"):
                r[prefix + k] = peak[prefix + k]
            r[prefix + "_floor_job"] = peak["job"]
            r[prefix + "_floor_mean_use"] = (
                max(a[prefix + "_peak_floor_mean_kN"] for a in group) / r["limit_kN"]
            )
        r.update(
            added_kN=peak["added_kN"],
            ref_mpa_plus=max(q["required_MPa_plus"] for q in group),
        )
    return cases, summaries, member, definitions


def beams():
    result = checked(PUBLIC / "REVIEW_55/FrameBeams55.csv", B55)
    assert len(result) == 750 and sum(int(q["receiver"]) for q in result) == 56
    for q in result:
        f = lambda k, row=q: float(row[k])
        b, d = f("width_mm"), f("depth_mm")
        assert (
            b < d <= 1200
            and f("cover_mm") == 40
            and f("fy_MPa") == 550
            and f("bar_mm") <= 40
        )
        torque = max(f("T_linear_kNm"), f("T_hist_kNm"))

        def use(v, b=b, d=d, f=f, torque=torque):
            return hoop(
                b,
                d,
                f("d_mm"),
                f("b1_mm"),
                f("d1_mm"),
                v,
                torque,
                f("link_mm"),
                f("legs"),
                f("pitch_mm"),
            )["vt_use"]

        assert math.isclose(use(f("V_kN")), f("vt_use"))
        if q["zero_kN"]:
            assert math.isclose(
                use(max(f("V_kN"), 1.02 * (f("zero_kN") + 3 * f("extra_kN_m")))),
                f("zero_vt"),
            )
        q.update(fck_MPa=45)
    return {q["beam"]: q for q in result}


def mr(curve, low, high):
    # Min over the piecewise-linear interpolation, retaining all internal knots.
    x, y = curve
    vals = np.r_[code.moment_capacity(curve, [low, high]), y[(x > low) & (x < high)]]
    assert np.isfinite(vals).all()
    return vals.min()


def frame(outputs, beams, columns, member, definitions, floors):
    path = outputs / "OutriggerBeams/T1"
    model = audit.read(
        path / "Cases/M5/OpenSees_Complete_Model_Data_V118.json",
        "d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d",
    )
    joint = rd._joints(
        model,
        [
            {"zone": z, "segments": s["segments"], "beam": s["beam"]}
            for s in rd.beam_zones(model)
            for z in ("START", "END")
        ],
    )
    lin = defaultdict(list)
    for i, digest in enumerate(LINEAR):
        src = audit.read(path / f"Nonlinear_M0_M6/Linear/T1_M{i}_AISC.json", digest)
        assert src["share"] == 0.3 and len(src["columns"]) == 450
        for c in src["columns"]:
            lin[c["column"]].append(c)
    assert set(columns) == set(member) == set(lin)
    rows = []
    nodecols = defaultdict(list)
    for name, c in columns.items():
        assert (
            len(lin[name]) == 7
            and c["bar_mm"] == "40"
            and c["link_mm"] == "16"
            and c["pitch_mm"] == "75"
        )
        level = int(c["storey"])
        b, count, fc = key = layout(level)
        f = floors[level - 1]
        assert (
            int(c["size_mm"]) == b and int(c["bars"]) == count and f["storey"] == level
        )
        _, curve, _, tie = definitions[key]
        assert int(c["legs_each"]) == tie["legs"] == 8 and math.isclose(
            float(c["h_mm"]), tie["h_mm"]
        )
        job, _, peak, _ = max(member[name], key=lambda a: a[2])
        start = max(q[3] for q in member[name])
        low = min(q[1] for q in member[name])
        llo = min(q["N_min_kN"] for q in lin[name])
        lhi = max(q["N_max_kN"] for q in lin[name])
        ng = max(lhi, peak)
        length = 3800 if level in (13, 25) else 4000
        (i,) = {q["segment"] for q in lin[name]}
        line = model["frames"][i]
        assert line["object"] == name and math.isclose(1000 * line["length"], length)
        for n in line["nodes"]:
            nodecols[n].append(name)
        depth = max(
            float(beams[e["beam"]]["depth_mm"])
            for n in line["nodes"]
            for sides in joint[n].values()
            for e in sides.values()
        )
        V = float(c["V_kN"])
        T = max(float(c["T_hist_kNm"]), float(c["T_linear_kNm"]))
        # Recheck both the historical storey-height basis and the smaller clear-height comparator.
        clear_v = max(V, float(c["V_sway_kN"]) * length / (length - depth))

        def check(v, s, legs=8, b=b, T=T):
            return hoop(b, b, b - 76, b - 152, b - 152, v, T, 16, legs, s)

        full = check(V, 75)
        assert math.isclose(float(c["vt_use"]), full["vt_use"])
        clear = check(clear_v, 75)
        pitch = next(
            (s for s in (75, 65, 60, 55, 50) if check(clear_v, s)["vt_use"] <= 1), None
        )
        limit = f["limit_kN"]
        pos = max(0.0, peak - limit)
        after = 1.05 * (peak + f["added_kN"])
        plus = max(0.0, after - limit)
        rec = {
            "storey": level,
            "column": name,
            "x_m": c["x_m"],
            "y_m": c["y_m"],
            "size_mm": b,
            "bars": count,
            "bar_mm": 40,
            "fck_MPa": fc,
            "cover_mm": 40,
            "fy_MPa": 550,
            "tie_credit_MPa": 415,
            "N_min_hist_kN": low,
            "N_max_hist_kN": peak,
            "peak_job": job,
            "N_max_initial_kN": start,
            "N_linear_min_kN": llo,
            "N_linear_max_kN": lhi,
            "N_linear_ref040": lhi / limit,
            "ref040": peak / limit,
            "ref040_plus": after / limit,
            "excess_kN": pos,
            "excess_pct": 100 * pos / peak,
            "excess_plus_kN": plus,
            "excess_plus_pct": 100 * plus / after,
            "clear_height_mm": length - depth,
            "mr_linear_kNm": mr(curve, llo, lhi),
            "mr_combined_kNm": mr(curve, min(llo, low), ng),
            "V_kN": V,
            "T_kNm": T,
            "vt_use": full["vt_use"],
            "V_clear_kN": clear_v,
            "clear_vt": clear["vt_use"],
            "clear_stress": clear["stress_use"],
            "pitch_mm": pitch or "",
            "link_mm": 16,
            "legs": 8,
            "proposed_vt": check(clear_v, pitch)["vt_use"] if pitch else "",
            "ash_use": tie["ash_use"] * (pitch or 75) / 75,
            "lines_each": c["lines_each"],
            "lo_mm": c["lo_mm"],
        }
        rows.append(rec)
    return rows, joint, nodecols


def joints(beams, rows, edges, nodecols):
    cs = {r["column"]: r for r in rows}
    result = []
    for node, branches in edges.items():
        if not branches:
            continue
        support = sorted((cs[x] for x in nodecols[node]), key=lambda q: q["storey"])
        lower = support[0]
        l = lower["storey"]
        assert len(support) == (1 if l == 25 else 2)
        fc = min(r["fck_MPa"] for r in support)
        b = min(r["size_mm"] for r in support)
        joint_depth = min(
            float(beams[u["beam"]]["depth_mm"])
            for p in branches.values()
            for u in p.values()
        )
        count = math.floor(joint_depth / 75)
        for key, sides in branches.items():
            group = [beams[q["beam"]] for q in sides.values()]
            bm = sum(float(q["Mr_kNm"]) for q in group)
            area = sum(float(q["bars_per_face"]) * A(float(q["bar_mm"])) for q in group)
            # Lower joint strength bracket. Do not credit beam confinement or a positive Vcol.
            width = min([b] + [float(u["width_mm"]) for u in group])
            vc = width * b * math.sqrt(fc) / 1000
            vj = 1.25 * 550 * area / 1000
            required = max(vj - vc, 0) * 1000 / 415
            available = count * 8 * A(16)
            strength = sum(c["mr_linear_kNm"] for c in support)
            extended = sum(c["mr_combined_kNm"] for c in support)
            result.append(
                {
                    "storey": l,
                    "node": node,
                    "axis": "XY"[key],
                    "columns": " ".join(r["column"] for r in support),
                    "beams": " ".join(r["beam"] for r in group),
                    "receiver": max(int(r["receiver"]) for r in group),
                    "roof": int(l == 25),
                    "beam_kNm": bm,
                    "column_linear_kNm": strength,
                    "column_range_kNm": extended,
                    "ratio_linear": strength / bm if l != 25 else "",
                    "ratio_range": extended / bm if l != 25 else "",
                    "width_mm": width,
                    "size_mm": b,
                    "fck_MPa": fc,
                    "joint_demand_kN": vj,
                    "concrete_kN": vc,
                    "ties_needed_mm2": required,
                    "ties_assumed_mm2": available,
                    "tie_use": required / available,
                }
            )
    return result


def export(path, rows):
    if args.write:
        save(path, rows)
    elif path.exists():
        assert audit.rows(path) == [{k: str(v) for k, v in r.items()} for r in rows], (
            path
        )
        print("Verified", path.name, flush=True)


def main(outputs, dest):
    assert not args.write or not any(dest.glob("Frame*56.csv"))
    geometry = {
        q["column"]: q for q in checked(PUBLIC / "REVIEW_55/FrameColumns55.csv", C55)
    }
    bs = beams()
    cases, summary, member, definitions = envelope(outputs, geometry)
    floors = [q.copy() for q in summary if q["bars"] != 60]
    cols, edges, nodes = frame(outputs, bs, geometry, member, definitions, floors)
    js = joints(bs, cols, edges, nodes)
    for q in floors:
        lev = q["storey"]
        g = [r for r in cols if r["storey"] == lev]
        group = [r for r in bs.values() if int(r["storey"]) == lev]
        assert len(g) == 18 and len(group) == 30
        for key in (
            "excess_kN",
            "excess_pct",
            "excess_plus_kN",
            "excess_plus_pct",
            "vt_use",
            "clear_vt",
            "clear_stress",
            "N_linear_ref040",
        ):
            q[key] = max(r[key] for r in g)
        q.update(
            nominal_flags=sum(r["ref040"] > 1 for r in g),
            plus_flags=sum(r["ref040_plus"] > 1 for r in g),
            clear_over=sum(r["clear_vt"] > 1 for r in g),
            clear_open=sum(r["pitch_mm"] == "" for r in g),
            beam=max(float(r["peak"]) for r in group if r["receiver"] == "0"),
            receiver30=max(
                (float(r["peak"]) for r in group if r["receiver"] == "1"), default=""
            ),
            receiver0=max(
                (float(r["zero_peak"]) for r in group if r["receiver"] == "1"),
                default="",
            ),
        )
    for group, keys in [
        (
            floors,
            [
                "ref040",
                "ref040_plus",
                "pmm",
                "pmm_002_plus",
                "sample_max",
                "N_linear_ref040",
                "clear_stress",
                "clear_vt",
                "vt_use",
                "plus_floor_excess_kN",
                "plus_floor_mean_use",
            ],
        ),
        ([r for r in summary if r["bars"] == 60], ["pmm", "pmm_002_plus"]),
        (js, ["tie_use"]),
    ]:
        for k in keys:
            t = max(group, key=lambda r: r[k])
            print(k, t["storey"], t[k])
    for k in ("ratio_linear", "ratio_range"):
        print(
            k,
            min(r[k] for r in js if r[k] != ""),
            sum(r[k] <= 1.2 for r in js if r[k] != ""),
        )
    print(
        "nominal, plus, clear vt, clear open",
        *(
            sum(q[k] for q in floors)
            for k in ("nominal_flags", "plus_flags", "clear_over", "clear_open")
        ),
    )
    labels = (
        "storey",
        "beam",
        "receiver",
        "cage",
        "width_mm",
        "depth_mm",
        "bar_mm",
        "bars_per_face",
        "layers",
        "side_each",
        "side_mm",
        "link_mm",
        "legs",
        "pitch_mm",
        "cover_mm",
        "fck_MPa",
        "fy_MPa",
        "tie_credit_MPa",
        "clear_mm",
        "clear_m",
        "margin_mm",
        "Mr_kNm",
        "bending_use",
        "vt_use",
        "saved30_flex",
        "peak",
        "zero_flex",
        "zero_vt",
        "zero_peak",
    )
    tables = {
        "FrameFloors": floors,
        "FrameCases": cases,
        "FrameColumns": cols,
        "FrameOptions": [r for r in summary if r["bars"] == 60],
        "FrameJoints": js,
        "FrameBeams": [{k: r[k] for k in labels} for r in bs.values()],
    }
    assert not any(k.startswith("openseespy") for k in sys.modules)
    for key, rows in tables.items():
        assert rows and all(r.keys() == rows[0].keys() for r in rows), key
        assert all(
            math.isfinite(v) for r in rows for v in r.values() if isinstance(v, float)
        )
        print(key, len(rows))
    if args.write:
        dest.mkdir(parents=True, exist_ok=True)
    for key, rows in tables.items():
        export(dest / (key + "56.csv"), rows)


def compression_check(cage, level, bound, names, base):
    """Bind each floor to its own moments. Preserve contemporaneous base reactions."""
    if level == 1:
        mx, my = [np.column_stack([base[a][k] for a in names]) for k in (1, 2)]

    def check(axial, factor, law):
        def use(n, y, z):
            return code.column_use(
                cage,
                n,
                y,
                z,
                size=1400,
                edge=56,
                fck=50,
                fy=550,
                height_mm=3800 if level == 13 else 4000,
                curve=law,
            )

        end_count = 1 if level == 1 else 2
        v = use(
            np.repeat(axial, end_count, axis=1),
            bound[:, 0] * factor,
            bound[:, 1] * factor,
        )
        u = max(v.max(), use(axial, 0.0, 0.0).max())
        if level == 1:
            u = max(u, use(axial, -my * factor, mx * factor).max())
        return u

    return check


def extension(outputs, dest):
    """One-storey extension; axial redistribution is a separate mathematical sensitivity."""
    files = ("FrameTransition", "FrameTransitionBeams", "FrameRebalance")
    assert not args.write or all(
        not (dest / (name + "56.csv")).exists() for name in files
    )
    assert shutil.disk_usage(outputs).free > 18 * 2**30
    cols = {
        r["column"]: r for r in checked(PUBLIC / "REVIEW_55/FrameColumns55.csv", C55)
    }
    bs = beams()
    schedule = checked(
        PUBLIC / "REVIEW_54/ReceiverRC54.csv",
        "ef245ed886b6392c1153b48e433025c69aefce2d4d58d5f1c361c2e8a9f3d06f",
    )
    rc = {
        (r["beam"], int(r["column_mm"])): r
        for r in schedule
        if r["diameter_mm"] == "482.6"
    }
    s13 = []
    for name, q in bs.items():
        if int(q["storey"]) != 13:
            continue
        v = lambda k, row=q: float(row[k])
        n = round((6 - v("clear_m")) / 0.65)
        assert n in (1, 2)
        length = 6 - 0.7 * n
        weight = 3 * v("extra_kN_m")
        sway = v("gravity_kN") + weight + 2.8 * v("Mr_kNm") / length
        pull = 0.0
        if int(q["receiver"]):
            base, alt = [rc[name, size] for size in (1300, 1400)]
            assert math.isclose(length, float(alt["clear_m"]))
            # Bound reaction growth by scaling the full old floor shear, including gravity.
            pull = v("T1_pull_kN") * float(alt["share"]) / float(base["share"])
        V = 1.02 * max(
            sway, pull + weight, v("V_hist_kN"), v("V_linear_kN"), v("V_saved_cap_kN")
        )

        def check(vv, v=v):
            return hoop(
                v("width_mm"),
                v("depth_mm"),
                v("d_mm"),
                v("b1_mm"),
                v("d1_mm"),
                vv,
                max(v("T_hist_kNm"), v("T_linear_kNm")),
                v("link_mm"),
                v("legs"),
                v("pitch_mm"),
            )["vt_use"]

        zero = check(1.02 * (float(alt["V_floor_kN"]) + weight)) if pull else ""
        # Keep former larger moment, since both lever arms and clear spans do not grow.
        use = max(check(V), v("peak"))
        s13.append(
            {
                "beam": name,
                "receiver": q["receiver"],
                "clear_m": length,
                "margin_mm": 250 * length - v("depth_mm"),
                "sway_kN": sway,
                "pull_upper_kN": pull,
                "V_kN": V,
                "vt_use": check(V),
                "saved30_use": use,
                "zero_vt": zero,
            }
        )
    assert len(s13) == 30 and min(r["margin_mm"] for r in s13) >= 0
    cage, curve, low, tie = ax.curves(1400, 56, 50)
    trial = []
    for name, q in cols.items():
        l = int(q["storey"])
        if l != 13:
            continue
        t = max(float(q["T_hist_kNm"]), float(q["T_linear_kNm"]))
        v = max(float(q["V_kN"]), float(q["V_sway_kN"]) * 3800 / 2650)

        def trans(s, v=v, t=t):
            return hoop(1400, 1400, 1324, 1248, 1248, v, t, 16, 8, s)

        trial.append(
            {
                "storey": 13,
                "column": name,
                "size_mm": 1400,
                "bars": 56,
                "bar_mm": 40,
                "fck_MPa": 50,
                "legs": 8,
                "link_mm": 16,
                "pitch_mm": 60,
                "ash_use": tie["ash_use"] * 0.8,
                "clear_height_mm": 2650,
                "V_clear_kN": v,
                "T_kNm": t,
                "vt75": trans(75)["vt_use"],
                "vt60": trans(60)["vt_use"],
                "stress_use": trans(60)["stress_use"],
            }
        )
    assert len(trial) == 18
    base53 = [r for r in ax.previous("ColumnBase53") if r["option"] == "1400-56Ø40"]
    records = checked(PUBLIC / "REVIEW_55/FrameSources55.csv", S55)
    findings = []
    for case in old.sources(outputs):
        assert (
            psutil.virtual_memory().available > 4.25 * 2**30
            and shutil.disk_usage(outputs).free > 18 * 2**30
        )
        job = case["job"]
        _, g, _, full, peaks, _, matrix, _, _, start, h = old.load(outputs, case)
        (src,) = [q for q in records if q["job"] == job and q["family"] == "Column"]
        audit.sha(h / src["filename"], src["sha256"])
        audit.sha(h / "Full_Recorder_Index.json", src["index_sha256"])
        levels = np.array([1 + full["storey_of"][str(t)] for t in g["tags"]])
        refs = {r["column"]: r for r in base53 if r["job"] == job}
        base = ax.reactions(h, matrix[:, 0], refs)
        for l in range(1, 14):
            idx = np.where(levels == l)[0]
            names = [g["members"][i] for i in idx]
            assert len(names) == 18 and all(int(cols[a]["storey"]) == l for a in names)
            n = matrix[:, 1 + idx]
            coords = np.array(
                [[1.0, float(cols[a]["x_m"]), float(cols[a]["y_m"])] for a in names]
            )
            # Equal axial stiffness best-fit plane. Preserve resultant and both first moments in each state.
            plane = n @ coords @ np.linalg.inv(coords.T @ coords) @ coords.T
            np.testing.assert_allclose(plane @ coords, n @ coords, atol=1e-7, rtol=0.0)
            delta = (4 * (13 - l) + 3.8) * 0.27 * 25
            keep = [1] if l == 1 else [0, 1]
            bound = peaks[2, idx, :, :][:, keep, 4:6].reshape(-1, 2) * 1.00001 + 0.0001
            pmm = compression_check(cage, l, bound, names, base)
            for mix in (0.0, 0.5, 1.0):
                proposed = n + mix * (plane - n)
                nplus = 1.05 * (proposed + delta)

                control = ax.critical(nplus, names, [""] * 18)
                findings.append(
                    {
                        "job": job,
                        "storey": l,
                        "mix": mix,
                        "states": len(n),
                        "column": control[1],
                        "peak_record_s": start + matrix[control[3], 0],
                        "added_kN": delta,
                        "max_transfer_kN": abs(proposed - n).max(),
                        "tension_kN": max(0.0, -proposed.min()),
                        "peak_kN": proposed.max(),
                        "ref040": proposed.max() / 39200,
                        "ref040_plus": nplus.max() / 39200,
                        "nominal": pmm(proposed, 1.0, curve),
                        "nominal_plus": pmm(nplus, 1.05, curve),
                        "pmm_002_plus": pmm(nplus, 1.05, low),
                    }
                )
        print(job, "S13 extension checked", flush=True)
    assert len(findings) == 351
    for table, name in zip((trial, s13, findings), files, strict=True):
        assert all(
            math.isfinite(v) for r in table for v in r.values() if isinstance(v, float)
        )
        print(name, len(table))
    for table, name in zip((trial, s13, findings), files, strict=True):
        export(dest / (name + "56.csv"), table)


def redistribute(n, coords, upper):
    """Find one admissible distribution or fail. Never applied to model loads.

    Fix compressed lines that cross the target and balance all three residuals
    on other lines by a minimum-norm correction. No optimum is asserted.
    """
    assert n.shape[1] == 18 and coords.shape == (18, 3)
    p = n.copy()
    for _ in range(18):
        hit = p >= upper
        violating = (p > upper + 1e-8).any(axis=1)
        if not violating.any():
            break
        ix = np.flatnonzero(violating)
        groups, which = np.unique(hit[ix], axis=0, return_inverse=True)
        for j, fixed in enumerate(groups):
            ind = ix[which == j]
            c = coords[~fixed]
            assert np.linalg.matrix_rank(c) == 3
            extra = (p[np.ix_(ind, fixed)] - upper) @ coords[fixed]
            p[np.ix_(ind, fixed)] = upper
            p[np.ix_(ind, ~fixed)] += extra @ np.linalg.inv(c.T @ c) @ c.T
    assert (p <= upper + 1e-7).all()
    assert np.max(abs((p - n) @ coords)) < 1.0e-6
    return p


def targets(outputs, dest):
    """Test internal axial reallocation only. Its transfer mechanism remains unknown."""
    path = dest / ("FrameBase60_56.csv" if args.target60 else "FrameRelief56.csv")
    assert not args.write or not path.exists()
    cols = {
        q["column"]: q for q in checked(PUBLIC / "REVIEW_55/FrameColumns55.csv", C55)
    }
    base53 = [r for r in ax.previous("ColumnBase53") if r["option"] == "1400-56Ø40"]
    records = checked(PUBLIC / "REVIEW_55/FrameSources55.csv", S55)
    cage, curve, low, _ = ax.curves(1400, 60 if args.target60 else 56, 50)
    rows = []
    for case in old.sources(outputs):
        assert (
            psutil.virtual_memory().available > 4.25 * 2**30
            and shutil.disk_usage(outputs).free > 18 * 2**30
        )
        job = case["job"]
        _, g, _, full, peaks, _, matrix, _, _, start, h = old.load(outputs, case)
        (src,) = [q for q in records if q["job"] == job and q["family"] == "Column"]
        audit.sha(h / src["filename"], src["sha256"])
        audit.sha(h / "Full_Recorder_Index.json", src["index_sha256"])
        levels = np.array([1 + full["storey_of"][str(t)] for t in g["tags"]])
        refs = {r["column"]: r for r in base53 if r["job"] == job}
        base = ax.reactions(h, matrix[:, 0], refs)
        for level in range(1, 2 if args.target60 else 14):
            idx = np.where(levels == level)[0]
            names = [g["members"][i] for i in idx]
            coords = np.array(
                [[1.0, float(cols[a]["x_m"]), float(cols[a]["y_m"])] for a in names]
            )
            original = 1.05 * (
                matrix[:, 1 + idx] + (4 * (13 - level) + 3.8) * 0.27 * 25
            )
            keep = [1] if level == 1 else [0, 1]
            bound = peaks[2, idx, :, :][:, keep, 4:6].reshape(-1, 2) * 1.00001 + 0.0001
            pmm = compression_check(cage, level, bound, names, base)
            for ratio in (0.4, 0.38):
                limit = ratio * 50 * 1400**2 / 1000
                result = redistribute(original, coords, limit)
                change = result - original
                total = np.maximum(change, 0).sum(axis=1)

                _, source, _, step = ax.critical(-change, names, [""] * 18)
                _, sink, _, at = ax.critical(change, names, [""] * 18)
                rows.append(
                    {
                        "job": job,
                        "storey": level,
                        "target": ratio,
                        "limit_kN": limit,
                        "states": len(result),
                        "changed_states": int((total > 1.0e-6).sum()),
                        "before_ref040": original.max() / 39200,
                        "after_ref040": result.max() / 39200,
                        "max_compression_kN": result.max(),
                        "tension_kN": max(0.0, -result.min()),
                        "peak_shift_kN": total.max(),
                        "record_s": start + matrix[total.argmax(), 0]
                        if total.max() > 0
                        else "",
                        "sender": source if total.max() > 0 else "",
                        "released_kN": max(0.0, -change.min()),
                        "sender_record_s": start + matrix[step, 0]
                        if total.max() > 0
                        else "",
                        "receiver": sink if total.max() > 0 else "",
                        "received_kN": max(0.0, change.max()),
                        "receiver_record_s": start + matrix[at, 0]
                        if total.max() > 0
                        else "",
                        "force_error_kN": abs(change.sum(axis=1)).max(),
                        "moment_error_kNm": abs(change @ coords[:, 1:]).max(),
                        "nominal_plus": pmm(result, 1.05, curve),
                        "pmm_002_plus": pmm(result, 1.05, low),
                    }
                )
        print(job, "arithmetic targets", flush=True)
    assert len(rows) == (18 if args.target60 else 234) and all(
        math.isfinite(v) for r in rows for v in r.values() if isinstance(v, float)
    )
    export(path, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--write", action="store_true")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--extension", action="store_true")
    stages.add_argument("--targets", action="store_true")
    stages.add_argument("--target60", action="store_true")
    args = parser.parse_args()
    action = (
        targets
        if args.targets or args.target60
        else extension
        if args.extension
        else main
    )
    action(args.outputs.resolve(), args.destination.resolve())
