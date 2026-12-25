"""Common480 replay regression tests. No engineering result is inferred from these fixtures."""
from types import SimpleNamespace
import csv
import json

import numpy as np
import pytest

from components.model import anchored480 as source
from components.nbc105 import anchored_review as check
from components.ui import opensees_studio_run_all as ui


def schedule(name):
    rows = source.table("SourceAnchorage", name)
    nodes = {}
    for i,row in enumerate(rows):
        row["node"] = i
        nodes[i] = float(row["x_m"]),float(row["y_m"]),3.8*int(row["storey"])
    return rows,nodes


@pytest.mark.parametrize("name", [f"M{i}" for i in range(7)])
def test_stub_resultants(name):
    ends,nodes = schedule(name)
    data = source.stub_loads(ends,nodes)
    assert len(data)==550
    assert sum(row[2][2] for row in data)==pytest.approx(-1817.4)
    for tag,_,v in data:
        row = ends[tag]
        offset = (float(row["width_mm"])+float(row["common_extension_mm"]))/2000
        arm = np.array([float(row["dx"]),float(row["dy"]),0.])*offset
        np.testing.assert_allclose(np.cross(arm,v[:3]),v[3:],atol=1e-10)


@pytest.mark.parametrize("field,value", [("Mx_kNm","-999"),("common_extension_mm","0"),
                                         ("projection_ok","False"),("storey","99")])
def test_stale_geometry(field,value):
    ends,nodes = schedule("M0")
    ends[0][field] = value
    with pytest.raises(ValueError):
        source.stub_loads(ends,nodes)


def test_double_load():
    ends,nodes = schedule("M3")
    with pytest.raises(ValueError, match="Duplicated"):
        source.stub_loads(ends+[ends[0]],nodes)


def test_trials_cover_the_two_m5_columns():
    trials = source.table("TransferTrial","M5")
    assert {r["column"] for r in trials if "D20" in r["proposed"]} >= {"90","110"}
    for r in trials:
        if r["column"] not in ("90","110"):
            continue
        rc = check.rc
        col = dict(column=r["column"],storey=12,size_mm=1250,fck_MPa=45,bars=60,bar_mm=36,
                   bars_per_side=16,bundle=1,steel_ratio=60*rc.bar_area(36)/1250**2)
        # The stored cage may use paired lanes. Match that source definition.
        if "in pairs" in r["source"]:
            col.update(bundle=2,bars_per_side=8,corner_bars=1)
        cage,curve,label = check.profile(col,r)
        assert cage.count==64 and cage.area/1250**2 < .04
        assert label==r["proposed"] and np.isfinite(curve).all()
        with pytest.raises(ValueError):
            check.profile(col,dict(r,xy_radius_mm="0 0 10"))


def test_family_split():
    a = SimpleNamespace(names=["ULS_GRAVITY","ESM_ULS_a","MRSM_ULS_a","ESM_SLS_a","MRSM_SLS_a"])
    peaks = check.peaks(a,[0,1,2,3,4,2],np.array([.2,.8,.4,.25,.1,1.000001]),frame=False)
    assert peaks["MRSM_ULS"]>1 and peaks["ESM_ULS"]==.8 and peaks["Frame25"]==""
    with pytest.raises(ValueError):
        check.peaks(a,[0,1,2,3],np.ones(4),frame=False)


def test_studio_snapshot_requires_same_source_bars(tmp_path):
    dest = tmp_path/"REPORTS"/"Anchored480"/"stamp"
    dest.mkdir(parents=True)
    page = tmp_path/"Review.html"
    sources = tmp_path/"Sources.csv"
    report = dest/"Anchored480.html"
    sources.write_text("run")
    report.write_text("report")
    sha = check.q.sha256_file
    with (dest/"Sections.csv").open("w",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("layout","frozen_design"))
        for i in range(7):
            case = tmp_path/f"M{i}"
            case.mkdir()
            steel = case/"SourceBars480.json"
            steel.write_text(str(i))
            writer.writerow((case.name,sha(steel)))
    (dest/"Snapshot.json").write_text(json.dumps(dict(sources=sha(sources),report=sha(report),
                                                    sections=sha(dest/"Sections.csv"))))
    assert ui.anchored480_report(tmp_path,page)==report
    (case/"SourceBars480.json").write_text("changed")
    assert ui.anchored480_report(tmp_path,page) is None


def test_live_dimensions_group_segments_and_omit_hosts(tmp_path,monkeypatch):
    from components.ui import element_sizes as s
    import json
    cfg = tmp_path/"CONFIG"
    cfg.write_text(json.dumps(dict(core_trial=dict(beam_shell_objects=["w"]))))
    nodes = {"0":[0,0,2.3],"1":[2,0,3.8],"2":[2,0,2.3],"3":[0,0,3.8]}
    shell = dict(object="w",category="SHEAR WALL",nodes=[0,1,2,3],
                 properties=dict(thickness=.6,material="M45"))
    frame = dict(object="b",category="BEAM",physical_width_m=.48,physical_depth_m=1.,
                 nodes=[1,3],properties=dict(section="Beam"))
    data = dict(nodes=nodes,diaphragms=[dict(master_xyz=[0,0,3.8])],
                shells=[shell,dict(shell,object="p")],
                frames=[frame,frame,dict(frame,category="BRACE",object="7")])
    case = SimpleNamespace(payload=data,config_path=cfg,root=tmp_path,model_sha256="m",config_sha256="c")
    hosts = tmp_path/"proposed"
    hosts.write_text(json.dumps(dict(proposed=[dict(storey=1,source_frame="7",axis="X",bay="A",
        parameters=dict(Cd=5200,alpha=.4,K=10.))])))
    monkeypatch.setattr(s.damper_hosts,"trial_hosts",lambda *args:["7"])
    monkeypatch.setattr(s.damper_hosts,"review_path",lambda *args:hosts)
    rows = s.inventory(case)
    first,second = s.lines(rows)
    assert "480 × 1000" in first and "Coupling 600 × 1500" in first and "Wall 600" in first
    assert "Brace none" in second and "Cd 5200" in second
    assert [v[-1] for v in rows if v[1]=="Beam"]==[2]
    assert next(s.storeys(case,rows))["Beam"]=="1 @ 480 × 1000"
    assert "Filter by member" in s.page(case,rows)
    hosts.write_text('{"proposed":[]}')
    with pytest.raises(ValueError):
        s.inventory(case)


def test_beam_trial_keeps_load_envelope():
    row = dict(zone="START",top=[6,25.,1],bottom=[6,25.,1])
    demand = np.array([[0.,1410.,0.]])
    pick = check.beam_trial(row,demand,1100,325,0.)
    assert pick["trial_use"]<=1 and pick["required_mm"]<=325
    assert check.beam_trial(row,demand,1100,5,0.)["status"]=="Open"
