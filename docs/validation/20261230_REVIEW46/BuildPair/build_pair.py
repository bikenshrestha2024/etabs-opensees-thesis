"""Assemble M5 A and B from frozen L5R40 without starting OpenSees or issuing launch receipts."""
from pathlib import Path
import collections, csv, ctypes, hashlib, json, math, os, re, shutil, sys

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
sys.dont_write_bytecode = True
for key in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
os.environ.update(MKL_THREADING_LAYER="SEQUENTIAL", OPENSEES_LINTEL_FY_MPA="550")
import psutil
if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)

HERE = Path(__file__).resolve().parent
PAIR = HERE.parent / "Pair"
FROZEN = HERE.parents[1] / "Study40/Lower5"
ENGINE = FROZEN / "Engine"
SOURCE = FROZEN / "Cases/M5"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
MODEL = "OpenSees_Complete_Model_Data_V118.json"
LEDGER = "ETABS_OpenSees_Beam_Weight_Reconciliation.csv"
PARENT = "a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0"
INPUTS = {
    "Receivers.csv": "dd3143d7d1ba7415c48e1381e1055251a2fd1243669a5c88615273852a17cd37",
    "ABraces.csv": "f6fcac20827f4dd6fb9c95a9546d16de872d4b1be238da852dc3c38dea23b5f2",
    "BBraces.csv": "b692fc22891bd01950f3912b9aa521999e10e7fc04002d5695e3288454ab7f1a",
}


def guard():
    available = psutil.virtual_memory().available
    if os.name == "nt":
        class Mem(ctypes.Structure):
            _fields_ = [('size', ctypes.c_uint32), ('load', ctypes.c_uint32)] + [
                (k, ctypes.c_uint64) for k in ('phys', 'free', 'commit', 'commitFree', 'virt', 'freev', 'ext')]
        m = Mem()
        m.size = ctypes.sizeof(m)
        assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        available = min(m.free, m.commitFree)
    if available < 5 * 2**30 or shutil.disk_usage(HERE).free < 18 * 2**30:
        raise SystemExit("Resource gate. Defer assembly.")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def match(a, b, tol=1e-8):
    assert abs(a - b) < tol, (a, b)


def receivers(cfg, parent):
    zones = table(PAIR / "Receivers.csv")
    widths, sets, indices = {}, collections.defaultdict(set), set()
    for row in zones:
        obj, zone = row["beam"], row["zone"]
        w, d, old, level = [float(row[k]) for k in ("width_mm", "depth_mm", "previous_mm", "storey")]
        assert (old, w, d, level) == widths.setdefault(obj, (old, w, d, level))
        assert cfg["beam_widths_mm"][obj] == old and cfg["beam_depths_mm"][obj] == d
        assert zone not in sets[obj] and level in (13, 25)
        sets[obj].add(zone)
        for i in map(int, row["segments"].split()):
            f = parent["frames"][i]
            assert i not in indices and f["category"] == "BEAM" and f["object"] == obj
            indices.add(i)
            for n in f["nodes"]:
                match(parent["nodes"][str(n)][2], 51.8 if level == 13 else 99.6)
    assert len(zones) == 168 and len(indices) == 248 and len(widths) == 56
    assert all(z == {"START", "MIDDLE", "END"} for z in sets.values())
    assert collections.Counter(x[:3] for x in widths.values()) == {
        (1175, 1375, 1175): 36, (1168, 1375, 1168): 4, (1250, 1400, 1250): 16}
    assert collections.Counter(x[3] for x in widths.values()) == {13: 28, 25: 28}
    assert indices == {i for i, f in enumerate(parent["frames"]) if f["object"] in widths}
    return widths, indices


def verify_frames(parent, data, cfg, widths, indices, braces, dims):
    bmap = {int(r["segment"]): r for r in braces}
    assert len(braces) == len(bmap) == len({r["brace"] for r in braces}) == 112
    faces = set()
    steel, old_steel = 0., 0.
    di, t = [x / 1000 for x in dims]
    area = math.pi * (di - t) * t
    moment = math.pi / 64 * (di**4 - (di - 2*t)**4)
    assert collections.Counter(f["category"] for f in data["frames"]) == {
        "BEAM": 3300, "COLUMN": 450, "BRACE": 112}
    for i, (before, f) in enumerate(zip(parent["frames"], data["frames"], strict=True)):
        p, obj = f["properties"], f["object"]
        assert dict(before, properties=p, physical_width_m=f["physical_width_m"],
                    physical_depth_m=f["physical_depth_m"]) == f
        if i not in indices and (i not in bmap or di == .4064):
            assert before == f, i
        if f["category"] == "BEAM":
            w, d = cfg["beam_widths_mm"][obj]/1000, cfg["beam_depths_mm"][obj]/1000
            assert (f["physical_width_m"], f["physical_depth_m"]) == (w, d)
            match(p["A"], w*d)
            match(p["Iy"], w*d**3/12)
            match(p["Iz"], d*w**3/12)
            if i in indices:
                assert p["section"] == cfg["frame_property_overrides"][obj]["assigned_section"]
                match(p["J"], w*d**3*(1/3 - .21*(d/w)*(1 - (d/w)**4/12)))
                assert all(p[k] == before["properties"][k] for k in ("E", "G", "weight"))
                faces.add(obj)
        elif f["category"] == "BRACE":
            r = bmap[i]
            assert obj == r["brace"] and r["section"] == p["section"]
            assert f["brace_layout"] == r["brace_layout"] == "Inverted V"
            assert all(f[k] for k in ("hinged_brace", "release_i", "release_j"))
            assert p["chs_basis"] == r["chs_basis"] == "CHS_IS800_PIN_V1"
            assert p["round_m"] == [di, t] and f["physical_width_m"] == f["physical_depth_m"] == di
            ends = [data["nodes"][str(n)] for n in f["nodes"]]
            match(min(n[2] for n in ends), float(r["z_m"]))
            match(math.dist(*ends), f["length"])
            match(f["length"], float(r["effective_length_m"]))
            match(f["length"], float(r["length_m"]))
            match(f["length"], 4.841487374764079)
            assert float(r["K"]) == 1 and float(r["fy_MPa"]) == 345
            assert p["E"] == float(r["E_MPa"])*1000 == 200000000
            match(p["G"], float(r["G_MPa"])*1000, 1e-6)
            match(p["weight"], 76.972865)
            for k, v in dict(A=area, Iy=moment, Iz=moment, J=2*moment).items():
                match(p[k], v, 1e-12)
            old_steel += before["properties"]["A"] * f["length"] * p["weight"]
            steel += area * f["length"] * p["weight"]
    assert faces == set(widths)
    return steel, steel - old_steel


def verify_weight(folder, data, cfg, widths, receipt, delta_steel):
    from components.nbc105.linear_combination_schedule import _patterns
    from components.nbc105.linear_foundation_combinations import _capacity_gravity_factors
    delta = 0.
    found = set()
    for before, row in zip(table(SOURCE / LEDGER), table(folder / LEDGER), strict=True):
        obj = row["etabs_object"]
        if obj not in widths:
            assert row == before
            continue
        assert obj not in found and row["selected_policy"] == "ETABS_BEAM_CLEAR_LENGTH"
        found.add(obj)
        old, w, d, level = widths[obj]
        length = float(before["clear_length_m"])
        match(length, float(row["clear_length_m"]))
        unit = float(row["unit_weight_kN_m3"])
        match(unit, 24.992618)
        match(float(before["selected_weight_kN"]), old*d/1e6*length*unit)
        match(float(row["selected_weight_kN"]), w*d/1e6*length*unit)
        delta += (w - old)*d/1e6*length*unit
    assert found == set(widths)
    patterns = data["unfactored_patterns"]
    kinds = _patterns(patterns, cfg, {})
    loads = {k: math.fsum(-a[2] for a in v.values()) for k, v in patterns.items()}
    assert kinds == {k: {"Live":"OTHER_LIVE", "Roof Live":"ROOF_LIVE"}.get(k, "DEAD") for k in loads}
    dead = sum(v for k, v in loads.items() if kinds[k] == "DEAD")
    match(dead, receipt["dead_kN"] + delta + delta_steel, 1e-6)
    match(loads["Live"], 46080)
    match(loads["Roof Live"], 720)
    live = loads["Live"] + loads["Roof Live"]
    capacity = sum(loads[k] * v for k,v in _capacity_gravity_factors(data, cfg).items())
    match(capacity, dead + .5*live, 1e-6)
    total = data["total_downward_load_kN"]
    match(total, dead + .3*loads["Live"], 1e-6)
    rows = table(folder / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    assert len(rows) == 25
    active = 0.
    for i, r in enumerate(rows):
        match(float(r["other_live_load_kN"]), 1920 if i < 24 else 0)
        match(float(r["roof_live_load_kN_ignored"]), 0 if i < 24 else 720)
        active += float(r["dead_load_kN"]) + .6*float(r["storage_live_load_kN"]) + .3*float(r["other_live_load_kN"])
    match(total - active, receipt["removed_at_base_kN"], 1e-6)
    return dict(beam_delta_kN=delta, CHS_delta_kN=delta_steel, dead_kN=dead, live_kN=live,
                full_D_L_kN=dead + live, capacity_D_halfL_kN=capacity, model_D_03L_kN=total,
                active_Table5_kN=active, removed_at_base_kN=total-active)


def main(name):
    assert re.fullmatch(r"[A-Za-z0-9_-]+", name)
    guard()
    root = HERE / name
    root.mkdir(exist_ok=False)
    os.chdir(root)
    sys.path.insert(0, str(ENGINE))
    from components.model import outrigger_layout as L, assembly
    from components.nonlinear_time_history.wall_steel_plates import of_piers
    assert digest(Path(assembly.__file__)) == "0ee39b3943417f0f9fffee0f5f83789a5a4717714ddc78783e8d4f1cf6c6895c"
    assert digest(Path(L.__file__)) == "3613721f44bbd979f8a77dc8479e5617ec1b77e314e450140d279b0c94fd925a"
    assert all(digest(PAIR/k) == v for k, v in INPUTS.items())
    receipt = read(FROZEN / "Build/BuiltM5.json")
    assert digest(SOURCE / MODEL) == receipt["model_sha256"] == PARENT
    assert digest(SOURCE / CONFIG) == receipt["config_sha256"] == "9de742a2fb7829ad202bb0c993e1bf42951acfaa6a879f449c3992a6eb673497"
    parent = read(SOURCE / MODEL)
    widths, indices = receivers(read(SOURCE / CONFIG), parent)
    results = []
    for label, dims in (("A", [406.4, 20.]), ("B", [508., 18.])):
        guard()
        folder = root / label / "Cases/M5"
        folder.mkdir(parents=True, exist_ok=False)
        cfg = read(SOURCE / CONFIG)
        assert cfg["core_trial"]["steel_round_mm"] == [406.4, 20.]
        assert cfg["core_trial"]["plate_schedule_mm"] == [55]*5 + [36]*20
        assert cfg["outrigger_layout"]["variant"] == "M5" and not cfg["outrigger_layout"]["damped"]
        cfg["core_trial"]["steel_round_mm"] = dims
        brace_file = label + "Braces.csv"
        scope = cfg["member_scope"]
        scope.update(study="L5Pair46" + label, parent=PARENT, receiver_sha256=INPUTS["Receivers.csv"],
                     brace_sha256=INPUTS[brace_file], parent_trial_sha256=scope.pop("trial_sha256"),
                     status="ASSEMBLY ONLY. No response or reinforcement validation.")
        for obj, (old, w, d, level) in widths.items():
            cfg["beam_widths_mm"][obj] = int(w)
            cfg["frame_property_overrides"][obj] = dict(
                assigned_section=f"Beam {int(w)}*{int(d)}", width_m=w/1000, depth_m=d/1000)
        sources = [f for f in (L.METADATA, L.ASSIGNMENTS, L.MATERIALS, L.TOPOLOGY, L.LOADS) if (SOURCE/f).is_file()]
        for f in sources:
            shutil.copyfile(SOURCE / f, folder / f)
        (folder / CONFIG).write_bytes((json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())
        _, report = assembly.prepare_complete_export(folder, runtime_dir=ENGINE)
        assert report.get("elastic_assembled"), str(report.get("assembly_errors"))[:900]
        assert all(digest(folder/f) == digest(SOURCE/f) for f in sources)
        assert cfg == read(folder / CONFIG)
        data = read(folder / MODEL)
        model_sha = digest(folder / MODEL)
        assert data["config_sha256"] == digest(folder / CONFIG)
        for key in ("nodes", "shells", "supports", "diaphragms", "added_wall_mesh_support_tags"):
            assert data[key] == parent[key], key
        assert len(data["shells"]) == 10400 and len(data["supports"]) == 76 and len(data["diaphragms"]) == 25
        assert sorted(r[0] for r in of_piers(data, model_sha).values()) == [36.]*180 + [55.]*45
        steel, increase = verify_frames(parent, data, cfg, widths, indices, table(PAIR/brace_file), dims)
        weights = verify_weight(folder, data, cfg, widths, receipt, increase)
        row = dict(variant=label, layout="M5", stage="ASSEMBLY ONLY", receivers=56, zones=168,
                   segments=248, width1375=40, width1400=16, CHS=112, OD_mm=dims[0], t_mm=dims[1],
                   CHS_kN=steel, FVD=0, plated_piers=225, **weights, model_sha256=model_sha,
                   config_sha256=data["config_sha256"], parent=PARENT, receiver_sha256=INPUTS["Receivers.csv"],
                   brace_sha256=INPUTS[brace_file])
        results.append(row)
        print(row, flush=True)
        del data
    assert len({PARENT, *(r["model_sha256"] for r in results)}) == 3
    save(root / "Summary.csv", results)


if __name__ == "__main__":
    main(sys.argv[1])
