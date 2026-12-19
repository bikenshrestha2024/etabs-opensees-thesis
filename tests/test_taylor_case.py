"""Synthetic geometry and runtime checks. [REF docs/source/components/nonlinear_time_history/taylor_case.py.md]"""
from pathlib import Path
import json
import pytest
from components.nonlinear_time_history import taylor_case as tc
from components.sections import fvd_placement as layout


@pytest.mark.parametrize("variant,regular", [("M2", False), ("M4", False), ("M6", False), ("M6", True)])
def test_outrigger_only_taylor_layout_and_studio(tmp_path, monkeypatch, variant, regular):
    from types import SimpleNamespace
    from components.ui.opensees_studio_fvd import (
        _bound_locations, link_taylor_fvd_review, studio_fvd_locations, studio_fvd_scenario,
    )

    parent = tmp_path / "source"
    parent.mkdir()
    book, design, model = fixture(parent, monkeypatch)
    bays = "4-GH 3-GH 3-AB 4-AB F-23 D-23 C-23 F-45 D-45 C-45".split()
    for i, row in enumerate(design["placement"]):
        row.update(bay=bays[(i % 20)//2], pair="AB"[i % 2])
    topo = json.loads((parent / tc.CONNECT).read_bytes())
    for item in parent.glob("*.json"):
        (tmp_path / item.name).write_bytes(item.read_bytes())
    cfg = dict(variant=variant, storeys=[13], damped=True, cap=variant == "M6", belt=variant != "M2",
               belt_storeys=[13] if variant != "M2" else [], source_export=str(parent),
               source_sha256={p.name: layout.sha256_file(p) for p in parent.glob("*.json")})
    if not cfg["cap"]:
        topo["elements"] = topo["elements"][::2]
        model["frames"] = model["frames"][::2]
    roles = {}
    for i, (item, frame) in enumerate(list(zip(topo["elements"], model["frames"], strict=True))):
        frame["hinged_brace"] = True
        cap = item["storey_number"] == 25
        x_bay = (i // 2 if cfg["cap"] else i) < 8
        roles[frame["object"]] = "CT" if cap else "BT" if x_bay and cfg["belt"] else "CO"
        if not x_bay:
            continue
        if cfg["belt"]:
            # Keep the original exterior braces. The solver must leave their tags as steel.
            frame, item = dict(frame), dict(item)
            model["frames"].append(frame)
            topo["elements"].append(item)
        frame["object"] = item["etabs_object"] = f"new{i}"
        item["opensees_element_tag"] += 900
        roles[frame["object"]] = "CT" if cap else "CO"
        nodes = []
        for n in frame["nodes"]:
            xyz = list(model["nodes"][str(n)])
            xyz[0] += -6 if xyz[0] >= 24 else 6
            tag = n+2000 if cfg["belt"] else n
            model["nodes"][str(tag)] = xyz
            if cfg["belt"]:
                topo["node_map"].append(dict(opensees_node_tag=tag, coordinates_m=xyz))
            else:
                topo["node_map"][n-2]["coordinates_m"] = xyz
            nodes.append(tag)
        frame["nodes"] = item["node_tags"] = nodes
    (tmp_path / tc.CONNECT).write_text(json.dumps(topo))
    config = dict(outrigger_layout=cfg, display_member_roles=roles)
    if regular:
        config["regular_grid_m"] = [.5, 1., .8]
        # Subdividing beams can shift all frame tags. Keep the original
        # workbook binding and resolve the child frame tags independently.
        model["frames"].reverse()
        topo["elements"].reverse()
        (tmp_path / tc.CONNECT).write_text(json.dumps(topo))
    (tmp_path / tc.CONFIG).write_text(json.dumps(config))
    model["config_sha256"] = layout.sha256_file(tmp_path / tc.CONFIG)
    model_path = tmp_path / tc.ASSEMBLED_MODEL_DATA
    model_path.write_text(json.dumps(model))
    case = SimpleNamespace(root=tmp_path, model_path=model_path, payload=model,
                           model_sha256=layout.sha256_file(model_path),
                           config_sha256=model["config_sha256"], source_edb_sha256="a"*64)
    plan = tc._resolve(tmp_path, book, "nominal", layout_trial=True)
    assert plan["model_sha256"] == case.model_sha256
    assert plan["connectivity_sha256"] == layout.sha256_file(tmp_path / tc.CONNECT)
    expected = {"4-FG", "3-FG", "3-BC", "4-BC"}
    assert len(plan["links"]) == (40 if cfg["cap"] else 20)
    for level in ([13, 25] if cfg["cap"] else [13]):
        group = [r for r in plan["links"] if r["level"] == level]
        assert [r["axis"] for r in group] == ["X"]*8 + ["Y"]*12
        assert {r["bay"] for r in group[:8]} == expected
        assert [r["bay"] for r in group[8:]] == [b for b in bays[4:] for _ in range(2)]
        assert all(roles[r["source_frame"]] == ("CT" if level == 25 else "CO") for r in group)
        assert all(r["workbook_bay"] != r["bay"] for r in group[:8])
    if cfg["cap"]:
        assert [r["plan_chord"] for r in plan["links"][:20]] == [r["plan_chord"] for r in plan["links"][20:]]
    for link in plan["links"]:
        assert link["source_frame"] == model["frames"][link["tag"]-100001]["object"]
        assert link["export_tag"] == topo["elements"][link["tag"]-100001]["opensees_element_tag"]
        assert set(link["plan_chord"]) == layout._grid_ends(link["bay"])
    link_taylor_fvd_review(case, book)
    assert len(studio_fvd_scenario(case)["assignments"]) == len(plan["links"])
    for locations in (studio_fvd_locations(case), _bound_locations(case, design["placement"])):
        assert [(r["solver_tag"], r["bay"]) for r in locations] == [(r["tag"], r["bay"]) for r in plan["links"]]
    if not cfg["cap"]:
        with pytest.raises(ValueError, match="Two-level activation"):
            tc._resolve(tmp_path, book, "nominal")
    if cfg["belt"]:
        from components.ui.opensees_studio_fvd import _preview_path
        saved = studio_fvd_scenario(case)
        saved["taylor_locations"][0]["bay"] = "4-GH"
        _preview_path(case).write_text(json.dumps(saved))
        with pytest.raises(ValueError, match="Stale Taylor placement"):
            studio_fvd_locations(case)
        checked = tc._review_template(plan)
        checked.update(reviewer="fixture", evidence="test", checks=dict.fromkeys(tc.CHECKS, True))
        tc._require_review(plan, checked)
        checked.pop("resolved_positions")
        with pytest.raises(ValueError, match="review"):
            tc._require_review(plan, checked)
    original = (tmp_path / tc.CONFIG).read_bytes()
    for key in ("M0", "M1", "M3", "M5"):
        control = dict(cfg, variant=key, damped=False)
        (tmp_path / tc.CONFIG).write_text(json.dumps(dict(outrigger_layout=control)))
        with pytest.raises(ValueError, match="verified damped"):
            tc._resolve(tmp_path, book, "nominal", layout_trial=True)
    (tmp_path / tc.CONFIG).write_bytes(original)
    topology = (tmp_path / tc.CONNECT).read_bytes()
    topo["node_map"][0]["coordinates_m"][0] += 0.05
    (tmp_path / tc.CONNECT).write_text(json.dumps(topo))
    with pytest.raises(ValueError, match="Source node mismatch"):
        tc._resolve(tmp_path, book, "nominal", layout_trial=True)
    topo = json.loads(topology)
    topo["elements"].pop()
    (tmp_path / tc.CONNECT).write_text(json.dumps(topo))
    with pytest.raises(ValueError, match="Incomplete or extra"):
        tc._resolve(tmp_path, book, "nominal", layout_trial=True)
    if cfg["cap"] and not regular:
        return
    (parent / tc.CONNECT).write_text("{}")
    with pytest.raises(ValueError, match="placement source changed"):
        tc._resolve(tmp_path, book, "nominal", layout_trial=True)


def fixture(tmp_path, monkeypatch):
    from components.nonlinear_time_history.source_model_handoff import REQUIRED_SOURCE_FILES
    for name in REQUIRED_SOURCE_FILES:
        (tmp_path / name).write_text("{}")
    path = tmp_path / "inputs.xlsx"
    path.write_bytes(b"synthetic interface fixture")
    rows = [dict(bay=str(i//2),axis="X" if i<8 else "Y",export_tag=13001+i,cell=f"G{5+i}") for i in range(20)]
    config = tmp_path/"OpenSees_Complete_Model_Config_V118.json"
    config.write_text("{}")
    coords, nodes, items, frames = {}, [], [], []
    chords = [
        ((24, 12), (30, 12)), ((24, 6), (30, 6)), ((-6, 6), (0, 6)), ((-6, 12), (0, 12)),
        ((18, 0), (18, 6)), ((12, 0), (12, 6)), ((6, 0), (6, 6)),
        ((18, 12), (18, 18)), ((12, 12), (12, 18)), ((6, 12), (6, 18)),
    ]
    for i, r in enumerate(rows):
        for storey in (13, 25):
            tag = len(frames) + 1
            ends = [2*tag, 2*tag+1]
            for j, n in enumerate(ends):
                pt = [*chords[i // 2][(j + i) % 2], 3.8 * (storey - 1 + j)]
                nodes.append(dict(opensees_node_tag=n, coordinates_m=pt))
                coords[str(n)] = pt
            items.append(dict(storey_number=storey, category="BRACE", node_tags=ends, etabs_object=str(tag),
                              opensees_element_tag=r["export_tag"] if storey == 13 else 25999-i))
            frames.append(dict(object=str(tag), nodes=ends, category="BRACE",properties={"section":"SHS"}))
    coords.update({str(900+i):[0,0,3.8*i] for i in range(26)})
    model = dict(frames=frames, nodes=coords, shells=[dict(category="SHEAR WALL",nodes=[2,3,913,912])],
                 config_sha256=layout.sha256_file(config),
                 diaphragms=[dict(storey_number=i, master_xyz=[0,0,3.8*i]) for i in (12,13,24,25)])
    (tmp_path/"OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(model))
    (tmp_path/"OpenSees_Element_Connectivity.json").write_text(json.dumps(dict(node_map=nodes,elements=items)))
    placement=[dict(r,level=level,group=group,solver_tag=None)
        for level in [13,25] for r in rows
        for group in [("C" if r["axis"]=="X" else "D") if level==13 else ("E" if r["axis"]=="X" else "F")]]
    for r in placement[20:]:
        r["export_tag"]=None
    groups={key:dict(K=10000.,Cd=1000.+i,alpha=.4,Cd_lower=800.,Cd_upper=1200.,units=2,model=17170,
                     pin_length_mm=6500.,allowance_mm=5.,stroke_limit_mm=125.,force_limit_kN=1957.,status="Review")
            for i,key in enumerate("CDEF")}
    design=dict(groups=groups,placement=placement,workbook_sha256=layout.sha256_file(path))
    monkeypatch.setattr(tc,"_read",lambda path: design)
    return path,design,model


def test_link_taylor_workbook_for_both_studios(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from components.ui.opensees_studio_fvd import (
        link_taylor_fvd_review, studio_fvd_locations, studio_fvd_scenario,
    )
    from components.ui.opensees_studio_runs import _fvd_text

    workbook, design, model = fixture(tmp_path, monkeypatch)
    model_path = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    case = SimpleNamespace(root=tmp_path, payload=model, model_sha256=layout.sha256_file(model_path),
                           config_sha256=model["config_sha256"], source_edb_sha256="a" * 64)
    review = link_taylor_fvd_review(case, workbook)
    profile = studio_fvd_scenario(case)
    assert profile["active"] is False and profile["studio_review_only"] is True
    assert profile["taylor_workbook_sha256"] == design["workbook_sha256"]
    assert len(profile["assignments"]) == 40
    locations = studio_fvd_locations(case)
    assert [row["level"] for row in locations] == [13] * 20 + [25] * 20
    for row in locations:
        item = profile["assignments"][f"SOLVER:{row['solver_tag']}"]
        assert item["source_nodes"] == row["nodes"]
        assert item["parameters"]["weight_reviewed"] is False
    assert "40 Maxwell FVDs" in _fvd_text(case)
    assert not (tmp_path / tc.OVERRIDES).exists()
    assert layout.sha256_file(model_path) == case.model_sha256

    evidence = review.read_bytes()
    design["placement"][-1]["solver_tag"] = -1
    with pytest.raises(ValueError, match="placement mismatch"):
        link_taylor_fvd_review(case, workbook)
    assert review.read_bytes() == evidence
    case.config_sha256 = "b" * 64
    with pytest.raises(ValueError, match="different version"):
        studio_fvd_scenario(case)


def test_stage_and_verify(tmp_path,monkeypatch):
    src=tmp_path/"source"
    src.mkdir()
    path,design,model=fixture(src,monkeypatch)
    dest=tmp_path/"candidate"
    tc.stage_case(src,path,dest)
    inactive=json.loads((dest/tc.OVERRIDES).read_bytes())
    assert inactive["active"] is False and len(inactive["assignments"])==40
    assert not (src/tc.OVERRIDES).exists()
    with pytest.raises(ValueError, match="inactive"):
        tc.preflight(dest,{})
    review=json.loads((dest/tc.REVIEW).read_bytes())
    with pytest.raises(ValueError,match="review"):
        tc.stage_case(src,path,tmp_path/"unreviewed",review_path=dest/tc.REVIEW)
    review.update(reviewer="Synthetic test",evidence="Dummy fixture only",checks={k:True for k in review["checks"]})
    checked=tmp_path/"signed.json"
    checked.write_text(json.dumps(review))
    active=tmp_path/"active"
    tc.stage_case(src,path,active,review_path=checked)
    result=tc.preflight(active,{"taylor_workbook":str(path)})
    assert len(result["links"])==40
    design["groups"]["C"]["status"]="Trial only"
    with pytest.raises(ValueError,match="trial only"):
        tc.preflight(active,{"analysis_intent":"THESIS_NLTHA"})
    design["groups"]["C"]["status"]="Review"
    settings=json.loads((active/tc.OVERRIDES).read_bytes())
    settings["assignments"]["SOLVER:100001"]["parameters"]["Cd"]+=1
    (active/tc.OVERRIDES).write_text(json.dumps(settings))
    with pytest.raises(ValueError,match="differ"):
        tc.preflight(active,{})
    design["groups"]["F"]["pin_length_mm"]=7500
    with pytest.raises(ValueError,match="Pin length"):
        tc.stage_case(src,path,tmp_path/"too-long")
    design["groups"]["F"]["pin_length_mm"]=6500
    design["placement"][-1]["export_tag"]=555
    with pytest.raises(ValueError,match="mismatch"):
        tc.stage_case(src,path,tmp_path/"bad")


def test_demand_projection():
    review={"groups":{"C":dict(units=2,force_limit_kN=500,stroke_limit_mm=100,allowance_mm=5,K=10000,Cd=500,alpha=.4,model=17130)},
            "links":[dict(tag=1,group="C",level=13,bay="4-AB")],"bound":"nominal"}
    hist=[dict(element_tag=1,signed_force_kN=600,relative_displacement_m=.17)]
    rows=tc.demand_rows(review,hist,{1:100})
    assert rows[0]["piston_change_mm"]==pytest.approx(120)
    assert rows[0]["force_ratio"]==pytest.approx(.60)
    assert rows[0]["travel_ratio"]==pytest.approx(1.25)
    assert rows[0]["envelope_row_16_kN"]==600
    assert rows[0]["screen"]=="EXCEEDS"


@pytest.mark.parametrize("legacy", [False, True])
def test_import_placement_resolves_bays_without_transferring_sizing(tmp_path, monkeypatch, legacy):
    from openpyxl import Workbook, load_workbook
    from test_taylor_workbook import TEMPLATE
    from components.sections.taylor_workbook import read_design

    source = tmp_path / "source"
    source.mkdir()
    fixture(source, monkeypatch)
    placements = read_design(TEMPLATE)["placement"][:20]
    book = Workbook()
    sheet = book.active
    sheet["B2"] = "Opensees Tag"
    legacy_labels = {bay: old for old, bay in layout.LEGACY_TAYLOR_BAYS.items()}
    # The placement sheet is allowed to order its crossed bays differently.
    row = 3
    for i in range(18, -1, -2):
        bay = placements[i]["bay"]
        sheet[f"D{row}"] = (legacy_labels[bay] if legacy else bay).replace("-", "- ")
        sheet[f"B{row}"] = 13001 + i
        sheet[f"B{row + 1}"] = 13002 + i
        row += 3
    placement = tmp_path / "placement.xlsx"
    book.save(placement)
    book.close()
    before = TEMPLATE.read_bytes(), placement.read_bytes()

    output = tmp_path / "bound.xlsx"
    result = tc.import_placement_workbook(source, TEMPLATE, placement, output)
    assert (TEMPLATE.read_bytes(), placement.read_bytes()) == before
    assert [r["export_tag"] for r in result["placement"][:20]] == list(range(13001, 13021))
    assert [r["export_tag"] for r in result["placement"][20:]] == list(range(25999, 25979, -1))
    assert len({r["solver_tag"] for r in result["placement"]}) == 40
    assert all(r["K"] is r["Cd"] is None for r in result["groups"].values())
    evidence = load_workbook(output, read_only=True)
    try:
        trace = evidence["Placement evidence"]
        assert trace["D6"].value == "Sheet!B30"
        assert trace["B2"].value == layout.sha256_file(source / tc.ASSEMBLED_MODEL_DATA)
    finally:
        evidence.close()
    with pytest.raises(ValueError, match="new .xlsx"):
        tc.import_placement_workbook(source, TEMPLATE, placement, output)


def test_valid_crossed_pair_at_wrong_etabs_grid_is_rejected(tmp_path, monkeypatch):
    from test_taylor_workbook import TEMPLATE
    from components.sections.taylor_workbook import read_design

    fixture(tmp_path, monkeypatch)
    placements = read_design(TEMPLATE)["placement"][:20]
    for i, row in enumerate(placements):
        row["export_tag"] = 13001 + i
    for i, bay in enumerate(("3-GH", "3-GH", "4-GH", "4-GH")):
        placements[i]["bay"] = bay
    with pytest.raises(ValueError, match="does not match ETABS grid bay"):
        layout.bind_pairs(placements, tmp_path)


def test_template_to_native_dampers(tmp_path, monkeypatch):
    """[REF OpenSees ViscousDamper and twoNodeLink] Fictitious units, loads and geometry."""
    from test_taylor_workbook import _design
    from components.nonlinear_time_history import runner_and_gui, device_recording
    from components.sections.mapping_audit import add_device
    ops = pytest.importorskip("openseespy.opensees")
    src=tmp_path/"src"
    src.mkdir()
    with monkeypatch.context() as patch:
        _,_,model=fixture(src,patch)
    changes={f"Locations!G{r}":12996+r if r<25 else None for r in range(5,45)}
    changes.update({f"Locations!H{r}":None for r in range(5,45)})
    book=_design(tmp_path,changes)
    dest=tmp_path/"candidate"
    tc.stage_case(src,book,dest,bound="upper")
    review=json.loads((dest/tc.REVIEW).read_bytes())
    review.update(reviewer="Fictitious",evidence="Test fixture",checks=dict.fromkeys(tc.CHECKS,True))
    checked=tmp_path/"fake.json"
    checked.write_text(json.dumps(review))
    active=tmp_path/"active"
    with pytest.raises(ValueError,match="review"):
        tc.stage_case(src,book,active,review_path=checked)
    tc.stage_case(src,book,active,bound="upper",review_path=checked)
    config=dict(model_script=str(active/"OpenSees_Complete_Nonlinear_Model.py"),taylor_workbook=str(book))
    assert len(runner_and_gui._check_required_fvd(config))==40
    plan=tc.preflight(active,config)
    isolated=tmp_path/"isolated"
    tc.stage_existing_model_sources(active,isolated)
    assert tc.preflight(isolated,config)==plan
    devices=tc.active_device_catalog(active,model["frames"],validate=True)
    assignments=json.loads((active/tc.OVERRIDES).read_bytes())["assignments"]
    from components.sections.mapping_audit import _fvd_parameter_rows
    audited=_fvd_parameter_rows(active, model["frames"], dict(active=True, assignments=assignments))
    assert len(audited)==120
    assert [row["value"] for row in audited[:3]]==[
        assignments["SOLVER:100001"]["parameters"][key] for key in ("K","Cd","alpha")]
    report=dict(fvd_parameters={})
    ops.wipe()
    try:
        ops.model("basic","-ndm",3,"-ndf",6)
        ops.timeSeries("Linear",1)
        ops.pattern("Plain",1,1)
        for device in devices:
            tag=device["tag"]
            a,b=device["node_i"],device["node_j"]
            for n in (a,b):
                ops.node(n,*model["nodes"][str(n)])
            ops.fix(a,1,1,1,1,1,1)
            ops.fix(b,1,1,0,1,1,1)
            ops.mass(b,0,0,1,0,0,0)
            ops.load(b,0,0,100,0,0,0)
            add_device(ops,tag,dict(nodes=[a,b]),assignments[f"SOLVER:{tag}"])
            report["fvd_parameters"][str(tag)]={k:device["parameters"][k] for k in ("Cd","K","alpha")}
        baseline=tc.live_baseline(plan,ops,report)
        record=[device_recording.prepare_device_sampler(ops,d,model["nodes"]) for d in devices]
        ops.constraints("Plain")
        ops.numberer("Plain")
        ops.system("BandGeneral")
        ops.test("NormDispIncr",1e-10,20)
        ops.algorithm("Newton")
        ops.integrator("Newmark",.5,.25)
        ops.analysis("Transient")
        samples=[]
        for _ in range(10):
            assert ops.analyze(1,.0005)==0
            samples.extend(f() for f in record)
        results=tc.demand_rows(plan,samples,baseline)
        assert len(results)==40 and all(r["peak_group_force_kN"]>0 for r in results)
        assert all(r["signed_force_kN"]>0 for r in samples[:40])
        assert results[0]["bound"]=="upper"
    finally:
        ops.wipe()
    (active/"OpenSees_Load_Conversion_Audit.json").write_text('{"changed":true}')
    with pytest.raises(ValueError, match="review"):
        tc.preflight(active,config)


def test_missing_staged_inputs(tmp_path):
    with pytest.raises(ValueError,match="Stage"):
        tc.preflight(tmp_path,{"expected_taylor_review":"reviewed"})


def test_native_research_checks_every_chord_before_removing_any_brace():
    from unittest.mock import Mock

    from components.nonlinear_time_history.taylor_native_research import _attach_devices

    ops = Mock()
    ops.eleNodes.side_effect = lambda tag: [1, 3] if tag == 100040 else [1, 2]
    plan = {
        "bound": "nominal", "groups": {"C": {"K": 100., "Cd": 10., "alpha": .4}},
        "links": [dict(tag=tag, nodes=[1, 2], source_frame=str(tag), group="C")
                  for tag in range(100001, 100041)],
    }
    with pytest.raises(ValueError, match="100040"):
        _attach_devices(ops, plan)
    ops.remove.assert_not_called()
    ops.uniaxialMaterial.assert_not_called()
def test_uls_pilot_reuses_only_a_verified_complete_attempt(tmp_path):
    from components.inputs.output_contract import atomic_json
    from components.nonlinear_time_history.taylor_uls_pilot import COMPLETE, PILOT_RESULT, _completed
    from components.shared.file_hashing import sha256_file

    identity = {"prescribed_steps": 4094, "model_sha256": "model", "orientation": "YX"}
    work = tmp_path / "FVD40_YX"
    complete = work / "Attempt_1"
    complete.mkdir(parents=True)
    interrupted = work / "Attempt_2"
    interrupted.mkdir()
    history = complete / "Building_History.csv"
    history.write_text("time_s,roof_X_m\n40.94,0.03\n", encoding="utf-8")
    atomic_json(complete / PILOT_RESULT,
                dict(identity, status=COMPLETE, accepted_steps=4094,
                     outputs={history.name: sha256_file(history)}))
    atomic_json(interrupted / PILOT_RESULT,
                dict(identity, status="FAILED", accepted_steps=80, outputs={}))
    assert _completed(work, identity)[0] == complete / PILOT_RESULT
    assert _completed(work, dict(identity, orientation="XY")) is None
    history.write_text("modified", encoding="utf-8")
    assert _completed(work, identity) is None
