"""Damper size on the present buildings: the fast response, the design values and the choice of one common size."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from components.sections import damper_sizing, fvd_building_sizing as fvd

CARD = dict(Cd=100., alpha=.4, K=5000.)


def _proposal(tmp_path, name="M2"):
    from components.model.damper_hosts import review_path

    root = tmp_path / "Cases" / name
    root.mkdir(parents=True)
    identity = dict(model_sha256="a" * 64, config_sha256="b" * 64, source_edb_sha256=None)
    layout = dict(variant=name, damped=True)
    cfg = root / "config.json"
    cfg.write_text(json.dumps(dict(member_scope=dict(study="Depth650_4000", layout=name), outrigger_layout=layout,
                                   core_trial=dict(storey_height_m=4))))
    count = 40 if name == "M6" else 20
    legs = [dict(source_frame=str(i), node_i=i, node_j=100+i, bay=f"B{i}", storey=13, parameters=fvd.damper_card())
            for i in range(1, count+1)]
    frames = [dict(category="BRACE", object=d["source_frame"]) for d in legs]
    nodes = {str(d[k]): [0, 0, d[k]] for d in legs for k in ("node_i", "node_j")}
    case = SimpleNamespace(root=root, config_path=cfg, payload=dict(frames=frames, nodes=nodes), **identity)
    receipt = review_path(root, case.model_sha256)
    receipt.parent.mkdir(parents=True)
    receipt.write_text(json.dumps(dict(identity=identity, layout=name, proposed=legs, active=False,
                                       grid=[], selected=fvd.damper_card())))
    schedule = tmp_path / "Build" / "LegsM2M4M6.csv"
    schedule.parent.mkdir()
    schedule.write_text("layout,model_sha256,source,i,j,storey,bay\n" + "".join(
        f"{name},{case.model_sha256},{i},{i},{100+i},13,B{i}\n" for i in range(1, count+1)))
    return case, layout, receipt


@pytest.mark.parametrize("name,count", [("M2", 20), ("M4", 20), ("M6", 40)])
def test_proposal_supplies_modal_links_only(tmp_path, name, count):
    from components.nonlinear_time_history.damped_outrigger import select_devices

    case, layout, receipt = _proposal(tmp_path, name)
    original = receipt.read_bytes()
    links = fvd.sizing_links(case, layout)
    assert len(links) == len({leg["tag"] for leg in links}) == count
    assert links[0]["parameters"] == dict(Cd=5200, K=362478.46104403114, alpha=.4)
    assert receipt.read_bytes() == original
    with pytest.raises(ValueError, match="grid"):
        select_devices(case, json.loads(receipt.read_bytes()))


@pytest.mark.parametrize("bad", ["model", "layout", "active", "failed_grid", "selected", "host", "endpoint",
                                  "missing_node", "nonbrace", "K", "Cd", "alpha", "LGap"])
def test_proposal_rejects_mismatched_inputs(tmp_path, bad):
    case, layout, receipt = _proposal(tmp_path)
    review = json.loads(receipt.read_bytes())
    leg = review["proposed"][0]
    if bad == "model":
        review["identity"]["config_sha256"] = "f" * 64
    elif bad == "layout":
        review["layout"] = "M4"
    elif bad == "active":
        review["active"] = True
    elif bad == "failed_grid":
        review["grid"] = [dict(cd=5200, eligible=False)]
    elif bad == "selected":
        review["selected"]["Cd"] = 5400
    elif bad == "host":
        leg["source_frame"] = "2"
    elif bad == "endpoint":
        leg["node_j"] = 102
    elif bad == "missing_node":
        del case.payload["nodes"]["101"]
    elif bad == "nonbrace":
        case.payload["frames"][0]["category"] = "BEAM"
    else:
        leg["parameters"][bad] = 1.
    receipt.write_text(json.dumps(review))
    with pytest.raises(ValueError):
        fvd.sizing_links(case, layout)


def test_other_studies_require_their_ordinary_grid(tmp_path):
    case, layout, _ = _proposal(tmp_path)
    case.config_path.write_text(json.dumps(dict(outrigger_layout=layout)))
    with pytest.raises(ValueError, match="grid"):
        fvd.sizing_links(case, layout)


def test_saved_basis_requires_exact_links_and_config(tmp_path):
    case, layout, _ = _proposal(tmp_path)
    links = fvd.sizing_links(case, layout)
    info = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256, layout="M2",
                modes=96, braces_left_out=20, links=links)
    path = tmp_path / "Basis.json"
    path.write_text(json.dumps(info))
    np.savez(tmp_path / "Modes.npz", axial=np.zeros((20, 96)))
    assert fvd._study_basis(case, tmp_path)["links"] == links
    for change in (dict(config_sha256="c" * 64), dict(links=links[::-1]), dict(modes=32), dict(braces_left_out=0)):
        path.write_text(json.dumps(info | change))
        with pytest.raises(ValueError, match="modal basis"):
            fvd._study_basis(case, tmp_path)


def _basis(legs=1):
    """Two storeys, three modes, a floor that also turns."""
    shapes = np.zeros((3, 2, 6))
    shapes[0, :, 0], shapes[1, :, 1], shapes[2, :, 5] = (.1, .2), (.08, .18), (.01, .02)
    return dict(
        periods=np.array([1.2, .9, .5]), gammas=np.array([[9., 0.], [0., 8.], [1., 0.]]), shapes=shapes,
        axial=np.array([[.05, .01, .02]])[:legs], floor_xyz=np.array([[5., 5., 3.], [5., 5., 6.]]), base_z=np.float64(0.),
        bounds=np.array([[[0., 0.], [10., 12.]]] * 2), mass=np.array([90., 80.]), pct=np.array([91., 90.]))


def _shake(dt=.01, end=4.):
    t = np.arange(round(end / dt) + 1) * dt
    return np.column_stack((3 * np.sin(5 * t), 2 * np.sin(7 * t + .3)))


def test_the_fast_response_agrees_with_an_independent_solution():
    from scipy.integrate import solve_ivp
    b, dt, ground = _basis(), .01, _shake()
    t = np.arange(len(ground)) * dt
    w, a = 2 * np.pi / b["periods"], b["axial"][0]

    def rate(now, y):
        q, v, f = y[:3], y[3:6], y[6]
        shake = np.array([np.interp(now, t, ground[:, k]) for k in (0, 1)])
        return np.r_[v, -b["gammas"] @ shake - .05 * w * v - w * w * q - a * f,
                     CARD["K"] * (a @ v - np.sign(f) * (abs(f) / CARD["Cd"]) ** 2.5)]

    exact = solve_ivp(rate, (0, t[-1]), np.zeros(7), t_eval=t, rtol=1e-8, atol=1e-10, max_step=dt)
    found = fvd.respond(b, ground, dt, CARD)
    assert found["force"][0] == pytest.approx(abs(exact.y[6]).max(), rel=2e-3)
    assert found["roof"][0] == pytest.approx(abs(b["shapes"][:, 1, 0] @ exact.y[:3]).max(), rel=2e-3)
    assert found["energy_error"] < 1e-3


def test_drift_is_taken_at_the_edge_of_a_turning_floor():
    b = _basis(0)
    b["shapes"][:2] = 0
    found = fvd.respond(b, _shake(), .01, CARD)
    # The farther edge is 7 m from the centre in Y, which gives the drift in X, and 5 m in X, which gives the drift in Y.
    assert found["drift"][0, 0] > 0 and found["force"].size == 0
    assert found["drift"][0, 0] / found["drift"][1, 0] == pytest.approx(7 / 5)


def test_dampers_reduce_the_response_and_a_factor_scales_only_the_constant():
    ground = _shake()
    bare, damped = (fvd.respond(_basis(n), ground, .01, CARD)["drift"].max() for n in (0, 1))
    assert damped < bare
    strong = fvd.respond(_basis(), ground, .01, CARD, factor=1.15)
    assert strong["force"] == pytest.approx(fvd.respond(_basis(), ground, .01, dict(CARD, Cd=115.))["force"])


def _row(layout, cd, event="Kobe", factor=1., force=2000., speed=.1, stroke=25., drift=.9, orientation="XY"):
    return dict(layout=layout, cd=cd, factor=factor, event=event, orientation=orientation, force_kN=force, speed_m_s=speed,
                stroke_mm=stroke, drift_X_percent=drift / 2, drift_Y_percent=drift, storey_X=13, storey_Y=12, energy_kJ=1.)


def test_design_values_use_the_margins_of_the_project():
    rows = [_row("M2", 5200, factor=f, speed=s, force=q, drift=d) for f, s, q, d in ((.85, .12, 1900, 5.), (1., .1, 2050, .8), (1.15, .09, 2300, .1))]
    rows.append(_row("M2", 5200, "Gorkha", speed=.08, force=1900, stroke=30, drift=1.))
    found, = fvd.demands(rows)
    assert found["design_force_kN"] == pytest.approx(1.15 * 5200 * (1.3 * .12) ** .4)
    assert found["design_stroke_mm"] == pytest.approx(1.3 * 30 + 10)
    assert found["force_use"] == pytest.approx(found["design_force_kN"] / damper_sizing.FORCE_LIMIT)
    assert (found["event"], found["mean_drift_percent"], found["max_drift_percent"]) == ("Kobe", pytest.approx(.9), 1.)
    assert found["passes"] and found["records"] == 2
    assert not fvd.demands([_row("M2", 5200, stroke=95)])[0]["passes"]


def test_one_size_must_pass_in_every_layout():
    def table(limit):
        return [dict(layout=m, cd=c, passes=c <= limit[m], max_drift_percent=1.1 - c / 1e5) for m in limit for c in (4800, 5200, 5471)]
    assert fvd.choose(table(dict(M2=5200, M4=5471, M6=5471)))["cd"] == 5200
    assert fvd.choose(table(dict(M2=5471, M4=5471, M6=5471)))["cd"] == 5471
    with pytest.raises(ValueError, match="No tested size"):
        fvd.choose(table(dict(M2=4000, M4=5471, M6=5471)))


def test_only_braces_that_stay_in_the_building_are_counted():
    nodes = {"1": (0, 0, 0.), "2": (3, 0, 3.), "3": (6, 0, 0.), "4": (0, 0, 6.)}
    frames = [dict(category=c, object=o, nodes=n) for c, o, n in (("BRACE", "7", [1, 2]), ("BRACE", "8", [3, 2]), ("BEAM", "9", [2, 4]), ("BRACE", "10", [2, 4]))]
    payload = dict(nodes=nodes, frames=frames, diaphragms=[dict(master_xyz=(0, 0, z)) for z in (6., 3.)])
    assert fvd.steel_braces(payload, [dict(source_frame="8")]) == {1: 1, 2: 1}


def test_a_basis_of_another_model_is_refused(tmp_path):
    np.savez(tmp_path / "Modes.npz", **_basis())
    (tmp_path / "Basis.json").write_text(json.dumps(dict(layout="M2", model_sha256="a", links=[])))
    saved = fvd.load_basis(tmp_path, model_sha256="a")
    assert saved["layout"] == "M2"
    assert fvd.respond(saved, _shake(), .01, CARD)["force"] == pytest.approx(fvd.respond(_basis(), _shake(), .01, CARD)["force"])
    with pytest.raises(ValueError, match="another model"):
        fvd.load_basis(tmp_path, model_sha256="b")


def test_trials_show_finished_running_and_waiting_runs(tmp_path):
    from components.shared.file_hashing import sha256_file

    def run(layout, event, *, done, model=None):
        case = tmp_path / layout
        case.mkdir(exist_ok=True)
        path = case / "OpenSees_Complete_Model_Data_V118.json"
        path.write_text(layout)
        folder = case / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER" / f"{layout}_{event}_XY_ULS_{model or 1}"
        saved = folder / "NONLINEAR_RC" / "XY"
        saved.mkdir(parents=True)
        legs = [dict(tag=7, axis="X", parameters=dict(Cd=5200., alpha=.4, K=1.))] if layout == "M2" else []
        (folder / "Inputs.json").write_text(json.dumps(dict(model_sha256=model or sha256_file(path), devices=legs, layout=layout,
                                            plan=dict(event=event, level="NONLINEAR_RC", duration_s=4., orientation="XY"))))
        # The last line of a running run may be cut off.
        (saved / "Building_Nonlinear_history.csv").write_text("time_s,Storey_1_drift_X,Storey_1_drift_Y\n.5,.001,-.002\n1,-.003,.001\n1.5,.00")
        if legs:
            (saved / "Device_Accepted_Step_History.csv").write_text("time_s,element_tag,relative_displacement_m,signed_force_kN\n.5,7,.01,-1500\n1,7,-.02,900\n1.5,7,.")
        if done:
            (folder / "Completed.json").write_text("{}")

    run("M1", "Kobe", done=True)
    run("M2", "Kobe", done=False)
    run("M2", "Gorkha", done=True, model="other")
    run("M4", "Kobe", done=False)                               # failed before its first step
    never, = (tmp_path / "M4").glob("07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*")
    (never / "NONLINEAR_RC/XY/Building_Nonlinear_history.csv").unlink()
    (never / "Failed.json").write_text("{}")
    rows = {(r["layout"], r["event"]): r for r in fvd.trial_rows(tmp_path, ["Kobe", "Gorkha"])}
    assert len(rows) == 14
    assert rows["M1", "Kobe"]["state"] == "Finished" and rows["M1", "Kobe"]["force_kN"] is None
    going = rows["M2", "Kobe"]
    assert going["state"] == "Running, 1.0 of 4.0 s"
    assert (going["drift_X_percent"], going["drift_Y_percent"], going["force_kN"], going["stroke_mm"]) == pytest.approx((.3, .2, 1500., 20.))
    assert going["design_force_kN"] == pytest.approx(damper_sizing.design_force(1500., dict(Cd=5200., alpha=.4))) and going["design_stroke_mm"] == pytest.approx(36.)
    assert rows["M2", "Gorkha"]["state"] == "Waiting"           # a run of another model does not count
    assert rows["M4", "Kobe"]["state"] == "Waiting"             # nothing was solved yet


def test_drift_of_a_trial_is_taken_at_the_edge_of_a_turning_floor(tmp_path):
    from components.shared.file_hashing import sha256_file
    model = tmp_path / "M0" / "OpenSees_Complete_Model_Data_V118.json"
    model.parent.mkdir()
    model.write_text(json.dumps(dict(base_z_m=0., nodes={"1": [0., 0., 4.], "2": [20., 10., 4.]},
                                     diaphragms=[dict(master_xyz=[10., 5., 4.], slave_node_tags=[1, 2])])))
    folder = model.parent / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/M0_Kobe_XY_ULS_1"
    saved = folder / "NONLINEAR_RC/XY"
    saved.mkdir(parents=True)
    (folder / "Inputs.json").write_text(json.dumps(dict(model_sha256=sha256_file(model), devices=[], plan=dict(
        event="Kobe", level="NONLINEAR_RC", duration_s=4., orientation="XY"))))
    (saved / "Building_Nonlinear_history.csv").write_text(
        "time_s,Storey_1_UX_m,Storey_1_UY_m,Storey_1_RZ_rad,Storey_1_drift_X,Storey_1_drift_Y\n.5,.04,.02,.001,.01,.005\n")
    row, = [r for r in fvd.trial_rows(tmp_path, ["Kobe"]) if r["layout"] == "M0"]
    assert (row["drift_X_percent"], row["drift_Y_percent"]) == pytest.approx((100 * (.04 + .005) / 4, 100 * (.02 + .01) / 4))


def test_workbook_and_report_hold_every_layout(tmp_path):
    from docx import Document
    from openpyxl import load_workbook
    rows = [_row(m, c, e, f) for m in ("M2", "M4", "M6") for c in (4800, 5200) for e in ("Kobe", "Gorkha") for f in (.85, 1., 1.15)]
    layouts = [dict(layout=f"M{i}", legs=20 if i % 2 == 0 and i else 0, storeys="13", braces=0, brace_storeys="–", drift_X_percent=.7, drift_Y_percent=1.1,
                    base_X_MN=60., base_Y_MN=50., roof_mm=700., bare_drift_percent=1.2) for i in range(7)]
    made = fvd.report(tmp_path / "out", rows, layouts, trials=[
        dict(layout="M4", event="Kobe", state="Finished", drift_X_percent=.7, drift_Y_percent=.9, force_kN=1900., stroke_mm=20., design_force_kN=2500.,
             design_stroke_mm=36., force_use=.83, stroke_use=.29),
        dict(layout="M0", event="Kobe", state="Waiting", **dict.fromkeys(("drift_X_percent", "drift_Y_percent", "force_kN", "stroke_mm", "design_force_kN",
             "design_stroke_mm", "force_use", "stroke_use")))], current=5200)
    book = load_workbook(made / "FVD_Sizing.xlsx")
    assert {"Result", "Layouts", "Sizes tried", "Every run", "Trials", "Basis"} <= set(book.sheetnames)
    text = "\n".join(p.text for p in Document(made / "FVD_Sizing.docx").paragraphs)
    assert "5,200" in text and "M0, M1, M3 and M5 have no dampers" in text and "1 of 2" in text
    assert (made / "FVD_Sizing.csv").is_file() and len(list(made.glob("*.png"))) >= 3
