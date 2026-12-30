"""Fixed-action frame schedules. No solver or building launch.

[REF docs/source/docs/validation/20261230_REVIEW55/frame55.py.md]
[REF README_frame.md]
"""

import argparse
import itertools
import math
import shutil
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "20261230_REVIEW53"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "20261230_REVIEW52"))

from beams52 import checked, mapped
from columns53 import LINEAR, PUBLIC, audit, code, np, old, psutil, rd, save

ROOT = PUBLIC / "REVIEW_54"
COVER, AGG, FY, FYS = 40, 20, 550, 415
A = code.bar_area
Z = 0.87 * FYS


def load_actions(outputs):
    cm = outputs / "OutriggerBeams/T1/Nonlinear_M0_M6"
    model = audit.read(
        cm.parent / "Cases/M5/OpenSees_Complete_Model_Data_V118.json",
        "d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d",
    )
    bars = audit.read(
        cm / "Bars/M5/Reinforcement_Design.json",
        "88c2847c966ae2ffb71a93ef4c3447ffebdac7c7aeb0cbefdca645b60d79d3c2",
    )
    ref = checked(
        ROOT / "AxialSchedule54.csv",
        "46dd087386ff94050db4a8a4b2756d0e8a00fd8679feb62b96d7d3df6c42da76",
    )
    floors = {int(q["storey"]): q for q in ref}
    alt = checked(
        ROOT / "ReceiverRC54.csv",
        "ef245ed886b6392c1153b48e433025c69aefce2d4d58d5f1c361c2e8a9f3d06f",
    )
    special = {
        q["beam"]: q
        for q in alt
        if q["diameter_mm"] == "482.6" and q["column_mm"] == "1300"
    }
    spans = {s["beam"]: s for s in rd.beam_zones(model)}
    zones = mapped(bars)
    assert len(spans) == 750 and len(special) == 56 and len(floors) == 25
    assert all(
        float(bars["sections"][q["matched_id"]]["cover_mm"]) == 25
        for q in zones.values()
    )
    by_beam, by_col = defaultdict(list), defaultdict(list)
    for i, digest in enumerate(LINEAR):
        src = audit.read(cm / f"Linear/T1_M{i}_AISC.json", digest)
        assert src["share"] == 0.3
        assert len(src["beams_present_bars"]) == 1778 and len(src["columns"]) == 450
        for q in src["beams_present_bars"]:
            assert zones[q["beam"], q["zone"]]["matched_id"] == q["cage"]
        for row in src["columns"]:
            by_col[row["column"]].append(row)
        by_span = defaultdict(dict)
        for q in src["beams"]:
            assert q["zone"] not in by_span[q["beam"]]
            by_span[q["beam"]][q["zone"]] = q
        assert set(by_span) == set(spans)
        for name, values in by_span.items():
            span = spans[name]
            assert sorted(j for q in values.values() for j in q["segments"]) == sorted(
                span["segments"]
            )
            clear = 6.0 - sum(span["half_width_m"])
            a, b = values["START"], values["END"]
            sway = (
                1.4
                * max(
                    a["Mr_hogging_kNm"] + b["Mr_sagging_kNm"],
                    a["Mr_sagging_kNm"] + b["Mr_hogging_kNm"],
                )
                / clear
            )
            for q in values.values():
                simple = q["V_capacity_kN"] - sway
                assert simple >= 0 and q["N_compression_kN"] == q["N_tension_kN"] == 0
                by_beam[name].append(dict(q, gravity=simple, layout=f"M{i}"))
    assert len(by_col) == 450 and all(len(v) == 7 for v in by_col.values())
    # Do not equate independent envelopes to simultaneous actions.
    native, sources = defaultdict(list), []
    for case in old.sources(outputs):
        assert (
            psutil.virtual_memory().available > 4.25 * 2**30
            and shutil.disk_usage(outputs).free > 18 * 2**30
        )
        target = outputs / old.LOCATIONS[case["variant"]] / "Runs" / case["job"]
        done = audit.read(target / "Finished.json", case["finished_sha256"])
        job = audit.read(target / "Identity.json", done["identity_sha256"])["job"]
        assert job["id"] == case["job"] and done["gate"]["accepted_states"] == int(
            case["states"]
        )
        h = target / done["run"] / "NONLINEAR_RC" / case["axis"]
        full = audit.read(h / "Full_Recorder_Index.json")
        for kind, total in (("Beam", 3300), ("Column", 450)):
            (g,) = [
                g for g in full["native"] if g["file"] == kind + "_Peak_Local_Force.out"
            ]
            assert g["channels"] == [
                f"{c}_{e}" for e in "IJ" for c in ("N", "Vy", "Vz", "T", "My", "Mz")
            ]
            assert len(set(g["tags"])) == len(g["tags"]) == total
            raw = np.loadtxt(h / g["file"]).reshape(3, total, 2, 6)
            sources.append(
                {
                    "job": job["id"],
                    "family": kind,
                    "segments": total,
                    "states": case["states"],
                    "filename": g["file"],
                    "sha256": audit.sha(h / g["file"]),
                    "index_sha256": audit.sha(h / "Full_Recorder_Index.json"),
                    "finished_sha256": case["finished_sha256"],
                }
            )
            np.testing.assert_allclose(raw[2], np.abs(raw[:2]).max(axis=0))
            assert np.isfinite(raw).all()
            parts = defaultdict(list)
            for k, (tag, name) in enumerate(zip(g["tags"], g["source"], strict=True)):
                frame = model["frames"][tag - full["frame_tag_base"]]
                assert frame["category"] == kind.upper() and frame["object"] == name
                if kind == "Beam":
                    assert frame["basis"][2] == [0, 0, 1]
                parts[name].append(k)
            assert set(parts) == set(by_beam if kind == "Beam" else by_col)
            for name, indices in parts.items():
                n, vy, vz, t, my, mz = raw[2, indices].max(axis=(0, 1))
                native[kind, name].append(
                    {
                        "job": job["id"],
                        "N": n,
                        "V": math.hypot(vy, vz),
                        "T": t,
                        "My": my,
                        "Mz": mz,
                    }
                )
    return model, spans, by_beam, by_col, native, floors, special, sources


def positions(n, legs):
    """Nominal support lines counting from the first outer bar, corners included."""
    indices = [round(i * (n - 1) / (legs - 1)) + 1 for i in range(legs)]
    assert (
        len(set(indices)) == legs
        and max(b - a for a, b in itertools.pairwise(indices)) <= 2
    )
    return " ".join(map(str, indices))


def hoop(b, D, d, b1, d1, V, T, link, legs, pitch):
    """Two-leg closed perimeter takes combined torsion and shear. Zero concrete credit in total."""
    ve = V + 1600 * T / b
    stress = 1.0e3 * ve / (b * d)
    outer = (1.0e6 * T / (b1 * d1) + 1.0e3 * V / (2.5 * d1)) * pitch / (2 * Z * A(link))
    area = max(1.0e3 * ve / d, 0.4 * b) * pitch / (Z * A(link) * legs)
    return {
        "Ve_kN": ve,
        "stress_MPa": stress,
        "stress_use": stress / 4,
        "outer_use": outer,
        "legs_use": area,
        "vt_use": max(stress / 4, outer, area),
    }


@lru_cache(None)
def cages(b, D):
    choices = []
    for link in (12, 16, 20):
        e = COVER + link
        side = 4
        assert 2 * side * A(16) >= 0.001 * b * D
        for bar in (25, 32, 36, 40):
            gap = max(bar, AGG + 5)
            c = e + bar / 2
            b1, d1 = b - 2 * c, D - 2 * c
            for n in range(4, 1 + int((b - 2 * e + gap) // (bar + gap))):
                dx = b1 / (n - 1)
                if dx > 300 or dx - bar < gap - 1.0e-8:
                    continue
                for layers in (1, 2):
                    # Equal top and bottom over the entire beam, including the middle.
                    y = [c + j * (bar + gap) for j in range(layers)]
                    d = D - sum(y) / layers
                    ratio = n * layers * A(bar) / (b * d)
                    if not code.beam_minimum_ratio(45, FY) <= ratio <= 0.025:
                        continue
                    side_pitch = d1 / (side + 1)
                    if (
                        side_pitch - y[-1] + c - (bar + 16) / 2 < gap
                        or side_pitch > 300
                    ):
                        continue
                    bars = [(z, n * A(bar)) for j in y for z in (j, D - j)]
                    bars += [
                        (c + j * side_pitch, 2 * A(16)) for j in range(1, side + 1)
                    ]
                    curve = code.interaction(b, D, bars, 45.0, FY)
                    mr = float(code.moment_capacity(curve, 0.0))
                    # Check the observed small axial range on both sides of zero.
                    limits = np.array([-2.0, 0.0, 2.0])
                    low = float(code.moment_capacity(curve, limits).min())
                    # Place vertical legs at bar lines. No unsupported double gaps.
                    step = 2 if 2 * dx <= 300 else 1
                    legs = 1 + math.ceil((n - 1) / step)
                    legs = max(4, legs)
                    assert (
                        legs <= n
                        and math.ceil((n - 1) / (legs - 1)) * dx <= 300 + 1.0e-7
                    )
                    for pitch in (100, 75):
                        assert pitch <= min(100, 8 * 16, d / 4)
                        # Approximate steel volume per metre incl. 4 side crossties but no hooks.
                        volume = (
                            2 * n * layers * A(bar)
                            + 2 * side * A(16)
                            + A(link) * (legs * (D - 2 * e) + 6 * (b - 2 * e)) / pitch
                        )
                        choices.append(
                            {
                                "width_mm": b,
                                "depth_mm": D,
                                "bar_mm": bar,
                                "bars_per_face": n * layers,
                                "layers": layers,
                                "bars_per_layer": n,
                                "face_pct": ratio * 100,
                                "clear_mm": dx - bar,
                                "layer_clear_mm": gap if layers == 2 else "",
                                "side_each": side,
                                "side_mm": 16,
                                "side_spacing_mm": side_pitch,
                                "link_mm": link,
                                "legs": legs,
                                "crossties_vertical": legs - 2,
                                "crossties_side": side,
                                "pitch_mm": pitch,
                                "cover_mm": COVER,
                                "fy_MPa": FY,
                                "tie_credit_MPa": FYS,
                                "d_mm": d,
                                "b1_mm": b1,
                                "d1_mm": d1,
                                "Mr_kNm": mr,
                                "low_kNm": low,
                                "steel_index_mm2": volume,
                            }
                        )
    return sorted(choices, key=lambda q: q["steel_index_mm2"])


def alternatives(b, D, length, actions, extra):
    # Increment only the current span's simple gravity load when widening the web.
    moment = max(actions["M_linear_kNm"], actions["M_hist_kNm"]) + extra * 6**2 / 8
    torque = max(actions["T_linear_kNm"], actions["T_hist_kNm"])
    eq = moment + torque * (1 + D / b) / 1.7
    for cage in cages(b, D):
        bend = eq / cage["low_kNm"]
        if bend > 1.25:
            continue
        sway = actions["gravity_kN"] + extra * 3 + 2 * 1.4 * cage["Mr_kNm"] / length
        shear = 1.02 * max(
            actions["V_linear_kN"],
            actions["V_saved_cap_kN"],
            actions["V_hist_kN"],
            sway,
            actions["T1_pull_kN"] + extra * 3,
        )
        checks = hoop(
            b,
            D,
            cage["d_mm"],
            cage["b1_mm"],
            cage["d1_mm"],
            shear,
            torque,
            cage["link_mm"],
            cage["legs"],
            cage["pitch_mm"],
        )
        apex = (
            (actions["T1_transfer_kNm"] + extra * length**2 / 8) / (2 * cage["low_kNm"])
            if actions["T1_transfer_kNm"]
            else 0.0
        )
        peak = max(bend, apex, checks["vt_use"])
        yield dict(
            cage,
            **checks,
            M_equiv_kNm=eq,
            bending_use=bend,
            V_sway_kN=sway,
            V_kN=shear,
            peak=peak,
            extra_kN_m=extra,
            saved30_flex=apex,
        )


def consolidate(pools):
    """Greedily reuse schedules within each geometry, preserving each beam's own checks."""
    selected = {}
    for options in pools.values():
        while options:
            match = defaultdict(list)
            for name, group in options.items():
                for r in group:
                    key = tuple(
                        r[k]
                        for k in (
                            "bar_mm",
                            "bars_per_face",
                            "layers",
                            "link_mm",
                            "pitch_mm",
                        )
                    )
                    match[key].append((name, r))
            best = min(
                match.values(),
                key=lambda g: (
                    -len(g),
                    g[0][1]["steel_index_mm2"],
                    max(z["peak"] for _, z in g),
                ),
            )
            for name, r in best:
                selected[name] = r
                del options[name]
    return selected


def extreme(items, key):
    return max(items, key=lambda r: abs(r[key]))


def beam_schedule(spans, beam, native, floors, special):
    rows, ends = [], []
    pools = defaultdict(dict)
    inputs = {}
    for name, span in spans.items():
        linear = beam[name]
        histories = native["Beam", name]
        assert len(histories) == 9 and max(r["N"] for r in histories) <= 2
        assert max(r["Mz"] for r in histories) < 0.001 and {
            r["span_m"] for r in linear
        } == {6.0}
        ((z, b, D),) = {
            (q["z_m"], int(q["width_mm"]), int(q["depth_mm"])) for q in linear
        }
        level = round(z / 4)
        width = int(floors[level]["size_mm"])
        sides = span["half_width_m"].count(0.65)
        length = 6 - width * sides / 2000.0
        assert sides in (1, 2) and 4 * D <= 1000 * length and b < D <= 1200
        special_ = name in special
        transfer = 0.0
        if special_:
            loc = special[name]
            ratio = float(loc["share"])
            assert math.isclose(length, float(loc["clear_m"]))
            transfer = max(
                r["brace_pull_kN"] * ratio * (1 - ratio) * length
                + r["brace_pull_gravity_kNm"]
                for r in linear
                if "brace_pull_kN" in r
            )
        m = max(
            linear,
            key=lambda r: max(
                abs(r[k]) for k in ("M_hogging_kNm", "M_sagging_kNm", "M_kNm")
            ),
        )
        actions = {
            "M_linear_kNm": rd.MESH_MOMENT
            * max(abs(m[k]) for k in ("M_hogging_kNm", "M_sagging_kNm", "M_kNm")),
            "M_layout": m["layout"],
            "T_linear_kNm": max(abs(r["T_kNm"]) for r in linear),
            "V_linear_kN": max(r["V_analysis_kN"] for r in linear),
            "V_saved_cap_kN": max(r["V_capacity_kN"] for r in linear),
            "gravity_kN": max(r["gravity"] for r in linear),
            "T1_pull_kN": max(r.get("V_brace_pull_kN", 0.0) for r in linear),
            "T1_transfer_kNm": transfer,
            "V_hist_kN": extreme(histories, "V")["V"],
            "V_job": extreme(histories, "V")["job"],
            "M_hist_kNm": extreme(histories, "My")["My"],
            "M_job": extreme(histories, "My")["job"],
            "T_hist_kNm": extreme(histories, "T")["T"],
            "T_job": extreme(histories, "T")["job"],
        }
        base = list(alternatives(b, D, length, actions, 0.0))
        ref = min(q["peak"] for q in base)
        best, choices = ref, base
        # Retain the installed depth. Widen only if the original width has no feasible cage.
        if ref > 1:
            for alt in range(b + 25, D, 25):
                trial = list(
                    alternatives(alt, D, length, actions, 25 * (alt - b) * D / 1.0e6)
                )
                peak = min(q["peak"] for q in trial)
                if peak < best:
                    choices, best = trial, peak
                if best <= 0.98:
                    break
        limit = max(0.98, best)
        usable = [q for q in choices if q["peak"] <= limit]
        least = min(q["steel_index_mm2"] for q in usable)
        pools[usable[0]["width_mm"], D, special_][name] = [
            q for q in usable if q["steel_index_mm2"] <= 1.20 * least
        ]
        inputs[name] = level, b, D, width, length, ref, actions
    assignments = consolidate(pools)
    for name, span in spans.items():
        level, b, D, width, length, ref, actions = inputs[name]
        special_ = name in special
        result = assignments[name]
        receiver = {"zero_flex": ""}
        zero = 0.0
        if special_:
            loc = special[name]
            zero, ratio, w = [float(loc[k]) for k in ("V_floor_kN", "share", "w_kN_m")]
            pull = (zero - 3 * w) / ratio
            transfer = (
                pull * ratio * (1 - ratio) * length
                + (w + result["extra_kN_m"]) * length**2 / 8
            )
            receiver["zero_flex"] = transfer / (2 * result["low_kNm"])
        for label, key in (("saved30", actions["T1_pull_kN"]), ("zero", zero)):
            assert special_ or not key
            if label == "zero":
                receiver[label + "_kN"] = key if key else ""
            receiver[label + "_vt"] = ""
            if key:
                torque = max(actions["T_linear_kNm"], actions["T_hist_kNm"])
                v = max(result["V_kN"], 1.02 * (key + 3 * result["extra_kN_m"]))
                receiver[label + "_vt"] = hoop(
                    result["width_mm"],
                    D,
                    result["d_mm"],
                    result["b1_mm"],
                    result["d1_mm"],
                    v,
                    torque,
                    result["link_mm"],
                    result["legs"],
                    result["pitch_mm"],
                )["vt_use"]
        receiver["zero_peak"] = (
            max(receiver["zero_vt"], receiver["zero_flex"]) if special_ else ""
        )
        state = (
            "Over RC receiver"
            if special_ and receiver["zero_peak"] > 1
            else (
                "Over section"
                if result["peak"] > 1
                else "Receiver open"
                if special_
                else "Within screen"
            )
        )
        rows.append(
            dict(
                storey=level,
                beam=name,
                receiver=int(special_),
                status=state,
                initial_mm=b,
                initial_peak=ref,
                column_mm=width,
                clear_m=length,
                margin_mm=250 * length - D,
                **result,
                **actions,
                **receiver,
                vertical_lines=positions(result["bars_per_layer"], result["legs"]),
                first_link_mm=50,
                zone_2d_mm=2 * result["d_mm"],
                side_total_mm2=8 * A(16),
                side_min_mm2=0.001 * D * result["width_mm"],
            )
        )
        for kind in ("START", "END"):
            ends.append(
                {
                    "zone": kind,
                    "segments": span["segments"],
                    "Mr_hogging_kNm": result["Mr_kNm"],
                    "Mr_sagging_kNm": result["Mr_kNm"],
                }
            )
    return sorted(rows, key=lambda q: (q["storey"], int(q["beam"]))), ends


def column_schedule(model, ends, cols, native, floors):
    joints = rd._joints(model, ends)
    result = []
    for name, linear in cols.items():
        history = native["Column", name]
        ((level, idx),) = {(r["storey"], r["segment"]) for r in linear}
        q = floors[level]
        frame = model["frames"][idx]
        assert frame["object"] == name and frame["category"] == "COLUMN"
        terms = [
            rd._beam_sum(pair)
            for node in frame["nodes"]
            for pair in joints.get(node, {}).values()
        ]
        sway = code.OVERSTRENGTH * max(terms, default=0.0) / frame["length"]
        b, count, bar, link, legs, pitch, fck = [
            int(float(q[k]))
            for k in (
                "size_mm",
                "bars",
                "bar_mm",
                "link_mm",
                "legs",
                "pitch_mm",
                "fck_MPa",
            )
        ]
        assert (bar, link, legs, pitch) == (40, 16, 8, 75)
        c = COVER + link + bar / 2
        dx = (b - 2 * c) / (count // 4)
        h = math.ceil((count // 4) / (legs - 1)) * dx + bar + 2 * link
        ash = max(0.18 * ((b / (b - 2 * COVER)) ** 2 - 1), 0.05) * pitch * h * fck / FYS
        assert (
            h <= 300
            and math.isclose(ash, float(q["Ash_mm2"]))
            and dx - bar >= max(AGG + 5, bar)
        )
        values = {
            "V_linear_kN": max(r["V_analysis_kN"] for r in linear),
            "V_saved_cap_kN": max(r["V_capacity_kN"] for r in linear),
            "V_sway_kN": sway,
            "V_hist_kN": extreme(history, "V")["V"],
        }
        V = max(values.values())
        torque = max(abs(r["T_kNm"]) for r in linear)
        t = extreme(history, "T")["T"]
        checks = hoop(
            b, b, b - c, b - 2 * c, b - 2 * c, V, max(t, torque), link, legs, pitch
        )
        result.append(
            dict(
                storey=level,
                column=name,
                x_m=linear[0]["x_m"],
                y_m=linear[0]["y_m"],
                size_mm=b,
                bars=count,
                bar_mm=bar,
                bars_per_face=count // 4 + 1,
                steel_pct=q["steel_pct"],
                clear_mm=dx - bar,
                cover_mm=COVER,
                link_mm=link,
                legs_each=legs,
                inner_each=legs - 2,
                pitch_mm=pitch,
                lo_mm=max(b, 450, frame["length"] * 1000 / 6),
                h_mm=h,
                lines_each=positions(count // 4 + 1, legs),
                fy_MPa=FY,
                tie_credit_MPa=FYS,
                fck_MPa=fck,
                Ash_mm2=ash,
                ash_use=ash / A(link),
                V_kN=V,
                **values,
                V_job=extreme(history, "V")["job"],
                T_linear_kNm=torque,
                T_hist_kNm=t,
                T_job=extreme(history, "T")["job"],
                **checks,
            )
        )
    return sorted(result, key=lambda r: (r["storey"], int(r["column"])))


def summarize(beams, columns):
    groups = defaultdict(list)
    fields = (
        "width_mm",
        "depth_mm",
        "bars_per_face",
        "bar_mm",
        "layers",
        "bars_per_layer",
        "side_each",
        "side_mm",
        "link_mm",
        "pitch_mm",
        "legs",
        "crossties_vertical",
        "crossties_side",
        "cover_mm",
        "fy_MPa",
        "tie_credit_MPa",
    )
    for r in beams:
        groups[tuple(r[k] for k in fields)].append(r)
    types = []
    for i, (key, g) in enumerate(sorted(groups.items()), 1):
        code_ = f"B{i:02d}"
        for q in g:
            q["cage"] = code_
        types.append(
            dict(
                cage=code_,
                beams=len(g),
                receivers=sum(q["receiver"] for q in g),
                **dict(zip(fields, key)),
                peak=extreme(g, "peak")["peak"],
                over=sum(q["peak"] > 1 for q in g),
                zero_peak=max((q["zero_peak"] for q in g if q["receiver"]), default=""),
                zero_over=sum(q["zero_peak"] > 1 for q in g if q["receiver"]),
            )
        )
    summary = []
    for level in range(1, 26):
        b = [q for q in beams if q["storey"] == level]
        c = [q for q in columns if q["storey"] == level]
        assert len(b) == 30 and len(c) == 18
        seat = [q for q in b if q["receiver"]]
        regular = [q for q in b if not q["receiver"]]
        sizes = Counter((q["width_mm"], q["depth_mm"]) for q in b)
        summary.append(
            {
                "storey": level,
                "beams": len(b),
                "receivers": len(seat),
                "wider": sum(q["width_mm"] > q["initial_mm"] for q in b),
                "sizes": ", ".join(
                    f"{x} × {y} ({n})" for (x, y), n in sorted(sizes.items())
                ),
                "ordinary_peak": extreme(regular, "peak")["peak"],
                "ordinary_beam": extreme(regular, "peak")["beam"],
                "ordinary_over": sum(q["peak"] > 1 for q in regular),
                "receiver_peak": max((r["peak"] for r in seat), default=""),
                "zero_peak": max((q["zero_peak"] for q in seat), default=""),
                "zero_over": sum(q["zero_peak"] > 1 for q in seat),
                "columns": len(c),
                "column_vt": extreme(c, "vt_use")["vt_use"],
                "column": extreme(c, "vt_use")["column"],
                "ash_use": c[0]["ash_use"],
                "column_over": sum(max(q["vt_use"], q["ash_use"]) > 1 for q in c),
            }
        )
    return summary, types


def main(outputs):
    model, spans, beam, cols, native, floors, special, sources = load_actions(outputs)
    beams, ends = beam_schedule(spans, beam, native, floors, special)
    columns = column_schedule(model, ends, cols, native, floors)
    floors, types = summarize(beams, columns)
    assert (
        len(beams) == 750
        and len(columns) == 450
        and sum(r["receiver"] for r in beams) == 56
    )
    assert all(
        q["width_mm"] < q["depth_mm"] <= 1200
        and q["cover_mm"] == 40
        and q["clear_mm"] >= max(25, q["bar_mm"]) - 1.0e-7
        and q["margin_mm"] >= 0
        for q in beams
    )
    assert all(
        q["size_mm"] <= 1400 and q["bar_mm"] <= 40 and q["cover_mm"] == 40
        for q in columns
    )
    tables = {
        "FrameBeams55": beams,
        "FrameColumns55": columns,
        "FrameFloors55": floors,
        "FrameCages55": types,
        "FrameSources55": sources,
    }
    for rows in tables.values():
        assert all(
            q.keys() == rows[0].keys()
            and all(math.isfinite(v) for v in q.values() if isinstance(v, float))
            for q in rows
        )
    return tables


def restraints(dest):
    """IS 456 §26.5.3.2(b). Add one-way ties wherever the nominal pattern skips a face bar."""
    result = []
    for family in ("Beam", "Column"):
        beam = family == "Beam"
        for q in audit.rows(dest / f"Frame{family}s55.csv"):
            n = int(q["bars_per_layer" if beam else "bars_per_face"])
            db, link, pitch = (int(q[k]) for k in ("bar_mm", "link_mm", "pitch_mm"))
            props = list(
                map(int, q["vertical_lines" if beam else "lines_each"].split())
            )
            missing = sorted(set(range(1, n + 1)) - set(props))
            dx = float(q["clear_mm"]) + db
            spacing = max(b - a for a, b in itertools.pairwise(props)) * dx
            side = float(q["side_spacing_mm"]) if beam else 0.0
            provided = (
                COVER + link + db / 2 + db + float(q["layer_clear_mm"])
                if beam and q["layer_clear_mm"]
                else None
            )
            inner = "" if provided is None else provided - 3 * db
            assert props[0] == 1 and props[-1] == n and (inner == "" or inner >= 0)
            assert (
                max(spacing, side) <= min(48 * link, 300)
                and max(db / 4, 8) <= 10 <= link
            )
            result.append(
                {
                    "family": family,
                    "storey": q["storey"],
                    "member": q[family.lower()],
                    "line_count": n,
                    "restrained_lines": " ".join(map(str, props)),
                    "spacing_mm": spacing,
                    "side_spacing_mm": side if beam else "",
                    "limit_48d_mm": 48 * link,
                    "intermediate_lines": " ".join(map(str, missing)),
                    "directions": 1 if beam else 2,
                    "additional_per_direction": len(missing),
                    "extra_tie_mm": 10 if missing else "",
                    "pitch_mm": pitch,
                    "extra_shear_credit": 0,
                    "hook_tail_mm": max(65, 6 * link),
                    "extra_tail_mm": 65 if missing else "",
                    "inner_margin_mm": inner,
                }
            )
    assert len(result) == len({(r["family"], r["member"]) for r in result}) == 1200
    return {"FrameRestraint55": result}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument(
        "--restraints",
        action="store_true",
        help="Add the supplemental bar support table.",
    )
    args = p.parse_args()
    if sys.platform == "win32":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    dest = args.destination.resolve()
    assert not dest.is_relative_to(args.outputs.resolve() / "OutriggerBeams")
    if args.restraints:
        assert not (dest / "FrameRestraint55.csv").exists()
        tables = restraints(dest)
    else:
        assert not any(dest.glob("Frame*55.csv"))
        tables = main(args.outputs.resolve())
    assert not any("openseespy" in k for k in sys.modules)
    dest.mkdir(parents=True, exist_ok=True)
    for table, rows in tables.items():
        save(dest / (table + ".csv"), rows)
        print(table, len(rows))
