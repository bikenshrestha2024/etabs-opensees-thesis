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


def test_confinement_checks_both_ash_limits():
    from components.nbc105.anchored_detail import links
    assert links(260,480*1000,400*920,75)==pytest.approx(.18*(480/368-1)*75*260*45/500)
    assert links(250,1250**2,1170**2,100)==pytest.approx(.05*100*250*45/500)
    with pytest.raises(ValueError):
        links(301,1250**2,1170**2,100)
    with pytest.raises(ValueError):
        links(250,1250**2,1170**2,101)


def test_coupling_includes_axial_and_projected_depth():
    from components.nbc105 import anchored_detail as d
    import math
    v = dict(span_m=2,depth_m=1.5,thickness_m=.6,opening_m=(8,10),beam="A",
             design_shear_kN=3446,N_kN=2578)
    old = dict(count=16,db_mm=25)
    r = d.diagonal("M2",v,old)
    angle = math.radians(r["angle_deg"])
    assert 2*r["cage_width_mm"]+40+80<=600
    assert 2000*math.tan(angle)+r["cage_depth_mm"]/math.cos(angle)+80<=1500
    assert r["h_mm"]<=300 and r["Ash_required"]<=r["Ash_provided"]
    assert r["required_mm2"]==pytest.approx((3446/math.sin(angle)+2578/math.cos(angle))*1000/870)
    assert r["use"]<=1 and r["anchorage_mm"]==54*r["db_mm"]
    assert r["hoops_per_group"]==2
    assert d.diagonal("M2",dict(v,N_kN=50000),old)["use"]>1
    with pytest.raises(ValueError):
        d.diagonal("M2",dict(v,span_m=1.5),old)


def test_the_detail_keeps_the_bar_group_of_the_design():
    """A design that already counts the axial force and the fit gives the same bars to the detail schedule."""
    from components.nbc105 import anchored_detail as d, rc_section_design as rc
    v = dict(span_m=2,depth_m=1.5,thickness_m=.6,opening_m=(8,10),beam="A",design_shear_kN=3446,N_kN=2578)
    own = rc.coupling_beam_bars(3446,2578,thickness=600,depth=1500,span=2000,fck=45,fy=500,wall_face=92)
    v.update(diagonal_bars=[own["count"],own["db"]],diagonal_columns=own["across"])
    r = d.diagonal("M2",v,dict(count=own["count"],db_mm=own["db"]))
    assert (r["count"],r["db_mm"],r["across"],r["deep"])==(own["count"],own["db"],own["across"],own["deep"])
    assert r["angle_deg"]==pytest.approx(own["angle_deg"]) and r["use"]<=1
    # Other bars, for example after a change of diameter, are chosen again.
    assert d.diagonal("M2",v,dict(count=16,db_mm=25))["count"]%2==0


def test_continuous_cages_require_connected_stack():
    from components.nbc105 import anchored_detail as d
    data = {"frames":[dict(nodes=[1,2],length=3.8)]}
    col = dict(size_mm=1100,storey=24,segment=0,column="20")
    with pytest.raises(ValueError,match="disconnected"):
        list(d.column_chain("M0",data,dict(columns=[col]),[]))


def test_missing_anchorage_cannot_report_zero():
    from components.nbc105 import anchored_detail as d
    with pytest.raises(ValueError,match="Incomplete"):
        d.counts(lambda key: [])


def test_split_trim_and_mat_allowances():
    from components.nbc105 import anchored_detail as d
    from collections import defaultdict
    tables = defaultdict(list)
    for span,pitch in (("X6-8",100),("X10-14",150)):
        tables["DetailWalls"].append(dict(layout="M0",pier="X6_Z0-2.3_"+span,storey=1,
                                           db=32,web_db=25,web_mean_mm=pitch))
    tables["DetailDiagonals"].append(dict(layout="M0",beam="X6_Z2.3_gap8-10"))
    d.starter_and_trim(tables)
    row, = tables["OpeningTrim"]
    assert row["D25_per_jamb"]==20 and row["D25_per_header_sill"]==16
    assert row["horizontal_Ld_each_mm"]==900
    assert len(tables["DetailStarters"])==4
    assert tables["DetailStarters"][0]["minimum_depth_mm"]==36*32+179


def test_progress_binds_design_to_its_case(tmp_path,monkeypatch):
    from tools import brace_progress as live
    for key in (live.MODEL,live.CONFIG):
        (tmp_path/key).write_text(key)
    monkeypatch.setattr(live,"latest_run",lambda path:tmp_path)
    record=dict(model_sha256="wrong",config_sha256=live.current(tmp_path/live.CONFIG),
                status="FINISHED",jobs=[dict(status="DONE",key="DESIGN",output=str(tmp_path))])
    path=tmp_path/live.STATUS
    path.write_text(json.dumps(record))
    assert live.progress(tmp_path)[0]=="Stale run"
    record["model_sha256"]=live.current(tmp_path/live.MODEL)
    path.write_text(json.dumps(record))
    (tmp_path/"Reinforcement_Design.json").write_text(json.dumps(dict(model_sha256="old")))
    with pytest.raises(ValueError,match="Stale design"):
        live.progress(tmp_path)
