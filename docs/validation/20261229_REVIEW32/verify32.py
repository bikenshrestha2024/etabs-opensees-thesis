"""Review 32 archival validation, no model import or solver interaction."""
from pathlib import Path
import csv
import hashlib
import json
import math
import zipfile
from xml.etree import ElementTree as ET

if not __debug__:
    raise RuntimeError('Use Python with assertions enabled')
here = Path(__file__).resolve().parent
root = here.parents[2]
report = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_32"

def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

def table(name):
    return rows(report / (name+".csv"))

def unique(data, keys, n):
    assert len(data)==len({tuple(x[k] for k in keys.split()) for x in data})==n,keys

for key,digest in json.loads((here/"Hashes.json").read_bytes()).items():
    assert sha(here/key)==digest,key
idx=[r for r in rows(root/"REPORTS/INDEX.csv") if (root/"REPORTS"/r["file"]).parent==report]
unique(idx,"file",len(list(report.iterdir())))
assert all(sha(root/"REPORTS"/r["file"])==r["sha256"] for r in idx)
layouts={"M0","M1","M5","M6"}
status=json.loads((here/"PreviewStatus.json").read_bytes())
assert {s["layout"] for s in status}==layouts
assert all(s["complete"]==len(s["stages"])==13 and set(s["stages"].values())=={"DONE"}
           and s["design_acceptance"]=="NOT_VERIFIED" for s in status)
models={s["layout"]:s["model_sha256"] for s in status}
unique(table("PreviewMRSM"),"layout state case",48)
unique(table("M6Stories"),"state case story_number",300)
assert all(int(r["modes"])==96 and float(r["mass_percent"])>=90 for r in table("PreviewModal"))
for state,n in (("ULS",16),("SLS",8)):
    data=table("M6"+state)
    unique(data,"combination",n)
    with zipfile.ZipFile(here/f"M6_{state}_Forces.zip")as z:
        assert len(z.namelist())==3*n+1 and z.testzip() is None
        for r in data:
            assert min(float(r[k])for k in ("UX","UY"))>=90 and int(r["modes"])==96
            for key,filename in (("source","Source.json"),("support","Supports.csv"),
                     ("walls","Native_Wall_Section_Actions.csv"),("frames","Native_Member_Component_Envelopes.csv")):
                path=filename if key=="source" else r["combination"]+"/"+filename
                assert hashlib.sha256(z.read(path)).hexdigest()==r[key+"_sha256"]
unique(table("Inputs"),"layout combination",196)
assert all(r["model_sha256"]==models[r["layout"]] for r in table("Inputs"))
unique(table("Summary"),"layout trial",28)
flags=table("Flags")
for r in table("Summary"):
    assert int(r["flags"])==sum(x["layout"]==r["layout"] and x["trial"]==r["trial"] for x in flags)
    if r["trial"]=="F":
        assert int(r["flags"])==0 and float(r["min_SCWB"])>1.2
assert {r["trial"]for r in table("Summary") if int(r["flags"])}==set("ABCDE")|{"Cage17"}
schedule=table("TrialF")
unique(schedule,"beam zone",184)
assert len({r["beam"] for r in schedule})==66
assert len([r for r in schedule if r["b_mm"]==r["h_mm"]=="1250"])==56*3
assert len([r for r in schedule if r["top_n"]=="9"])==4
unique(table("WallLines"),"layout state line storey cut",3600)
unique(table("WallSources"),"layout state case",48)
for r in table("WallLines"):
    assert math.isclose(float(r["net_RC_m2"])+float(r["steel_m2"]),float(r["gross_m2"]))
    assert math.isclose(float(r["gross_m2"]),0.6*abs(float(r["end_m"])-float(r["start_m"])))
    if (r["layout"],r["state"],r["line"],r["storey"])==("M5","ULS","P2.1","2"):
        assert round(float(r["V_in_kN"]),2)=={"TOP":9671.69,"BOTTOM":8882.55}[r["cut"]]
sizing=table("Sizing")
assert len(sizing)==2319 and not any(x["ratio"].startswith("2.69147") for x in sizing)
hit,=[r for r in sizing if r["model"]=="P36" and r["status"]=="OVER"]
assert hit["layout"]=="M5" and round(float(hit["ratio"]),6)==1.051821
assert all(x["status"] in {"N/A","HOLD"} for x in sizing if x["model"]=="TrialF" and x["method"]=="NLTHA")
unique(table("IFC"),"profile layout",28)
unique(table("RevitMapping"),"global_id",462)
assert sum(int(r["geometry_changed"])for r in table("RevitMapping"))==392
with zipfile.ZipFile(here/"TrialF_IFC.zip")as z:
    assert z.testzip() is None
    for r in table("IFC"):
        if r["profile"]=="TrialF":
            body=z.read(r["file"])
            assert hashlib.sha256(body).hexdigest()==r["sha256"]
            assert body.count(b"IFCPLATE(")==body.count(b"IFCWALL(")==225
            for x in table("RevitMapping"):
                if r["layout"]==x["layout"]:
                    assert x["global_id"].encode() in body
unique(table("MatchedJobs"),"job",14)
assert table("MatchedJobs")[0]["job"]=="F_M5_Gorkha_XY_ULS_1"
for r in table("MatchedJobs"):
    assert r["status"]=="HELD" and not r["target_sha256"]
    assert sha(report/"TrialF.csv")==r["trial_sha256"] and sha(here/"HeldManifest.json")==r["manifest_sha256"]
for ext in ("xlsx","docx"):
    with zipfile.ZipFile(report/("Depth650_Review_32."+ext))as z:
        assert z.testzip() is None
        if ext=="xlsx":
            assert len(ET.fromstring(z.read("xl/workbook.xml")).findall(".//{*}sheet"))==8
            cells=ET.fromstring(z.read("xl/worksheets/sheet6.xml")).findall(".//{*}c")
            formulas=[r for r in cells if r.find("{*}f")is not None]
            assert len(formulas)==16 and all(float(r.findtext("{*}v"))==0 for r in formulas)
        else:
            assert "1.051821" in z.read("word/document.xml").decode()
print("Review 32 verified. 52 stages, 196 combinations, 28 comparisons, 3600 wall faces, 462 IFC mappings, 14 held tests, both Office files.")
