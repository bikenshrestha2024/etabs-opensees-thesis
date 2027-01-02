"""Assessment and evidence boundaries. [REF docs/source/tests/test_assessment46.py.md]"""
from collections import Counter
import pytest

from components.ui import acceptance46, assessment46


@pytest.fixture(scope="module")
def tables():
    return acceptance46.tables()


def test_one_project_row_per_action(tables):
    evidence = tables["Member assessment"]
    actual = {(r["Run"], r["Evidence"].split(" / ")[-1]): r["D/C"]
              for r in evidence if r["D/C"] is not None}
    assert actual == {(r["Run"], r["Key"]): r["D/C"] for r in tables["Action checks"]}
    assert sum(r["D/C"] is not None for r in evidence) == len(actual) == 990
    assert len({(r["Run"], r["Member"], r["Consideration"]) for r in evidence}) == len(evidence)
    assert all(r["D/C"] is None or r["Ratio"] is None for r in evidence)
    assert [r["Member"] for r in tables["Assessment overview"]] == list(assessment46.ACTIONS)
    for d in tables["Decision"]:
        window = [r for r in evidence if r["Run"] == d["Run"]]
        assert {r["Member"] for r in window} == set(assessment46.ACTIONS)
        assert all(r["Schedule"] == d["Schedule"] for r in window)
        if d["Decision"] == "Open":
            assert max(r["D/C"] for r in window if r["D/C"] is not None) == pytest.approx(d["Project D/C"],abs=.00001)


def test_screens_proxies_and_references(tables):
    data = tables["Member assessment"]
    assert Counter(r["Member"] for r in data if r["Status"] == "Proxy only") == {"Beam":41,"Column":41}
    assert sum(r["Status"] == "Mapped" and r["Native D/C"] is not None for r in data) == 41
    assert Counter(r["Member"] for r in data if r["Status"] == "Above reference") == {
        "Beam":3,"Shear wall":40,"Coupling beam":40,"Steel plate":15,"Steel brace":27}
    assert all(r["D/C"] is None and r["Limit"] is None for r in data if r["Status"] in ("Open","Demand only"))
    mm = {(r["Run"],r["Family"]):r for r in tables["Material states"]}
    for row in data:
        if row["Consideration"] == "Plastic rotation":
            assert row["Unit"] == "mrad"
            assert row["Value"] == pytest.approx(1000*mm[row["Run"],row["Member"].upper()]["Recorder rotation (rad)"])
        if row["Consideration"] in ("Residual drift", "Stability", "P–Δ", "Qualification tests", "Cyclic fracture"):
            assert row["Status"] == "Open" and row["Value"] is None
    assert max(r["Value"] for r in data if r["Consideration"] == "Dissipated energy") == pytest.approx(217.870562)


def test_materials_and_direct_envelopes(tables):
    direct = tables["Native strains"]
    windows = tables["Window verification"]
    assert len(direct)==294 and len(windows)==49
    assert sum(x["States"] for x in windows)==121374
    assert all(x["Panel mismatches"]==x["At onset"]==0 for x in windows)
    for region, expected, readings in (
            ("Beam core",.540633,1293600), ("Column core",.179925,176400),
            ("Boundary",.206667,281750), ("Web",.275126,502250),
            ("Beam cover",1.068188,1293600), ("Column cover",.310008,176400)):
        group = [x for x in direct if x["Region"]==region]
        assert len({x["Run"] for x in group})==49
        assert sum(x["Readings"] for x in group)==readings
        assert max(x["Ratio"] for x in group)==pytest.approx(expected,abs=1.e-6)
        assert all(x["Ratio"]==pytest.approx(x["Compression"]/x["Limit"]) for x in group)
    fibres = tables["Frame fibres"]
    assert len({(x["Run"],x["Member"],x["ID"]) for x in fibres})==58800
    assert {(x["Layout"],str(x["ID"])) for x in fibres if x["Cover D/C"]>=1}=={
        ("M1","287"),("M1","641"),("M1","321")}
    for x in windows:
        b,w = [r for r in direct if r["Run"]==x["Run"] and r["Region"] in ("Boundary","Web")]
        assert b["Ratio"]<w["Ratio"]==pytest.approx(w["Project index"],abs=6.e-6)
    assert all(x["Rotation low (mrad)"]<=x["Rotation high (mrad)"] for x in fibres)


def test_reject_native_data_change(tmp_path):
    from components.ui import strain46
    bad = tmp_path/"changed.gz"
    bad.write_bytes(b"changed")
    with pytest.raises(ValueError,match="recorder evidence changed"):
        strain46._read(bad,{},acceptance46._hash)
    with pytest.raises(ValueError,match="identity changed"):
        strain46._read(acceptance46.STORE/"Native54.json.gz",
                       {"Response":[],"Checks":[],"Dampers":[]},acceptance46._hash)


def test_mixed_panel_assignment_and_invalid_envelope():
    from importlib import import_module
    n = import_module("docs.validation.20270102_FORM46.native54")
    design = {"wall_panels_by_shell":{"9":[31,42]}, "wall_edge_panels_by_shell":{"9":[42,42]}}
    mapping = {"unlisted_policy":"UNCONFINED_WEB","mapped_panels":{"9":{"regions":["BOUNDARY","WEB","BOUNDARY"]}}}
    assert n.panel_tags("9",3,design,mapping)==[42,31,42]
    mapping["mapped_panels"].clear()
    with pytest.raises(ValueError,match="edge conflict"):
        n.panel_tags("9",3,design,mapping)
    with pytest.raises(ValueError,match="extrema"):
        n.envelope(b"-5 2\n3 6\n3 6\n",1,2)


def test_extension_transfers_and_open_connections(tables):
    assert len(tables["New pier checks"])==1800 and len(tables["New coupling checks"])==800
    assert not {x["Run"] for x in tables["New pier checks"]} & {x["Run"] for x in tables["Wall and plate"]}
    for tab,key,over in (("New pier checks","RC ratio",13),("New pier checks","Plate ratio",0),
                         ("New coupling checks","Ratio",69)):
        expected = ["M4"]*over
        if key=="RC ratio":
            expected += ["M3", "M5"] + ["M0"]*9
        if key=="Ratio":
            expected += ["M0"]*62
        assert sorted(r["Layout"] for r in tables[tab] if r[key]>1)==sorted(expected)
    assert len(tables["Brace excursion"])==2000 and len(tables["FVD verification"])==520
    assert len(tables["Joint layer fit"])==58 and len({x["Beam"]for x in tables["Joint layer fit"]})==28
    assert all(x["Acceptance"]=="Open" for x in tables["Connection studies"])
    assert max(x["Force D/C"] for x in tables["FVD verification"])==pytest.approx(.87665,abs=1e-5)


def test_additions_stay_distinct(tables):
    pending = {r["Run"]: r for r in tables["Decision"] if r["Decision"] == "Awaiting saved review"}
    later = tables.get("Later screens", [])
    assert set(pending) == {r["Run"] for r in later}
    assert not set(pending).intersection(r["Run"] for r in tables["Action checks"])
    for run, d in pending.items():
        items = [r for r in later if r["Run"] == run]
        assert len(items)==len({r["Key"] for r in items})
        assert max(r["D/C"] for r in items)==d["Project D/C"]
        assert all(r["Status"]=="Awaiting review" for r in items)
    assert all(r["Peak run"] not in pending for r in tables["Assessment overview"])


def test_hardware_and_gaps(tables):
    data = tables["Member assessment"]
    assert {r["Layout"] for r in data if r["Member"]=="FVD" and r["Status"]=="Absent"} == {"M0","M1","M3","M5"}
    assert {r["Layout"] for r in data if r["Member"]=="Steel brace" and r["Status"]=="Absent"} == {"M0","M2"}
    for key in ("FVD demands", "Brace demands", "Wall and plate", "Coupling actions", "Action checks"):
        with pytest.raises(ValueError):
            assessment46.rows({**tables,key:tables[key]+tables[key][:1]})
    missing = assessment46.rows({**tables,"Action checks":tables["Action checks"][1:]})
    assert sum(r["Status"]=="Missing" for r in missing)==1
    pending = dict(tables["Decision"][0], Run="new part", Decision="Awaiting saved review", Schedule="Pending")
    rows = assessment46.rows({**tables, "Decision":[pending]})
    assert len(rows)==8 and all(r["Status"]=="Awaiting review" and r["Value"] is None for r in rows)


def test_rounded_or_invalid_ratio(tables):
    a = tables["Action checks"]
    revised = {**tables, "Action checks":[dict(a[0], **{"D/C":1., "Division":1.000001}),*a[1:]]}
    assert any(r["Status"]=="Inspect" for r in assessment46.rows(revised))
    revised["Action checks"][0]["D/C"]=float("nan")
    with pytest.raises(ValueError, match="Invalid project comparison"):
        assessment46.rows(revised)


def test_cover_and_routing_study(tables):
    from components.ui import review55
    from importlib import import_module
    routes = import_module("docs.validation.20270102_FORM46.route55").build()
    assert all(tables[k] == rows for k,rows in routes.items())                  # the bars of 31 December 2026, whatever the later tables hold
    cover = tables["Cover response"]
    assert {r["Beam"] for r in cover}=={"287","321","641"}
    assert all(r["Core D/C"]<1<r["Cover D/C"] and r["Cover (MPa)"]==36 for r in cover)
    assert cover[0]["Cover strain"]==pytest.approx(.006409127)
    assert cover[0]["Core D/C"]==pytest.approx(.43913992)
    assert sum(r["Conflict"]=="yes" for r in tables["Beam routing"])==58
    assert min(r["Retained"] for r in tables["Routing strength"])==pytest.approx(.957393576)
    with pytest.raises(ValueError,match="window identity"):
        review55.tables(acceptance46.STORE,{**tables,"Window verification":tables["Window verification"][1:]})


def test_signed_shear_and_interaction(tables):
    from components.ui import review55
    w = tables["Net RC shear"]
    assert sum(r["Plate points"] for r in w)==627200
    assert max(r["Expected D/C"] for r in w)==pytest.approx(.759047)
    assert sum(r["Peak vs mean D/C"]>1 for r in w)==262
    assert not any(r["Plate ratio"]>1 and r["RC ratio"]>1 for r in w)
    transfer = tables["Shear transfer"]
    assert len(transfer)==1025 and max(r["Bound 1.1Fy"] for r in transfer)==pytest.approx(.945062)
    assert sum(r["Bound Fy"]>1 for r in transfer)==3
    p = tables["Plate interaction"]
    assert len(p)==23 and min(r["No shear D/C"] for r in p)>1
    assert max(r["Plate ratio"] for r in p)==pytest.approx(1.2164362)
    assert all(abs(r["Total V (kN)"]-r["Plate V (kN)"]-r["RC V (kN)"]-r["Link V (kN)"])<1e-5 for r in p)
    assert sum(r["Unbraced ratio"]>1 for r in tables["Plate restraint"])==4
    rows=tables["New pier checks"]
    with pytest.raises(ValueError,match="member coverage"):
        review55.tables(acceptance46.STORE,{**tables,"New pier checks":rows[1:]+rows[-1:]})


def test_anchorage_sensitivities(tables):
    d = tables["Diagonal equilibrium"]
    assert [sum(r[k]>1 for r in d) for k in ("With M D/C","Pair D/C","Increment D/C","Ideal D/C",
                                             "Hypothetical chord D/C","Reduced chord D/C")]==[3105,3099,2999,13,32,52]
    assert max(r["Hypothetical chord D/C"] for r in d if r["Bars"]=="latest")==pytest.approx(.96499186)
    assert sum(r["Projection"]=="Outside" for r in tables["Cage fit"])==90
    assert all("no credit" in r["Chord assumption"] for r in d)


def test_cycles_and_motion_bounds(tables):
    braces = tables["Brace cycles"]
    assert max(r["Range"] for r in braces)==pytest.approx(.047103927)
    assert all(r["Total variation"]>=r["Range"]-1e-9 for r in braces)
    devices = tables["Taylor 20870"]
    assert len(devices)==520 and max(r["Motion error (mm)"] for r in devices)<.00064
    assert all(r["Reconstructed (mm)"]<=r["Dashpot bound (mm)"] for r in devices)
    assert max(r["Bound D/C"] for r in devices)==pytest.approx(.4177046)
    levels = tables["Window stability"]
    assert len({(r["Run"],r["Storey"],r["Axis"]) for r in levels})==2450
    assert max(r["At peak V index"] for r in levels)==pytest.approx(.035634,abs=1e-6)
    assert all(r["At peak V index"]<=r["Separate peak index"] for r in levels)


def test_system_review_and_nbc_sensitivity(tables):
    from collections import Counter
    rows = [r for r in tables["Building review"] if r["Schedule"]!="Pending"]
    assert len(rows)==49 and sum(r["Checks"] for r in rows)==1186
    assert all(r["Design"]=="Open" and r["Project D/C"]<=1 for r in rows)
    assert sum(r["Windows"] for r in tables["Transfer by schedule"])==49
    damped = [r for r in rows if r["Layout"] in ("M2","M4","M6") and r["Bars"]=="latest"]
    assert len(damped)==12 and all(r["FVD force D/C"] for r in damped)
    for k,peak in (("Project D/C",.82374),("Net RC D/C",1.605591),("Plate N–M–V D/C",1.138676),("Transfer D/C",1.245201)):
        assert max(r[k] for r in damped)==pytest.approx(peak,abs=1e-6)
    transfer = tables["Shear transfer"]
    assert max(r["Tight t at 1.1Fy"] for r in transfer)==pytest.approx(.9397953)
    assert sum(r["Tight t at Fy"]>1 for r in transfer)==2
    assert sum(r["Origin index at 1.1Fy"]>1 for r in tables["Plate interaction"])==1
    diag = tables["Diagonal equilibrium"]
    assert all(r["Lower ΔV kN"]<=r["Upper ΔV kN"]+1e-6 for r in diag)
    assert Counter(r["Trigger screen"] for r in diag)=={"Above":4765,"Below":101,"Uncertain":34}
    assert all(r["Gross trigger kN"]==pytest.approx(804.984472) for r in diag)


def test_signed_section_paths_and_stiffness(tables):
    rows = tables["Wall envelopes"]
    # The queue adds finished runs to these tables, so 49 intervals are the least. M5 Northridge XY stays the same run.
    assert len(rows)>=49 and sum((r["Samples"] or 0)*(r["Pier cuts"] or 0) for r in rows)>=5455875
    high, = [r for r in rows if r["Layout"]=="M5" and r["Interval"].startswith("Northridge XY")]
    for key,value,count in (("Expected D/C",.98215191,0), ("Model Fy D/C",1.05747626,5),
                            ("Reduced Fy D/C",1.14537424,17)):
        assert high[key]==pytest.approx(value) and sum((r[key] or 0)>1 for r in rows)>=count
    signed = tables["Signed transfer"]
    assert len(signed)>=49 and sum((r["Tension path D/C"] or 0)>1 for r in signed)>=42
    assert all(abs(r["Replay ratio"]-r["Tension path D/C"])<=r["Tolerance"] for r in signed)
    m4, = [r for r in tables["Building review"] if r["Layout"]=="M4" and r["Interval"]=="Hector Mine YX part 2"]
    assert m4["Schedule"]=="Latest · line bars" and m4["Checks"]==26
    assert [m4[k] for k in ("Net RC D/C","Plate N–M–V D/C","Transfer D/C","Whole wall D/C",
                            "Tension path D/C","Beam cover D/C","FVD force D/C")]==pytest.approx(
                             [.71119,.40722,.86220,.56740,.83636,.27960,.53933], abs=5.1e-6)


def test_unmatched_and_duplicate_section_rows():
    from components.ui import section58, size_results
    data = size_results.read(size_results.FOLDER)
    first = data["Sections"][0]
    assert not section58.verified(dict(data,Sections=[first]))
    for broken in (dict(first,time_s="nan"),dict(first,part="unknown"),dict(first,place="")):
        with pytest.raises(ValueError):
            section58.verified(dict(data,Sections=[broken]))
    with pytest.raises(ValueError,match="duplicate"):
        section58.verified(dict(data,Sections=[first,first]))
