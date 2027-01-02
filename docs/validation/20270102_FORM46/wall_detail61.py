"""Verify seven published wall indices using only finished Board 61 outputs.

[REF docs/source/docs/validation/20270102_FORM46/wall_detail61.py.md]
[REF NBC105-2025 Annex A §§5.1–5.2]
"""
import csv
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
SIZES = HERE.parent/"20261231_FINAL_RUNS/QuickResults/Sizes"


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _require(ok, name):
    if not ok:
        raise ValueError(f"Board 61 wall evidence mismatch in {name}")


def _read(path, digest=None):
    raw = path.read_bytes()
    _require(not digest or sha256(raw).hexdigest() == digest, path)
    return json.loads(raw)


def _geometry(data, model, cache):
    if model not in cache:
        path = data.parent/"isolated_model/OpenSees_Complete_Model_Data_V118.json"
        raw = path.read_bytes()
        _require(sha256(raw).hexdigest() == model, path)
        first = raw.index(b"{", raw.index(b'"nodes"'))
        last = raw.index(b"\n  },", first) + 4
        cache[model] = json.loads(raw[first:last])
    return cache[model]


def _native(data, index, tags):
    """Use native recorder metadata and preserve shell order across all channels."""
    result = {}
    channels = {"panel_strain":"strain_vertical", "strain_stress_steelX":"steel_strain",
                "strain_stress_steelY":"steel_strain", "strain_stress_concrete1":"concrete_strain",
                "strain_stress_concrete2":"concrete_strain"}
    for row in index["native"]:
        file, req = row["file"], row["request"]
        if file == "Wall_Peak_Shear_Deformation.out":
            key, channel = ("angle", 0), "shear_deformation"
        elif file.startswith("Wall_Peak_") and req[0] == "RCPanel" and req[2] in channels:
            key, channel = (req[2], req[1]-1), channels[req[2]]
        else:
            continue
        _require(key not in result and 0 <= key[1] < 5 and Path(file).name == file and row["tags"] == tags, file)
        arr = np.loadtxt(data/file).reshape(3, len(tags), len(row["channels"]))
        _require(np.isfinite(arr).all() and np.all(arr[0] <= arr[1])
                 and np.allclose(abs(arr[:2]).max(axis=0), arr[2]), file)
        result[key] = arr[:2,:,row["channels"].index(channel)].copy()
    _require(len(result) == 26, data)
    angle = abs(result.pop(("angle",0))).max(axis=0)
    return angle, {k:np.stack([result[k,i] for i in range(5)], axis=-1) for k in channels}


def _window(job, edition, published, cache):
    name = job.name
    end = _read(job/"Finished.json")
    _require(end["run"] == name.removeprefix("OutriggerBeamsT3_") and
             end["identity_sha256"] == edition["identity"], name)
    ident = _read(job/"Identity.json", edition["identity"])["job"]
    folder = job/end["run"]
    data = folder/"NONLINEAR_RC"/ident["plan"]["orientation"]
    index = _read(data/"Full_Recorder_Index.json")
    _require(index["status"] == "COMPLETE" and end["gate"]["accepted_states"] == index["samples"]
             and abs(index["through_s"]-ident["plan"]["duration_s"]) < 1e-6, name)
    design = _read(data/"Designed_Reinforcement_In_Model.json")
    bars = _read(folder/"Reinforcement_Design.json", design["design_sha256"])
    binding = _read(data/"Material_Model_Binding.json")
    mapping = _read(data/"Research_Material_Assignment_V161.json", binding["assignment_sha256"])["wall_boundary_mapping"]
    zones = _read(folder/"Wall_Boundary_Zones.json", mapping["manifest_sha256"])
    model = ident["model_sha256"]
    _require(model == bars["model_sha256"] == zones["model_sha256"] == mapping["model_sha256"]
             and mapping["unlisted_policy"] == "UNCONFINED_WEB" and design["steel_fy_MPa"] == 550, name)
    ix = _read(data/"Member_History_Index.json")
    group, = [g for g in ix["groups"] if g["category"] == "WALL"]
    shells, tags = group["members"], group["tags"]
    _require(len(shells) == len(set(tags)) == 3200 and dict(zip(shells, tags)) == index["wall_shell_tags"], name)
    angle, native = _native(data, index, tags)
    lookup = {key:i for i,key in enumerate(shells)}
    levels = np.array([index["storey_of"][str(t)] + 1 for t in tags])
    rows = []

    def add(key, count, value, basis, note, valid=True, tol=.0000051):
        original = float(published[key]["use"])
        match = valid and abs(original-float(value)) <= tol
        rows.append(dict(Run=name, Family="Shear walls", Check=key, Count=count, Published=original,
                         Recomputed=float(value), Unit="D/C", Basis=basis,
                         Status="Matches" if match else "Review", Finding=note))

    laws = {r["panel_tag"]:r for r in design["layouts"] if "panel_tag" in r}
    limits = np.empty((3200,5))
    ends = np.zeros((3200,5), dtype=bool)
    for i, shell in enumerate(shells):
        web, boundary = design["wall_panels_by_shell"][shell]
        regions = mapping["mapped_panels"].get(shell, {}).get("regions", ["WEB"]*5)
        _require(len(regions) == 5 and set(regions) <= {"BOUNDARY","WEB"}, shell)
        panel = [boundary if r=="BOUNDARY" else web for r in regions]
        _require([panel[0],panel[-1]] == design["wall_edge_panels_by_shell"][shell], shell)
        for j, p in enumerate(panel):
            law = laws[p]
            is_end = regions[j] == "BOUNDARY"
            _require(law["kind"] == ("WALL_END_ZONE" if is_end else "WALL_WEB"), shell)
            ends[i,j] = is_end
            limits[i,j] = law["eps_cu" if is_end else "eps_cover_lost"]
            _require(limits[i,j] > law["eps_cc" if is_end else "eps_c0"] > 0, shell)
    low, high = native["panel_strain"]
    core = np.maximum(0., -low)/limits
    states = {r["member"]:r for r in _csv(data/"Member_States.csv") if r["category"] == "WALL"}
    _require(len(states) == 3200, name)
    ratios = np.array([float(states[s]["core_ratio"]) for s in shells])
    ok = all(int(states[s]["element"]) == t and int(states[s]["storey"]) == levels[i]
             and math.isclose(float(states[s]["compression_strain"]), low[i].min(), rel_tol=5.1e-6)
             and math.isclose(float(states[s]["tension_strain"]), high[i].max(), rel_tol=5.1e-6)
             for i,(s,t) in enumerate(zip(shells,tags)))
    ok = ok and np.allclose(ratios, core.max(axis=1), atol=1e-9, rtol=5.1e-6)
    edge_law = np.column_stack([limits[:,0]]*4 + [limits[:,4]])
    wrong = int(np.count_nonzero(edge_law != limits))
    i,j = np.unravel_index(core.argmax(), core.shape)
    label = "Confined end" if ends[i,j] else "Unconfined web"
    add("wall_core", core.size, core.max(), "All five vertical panel minima against their assigned web or boundary limit",
        f"{label}, shell {shells[i]} panel {j+1}. Web {core[~ends].max():.6f}, confined end {core[ends].max():.6f}. "
        f"{wrong} differing panel limits under edge selection.",
        valid=ok and wrong == 0 and abs(ratios.max()-float(published["wall_core"]["use"])) <= .0000051,
        tol=.0000056)  # Member_States.csv stores six significant digits before the five-decimal publication.

    raw = np.memmap(data/"Member_History.f32", mode="r", dtype="<f4").reshape(-1,ix["columns"])
    _require(np.all(np.diff(raw[:,0])>0) and abs(float(raw[-1,0])-index["through_s"]) <= .021, name)
    first, width = 1+group["first"], len(group["channels"])
    a = raw[:,first:first+width*3200].reshape(len(raw),3200,width)
    samples = [a[:,:,group["channels"].index(c)] for c in ("first_vertical_strain","last_vertical_strain")]
    comp = np.maximum(0., -np.minimum(samples[0].min(axis=0), samples[1].min(axis=0)))
    tens = np.maximum(0., np.maximum(samples[0].max(axis=0), samples[1].max(axis=0)))
    add("wall_aci_concrete", 6400, comp.max()/.005, "Sampled first and last panel vertical compression / 0.005",
        f"Shell {shells[comp.argmax()]}. Native all-panel peak ratio {-low.min()/.005:.6f}. Includes web panels.",
        valid=np.all(comp <= np.maximum(0., -low.min(axis=1))+1e-8))
    steel = native["strain_stress_steelY"]
    add("wall_aci_bars", 6400, tens.max()/.01, "Sampled first and last panel vertical tension / 0.010",
        f"Shell {shells[tens.argmax()]}. Native all-panel SteelY peak ratio {steel[1].max()/.01:.6f}.",
        valid=np.all(tens <= np.maximum(0., high.max(axis=1))+1e-8)
              and np.allclose(native["panel_strain"], steel, rtol=1e-5, atol=1e-8))
    crushing = -np.minimum(native["strain_stress_concrete1"][0], native["strain_stress_concrete2"][0])
    i,j = np.unravel_index(crushing.argmax(), crushing.shape)
    add("wall_shear_struts", 32000, crushing.max()/.0035, "Two diagonal struts per panel, peak compressive strain / 0.0035",
        f"Shell {shells[i]} panel {j+1}. Project strain screen.")
    horizontal = abs(native["strain_stress_steelX"]).max(axis=0)
    i,j = np.unravel_index(horizontal.argmax(), horizontal.shape)
    add("wall_shear_bars", 16000, horizontal.max()/(550/200000), "Peak absolute horizontal bar strain / (550 / 200000)",
        f"Shell {shells[i]} panel {j+1}. At the model modulus {design['steel_E_MPa']:.2f} MPa the ratio is "
        f"{horizontal.max()*design['steel_E_MPa']/550:.6f}.")

    nodes = _geometry(data, model, cache)
    targets = _read(data/"Wall_Coupling_Targets.json")["walls"]
    dims = {}
    for shell,tag,ids in targets:
        s = str(shell)
        _require(tags[lookup[s]] == tag and s not in dims, s)
        points = [nodes[str(n)] for n in ids]
        spans = [max(v)-min(v) for v in zip(*points)]
        dims[s] = math.hypot(*spans[:2]), spans[2]
    ratios, used = {}, set()
    for pier in zones["pier_coverage"]:
        area, total = 0., 0.
        for k in pier["source_shell_indices"]:
            s = str(k)
            _require(s not in used, s)
            used.add(s)
            length, height = dims[s]
            area += length*height
            total += length*angle[lookup[s]]
        ratios[pier["id"]] = total/area/.006
    _require(used == set(shells) and set(ratios) == set(edition["piers"]), name)
    key = max(ratios, key=ratios.get)
    add("wall_shear_angle", len(ratios), ratios[key], "Area-weighted mean of shell peak shear displacements / heights / 0.006",
        f"{key}. Different shells may peak at different times.")
    checks = {r["pier"]:r for r in _csv(data/"Wall_Pier_Checks.csv")}
    minimum = {}
    for w in bars["walls"]:
        k = w["pier"]
        diameter, spacing = w["horizontal_bars"]
        provided = 2*math.pi*diameter**2/4
        gross = spacing*w["thickness_mm"]
        _require(math.isclose(provided, float(checks[k]["steel_provided_mm2"]))
                 and math.isclose(provided/gross, w["horizontal_ratio"]), k)
        if edition["piers"][k][10] <= 1:
            minimum[k] = .0025*gross/provided
    _require(set(checks) == set(edition["piers"]) and minimum, name)
    add("wall_bars", len(minimum), max(minimum.values()), "Two curtains, 0.25% gross minimum / horizontal reinforcement provided",
        f"{len(minimum)} of 225 piers inside the plate screen. Minimum steel only, no RC capacity credit.")
    return rows


def audit(outputs):
    """Check the stored 55-window edition, never the live queue."""
    edition = json.loads(gzip.decompress((HERE/"Plate61.json.gz").read_bytes()))
    published, cache, rows = {}, {}, []
    for r in _csv(SIZES/"Checks.csv"):
        published.setdefault(r["run"], {})[r["check"]] = r
    root = Path(outputs)/"OutriggerBeams/T3"
    _require(len(edition)==55, "scope")
    for name, item in edition.items():
        job, = [d/"Runs"/name for d in (root/"Critical", root/"Nonlinear_M0_M6")
                if (d/"Runs"/name/"Finished.json").is_file()]
        rows.extend(_window(job, item, published[name], cache))
    return rows
