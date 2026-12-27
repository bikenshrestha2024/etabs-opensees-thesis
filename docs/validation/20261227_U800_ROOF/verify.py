"""Read-only regression checks for the seven U800 design registers. No solver imports."""
from pathlib import Path
from collections import Counter
import hashlib, csv, math

base = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Enable assertions for the verification")

def read(path, count):
    with (base / (path + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == count, (path, len(rows))
    return rows

def near(value, target):
    assert math.isclose(float(value), float(target), abs_tol=1.e-6, rel_tol=1.e-11), (value, target)

def peak(rows, key):
    return max(float(r[key]) for r in rows)

weights = read("Build/Weights", 7)
names = [f"M{i}" for i in range(7)]
ids = {r["layout"]: r["model_sha256"] for r in weights}
assert list(ids) == names
assert hashlib.sha256("|".join(ids.values()).encode()).hexdigest() == "1969b4dd8435a59e3c517ae9e480c2d08db129e446cc06737e8d120260121276"

def signed(path, count):
    data = read(path, count)
    assert all(ids[r["layout"]] == r["model_sha256"] for r in data), path
    return data

loads = read("Build/Assignments", 175)
paths = read("Build/Paths", 42)
selfweight = signed("Build/Components", 7)
jobs = signed("Build/Jobs", 91)
views = signed("Views/U800/Manifest", 7)
cases = signed("Ends/FreshSources", 343)
factors = signed('Build/AppliedFactors',343)
assert {(r['layout'], r['case']) for r in cases} == {(r['layout'], r['case']) for r in factors}
for r in factors:
    near(r['roof_contribution_kN'], 1080 if r['case']=='ULS_GRAVITY' else 0)
walls = signed("Plate/Sources", 343)
def keys(rows):
    return {(r["layout"], r["case"]):r["wall_sha256"] for r in rows}
assert keys(cases) == keys(walls) and len(keys(cases)) == 343
assert all(r["wall"] == "BESIDE_PLATE" for r in cases)
assert sum(int(r["objects_patterns"]) for r in selfweight) == 26451
assert sum(int(r["ifc_objects"]) for r in views) == 15076
assert sum(int(r["studio_elements"]) for r in views) == 128826
for i, w in enumerate(weights):
    name = names[i]
    def pick(rows):
        return [r for r in rows if r["layout"] == name]
    a, = pick(selfweight)
    v, = pick(views)
    assert int(v["CHS"]) == (0,20,0,56,36,112,72)[i] and int(v["FVD"]) == (0,0,20,0,20,0,40)[i]
    assert len(pick(cases)) == 49 and len({r["stage"] for r in pick(jobs) if r["status"]=="DONE"}) == 13
    assert {int(r["level"]) for r in pick(loads)} == set(range(1,26))
    for r in pick(loads):
        roof = int(r["level"]) == 25
        near(r["occupied_kN"], 0 if roof else 1920)
        near(r["roof_kN"], 720 if roof else 0)
        near(r["factored_live_for_mass_kN"], 0 if roof else 576)
        near(r["finish_kN"], 720)
        near(r["partition_kN"], 720)
        near(r["line_wall_kN"], 18*6*7 + 12*6*4)
    expected = {"Wall":26100, "Live":46080, "Roof Live":720, "Floor Finish":18000, "Partition":18000, "Self Weight":float(a["total_self_kN"])}
    assert {r["pattern"] for r in pick(paths)} == set(expected)
    for r in pick(paths):
        assert r["status"] == "PASS"
        for field in ("applied_kN","supports_kN","independent_kN"):
            near(r[field], expected[r["pattern"]])
    near(a["P36_kN"], 3230*.036*7.85*9.81)
    near(a["Wall_concrete_kN"], 3230*.564*24.992618)
    dead = expected["Self Weight"] + 62100
    near(w["dead_kN"], dead)
    near(w["full_D_L_kN"], dead + 46800)
    near(w["reactions_kN"], dead + 46800)
    near(w["capacity_D_halfL_kN"], dead + 23400)
    near(w["active_Table5_kN"], dead + .3*46080 - float(a["source_supported_kN"]))

periods = read("Build/Periods", 28)
for r in periods:
    near(r["used_s"], min(float(r["cap_s"]), float(r["rayleigh_s"])))
    assert float(r["mass_pct"]) >= 90 and float(r["drift_pct"]) < float(r["limit_pct"])
spectrum = signed("Build/Spectrum", 84)
assert peak(spectrum, "corrected_CQC_pct") < .00001
assert max(Counter((r["layout"], r["state"], r["case"]) for r in read("Build/Modal", 3360)).values()) == 40
for file, n, key in [("Build/Braces",296,"workpoint_use"), ("Build/Panels",2450,"use"), ("Build/PierSizing",1575,"use"), ("Plate/Headers",700,"use")]:
    rows = signed(file,n)
    assert peak(rows,key) < 1
    print(file, n, key, round(peak(rows,key),7))
beams = read("Frame/Beams",1786)
columns = read("Frame/Columns",450)
assert all(float(r["grade_MPa"]) == 550 and all(float(r[k+"_diameter_mm"]) in (36,40) for k in ("top","bottom")) for r in beams)
assert peak(beams, "tau_MPa") < 4 and peak(columns,"steel_ratio") <= .04
assert all(float(r["longitudinal_fy_MPa"]) == 550 for r in columns)
read("Frame/Joints",900)
f, = read("Frame/Result",1)
assert not any(int(f[key]) for key in ("Bflags","Cflags","Jflags","below_25"))
assert int(f["wall_conflicts"])==24 and int(f["cross_under25"])==64
assert sum(int(r["tail_collisions"])>0 for r in read("Plate/Jambs",76)) == 76
assert sum(float(r["transfer_gravity_30"])>1 for r in read("Ends/ColumnReserve",128)) == 28
assert peak(read("Plate/Transfer",900),"elastic_index")>3
print("91 stages, 343 cases and 42 load paths verified. HOLD. No peak or full earthquake runs.")
