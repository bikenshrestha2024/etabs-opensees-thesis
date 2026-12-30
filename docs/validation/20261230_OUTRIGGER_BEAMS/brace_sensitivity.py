"""Postprocess the common Trial 1 M5 receiver cages. No solver or queue access.

Usage from the repo root: python -B docs/validation/20261230_OUTRIGGER_BEAMS/brace_sensitivity.py <outputs> <new folder>
[REF README.md beside this file, T1_BRACE_SCREEN and T1_NBC under BEAM650X1050, AISC 341-22 F2.3]
"""
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from components.nbc105 import rc_section_design as rc, reinforcement_design as rd
from components.ui.trial_sizes import _schedule
from screen_sizes import tube

SOURCE = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_NBC/Receivers.csv"
STUDY = Path("OutriggerBeams/T1/Nonlinear_M0_M6")
SIZES = [(406.4, 20), (406.4, 21), (406.4, 22), (419.1, 20), (457, 20)]
ZONES = ("START", "MIDDLE", "END")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def faces(cage):
    """Match both longitudinal faces to saved Fe550 fibre areas and layer depths."""
    bars = json.loads(cage["fibres_y_z_mm_area_mm2"])
    require([float(cage[k]) for k in ("width_mm", "depth_mm", "fy_MPa", "fck_MPa", "pitch_mm")]
            == [950, 1150, 550, 45, 100], cage["id"])
    for sign in (1, -1):
        layers = Counter((round(575 - sign*z, 5), round(math.sqrt(4*a/math.pi), 4))
                         for _, z, a in bars if sign*z > 400)
        diameter, = {d for _, d in layers}
        face = rc.Face(sum(layers.values()), diameter, len(layers))
        require(len(set(layers.values())) == 1 and len(layers) in (1, 2)
                and sorted(pos for pos, _ in layers) == [v for v, _ in face.positions(41)], cage["id"])
        yield face


def read_inputs(outputs):
    common = outputs / STUDY
    run = common / "Prepared/OutriggerBeamsT1_M5_Gorkha_XY_ULS_1/M5_Gorkha_XY_ULS_1"
    _schedule(run, outputs)
    linear = common / "Linear/T1_M5_AISC.json"
    steel = run / "Reinforcement_Design.json"
    model, design = (json.loads(p.read_bytes()) for p in (linear, steel))
    require(model["model_sha256"] == design["model_sha256"] == "d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d"
            and model["share"] == .3 and len(model["braces"]) == 112, "M5 model")
    with SOURCE.open(encoding="utf-8-sig", newline="") as handle:
        source = list(csv.DictReader(handle))
    span = {r["beam"]: r for r in source}
    receivers = {r["beam"] for r in model["beams"] if "apex_node" in r}
    require(len(receivers) == len(source) == 56 and receivers == set(span), "receiver list")
    require(all(r["section"] == "406.4*20 CHS" and math.isclose(r["effective_length_m"], 4.841487374764079)
                for r in model["braces"]), "brace geometry")
    keys = {(beam, z) for beam in receivers for z in ZONES}
    zones = {(r["beam"], r["zone"]): r for r in model["beams"] if r["beam"] in receivers}
    held = {(r["beam"], r["zone"]): r["cage"] for r in model["beams_present_bars"] if r["beam"] in receivers}
    ids = {(r["member"], r["zone"]): r["matched_id"] for r in design["frame_map"]
           if r["kind"] == "BEAM" and r["member"] in receivers}
    require(zones.keys() == keys and ids == held and ids.keys() == keys, "common cages")
    for beam, geo in span.items():
        mid = zones[beam, "MIDDLE"]
        require(math.isclose(float(geo["left_m"]) + float(geo["right_m"]), model["clear_spans_m"][beam])
                and math.isclose(float(geo["apex_30_kN"]), mid["brace_pull_kN"])
                and math.isclose(mid["z_m"], {13: 51.8, 25: 99.6}[int(geo["storey"])]), "receiver geometry")
    for path in (SOURCE, linear, steel):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
    return span, zones, {k: design["sections"][v] for k, v in ids.items()}


def limits(row, cage, pair, shear):
    checks = [rc._beam_hoop_limits(rd.MESH_SHEAR * shear, row["T_kNm"], width=950, depth=1150,
              edge=41, tension=f, fck=45, fy=550, hinge=True, smallest_bar=min(p.diameter for p in pair),
              tie_centre=31) for f in pair]
    bar = rc.bar_area(float(cage["link_mm"]))
    return (max(q[2] for q in checks)*100 / (float(cage["legs_y"])*bar),
            max(q[0] for q in checks)/rc.table_20(45), max(q[3] for q in checks)*100 / (2*bar),
            100 / min(q[4] for q in checks))


def screen(span, zones, cages, size, share):
    require(share in (0., .3), "retained compression must be 0 or 0.30")
    section = tube(size)
    pull = section["apex_AISC_kN"] if share else section["apex_no_credit_kN"]
    for beam, geo in span.items():
        a, b, g = [float(geo[k]) for k in ("left_m", "right_m", "gravity_kNm")]
        clear = a+b
        mid = zones[beam, "MIDDLE"]
        simple = 4*mid["span_m"]*g / clear**2
        require(math.isclose(mid["brace_pull_gravity_kNm"], g) and
                math.isclose(mid["V_brace_pull_kN"], simple + mid["brace_pull_kN"]*max(a, b)/clear),
                f"gravity or lever on {beam}")
        pairs = {z: tuple(faces(cages[beam, z])) for z in ZONES}
        moments = {z: [float(rc.moment_capacity(rc.beam_curve(950, 1150, *face, 41, 45, 550), 0.))
                       for face in (pair, pair[::-1])] for z, pair in pairs.items()}
        i, m, j = (moments[z] for z in ZONES)
        flex = (pull*a*b/clear + g) / (m[1] + (b*i[0] + a*j[0])/clear)
        sway = rc.OVERSTRENGTH*max(i[0]+j[1], i[1]+j[0])/clear
        for z in ZONES:
            row, cage = zones[beam, z], cages[beam, z]
            # Retain the original capacity shear as a floor when updating the sway term.
            old = [zones[beam, k] for k in ("START", "END")]
            old_sway = rc.OVERSTRENGTH * max(old[0]["Mr_hogging_kNm"] + old[1]["Mr_sagging_kNm"],
                                              old[1]["Mr_hogging_kNm"] + old[0]["Mr_sagging_kNm"]) / clear
            sway_bound = row["V_capacity_kN"] + max(0., sway - old_sway)
            shear = max(simple + pull*max(a, b)/clear, row["V_analysis_kN"], sway_bound)
            link, stress, outer, pitch = limits(row, cage, pairs[z], shear)
            tighter = max(link, outer, pitch) > 1
            factor = .75 if tighter else 1.
            yield dict(diameter_mm=size[0], thickness_mm=size[1], share=share, storey=geo["storey"], beam=beam,
                       zone=z, cage=cage["id"], link_mm=cage["link_mm"], legs=cage["legs_y"],
                       shear_kN=shear, torque_kNm=row["T_kNm"], flexure_dc=flex, link_area_dc=link,
                       stress_dc=stress, outer_leg_dc=outer, pitch_dc=pitch, trial_pitch_mm=100*factor,
                       link_area_after_dc=link*factor, over=max(flex, link, stress, outer, pitch)>1,
                       over_after=max(flex, stress, factor*max(link, outer, pitch))>1)


def summary(rows):
    size = rows[0]["diameter_mm"], rows[0]["thickness_mm"]
    t = tube(size)
    share = rows[0]["share"]
    def count(key):
        return len({r["beam"] for r in rows if r[key]})
    changes = [r for r in rows if r["trial_pitch_mm"] == 75]
    return dict(diameter_mm=size[0], thickness_mm=size[1], share=share, area_mm2=t["area_mm2"],
                mass_kg_m=t["mass_kg_m"], compression_kN=t["design_compression_kN"],
                apex_kN=t["apex_AISC_kN"] if share else t["apex_no_credit_kN"],
                **{k: max(r[k] for r in rows) for k in ("flexure_dc","link_area_dc","stress_dc","outer_leg_dc","pitch_dc")},
                zones_over=sum(r["over"] for r in rows), beams_over=count("over"),
                zones_to_75=len(changes), beams_to_75=len({r["beam"] for r in changes}),
                link_area_after_dc=max(r["link_area_after_dc"] for r in rows), beams_over_after=count("over_after"))


def snapshot(outputs, target):
    """Read two saved prefixes at fixed cutoffs without looking ahead on either leg."""
    import io
    import numpy as np
    from recorded_pulls import pairs, largest
    from components.nonlinear_time_history.record_demands import brace_deformations

    blocks = [("Trial 1 original", STUDY.parent / "Nonlinear/Runs/OutriggerBeamsT1_M5_Gorkha_XY_ULS_1", (4.30, 6.55)),
              ("L5R40", Path("Study42/Trials/Runs/L5R40_M5_Gorkha_XY_ULS_1"), (4.30,))]
    results = []
    baseline = None
    for name, folder, stops in blocks:
        run = outputs / folder / "M5_Gorkha_XY_ULS_1"
        _schedule(run, outputs)
        plan = json.loads((run / "Inputs.json").read_bytes())["plan"]
        if baseline is None:
            baseline = plan
        require(plan == baseline and plan["start_s"] == 41.785 and plan["duration_s"] == 7.5, "motion")
        cfg = json.loads((run / "Nonlinear_RC_Config.json").read_bytes())
        model = Path(cfg["model_folder"]) / "OpenSees_Complete_Model_Data_V118.json"
        joints = pairs(json.loads(model.read_bytes()))
        where = {leg: {51.8: 13, 99.6: 25}[round(z, 2)] for z, legs in joints.values() for leg in legs}
        data = run / "NONLINEAR_RC/XY"
        raw = (data / "Brace_History.csv").read_bytes()
        raw = raw[:raw.rfind(b"\n")+1]
        hdr = raw.splitlines()[0].decode("utf-8-sig").split(",")
        pos = {key[1:-5]: i for i, key in enumerate(hdr) if key.endswith("_N_kN")}
        require(len(joints) == 56 and len(pos) == 112 and pos.keys() == where.keys()
                and all(hdr[i+1] == f"B{b}_extension_m" for b, i in pos.items()), "leg mapping")
        series = np.loadtxt(io.BytesIO(raw), skiprows=1, delimiter=",")
        require(series.shape[1] == 225 and series[0, 0] == 0 and np.all(np.diff(series[:, 0]) > 0), "clock")
        for stop in stops:
            part = series[series[:, 0] <= stop+1e-8]
            require(abs(part[-1, 0] - stop) < 1e-8 and np.isfinite(part).all()
                    and np.diff(part[:, 0]).max() <= plan["dt_s"] + 1e-8, "incomplete prefix")
            force = part[:, list(pos.values())]
            pull, k, node = largest(part, pos, joints)
            left, right = sorted(joints[node][1])
            records = [dict(brace=b, storey=where[b], shorter_mm=-1000.*part[:, i+1].min(),
                            longer_mm=1000.*part[:, i+1].max()) for b, i in pos.items()]
            checks = brace_deformations({"data": data}, records, json.loads((run/"Reinforcement_Design.json").read_bytes()))
            require(len(checks) == 336, "deformation limits")
            ratios = {kind: max(d/c for key, _, _, d, c in checks if key == kind)
                      for kind in ("brace_shortening", "brace_extension", "brace_fracture")}
            results.append(dict(model=name, partial_to_s=stop, saved_rows=len(part), peak_pull_kN=pull,
                                peak_time_s=part[k, 0], record_time_s=plan["start_s"]+part[k, 0],
                                storey=where[left], leg_a=left, leg_a_kN=part[k, pos[left]],
                                leg_b=right, leg_b_kN=part[k, pos[right]],
                                envelope_max_kN=force.max(), envelope_min_kN=force.min(), **ratios,
                                model_sha256=cfg["expected_model_sha256"], bars_sha256=cfg["expected_reinforcement_sha256"],
                                prefix_f64_sha256=hashlib.sha256(part.astype("<f8").tobytes()).hexdigest()))
    with (target / "Partial.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


def main(outputs, target):
    inputs = read_inputs(outputs.resolve())
    data, totals = [], []
    for share in (.3, 0.):
        for size in SIZES:
            rows = list(screen(*inputs, size, share))
            require(len(rows)==168, "missing zones")
            data.extend(rows)
            totals.append(summary(rows))
    target.mkdir(parents=True, exist_ok=True)
    for name, rows in (("Summary", totals), ("Zones", data)):
        with (target / (name+".csv")).open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    snapshot(outputs.resolve(), target)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
