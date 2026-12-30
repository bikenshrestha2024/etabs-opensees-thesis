"""Layout of the nonlinear run form. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
import json
import time
import tkinter as tk
from collections import defaultdict
from pathlib import Path
from tkinter import messagebox, ttk
from types import SimpleNamespace

import pytest

from components.ui import studio_damped_nltha as studio


def _window():
    """Tcl sometimes fails to open a second window in one process, so try again before a skip."""
    for _ in range(5):
        try:
            return tk.Tk()
        except tk.TclError:
            time.sleep(.2)
    pytest.skip("no display")


@pytest.mark.parametrize("study", ["OutriggerBeamsT1", "OutriggerBeamsT2"])
def test_trial_studio_has_power_and_monitor_without_p36_dashboard(tmp_path, study, monkeypatch):
    from components.ui import studio_hibernate, trial_runs, queue_pace
    win = _window()
    try:
        win.withdraw()
        root = tmp_path / "outputs" / study / "Cases" / "M5"
        root.mkdir(parents=True)
        config = root / "Config.json"
        config.write_text(json.dumps({"member_scope": {"study": study},
                                      "outrigger_layout": {"variant": "M5", "damped": False}}))
        monkeypatch.setattr(queue_pace, "banner", lambda *_: pytest.fail("wrong queue"))
        monkeypatch.setattr(studio_hibernate, "_hibernate_exe", lambda: "simulated")
        opened = []
        monkeypatch.setattr(trial_runs, "monitor", lambda parent, outputs, *, selected: opened.append((outputs, selected)))
        tab = ttk.Frame(win)
        studio.build_tab(tab, SimpleNamespace(root=root, config_path=config, model_path=config,
                                              model_sha256="0" * 64), dict, lambda action: action)
        bar = tab.nametowidget("timing")
        buttons = {b.cget("text"): b for b in bar.winfo_children() if isinstance(b, ttk.Button)}
        assert "Hibernate PC…" in buttons
        buttons["Live trials & sizes"].invoke()
        assert opened == [((tmp_path / "outputs").resolve(), None)]
    finally:
        win.destroy()


def test_no_two_fields_share_a_place(tmp_path):
    window = _window()
    try:
        window.withdraw()
        root = tmp_path / "Study" / "M1"
        root.mkdir(parents=True)
        config = root / "Config.json"
        config.write_text(json.dumps({"outrigger_layout": {"variant": "M1", "damped": False}}), encoding="utf-8")
        tab = ttk.Frame(window)
        studio.build_tab(tab, SimpleNamespace(root=root, config_path=config, model_path=config, model_sha256="0" * 64), dict, lambda action: action)
        def below(widget):
            for child in widget.winfo_children():
                yield child
                yield from below(child)

        window.update_idletasks()
        sections = {w.cget("text"): w for w in below(tab) if isinstance(w, ttk.LabelFrame)}
        book, = [w for w in below(tab) if isinstance(w, ttk.Notebook)]
        titles = [*sections, *(book.tab(t, "text").strip() for t in book.tabs())]
        assert sorted(int(t.split()[0]) for t in titles if t[0].isdigit()) == list(range(1, 12)) and set(studio.SECTIONS) <= set(sections)
        assert book.tab(0, "text").strip() == "5   Progress and peaks" and "Sizes and strengths" in book.tab(1, "text")
        for title in studio.SECTIONS:
            places = defaultdict(list)
            for widget in sections[title].winfo_children():
                info = widget.grid_info()
                for row in range(info["row"], info["row"] + info["rowspan"]):
                    for column in range(info["column"], info["column"] + info["columnspan"]):
                        places[row, column].append(str(widget))
            assert {k: v for k, v in places.items() if len(v) > 1} == {}, title
        selector, = [w for w in sections["2   Concrete model"].winfo_children() if isinstance(w, ttk.Combobox) and "D80_FIT" in w.cget("values")]
        assert selector.get() == "TESTED"
        buttons = {title: [b.cget("text") for b in frame.winfo_children() if isinstance(b, ttk.Button)] for title, frame in sections.items()}
        assert buttons["7   Run"] == ["Start all", "Pause all", "Resume all", "Stop all"]
        assert buttons["8   Selected run"][:3] == ["Start selected", "Pause selected", "Resume selected"]
        assert buttons["9   Queue order"] == ["Move to front", "Move up", "Move down", "Move last", "Remove"]
        assert {"Same bars M0–M6", "Elastic member check"} <= set(buttons["10   All layouts"])
        assert max(f.winfo_reqwidth() for f in tab.winfo_children()) <= 1100       # no button is cut off on a small screen
    finally:
        window.destroy()


def test_start_selected_repeats_a_stopped_run_and_leaves_a_working_one_alone(tmp_path, monkeypatch):
    window = _window()
    root = tmp_path / "Study" / "M2"
    root.mkdir(parents=True)
    config = root / "Config.json"
    config.write_text(json.dumps({"outrigger_layout": {"variant": "M2", "damped": True}}), encoding="utf-8")
    plan = studio.runner.make_plan(event="Loma Prieta", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", peak_window=True)
    run = lambda name, status: dict(folder=tmp_path / name, card=dict(plan=dict(plan, start_s=4.355, duration_s=5.5)), result=dict(status=status))
    stopped, working = run("M2_1", "STOPPED BY USER"), run("M2_2", "RUNNING")
    runs, started, said = [stopped], [], []
    monkeypatch.setattr(studio.runner, "saved_runs", lambda root, digest: list(runs))
    monkeypatch.setattr(studio.run_health, "process_alive", lambda folder: Path(folder).name == "M2_2")
    monkeypatch.setattr(studio, "still_needed", lambda jobs: jobs)
    monkeypatch.setattr(studio, "start_queue", lambda jobs, workers: started.append(jobs))
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    monkeypatch.setattr(messagebox, "showinfo", lambda title, text, **k: said.append(text))
    try:
        window.withdraw()
        tab = ttk.Frame(window)
        studio.build_tab(tab, SimpleNamespace(root=root, config_path=config, model_path=config, model_sha256="0" * 64), dict, lambda action: action)
        window.update_idletasks()

        def below(widget):
            for child in widget.winfo_children():
                yield child
                yield from below(child)

        table, = [w for w in below(tab) if isinstance(w, ttk.Treeview) and "Case" in w["columns"]]
        press, = [w for w in below(tab) if isinstance(w, ttk.Button) and w.cget("text") == "Start selected"]
        table.selection_set(table.get_children()[0])
        press.invoke()
        assert [(j["name"], j["root"], j["plan"]) for j in started[0]] == [("M2", root, plan)]
        runs.append(working)                                                  # the same run works again
        press.invoke()
        assert len(started) == 1 and "M2 Loma Prieta XY already runs again" in said[-1]

        monkeypatch.setattr(studio, "live_queues", lambda parent: [dict(folder=tmp_path, status="RUNNING", workers=4, held=False, jobs=[])])
        start_all, = [w for w in below(tab) if isinstance(w, ttk.Button) and w.cget("text") == "Start all"]
        pairs, = [w for w in below(tab) if isinstance(w, ttk.Treeview) and "Earthquake" in w["columns"]]
        pairs.selection_set(pairs.insert("", "end", values=("Kobe",)))
        start_all.invoke()
        asked = studio.queue_control.asked_first(tmp_path)
        assert len(started) == 1 and asked and all(a["last"] and a["job"]["plan"]["event"] == "Kobe" for a in asked)   # no second queue
    finally:
        window.destroy()


def test_sections_break_the_row_where_the_window_ends():
    assert studio.wrap_rows([350, 420, 230, 230], 1000) == [[0, 1, 2], [3]]
    assert studio.wrap_rows([350, 420, 230, 230], 1300) == [[0, 1, 2, 3]]
    assert studio.wrap_rows([1200, 100], 1000) == [[0], [1]]                      # a part wider than the window stands alone


def test_the_order_buttons_ask_the_working_queue_and_a_block_at_the_top_stays(tmp_path, monkeypatch):
    window = _window()
    root = tmp_path / "Study" / "M0"
    root.mkdir(parents=True)
    config = root / "Config.json"
    config.write_text(json.dumps({"outrigger_layout": {"variant": "M0", "damped": False}}), encoding="utf-8")
    row = lambda event: dict(layout="M0", pair=event, direction="XY", part=1, model_sha256="0" * 64, asked=event, status="WAITING", log="")
    working = dict(folder=tmp_path, status="RUNNING", workers=4, held=False, jobs=[row(e) for e in ("Kobe", "Gorkha", "Landers")])
    handed, answers = [], []
    monkeypatch.setattr(studio.runner, "saved_runs", lambda root, digest: [])
    monkeypatch.setattr(studio, "live_queues", lambda parent: [working])
    monkeypatch.setattr(studio, "take_over", lambda folder: handed.append(folder))
    monkeypatch.setattr(messagebox, "askyesno", lambda title, text, **k: answers.append(text) or True)
    try:
        window.withdraw()
        tab = ttk.Frame(window)
        studio.build_tab(tab, SimpleNamespace(root=root, config_path=config, model_path=config, model_sha256="0" * 64), dict, lambda action: action)
        window.update_idletasks()

        def below(widget):
            for child in widget.winfo_children():
                yield child
                yield from below(child)

        table, = [w for w in below(tab) if isinstance(w, ttk.Treeview) and "Case" in w["columns"]]
        press = {w.cget("text"): w for w in below(tab) if isinstance(w, ttk.Button)}
        asked = lambda: [(r["asked"], r["move"]) for r in studio.queue_control.asked_first(tmp_path)]
        items = table.get_children()
        table.selection_set(items[0], items[2])
        press["Move up"].invoke()
        assert asked() == [("Landers", "up")]                                 # the first one is already at the top
        press["Move down"].invoke()
        assert asked() == [("Kobe", "down")]
        press["Move to front"].invoke()
        assert asked() == [("Landers", "first"), ("Kobe", "first")]           # they keep their order
        press["Remove"].invoke()
        assert asked() == [("Kobe", "remove"), ("Landers", "remove")] and "Gorkha" not in answers[-1] and "Landers" in answers[-1]
        assert not handed
        del working["held"]                                                   # a queue of an older version
        press["Move last"].invoke()
        assert handed == [tmp_path] and asked() == [("Kobe", "last"), ("Landers", "last")] and "older version" in answers[-1]
    finally:
        window.destroy()


def test_the_filters_show_one_earthquake_one_direction_and_what_is_left():
    rows = [("M0", "Loma Prieta", "XY", "ULS", "Interval done"), ("M0", "Loma Prieta", "YX", "ULS", "RUNNING"), ("M1", "Kobe", "XY", "", "WAITING · part 2"),
            ("M1", "Loma Prieta", "XY", "", "WAITING"), ("M2", "Kobe", "YX", "ULS", "STOPPED BY USER"), ("M2", "Loma Prieta", "XY", "ULS", "PAUSED LIVE")]
    kept = lambda **choice: [k for k, row in enumerate(rows) if studio.row_shown(row, **choice)]
    assert kept() == [0, 1, 2, 3, 4, 5]
    assert kept(event="Loma Prieta", direction="XY") == [0, 3, 5]
    assert kept(show="Finished") == [0] and kept(show="Running") == [1, 5] and kept(show="Waiting") == [2, 3]
    assert kept(show="Remaining") == [1, 2, 3, 5] and kept(show="Stopped") == [4]                       # what is left to calculate
    assert kept(layout="M1", event="Kobe", show="Remaining") == [2]


def test_finished_rows_are_grouped_after_the_queue_in_study_order():
    def entry(name, status, pair="Loma Prieta", axis="XY", start=0.):
        return ((name, pair, axis, "ULS", status), None, (start, start+1, 40))
    other = [entry("M3", "RUNNING"), entry("M1", "PAUSED LIVE"), entry("M0", "FAILED"),
             entry("M6", "WAITING · part 1"), entry("M0", "WAITING · part 2")]
    loma = [entry(f"M{k}", "Interval done", axis=axis) for axis in ("XY", "YX") for k in range(7)]
    gorkha = entry("M0", "Full record", "Gorkha", "YX")
    kobe = [entry(f"M{k}", "Interval done", "Kobe", "XY", t) for t in (1.3, 26.5) for k in range(7)]
    shown = [gorkha, *reversed(kobe), other[0], *reversed(loma), *other[1:]]
    assert sorted(shown, key=studio._display_order) == other + loma + [gorkha] + kobe
    assert [r[0][0] for r in shown if r[0][4].startswith("WAITING")] == ["M6", "M0"]


def test_the_table_filters_scrolls_and_shows_a_remark(tmp_path, monkeypatch):
    window = _window()
    root = tmp_path / "Study" / "M0"
    root.mkdir(parents=True)
    config = root / "Config.json"
    config.write_text(json.dumps({"outrigger_layout": {"variant": "M0", "damped": False}}), encoding="utf-8")
    row = lambda event, axis: dict(layout="M0", pair=event, direction=axis, part=1, model_sha256="0" * 64, asked=event, status="WAITING", log="")
    monkeypatch.setattr(studio, "live_queues", lambda parent: [dict(folder=tmp_path, status="RUNNING", workers=4, held=False,
                                                                     jobs=[row(e, a) for e in ("Kobe", "Gorkha") for a in ("XY", "YX")])])
    plan = studio.runner.make_plan(event="Loma Prieta", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", peak_window=True)
    done = tmp_path / "M0_1"
    (done / "NONLINEAR_RC" / "XY").mkdir(parents=True)
    (done / "NONLINEAR_RC" / "XY" / "Member_History_Index.json").write_text(json.dumps(dict(groups=[dict(category="PIER", channels=["V_kN", "V_PLATE_kN"])])))
    monkeypatch.setattr(studio.runner, "saved_runs", lambda root, digest: [dict(folder=done, card=dict(plan=dict(plan, start_s=4.355, duration_s=5.5)), result=dict(status="STOPPED"))])
    try:
        window.geometry("900x700")
        tab = ttk.Frame(window)
        tab.pack(fill="both", expand=True)
        studio.build_tab(tab, SimpleNamespace(root=root, config_path=config, model_path=config, model_sha256="0" * 64), dict, lambda action: action)
        window.update()

        def below(widget):
            for child in widget.winfo_children():
                yield child
                yield from below(child)

        table, = [w for w in below(tab) if isinstance(w, ttk.Treeview) and "Case" in w["columns"]]
        assert "Of record s" not in table["columns"] and len(table.get_children()) == 5
        assert "plate shear only" in table.set(table.get_children()[0], "Remark")
        choose = lambda *options: next(w for w in below(tab) if isinstance(w, ttk.Combobox) and set(options) <= set(w.cget("values")))
        for box, value in ((choose("All earthquakes", "Kobe"), "Kobe"), (choose("Both", "XY", "YX"), "YX")):
            box.set(value)
            window.update()
        assert [table.item(i, "values")[1:3] for i in table.get_children()] == [("Kobe", "YX")]
        press = {w.cget("text"): w for w in below(tab) if isinstance(w, ttk.Button)}
        press["Show all"].invoke()
        assert len(table.get_children()) == 5
        start = table.xview()
        press["▶"].invoke()
        window.update()
        assert start[0] == 0 and start[1] < 1 and table.xview()[0] > 0
        press["◀"].invoke()
        window.update()
        assert table.xview()[0] == 0
        # A refresh moves the same selected run to the end, retaining its folder and remark.
        table.selection_set(table.get_children()[0])
        monkeypatch.setattr(studio.runner, "saved_runs", lambda root, digest: [
            dict(folder=done, card=dict(plan=dict(plan, start_s=4.355, duration_s=5.5)),
                 result=dict(status="COMPLETED_TRUNCATED_TRIAL", accepted_s=5.5))])
        next(w for w in below(tab) if isinstance(w, ttk.Checkbutton) and "attempt" in w.cget("text")).invoke()
        items = table.get_children()
        assert table.selection() == (items[-1],)
        assert table.tag_has("finished") == (items[-1],)
        assert table.set(items[-1], "Status") == "Interval done"
        assert "plate shear only" in table.set(items[-1], "Remark")
        assert not any(table.tag_has("finished", item) for item in items[:-1])
        assert table.tag_configure("finished", "background")
        before = table.selection()
        next(w for w in below(tab) if w.winfo_name() == "jump_finished").invoke()
        assert table.selection() == before
        choose("All runs", "Remaining").set("Remaining")
        assert len(table.get_children()) == 4 and not table.tag_has("finished")
    finally:
        window.destroy()
