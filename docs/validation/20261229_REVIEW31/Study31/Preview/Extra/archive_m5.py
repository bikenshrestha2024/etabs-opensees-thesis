"""Read solved M5 data. Archive ULS and SLS combinations once, plus independent ULS/SLS stories."""
import csv, hashlib, io, json, math, os, re, zipfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
if os.name == "nt":
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)

here = Path(__file__).resolve().parent
trial = here.parents[2] / "Study28/Preview50"
root = trial / "Cases/M5"
runs = root / "05_MRSM/RUNS"
solved = here.parent / "Solved"


def sha(f):
    with f.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def load(f):
    return json.loads(f.read_bytes())


def safe(raw):
    assert not re.search(rb"(?i)[a-z]:[\\/]|users[\\/]|/home/|/mnt/", raw)
    return raw


def tabulate(name, records):
    stream = io.StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    with (here/name).open("xb") as file:
        file.write(safe(stream.getvalue().encode()))


ref, = [r for r in load(solved/"PreviewStatus.json") if r["layout"]=="M5"]
assert ref["complete"] == 13 and ref["status"] == "FINISHED"
assert sha(trial/"Build/SolvedM5.json") == ref["status_sha256"]
assert sha(root/"OpenSees_Complete_Model_Data_V118.json") == ref["model_sha256"]
assert sha(root/"OpenSees_Complete_Model_Config_V118.json") == ref["config_sha256"]
summary = {(r["state"],r["case"]):r for r in rows(solved/"PreviewMRSM.csv") if r["layout"]=="M5"}
assert len(summary)==12
stories = []
checksums = {}
for state in ("ULS","SLS"):
    raw, = (runs/state).rglob("MRSM_Results_V132.json")
    md, = (root/"04_MODAL/RUNS"/state).rglob("NBC105_Modal_V111.json")
    checksums[state] = sha(raw)
    assert checksums[state] == ref["hashes"]["MRSM_"+state] and sha(md)==ref["hashes"]["Modal_"+state]
    results = load(raw)
    assert set(results)=={a+"_"+e for a in "XY" for e in ("E0","Eplus","Eminus")}
    for case,z in sorted(results.items()):
        assert z["limit_state"]==state and z["model_sha256"]==ref["model_sha256"]
        assert z["modal_numeric_sha256"]==load(md)["modal_numeric_sha256"] and len(z["modal_rows"])==96
        assert z["mass_participation_percent"]>=90 and z["displacement_scale_from_7_5"]==1.
        assert z["drift_basis"]=="ETABS_COMPARISON"
        hist = sorted(z["stories"], key=lambda i:i["story_number"])
        assert [i["story_number"] for i in hist]==list(range(1,26))
        peak = max(hist, key=lambda i:i["design_drift_ratio"])
        report = summary[state,case]
        assert int(report["storey"])==peak["story_number"] and float(report["drift"])==peak["design_drift_ratio"]
        assert float(report["roof_mm"])==hist[-1]["design_displacement_m"]*1000
        for n,row in enumerate(hist,1):
            assert all(math.isfinite(v) for v in row.values())
            assert math.isclose(row["height_m"], 4*n-.2*(n>=13)-.2*(n==25))
            stories.append(dict(layout="M5",state=state,case=case,**row))
assert len(stories)==300

for state,num in [("ULS",16),("SLS",8)]:
    files = sorted((runs/f"LINEAR_FOUNDATION_{state}").rglob("Linear_Combination_Source.json"))
    assert len(files)==num and {sha(f) for f in files}=={ref["hashes"][f"MRSM_combos_{state}"]}
    s = load(files[0])
    assert s["model_sha256"]==ref["model_sha256"] and s["config_sha256"]==ref["config_sha256"]
    assert s["modal"]["modes"]==s["modal"]["modes_recovered"]==96
    assert s["limit_state"]==state and s["method"]=="MRSM" and s["wall_concrete"]=="BESIDE_PLATE"
    assert s["modal"]["highest_frequency_hz"]<33 and min(s["modal"]["mass_percent"].values())>=90
    assert len(set(s["physical_supports"]))==32 and s["design_acceptance"]=="NOT_VERIFIED"
    archive = here/f"M5_{state}_Forces.zip"
    index = []
    entries = {"Source.json":files[0]}
    for f in files:
        file, = f.parent.glob("MRSM*.csv")
        name = file.stem
        assert re.fullmatch(f"MRSM_{state}_[A-Za-z0-9_]+",name)
        resp = rows(file)
        assert len(resp)==33 and {r["support_tag"] for r in resp}==set(map(str,s["physical_supports"]))|{"GLOBAL_RESULTANT"}
        assert all(r["combination"]==name for r in resp)
        assert all(math.isfinite(float(r[c])) for r in resp for c in list(r)[2:8])
        entries[name+"/Supports.csv"] = file
        row = dict(layout="M5",combination=name,modes=96,UX=s["modal"]["mass_percent"]["X"],
                   UY=s["modal"]["mass_percent"]["Y"],support_sha256=sha(file),source_sha256=sha(f),
                   MRSM_ULS_sha256=checksums["ULS"],MRSM_SLS_sha256=checksums["SLS"])
        for item,tag,keys in [("Native_Wall_Section_Actions.csv","walls",("member","z_low_m","z_high_m","cut")),
                              ("Native_Member_Component_Envelopes.csv","frames",("tag","cut"))]:
            src = f.parent/item
            a = rows(src)
            assert len(a)>0 and len({tuple(r[k] for k in keys) for r in a})==len(a)
            assert all(r["combination"]==name and r["scope"]=="CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT" for r in a)
            assert all(math.isfinite(float(r[k])) for r in a for k in list(r)[-6:])
            entries[name+"/"+item] = src
            row.update({tag:len(a),tag+"_sha256":sha(src)})
        index.append(row)
    assert len(entries)==3*num+1 and len({r["combination"] for r in index})==num
    assert len({(r["walls"],r["frames"]) for r in index})==1
    with zipfile.ZipFile(archive,"x") as z:
        for name,p in entries.items():
            z.writestr(zipfile.ZipInfo(name),safe(p.read_bytes()),compress_type=zipfile.ZIP_DEFLATED,compresslevel=4)
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==3*num+1 and z.testzip() is None
        assert all(z.read(name)==p.read_bytes() for name,p in entries.items())
    tabulate(f"M5{state}.csv",index)
    print(state,len(entries),sha(archive))
tabulate("M5Stories.csv",stories)
