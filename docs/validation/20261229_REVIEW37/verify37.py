"""Check archived Review 37 evidence without importing a solver. Run from repository root."""
import collections
import csv
import gzip
import hashlib
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Do not disable assertions")

here = Path(__file__).resolve().parent
root = here.parents[2]
pub = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def data(name):
    return read(pub / (name + ".csv"))


def compressed(name):
    with gzip.open(here / (name + ".csv.gz"), "rt", encoding="utf-8-sig", newline="") as s:
        yield from csv.DictReader(s)


def near(a, b, eps=1e-7):
    assert math.isclose(float(a),float(b),rel_tol=eps,abs_tol=eps), (a,b)


def coverage():
    windows=data("Windows")
    ids={r["run"]:r["model_sha256"] for r in windows}
    assert len(ids)==len(windows)==40
    assert len(set(ids.values()))==7
    assert len({r["archive_sha256"] for r in windows})==40
    checks=data("ReviewChecks")
    assert len(checks)==1821
    old=read(pub.parent / "REVIEW_36/ReviewChecks.csv")
    assert len(old)==1789 and not (collections.Counter(tuple(r.items()) for r in old)-
                                    collections.Counter(tuple(r.items()) for r in checks))
    source=[r for r in checks if r["method"]=="NLTHA"]
    assert all(ids[r["run"]]==r["model_sha256"] for r in source)
    assert collections.Counter(r["status"]for r in source)=={
        "OVER":1,"WITHIN":884,"REVIEW":363,"NO DATA":47,"N/A":35}
    assert len([r for r in source if r["role"]=="Screen" and r["status"]=="WITHIN"])==768
    assert len(data("Sizing"))==2687 and len(data("IFC"))==28
    assert all(r["status"]=="HELD"for r in data("MatchedJobs")) and len(data("MatchedJobs"))==14
    assert len(data("Queue"))==7 and all(r["decision"]=="HOLD"for r in data("Queue"))
    assert len(read(pub.parent/"U55_AUDIT/LoadCases.csv"))==343
    assert sum(int(r["steps"]) for r in data("Response"))==98084
    assert len(read(pub.parent/"REVIEW_36/Nodes.csv"))==54
    keys=set()
    for r in compressed("CompositeCuts"):
        k=(r["run"], r["pier"],float(r["z_m"]))
        assert k not in keys and k[0] in ids
        keys.add(k)
        if r["rc_kN"] and r["link_kN"]:
            assert abs(float(r["total_kN"])-sum(float(r[c+"_kN"])for c in ("plate","link","rc")))<.02
    assert len(keys)==15000
    return next(r for r in source if r["status"]=="OVER")


def sharing(over):
    seen=set()
    peak=None
    for r in compressed("Sharing/Cuts"):
        key=(r["run"],r["cut"])
        assert key not in seen
        seen.add(key)
        if key==(over["run"],"Y12_Z4-8_X6-12@4"):
            peak=r
    assert len(seen)==15000 and peak["sample_at_peak"]=="False" and peak["zero_link"]=="True"
    near(peak["record_s"],47.4575)
    v,p=map(float,(peak["total_kN"],peak["plate_high_kN"]))
    near(over["ratio"],1.3*v/(.54*36*345*6))
    near(p/v,.5200869)
    c=.8*6*545*.62*math.sqrt(45)
    near((v-p)/c,1.436124,1e-6)
    for r in data("Sharing_M5"):
        if r["t"]!="55":continue
        near(r["RC_limit_kN"],c)
        near(r["required_share"],1-c/v)
        near(r["minimum_increase_kN"],v-p-c)
        near(r["rc_lower_bound_kN"],v-p)
    summary=next(r for r in data("Sharing_Summary")if r["group"]=="ALL" and r["case"]=="u55")
    assert [int(summary[k])for k in ("rc_direct_or_sample","rc_direct_or_sample_over","rc_peak_floor_over",
        "nm_missing","upper_split_unresolved")]==[9300,1461,700,2250,90]
    adj=data("Adjacent")
    assert len(adj)==6
    for r in adj:
        s=.9*float(r["fy_MPa"])*6*float(r["plate_mm"])
        n,m,vp=map(float,(r["N_kN"],r["M_kNm"],r["V_kN"]))
        for force,k in ((0,"minimum_score_at_zero_shear"),(vp,"score_at_sample")):
            red=math.sqrt(s*s-3*force*force)
            near(r[k],max(abs(force)/(.6*s),(n/red)**2+4*abs(m)/(6*red)))
        assert (float(r["minimum_score_at_zero_shear"])>1)==(r["plate_mm"]=="36")
    records=data("ElasticRatio")
    assert len(records)==504 and len({r["shell_sha256"]for r in data("ElasticInputs")})==84
    counts=collections.Counter()
    for r in records:
        t=float(r["plate_mm"])/1000
        factor=.5 if r["state"]=="ULS" else .7
        ratio=(200000*t/1.3)/(33541.02*(.6-t)*factor/1.2)
        for name in ("elastic_ratio","ratio_min","ratio_max"):near(r[name],ratio)
        near(r["elastic_fraction"],ratio/(1+ratio))
        assert float(r["scaled_error"])<1e-6
        if r["group"]=="All piers of thickness":
            counts[r["layout"],r["state"],r["case"]]+=int(r["pairs"])
        else:
            assert r["pairs"]=="16" and r["plate_mm"]=="55"
    assert len(counts)==84 and set(counts.values())=={3400}
    for r in data("M5Compatibility"):
        near(r["required_fraction"],1-c/v)
        assert float(r["required_fraction"])>float(r["elastic_fraction"])


def beams():
    groups=data("ReceiverOptions")
    assert len({(r["beam"],r["layout"]) for r in groups})==len(groups)==280
    assert all(r["decision"]=="HOLD" and float(r["peak_section"])<=1 and
               4*float(r["depth_mm"])+float(r["clear_less_4D_mm"])==float(r["assumed_clear_mm"])for r in groups)
    assert len(data("ReceiverMethods"))==70
    zones=data("Beam_RobustChecks")
    assert len(zones)==len({(r["layout"],r["beam"],r["zone"])for r in zones})==84
    for r in zones:
        assert r["release"]=="HELD" and (int(r["top"]),int(r["bottom"]))=={
            "Wall":(9,9),"Middle":(7,13),"Opposite":(7,7)}[r["role"]]
        assert float(r["depth_use"])<=1
        assert max(float(r[k] or 0)for k in ("flexure_no_side","mechanism_no_side","stress","links","pitch","seat_maximum"))<=1
    near(max(float(r["maximum_no_side"])for r in zones),.994648270347)
    assert min(float(r["SCWB"])for r in data("Beam_RobustJoints"))>=1.2
    bars=data("RobustFit_Bars")
    assert len({r["bar_id"]for r in bars})==len(bars)==280
    import itertools
    for key in {r["beam"] for r in bars}:
        sets=[]
        for zone in {r["zone"]for r in bars}:
            points=[(float(r["u_mm"]),float(r["depth_from_top_mm"]),int(r["dia"]))for r in bars if r["beam"]==key and r["zone"]==zone]
            assert min(math.hypot(x-a,y-b)-(d+t)/2 for (x,y,d),(a,b,t)in itertools.combinations(points,2))>=44.666
            sets.append(set(points))
        assert len(set.intersection(*sets))==20
    assert len(data("Routing_Routes"))==72 and sum(int(r["bottom_lift_mm"])>0 for r in data("Routing_Routes"))==8
    assert sum(float(r["top_flush_gap_mm"])<25 for r in data("Routing_Pairs"))==16
    shifted=list(compressed("Shifted/Zones"))
    assert len(shifted)==756 and sum(int(r["lift_mm"])>0 for r in shifted)==56
    near(max(float(r["max_use"])for r in shifted),.960820,1e-6)
    for r in shifted:
        tau=float(r["tau_MPa"])/4
        near(max([tau]+[float(r[k]) for k in ("moment_use","mechanism","links","outer","pitch_use")]),r["max_use"])
    assert all(float(r["all_SCWB"])>=1.2 for r in data("Shifted_Summary"))


def office():
    with zipfile.ZipFile(pub/"Depth650_Review_37.docx")as z:
        assert z.testzip() is None
        assert len(ET.fromstring(z.read("word/document.xml")).findall(".//{*}tbl"))==7
    with zipfile.ZipFile(pub/"Depth650_Review_37.xlsx")as z:
        assert z.testzip() is None
        sheets=ET.fromstring(z.read("xl/workbook.xml")).findall(".//{*}sheet")
        assert len(sheets)==17 and sheets[1].get("name")=="M5 peak"
        for i in range(1,18):
            ws=ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
            assert ws.find(".//{*}c[@t='e']") is None
            if i==2:
                assert len(ws.findall(".//{*}f"))==15
                for cell,value in (("L6",1.051820637),("L7",.68846442),("J7",.6658274714),("K7",1.436124)):
                    v=ws.find(f".//{{*}}c[@r='{cell}']")
                    assert v.find("{*}f") is not None
                    near(v.findtext("{*}v"),value,1e-6)


if __name__=="__main__":
    sharing(coverage())
    beams()
    office()
    manifest=read(here/"Evidence.csv")
    for row in manifest:
        path=root/row["path"]
        assert path.stat().st_size==int(row["bytes"])
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row["sha256"], path
    print("Verified 40 windows, 15000 cuts, 285600 shell pairs, 280 beam assignments, 17 sheets,",len(manifest),"digests")
