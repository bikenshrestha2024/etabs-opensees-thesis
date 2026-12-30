"""Offline EA A/B wall-line adapter. No analysis or live inputs."""
from pathlib import Path
import csv
import ctypes
import math
import os
import shutil
import sys
import time
import psutil

if not __debug__:
    raise RuntimeError("Assertions required")
for var in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
sys.path.insert(0, str(Path.cwd()))
from tools.preview50_wall import recover as rc

OUT = Path.cwd().parent / "outputs"
PAIR = OUT / "Study46/BuildPair"
DEST = OUT / "Study47/Wall"
STUDIO = OUT / "Study41/Elastic/L5R40"
ENGINE = "790d1e5edc0a4c036d1ced7c28ac3ece773a6f449a88dcd00e413a59cc9edb32"
SUMMARY = "c757e96f46263e108938d768ae8dd846837a5f723c0d20d3c5dea61a90efcbf5"
RECEIPTS = dict(
    A=("03a1b5861a7b1bbd7e3aff866dd198b9c68db52dc38b80f4bdd2fc34c6dadd97",
       "cf0846425d3576be1ca3c63c604f0bef66832cc63b6bdb052c93ad460ae26f61",
       "7fb9b6134b78795724d856e98bb7bb549db8f01b6810bbf54d16eb71d0fba437",
       "b3b6861e564e7417da7eb022935d5397d089dd8d7e3a31cc4b8529424c8606e5"),
    B=("a2760cb1afeca7cdbd1fc46b626e6d725734115832edcb30ca741ba3573c21b8",
       "e9adaa410c76a2b072f34033cacde584033fc239b8652d7fcfbcbff3ede44504",
       "53c4a25e198c9615c68407ab1ee1e2e5c300463a542c3e90f7568c10aa6a1f39",
       "b7ec6f6725a3b846fc21c05706a5285afd9e5539a6fd2fc0e27014613017374e"))
JOBS = dict(baseline=["GRAVITY", "LOAD_PATH", "MODAL_ULS"],
            spectrum=["IS_INITIAL", "COMBINATIONS_ULS", "RAYLEIGH_ULS", "DRIFT_ULS", "MRSM_ULS"])
SCHEDULE = [55] * 5 + [36] * 20
FIELDS = ("N_kN", "V_in_kN", "M_in_kNm")
sha, read = rc._sha, rc._json


def resources():
    class Memory(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (k, ctypes.c_uint64) for k in ("phys","free","commit","head","virt","vfree","extended")]
    m = Memory()
    m.size = ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    ram, head, disk = [q / 2**30 for q in (m.free, m.head, shutil.disk_usage(OUT).free)]
    print("Available RAM, commit and disk GiB", round(ram, 2), round(head, 2), round(disk, 2), flush=True)
    if ram < 4.25 or head < 5 or disk < 18:
        raise SystemExit("Defer recovery")


def guard(label):
    assert sha(Path(rc.__file__)) == ENGINE and sha(PAIR / "v1/Summary.csv") == SUMMARY
    assert sha(STUDIO / "WallLines.csv") == "8fafe6d7e42d0fced31a339ae52fb1f82503a8ef874fbd50b6d0f2d12f12c3a8"
    assert sha(STUDIO / "Sources.csv") == "c9e1e92256f916f522bb7d98cb6852ba24f750e7880ab14cb821c2b8035c177f"
    pin, = [x for x in rc._rows(PAIR / "v1/Summary.csv") if x["variant"] == label]
    assert pin["layout"] == "M5" and int(pin["plated_piers"]) == 225
    area = PAIR / "EA" / label
    root = area / "Cases/M5"
    logs = area / "Elastic"
    assert root.resolve() == root and not list(logs.glob("*.lock")) and not list(area.glob("*.lock"))
    assert not (area/"Build/Elastic.lock").exists()
    g = root / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks"
    files = {}
    for i, (phase, jobs) in enumerate(JOBS.items()):
        src = logs / (phase+"Receipt.json")
        checks = logs / (phase+"Checks.json")
        assert (sha(src),sha(checks)) == RECEIPTS[label][2*i:2*i+2]
        receipt = read(src)
        assert receipt["status"] == "FINISHED" and Path(receipt["export"]).resolve() == root
        assert all(receipt[k] == pin[k] for k in ("model_sha256","config_sha256"))
        assert [r["key"] for r in receipt["jobs"]] == jobs
        assert all(r["status"] == "DONE" for r in receipt["jobs"])
        status = Path(receipt["jobs"][0]["log"]).with_name("Status.json")
        assert status.parent.parent == g and sha(status) == sha(src)
        files.update(read(checks))
    assert {sha(f) for f in g.glob("*/Status.json")} == set(RECEIPTS[label][::2])
    for typ in ("Model_Data", "Model_Config"):
        f = root / ("OpenSees_Complete_"+typ+"_V118.json")
        assert sha(f) == pin["model_sha256" if typ.endswith("Data") else "config_sha256"]
        assert sha(f) == sha(PAIR / "v1" / label / "Cases/M5" / f.name)
    cfg = read(root / "OpenSees_Complete_Model_Config_V118.json")
    assert cfg["member_scope"]["study"] == "L5Pair46"+label
    assert all(cfg["member_scope"][k]==pin[k] for k in ("parent","receiver_sha256","brace_sha256","layout"))
    assert cfg["core_trial"]["steel_round_mm"] == [float(pin[k]) for k in ("OD_mm","t_mm")]
    assert cfg["core_trial"]["plate_schedule_mm"] == SCHEDULE and cfg["storey_heights_mm"] == rc.HEIGHTS
    assert {r["model_sha256"] for r in rc._rows(STUDIO/"Sources.csv")} == {pin["parent"]}
    gr, = root.glob("02_GRAVITY/**/Direct_OpenSees_Gravity_Summary.json")
    modal, = root.glob("04_MODAL/RUNS/ULS/*/02_RESULTS/NBC105_Modal_V111.json")
    esm, = g.glob("*/DRIFT_ULS/ESM_Drift_and_PDelta.json")
    mrsm, = root.glob("05_MRSM/RUNS/ULS/*/02_RESULTS/MRSM_Results_V132.json")
    for key, f in (("gravity",gr),("modal",modal),("esm",esm),("mrsm",mrsm)):
        assert sha(f) == files[key+"_sha256"]
    gravity, modes, static, meta = map(read, (gr,modal,esm,mrsm))
    assert gravity["ok"] and gravity["support_case"] == "PHYSICAL_32" and gravity["support_count"] == 32
    assert gravity["profile"] == "GRAVITY_1.0D_1.0L" and abs(gravity["global_vertical_residual_kN"]) < 1e-4
    assert abs(gravity["applied_downward_load_kN"] - float(pin["full_D_L_kN"])) < 1e-5
    assert modes["model_sha256"] == static["model_sha256"] == pin["model_sha256"]
    assert modes["model_config_sha256"] == static["config_sha256"] == pin["config_sha256"]
    assert modes["returned_modes"] == 96 and min(modes["cumulative_U"+a+"_percent"] for a in "XY") >= 90
    assert set(meta) == set(rc.CASES)
    for name, datum in meta.items():
        axis = static["esm_axes"][name[0]]
        assert abs(axis["seismic_weight_kN"] - float(pin["active_Table5_kN"])) < 1e-5
        assert abs(datum["reference_ESM_base_shear_kN"] - axis["base_shear_kN"]) < 1e-4
        assert abs(datum["scaled_modal_base_shear_kN"]-max(datum["unscaled_modal_base_shear_kN"],axis["base_shear_kN"])) < 1e-4
        assert datum["displacement_scale_from_7_5"] == 1 and datum["force_scale"] >= 1
        assert datum["gravity_profile"] == "SEISMIC_SOURCE" and datum["seismic_mass_policy"] == "SOURCE_DISTRIBUTED"
        assert datum["support_case_evidence"]["actual_supports"] == 32 and len(datum["modal_rows"]) == 96
        assert datum["wall_stiffness_factor"] == .5
    return root, pin, mrsm, meta

def recover(label):
    root,pin,mrsm,meta = guard(label)
    rc.PLATES = SCHEDULE[:]
    state, = root.glob("02_GRAVITY/**/Gravity_GRAVITY_1.0D_1.0L_Response_State.npz")
    receipt = read(state.with_name("Gravity_Result_V110.json"))
    assert receipt["ok"] and len(set(receipt["support_node_tags"])) == 32
    assert receipt["model_input_sha256"] and all(sha(root/k)==h for k,h in receipt["model_input_sha256"].items())
    layers, shapes = rc._mesh(root,state)
    rows, sources, cases = [], [], {}
    common = dict(model_sha256=pin["model_sha256"],config_sha256=pin["config_sha256"],
                  gravity_sha256=sha(state),map_sha256=sha(root/"OpenSees_Complete_Element_Map_V118.json"),
                  result_sha256=sha(mrsm),variant=label,summary_sha256=SUMMARY,
                  baseline_receipt_sha256=RECEIPTS[label][0],baseline_checks_sha256=RECEIPTS[label][1],
                  spectrum_receipt_sha256=RECEIPTS[label][2],spectrum_checks_sha256=RECEIPTS[label][3])
    for name in rc.CASES:
        case = meta[name]
        shell = read(mrsm.parent/case["shell_actions_index"])
        index = read(mrsm.parent/case["component_transfer_index"])
        assert not shell["shells_missing"] and shell["shells_reported"] == 13800
        assert shell["basis"] == index["basis"] == "CQC_ENVELOPE_SCALED_NBC_7_5"
        assert shell["files"] == [f"ULS_{name}_Shell_Actions.csv"]
        assert index["extra_files"] == [f"ULS_{name}_Modal_Component_Values.npz"]
        assert index["tables"]["storey_family"]["channels"] == ["Fx_kN","Fy_kN","Fz_kN","Mx_kNm","My_kNm","Mz_kNm"]
        cases[name],source = rc._case(mrsm.parent,"M5","ULS",name,case,pin["model_sha256"],layers,shapes)
        sources.append(dict(**source,**common,mass_percent=case["mass_participation_percent"],
                           support_CQC_error_percent=case["support_cqc_error_percent"],
                           cut_residual_kN=index["balance_checks"]["largest_modal_max_storey_cut_minus_applied_kN"]))
    for key,shape in shapes.items():
        assert math.isclose(shape["net_RC_m2"]+shape["steel_m2"],shape["gross_m2"],abs_tol=1e-8)
        row = dict(layout="M5",state="ULS",**shape,source="SHELLMITC4" if key[2]=="P2.1" else "NAMED_LINE",
                   scope="MRSM_INDEPENDENT_NONCONCURRENT")
        for i,field in enumerate(FIELDS):
            winner=max(rc.CASES,key=lambda n:cases[n][key][i])
            row[field]=round(float(cases[winner][key][i]),7)
            row[field+"_case"]=winner
        row["variant"]=label
        rows.append(row)
    assert len(rows)==450 and len(sources)==6 and guard(label)[0]==root
    print(label, len(rows),len(sources), max(rows,key=lambda r:r["V_in_kN"]),flush=True)
    return rows,sources


def compare(options):
    parent=list(rc._rows(STUDIO/"WallLines.csv"))
    assert len(parent)==450
    for label,(rows,sources) in options.items():
        for row,ref in zip(rows,parent,strict=True):
            assert all(str(row[k])==ref[k] for k in list(ref)[:18])
    result=[]
    for label,rows in [("L5R40",parent)]+[(k,v[0]) for k,v in options.items()]:
        for scope in ("All","P2.1 S2 BOTTOM","P2.1 S2 TOP","S13"):
            def include(r):
                if scope=="All":return True
                if scope=="S13":return int(r["storey"])==13
                return r["line"]=="P2.1" and int(r["storey"])==2 and r["cut"]==scope.split()[-1]
            ix=[i for i,row in enumerate(rows) if include(row)]
            for field in FIELDS:
                i=max(ix,key=lambda i:float(rows[i][field]))
                peak=rows[i]
                original=max(float(parent[j][field]) for j in ix)
                result.append(dict(variant=label,group=scope,action=field,storey=peak["storey"],cut=peak["cut"],
                                   line=peak["line"],case=peak[field+"_case"],magnitude=peak[field],
                                   L5R40_group_peak=original,change_pct=100*(float(peak[field])/original-1)))
    return result


def main():
    assert not sys.argv[1:] and DEST.resolve()==DEST and not DEST.is_relative_to(PAIR)
    for k in "AB":
        assert not (DEST/k).exists()
        guard(k)
    assert not (DEST/"Compare.csv").exists()
    for i in range(3):
        if i:time.sleep(15)
        resources()
    data={}
    for label in "AB":
        resources()
        data[label]=recover(label)
    tables={"Compare.csv":compare(data)}
    for label,(rows,sources) in data.items():
        guard(label)
        tables[label+"/WallLines.csv"]=rows
        tables[label+"/Sources.csv"]=sources
    for name,records in tables.items():
        path=DEST/name
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("x",encoding="utf8",newline="") as stream:
            w=csv.DictWriter(stream,fieldnames=records[0],lineterminator="\n")
            w.writeheader()
            w.writerows(records)
        print(name,sha(path))


if __name__=="__main__":
    main()

