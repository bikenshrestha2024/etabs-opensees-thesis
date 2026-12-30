"""Check full-system 96-mode header responses and prepare per-opening hinge parameters without OpenSees."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
if not __debug__:
    raise RuntimeError("Assertions required")
sys.dont_write_bytecode = True
for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
BASE = OUT / "Study40/Lower5"
PAIR = OUT / "Study46/BuildPair/EA"
PACK = OUT / "Study42/Adapter/L5R40"
VERIFY = OUT / "Study46/Response"
ENGINE = BASE / "Engine"
CHECKS = {
    "model/lintel_beam_hinge.py": "91c1ac9acbcf03eb8bcf9c37f9c5f0606da7629d1b9c16a571df0fb8a04c9638",
    "model/lintel_demand_opensees.py": "123115c8cd6c9722e4f02dcfebe3ece3cc3ddfed16413c2b6cf90656cd24c97f",
    "nonlinear_time_history/wall_boundary_mapping.py": "25e5289ea121d11980da024cf4fd62052fadcc81be00c3395dbabe3a4668f641",
    "sections/lintel_diagonal_design.py": "698d02e2d76bc1406c6b48d55b26edc1c90fe9384f03279d260668efe4b42051",
    "sections/coupling_beam_hinge.py": "c9dc4a431835745ee45f7e791fab1a2dc3c926d1a502750ea6329101c508218f",
    "nbc105/clause_07_modal_response_spectrum.py": "6f3417ce257ddd776806eaf0e01bf41bc8136c754fea5b8953a6b7d43623931c",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as s:
        return list(csv.DictReader(s))


assert sha(VERIFY/"response46.py") == "e1530be3cada7bd8e5844f537a3937bb41ea38fbe3888b0c954dc9a8a72eed9a"
sys.path.insert(0, str(VERIFY))
import response46
assert sha(BASE/"Header/header.py") == "f8e62ca038165b0b392b01f111d480f79fc2b2bed016b2a74c1682c4b233c9b9"
sys.path[:0] = [str(ENGINE), str(BASE/"Header")]
import header
os.environ.update(header.SWITCHES, OPENSEES_LINTEL_BEAM_HINGE="TBI")
for rel, digest in CHECKS.items():
    assert sha(ENGINE/"components"/rel) == digest, rel
from components.model import lintel_beam_hinge as lh
from components.model.lintel_demand_opensees import lintel_geometry
from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
from components.sections.lintel_diagonal_design import hinge_for_demand
from components.sections.coupling_beam_hinge import hinge_material
from components.nbc105.clause_07_modal_response_spectrum import cqc_correlation_matrix


def binding(model, case):
    """Use only bar geometry from the archived schedule. Never transfer the old modal shears."""
    assert sha(PACK/"Verified.json") == "fa9557f833bfbf54d0ac06b75c59e36c3de092bb47340c3a9d3c7e1ebc035a23"
    pin = read(PACK/"Verified.json")
    for f in ("HeaderMap.csv", "Reinforcement_Design.json"):
        assert sha(PACK/f) == pin["sha256"][f]
    bars = read(PACK/"Reinforcement_Design.json")
    assert bars["steel_fy_MPa"] == 550 and bars["model_sha256"] == pin["model_sha256"] == response46.ep.PARENT
    schedule = {h["beam"]:h for h in bars["coupling_beams"]}
    lookup = {r["object"]:r for r in rows(PACK/"HeaderMap.csv")}
    payload = read(case/lh.DATA_FILENAME)
    cfg = read(case/response46.ep.CONFIG)
    assert cfg["core_trial"]["plate_schedule_mm"] == [55]*5+[36]*20
    assert cfg["member_scope"]["study"] == ("L5R40" if model["variant"] == "L5R40" else "L5Pair46"+model["variant"])
    assert payload["config_sha256"] == model["config_sha256"]
    assert lh.linear_coupling_beams(case) == "TBI" and lintel_geometry(payload, lh.lintel_objects()) == header.GEOMETRY
    plan = lh.lintel_beam_hinge_plan(payload, "TBI", False, model_dir=case)
    assert set(plan) == set(lookup) == set(lh.lintel_objects())
    assert len(plan) == len(schedule) == len(bars["coupling_beams"]) == len(rows(PACK/"HeaderMap.csv")) == 100
    result = {}
    for op in node_derived_pier_layout(payload, model["model_sha256"])["openings"]:
        cells = [payload["shells"][i] for i in op["header_shell_indices"]]
        key, = {str(c["object"]) for c in cells}
        assert key not in result and len(cells) == 2 and not any(c["properties"].get("steel_plate_m") for c in cells)
        r, m, p = schedule[op["id"]], lookup[key], plan[key]
        assert (op["id"], p["bay"], p["story"]) == (m["opening"], m["bay"], m["story"])
        count, dia = r["diagonal_bars"]
        angle = r["diagonal_angle_deg"]
        assert (count, dia, angle) == (int(m["diagonal_count"]), int(m["bar_mm"]), float(m["angle_deg"]))
        area = count*math.pi*dia**2/4
        nominal = 2*.55*area*math.sin(math.radians(angle))
        strength = .87*nominal
        assert p["fy_mpa"] == 550 and r["fck_MPa"] == 45
        assert math.isclose(area,r["diagonal_provided_mm2"]) and math.isclose(strength,r["design_strength_kN"])
        assert math.isclose(nominal,float(m["hinge_nominal_kN"]))
        law = hinge_for_demand(vu_kN=strength, fy_mpa=550, alpha_deg=angle, rigidity=20., basis="TBI",
                               e_kpa=p["e_kpa"], nu=p["nu"], **header.GEOMETRY)
        points = law["backbone"]["points"]
        material, args = hinge_material(points,"TESTED")
        assert material == "Pinching4" and math.isclose(args[0], nominal)
        assert math.isclose(points[0][0]*20*law["k_beam_kN_per_m"], nominal)
        result[key] = dict(opening=op["id"], bay=p["bay"], storey=int(p["story"][5:]),
                           count=count, diameter_mm=dia, angle_deg=angle, design_kN=strength, nominal_kN=nominal,
                           end_nodes=[p[k] for k in ("left_bottom","left_top","right_bottom","right_top")],
                           mid_nodes=[p["mid_bottom"],p["mid_top"]], material=material, arguments=args)
    assert set(result) == set(plan) and {r["opening"] for r in result.values()} == set(schedule)
    assert len({r["angle_deg"] for r in result.values()}) == 4
    return result


def check_files(model, case, assigned, sources):
    label = model["variant"]
    def source(path):
        assert path.resolve() == path and path.is_relative_to(case)
        sources.append(dict(variant=label, file=path.relative_to(case).as_posix(), sha256=sha(path), bytes=path.stat().st_size))
        return path
    gfile, = case.glob("02_GRAVITY/**/*Coupling_Beam_Actions.csv")
    gravity = rows(source(gfile))
    assert len(gravity) == 100 and all(r["response_case"]=="GRAVITY_1.0D_1.0L" for r in gravity)
    dead = {r["object"]:float(r["V_mid_kN"]) for r in gravity}
    assert set(dead) == set(assigned) and all(math.isfinite(y) for y in dead.values())
    file, = case.glob("05_MRSM/RUNS/ULS/*/02_RESULTS/MRSM_Results_V132.json")
    modal, = case.glob("04_MODAL/RUNS/ULS/*/02_RESULTS/NBC105_Modal_V111.json")
    basis = read(source(modal))
    values = read(source(file))
    envelope = {key:[] for key in assigned}
    for name, spectrum in values.items():
        assert spectrum["modal_numeric_sha256"] == basis["modal_numeric_sha256"]
        assert spectrum["spectrum_basis"]["modal_damping_ratio"] == .05
        index = read(source(file.parent/spectrum["component_transfer_index"]))
        assert index["model_sha256"] == model["model_sha256"] and index["response_case"] == name
        assert index["model"]["hinge_lintels"] and index["basis"] == "CQC_ENVELOPE_SCALED_NBC_7_5"
        t = index["tables"]["coupling_beam"]
        raw = rows(source(file.parent/t["file"]))
        assert len(raw) == t["rows"] == 100 and {r["object"] for r in raw} == set(assigned)
        assert index["extra_files"] == ["ULS_"+name+"_Modal_Component_Values.npz"]
        with np.load(source(file.parent/index["extra_files"][0]), allow_pickle=False) as archive:
            y, w, rho = archive["coupling_beam"], archive["omega_rad_s"], archive["cqc_correlation"]
            scale = float(archive["force_scale"])
        assert y.shape == (96,100,20) and np.isfinite(y).all() and w.shape == (96,)
        assert np.allclose(w, [r["omega_rad_s"] for r in basis["rows"]], rtol=1e-8)
        assert np.allclose(rho,cqc_correlation_matrix(w.tolist(),.05),rtol=1e-10,atol=1e-13)
        assert math.isclose(scale,spectrum["force_scale"])
        power = np.einsum("ijk,il,ljk->jk", y,rho,y,optimize=True)
        assert power.min() >= -1e-10
        recombined = np.sqrt(np.maximum(0,power))
        for i, channel in enumerate(t["channels"]):
            if channel not in ("rotation_rad","chord_rad"):
                recombined[:,i] *= scale
            assert np.allclose(recombined[:,i],[float(r[channel]) for r in raw],rtol=1e-6,atol=1e-9), channel
        for r, data in zip(raw,recombined,strict=True):
            key = r["object"]
            h = assigned[key]
            assert r["response_case"] == name and r["representation"] == "BEAM_HINGE"
            assert int(r["storey"]) == h["storey"] and r["bay"] == h["bay"]
            assert (float(r["ln_m"]),float(r["depth_m"]),float(r["tw_m"])) == (2,1.5,.6)
            a = dict(zip(t["channels"], data.tolist(), strict=True))
            peak, loc = max((a[f"V_{pos}_kN"],pos) for pos in ("left","mid","right"))
            rotation = a["rotation_rad"]*index["displacement_factor"]
            assert math.isclose(rotation,float(r["design_rotation_rad"]),rel_tol=1e-6,abs_tol=1e-9)
            envelope[key].append((peak,name,loc,a["V_mid_kN"],rotation))
    checked = []
    for key, cases in envelope.items():
        assert len(cases) == 6
        h = assigned[key]
        shear, case_id, station, _, _ = max(cases)
        mid, midcase = max((r[3],r[1]) for r in cases)
        rot, rotcase = max((r[4],r[1]) for r in cases)
        checked.append(dict(variant=label, object=key, **{k:h[k] for k in ("opening","bay","storey","count",
            "diameter_mm","angle_deg","design_kN","nominal_kN")}, gravity_DL_LL_mid_kN=dead[key],
            mid_kN=mid, mid_case=midcase, mid_ratio=mid/h["design_kN"], peak_kN=shear, station=station,
            governing=case_id, ratio=shear/h["design_kN"], design_rotation_rad=rot, rotation_case=rotcase,
            shear_screen="WITHIN" if shear<=h["design_kN"] else "OVER"))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save")
    args=parser.parse_args()
    models, _ = response46.collect()
    files, envelopes, summary, prepared = [], [], [], {}
    for model in models:
        assert model["baseline"] == model["spectrum"] == "VERIFIED"
        label = model["variant"]
        case = (BASE if label == "L5R40" else PAIR/label)/"Cases/M5"
        for rel, digest in CHECKS.items():
            assert sha(case.parents[1]/"Engine/components"/rel)==digest,rel
        assigned = binding(model,case)
        rows_ = check_files(model,case,assigned,files)
        envelopes.extend(rows_)
        worst = max(rows_,key=lambda r:r["ratio"])
        item = dict(variant=label,model_sha256=model["model_sha256"],config_sha256=model["config_sha256"],
                    headers=100,modes=96,cases=6,highest_ratio=worst["ratio"],storey=worst["storey"],
                    object=worst["object"],case=worst["governing"],station=worst["station"],demand_kN=worst["peak_kN"],
                    design_kN=worst["design_kN"],max_mid_ratio=max(r["mid_ratio"] for r in rows_),
                    over=sum(r["ratio"]>1 for r in rows_),peak_rotation_rad=max(r["design_rotation_rad"] for r in rows_),
                    unloaded_proxy=("PARENT ONLY" if label=="L5R40" else "PENDING"),runtime_verified=False)
        summary.append(item)
        print(item,flush=True)
        if label != "L5R40":
            prepared[label] = dict(**item, geometry=header.GEOMETRY, steel_MPa=550, stiffness=20,
                pinching="TESTED",schedule_sha256=sha(PACK/"Reinforcement_Design.json"),
                scope="Bar-derived Pinching4 parameters by opening. No unloaded proxy or installed solver commands.",
                assignments=assigned)
    if args.save:
        assert re.fullmatch("[A-Za-z0-9_-]+", args.save)
        folder = HERE/args.save
        folder.mkdir(exist_ok=False)
        for name, records in (("HeaderSummary",summary),("HeaderEnvelope",envelopes),("HeaderSources",files)):
            with (folder/(name+".csv")).open("x",newline="",encoding="utf8") as f:
                out = csv.DictWriter(f,list(records[0]),lineterminator="\n")
                out.writeheader()
                out.writerows(records)
        for label,v in prepared.items():
            with (folder/(label+"Hinges.json")).open("x",encoding="utf8") as f:
                json.dump(v,f,allow_nan=False,sort_keys=True,separators=(",",":"))


if __name__ == "__main__":
    main()
