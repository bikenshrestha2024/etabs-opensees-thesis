"""The short nonlinear runs with the final sizes (Trial 3) in all layouts. [REF docs/validation/20261231_FINAL_RUNS/README.md]"""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/validation/20261230_OUTRIGGER_BEAMS"))
import nonlinear_publish
import nonlinear_queue
import nonlinear_run
import nonlinear_setup


def test_results_publisher_uses_authenticated_account_and_no_private_email(monkeypatch):
    import results_archive as archive
    from contextlib import nullcontext
    from types import SimpleNamespace

    profile = {"id": 123, "login": "trial-author", "email": "private@example.test"}
    def get(url, **options):
        assert url == "https://api.github.com/user" and options["allow_redirects"] is False
        return SimpleNamespace(status_code=200, json=lambda: profile)
    monkeypatch.setattr(archive, "github", lambda: nullcontext(SimpleNamespace(get=get)))
    assert archive._publisher_identity() == ("trial-author", "123+trial-author@users.noreply.github.com")
    for invalid in ({"id": True}, {"id": -1}, {"id": 123, "login": "invalid\nname"}):
        profile.update(invalid)
        with pytest.raises(ValueError):
            archive._publisher_identity()

EVENTS = {"Gorkha": (1, 1), "Landers": (1, 1), "Northridge": (1, 1), "Kobe": (2, 1), "Kocaeli": (1, 1), "Chi-Chi": (1, 1), "Hector Mine": (2, 2), "Loma Prieta": (1, 1)}      # intervals in XY and YX


@pytest.fixture
def final(monkeypatch):
    for module, names in ((nonlinear_setup, ("STUDY", "BASE")), (nonlinear_run, ("STUDY", "BASE")), (nonlinear_publish, ("RESULTS", "REPORTS", "BUILDING", "NOTES", "MARK"))):
        for name in names:
            monkeypatch.setattr(module, name, getattr(module, name))
    nonlinear_publish.use_final()


def matrix():
    return [dict(id=f"L5R40_M{i}_{event.replace(' ', '-')}_{order}_ULS_{part}", layout=f"M{i}", study="L5R40", plan=dict(event=event, peak_part=part, start_s=1., duration_s=5.))
            for event, counts in EVENTS.items() for order, count in zip(("XY", "YX"), counts) for part in range(1, count + 1) for i in range(7)]


def test_partial_final_set_exports_only_after_its_page(final, monkeypatch, tmp_path):
    from components.nonlinear_time_history import run_page, set_report
    from components.validation import report_folder

    calls = []
    results = tmp_path / nonlinear_publish.RESULTS
    (tmp_path / "REPORTS").mkdir()
    (tmp_path / "REPORTS/INDEX.csv").touch()
    for fn in ("agree", "write", "write_list"):
        monkeypatch.setattr(run_page, fn, lambda *a, **kw: None)
    monkeypatch.setattr(nonlinear_publish, "bar_note", lambda *a: "new")
    monkeypatch.setattr(set_report, "load", lambda *a, **kw: dict(event="Northridge", complete=["YX"], finished=11, total=14))
    monkeypatch.setattr(set_report, "write_page", lambda *a, **kw: calls.append("page"))
    monkeypatch.setattr(set_report, "write_office", lambda found, target, page, **kw: [target / f"set.{ext}" for ext in ("xlsx", "docx")])
    monkeypatch.setattr(report_folder, "add_file", lambda root, file, **kw: calls.append((file, kw["report"])))
    nonlinear_publish.write_pages(tmp_path, results, [], dict(event="Northridge", orientation="XY"),
                                  "025_M3_Northridge_XY", {"folder": tmp_path / "Runs/x/y"}, [], None, [])
    assert calls[0] == "page" and len(calls) == 3
    assert all("Northridge" in title and "11 of 14" in title for _, title in calls[1:])


def test_final_runs_finish_both_directions_of_one_earthquake_first(final):
    """The user asked on 1 January 2027 for YX and XY of the same earthquake together, so that a set is complete early."""
    rows = nonlinear_queue.rows_of(matrix())
    sets = list(dict.fromkeys((r["event"], r["orientation"]) for r in rows))
    assert sets == [(e, o) for e in ("Chi-Chi", "Northridge", "Hector Mine", "Kobe", "Landers", "Gorkha", "Loma Prieta", "Kocaeli") for o in ("YX", "XY")]
    assert [r["layout"] for r in rows[:7]] == [f"M{i}" for i in range(7)]
    hector = [(r["orientation"], r["part"]) for r in rows if r["event"] == "Hector Mine"]
    assert hector == [("YX", 1)] * 7 + [("YX", 2)] * 7 + [("XY", 1)] * 7 + [("XY", 2)] * 7


def test_the_seven_finished_runs_are_not_repeated(final):
    rows = nonlinear_queue.rows_of(matrix())
    names = {nonlinear_queue.run_name(r) for r in rows}
    assert len(rows) == len(names) == 133 - 7 and sum(r["orientation"] == "YX" for r in rows) == 63
    assert not names & {"OutriggerBeamsT3_M0_Loma-Prieta_XY_ULS_1", "OutriggerBeamsT3_M4_Loma-Prieta_XY_ULS_1", "OutriggerBeamsT3_M2_Kocaeli_XY_ULS_1",
                        *(f"OutriggerBeamsT3_M{i}_Gorkha_XY_ULS_1" for i in (1, 3, 5, 6))}
    assert "OutriggerBeamsT3_M1_Loma-Prieta_XY_ULS_1" in names


def test_trial_1_keeps_its_own_list():
    assert nonlinear_queue.rows_of(matrix()) == nonlinear_queue.ordered(matrix()) and nonlinear_run.STUDY == "OutriggerBeamsT1"


def test_a_folder_with_its_own_solver_code_uses_it(final, tmp_path):
    root = tmp_path / nonlinear_run.BASE / nonlinear_setup.ALL
    row = nonlinear_queue.rows_of(matrix())[0]
    assert nonlinear_queue.command(tmp_path, root, row, "a.log")[1]["cwd"] == root.parent / "Engine"
    (root / "Engine").mkdir(parents=True)
    assert nonlinear_queue.command(tmp_path, root, row, "a.log")[1]["cwd"] == root / "Engine"


def test_the_adapter_reads_the_solver_code_beside_it(final):
    source = nonlinear_setup.ROOT / "docs/validation/20261229_REVIEW42/Adapter"
    text = nonlinear_setup.own_engine(nonlinear_setup.adapter_text((source / "matched_sections.py").read_text("utf8"), "a" * 64, "b" * 64, "c" * 64))
    space = dict(__file__=str(source / "matched_sections.py"), __name__="copy")
    exec(compile(text, "copy", "exec"), space)
    assert space["STUDIES"] == {"OutriggerBeamsT3": ("OutriggerBeams/T3", 5)} and 'HERE.parent / "Engine"' in text and 'root / "Engine"' not in text.replace('HERE.parent / "Engine"', "")
    check = nonlinear_setup.own_cages((source / "check_adapter.py").read_text("utf8"))
    compile(check, "copy", "exec")
    assert '"]==132' not in check and 'pier_ends_confined_beyond_the_design"]==0' in check
    runner = nonlinear_setup.runner_text((nonlinear_setup.HERE / "nonlinear_run.py").read_text("utf8"))
    assert 'STUDY, BASE = "OutriggerBeamsT3", "OutriggerBeams/T3"' in runner


def test_new_runs_take_the_recorders_beside_them(tmp_path, monkeypatch):
    """The program of the run folder is locked. Its recorders lost every file after the 509th, so the first two runs with the new bars ended early."""
    from components.nonlinear_time_history import full_recorders

    monkeypatch.setitem(sys.modules, full_recorders.__name__, full_recorders)
    monkeypatch.setattr(sys.modules["components.nonlinear_time_history"], "full_recorders", full_recorders)
    assert nonlinear_run.own_recorders(tmp_path) == {}
    nonlinear_setup.copy_recorders(tmp_path)
    found = nonlinear_run.own_recorders(tmp_path)
    from components.nonlinear_time_history import full_recorders as used
    from components.nonlinear_time_history.full_recorders import PeakRecorders

    assert Path(used.__file__) == tmp_path / "Recorders/full_recorders.py" and PeakRecorders is used.PeakRecorders and used is not full_recorders
    assert found == dict(peak_recorders_sha256=nonlinear_run.sha(full_recorders.__file__))
    nonlinear_setup.copy_recorders(tmp_path)                    # the same file again changes nothing
    (tmp_path / "Recorders/full_recorders.py").write_text("x = 1")
    with pytest.raises(ValueError, match="another"):
        nonlinear_setup.copy_recorders(tmp_path)


def test_only_unstarted_hector_parts_switch(tmp_path, monkeypatch):
    import hashlib
    from components.nonlinear_time_history import bar_pack
    root = tmp_path/"Nonlinear_M0_M6"
    root.mkdir()
    for folder in ("Pair_Bars", "Line_Bars"):
        (root/folder).mkdir()
        (root/folder/"Setup.json").write_bytes(b'{"events":["Kobe"]}')
    monkeypatch.setattr(nonlinear_run,"STUDY","OutriggerBeamsT3")
    match = (root/"Pair_Bars"/"Setup.json")
    for choose in (nonlinear_run.bar_folder, bar_pack.next_folder):
        assert choose(root,"Hector Mine","M3","XY",2) == root/"Line_Bars"
        assert choose(root,"Hector Mine","M6","YX",2) == root/"Line_Bars"
        assert choose(root,"Hector Mine","M6","XY",1) == root/"Line_Bars"
        with pytest.raises(ValueError):
            choose(root,"Hector Mine","M6","XY",2)
    deployed = bar_pack.HECTOR_SETUP
    monkeypatch.setattr(bar_pack,"HECTOR_SETUP",hashlib.sha256(match.read_bytes()).hexdigest())
    monkeypatch.setattr(nonlinear_run,"sha",lambda path: deployed if path==match else "")
    for layout in ("M4","M5","M6"):
        for choose in (nonlinear_run.bar_folder, bar_pack.next_folder):
            assert choose(root,"Hector Mine",layout,"XY",2) == root/"Pair_Bars"


def test_new_runs_take_the_second_set_of_bars(tmp_path):
    """The runs before 1 January 2027 keep the first set. The second one counts from the moment its Setup.json is there."""
    assert nonlinear_run.bar_folder(tmp_path) == tmp_path
    (tmp_path / nonlinear_run.SECOND_BARS / "Adapter").mkdir(parents=True)
    assert nonlinear_run.bar_folder(tmp_path) == tmp_path
    (tmp_path / nonlinear_run.SECOND_BARS / "Setup.json").write_text("{}")
    assert nonlinear_run.bar_folder(tmp_path) == tmp_path / nonlinear_run.SECOND_BARS


def test_only_new_earthquakes_take_the_third_set_of_bars(tmp_path):
    """M0 to M6 of one earthquake are compared with each other, so an earthquake that has started keeps its bars."""
    for name, text in ((nonlinear_run.SECOND_BARS, {}), (nonlinear_run.PAIR_BARS, dict(events=["Kobe", "Landers"]))):
        (tmp_path / name).mkdir()
        (tmp_path / name / "Setup.json").write_text(json.dumps(text))
    assert nonlinear_run.bar_folder(tmp_path, "Hector Mine") == tmp_path / nonlinear_run.SECOND_BARS
    assert nonlinear_run.bar_folder(tmp_path, "Kobe") == tmp_path / nonlinear_run.PAIR_BARS
    (tmp_path / nonlinear_run.PAIR_BARS / "Setup.json").unlink()
    assert nonlinear_run.bar_folder(tmp_path, "Kobe") == tmp_path / nonlinear_run.SECOND_BARS


def test_the_third_set_starts_with_the_first_earthquake_without_a_run(tmp_path):
    state = lambda event, *states: [dict(event=event, state=s) for s in states]
    (tmp_path / "Queue.json").write_text(json.dumps(dict(runs=state("Chi-Chi", "DONE", "DONE") + state("Hector Mine", "RUNNING", "WAITING") + state("Kobe", "WAITING", "WAITING") + state("Landers", "REMOVED"))))
    assert nonlinear_setup.new_events(tmp_path) == ["Kobe", "Landers"]


def test_a_proof_run_has_its_own_folder(tmp_path):
    """It repeats a finished interval, so it must not stand among the runs of the queue."""
    assert nonlinear_run.store(tmp_path, False) == tmp_path and nonlinear_run.store(tmp_path, True) == tmp_path / "Proof"


def test_the_second_adapter_differs_only_in_its_tables_and_its_place(final):
    source = nonlinear_setup.ROOT / "docs/validation/20261229_REVIEW42/Adapter/matched_sections.py"
    first = nonlinear_setup.own_engine(nonlinear_setup.adapter_text(source.read_text("utf8"), "a" * 64, "b" * 64, "c" * 64))
    second = nonlinear_setup.second_adapter(first, "d" * 64, "e" * 64)
    other = [(x, y) for x, y in zip(first.splitlines(), second.splitlines(), strict=True) if x != y]
    assert [y.strip() for _, y in other] == [f'TABLE_HASH = "{"d" * 64}"', f'FRAME_HASH = "{"e" * 64}"', 'engine = HERE.parents[1] / "Engine"']


def test_the_second_set_of_bars_needs_the_same_building(final, tmp_path):
    """Another model, another solver or a member that does not pass is refused before a file is written."""
    with pytest.raises(ValueError, match="first set"):
        nonlinear_setup.setup_second(tmp_path, tmp_path / "Checked")
    root = tmp_path / nonlinear_setup.BASE / nonlinear_setup.ALL
    root.mkdir(parents=True)
    (root / "Setup.json").write_text(json.dumps(dict(cases={f"M{i}": dict(model_sha256="m") for i in range(7)})))
    use = dict(use=.9, reason="")
    for i in range(7):
        folder = tmp_path / f"Checked/M{i}"
        folder.mkdir(parents=True)
        (folder / f"T3_M{i}_AISC.json").write_text(json.dumps(dict({k: [use] for k in nonlinear_setup.CHECKED}, model_sha256="other" if i == 3 else "m")))
    with pytest.raises(ValueError, match="M3: the check belongs to another model"):
        nonlinear_setup.setup_second(tmp_path, tmp_path / "Checked")
    (tmp_path / "Checked/M5/T3_M5_AISC.json").write_text(json.dumps(dict({k: [dict(use, use=1.01)] for k in nonlinear_setup.CHECKED}, model_sha256="m")))
    with pytest.raises(ValueError, match="M5: 1 of beams_present_bars do not pass"):
        nonlinear_setup.setup_second(tmp_path, tmp_path / "Checked")
    assert not (root / nonlinear_run.SECOND_BARS).exists()


def test_every_solver_file_is_pinned(tmp_path):
    for name in ("model/a.py", "sections/b.py", "sections/__pycache__/b.pyc", "table.csv"):
        (tmp_path / "components" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "components" / name).write_text(name)
    assert nonlinear_setup.all_pins(tmp_path) == {n: nonlinear_setup.sha(tmp_path / "components" / n) for n in ("model/a.py", "sections/b.py")}


def test_new_solver_code_is_a_copy_of_the_program(tmp_path):
    old, program = tmp_path / "Old", tmp_path / "Program"
    for path, text in ((old / "components/a.py", "old"), (old / "src/s.py", "old"), (old / "docs/only_old.txt", "kept"), (program / "components/a.py", "new"), (program / "components/more.py", "new"),
                       (program / "components/__pycache__/a.pyc", "x"), (program / "src/s.py", "new"), (program / "REPORTS/big.xlsx", "x")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    nonlinear_setup.copy_program(program, old, tmp_path / "New")
    found = {p.relative_to(tmp_path / "New").as_posix(): p.read_text() for p in (tmp_path / "New").rglob("*") if p.is_file()}
    assert found == {"components/a.py": "new", "components/more.py": "new", "src/s.py": "new", "docs/only_old.txt": "kept"}


def test_pages_of_the_final_runs_have_their_own_place(final):
    row = dict(layout="M2", event="Hector Mine", orientation="YX", part=2)
    assert nonlinear_publish.label(row) == "final_M2_Hector-Mine_YX_2"
    assert nonlinear_publish.RESULTS == "docs/validation/20261231_FINAL_RUNS/QuickResults" and nonlinear_publish.REPORTS.endswith("/FINAL_RUNS")
    assert "Trial 1" not in " ".join((nonlinear_publish.BUILDING, *nonlinear_publish.NOTES)) and "TRIAL1" not in " ".join(nonlinear_publish.NOTES)
    plan = nonlinear_publish.set_plan(matrix())
    assert len(plan) == 126 and plan[0] == dict(layout="M0", event="Chi-Chi", orientation="YX", part=1, start_s=1., end_s=6.)


def test_the_published_member_table_has_every_member_nonlinear_and_confined():
    """The table comes from the files that the solver reads. [REF docs/validation/20261231_FINAL_RUNS/verify_members.py]"""
    import csv
    import importlib.util

    page = Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"
    spec = importlib.util.spec_from_file_location("verify_members", page / "verify_members.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = {r["layout"]: r for r in csv.DictReader((page / "Members.csv").open(encoding="utf-8-sig"))}
    assert list(rows) == module.LAYOUTS
    for layout, r in rows.items():
        assert (int(r["braces"]), int(r["dampers"])) == (module.BRACES[layout], module.DAMPERS[layout])
        assert r["wall_shells"] == r["shells_with_plate"] and r["piers"] == r["piers_with_end_hoops"]
    beam = dict(kind="BEAM", width_mm=650., depth_mm=950., fcc_MPa=40.04, eps_cu=.006)
    found, = module.strengths([beam, dict(beam, fcc_MPa=48.), dict(kind="WALL_WEB")])
    assert (found["element"], found["sections"], found["confined_low_MPa"], found["confined_high_MPa"]) == ("Beams 650 × 950", 2, 40., 48.)


def test_the_queue_follows_the_order_and_the_places_of_the_form(tmp_path):
    from components.ui import run_order

    (tmp_path / "Runs").mkdir()
    rows = [dict(layout=f"M{i}", event="Kobe", orientation="YX", part=1, length_s=1.) for i in range(3)]
    names = [nonlinear_queue.run_name(r) for r in rows]
    run_order.change(tmp_path, order=[names[2], names[0]], removed=[names[0]], workers=2)
    states, workers = nonlinear_queue.turn(tmp_path, rows, tmp_path / "Runs", set(), 4)
    assert [(r["name"], r["state"]) for r in states] == [(names[2], "WAITING"), (names[0], "REMOVED"), (names[1], "WAITING")] and workers == 2
    assert [r["name"] for r in json.loads((tmp_path / "Queue.json").read_text("utf8"))["runs"]] == [names[2], names[0], names[1]]


def test_the_member_check_reads_the_runs_of_both_folders_and_keeps_earlier_rows(tmp_path):
    import importlib.util

    file = Path(nonlinear_queue.__file__).parents[1] / "20261231_FINAL_RUNS/check_runs.py"
    spec = importlib.util.spec_from_file_location("final_check_runs", file)
    check_runs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_runs)
    assert check_runs.PLACES == ("OutriggerBeams/T3/Critical", "OutriggerBeams/T3/Nonlinear_M0_M6")
    row = dict(run="a", layout="M1", event="Gorkha", direction="XY", part="1", member="Beams", compared="Shear", check="beam_shear_expected", use=.77, storey="5", place="287")
    rows = [row, dict(row, run="b", event="Kobe", direction="YX", use=1.04)]
    table, = check_runs.results(rows)
    assert table["Gorkha XY"] == .77 and table["Kobe YX"] == 1.04 and table["largest"] == 1.04 and table["over"] == 1
    assert "Over the limit" in check_runs.page(rows) and "No listed governing ratio exceeds" in check_runs.page(rows[:1])
    assert "Every member is inside" not in check_runs.page(rows[:1])
    check_runs.write(tmp_path / "Checks.csv", rows, check_runs.FIELDS)
    assert check_runs.saved(tmp_path / "Checks.csv") == rows


def test_every_finished_run_gets_its_joints(tmp_path, monkeypatch):
    """Runs that were judged before the joint check get it too, and it stands behind the columns."""
    import importlib.util

    folder = Path(nonlinear_queue.__file__).parents[1]
    sys.path[:0] = [str(folder / "20261231_FINAL_RUNS"), str(folder / "20261230_CONFINED_STRENGTH"), str(folder / "20261231_NONLINEAR_STRENGTH")]
    import column_runs
    spec = importlib.util.spec_from_file_location("final_check_runs", folder / "20261231_FINAL_RUNS/check_runs.py")
    check_runs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_runs)
    row = dict(run="a", layout="M1", event="Gorkha", direction="XY", part="1", member="Beams", compared="Shear", check="beam_shear_expected", use=.77, storey="5", place="287")
    columns, walls = dict(row, member="Columns", check="axial_use", use=.6), dict(row, member="Shear walls", check="wall_core", use=.4)
    monkeypatch.setattr(check_runs, "FOLDER", tmp_path / "published")
    (tmp_path / "published").mkdir()
    check_runs.write(tmp_path / "published/Checks.csv", [row, columns, walls], check_runs.FIELDS)
    monkeypatch.setattr(column_runs, "finished", lambda outputs, place: [dict(job="a", place=place)] if place == check_runs.PLACES[1] else [])
    monkeypatch.setattr(check_runs, "joints_of", lambda tops: [dict(use=.46, storey=13, member="1023", direction="Y") for _ in tops])
    monkeypatch.setattr(check_runs, "walls_of", lambda tops: [[dict(check="wall_shear_storey", use=.58, storey=6, member="All Y walls")] for _ in tops])
    kept = check_runs.update(tmp_path, tmp_path / "new")
    assert [r["member"] for r in kept] == ["Beams", "Columns", "Joints", "Shear walls", "Shear walls"]
    assert (kept[4]["check"], kept[4]["use"], kept[4]["place"]) == ("wall_shear_storey", .58, "All Y walls")
    assert kept[2]["check"] == "joint_shear" and kept[2]["use"] == .46 and kept[2]["event"] == "Gorkha" and kept[2]["place"] == "1023 Y"
    assert check_runs.update(tmp_path, tmp_path / "new") == check_runs.saved(tmp_path / "new/Checks.csv")                 # nothing is read twice


def test_the_results_hold_every_check_that_decides_in_a_run_report():
    """Six wall checks decided in the report of a run but not in the results, so a member could fail there unseen."""
    import importlib.util

    from components.nonlinear_time_history.record_demands import CHECKS
    from components.ui import size_results

    folder = Path(nonlinear_queue.__file__).parents[1]
    sys.path[:0] = [str(folder / "20261231_FINAL_RUNS"), str(folder / "20261230_CONFINED_STRENGTH"), str(folder / "20261231_NONLINEAR_STRENGTH")]
    spec = importlib.util.spec_from_file_location("final_check_runs", folder / "20261231_FINAL_RUNS/check_runs.py")
    check_runs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_runs)
    held = [check for _, _, check in check_runs.measures()]
    assert len(held) == len(set(held)) and {k for k, c in CHECKS.items() if not c.side} <= set(held) | {"joint_shear"}
    published = size_results.read(size_results.FOLDER)["Checks"]
    for run in {r["run"] for r in published}:
        mine = {r["check"] for r in published if r["run"] == run}
        assert {k for k, c in CHECKS.items() if not c.side and c.member == "Walls"} <= mine, run


def test_column_cages_are_known_by_their_bars_and_every_interval_is_read(tmp_path):
    """The new cages have the same bars in other places, so they have other names. Hector Mine and Kobe have a second interval."""
    sys.path.insert(0, str(Path(nonlinear_queue.__file__).parents[1] / "20261231_FINAL_RUNS"))
    import column_runs

    def cage(counts):
        return dict(kind="COLUMN", fibres_y_z_mm_area_mm2=json.dumps([[0, 0, 3.141592653589793 * d * d / 4] for d, n in counts for _ in range(n)]))

    design = dict(sections=dict(a=cage([(36, 20)]), b=cage([(36, 48)]), c=cage([(40, 44), (36, 12)]), d=cage([(36, 28)]), e=dict(kind="BEAM", fibres_y_z_mm_area_mm2="[]")))
    assert column_runs.cage_names(design) == dict(a="20Ø36", d="28Ø36", b="48Ø36", c="12Ø36 + 44Ø40")
    with pytest.raises(ValueError, match="cage"):
        column_runs.cage_names(dict(sections=dict(a=cage([(36, 24)]))))
    top = tmp_path / "Q/Runs/T3_M1_Kobe_YX_ULS_2"
    top.mkdir(parents=True)
    (top / "Finished.json").write_text("{}")
    (top / "Identity.json").write_text(json.dumps(dict(job=dict(layout="M1", design_table_sha256="t", plan=dict(event="Kobe", orientation="YX", peak_part=2)))))
    row, = column_runs.finished(tmp_path, "Q")
    assert (row["layout"], row["event"], row["axis"], row["part"], row["bars"]) == ("M1", "Kobe", "YX", 2, "t")


def test_the_page_of_an_earthquake_names_the_bars_of_its_runs(tmp_path):
    """Northridge YX has the earlier beam bars in M0 to M4 and the new ones in M5 and M6. The reader must see that."""
    import hashlib

    import nonlinear_publish

    (tmp_path / "Line_Bars").mkdir()
    (tmp_path / "Line_Bars/Setup.json").write_text("new")
    new = hashlib.sha256(b"new").hexdigest()
    rows = [dict(layout=f"M{k}", event="Northridge", orientation="YX", part=1, length_s=1.) for k in range(7)]
    for k, row in enumerate(rows):
        top = tmp_path / "Runs" / nonlinear_queue.run_name(row)
        (top / "run").mkdir(parents=True)
        (top / "Finished.json").write_text('{"run": "run"}')
        (top / "Identity.json").write_text(json.dumps(dict(setup_sha256=new if k > 4 else "old")))
    text = nonlinear_publish.bar_note(tmp_path, rows, "Northridge")
    assert "YX: M0, M1, M2, M3, M4 with the earlier beam bars, M5, M6 with the new" in text
    assert nonlinear_publish.bar_note(tmp_path, rows[5:], "Northridge").startswith("All finished runs have the new")
    assert nonlinear_publish.bar_note(tmp_path, rows, "Kobe") == ""


def test_every_finished_run_gets_a_local_review(tmp_path, monkeypatch):
    """The review list of the form reads Reports/<job>. A finished run gets its report once, and a report that fails is tried again."""
    import json

    import nonlinear_report

    made = []

    def report(folder, target):
        made.append((folder, target))
        if len(made) == 1:
            raise OSError("The file is open")
        target.mkdir(parents=True)
        (target / "Member_Checks.csv").write_text("check\n", "utf8")
        (target / "Run_Report.json").write_text("{}", "utf8")

    monkeypatch.setattr(nonlinear_report, "report", report)
    monkeypatch.setattr(nonlinear_publish, "with_linear", lambda *_: None)
    monkeypatch.setattr(nonlinear_publish, "checked", lambda top: top / json.loads((top / "Finished.json").read_bytes())["run"])
    row = dict(layout="M1", event="Chi-Chi", orientation="YX", part=1)
    top = tmp_path / "Runs" / nonlinear_queue.run_name(row)
    assert not nonlinear_publish.keep_review(tmp_path, tmp_path, row, 1e12) and not made          # the run goes on
    top.mkdir(parents=True)
    (top / "Finished.json").write_text(json.dumps(dict(run="M1_run")), "utf8")
    assert not nonlinear_publish.keep_review(tmp_path, tmp_path, row, (top / "Finished.json").stat().st_mtime + 5) and not made     # it is compressed first
    with pytest.raises(OSError):
        nonlinear_publish.keep_review(tmp_path, tmp_path, row, 1e12)
    assert nonlinear_publish.keep_review(tmp_path, tmp_path, row, 1e12) and not nonlinear_publish.keep_review(tmp_path, tmp_path, row, 1e12)
    assert made == [(top / "M1_run", tmp_path / "Reports" / top.name)] * 2
