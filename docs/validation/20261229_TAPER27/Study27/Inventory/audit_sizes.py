"""Rebuild the seven-layout section comparison from read-only project evidence.
Uses the completed Gorkha XY window of each layout as the P36 witness.
Cage17 is a trial schedule on Taper17 geometry. No analysis is launched.
"""
import csv
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
if sys.platform == "win32":
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
P36 = OUT / "Depth650_4000"
TRIAL = OUT / "Taper17"
HEIGHT = [3800 if i in (13, 25) else 4000 for i in range(1, 26)]
Z = [sum(HEIGHT[:i])/1000 for i in range(26)]
PLATE = [55, 55, 45, 45] + [36]*21


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def save(name, records):
    with (HERE / (name + ".csv")).open("w", encoding="utf-8", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def bars(spec):
    n, d, *layers = spec
    return f"{n:g}Ø{d:g}" + (f" in {layers[0]} layers" if layers and layers[0] > 1 else "")


def mesh(spec):
    d, s = spec
    return f"Ø{d:g}@{s:g}"


def links(spec):
    return f"{spec['legs']}L Ø{spec['hoop_mm']:g}@{spec['spacing_mm']:g}"


def reinforcement(k, b):
    if k == "beams":
        assert max(b["top"][1], b["bottom"][1]) <= 40
        return f"Top {bars(b['top'])}, bottom {bars(b['bottom'])}, side {bars(b['side'])}, {links(b['hoops'])}"
    if k == "columns":
        steel = "+".join(bars([b[f"n{d}"], d]) for d in (40, 36) if b[f"n{d}"])
        return f"{b['cage']} {steel}, {links(b['hoops'])}, mid @{b['hoops']['middle_spacing_mm']:g}, {100*b['steel_ratio']:.4f}%"
    if k == "walls":
        end = "web only at end"
        if b["end_bars"]:
            hoop = b["end_hoops"]
            end = f"end {bars(b['end_bars'])} in {b['end_zone_mm']:g}, {mesh([hoop['hoop_mm'], hoop['spacing_mm']])}"
        return f"Web {mesh(b['web_bars'])}, horizontal {mesh(b['horizontal_bars'])}, {end}"
    return f"Diagonal {bars(b['diagonal_bars'])} at {b['diagonal_angle_deg']:g}°, hoop tuple {b['diagonal_hoops_mm']}"


def sections(base, trial, config):
    schedule = []
    for key, component in [("beams", "Beam"), ("columns", "Column"), ("walls", "Shear wall"),
                           ("coupling_beams", "Coupling beam")]:
        for a, b in zip(base[key], trial[key], strict=True):
            assert a["fck_MPa"] == b["fck_MPa"] == 45
            obj_key = {"columns": "column", "walls": "pier"}.get(key, "beam")
            obj = a[obj_key]
            assert obj == b[obj_key] and a["z_m"] == b["z_m"]
            if key == "beams":
                level = Z.index(round(a["z_m"], 3))
                assert a["zone"] == b["zone"]
                width, depth = a["width_mm"], a["depth_mm"]
                assert width == b["width_mm"] == config["beam_widths_mm"][obj]
                assert depth == b["depth_mm"] == config["beam_depths_mm"][obj]
                assert width < depth and a["longitudinal_fy_MPa"] == b["longitudinal_fy_MPa"] == 550
            elif key == "columns":
                level = a["storey"]
                assert level == b["storey"] and a["size_mm"] == b["size_mm"] == 1300
                assert a["longitudinal_fy_MPa"] == b["longitudinal_fy_MPa"] == 550
                width = depth = 1300
            elif key == "walls":
                level = Z.index(round(a["z_m"], 3)) + 1
                assert a["thickness_mm"] == b["thickness_mm"] == 600 and a["length_mm"] == b["length_mm"]
                assert a["plate_mm"] == 36 and b["plate_mm"] == PLATE[level-1]
                assert all(x["net_mm"] == 600-x["plate_mm"] for x in (a, b))
                width, depth = 600, a["length_mm"]
            else:
                level = a["floor"]
                assert level == b["floor"]
                assert all((x["thickness_m"], x["depth_m"], x["span_m"]) == (.6, 1.5, 2) for x in (a,b))
                width, depth = 600, 1500
            applied, candidate = reinforcement(key, a), reinforcement(key, b)
            schedule.append(dict(component=component, storey=level, height_mm=HEIGHT[level-1], object_id=obj,
                                 zone=a.get("zone",""), width_or_thickness_mm=width, depth_or_length_mm=depth,
                                 applied_rebar=applied, trial_rebar=candidate, rebar_changed=int(applied != candidate),
                                 applied_plate_mm=a.get("plate_mm",""), trial_plate_mm=b.get("plate_mm","")))
    return schedule


def devices(m, src, inp, base, built, alt):
    chs, fvd = base["braces"], inp["devices"]
    assert len(chs) == built["CHS"] and len(fvd) == built["FVD"]
    assert all(x["section"] == "406.4*20 CHS" and x["brace_layout"] == "Inverted V"
               and x["height_m"] == 3.8 and math.isclose(x["length_m"], math.hypot(3, 3.8))
               and x["design_E_MPa"] == 200000 and round(x["model_E_MPa"]) == 210000 for x in chs)
    if chs:
        assert read(src/"Research_Material_Assignment_V161.json")["brace_steel"]["fy_mpa"] == 345
        buckling = read(src/"Buckling_Braces.json")["braces"]
        assert len(buckling) == len(chs)
        assert all(x["round"] and x["wall_m"] == .02 and x["width_m"] == .4064 for x in buckling)
    if fvd:
        review = read(alt/"09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"/built["model_sha256"]/"Inverted_V_Review.json")
        def device(x):
            return tuple(x[k] for k in ("source_frame", "axis", "storey", "node_i", "node_j"))
        assert sorted(map(device, review["proposed"])) == sorted(map(device, fvd))
        for x in fvd + review["proposed"]:
            par = x["parameters"]
            assert par["Cd"] == 5200 and par["alpha"] == .4 and math.isclose(par["K"], 362478.46104403114)
    pairs = rows(TRIAL/"Build"/f"Pairs{m}.csv") if built["pairs"] else []
    assert len(pairs) * 2 == len(chs) + len(fvd)
    for pair in pairs:
        assert float(pair["bay_m"]) == 6 and float(pair["rise_m"]) == 3.8
        assert math.isclose(float(pair["leg_m"]), math.hypot(3, 3.8))
    for level in (13,25):
        legs = [x for x in chs if x["floor"] == level]
        dampers = [x for x in fvd if x["storey"] == level]
        counts = Counter(x["kind"] for x in pairs if float(x["top_z"]) == Z[level])
        assert 2*counts["CHS"] == len(legs) and 2*counts["FVD"] == len(dampers)
        kl = [x["effective_length_m"] for x in legs]
        yield dict(layout=m, storey=level, height_mm=HEIGHT[level-1], top_m=Z[level], CHS_legs=len(legs),
                   FVD_legs=len(dampers), workpoint_m=math.hypot(3, 3.8) if legs or dampers else "",
                   CHS_design_KL_min_m=min(kl, default=""), CHS_design_KL_max_m=max(kl, default=""),
                   CHS_design_E_MPa=200000 if legs else "", CHS_model_E_MPa=210000 if legs else "",
                   FVD_Cd=5200 if dampers else "", FVD_alpha=.4 if dampers else "",
                   FVD_K_kN_m=dampers[0]["parameters"]["K"] if dampers else "")


def verify_export(model_path, config, base, inp, taper):
    # The model is a large JSON object. Parse its geometry only, before the load tables.
    divider = b',\n  "gravity": {'
    with model_path.open("rb") as f:
        data = f.read(12 * 1024 * 1024).replace(b"\r\n", b"\n")
        head, separator, _ = data.partition(divider)
        assert separator, "Unexpected model export format"
        del data, _
        model = json.loads(head + b"}")
    assert config["core_trial"]["steel_round_mm"] == [406.4, 20]
    assert model["config_sha256"] == digest(model_path.with_name("OpenSees_Complete_Model_Config_V118.json"))
    z = {int(n): coords[2] for n, coords in model["nodes"].items()}
    plates = Counter()
    for shell in model["shells"]:
        if shell["category"] != "SHEAR WALL":
            continue
        props = shell["properties"]
        assert props["material"] == "M45" and props["thickness"] == .6
        midpoint = sum(z[i] for i in shell["nodes"]) / len(shell["nodes"])
        floor = next(i for i, top in enumerate(Z) if top > midpoint)
        plate = props.get("steel_plate_m", 0) * 1000
        if plate:
            assert plate == (PLATE[floor-1] if taper else 36)
            if taper:
                assert plate == config["core_trial"]["plate_by_object_mm"][shell["object"]]
        plates[floor, bool(plate)] += 1
    assert all(plates[i, True] == 128 and plates[i, False] == 8 for i in range(1,26))
    chs = {x["brace"] for x in base["braces"]}
    hosts = {x["source_frame"]: (x["node_i"], x["node_j"]) for x in inp["devices"]}
    apexes, beam_nodes = {}, Counter()
    seen = set()
    for frame in model["frames"]:
        group, obj, section = frame["category"], frame["object"], frame["properties"]["section"]
        if group == "COLUMN":
            assert section == "Col 1300*1300"
        elif group == "BEAM":
            assert section == f"Beam {config['beam_widths_mm'][obj]:g}*{config['beam_depths_mm'][obj]:g}"
            beam_nodes.update(frame["nodes"])
        else:
            assert group == "BRACE"
            if obj in hosts:
                # Retained mass belongs to the original full-bay SHS host.
                # The active FVD runs to the beam midpoint instead.
                assert section == "400*400*20 SHS" and math.isclose(frame["length"], math.hypot(6, 3.8))
                i, j = hosts[obj]
                assert i in frame["nodes"]
            else:
                assert section == "406.4*20 CHS" and obj in chs
                assert math.isclose(frame["length"], math.hypot(3, 3.8))
                i, j = sorted(frame["nodes"], key=z.get)
            assert math.isclose(z[j]-z[i], 3.8)
            apexes.setdefault((j, obj in hosts), []).append(i)
            seen.add(obj)
    assert seen == chs | hosts.keys()
    for (j, _), lower in apexes.items():
        assert len(lower) == 2 and beam_nodes[j] >= 2
        a, b, c = (model["nodes"][str(n)] for n in [*lower, j])
        assert math.isclose(math.dist(a, b), 6) and math.isclose(math.dist(a, c), math.hypot(3, 3.8))
        assert all(math.isclose((a[k] + b[k])/2, c[k]) for k in (0, 1))


def audit(rec, windows):
    m = rec["layout"]
    case, alt = [root/"Cases"/m for root in (P36, TRIAL)]
    witness, = [w for w in windows if w["layout"] == m and w["earthquake"] == "Gorkha" and w["direction"] == "XY"]
    run = case/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"/witness["run"]
    src = run/"NONLINEAR_RC/XY"
    assert digest(run/"Inputs.json") == witness["inputs_sha256"]
    inp = read(run/"Inputs.json")
    assert inp["layout"] == m
    plan = inp["plan"]
    assert plan["beam_axial"] == .00001 and plan["wall_boundaries"] == "ALL_ENDS" and plan["host_policy"] == "REPLACE"
    inv = read(src/"Designed_Reinforcement_In_Model.json")
    assert inv["steel_fy_MPa"] == 550 and inv["frame_cores_confined"] == {"BEAM":True, "COLUMN":True}
    assert inv["frame_elements"] == 3750 and inv["pier_ends_confined_beyond_the_design"] == 132
    plates = inv["wall_plate_m_by_shell"]
    assert len(plates) == 3200 and set(plates.values()) == {.036}
    base = read(run/"Reinforcement_Design.json")
    folder = OUT/"Cage17"/m
    sec, = rows(folder/"Sections.csv")
    file = folder/"CandidateSections.json.gz"
    with gzip.open(file) as f:
        trial = json.load(f)
    assert trial["cover_mm"] == base["cover_mm"] == {"BEAM":25, "COLUMN":40, "WALL":40}
    built = read(TRIAL/"Build"/f"Built{m}.json")
    assert not trial["approved"] and trial["steel_fy_MPa"] == 550 and int(sec["added_end_hoops"]) == 132
    assert rec["design_sha256"] == digest(run/"Reinforcement_Design.json") == inv["design_sha256"] == trial["reference_design_sha256"]
    assert digest(file) == sec["section_sha256"]
    assert witness["model_sha256"] == built["parent"] == rec["model_sha256"] == inp["model_sha256"]
    assert rec["config_sha256"] == inp["config_sha256"]
    assert sec["config_sha256"] == built["config"] == trial["config_sha256"]
    assert sec["model_sha256"] == built["model_sha256"] == trial["model_sha256"]
    for root, evidence in [(case, rec), (alt, sec)]:
        assert digest(root/"OpenSees_Complete_Model_Data_V118.json") == evidence["model_sha256"]
        path = root/"OpenSees_Complete_Model_Config_V118.json"
        assert digest(path) == evidence["config_sha256"]
        config = read(path)
        verify_export(root/"OpenSees_Complete_Model_Data_V118.json", config, base, inp, root == alt)
        assert config["storey_heights_mm"] == HEIGHT
        if root == case:
            p36 = config
        else:
            assert config["core_trial"]["plate_schedule_mm"] == PLATE
            for key in ["beam_widths_mm", "beam_depths_mm"]:
                assert config[key] == p36[key]
    row = dict(layout=m, model_sha256=rec["model_sha256"], config_sha256=rec["config_sha256"],
               design_sha256=rec["design_sha256"], trial_model_sha256=sec["model_sha256"],
               trial_config_sha256=sec["config_sha256"], trial_cages_sha256=sec["section_sha256"],
               source_run=witness["run"], inputs_sha256=witness["inputs_sha256"])
    return row, sections(base, trial, config), list(devices(m, src, inp, base, built, alt))


def register(table):
    def records(name):
        return [r for r in table if r["component"] == name]

    beams, columns, walls, coupling = map(records, ["Beam", "Column", "Shear wall", "Coupling beam"])
    spans = [r for r in beams if r["zone"] == "START"]
    larger = [r for r in spans if r["width_or_thickness_mm"] != 650]
    revised = [r for r in beams if r["rebar_changed"]]
    assert len(spans) == 750 and len(larger) == 78 and {r["storey"] for r in larger} == {12, 13, 25}
    assert len(revised) == 22 and len({r["object_id"] for r in revised}) == 16
    assert Counter(r["storey"] for r in revised) == {13:16, 25:6}
    assert Counter(r["applied_rebar"][0] for r in columns) == dict(A=420, B=30)
    assert Counter(r["trial_rebar"][0] for r in columns) == dict(A=276, B=112, C=48, D=14)
    assert sum(r["rebar_changed"] for r in columns) == 170
    assert len(walls) == 225 and len(coupling) == 100 and not any(r["rebar_changed"] for r in walls + coupling)
    assert Counter(r["trial_plate_mm"] for r in walls) == {55:18, 45:18, 36:189}
    assert all(r["applied_rebar"].split()[1] == ("10Ø36" if r["storey"] <= 10 else
               "8Ø36" if r["storey"] <= 17 else "6Ø36" if r["storey"] <= 24 else "10Ø32") for r in coupling)

    def item(component, location, applied, trial, unit, scope):
        return dict(component=component, location=location, applied=applied, trial=trial,
                    changed="Yes" if trial != applied else "No", unit=unit, scope=scope)
    return [
        item("Height", "1–25", "4000, except 13 and 25 at 3800", "4000, except 13 and 25 at 3800", "mm", "Roof at 99.6 m"),
        item("Materials", "RC", "45 concrete, Fe550 bars", "45 concrete, Fe550 bars", "MPa", "Confined frame cores in P36"),
        item("Beam", "672 spans", "650 × 1050", "650 × 1050", "mm", "All widths below depth"),
        item("Beam", "12, 13, 25", "700–1100 × 1050 or 1150", "700–1100 × 1050 or 1150", "mm", "78 wider spans"),
        item("Beam", "13, 25", "1778 scheduled zones", "22 revised on 16 spans", "zones", "16 at level 13, 6 at level 25"),
        item("Beam 727", "8, both ends", "3/3 and 5/4 Ø40", "3/3 and 5/4 Ø40", "top/bottom", "Ø32 alternative outside Cage17"),
        item("Column", "1–25", "1300 × 1300", "1300 × 1300", "mm", "450 column storeys"),
        item("Column", "1–13 revised", "420 A, 30 B", "276 A, 112 B, 48 C, 14 D", "cages", "170 changes across all levels combined"),
        item("Column", "A and B", "A 20Ø36, B 28Ø36", "A 20Ø36, B 28Ø36", "mm", "6 and 8 legs Ø12@75"),
        item("Column", "C and D", "Unused", "C 48Ø36, D 44Ø40 + 12Ø36", "mm", "8 legs Ø12@75 and Ø10@60 respectively"),
        item("Shear wall", "1–25", "600 gross, 564 net", "600 gross, 545/555/564 net", "mm", "Plate displaces concrete"),
        item("Shear wall", "225 piers", "Web Ø12–25, horizontal Ø16–20", "Web Ø12–25, horizontal Ø16–20", "mm", "132 with additional assumed end hoops"),
        item("Steel plate", "1–4, then 5–25", "36 throughout", "55/55/45/45, then 36", "mm", "36 of 225 pier rows revised"),
        item("Coupling beam", "1–25", "600 × 1500, clear 2000", "600 × 1500, clear 2000", "mm", "100 coupling beams"),
        item("Coupling beam", "1–10 / 11–17", "10Ø36 / 8Ø36", "10Ø36 / 8Ø36", "mm", "Per diagonal group"),
        item("Coupling beam", "18–24 / 25", "6Ø36 / 10Ø32", "6Ø36 / 10Ø32", "mm", "Per diagonal group"),
        item("Brace", "13 and/or 25", "CHS 406.4 × 20", "CHS 406.4 × 20", "mm", "Inverted V, 4.8415 m per leg"),
        item("FVD", "M2, M4, M6", "20, 20, 40", "20, 20, 40", "devices", "Replaces host diagonals"),
        item("FVD", "13 and/or 25", "Cd 5200, α 0.4", "Cd 5200, α 0.4", "kN/(m/s)^α", "K 362478.46 kN/m, proposed"),
    ]



def main():
    windows = rows(OUT/"Study26/Progress/Windows.csv")
    manifest, table, layout = [], [], []
    for rec in rows(P36/"Build/InstalledDesigns.csv"):
        row, detail, legs = audit(rec, windows)
        assert not table or detail == table
        table = detail
        manifest.append(row)
        layout.extend(legs)
    assert [r["layout"] for r in manifest] == [f"M{i}" for i in range(7)]
    save("SizeRegister", register(table))
    save("SectionDetail", table)
    save("Manifest", manifest)
    save("LayoutDevices", layout)


if __name__ == "__main__":
    main()
