"""Nine closed intervals. Compare installed column ends and existing stronger cages on saved forces.

[REF docs/source/docs/validation/20261230_REVIEW52/columns52.py.md]
"""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import shutil
import sys

if not __debug__:
    raise RuntimeError("Enable assertions")
for var in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_T1_INTERACTION"))
from column import audit, np, section_check as rc
import psutil

PUBLIC = HERE.parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
LOCATIONS = {"L5R40": "Study42/Trials", "Original": "OutriggerBeams/T1/Nonlinear",
             "Common": "OutriggerBeams/T1/Nonlinear_M0_M6", "B21": "OutriggerBeams/B21/Nonlinear"}
OPTIONS = {"87100a76a6198922": "20Ø36", "091c9effa2b58d55": "28Ø36",
           "ceb4b1772765e317": "48Ø36", "697ec01fd97b3295": "12Ø36 + 44Ø40"}


def sources(outputs):
    cases = []
    for path, digest in (
        (PUBLIC / "T1_INTERACTION/ClosedRuns.csv", "25d66d9c1d2b1b61e9f2da44e76fddf62e6ce1a5852755446b93dcec33f15a85"),
        (outputs / "Study52/Checks/ClosedRuns.csv", "b30156f5adbbb58e80ee4c36af807a19718d0cd42de41c5ffa694ba97f8c1fef"),
    ):
        audit.sha(path, digest)
        cases.extend(audit.rows(path))
    for axis, pin, review in (
        ("XY", "e5cf8774453a0694463fea004cf540ece2c5ea280afe955ba42c98a1d7b1b37f", 46),
        ("YX", "d55bde19b3dbaaf68b5b32541c1a53b287caa6b2b4d9277aeac3c8ff33fd3dda", 49),
    ):
        item, = [q for q in audit.rows(PUBLIC / f"REVIEW_{review}/ColumnSummary.csv") if q["variant"] == "L5R40"]
        cases.append(dict(job=f"L5R40_M5_Kocaeli_{axis}_ULS_1", variant="L5R40", layout="M5", axis=axis,
                          event="Kocaeli", finished_sha256=pin, states=item["states"], samples=item["sampled"],
                          pmm=item["peak_PMM"]))
    assert len(cases) == len({r["job"] for r in cases}) == 9
    return cases


def load(outputs, r):
    target = outputs / LOCATIONS[r["variant"]] / "Runs" / r["job"]
    done = audit.read(target / "Finished.json", r["finished_sha256"])
    identity = audit.read(target / "Identity.json", done["identity_sha256"])
    job = identity["job"]
    plan = job["plan"]
    assert job["id"] == r["job"] and job["layout"] == r["layout"]
    assert (plan["event"], plan["orientation"], plan["peak_part"]) == (r["event"], r["axis"], 1)
    folder = target / done["run"]
    h = folder / "NONLINEAR_RC" / r["axis"]
    audit.sha(folder / "Completed.json", done["completed_sha256"])
    audit.sha(h / "Member_History.f32", done["member_sha256"])
    steel = audit.read(h / "Designed_Reinforcement_In_Model.json")
    design = audit.read(folder / "Reinforcement_Design.json", steel["design_sha256"])
    assert design["model_sha256"] == job["model_sha256"] and design["layout"] == job["layout"]
    assert design["plate_schedule_mm"] == [55]*5 + [36]*20
    full = audit.read(h / "Full_Recorder_Index.json")
    index = audit.read(h / "Member_History_Index.json")
    native, = [g for g in full["native"] if g["file"] == "Column_Peak_Local_Force.out"]
    group, = [g for g in index["groups"] if g["category"] == "COLUMN"]
    assert group["tags"] == native["tags"] and group["members"] == native["source"]
    assert native["channels"] == [f"{c}_{e}" for e in "IJ" for c in ("N","Vy","Vz","T","My","Mz")]
    assert "Frame N is positive in tension" in index["sign"] and index["data"] == "Member_History.f32"
    peaks = np.loadtxt(h / native["file"]).reshape(3, 450, 2, 6)
    np.testing.assert_allclose(peaks[2], np.abs(peaks[:2]).max(axis=0))
    with (h / "Column_Axial_History.csv").open(encoding="utf-8-sig") as stream:
        fields = next(csv.reader(stream))
    matrix = np.loadtxt(h / "Column_Axial_History.csv", delimiter=",", skiprows=1)
    clock = matrix[:, 0]
    assert matrix.shape == (int(r["states"]), 451) and len(clock) == done["gate"]["accepted_states"]
    assert np.all(np.diff(clock)>0) and clock[0] == 0 and math.isclose(clock[-1], plan["duration_s"])
    assert np.isfinite(matrix).all() and np.isfinite(peaks).all()
    series = np.memmap(h / index["data"], dtype="<f4", mode="r").reshape(-1, index["columns"])
    first, width = group["first"] + 1, len(group["channels"])
    data = series[:, first:first+450*width].reshape(-1,450,width)
    sel = np.searchsorted(clock, series[:,0].astype(float)-1e-6)
    assert len(sel) == int(r["samples"]) and sel[-1] == len(clock)-1 and np.all(np.diff(sel)>0)
    np.testing.assert_allclose(clock[sel], series[:,0], atol=1.e-6, rtol=0)
    tags = {idx + full["frame_tag_base"]: v for v in design["frame_map"] if v["kind"] == "COLUMN" for idx in v["indices"]}
    assert len(tags) == len(set(group["members"])) == 450 and set(tags) == set(group["tags"])
    cages = {}
    for key, count in zip(OPTIONS,(20,28,48,56),strict=True):
        c = design["sections"][key]
        assert [float(c[k]) for k in ("width_mm","depth_mm","fck_MPa","fy_MPa")] == [1300,1300,45,550]
        pts = list(map(tuple, json.loads(c["fibres_y_z_mm_area_mm2"])))
        assert len(pts) == count
        sizes = sorted(round(math.sqrt(4*a/math.pi), 5) for _,_,a in pts)
        assert sizes == ([36]*count if count != 56 else [36]*12 + [40]*44)
        cages[key] = rc.section(1300, pts)
    return tags, group, cages, full, peaks, fields, matrix, sel, data, plan["start_s"], h


def review(outputs, r):
    tags, group, cages, full, peaks, fields, matrix, sel, data, start, h = load(outputs, r)
    identity = {k:r[k] for k in ("job","variant","layout","event","axis")}
    action = {(int(x["element_tag"]),x["end"]):x for x in audit.rows(h / "Concurrent_Final_Frame_Actions.csv")}
    records, installed, highest = [], [], []
    for j,(tag,name) in enumerate(zip(group["tags"],group["members"],strict=True)):
        sid = tags[tag]["matched_id"]
        storey = 1 + full["storey_of"][str(tag)]
        assert tags[tag]["member"] == name and fields[j+1] == f"C{name}_S{storey}_N_kN"
        n = matrix[:,j+1]
        ns = -data[:,j,group["channels"].index("N")].astype(float)
        np.testing.assert_allclose(n[sel], ns, rtol=1.e-6, atol=1.e-4)
        height = 3800 if storey in (13,25) else 4000
        for k,end in enumerate("IJ"):
            my,mz = [data[:,j,group["channels"].index(f"M{d}_{end}")].astype(float) for d in "YZ"]
            sign = 1-2*k
            np.testing.assert_allclose([sign*ns[-1],my[-1],mz[-1]],
                                       [float(action[tag,end][v]) for v in ("N_kN","My_kNm","Mz_kNm")],
                                       rtol=2.e-6,atol=5.e-5)
            np.testing.assert_allclose(peaks[:2,j,k,0],[np.min(n*sign),np.max(n*sign)],rtol=1.e-6,atol=1.e-4)
            # Rounded native extrema are independent. Include the zero-moment axial branch.
            y,z = peaks[2,j,k,4:6]*1.00001 + .0001
            assert max(abs(my)) <= y and max(abs(mz)) <= z
            tests = []
            for key in list(cages)[list(cages).index(sid):]:
                cage = cages[key]
                ratio, off = rc.evaluate(cage, ns, my, mz, height)
                assert not off.any() and np.isfinite(ratio).all()
                bound = np.maximum(rc.evaluate(cage,n,y,z,height)[0], rc.evaluate(cage,n,0.,0.,height)[0])
                assert np.isfinite(bound).all() and np.all(ratio <= bound[sel]+1.e-5)
                i = int(np.argmax(ratio))
                tests.append(dict(identity, column=name, storey=storey, end=end, installed=OPTIONS[sid],
                                  option=OPTIONS[key], bars=cage.bars, area_mm2=cage.area,
                                  samples=len(sel), above=int((ratio>1).sum()), sample_max=ratio[i],
                                  record_s=start+matrix[sel[i],0],compression_kN=ns[i],My_kNm=my[i],Mz_kNm=mz[i],
                                  states=len(n),upper_bound=max(bound),bound_above=int((bound>1).sum())))
                if key == sid and max(bound)<=1 and name not in ("193","199"):
                    break
            installed.append(tests[0])
            highest.append(tests[-1])
            if tests[0]["upper_bound"]>1 or name in ("193","199"):
                records.extend(tests)
    top = max(installed,key=lambda q:q["sample_max"])
    assert len(installed) == 900 and math.isclose(top["sample_max"],float(r["pmm"]),rel_tol=1.e-9)
    summary = dict(identity, ends=len(installed), states=len(matrix), samples=len(sel),
                   column=top["column"], end=top["end"], sample_max=top["sample_max"],
                   samples_over=sum(q["above"] for q in installed), ends_over=sum(q["above"]>0 for q in installed),
                   bounds_over=sum(q["upper_bound"]>1 for q in installed),
                   changed_ends=sum(q["installed"]!=q["option"] for q in highest),
                   residual_ends=sum(q["above"]>0 for q in highest),
                   residual_bounds=sum(q["upper_bound"]>1 for q in highest),
                   residual_peak=max(q["sample_max"] for q in highest))
    return records, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    outputs, dest = args.outputs.resolve(), args.destination.resolve()
    files = ("ColumnOptions52.csv", "ColumnSummary52.csv")
    assert not dest.is_relative_to(outputs / "OutriggerBeams") and all(not (dest / f).exists() for f in files)
    rows, summaries = [], []
    for case in sources(outputs):
        assert psutil.virtual_memory().available > 4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        options, total = review(outputs, case)
        print(total, flush=True)
        rows.extend(options)
        summaries.append(total)
    assert not any(name.startswith("openseespy") for name in sys.modules)
    dest.mkdir(parents=True, exist_ok=True)
    for name, values in zip(files, (rows, summaries), strict=True):
        with (dest / name).open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(values[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(values)
