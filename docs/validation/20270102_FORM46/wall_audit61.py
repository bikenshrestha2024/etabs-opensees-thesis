"""Replay wall and coupling comparisons from the closed Board 61 edition.

[REF docs/source/docs/validation/20270102_FORM46/wall_audit61.py.md]
[REF NBC105-2025 Annex A §§5.2, 5.5 and 5.6]
[REF ANSI/AISC 341-22 §H6.5c, Eq. H6-1]
"""
import csv
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
QUICK = HERE.parent / "20261231_FINAL_RUNS/QuickResults"
BAYS = {"W21": ("X6", "8-10"), "W22": ("X6", "14-16"),
        "W37": ("X12", "8-10"), "W42": ("X12", "14-16")}
ROOT_MPA = math.sqrt(36 * 4.4482216152605 / 25.4**2)
WALL, STEEL, CB = "Shear walls", "Steel plates", "Coupling beams"


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _require(ok, run):
    if not ok:
        raise ValueError(f"Closed wall audit input mismatch in {run}")


def _group(index, raw, category, count):
    part, = [g for g in index["groups"] if g["category"] == category]
    names, keys = part["members"], part["channels"]
    _require(len(names) == len(set(names)) == count, category)
    start = part["first"] + 1
    a = raw[:, start:start + len(keys)*count].reshape(len(raw), count, len(keys))
    _require(np.isfinite(a).all(), category)
    return names, {k: a[:, :, i].astype(float) for i, k in enumerate(keys)}


def _coupling(folder, data, design, index, raw, section, add):
    names, sampled = _group(index, raw, "COUPLING BEAM", 100)
    hinges = json.loads((data/"Wall_Coupling_Targets.json").read_bytes())["hinges"]
    checks = _csv(data/"Coupling_Beam_Checks.csv")
    check = {r["beam"]: r for r in checks}
    geometry = json.loads((folder/"Coupling_Beam_Strength.json").read_bytes())["geometry"]
    span = float(geometry["ln_m"])
    _require(set(names) == set(hinges) == set(check) and len(checks) == len(hinges) == 100
             and span == 2.0 and design["steel_fy_MPa"] == 550, str(folder))

    def peaks(file, width, channel):
        values = np.loadtxt(data/("Coupling_Beam_Peak_" + file + ".out")).reshape(3, 100, width)
        result = np.max(abs(values[:2, :, channel]), axis=0)
        _require(np.allclose(result, values[2, :, channel]), file)
        return np.array([result[hinges.index(k)] for k in names])

    def column(key):
        return np.array([float(check[k][key]) for k in names])

    cages = {c["beam"]: c for c in design["coupling_beams"]}
    levels, area, angles = [], [], []
    for k in names:
        level = int(check[k]["storey"].removeprefix("Story"))
        line, gap = BAYS[check[k]["bay"]]
        z = 4*level - .2*((level >= 13) + (level == 25)) - geometry["depth_m"]
        cage = cages[f"{line}_Z{z:g}_gap{gap}"]
        count, diameter = cage["diagonal_bars"]
        area.append(math.pi*count*diameter**2/4)
        levels.append(level)
        angles.append(math.radians(cage["diagonal_angle_deg"]))
    vn = 2 * 550 * np.array(area) * np.sin(angles) / 1000
    force = peaks("Force", 12, 2)
    turn = peaks("Deformation", 6, 0) / span
    onset, loss = column("plateau_rad"), column("strength_loss_rad")
    _require(np.all((onset > 0) & (loss > onset)), str(data))
    add(CB, "coupling_vn", 100, vn.max(), "2 A_diag × 550 × sin(angle), one cage area from count and diameter",
        f"Nominal range {vn.min():.3f} to {vn.max():.3f} kN. Anchorage checked separately.",
        unit="kN", published=column("capacity_kN").max(), valid=np.allclose(vn, column("capacity_kN"), rtol=1e-6))
    add(CB, "coupling_shear", 100, max(force/vn), "Absolute hinge force envelope / diagonal yield shear",
        f"{int(sum(force >= .999*vn))} at or above 99.9% of Vn. Yield screen only.",
        published=max(column("shear_ratio")), valid=np.allclose(force/vn, column("shear_ratio"), rtol=1e-6))
    i = int(np.argmax(turn/onset))
    add(CB, "coupling_turn", 100, turn[i]/onset[i], "Absolute hinge slip / 2 m clear span / individual plateau rotation",
        f"Beam {names[i]}, {turn[i]*1000:.5f} of {onset[i]*1000:g} mrad. {int(sum(turn > onset))} beyond onset.",
        valid=np.allclose(turn, column("hinge_rotation_rad"), rtol=1e-6))
    v, n, m = (sampled[k] for k in ("V_kN", "N_kN", "M_kNm"))
    shear = abs(v) + 2*abs(m)/span
    signed = (shear + np.maximum(n, 0)*np.tan(angles))/vn
    bound = (shear + abs(n)*np.tan(angles))/vn
    t, j = np.unravel_index(signed.argmax(), signed.shape)
    time = float(raw[t, 0])
    loc = f"Beam {names[j]} at {time:.4f} s. N {n[t,j]:.2f} kN, V {v[t,j]:.2f} kN, M {m[t,j]:.2f} kN·m."
    match = (section["place"] == names[j] and int(section["storey"]) == levels[j] and
             all(abs(a - float(section[k])) < .05001 for a, k in
                 [(v[t,j],"V_kN"), (n[t,j],"N_kN"), (m[t,j],"M_kNm")]))
    add(CB, "coupling_signed", 100, signed[t,j], "Sampled (|V| + 2|Mmid|/L + max(N,0) tan angle) / Vn",
        loc + " Tension branch only.", published=section["use"], valid=match)
    add(CB, "coupling_signed_time", 100, time, "Interval clock for the governing signed sample",
        "Time from interval start, excluding earthquake record offset.", published=section["time_s"],
        unit="s", tol=.000051, valid=match)
    add(CB, "coupling_absolute", 100, bound.max(), "Same signed samples with |N| in both branches",
        f"{sum(bound.max(axis=0)>1)} hinges above one. A sensitivity bound, not a transfer or anchorage qualification.",
        published=section["beside"])


def _walls(data, piers, index, raw, plate_section, add):
    lengths = {}
    for name, (level, length, thickness, *rest) in piers.items():
        key = (level, name[0])
        gross, steel = lengths.get(key, (0, 0))
        lengths[key] = gross + 600*length, steel + thickness*length
    envelope = _csv(data/"Storey_Force_Envelopes.csv")
    storeys = {(int(r["storey"]), r["action"][1]): max(abs(float(r[k])) for k in ("min","max"))
               for r in envelope if r["group"] == "walls" and r["action"] in ("VX_kN","VY_kN")}
    _require(set(storeys) == set(lengths) and len(lengths) == 50, str(data))
    steel_capacity = .9*.6*345
    pier_use = {name: 1300*abs(p[5])/(steel_capacity*p[1]*p[2]) for name, p in piers.items()}
    storey_use = {k: 1300*v/(steel_capacity*lengths[k][1]) for k,v in storeys.items()}
    checks = _csv(data/"Wall_Shear_ACI_Checks.csv")
    by_level = {(int(r["storey"]), r["member"].split()[1]): float(r["use"]) for r in checks if r["scope"] == "STOREY"}
    key = max(pier_use, key=pier_use.get)
    p = piers[key]
    add(WALL, "wall_shear_pier", 225, pier_use[key], "1.3 × peak total pier shear / (0.9 × 0.6 Fy × plate area)",
        f"{key} at {p[4]:.4f} s. Total {p[5]:.2f} kN, allocated plate {p[6]:.2f} kN.",
        valid=all(math.isclose(pier_use[k], v[10]) for k,v in piers.items()))
    k = max(storey_use, key=storey_use.get)
    add(WALL, "wall_shear_storey", 50, storey_use[k], "1.3 × simultaneous directional wall shear / summed design plate resistance",
        f"Storey {k[0]} {k[1]}, {storeys[k]:.2f} kN. Section stresses in the source use gross 600 mm thickness.",
        valid=all(math.isclose(by_level[a], x, abs_tol=1e-6) for a,x in storey_use.items()))
    add(WALL, "wall_shear_storey_concrete", 50,
        max(1000*v/lengths[k][0] for k,v in storeys.items())/(12*ROOT_MPA*.75*.9/1.3),
        "Total directional shear / gross RC section / factored group limit",
        "Hypothetical solid RC. The project uses the 12-root group cap.")
    gross = max(abs(p[5])*1000/(600*p[1]) for p in piers.values())
    add(WALL, "wall_shear_pier_concrete", 225, gross/(15*ROOT_MPA*.75*.9/1.3),
        "Total pier shear / gross RC section / factored single-pier limit", "No steel plate credited.")
    records = _csv(data/"Wall_Pier_Checks.csv")
    net = {k:p[9]*1000/(.8*(600-p[2])*p[1]*.62*math.sqrt(45)) for k,p in piers.items()}
    ratios = {r["pier"]:float(r["rc_peak_stress_MPa"])/float(r["rc_reference_MPa"]) for r in records}
    add(WALL, "wall_net_rc", 225, max(net.values()), "Peak RC alone / (0.8 × net leaves × length × 0.62 √45)",
        f"{max(net,key=net.get)}. All accepted steps, excludes jamb links. {sum(x>1 for x in net.values())} above one.",
        published=max(ratios.values()), valid=all(math.isclose(ratios[k],x) for k,x in net.items()))
    planes = _csv(data/"Wall_Plane_Checks.csv")
    plane = {}
    for r in planes:
        level = r["plane"].rsplit("_",1)[0] + "_"
        ap = sum(p[1]*p[2] for k,p in piers.items() if k.startswith(level))
        plane[r["plane"]] = abs(float(r["shear_kN"]))*1000/(.6*345*ap)
    _require(len(planes) == len(plane) == 125, str(data))
    whole = max(abs(float(r["shear_kN"]))/float(r["net_area_m2"])/1000 for r in planes)
    add(WALL, "wall_shear", 125, whole/(.8*.62*math.sqrt(45)),
        "Total plane shear / (0.8 × 600 × combined pier length × 0.62 √45)",
        "Whole-plane gross RC reference, excluding openings. A single pier may peak separately.")
    add(WALL, "wall_shear_strength", 125, max(plane.values()), "Peak plane shear / nominal 0.6 Fy × summed plate area",
        "The nominal plate branch governs this comparison. It is distinct from an RC expected-strength check.")
    cuts = json.loads((data/"Wall_Pier_Section_Forces.json").read_bytes())["cuts"]
    plate = []
    for r in cuts:
        p = piers[r["pier"]]
        v = max(map(abs, r["plate_shear_kN"]))
        plate.append((1000*v/(steel_capacity*p[1]*p[2]), r["pier"], v))
    ratio, place, v = max(plate)
    add(STEEL, "plate_shear", len(plate), ratio, "Allocated plate shear / (0.9 × 0.6 × 345 × plate area)",
        f"{place}, {v:.2f} kN. No 1.3 multiplier on this allocated force.")
    strain = np.loadtxt(data/"Wall_Plate_Peak_Strain.out").reshape(3,3200,32)
    vertical = strain[:2,:,1::8]
    add(STEEL, "plate_strain", 3200, max(-vertical[0].min()/.005, vertical[1].max()/.01),
        "Vertical strain at four shell points against 0.005 compression and 0.010 tension",
        "Project compatibility limits. Buckling and anchorage require separate evidence.")
    names, fields = _group(index, raw, "PIER", 375)
    length, thick = np.array([piers[n.split("@")[0]][1:3] for n in names]).T
    v, n, m = (fields[k] for k in ("V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm"))
    residual = fields["V_kN"] - v
    share = abs(residual)*1000/((600-thick)*length*15*ROOT_MPA)
    t, j = np.unravel_index(share.argmax(), share.shape)
    add(WALL, "wall_concrete_share", 375, share[t,j], "Sampled |total − plate| / net concrete area / 15-root expected cap",
        f"{names[j]} at {raw[t,0]:.4f} s. Signed residual {residual[t,j]:.2f} kN includes jamb links.")
    tau = v*1000/(length*thick)
    stress = np.sqrt(np.maximum(379.5**2 - 3*tau**2, 1e-9*379.5**2))
    combined = abs(m)*4e6/(stress*thick*length**2) + (n*1e3/(stress*thick*length))**2
    use = np.maximum(combined, abs(tau)/(.6*379.5))
    t, j = np.unravel_index(use.argmax(), use.shape)
    add(STEEL, "plate_use", 375, use[t,j], "Concurrent allocated N, M and V at assumed expected 379.5 MPa",
        f"{names[j]} at {raw[t,0]:.4f} s. Plastic interaction sensitivity, separate from whole-pier N–M.",
        published=plate_section["beside"])


def _run(outputs, item, edition, published, sections):
    name = item["run"]
    root = Path(outputs)/"OutriggerBeams/T3"
    job, = [d/"Runs"/name for d in (root/"Critical", root/"Nonlinear_M0_M6") if (d/"Runs"/name/"Finished.json").is_file()]
    tag = name.removeprefix("OutriggerBeamsT3_")
    end = json.loads((job/"Finished.json").read_bytes())
    _require(end["run"] == tag and sha256((job/"Identity.json").read_bytes()).hexdigest()
             == edition["identity"] == end["identity_sha256"], name)
    folder = job/tag
    data = folder/"NONLINEAR_RC"/item["direction"]
    _require(all(sha256((data/k).read_bytes()).hexdigest() == h for k,h in edition["files"].items()), name)
    design = json.loads((folder/"Reinforcement_Design.json").read_bytes())
    _require(all(w["fck_MPa"] == 45 and w["thickness_mm"] == 600 for w in design["walls"]), name)
    index = json.loads((data/"Member_History_Index.json").read_bytes())
    raw = np.memmap(data/"Member_History.f32", dtype="<f4", mode="r").reshape(-1,index["columns"])
    _require(np.all(np.diff(raw[:,0]) > 0) and abs(float(raw[-1,0])-float(item["length_s"])) < .021, name)
    legacy = {r["check"]:r["use"] for r in _csv(job.parent.parent/"Reports"/name/"Member_Checks.csv")}
    refs = {"wall_shear_storey_concrete":"Walls: Shear of all walls of one direction, as if they had no plate",
            "wall_shear_pier_concrete":"Walls: Shear of a single pier, as if it had no plate",
            "wall_shear":"Walls: Total demand on gross RC reference screen"}
    master = published
    rows = []

    def add(family, key, count, actual, basis, note, *, published=None, unit="D/C", valid=True, tol=.0000051):
        if published is None:
            if key in master:
                published = master[key]
            else:
                published = legacy[refs[key]]
                tol = .000501
        match = valid and math.isclose(float(published), float(actual), abs_tol=tol)
        rows.append(dict(Run=name, Family=family, Check=key, Count=count, Published=float(published),
                         Recomputed=float(actual), Unit=unit, Basis=basis, Status="Matches" if match else "Review",
                         Finding=note))

    _coupling(folder, data, design, index, raw, sections["coupling_signed"], add)
    _walls(data, edition["piers"], index, raw, sections["wall_section"], add)
    return rows


def audit(outputs):
    """Return one row per comparison and published window in the locked Board 61 set."""
    edition = json.loads(gzip.decompress((HERE/"Plate61.json.gz").read_bytes()))
    sizes = QUICK/"Sizes"
    entries = [r for r in _csv(sizes/"Response.csv") if r["run"] in edition]
    _require(len(edition) == len(entries) == len({r["run"] for r in entries}) == 55, "window list")
    published, sections = {}, {}
    for r in _csv(sizes/"Checks.csv"):
        published.setdefault(r["run"], {})[r["check"]] = r["use"]
    for r in _csv(sizes/"Sections.csv"):
        sections.setdefault(r["run"], {})[r["check"]] = r
    result = []
    for item in entries:
        run = item["run"]
        result.extend(_run(outputs, item, edition[run], published[run], sections[run]))
    return result
