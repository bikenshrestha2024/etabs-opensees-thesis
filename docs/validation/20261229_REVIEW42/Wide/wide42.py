"""Build a detached elastic input for the four wide L5 receivers. No structural solves."""
from collections import Counter
from contextlib import contextmanager, ExitStack
import argparse
import csv
import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

import psutil

if not __debug__:
    raise RuntimeError("Do not run the checks with -O")
sys.dont_write_bytecode = True
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 15)

HERE = Path(__file__).resolve().parent
RECEIVERS = ("287", "295", "321", "331")
STUDY = "W1225R42"
MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = MODEL.replace("Data", "Config")
SHAPE = "Beam 1225*1168"
ORIGINAL = "Beam 1168*1168"
FRAME = "008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f"


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(f, value):
    if isinstance(value, list):
        raw = io.StringIO()
        writer = csv.DictWriter(raw, list(value[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(value)
        raw = raw.getvalue()
    else:
        raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False, ensure_ascii=False) + "\n"
    if f.exists():
        assert f.read_bytes() == raw.encode("utf8"), f
    else:
        f.parent.mkdir(exist_ok=True, parents=True)
        with f.open("xb") as stream:
            stream.write(raw.encode("utf8"))


def initialise(out, repo, layout):
    if psutil.virtual_memory().available < 4.25 * 2**30 or shutil.disk_usage(HERE).free < 18 * 2**30:
        raise SystemExit("Insufficient headroom for a detached export")
    frozen = out / "Study40/Lower5"
    engine = frozen / "Engine"
    root = frozen if layout == "M5" else out / "Study42/L5" / layout
    tables = out / "Study40/Frames/Tables"
    lib = repo / "docs/validation/20261229_TAPER28/Study28/Preview50/Build"
    p = (out / "Study42/Adapter/Pins.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(p).hexdigest() == "cb9032b823871ea8c68aa041edb4ee93f5352ff25ed05ca33491b35897965312"
    pins = json.loads(p)["L5R40"]
    for rel, digest in pins["engine"].items():
        assert sha(engine / "components" / rel) == digest, rel
    assert sha(tables / "Digest.json") == "bac9b342893760bc5a4d0e2d02a362dbd5223b17b425cf1f47908bb83949e75d"
    for name, digest in read(tables / "Digest.json").items():
        assert sha(tables / name) == digest
    assert sha(tables.parent / "frame40.py") == "226014eb8effe51395987a58de922bf28a2f851a7bfda22621d5c9fe2cb31fd7"
    assert sha(engine / "components/model/common_sections.py") == "3dff13c1eec1cbe0ca08addbdd57e3600a217f6a6e737f97900d6f75c10c6bda"
    assert sha(engine / "components/model/assembly.py") == "0ee39b3943417f0f9fffee0f5f83789a5a4717714ddc78783e8d4f1cf6c6895c"
    assert sha(frozen / "Build/gravity36.py") == "47b85fa3f26796f0c6b0aae94114f9d2c31ec242e0a16eda2a417ed168f38990"
    assert sha(lib / "generate.py") == "3cc94fbbfce46fd511a473c29af47b42d8ad5b277ba58352f133a5d319054d75"
    base = root / "Cases" / layout
    rc = read(root / "Build" / f"Built{layout}.json")
    pin = pins["cases"][layout]
    assert rc["layout"] == layout and sha(base / MODEL) == rc["model_sha256"] == pin["model"]
    assert sha(base / CONFIG) == rc["config_sha256"] == pin["config"]
    assert not any(k.startswith("components.") for k in sys.modules)
    os.chdir(engine)
    sys.path[:0] = list(map(str, (engine, frozen / "Build", lib, repo, tables.parent)))
    import generate as g
    import gravity36
    import frame40 as f
    assert Path(g.CS.__file__).resolve().is_relative_to(engine)
    return g, gravity36, f, base, rc, tables


def revise(cs, base, rc):
    p = read(base / CONFIG)
    cs._widths(p)
    assert p["member_scope"]["study"] == "L5R40" and p["core_trial"]["plate_schedule_mm"] == [55]*5 + [36]*20
    assert {k for k,v in p["beam_widths_mm"].items() if v == 1168} == set(RECEIVERS)
    cfg = copy.deepcopy(p)
    for k in RECEIVERS:
        assert cfg["beam_depths_mm"][k] == 1168
        assert cfg["frame_property_overrides"][k] == dict(assigned_section=ORIGINAL, width_m=1.168, depth_m=1.168)
        cfg["beam_widths_mm"][k] = 1225
        cfg["frame_property_overrides"][k].update(assigned_section=SHAPE, width_m=1.225)
    cfg["member_scope"].update(study=STUDY, parent=rc["model_sha256"],
        width_trial=dict(receivers=list(RECEIVERS), nominal_cover_mm=40, side_addition_mm=28.5,
                         inside_core_to_hoop_centrelines_mm=[1072,1072], source_frame_sha256=FRAME,
                         scope="Elastic research trial. Existing bar centres and hoops. Added side concrete unconfined."))
    return cfg


@contextmanager
def elastic_sections(cs, cfg):
    """Only accept the exact independently derived trial schedule in this process."""
    expected = copy.deepcopy(cfg)

    def widths(c):
        for key in ("beam_widths_mm", "beam_depths_mm", "frame_property_overrides", "member_scope"):
            if c.get(key) != expected[key]:
                raise ValueError("Unexpected wide trial assignment " + key)
        return c["beam_widths_mm"]

    def depths(c, actual):
        if actual != widths(c):
            raise ValueError("Depth and width lists have different origins")
        return c["beam_depths_mm"]

    import inspect
    # Fix the stale five-thickness comparison inherited from Preview50. Keep the
    # native checks for every wall object, elevation, thickness and shell count.
    source = inspect.getsource(cs.differences)
    assert source.count("if plates != {PLATE,.040,.045,.050,.055}:") == 1
    corrected = source.replace("if plates != {PLATE,.040,.045,.050,.055}:",
                               "if plates != {PLATE,.055}:").replace("instead of {1e3 * PLATE:g} mm",
                                                                    "instead of 36 and 55 mm")
    local = {}
    exec(compile(corrected, "<verified W1225 plate set>", "exec"), vars(cs), local)
    with ExitStack() as stack:
        stack.enter_context(patch.object(cs, "differences", local["differences"]))
        for key, v in (("CURRENT_STUDY", STUDY), ("SCHEDULES", (*cs.SCHEDULES, STUDY)),
                       ("_widths", widths), ("_depths", depths)):
            stack.enter_context(patch.object(cs, key, v))
        stack.enter_context(patch.dict(cs.FRAMES["BEAM"], {SHAPE: 1.225 * 1.168}))
        assert widths(cfg) and depths(cfg, widths(cfg))
        for key in ("beam_widths_mm", "beam_depths_mm", "frame_property_overrides"):
            invalid = copy.deepcopy(cfg)
            invalid[key]["287"] = None
            try:
                widths(invalid)
            except ValueError:
                continue
            raise AssertionError("Modified trial accepted")
        yield


def assemble(g, base, rc, cfg, dest):
    L = g.L
    inputs = [name for name in (L.METADATA, L.ASSIGNMENTS, L.MATERIALS, L.TOPOLOGY, L.LOADS)
              if (base / name).is_file()]
    if not dest.exists():
        dest.mkdir(parents=True)
        for name in inputs:
            shutil.copyfile(base / name, dest / name)
        save(dest / CONFIG, cfg)
        _, rep = g.prepare_complete_export(dest)
        if not rep.get("elastic_assembled"):
            raise ValueError(str(rep.get("assembly_errors"))[:1000])
    for name in inputs:
        assert sha(base / name) == sha(dest / name)
    assert cfg == read(dest / CONFIG)
    mi = sha(dest / MODEL)
    data = read(dest / MODEL)
    assert data["config_sha256"] == sha(dest / CONFIG) and rc["model_sha256"] != mi
    devices = g.verifydevices(base, dest, rc["model_sha256"], data, cfg, mi)
    if devices:
        path = g.dh.review_path(dest, mi)
        nom = read(path)
        nom["scope"] = "W1225R42 isolated comparison. Replace nominated hosts."
        g.atomic_json(path, nom)
    assert len(devices) == rc["FVD"] == {"M6":40,"M2":20,"M4":20}.get(base.name,0)
    assert all(d["parameters"] == dict(Cd=5200, K=362478.46104403114, alpha=.4) for d in devices)
    g.CS._check_inventory(dest, data, [v["source_frame"] for v in devices], cfg)
    receipt = read(base / L.RECEIPT)
    receipt.update(model_sha256=mi, trial_parent=rc["model_sha256"])
    for path, obj in ((dest/L.RECEIPT,receipt),(dest/g.FOLDER/g.SITE,g.study_site_values(base))):
        if path.exists():
            assert read(path) == obj
        else:
            path.parent.mkdir(exist_ok=True,parents=True)
            g.atomic_json(path,obj)
    assert not g.CS.case_differences(dest), g.CS.case_differences(dest)
    return data

def rectangular_j(w, d):
    a, c = max(w,d), min(w,d)
    return a*c**3*(1/3 - .21*(c/a)*(1-c**4/(12*a**4)))


class Trace:
    """Record section declarations without launching OpenSees."""
    def __init__(self):
        self.materials, self.frames = {}, {}

    def uniaxialMaterial(self, name, key, *p):
        assert key not in self.materials
        self.materials[key] = (name, *p)

    def section(self, kind, tag, key, gj):
        assert kind == "Fiber" and key == "-GJ" and tag not in self.frames
        self.current = self.frames[tag] = dict(gj=gj, patches=[], bars=[])

    def patch(self, shape, *values):
        assert shape == "rect"
        self.current["patches"].append(values)

    def fiber(self, *values):
        self.current["bars"].append(values)


def receiver_section(model, sec, factor):
    """Use the original confined section and append two unconfined side strips.

    This handler is for the four widened objects only. No other trial object
    uses an 1168 square. Keep the parent section cache, keyed by the original cage.
    """
    from components.nonlinear_time_history.designed_reinforcement import BEAM_FIBRES
    from components.sections import definitions
    assert sec[:4] == ("BEAM",1225.,1168.,45.) and sec[5:8] == (40.,16.,75.)
    assert factor == 1.
    before = len(model.sections)
    # Use the same gross Saint-Venant J convention as the assembled export.
    with patch.object(definitions, "rectangular_torsion_J", return_value=rectangular_j(1225.,1168.)):
        tag = model.section("BEAM",1168.,*sec[2:],torsion_factor=factor, confined=True)
    if len(model.sections) == before:
        return tag
    row = model.rows[-1]
    assert row["section_tag"] == tag
    for y1,y2 in ((-.6125,-.584),(.584,.6125)):
        model.ops.patch("rect",row["cover_material_tag"],1,BEAM_FIBRES[1],y1,-.584,y2,.584)
    row.update(width_mm=1225.,steel_ratio=sum(p[2] for p in sec[4])/(1225*1168),
               nominal_cover_mm=40.,side_cover_mm=68.5,confined_core_mm=[1072.,1072.],
               extra_unconfined_side_mm=28.5)
    row["fibre_points_m"]["COVER"][0] = (.584+.6125)/2
    return tag


def frame_test(f, tables, original, data, torsion, root):
    from components.nonlinear_time_history import designed_reinforcement as dr
    from components.sections.definitions import RC_SECTION_CONFIG
    before = f.read_sections(tables, original)
    assert f.digest({k:f.signature(v) for k,v in before.items()}) == FRAME
    after = dict(before)
    for i,sec in before.items():
        obj = str(data["frames"][i]["object"])
        if obj in RECEIVERS:
            assert sec[:3] == ("BEAM",1168.,1168.)
            after[i] = ("BEAM",1225.,*sec[2:])
        else:
            assert sec[:3] != ("BEAM",1168.,1168.)
        assert tuple(after[i][1:3]) == f.physical(data["frames"][i])
    assert len(after) == 3750 and sum(v!=before[k] for k,v in after.items()) == 16
    design = read(tables/"WallAndHeader.json")
    old = dr.DesignedModel(Trace(),design,True)
    new = dr.DesignedModel(Trace(),design,True)
    templates = {}
    delta = []
    for i,sec in after.items():
        frame = data["frames"][i]
        obj = str(frame["object"])
        factor = torsion.get(obj,1.) if sec[0]=="BEAM" else 1.
        oldtag = old.section(*before[i],torsion_factor=factor,confined=True)
        if sec == before[i]:
            tag = new.section(*sec,torsion_factor=factor,confined=True)
            assert tag == oldtag and old.ops.frames[tag] == new.ops.frames[tag]
            continue
        tag = receiver_section(new,sec,factor)
        assert tag == oldtag
        parent, trial = old.ops.frames[tag],new.ops.frames[tag]
        assert parent["bars"] == trial["bars"] and len(parent["bars"]) == len(sec[4])
        assert trial["patches"][:5] == parent["patches"] and len(trial["patches"]) == 7
        assert all(new.ops.materials[p[0]][0]=="Concrete01" for p in trial["patches"][5:])
        _,_,_,y,z,u,v = trial["patches"][0]
        assert math.isclose(u-y,1.072) and math.isclose(v-z,1.072)
        assert math.isclose(sum((p[5]-p[3])*(p[6]-p[4])for p in trial["patches"]),1.4308)
        assert all(math.isclose(c,raw/1000)for b,p in zip(trial["bars"],sec[4],strict=True)
                   for c,raw in zip(b[:2],p[:2]))
        template = next(v for k,v in RC_SECTION_CONFIG.items() if "BEAM" in k)
        shear = dr.DesignedModel._grade(45.)["Ec_mpa"]*1000/(2*(1+template.get("poisson_ratio",.2)))
        assert math.isclose(trial["gj"]/shear,frame["properties"]["J"])
        code = f.ident(f.signature(sec))[:16]
        templates[code] = dict(**f.row_record(code,sec),core_mm="1072x1072",side_add_mm=28.5,
                               side_to_hoop_face_mm=68.5,top_bottom_to_hoop_face_mm=40)
        delta.append(dict(object=obj,frame_index=i,first=frame["nodes"][0],last=frame["nodes"][1],
                          template=code,bars=len(sec[4]),area_m2=frame["properties"]["A"],
                          Iy_m4=frame["properties"]["Iy"],Iz_m4=frame["properties"]["Iz"],
                          J_m4=frame["properties"]["J"],torsion_factor=factor,
                          GJ_fibre_kNm2=trial["gj"],retained_bar_positions=True,retained_core=True))
    assert len(templates) == 3 and len(new.sections)==len(old.sections)==90
    assert new.ops.materials == old.ops.materials
    save(root/"ReceiverSections.csv", list(templates.values()))
    save(root/"ReceiverSegments.csv", delta)
    return f.digest({k:f.signature(v) for k,v in after.items()})


def validate(g, f, base, rc, tables, cfg, dest, data, inspected, root):
    from components.model.wall_effective_stiffness import torsion_trial
    parent = read(base / MODEL)
    assert parent.keys() == data.keys()
    changed = [k for k in data if data[k] != parent[k]]
    assert set(changed) == {"config_sha256","frames","gravity","unfactored_patterns","nodal_mass",
                            "total_downward_load_kN","gravity_by_pattern_kN","load_provenance",
                            "etabs_beam_weight_audit","joint_volume_weight_audit"}, changed
    assert len(data["shells"]) == 10400 and all(data[k] == parent[k] for k in ("nodes","diaphragms","supports"))
    nodes = set()
    count = Counter()
    for a,b in zip(parent["frames"],data["frames"],strict=True):
        k = str(a["object"])
        if k not in RECEIVERS:
            assert a == b
            continue
        count[k] += 1
        nodes.update(map(str,a["nodes"]))
        props = dict(a["properties"],section=SHAPE,A=1.225*1.168,Iy=1.225*1.168**3/12,
                     Iz=1.168*1.225**3/12,J=rectangular_j(1.225,1.168))
        assert dict(a,physical_width_m=1.225,properties=props)==b
    assert count==dict.fromkeys(RECEIVERS,4) and len(nodes)==20
    assert all(math.isclose(data["nodes"][k][2],51.8) for k in nodes)
    torsion = torsion_trial(cfg,data)
    assert len(torsion)==42 and set(torsion.values())=={.1} and set(RECEIVERS).isdisjoint(torsion)
    assert Counter(v[0] for v in g.wp.of_piers(data,inspected["model_sha256"]).values()) == {55.:45,36.:180}
    diff = Counter()
    for a,b in zip(parent["load_provenance"],data["load_provenance"],strict=True):
        if a!=b:
            assert dict(a,downward_kN=b["downward_kN"])==b and b["component"]=="self_weight_beam"
            diff[b["source"]] += 1
    assert diff == {"FRAME:"+n:8 for n in RECEIVERS}
    for name in ("gravity","unfactored_patterns"):
        assert {k for k,v in data[name].items() if v!=parent[name][k]}=={"Self Weight"}
        assert {k for k,v in data[name]["Self Weight"].items() if v!=parent[name]["Self Weight"][k]}==nodes
    assert {k for k,v in data["nodal_mass"].items() if v!=parent["nodal_mass"][k]} == nodes
    def weights(folder):
        return {k["etabs_object"]:k for k in rows(folder/"ETABS_OpenSees_Beam_Weight_Reconciliation.csv")}
    old, new = weights(base), weights(dest)
    assert len(new)==750 and old.keys()==new.keys() and {k for k,v in old.items()if v!=new[k]}==set(RECEIVERS)
    delta = []
    for key in RECEIVERS:
        a,b = old[key],new[key]
        assert a["selected_policy"] == b["selected_policy"] == "ETABS_BEAM_CLEAR_LENGTH"
        assert float(a["clear_length_m"]) == float(b["clear_length_m"]) == 5.35
        extra = .057*1.168*5.35*float(b["unit_weight_kN_m3"])
        assert math.isclose(float(b["selected_weight_kN"])-float(a["selected_weight_kN"]),extra)
        delta.append(dict(object=key,storey=13,clear_m=5.35,old_kN=a["selected_weight_kN"],
                          new_kN=b["selected_weight_kN"],delta_kN=extra))
    d = sum(v["delta_kN"]for v in delta)
    assert math.isclose(9.81*sum(data["nodal_mass"][i]-parent["nodal_mass"][i]for i in nodes),d)
    for k in ("dead_kN","active_Table5_kN","model_D_03L_kN","capacity_D_halfL_kN","full_D_L_kN"):
        assert abs(inspected[k]-rc[k]-d)<1e-6,k
    for k in ("removed_at_base_kN","live_kN"):
        assert math.isclose(inspected[k],rc[k])
    file = "NBC105_ESM_Story_Weights_Assembled_V118.csv"
    for i,(a,b) in enumerate(zip(rows(base/file),rows(dest/file),strict=True),1):
        assert abs(float(b["dead_load_kN"])-float(a["dead_load_kN"])-(d if i==13 else 0))<1e-6
    save(root/"ReceiverWeights.csv",delta)
    mech = frame_test(f,tables,parent,data,torsion,root)
    inspected.update(study=STUDY,config_sha256=sha(dest/CONFIG),parent=rc["model_sha256"],
                     parent_frame_sha256=FRAME,frame_sha256=mech,delta_kN=d,added_mass_t=d/9.81,
                     CHS=rc["CHS"],FVD=rc["FVD"],linked=0,changed_segments=16,changed_mass_nodes=20,
                     identical_shells=10400,unchanged_rc_segments=3734,
                     stage="ELASTIC EXPORT AND FIBRE DECLARATIONS ONLY",solver_run=False,
                     signed_response_available=False,changed_keys=changed)
    assert sha(base/MODEL)==rc["model_sha256"] and sha(base/CONFIG)==rc["config_sha256"]
    save(root/"Build"/f"Built{base.name}.json",inspected)
    print("Verified",base.name,"model",inspected["model_sha256"],"frame",mech)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", choices=[f"M{i}"for i in range(7)])
    parser.add_argument("--outputs", type=Path, default=HERE.parents[1])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    g, gravity, f, base, rc, tables = initialise(args.outputs.resolve(), args.repo.resolve(), args.layout)
    root = HERE / "Trial" / args.layout
    dest = root / "Cases" / args.layout
    cfg = revise(g.CS, base, rc)
    with elastic_sections(g.CS, cfg):
        data = assemble(g, base, rc, cfg, dest)
        case = g.load_case(dest)
        assert case.can_launch_analyses, case
        inspected = gravity.inspect(case)
        print(inspected, flush=True)
        validate(g, f, base, rc, tables, cfg, dest, data, inspected, root)


if __name__ == "__main__":
    main()
