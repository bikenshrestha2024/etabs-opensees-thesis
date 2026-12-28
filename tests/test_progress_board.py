"""The 3D page of sizes and progress. [REF docs/source/components/ui/progress_board.py.md]"""

import json
import os
import re
import threading
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from components.model.outrigger_layout import MODEL
from components.model.common_sections import CURRENT_STUDY
from components.model.run_all_checks import latest_run
from components.ui import progress_board as board
from components.ui import r90_revit as rev


def _part(kind="BEAM", key="F1", level=1, section="480x1000", centre=(3., 0., 3.3), size=(6., .48, 1.)):
    return rev.Part(kind, key, level, section, (rev.box(centre, size),), key[1:])


def test_equal_parts_are_sent_once_and_the_rest_by_layout():
    brace = rev.Part("BRACE", "F9", 13, "CHS 406.4x20 mm", (rev.Solid((0, 0, 47.5), (.4064, .4064, 4.84), (0., .6, .8), (1., 0., 0.), .02),), "9")
    packed = board.pack({"M0": [_part()], "M1": [_part(), brace]})
    assert [p[1] for p in packed["common"]] == ["F1"] and [p[1] for p in packed["own"]["M1"]] == ["F9"] and packed["own"]["M0"] == []
    assert packed["common"][0][3] == "480 × 1000 mm" and packed["common"][0][4] == [[3., 0., 3.3, 6., .48, 1.]]                              # parallel to the axes: centre and size only
    assert len(packed["own"]["M1"][0][4][0]) == 13 and packed["own"]["M1"][0][4][0][-1] == 1      # direction, and a round tube


def test_a_part_that_changes_between_layouts_is_not_common():
    packed = board.pack({"M0": [_part()], "M1": [_part(section="500x1000")]})
    assert packed["common"] == [] and [len(v) for v in packed["own"].values()] == [1, 1]


@pytest.mark.parametrize("section, words", [("Col 1100*1100", "1100 × 1100 mm"), ("Beam 480*1000", "480 × 1000 mm"), ("600x1500", "600 × 1500 mm"),
    ("600 incl centre plate", "600 mm with the plate"), ("Steel 28 mm", "28 mm"), ("CHS 406.4x20.00 mm", "Round tube 406.4 × 20 mm"), ("140", "140 mm")])
def test_sizes_read_the_same_everywhere(section, words):
    assert board.size_words(section) == words


@pytest.mark.parametrize("use, name", [(None, "Not checked yet"), (.3, "Up to 0.50"), (.8, "0.50 to 0.80"), (.95, "0.80 to 0.95"), (1., "0.95 to 1.00"), (1.0004, "Over 1.00")])
def test_the_bands_end_at_the_limit(use, name):
    assert board.band(use)[0] == name


def _design(sha, *, use=.9):
    return dict(model_sha256=sha, summary=dict(beams=dict(highest_use=use, not_satisfied=int(use > 1)), joints=dict(not_satisfied=0)),
                beams=[dict(segments=[0, 1], use=use, top=[8, 25., 1], bottom=[10, 20., 2], hoops=dict(hoop_mm=10., legs=4, spacing_mm=100.)),
                       dict(segments=[1], use=.4, top=[4, 25., 1], bottom=[4, 20., 1], hoops=dict(hoop_mm=10., legs=4, spacing_mm=150.))],
                columns=[dict(segment=2, use=.5, bars=28, bar_mm=36., hoops=dict(hoop_mm=16., spacing_mm=100.))],
                walls=[dict(pier="X12_Z0-2.3_X6-8", use=.73, end_bars=[12, 32.], end_zone_mm=400., horizontal_bars=[20., 100.])],
                coupling_beams=[dict(beam="X6_Z2.3_gap8-10", use=.99, diagonal_bars=[14, 25.])],
                braces=[dict(brace="9", use=.95, compression_kN=5000., tension_kN=4000., section="406.4*20 CHS")], slabs=[dict(slab="48", use=.6)])


def test_every_member_finds_its_part():
    frames = [dict(object="251"), dict(object="251"), dict(object="20")]
    parts = [_part(key="F251"), _part("COLUMN", "F20"), _part("WALL", "W01-X12-6", 1), _part("PLATE", "P01-X12-6", 1),
             _part("COUPLING", "CB7", 1, centre=(9., 6., 3.05), size=(2., .6, 1.5)), _part("BRACE", "F9", 13), _part("SLAB", "S48")]
    found = board.member_uses(_design("a"), frames, parts)
    assert {k: v[0] for k, v in found.items()} == {"F251": .9, "F20": .5, "W01-X12-6": .73, "P01-X12-6": .73, "CB7": .99, "F9": .95, "S48": .6}
    assert "8 × 25 mm" in found["F251"][1] and "28 × 36 mm" in found["F20"][1] and "12 × 32 mm" in found["W01-X12-6"][1]


def _layout(tmp_path, name="M1"):
    root = tmp_path / name
    root.mkdir()
    (root / MODEL).write_text(json.dumps(dict(frames=[])), encoding="utf-8")
    return root, board.fingerprint(root / MODEL)


def _run_all(root, sha, *jobs):
    run = root / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/20261226_100000"
    run.mkdir(parents=True)
    (run / "Status.json").write_text(json.dumps(dict(model_sha256=sha, status="FINISHED", jobs=[dict(key=k, status=s, pid=None, started=0) for k, s in jobs])), encoding="utf-8")


def _save_design(root, design):
    folder = root / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_110000"
    folder.mkdir(parents=True)
    (folder / "Reinforcement_Design.json").write_text(json.dumps(design), encoding="utf-8")


def test_a_layout_without_a_model_waits(tmp_path):
    assert {v["state"] for v in board.stages(tmp_path / "M1").values()} == {"WAITING"}


def test_the_stages_follow_the_saved_files(tmp_path):
    root, sha = _layout(tmp_path)
    _run_all(root, sha, ("GRAVITY", "DONE"), ("COMBINATIONS_ULS", "DONE"), ("COMBINATIONS_SLS", "FAILED"))
    _save_design(root, _design(sha))
    found = board.stages(root)
    assert found["model"]["state"] == found["gravity"]["state"] == "DONE" and found["forces"]["state"] == "FAILED"
    assert found["members"]["state"] == "PASS" and "0.90" in found["members"]["text"] and found["elastic"]["state"] == "WAITING"


def test_each_stage_comes_from_the_newest_run_that_has_it(tmp_path):
    root, sha = _layout(tmp_path)
    _run_all(root, sha, ("GRAVITY", "FAILED"), ("COMBINATIONS_ULS", "DONE"), ("COMBINATIONS_SLS", "DONE"))
    first = latest_run(root)
    first.rename(first.with_name("20260101_000000"))
    _run_all(root, sha, ("GRAVITY", "DONE"), ("MRSM_ULS", "DONE"))
    assert latest_run(root).name != "20260101_000000"
    found = board.stages(root)
    assert found["gravity"]["state"] == found["forces"]["state"] == "DONE"


@pytest.mark.parametrize("folder, state, words", [(CURRENT_STUDY, "PASS", "review by Codex is still open"), ("Older study", "WAITING", "Archived")])
def test_an_open_review_hides_the_result_of_older_studies_only(tmp_path, monkeypatch, folder, state, words):
    (tmp_path / folder).mkdir()
    root, sha = _layout(tmp_path / folder)
    _save_design(root, _design(sha))
    monkeypatch.setattr(board, "_review_hold", lambda root, sha: "Check the mesh.")
    found = board.stages(root)
    assert found["members"]["state"] == state and words in found["members"]["text"] and "Check the mesh." in found["members"]["text"]
    assert found["elastic"]["state"] == "WAITING"


def test_every_layout_shows_its_own_period_and_force():
    jobs = [dict(key="COMBINATIONS_ULS", results=["[ESM] X T=1.85277 s; V=26657.7 kN.", "[ESM] Y T=1.92198 s; V=25697.7 kN."]), dict(key="GRAVITY", results=None)]
    assert board._own_forces(jobs) == "X 1.85 s 26,658 kN, Y 1.92 s 25,698 kN"


def test_results_of_an_older_model_do_not_count(tmp_path):
    root, _ = _layout(tmp_path)
    _run_all(root, "old", ("GRAVITY", "DONE"))
    _save_design(root, _design("old"))
    found = board.stages(root)
    assert found["gravity"]["state"] == found["members"]["state"] == "WAITING"


def test_a_member_over_its_limit_is_named_as_failed(tmp_path):
    root, sha = _layout(tmp_path)
    _save_design(root, _design(sha, use=1.2))
    assert board.stages(root)["members"] == dict(state="FAIL", text="1 over the limit, highest 1.20")


def test_near_limit_ratio_keeps_precision(tmp_path):
    root, sha = _layout(tmp_path)
    _save_design(root, _design(sha, use=.99995542))
    assert board.stages(root)["members"]["text"] == "Highest use 0.999955"


def test_a_running_job_without_its_process_is_stopped(tmp_path):
    root, sha = _layout(tmp_path)
    _run_all(root, sha, ("GRAVITY", "RUNNING"))
    assert board.stages(root)["gravity"]["state"] == "STOPPED"


def test_an_earthquake_run_shows_its_time_and_the_worst_brace(tmp_path, monkeypatch):
    folder = tmp_path / "M1/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/M1_Kobe_XY_ULS_1_2"
    out = folder / "NONLINEAR_RC/XY"
    out.mkdir(parents=True)
    brace = dict(source="1232", width_m=.4064, wall_m=.02, length_m=4.8415, yield_kN=8376., round=True, ribs_m=[])
    (out / "Buckling_Braces.json").write_text(json.dumps(dict(braces=[brace])), encoding="utf-8")
    (out / "Brace_History.csv").write_text("time_s,B1232_axial_kN,B1232_extension_m\n0,0,0\n1,-100,-0.030\n2,50,0.001\n", encoding="utf-8")
    limits = board.deformation_limits(brace, board.CLEAR_M)
    peak, member = board.brace_peak(folder)
    assert member == "1232" and peak == pytest.approx((30 - limits["buckling_mm"]) / limits["shortening_mm"])
    monkeypatch.setattr(board.run_health, "describe", lambda f, **k: dict(layout="M1", event="Loma Prieta", state="ADVANCING", reached_s=2., target_s=8.))
    assert board.earthquakes(tmp_path) == [dict(layout="M1", event="Loma-Prieta", state="RUNNING", part=.25, reached_s=2., target_s=8., brace=round(peak, 3), member="1232")]


def test_the_other_studies_are_offered_newest_first(tmp_path):
    for i, name in enumerate(("Old", "New", "Opened")):
        for layout in ("M0", "M1"):
            (tmp_path / name / layout).mkdir(parents=True)
            (tmp_path / name / layout / MODEL).write_text("{}")
            os.utime(tmp_path / name / layout / MODEL, (1000 + i, 1000 + i))
    (tmp_path / "Notes").mkdir()
    assert [p.name for p in board.studies(tmp_path / "Old")] == ["Old", "Opened", "New"]


def test_a_button_starts_the_page_with_the_given_python(tmp_path):
    seen = {}
    board.start(tmp_path, python="conda.exe", popen=lambda command, **options: seen.update(command=command, **options))
    assert seen["command"][:3] == ["conda.exe", "-m", "components.ui.progress_board"] and seen["command"][-1] == str(tmp_path) and seen["cwd"] == board.ROOT


def test_connections_are_listed_only_for_a_round_brace():
    brace = _part("BRACE", "F9", 13, "CHS 406.4x20.00 mm")
    found = board.connections([_part(), brace])
    assert found["tube"] == "406.4 × 20 mm" and all(r[1] <= 1 for r in found["checks"]) and len(found["parts"]) >= 6
    assert board.connections([_part()]) is None


def test_revit_files_carry_size_use_and_colour(tmp_path):
    parts = [_part(), _part(key="F2", level=2)]
    files = board.write_revit(tmp_path, "M1", parts, {"F1": [.97, "Top 8 × 25 mm"]})
    assert [p.name for p in files] == ["M1_Parts.ifc", "M1_Use.ifc"]
    use = files[1].read_text("ascii")
    assert "R90" not in use and use.count("=IFCPROPERTYSET(") == use.count("=IFCRELDEFINESBYPROPERTIES(") == 2
    assert "IFCREAL(0.97)" in use and "'0.95 to 1.00'" in use and "'Not checked yet'" in use
    assert set(re.findall(r"#\d+", use)) == set(re.findall(r"#\d+(?==)", use))


def test_the_work_list_names_who_does_what():
    rows = board.work()
    assert rows and {r["who"] for r in rows} <= set(board.WHO) and {r["state"] for r in rows} <= set(board.WORK_STATES)


def test_the_saved_page_is_complete_and_holds_no_private_path(tmp_path):
    data = dict(study="Trial", layouts=["M0"], geometry=board.pack({"M0": [_part()]}), uses={}, state=dict(read="10:00", stages={}, runs=[], work=board.work()))
    text = board.page(data)
    assert "http://" not in text.replace("http://www.w3.org", "") and "https://" not in text and str(tmp_path) not in text
    assert "const SAVED = {" in text and "</script><script>" not in json.dumps(data)


def test_text_from_a_file_cannot_end_the_script():
    assert "</script>x" not in board.page(dict(study="</script>x", layouts=[], geometry=board.pack({}), uses={}, state={}))


def test_the_local_page_answers_only_this_computer():
    app = board.Server({"study": SimpleNamespace()}, read=lambda *a: dict(ok=1))
    thread = threading.Thread(target=app.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{app.server_port}"
        assert json.loads(urllib.request.urlopen(base + "/state?study=0", timeout=5).read()) == dict(ok=1)
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + "/../secret", timeout=5)
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(base + "/state", headers={"Host": "example.org"}), timeout=5)
        assert app.server_address[0] == "127.0.0.1"
    finally:
        app.shutdown()
        app.server_close()


@pytest.mark.parametrize(("pinned", "expected"), [(True, "Study"), (False, "Common480_CHS406x20_P28")])
def test_the_gui_opens_the_page_of_the_chosen_study(tmp_path, monkeypatch, pinned, expected):
    import tkinter as tk
    from tkinter import ttk

    from components.ui import opensees_studio_run_all as gui

    saved = tmp_path / "linear-layouts.json"
    saved.write_text(json.dumps({"root": str(tmp_path / "Study"), "source": "a", "explicit": pinned}), encoding="utf-8")
    monkeypatch.setattr(gui, "_study_preference", lambda: saved)
    monkeypatch.setattr(board, "latest_study", lambda *_: tmp_path / "Common480_CHS406x20_P28")
    opened = []
    monkeypatch.setattr(board, "start", lambda study, **k: opened.append(study))
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        window.withdraw()
        bar = gui.layout_bar(window, lambda *a, **k: None, stacked=True)
        buttons = [w for row in bar.winfo_children() for w in row.winfo_children() if isinstance(w, ttk.Button)]
        next(b for b in buttons if str(b.cget("text")) == board.TITLE).invoke()
        assert opened == [tmp_path / expected]
    finally:
        window.destroy()


def test_both_studios_have_the_button():
    for name in ("opensees_studio_native.py", "opensees_studio_view.py"):
        text = (board.ROOT / "components/ui" / name).read_text(encoding="utf-8")
        assert "progress_board.TITLE" in text and "progress_board.start(case.root.parent" in text


def test_unpinned_board_prefers_complete_chs20_and_explicit_legacy_wins(tmp_path, monkeypatch):
    from components.model.outrigger_layout import CONFIG, LOADS
    from components.nbc105.chs406 import SOURCE20
    monkeypatch.setattr(board, "ROOT", tmp_path / "repo")
    current = tmp_path / "outputs" / SOURCE20
    legacy = current.with_name("R84")
    for name in board.LAYOUTS:
        (current / name).mkdir(parents=True)
        for file in (MODEL, CONFIG, LOADS):
            (current / name / file).write_text("{}")
    assert board.latest_study() == current
    assert board.studies(legacy) == [legacy, current]
    launched = []
    monkeypatch.setattr(board, "serve", lambda folders, **kw: launched.append(folders[0]))
    board.main([])
    board.main([str(legacy)])
    assert launched == [current, legacy]
    (current / "M6" / LOADS).unlink()
    assert board.latest_study(legacy) is None


def test_dashboard_requires_local_authorized_post_and_pinned_html(tmp_path, monkeypatch):
    from components.nbc105 import chs406, chs406_report
    from components.ui import opensees_studio_case as cases
    root = tmp_path / chs406.SOURCE20
    file = tmp_path / chs406.NET20 / "REPORTS" / "index.html"
    file.parent.mkdir(parents=True)
    file.write_text("checked")
    monkeypatch.setattr(cases, "load_case", lambda case: case)
    monkeypatch.setattr(chs406_report, "asset", lambda case, key: file)
    opened = []
    monkeypatch.setattr(board.webbrowser, "open", lambda url: opened.append(url) or True)
    app = board.Server({root.name: root, "R84": tmp_path / "R84"})
    threading.Thread(target=app.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{app.server_port}"

    def request(token, **data):
        headers = {"Origin": base, "X-Review": token, "Content-Type": "application/json"}
        req = urllib.request.Request(base + "/open-net20", json.dumps(data).encode() if data else b"", headers)
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    try:
        with pytest.raises(urllib.error.HTTPError):
            request("wrong")
        with pytest.raises(urllib.error.HTTPError):
            request(app.launch_token, study=0, layout="M0", path="other.html")
        with pytest.raises(urllib.error.HTTPError):
            request(app.launch_token, study=1, layout="M0")
        assert request(app.launch_token, study=0, layout="M0") == 200
        monkeypatch.setattr(chs406_report, "asset", lambda *args: file.with_name("other.html"))
        with pytest.raises(urllib.error.HTTPError):
            request(app.launch_token, study=0, layout="M0")
        assert opened == [file.as_uri()]
        assert "Gross stiffness archive" in board.page()
    finally:
        app.shutdown()
        app.server_close()
