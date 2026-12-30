"""Read-only validation of the published damper decision. [REF FVD_M246/README.md]"""
import csv
import hashlib
import math
from pathlib import Path
import zipfile

from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[3]
REPORT=ROOT/"REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_M246"


def _rows(p):
    with p.open(encoding="utf-8-sig",newline="") as s:
        return list(csv.DictReader(s))


def _verify():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    index=[(ROOT/"REPORTS"/r["file"],r["sha256"]) for r in _rows(ROOT/"REPORTS/INDEX.csv")
           if (ROOT/"REPORTS"/r["file"]).parent==REPORT]
    assert len(index)==len(set(p for p,_ in index))==len(list(REPORT.iterdir()))
    for path,digest in index:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest, path
    data=_rows(REPORT/"Replay.csv")
    assert len({(r["run"],r["device"]) for r in data})==len(data)==520
    assert sum(int(r["states"]) for r in data)==1282460
    assert max(float(r["max_error_kN"]) for r in data)<1e-6
    assert max(float(r["reconstruction_error_mm"]) for r in data)<.001
    apex=_rows(REPORT/"Apex.csv")
    assert len(apex)==len({(r["run"],r["joint"]) for r in apex})==260
    levels=_rows(REPORT/"Summary.csv")
    assert [(r["layout"],int(r["level"])) for r in levels]==[("M2",13),("M4",13),("M6",13),("M6",25)]
    for r in levels:
        legs=[a for a in data if (a["layout"],a["level"])==(r["layout"],r["level"])]
        assert float(r["cd"])==5200 and float(r["alpha"])==.4 and float(r["K_kN_m"])==362478.46104403114
        assert len(legs)==20*int(r["windows"])
        for key in ("force_kN","travel_mm","speed_m_s","work_kJ","dashpot_mm","dashpot_speed_m_s","power_kW"):
            assert float(r[key])==max(float(z[key]) for z in legs)
        assert math.isclose(float(r["force_ratio"]),1.15*1.30**.4*float(r["force_kN"])/3000)
        assert math.isclose(float(r["travel_ratio"]),(1.3*float(r["travel_mm"])+10)/125)
        assert max(float(r[k]) for k in ("force_ratio","travel_ratio"))<1
    trial=_rows(REPORT/"Trial.csv")
    assert len(trial)==len({r["device"] for r in trial})==20
    assert all(r["stage"]=="PARTIAL" and r["layout"]=="M2" and math.isclose(float(r["time"]),4.55)
               and float(r["max_ledger_error_kJ"])<1e-6 for r in trial)
    tests=_rows(REPORT/"Tests.csv")
    assert len(tests)==len({r["job"]for r in tests})==57
    assert sum(r["prepared"]=="True" for r in tests)==55
    assert all(r["state"]=="WAITING" and r["prepared"]=="True"
               for r in tests if r["event"]=="Kocaeli")
    assert len(_rows(REPORT/"Assignments.csv"))==188
    reduced=_rows(REPORT/"Reduced.csv")
    assert len(reduced)==18 and len(_rows(REPORT/"Selected.csv"))==144
    refined=_rows(REPORT/"Refined.csv")
    assert len(refined)==18 and all(abs(float(r["force_delta_pct"]))<.0032 and
           abs(float(r["energy_error"]))<1e-3 for r in refined)
    for r in refined:
        match=[t for t in tests if t["layout"]==r["layout"] and t["event"]==r["event"]
               and t["axis"]==r["axis"] and t["prepared"]=="True"]
        if match:
            assert all(t["x_sha256"]==r["x_sha256"] and t["y_sha256"]==r["y_sha256"] for t in match)
    assert len(_rows(REPORT/"Sensitivity.csv"))==82 and len(_rows(REPORT/"DriftChoice.csv"))==26
    members=_rows(REPORT/"Members.csv")
    assert len(members)==24
    p36=[r for r in _rows(REPORT.parent/"REVIEW_45/ReviewChecks.csv")
         if r["method"]=="NLTHA" and r["layout"] in ("M2","M4","M6")]
    assert len(p36)==732
    for r in members:
        checks=[a for a in p36 if a["layout"]==r["layout"] and a["member"]==r["family"]]
        for flag,label in (("WITHIN","within"),("REVIEW","review"),("NO DATA","gaps"),("N/A","absent")):
            n=sum(a["status"]==flag for a in checks)
            if n:
                assert f"{n} {label}" in r["nonlinear"]
    with zipfile.ZipFile(REPORT/"FVD_M246.docx") as archive:
        assert archive.testzip() is None
        xml=archive.read("word/document.xml").decode()
        assert all(s in xml for s in ("Kocaeli XY","Kobe YX","4.55","2,980.1","0.9966"))
    book=load_workbook(REPORT/"FVD_M246.xlsx",data_only=True,read_only=True)
    assert len(book.sheetnames)==7
    for sheet in book:
        assert all(c.data_type!="e" for row in sheet for c in row)
    assert "P36 21 within, 7 review" in {v for row in book["Members"].values for v in row}
    for row,r in zip(list(book["Decision"].values)[10:14],levels,strict=True):
        for pos,key in ((5,"force_kN"),(6,"force_check_kN"),(7,"force_ratio"),(9,"travel_mm"),
                        (10,"travel_check_mm"),(11,"travel_ratio")):
            assert math.isclose(row[pos],float(r[key]))
    book.close()
    print("Verified",len(index),"files, 520 leg histories, 260 pairs, 18 refinements, 7 sheets, 732 NLTHA rows")


if __name__=="__main__":
    _verify()
