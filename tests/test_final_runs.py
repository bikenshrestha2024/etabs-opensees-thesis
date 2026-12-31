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


def test_final_runs_take_yx_first_and_begin_with_earthquakes_without_a_run(final):
    rows = nonlinear_queue.rows_of(matrix())
    sets = list(dict.fromkeys((r["orientation"], r["event"]) for r in rows))
    untested = {"Chi-Chi", "Northridge", "Hector Mine", "Kobe", "Landers"}
    assert [o for o, _ in sets] == ["YX"] * 8 + ["XY"] * 8
    assert {e for _, e in sets[:5]} == {e for _, e in sets[8:13]} == untested
    assert sets[0] == ("YX", "Chi-Chi")                                             # the interval with the largest demands among them
    assert [r["layout"] for r in rows[:7]] == [f"M{i}" for i in range(7)]
    hector = [r["part"] for r in rows if (r["event"], r["orientation"]) == ("Hector Mine", "YX")]
    assert hector == [1] * 7 + [2] * 7                                              # one earthquake is completed before the next one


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
    assert "Over the limit" in check_runs.page(rows) and "Every member is inside" in check_runs.page(rows[:1])
    check_runs.write(tmp_path / "Checks.csv", rows, check_runs.FIELDS)
    assert check_runs.saved(tmp_path / "Checks.csv") == rows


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
