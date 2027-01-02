"""The run list of the final sizes in the form. No solver is started. [REF docs/source/components/ui/run_queue.py.md]"""
from hashlib import sha256
import json

import pytest

from components.ui import run_order, run_queue as rq


def row(layout, event, way, state, part=1, length=4.):
    return dict(name=f"S_{layout}_{event}_{way}_{part}", layout=layout, event=event, orientation=way, part=part, length_s=length, state=state)


ROWS = [row("M0", "Chi-Chi", "YX", "DONE"), row("M1", "Chi-Chi", "YX", "RUNNING"), row("M2", "Chi-Chi", "YX", "WAITING"), row("M3", "Kobe", "YX", "WAITING"),
        row("M4", "Kobe", "XY", "WAITING"), row("M5", "Kobe", "XY", "STOPPED")]


def test_the_list_shows_working_runs_first_then_the_order_of_the_queue(tmp_path):
    (tmp_path / "Queue.json").write_text(json.dumps(dict(runs=ROWS)))
    run_order.change(tmp_path, order=["S_M4_Kobe_XY_1"], removed=["S_M3_Kobe_YX_1"])
    found = rq.board(tmp_path)
    assert [(r["layout"], r["state"], r["place"]) for r in found] == [("M1", "RUNNING", ""), ("M5", "STOPPED", ""), ("M4", "WAITING", 1), ("M2", "WAITING", 2), ("M3", "REMOVED", ""), ("M0", "DONE", "")]
    assert rq.board(tmp_path / "none") == []


def test_filters_keep_the_chosen_runs():
    pick = lambda **k: [r["layout"] for r in ROWS if rq.shown(r, **k)]
    assert pick() == ["M0", "M1", "M2", "M3", "M4", "M5"]
    assert pick(event="Kobe", direction="XY") == ["M4", "M5"]
    assert pick(show="Remaining") == ["M1", "M2", "M3", "M4", "M5"] and pick(show="Finished") == ["M0"] and pick(show="Running") == ["M1"]
    assert rq.shown(ROWS[0], bars="latest", have="latest") and not rq.shown(ROWS[0], bars="earlier", have="latest") and rq.shown(ROWS[0], bars="All", have="earlier")
    assert rq.shown(ROWS[0], bars="Line bars", have="latest") and not rq.shown(ROWS[0], bars="Line bars", have="paired")
    assert pick(layout="M3") == ["M3"] and pick(event="All", direction="All", layout="All", show="All runs") == ["M0", "M1", "M2", "M3", "M4", "M5"]


def test_finished_interval_separates_review_from_publication(tmp_path):
    selected = dict(row("M6", "Hector Mine", "XY", "DONE"), place="")
    tab = rq.RunQueue.__new__(rq.RunQueue)
    tab.root, tab.pages, tab.live = tmp_path, {}, {}
    tab.bar_sets = {selected["name"]: "latest"}
    queue = tmp_path / rq.QUEUE
    queue.mkdir(parents=True)
    (queue / "Queue.json").write_text(json.dumps(dict(runs=[selected])))
    tab.root = queue
    receipts = queue / "Published"
    receipts.mkdir()
    (receipts / "final_M6_Hector-Mine_XY_2.json").write_text("{}")
    assert "1 pending publication" in rq.trial_runs.queue_state(tmp_path)[0]
    values, tag = tab.cells(selected)
    cells = dict(zip(rq.COLUMNS, values))
    assert (cells["State"], cells["Bars"], tag) == ("Finished", "Line bars", "PENDING")
    assert cells["Highest use"] == cells["GitHub"] == "Pending"
    assert "Awaiting member review" in cells["Deciding check"]
    assert "Awaiting" in rq._queue_meaning(selected, {}, "latest")[0]
    tab.pages["M6", "Hector Mine", "XY", 1] = dict(highest_use=0.0, highest_check="Drift")
    cells = dict(zip(rq.COLUMNS, tab.cells(selected)[0]))
    assert cells["Highest use"] == 0.0 and cells["GitHub"] == "Pending"
    (receipts / "final_M6_Hector-Mine_XY_1.json").write_text("{}")
    assert "1 on GitHub" in rq.trial_runs.queue_state(tmp_path)[0]
    tab.pages.clear()
    cells = dict(zip(rq.COLUMNS, tab.cells(selected)[0]))
    assert cells["Highest use"] == "Pending" and cells["GitHub"] == "yes"
    assert tab.bar_sets[selected["name"]] == "latest"


def test_the_time_left_counts_running_and_waiting_seconds():
    """Two at a time: 1 h left in the working run and two waiting runs of 4 s. The removed one does not count.
    The slow steps of a working run said 6.6 days on 1 January 2027, so the waiting runs take the pace of the finished ones."""
    rows = [dict(ROWS[1], left_h=1., pace=2.5), ROWS[2], ROWS[4], dict(ROWS[3], state="REMOVED")]
    assert rq.hours_left(rows, 2) == pytest.approx((1. + 8 * rq.PACE_H) / 2)
    assert rq.hours_left([ROWS[2]], 1) == pytest.approx(4 * rq.PACE_H)
    assert .65 < rq.PACE_H < .81                                               # slowest and fastest of the 12 finished runs
    assert rq.hours_left([ROWS[0]], 4) == 0


def worklog(root, name, points, length=4.):
    """A run log with progress lines: second of the run and seconds on the clock. [REF docs/source/components/ui/run_queue.py.md]"""
    (root / "Logs").mkdir(exist_ok=True)
    lines = [f"[EXPLORATORY PROGRESS] XY: t={t:.3f}/{length:.3f}s | wall={w:.1f}s | failed_attempts=0" for t, w in points]
    (root / f"Logs/{name}.log").write_text("model ready\n" + "\n".join(lines) + "\n", encoding="utf-8")


def test_the_time_left_comes_from_finished_runs_of_the_same_earthquake(tmp_path):
    """The strong shaking takes longer, so the last steps alone mislead. M6 Chi-Chi XY said 0.96 h at 19:17 and 1.43 h at 19:25 on 1 January 2027."""
    rows = [row("M0", "Chi-Chi", "XY", "DONE"), row("M1", "Chi-Chi", "XY", "RUNNING"), row("M2", "Kobe", "XY", "RUNNING"), row("M3", "Chi-Chi", "XY", "WAITING")]
    (tmp_path / "Queue.json").write_text(json.dumps(dict(runs=rows)), encoding="utf-8")
    steps = lambda *ends: [(t0 + k * (t1 - t0) / 20, w0 + k * (w1 - w0) / 20) for (t0, w0), (t1, w1) in zip(ends, ends[1:]) for k in range(1, 21)]
    worklog(tmp_path, rows[0]["name"], steps((0, 0), (2, 3600), (4, 10800)))                     # 1 h to second 2, then 2 h
    worklog(tmp_path, rows[1]["name"], steps((0, 0), (2, 3960)))                                 # 10 % slower to second 2
    assert rq.time_left(tmp_path, rows[1]["name"]) == pytest.approx(2.2, abs=.01)
    assert rq.work_rows(tmp_path, rows[1]["name"]) == [("Analysis", "Computing time", "1.10 h to second 2.00. 1 finished run of this earthquake needed 1.00 h"),
                                                       ("Analysis", "Speed against them", "10 % slower")]
    worklog(tmp_path, rows[1]["name"], steps((0, 0), (1, 1800)) + [(1.01, 1800 + 30000)] + [(t, w + 30000) for t, w in steps((1.01, 1800), (2, 3600))])
    assert rq.time_left(tmp_path, rows[1]["name"]) == pytest.approx(2., abs=.05)                 # eight hours of sleep do not count
    worklog(tmp_path, rows[2]["name"], steps((0, 0), (2, 3600)))                                 # no finished run of this earthquake yet
    assert rq.time_left(tmp_path, rows[2]["name"]) == pytest.approx(4 * rq.PACE_H - 1, abs=.01)
    assert rq.time_left(tmp_path, rows[3]["name"]) is None and rq.work_rows(tmp_path, rows[3]["name"]) == []
    assert rq.time_left(tmp_path, rows[0]["name"]) is None and rq.work_rows(tmp_path, rows[0]["name"]) == [("Analysis", "Computing time", "3.00 h")]


def test_the_earthquake_names_both_components_in_their_direction():
    """In YX the second component acts in X and the first one in Y."""
    xy, yx = ({r[1]: r[2] for r in rq.earthquake_rows("Chi-Chi", way, 1)} for way in ("XY", "YX"))
    assert xy["Record in X"] == yx["Record in Y"] and xy["Record in Y"] == yx["Record in X"] and xy["Record in X"] != xy["Record in Y"]
    assert "34.875 to 38.875 s" in yx["Calculated seconds"] and "g" in yx["Largest acceleration in X"]
    assert "2 of 2" in {r[1]: r[2] for r in rq.earthquake_rows("Hector Mine", "YX", 2)}["Calculated seconds"]
    assert yx["Scale factor taken"].startswith("1.00 in X and in Y") and xy["Mean of record / NBC target in X"] == yx["Mean of record / NBC target in Y"] == "1.017"


CONFIG = dict(dt_s=.0025, convergence_tolerance=1e-7, inherent_damping_ratio=.025, coupling_beam_hinge_pinching="TESTED", coupling_beam_hinge_stiffness_factor=20.,
              brace_model="BUCKLING", full_recorders=True, member_histories=True, energy_balance=True, expected_model_sha256="a" * 64, expected_reinforcement_sha256="b" * 64)
FVD = dict(kind="FVD", axis="X", parameters=dict(Cd=5200, K=362478.46, alpha=.4))


def test_the_data_of_a_run_come_from_its_own_files(tmp_path):
    folder = tmp_path / "M2_x"
    folder.mkdir()
    (folder / "Inputs.json").write_text(json.dumps(dict(layout="M2", devices=[FVD] * 20, plan=dict(modes=96, limit_state="ULS", beam_core="CONFINED", column_core="CONFINED"))))
    (folder / "Nonlinear_RC_Config.json").write_text(json.dumps(CONFIG))
    found = {(g, i): v for g, i, v in rq.model_rows(folder)}
    assert found["Dampers", "Number"] == "20" and "5,200" in found["Dampers", "Damping constant Cd"] and "0.4" in found["Dampers", "Exponent"]
    assert found["Braces", "Number"] == "none in M2"
    assert found["Analysis", "Time step"] == "0.0025 s" and found["Analysis", "Inherent damping"] == "2.5 %"
    assert "confined" in found["Concrete", "Beams and columns"].lower() and found["Files", "Model"] == "a" * 12
    (folder / "Inputs.json").write_text(json.dumps(dict(layout="M0", devices=[], plan=dict(modes=96, limit_state="ULS", beam_core="CONFINED", column_core="CONFINED"))))
    assert ("Dampers", "Number") in {(g, i) for g, i, v in rq.model_rows(folder) if v == "none in M0"}


def test_the_number_of_braces_belongs_to_the_layout():
    assert {k: rq.braces(k) for k in ("M0", "M1", "M2", "M3", "M4", "M5", "M6")} == dict(M0=0, M1=20, M2=0, M3=56, M4=36, M5=112, M6=72)


def test_the_strength_table_gives_plain_and_confined_values():
    found = {i: v for _, i, v in rq.strength_rows()}
    assert "36" in found["Columns 1300 × 1300"] and "56.4 to 62.6" in found["Columns 1300 × 1300"]


def test_results_of_published_runs_are_read_by_run(tmp_path):
    page = tmp_path / "001_M0_Chi-Chi_YX"
    page.mkdir()
    (page / "Values.json").write_text(json.dumps(dict(layout="M0", event="Chi-Chi", direction="YX", part=1, highest_use=.61, highest_check="drift", above=[])))
    (tmp_path / "002_broken").mkdir()
    assert rq.published(tmp_path)["M0", "Chi-Chi", "YX", 1]["highest_use"] == .61


def test_the_record_is_drawn_from_lows_and_highs():
    assert rq.envelope([0., 1., -2., 3., 0., -1.], 3) == [(0., 1.), (-2., 3.), (-1., 0.)]
    assert rq.envelope([], 5) == []


def test_a_waiting_run_shows_the_record_its_queue_will_use(tmp_path):
    """A waiting run has no files yet. On 2 January 2027 the form said that its record is not on the PC, although all 16 were there."""
    data = tmp_path / "records"
    data.mkdir()
    pair = [dict(source_filename=f"Matched_{c}.txt", matched_sha256=sha256(f"0.0 {k}.5\n".encode()).hexdigest()) for k, c in enumerate("BA")]
    for k, x in enumerate(pair):
        (data / x["source_filename"]).write_bytes(f"0.0 {k}.5\n".encode())
    queue = tmp_path / "queue"
    waiting = dict(ROWS[0], state="WAITING", name="OutriggerBeamsT3_M0_Hector-Mine_YX_ULS_1", event="Hector Mine")
    assert rq.record_files(queue, waiting, pair) is None                      # nothing names a folder yet
    _write(queue / "Runs/a/a/Nonlinear_RC_Config.json", dict(x_path=str(tmp_path / "moved" / "Matched_B.txt")))
    _write(queue / "Runs/b/b/Nonlinear_RC_Config.json", dict(x_path=str(data / "Matched_other.txt")))
    found = rq.record_files(queue, waiting, pair)
    assert [x.name for x in found] == ["Matched_B.txt", "Matched_A.txt"]
    (data / "Matched_A.txt").write_bytes(b"0.0 9.9\n")
    assert rq.record_files(queue, waiting, pair) is None                      # another record is never drawn under this name


def _waiting_pair(outputs, monkeypatch, way="YX", part=1):
    from tools.verify_matched_waveforms import CHECKOUT_COMPONENT_FILENAMES, CHECKOUT_EVENT_FOLDERS

    records, paths = rq.register_rows(), {}
    event = "Hector Mine"
    monkeypatch.setattr(rq, "RECORDS", outputs / "matched")
    for component, sign in (("A", 1), ("B", -1)):
        path = rq.RECORDS / CHECKOUT_EVENT_FOLDERS[event] / CHECKOUT_COMPONENT_FILENAMES[component]
        path.parent.mkdir(parents=True, exist_ok=True)
        samples = "".join(f"{i / 100:.2f} {sign if i == 701 else 0}\n" for i in range(4530))
        path.write_text("Time Series matched accelerogram\nTime Step: 0.01 s\nTime(sec) Acc(g)\n" + samples)
        paths[component] = path
        records[event, component].update(matched_sha256=sha256(path.read_bytes()).hexdigest(), matched_pga_g="1")
    monkeypatch.setattr(rq, "register_rows", lambda: records)
    start, length = rq.peak_window.pieces(event, way)[part - 1]
    picked = row("M6", event, way, "WAITING", part, length)
    picked["name"] = f"OutriggerBeamsT3_M6_Hector-Mine_{way}_ULS_{part}"
    plan = dict(event=event, orientation=way, peak_part=part, start_s=start, duration_s=length, level="NONLINEAR_RC", limit_state="ULS")
    x, y = rq._pair(event, way)
    job = dict(id=picked["name"].replace("OutriggerBeamsT3_", "L5R40_"), layout="M6", study="L5R40", plan=plan,
               source_x_sha256=x["matched_sha256"], source_y_sha256=y["matched_sha256"])
    matrix = outputs / "Study42/Trials/Matrix.json"
    _write(matrix, [job])
    return picked, matrix, job, paths


@pytest.mark.parametrize("way,part,sign", [("YX", 1, -1), ("YX", 2, -1), ("XY", 2, 1)])
def test_waiting_preview_reads_registered_axes_without_preparing_a_run(tmp_path, monkeypatch, way, part, sign):
    picked, _, _, _ = _waiting_pair(tmp_path, monkeypatch, way, part)
    x, y = rq._waveforms(tmp_path, picked, rq._pair("Hector Mine", way))
    assert len(x) == len(y) == 4530
    assert (x[701], y[701]) == (sign, -sign)
    assert not (tmp_path / rq.QUEUE).exists()


def test_waiting_drawing_shows_both_components_and_only_the_planned_band(tmp_path, monkeypatch):
    from unittest.mock import Mock

    picked, _, _, _ = _waiting_pair(tmp_path, monkeypatch, part=2)
    tab = Mock(outputs=tmp_path, live={picked["name"]: {"Time s": "1 / 5"}})
    tab.focus.return_value = picked
    tab.canvas.winfo_width.return_value = 740
    tab.canvas.winfo_height.return_value = 240
    rq.RunQueue.draw(tab)
    labels = [c.kwargs["text"] for c in tab.canvas.create_text.call_args_list]
    assert "Part 2" in labels[0] and "Planned interval 27.87 to 32.87 s" in labels[0]
    tab.canvas.create_rectangle.assert_called_once()
    traces = [c.args for c in tab.canvas.create_line.call_args_list if c.kwargs["fill"] == "#15576b"]
    assert any(line[1] < 120 for line in traces) and any(line[1] > 120 for line in traces)


def test_preview_rejects_wrong_jobs_stale_records_and_fallback_for_started_runs(tmp_path, monkeypatch):
    picked, matrix, job, paths = _waiting_pair(tmp_path, monkeypatch)
    pair = rq._pair("Hector Mine", "YX")
    for invalid in ([job, job], [dict(job, study="wrong")], [dict(job, source_x_sha256=job["source_y_sha256"])],
                    [dict(job, plan=dict(job["plan"], peak_part=2))]):
        _write(matrix, invalid)
        with pytest.raises(ValueError):
            rq._waveforms(tmp_path, picked, pair)
    _write(matrix, [job])
    assert rq._waveforms(tmp_path, picked, pair)
    with pytest.raises(ValueError):
        rq._waveforms(tmp_path, dict(picked, state="RUNNING"), pair)
    paths["B"].write_bytes(paths["A"].read_bytes())
    with pytest.raises(ValueError):
        rq._waveforms(tmp_path, picked, pair)


def test_preview_cache_rechecks_bytes_when_windows_timestamps_repeat(tmp_path, monkeypatch):
    from components.ui import trial_sizes
    picked, matrix, job, paths = _waiting_pair(tmp_path, monkeypatch)
    pair = rq._pair("Hector Mine", "YX")
    monkeypatch.setattr(trial_sizes, "_stamp", lambda path: (100, 42, 42))
    assert rq._waveforms(tmp_path, picked, pair)
    _write(matrix, [dict(job, plan=dict(job["plan"], peak_part=2))])
    with pytest.raises(ValueError):
        rq._waveforms(tmp_path, picked, pair)
    _write(matrix, [job])
    assert rq._waveforms(tmp_path, picked, pair)
    paths["B"].write_bytes(paths["A"].read_bytes())
    with pytest.raises(ValueError):
        rq._waveforms(tmp_path, picked, pair)


def test_the_tab_fills_and_its_buttons_write_the_order(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    try:
        place = tmp_path / rq.QUEUE
        place.mkdir(parents=True)
        (place / "Queue.json").write_text(json.dumps(dict(runs=ROWS)))
        tab = rq.RunQueue(ttk.Notebook(root), tmp_path)
        tab.update({})
        assert len(tab.table.get_children()) == 6
        tab.table.selection_set("S_M4_Kobe_XY_1")
        tab.shift("first")
        assert run_order.read(place)["order"][:2] == ["S_M4_Kobe_XY_1", "S_M2_Chi-Chi_YX_1"]
        tab.table.selection_set("S_M4_Kobe_XY_1")
        tab.remove(sure=lambda text: True)
        assert run_order.read(place)["removed"] == ["S_M4_Kobe_XY_1"]
        tab.table.selection_set("S_M0_Chi-Chi_YX_1")
        tab.start_selected()
        assert "finished" in tab.note.cget("text")
        tab.values["Earthquake"].set("Chi-Chi")
        tab.fill()
        assert len(tab.table.get_children()) == 3
        assert set(tab.bar_sets) == {r["name"] for r in ROWS}
        monkeypatch.setattr(rq, "bars", lambda root, r: "latest" if r["layout"] == "M1" else "earlier")
        tab.values["Bars"].set("Line bars")
        tab.reload()
        assert [tab.table.item(k)["values"][1] for k in tab.table.get_children()] == ["M1"]
        assert tab.table.set("S_M1_Chi-Chi_YX_1", "Bars") == "Line bars"
    finally:
        root.destroy()


def test_the_seven_runs_from_before_are_listed_as_finished(tmp_path):
    folder = tmp_path / rq.EARLIER / "Runs" / "S_M1_Gorkha_XY_ULS_1"
    folder.mkdir(parents=True)
    plan = dict(event="Gorkha", orientation="XY", peak_part=1, duration_s=7.5)
    (folder / "Identity.json").write_text(json.dumps(dict(job=dict(id=folder.name, layout="M1", plan=plan))))
    assert rq.finished_before(tmp_path) == []                                 # no result yet
    (folder / "Finished.json").write_text("{}")
    r, = rq.finished_before(tmp_path)
    assert (r["name"], r["layout"], r["event"], r["orientation"], r["part"], r["length_s"], r["state"]) == (folder.name, "M1", "Gorkha", "XY", 1, 7.5, "DONE")
    assert r["root"] == tmp_path / rq.EARLIER


def test_the_highest_use_and_the_checks_over_the_limit_come_from_the_member_check(tmp_path):
    (tmp_path / "Checks.csv").write_text("run,layout,event,direction,part,member,compared,check,use,storey,place\n"
                                         "a,M1,Gorkha,XY,1,Beams,Shear,beam_shear_expected,0.77,5,287\na,M1,Gorkha,XY,1,Braces,Shortening,brace_shortening,1.04,13,7\n"
                                         "b,M2,Kobe,YX,1,Beams,Shear,beam_shear_expected,0.6,5,287\n", encoding="utf-8")
    found = rq.checks(tmp_path / "Checks.csv")
    assert found["M1", "Gorkha", "XY", 1] == dict(highest_use=1.04, highest_check="Braces: Shortening", deciding="brace_shortening", above=["Braces: Shortening"])
    assert found["M2", "Kobe", "YX", 1]["above"] == [] and rq.checks(tmp_path / "none.csv") == {}


def test_the_drift_of_a_finished_run_comes_from_the_results_and_needs_no_published_page(tmp_path):
    (tmp_path / "Checks.csv").write_text("run,layout,event,direction,part,member,compared,check,use,storey,place\n"
                                         "a,M0,Loma Prieta,XY,1,Beams,Shear,beam_shear,0.75,2,1\n", encoding="utf-8")
    (tmp_path / "Response.csv").write_text("run,layout,event,direction,part,drift_X_percent,drift_Y_percent\n"
                                           "a,M0,Loma Prieta,XY,1,0.8101,0.9402\nb,M1,Kobe,YX,2,0.5,0.6\n", encoding="utf-8-sig")
    found = rq.checks(tmp_path / "Checks.csv")
    assert (found["M0", "Loma Prieta", "XY", 1]["drift_X_percent"], found["M0", "Loma Prieta", "XY", 1]["drift_Y_percent"]) == (.8101, .9402)
    assert set(found) == {("M0", "Loma Prieta", "XY", 1)}                     # a run without member checks gets no half-filled row


def test_selected_run_review_keeps_the_verdict_and_only_names_its_own_cover(monkeypatch):
    selected = row("M1", "Gorkha", "XY", "DONE", length=7.5)
    saved = dict(run=selected["name"], bars="earlier", length_s="7.5", layout="M1", event="Gorkha", direction="XY", part="1")
    done = dict(highest_use=.77, highest_check="Beams", deciding="beam_shear_expected", above=[], _response=saved)
    monkeypatch.setattr(rq.size_results, "_review_index", lambda stamp: {})
    monkeypatch.setattr(rq.size_results, "_review_notice", lambda rows, index: "Beam 287" if rows == [saved] else "unknown")
    text, colour = rq._queue_meaning(selected, done, "earlier")
    assert "PASS" in text and "Beam 287" in text and colour == "#865600"
    text, colour = rq._queue_meaning(selected, dict(done, highest_use=1.03, above=["beam"]), "earlier")
    assert "FAIL" in text and "Beam 287" in text and colour == rq.size_results.RED
    for bad in (dict(selected, name="wrong"), dict(selected, part=2), dict(selected, length_s=6.)):
        assert "Beam 287" not in rq._queue_meaning(bad, done, "earlier")[0]
    assert "Beam 287" not in rq._queue_meaning(selected, done, "latest")[0]
    assert rq._queue_meaning(dict(selected, state="WAITING"), done, "earlier")[0] == ""


def test_the_deciding_check_is_explained_with_its_own_value():
    words = rq.explained(dict(highest_use=.79, highest_check="Dampers: Force against the rating", deciding="damper_force", above=[]))
    assert words.startswith("Dampers: Force against the rating = 0.79. PASS, because 79 % of the limit is reached.") and "3,000 kN" in words
    over = rq.explained(dict(highest_use=1.04, highest_check="Braces: Shortening", deciding="brace_shortening", above=["Braces: Shortening"]))
    assert over.startswith("Braces: Shortening = 1.04. FAIL, because 104 % of the limit is reached.")
    edge = rq.explained(dict(highest_use=1.00004, highest_check="Beams: Shear", deciding="beam_shear_expected"))
    assert edge.startswith("Beams: Shear = 1.00004. FAIL, because 100.004 % of the limit is reached.")
    assert rq.explained(dict(highest_use="", highest_check="Incomplete checks", deciding="")) == ""
    assert rq.explained({}) == "" and rq.explained(dict(highest_use=.61, highest_check="drift")) == ""        # a page alone names no check of the list


def test_the_deciding_check_has_the_same_short_name_as_in_the_other_tabs(tmp_path):
    (tmp_path / "Checks.csv").write_text("run,layout,event,direction,part,member,compared,check,use,storey,place\n"
                                         "a,M2,Kobe,YX,1,Dampers,\"Force over the rating, with margins\",damper_force,0.79,13,Y\n", encoding="utf-8")
    found = rq.checks(tmp_path / "Checks.csv")["M2", "Kobe", "YX", 1]
    assert (found["highest_check"], found["deciding"]) == ("Dampers: Force against the rating", "damper_force")


def test_the_maximum_is_selected_before_rounding(tmp_path):
    f = tmp_path / "Checks.csv"
    header = "layout,event,direction,part,member,compared,use\n"
    f.write_text(header + "M0,Kobe,YX,1,Beams,Shear,0.8746\nM0,Kobe,YX,1,Columns,Shear,0.8731\n")
    assert rq.checks(f)["M0", "Kobe", "YX", 1]["highest_check"] == "Beams: Shear"
    f.write_text(header + "M0,Kobe,YX,1,Beams,Shear,1.00004\n")
    assert rq.checks(f)["M0", "Kobe", "YX", 1]["highest_use"] == 1.00004
    f.write_text(header + "M0,Kobe,YX,1,Beams,Shear,nan\n")
    assert rq.checks(f)["M0", "Kobe", "YX", 1]["highest_check"] == "Incomplete checks"


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value).encode()
    path.write_bytes(data)
    return sha256(data).hexdigest()


def _selected(root, state="DONE", earlier=False, way="YX"):
    run = f"M0_Chi-Chi_{way}_ULS_1"
    name = "OutriggerBeamsT3_" + run
    row = dict(ROWS[0], state=state, name=name, orientation=way)
    folder = root / ("Prepared" if state == "WAITING" else "Runs") / name / run
    plan = dict(event="Chi-Chi", orientation=way, peak_part=1, duration_s=4., limit_state="ULS", level="NONLINEAR_RC")
    case = dict(model_sha256="m" * 64, config_sha256="c" * 64)
    setup = dict(study="OutriggerBeamsT3", cases={"M0": case}, frame_sha256="frame", table_sha256="first")
    first = _write(root / "Setup.json", setup)
    latest = _write(root / "Line_Bars/Setup.json", dict(setup, table_sha256="second"))
    card = dict(case, layout="M0", plan=plan)
    inputs = _write(folder / "Inputs.json", card)
    config = dict(expected_reinforcement_sha256="a" * 64, expected_model_sha256=case["model_sha256"])
    _write(folder / "Nonlinear_RC_Config.json", config)
    job = dict(card, id=name, study=setup["study"], frame_sha256="frame", design_table_sha256="first" if earlier else "second")
    identity = _write(folder.parent / "Identity.json", dict(job=job, config=config,
                      binding=dict(case, job=name, inputs_sha256=inputs), inputs_sha256=inputs, setup_sha256=first if earlier else latest))
    if state == "DONE":
        _write(folder.parent / "Finished.json", dict(run=run, identity_sha256=identity))
    return row, folder


def test_every_run_names_its_bars(tmp_path):
    root = tmp_path / rq.QUEUE
    old, folder = _selected(root, earlier=True)
    new, _ = _selected(root, "RUNNING", way="XY")
    assert rq.bars(root, old) == "earlier" and rq.bars(root, new) == "latest"
    assert rq.data_folder(root, old) == folder
    assert rq.data_folder(root, dict(old, orientation="XY")) is None
    _write(folder.parent / "Identity.json", dict(setup_sha256="0" * 64))
    assert rq.bars(root, old) == "unverified" and rq.data_folder(root, old) is None
    assert list(rq.COLUMNS)[6:8] == ["State", "Bars"]


def test_a_run_without_files_yet_takes_the_latest_bars_at_its_start(tmp_path):
    """The queue prepares a run just before its start, with nonlinear_run.bar_folder. 98 waiting runs had no files on 2 January 2027 and were called unverified."""
    waiting = dict(ROWS[0], state="WAITING", name="OutriggerBeamsT3_M0_Hector-Mine_YX_ULS_1", event="Hector Mine")
    _write(tmp_path / "Setup.json", {})
    assert rq.bars(tmp_path, waiting) == "earlier"                            # only the first set exists
    _write(tmp_path / "Line_Bars/Setup.json", {})
    assert rq.bars(tmp_path, waiting) == "latest" and rq.bars(tmp_path, dict(waiting, state="REMOVED")) == "latest"
    planned = rq.planned_rows()
    assert any(x[0] == "Concrete" and "confined" in x[2] for x in planned) and "unverified" not in str(planned)
    assert "just before the start" in str(planned)
    assert rq.bars(tmp_path, dict(waiting, state="RUNNING")) == "unverified"  # a started run must show its own files
    (tmp_path / "Prepared" / waiting["name"]).mkdir(parents=True)
    (tmp_path / "Prepared" / waiting["name"] / "Identity.json").write_text("{}")
    assert rq.bars(tmp_path, waiting) == "unverified"                         # files that do not fit are still named


def test_preparation_requires_this_run_and_current_setup(tmp_path):
    waiting, folder = _selected(tmp_path, "WAITING", earlier=True)
    assert rq.data_folder(tmp_path, waiting) is None
    assert rq.bars(tmp_path, waiting) == "unverified"
    _selected(tmp_path, "WAITING")
    assert rq.bars(tmp_path, waiting) == "latest"
    assert rq.data_folder(tmp_path, waiting) == folder
    assert "Planned inputs only" in str(rq.recorded_strengths(folder, waiting))
    assert rq.data_folder(tmp_path, dict(waiting, state="RUNNING")) is None
    assert rq.data_folder(tmp_path, dict(waiting, orientation="XY", name=waiting["name"].replace("YX", "XY"))) is None
    _write(tmp_path / "Line_Bars/Setup.json", {})
    assert rq.data_folder(tmp_path, waiting) is None


@pytest.mark.parametrize("file", ["Finished.json", "Inputs.json", "Nonlinear_RC_Config.json"])
def test_changed_inputs_cannot_label_selected_run(tmp_path, file):
    selected, folder = _selected(tmp_path)
    _write((folder.parent if file == "Finished.json" else folder) / file, {})
    assert rq.data_folder(tmp_path, selected) is None


def test_unknown_setup_cannot_be_called_earlier_after_a_refresh(tmp_path):
    selected, folder = _selected(tmp_path, "RUNNING")
    assert rq.bars(tmp_path, selected) == "latest"
    _write(tmp_path / "Line_Bars/Setup.json", {"changed": True})
    assert rq.bars(tmp_path, selected) == "unverified"
    assert rq.data_folder(tmp_path, selected) is None
    assert "unverified" in str(rq.recorded_strengths(folder, selected))


def test_concrete_uses_this_runs_recorded_cores_and_strains_only(tmp_path):
    selected, folder = _selected(tmp_path, earlier=True)
    path = folder / "NONLINEAR_RC/YX/Designed_Reinforcement_In_Model.json"
    beam = dict(kind="BEAM", width_mm=950, depth_mm=1150, fck_MPa=45, fco_MPa=36,
                core_confined=True, fcc_MPa=48.447, eps_cc=.003, eps_cu=.00788)
    rows = [beam, dict(beam, fcc_MPa=59.304, eps_cu=.01174), dict(beam, kind="COLUMN", width_mm=1300, depth_mm=1300),
            dict(kind="WALL_END_ZONE", fcc_MPa=51.4, eps_cc=.003, eps_cu=.009), dict(kind="WALL_WEB")]
    _write(path, dict(design_sha256="a" * 64, layouts=rows))
    values = {key: value for _, key, value in rq.recorded_strengths(folder, selected)}
    assert "48.4 to 59.3 MPa" in values["Beams 950 × 1150"]
    assert "0.0079 to 0.0117" in values["Beams 950 × 1150"]
    assert "51.4" in values["Wall ends"] and "unconfined" in values["Wall webs"]
    _write(path, dict(design_sha256="0" * 64, layouts=rows, changed=True))
    assert "unverified" in str(rq.recorded_strengths(folder, selected))
    _write(path, dict(design_sha256="a" * 64, layouts=[dict(beam, eps_cu=.001), *rows[1:]]))
    assert "unverified" in str(rq.recorded_strengths(folder, selected))


def test_two_runs_of_the_same_layout_do_not_share_cached_sizes(tmp_path, monkeypatch):
    from concurrent.futures import Future
    from types import SimpleNamespace

    def submit(fn, folder, outputs):
        future = Future()
        future.set_result(fn(folder, outputs))
        return future

    panel = SimpleNamespace(pool=SimpleNamespace(submit=submit), outputs=tmp_path, sizes={})
    monkeypatch.setattr(rq, "_size_summary", lambda folder, outputs: [("Beam", folder.name, "13", 28)])
    for way in ("XY", "YX"):
        selected, folder = _selected(tmp_path, way=way)
        for name in ("Reinforcement_Design.json", "Coupling_Beam_Strength.json"):
            _write(folder / name, {})
        assert way in rq.RunQueue.size_rows(panel, selected, folder)[0][2]


def _proof(tmp_path, state="RUNNING"):
    """A finished run of the queue, and the same interval solved again with the paired bars in the folder Proof."""
    root = tmp_path / rq.QUEUE
    old, folder = _selected(root)
    setup = json.loads((root / "Setup.json").read_bytes())
    third = _write(root / "Pair_Bars/Setup.json", dict(setup, table_sha256="third", events=["Kobe"]))
    again = root / "Proof/Runs" / old["name"] / folder.name
    for name in ("Inputs.json", "Nonlinear_RC_Config.json"):
        _write(again / name, json.loads((folder / name).read_bytes()))
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    identity["job"]["design_table_sha256"], identity["setup_sha256"] = "third", third
    mine = _write(again.parent / "Identity.json", identity)
    if state == "DONE":
        _write(again.parent / "Finished.json", dict(run=folder.name, identity_sha256=mine))
    (root / "Logs").mkdir(exist_ok=True)
    (root / f"Logs/Proof_{old['name']}.log").write_text("[EXPLORATORY PROGRESS] XY: t=1.000/4.000s | wall=300.0s\n[EXPLORATORY PROGRESS] XY: t=2.000/4.000s | wall=600.0s\n")
    return root, old, again


def test_a_proof_run_beside_the_queue_is_listed_with_its_bars(tmp_path):
    """M5 Northridge XY was solved again on 2 January 2027 with other bars, and the list did not show it. [REF docs/validation/20270102_PAIR_BARS/README.md]"""
    root, old, again = _proof(tmp_path)
    found, = rq.proof_runs(root)
    assert found["name"] == "Proof_" + old["name"] and (found["state"], found["layout"], found["place"]) == ("RUNNING", "M0", "")
    assert rq.bars(root, found) == "paired" and rq.bars(root, old) == "latest"
    assert rq.data_folder(root, found) == again
    assert rq.time_left(root, found["name"]) == pytest.approx(rq.PACE_H * 4 - 600 / 3600)
    assert rq.proof_runs(tmp_path) == []
    assert rq.proof_runs(_proof(tmp_path / "b", "DONE")[0])[0]["state"] == "DONE"


def test_a_proof_run_takes_no_result_and_no_place_of_the_queue(tmp_path):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    window.withdraw()
    try:
        root, old, _ = _proof(tmp_path, "DONE")
        (root / "Queue.json").write_text(json.dumps(dict(runs=[dict(old, length_s=4.)])))
        tab = rq.RunQueue(ttk.Notebook(window), tmp_path)
        tab.pages = {}
        tab.reload()
        tab.pages = {("M0", "Chi-Chi", "YX", 1): dict(highest_use="0.68", highest_check="shear")}
        cells = {r["name"]: tab.cells(r)[0] for r in tab.rows}
        use = list(rq.COLUMNS).index("Highest use")
        assert cells[old["name"]][use] == "0.68" and cells["Proof_" + old["name"]][use] == ""
        assert "again" in cells["Proof_" + old["name"]][use + 1]
        assert [r["name"] for r in tab._queued()] == [old["name"]]
    finally:
        window.destroy()


def test_pause_finds_a_proof_run(tmp_path):
    (tmp_path / "Proof/Runs/S_1/M5_a/Control").mkdir(parents=True)
    assert run_order.control(tmp_path, "Proof_S_1") == tmp_path / "Proof/Runs/S_1/M5_a/Control"
    assert run_order.control(tmp_path, "S_1") is None
