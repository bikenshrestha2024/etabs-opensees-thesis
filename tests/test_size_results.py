"""Drift, top movement, base shear and use of every member, and the decision about the sizes. [REF docs/source/components/ui/size_results.py.md]"""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

from components.nbc105 import member_details as details
from components.ui import size_results as sizes

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "docs/validation/20261231_FINAL_RUNS"


def _cover_case():
    row = dict(run="OutriggerBeamsT3_M1_Gorkha_XY_ULS_1", layout="M1", event="Gorkha", direction="XY", part="1",
               start_s="41.785", length_s="7.5", bars="earlier", top_X_mm="363.0", top_Y_mm="662.6",
               top_X_at_s="5.398", top_Y_at_s="5.355", base_shear_X_kN="60216", base_shear_Y_kN="77298")
    clock = dict(run="M1 Gorkha XY", schedule="earlier", crosscheck="Matched", duration="7.5",
                 X_roof="-362.98", Y_roof="-662.605", X_t="5.3975", Y_t="5.355", X_shear="60215.55", Y_shear="-77297.68")
    beam = dict(run=clock["run"], schedule="earlier", kind="Beam", storey="13", member="287", flagged="1", first="5.26",
                segments="3300", ratio="1.04", strain="0.00624", limit="0.006", at="5.32")
    column = dict(beam, kind="Column", segments="450", ratio="0.25", strain="0.0015", flagged="0", first="")
    return row, clock, [beam, column]


def test_review_warning_requires_exact_case_time_and_schedule():
    row, clock, covers = _cover_case()
    assert sizes._cover_flags(row, [clock], covers) == ["Beam 287 S13 cover 1.04000"]
    for key, value in (("run", "wrong"), ("part", "2"), ("direction", "YX"), ("bars", "new"), ("start_s", "41.78"),
                       ("length_s", "6.5"), ("top_X_at_s", "5.2"), ("base_shear_Y_kN", "77299")):
        assert sizes._cover_flags(dict(row, **{key: value}), [clock], covers) is None
    for key, value in (("schedule", "latest"), ("crosscheck", "Pending"), ("duration", "7.4"), ("X_t", "nan")):
        assert sizes._cover_flags(row, [dict(clock, **{key: value})], covers) is None
    assert sizes._cover_flags(row, [clock, clock], covers) is None
    for bad in (covers[:1], covers + covers[:1], [covers[0], covers[0]]):
        assert sizes._cover_flags(row, [clock], bad) is None
    for key, value in (("run", "M1 Gorkha YX"), ("schedule", "latest"), ("first", "8"), ("flagged", "0"), ("ratio", "nan")):
        assert sizes._cover_flags(row, [clock], [dict(covers[0], **{key: value}), covers[1]]) is None


def test_review_warning_filters_without_mixing_reference_counts_or_losing_failures():
    row, clock, covers = _cover_case()
    other = dict(row, layout="M2", run=row["run"].replace("M1", "M2"), bars="new")
    data = dict(Response=[row, other], Checks=[], Sizes=[])
    refs = [dict(run=other["run"], use=1.1, Finding=v) for v in ("RC >1", "Transfer >1", "Within screen", "No match")]
    evidence = sizes._review_rows(data, [clock], covers, refs)
    earlier = sizes.only(data, "All", "earlier")
    text = sizes._review_notice(sizes._chosen(earlier, "Gorkha XY"), evidence)
    assert "Beam 287 S13 cover 1.04000" in text and "reference page missing" in text and "diagnostics" not in text
    text = sizes._review_notice([other], evidence)
    assert "cover" in text and "4 references >1" in text and "2 diagnostics >1" in text and "1 unmatched" in text and "287" not in text
    assert sizes._review_notice([], evidence) == ""
    assert "287" not in sizes._review_notice([dict(row, start_s="1")], evidence)
    text = sizes._review_notice(data["Response"], evidence)
    assert "1 cover flag" in text and "1/2 reference pages" in text and "2 diagnostics >1" in text
    data["Checks"] = [dict(row, member="Beams", check="beam_core", use="1.03", storey="13")]
    text, colour = sizes._results_line(data, "Gorkha XY", evidence)
    assert "fail" in text and "2 diagnostics >1" in text and colour == sizes.RED


def test_review_index_is_cached_and_rechecks_manifest(monkeypatch, tmp_path):
    from components.ui import run_checks
    calls = []
    monkeypatch.setattr(run_checks, "EVIDENCE", tmp_path)
    monkeypatch.setattr(run_checks, "_references", lambda data, folder: calls.append(folder) or [])
    for _ in range(2):
        sizes._review_index(sizes._review_stamp())
    assert len(calls) == 1
    (tmp_path / "Manifest.json").write_text("{}")
    sizes._review_index(sizes._review_stamp())
    assert len(calls) == 2


def test_native_cover_fallback_requires_signed_rows_and_keeps_unmatched_notice(monkeypatch, tmp_path):
    from components.ui import acceptance46, strain46

    updates = strain46._increments(acceptance46.STORE)
    monkeypatch.setattr(strain46, "_increments", lambda folder: updates)
    run = "OutriggerBeamsT3_M6_Hector-Mine_XY_ULS_1"
    source = {k: sizes._rows(sizes.FOLDER / f"{k}.csv") for k in ("Response", "Checks", "Dampers")}
    confirmed = sizes._native_covers(source)
    assert len(confirmed) == 11 and run in confirmed
    selected = {k: [r for r in rows if r["run"] == run] for k, rows in source.items()}
    row, = selected["Response"]
    assert len(selected["Checks"]) == 26 and selected["Dampers"]
    for key, rows in selected.items():
        changed = {**selected, key: [dict(rows[0], edited="1"), *rows[1:]]}
        assert sizes._native_covers(changed) == {}
        with (tmp_path / f"{key}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    assert sizes._native_covers(dict(selected, Response=[row, row])) == {}
    monkeypatch.setattr(sizes, "AUDITS", tmp_path)  # only native records for this test
    index = sizes._review_index(sizes._review_stamp(tmp_path))
    notice = sizes._review_notice([row], index)
    assert "Native cover only" in notice and "compact cover audit unmatched" in notice
    assert "Beam 295 S13 D/C 0.58282" in notice and "Column 1035 S1 D/C 0.24067" in notice
    assert "Native cover" not in sizes._review_notice([dict(row, part="2")], index)
    (tmp_path / "Dampers.csv").unlink()
    index = sizes._review_index(sizes._review_stamp(tmp_path))
    assert "Native cover" not in sizes._review_notice([row], index)


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("size_report", FINAL / "size_report.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(member, use, run="M1 Gorkha XY", **more):
    layout, event, direction = run.split()
    return dict(run=run, layout=layout, event=event, direction=direction, part="1", member=member, compared="Shear", check="c", use=use, storey="13", place="1") | more


def test_a_size_is_kept_only_when_every_check_is_inside_its_limit(script):
    linear = [dict(state="ULS", layout="M5", use_Beams=".97", use_Columns=".7"), dict(state="ULS", layout="M0", use_Beams=".98", use_Columns=".6")]
    beams, columns = script.decisions([check("Beams", .77), check("Columns", 1.02), check("Columns", .5)], linear, {"Beams": "650 × 1,050 mm", "Columns": "1,300 mm"})
    assert beams["linear_use"] == .98 and beams["linear_layout"] == "M0" and beams["nonlinear_use"] == .77 and beams["decision"] == "Keep"
    assert columns["nonlinear_use"] == 1.02 and columns["decision"].startswith("Over") and columns["run"] == "M1 Gorkha XY"


def test_the_named_sizes_are_those_of_the_member_tables(script):
    named = script.sizes_now()
    assert named["Beams"] == "650 × 1,050 mm; 650 × 950 mm in storeys 14–24; 950 × 1,150 mm in storeys 12–13 and 25"
    assert named["Columns"] == "1,300 × 1,300 mm" and named["Steel plates"] == "55 mm in storeys 1–5; 36 mm in storeys 6–25"
    assert named["Steel braces"].startswith("Tube Ø406.4 × 20 mm") and named["Dampers"].startswith("3,000 kN")


def test_every_finished_run_has_its_drift_movement_and_base_shear():
    data = sizes.read(sizes.FOLDER)
    runs = {r["run"] for r in data["Checks"]}
    assert len(runs) >= 13 and {r["run"] for r in data["Response"]} == runs
    for r in data["Response"]:
        assert 0 < sizes.number(r["drift_X_percent"]) < 2.5 and 0 < sizes.number(r["drift_Y_percent"]) < 2.5, r["run"]
        assert min(sizes.number(r[k]) for k in ("top_X_mm", "top_Y_mm", "base_shear_X_kN", "base_shear_Y_kN")) > 0
    page = json.loads((FINAL / "QuickResults/Runs/004_M3_Chi-Chi_YX/Values.json").read_bytes())           # the page of the run has the same numbers
    mine = next(r for r in data["Response"] if r["run"] == "OutriggerBeamsT3_M3_Chi-Chi_YX_ULS_1")
    assert all(sizes.number(mine[k]) == pytest.approx(page[k], abs=1e-3) for k in ("top_X_mm", "top_Y_mm", "drift_X_percent", "drift_Y_percent", "base_shear_X_kN", "base_shear_Y_kN"))


def _row(layout, event, direction, highest, bars="earlier"):
    return dict(run=f"{layout} {event} {direction}", layout=layout, event=event, direction=direction, part="1", bars=bars, highest_use=highest)


def _family(key):
    return next(member for member, required in sizes.FAMILY_CHECKS.items() if key in required)


def test_display_schedule_matches_saved_identity():
    data = {"Response": [_row("M1", "Kobe", "YX", ".7", bars="new"),
                         _row("M2", "Kobe", "YX", ".8", bars="paired")]}
    for label, tag in (("Line bars", "new"), ("latest", "new"), ("Paired", "paired")):
        selection = sizes.only(data, sizes.EVERY, label)
        assert [r["bars"] for r in selection["Response"]] == [tag]
    assert sizes.bar_name("new") == "latest"


def test_each_run_has_one_line_that_says_pass_or_fail():
    data = {"Response": [_row("M1", "Kobe", "YX", ".7"), _row("M0", "Kobe", "YX", ".5"), _row("M0", "Landers", "XY", "1.02", "new"), _row("M1", "Landers", "XY", "")],
            "Checks": [check("Beams", ".5", "M0 Kobe YX"), check("Columns", ".7", "M1 Kobe YX", storey="2"), check("Beams", ".6", "M1 Kobe YX"),
                       check("Storeys", "1.02", "M0 Landers XY", check="drift", storey="21")]}
    for layout, primary in (("M0", "beam_core"), ("M1", "column_core")):
        run = layout + " Kobe YX"
        expected = set(sizes.PLAIN) - {"damper_force", "damper_stroke"}
        if layout == "M0":
            expected -= {"brace_shortening", "brace_extension"}
        for row in data["Checks"]:
            if row["run"] == run:
                row["check"] = primary if row["member"] == "Columns" or layout == "M0" else "beam_core"
                expected.remove(row["check"])
        data["Checks"].extend(check(_family(key), ".1", run, check=key) for key in sorted(expected))
    rows = sizes.by_run(data)
    assert [(r["run"], r["result"]) for r in rows] == [                       # a failure first, then the newest earthquake, M0 to M6 in each
        ("M0 Landers XY", "FAIL"), ("M1 Landers XY", "Not checked"), ("M0 Kobe YX", "PASS"), ("M1 Kobe YX", "PASS")]
    assert (rows[0]["use"], rows[0]["member"], rows[0]["storey"], rows[0]["bars"]) == (1.02, "Storey drift", "21", "latest")
    assert (rows[3]["use"], rows[3]["member"], rows[3]["storey"]) == (.7, "Columns", "2")
    assert sizes.sentence(rows) == ("FAIL", "1 of 4 finished runs fails: M0 Landers XY. 1 is not checked yet.")
    assert sizes.sentence(rows[2:])[0] == "PASS"
    assert "references" in sizes.sentence(rows[2:])[1]
    assert sizes.sentence([]) == ("", "No finished run yet.")


@pytest.mark.parametrize("problem", ["missing", "repeat", "mismatch", "NaN", "inf", "-0.4"])
def test_bad_evidence_never_earns_a_pass(problem):
    response = _row("M6", "Kobe", "YX", ".7")
    data = {"Response": [response], "Checks": [check(_family(k), ".7", "M6 Kobe YX", check=k) for k in sizes.PLAIN]}
    assert sizes.by_run(data)[0]["result"] == "PASS"
    assert all(r["result"] == "Not checked" for r in sizes.by_run(dict(data, Response=[response, response])))
    records = data["Checks"]
    if problem == "missing":
        records.pop()
    elif problem == "repeat":
        records[-1] = records[0]
    elif problem == "mismatch":
        records[-1]["direction"] = "XY"
    else:
        records[-1]["use"] = problem
    assert sizes.by_run(data)[0]["result"] == "Not checked"
    records[0]["use"] = "1.00001"
    assert sizes.by_run(data)[0]["result"] == "FAIL"


def test_the_members_of_one_run_show_their_highest_check_in_plain_words():
    data = {"Response": [_row("M1", "Gorkha", "XY", ".7"), _row("M2", "Gorkha", "XY", "1.9")],
            "Checks": [check("Beams", ".4", check="beam_core", compared="Strain of the confined concrete"), check("Beams", ".7", check="beam_shear_expected", storey="22"),
                       check("Storeys", ".3", check="drift"), check("Beams", "1.9", "M2 Gorkha XY")]}
    first = sizes.members_of(data, "M1 Gorkha XY")
    assert [r for r in first if r[2] == "PASS"] == [
        ("Beams", "0.70", "PASS", "Shear and twist against the stirrups", "22", "ACI 318-25 §A.11.3.2, p. 630, and §18.6.5.2, p. 333"),
        ("Storey drift", "0.30", "PASS", "Drift, limit 2.5 %", "13", "NBC 105:2025 main code §5.5.3, p. 37")]
    assert [r for r in sizes.members_of(data, "M2 Gorkha XY") if r[2] == "FAIL"] == [("Beams", "1.90", "FAIL", "Shear", "13", "")]


def test_the_published_runs_all_pass_and_every_check_has_plain_words():
    data = sizes.read(sizes.FOLDER)
    rows = sizes.by_run(data)
    assert len(rows) == len(data["Response"]) >= 19 and sizes.sentence(rows)[0] == "PASS"
    written = {r["run"]: sizes.number(r["highest_use"]) for r in data["Response"]}
    assert {r["run"]: r["use"] for r in rows} == pytest.approx(written, abs=6e-4)
    assert {r["check"] for r in data["Checks"]} <= sizes.PLAIN.keys()


def test_every_run_names_its_bars_and_has_its_joints():
    data = sizes.read(sizes.FOLDER)
    assert {r["bars"] for r in data["Response"]} <= {"earlier", "new"} and sum(r["bars"] == "earlier" for r in data["Response"]) >= 13
    joints = {r["run"]: sizes.number(r["use"]) for r in data["Checks"] if r["check"] == "joint_shear"}
    assert joints.keys() == {r["run"] for r in data["Response"]} and all(0 < v < 1 for v in joints.values())
    heads, rows = sizes.table(data, sizes.VIEWS[1], sizes.ALL)
    assert {row[heads.index("Bars")] for row in rows} <= {"earlier", "latest"}
    assert sizes.number(next(r for r in data["Sizes"] if r["member"] == "Joints")["nonlinear_use"]) == pytest.approx(max(joints.values()), abs=1e-3)


def test_gravity_esm_and_mrsm_stand_beside_the_runs():
    rows = sizes.read(sizes.FOLDER)["Linear"]
    assert [(r["layout"], r["state"]) for r in rows] == [(f"M{k}", s) for k in range(7) for s in ("ULS", "SLS")]
    for r in rows:
        limit = 2.5 if r["state"] == "ULS" else .6
        assert sizes.number(r["limit_percent"]) == pytest.approx(limit)
        assert all(0 < sizes.number(r[f"{m}_drift_{a}_percent"]) < limit and sizes.number(r[f"{m}_top_{a}_mm"]) > 0 for m in ("ESM", "MRSM") for a in "XY")
    assert all(sizes.number(r["use_" + k]) <= 1 for r in rows if r["state"] == "ULS" for k in ("Beams", "Columns", "Joints", "Shear walls", "Coupling beams"))


def test_the_decisions_name_the_state_of_the_queue():
    data = sizes.read(sizes.FOLDER)
    names = [r["member"] for r in data["Sizes"]]
    assert names == ["Beams", "Columns", "Joints", "Shear walls", "Steel plates", "Coupling beams", "Steel braces", "Dampers", "Storeys"]
    text = sizes.summary(data)
    assert f"{len(data['Response'])} of 133 short runs" in text and ("inside" in text) == all(r["decision"] == "Keep" for r in data["Sizes"])


@pytest.mark.parametrize("view", sizes.VIEWS)
def test_every_view_has_a_table_and_a_drawing(view):
    data = sizes.read(sizes.FOLDER)
    heads, rows = sizes.table(data, view, sizes.ALL)
    assert rows and all(len(r) == len(heads) for r in rows)
    figure = sizes.figure(data, view, sizes.ALL)
    assert any(ax.patches or ax.images or ax.lines for ax in figure.axes)


def test_gravity_esm_mrsm_and_nltha_have_their_own_view_and_strength():
    data = sizes.read(sizes.FOLDER)
    linear = [r for r in data["Linear"] if r["state"] == "ULS"]
    highest = {}
    for view in sizes.METHODS:
        heads, rows = sizes.table(data, view)
        assert "concrete not confined" in sizes.STRENGTH[view] and heads[2:9] == sizes.LAYOUTS
        for r in rows:
            if r[1] == "D/C ratio":
                assert 0 < float(r[9]) <= 1, r
                highest[r[0]] = max(highest.get(r[0], 0), float(r[9]))
    for name, column in (("Columns", "use_Columns"), ("Coupling beams", "use_Coupling beams"), ("Steel braces", "use_Steel braces")):
        assert highest[name] == pytest.approx(max(sizes.number(r[column]) or 0 for r in linear), abs=.006)       # the three parts give the value of the whole table
    heads, rows = sizes.table(data, sizes.VIEWS[4])
    assert "concrete confined" in sizes.STRENGTH[sizes.VIEWS[4]] and len(rows) == 9 and all(r[3] in ("PASS", "FAIL") for r in rows)


def test_one_earthquake_can_be_chosen():
    data = sizes.read(sizes.FOLDER)
    assert "Chi-Chi YX" in sizes.sets(data)
    _, rows = sizes.table(data, sizes.VIEWS[1], "Chi-Chi YX")
    assert len(rows) >= 6 and all("Chi-Chi" in r and "YX" in r for r in rows)


def test_layout_earthquake_and_direction_filter_every_view():
    data = sizes.read(sizes.FOLDER)
    for view in sizes.VIEWS[1:8]:                                             # the last three compare all layouts
        heads, rows = sizes.table(sizes.only(data, "M3"), view, sizes.ALL)
        assert rows and rows != sizes.table(data, view, sizes.ALL)[1]
        assert sizes.figure(sizes.only(data, "M3"), view, sizes.ALL).axes
    for bars in ("latest", "earlier"):
        kept = sizes.only(data, sizes.EVERY, bars)
        assert {r[4] for r in sizes.table(kept, sizes.VIEWS[1])[1]} == {bars} and {r["run"] for r in kept["Checks"]} == {r["run"] for r in kept["Response"]}
    _, rows = sizes.table(data, sizes.VIEWS[1], "YX")
    assert rows and {r[2] for r in rows} == {"YX"}
    _, rows = sizes.table(data, sizes.VIEWS[1], "Chi-Chi")
    assert rows and {r[1] for r in rows} == {"Chi-Chi"}
    checks = [check("Beams", ".4", "M1 Kobe YX", storey="3"), check("Beams", ".6", "M2 Kobe YX"), check("Braces", ".9", "M1 Gorkha XY")]
    small = dict(Checks=checks, Response=[], Linear=[dict(layout="M1", state="ULS", use_Beams=".8"), dict(layout="M2", state="ULS", use_Beams=".97")],
                 Sizes=[dict(member="Beams", size="650", linear_use=".97", linear_layout="M2", nonlinear_use=".6", check="Shear", run="M2 Kobe YX", storey="13", decision="Keep"),
                        dict(member="Steel braces", size="406", linear_use="", linear_layout="", nonlinear_use=".9", check="Shear", run="M1 Gorkha XY", storey="13", decision="Keep")])
    _, rows = sizes.table(sizes.only(small, "M1"), sizes.VIEWS[0], "Kobe")
    assert [r[4] for r in rows] == ["Review", "No data"]
    assert [r[2:4] + r[6:] for r in rows] == [("0.80", "0.40", "M1 Kobe YX", "3"), ("—", "—", "—", "—")]


def test_a_complete_earthquake_is_one_with_all_seven_layouts():
    row = lambda layout, event: dict(layout=layout, event=event, direction="YX")
    rows = [row(k, "Chi-Chi") for k in sizes.LAYOUTS]
    assert sizes.complete(dict(Response=rows[:6])) == sizes.ALL
    assert sizes.complete(dict(Response=rows + [row("M0", "Kobe")])) == "Chi-Chi YX"


def test_the_newer_results_of_the_queue_go_before_the_published_ones(tmp_path):
    local = tmp_path / sizes.QUEUE / "Results"
    assert sizes.folder(tmp_path) == sizes.FOLDER
    local.mkdir(parents=True)
    for name in sizes.TABLES:
        (local / f"{name}.csv").write_bytes((sizes.FOLDER / f"{name}.csv").read_bytes())
    assert sizes.folder(tmp_path) == local
    kept = (sizes.FOLDER / "Response.csv").read_text("utf8").splitlines()
    (local / "Response.csv").write_text("\n".join(kept[:3]) + "\n", "utf8")
    assert sizes.folder(tmp_path) == sizes.FOLDER


@pytest.mark.parametrize("kind,xml", [("xlsx", "xl/sharedStrings.xml"), ("docx", "word/document.xml")])
def test_report_prefers_more_matched_pages_for_same_run_count(tmp_path, monkeypatch, kind, xml):
    from zipfile import ZipFile

    monkeypatch.setattr(sizes, "REPORT", tmp_path / "published")
    name = f"{sizes.NAME}.{kind}"
    local = tmp_path / sizes.QUEUE / "Results" / name
    published = sizes.REPORT / name

    def save(path, pages, runs, audit=""):
        path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(path, "w") as package:
            package.writestr(xml, f"<t>Reference pages matched {pages} of {runs} runs. {audit}</t>")

    save(local, 24, 32)
    save(published, 25, 32)
    assert sizes.report_file(tmp_path, kind) == published
    save(local, 25, 32)
    save(published, 25, 32, "Cover crossings in 3 intervals, 0 audits unmatched.")
    assert sizes.report_file(tmp_path, kind) == published
    save(local, 25, 32, "Cover crossings in 3 intervals, 2 audits unmatched.")
    assert sizes.report_file(tmp_path, kind) == published
    save(local, 25, 32, "Cover crossings in 3 intervals, 0 audits unmatched.")
    assert sizes.report_file(tmp_path, kind) == local
    save(local, 25, 33)
    assert sizes.report_file(tmp_path, kind) == local
    local.write_bytes(b"writing in progress")
    assert sizes.report_file(tmp_path, kind) == published
    published.unlink()
    assert sizes.report_file(tmp_path, kind) is None


def test_partial_direction_exports_after_the_new_page(tmp_path, monkeypatch, script):
    from components.validation import report_folder

    results, source = tmp_path / "QuickResults", tmp_path / "source"
    source.mkdir()
    (source / "Response.csv").write_text("layout,event,direction,part\nM0,Northridge,XY,1\n")
    (tmp_path / "REPORTS").mkdir()
    (tmp_path / "REPORTS/INDEX.csv").touch()
    called = []
    monkeypatch.setattr(script, "office", lambda folder, target: [
        target / f"example.{kind}" for kind in ("xlsx", "docx") if folder == results / "Sizes"])
    monkeypatch.setattr(script.layout_report, "write", lambda folder, target: [target / f"layouts.{kind}" for kind in ("xlsx", "docx") if folder == results / "Sizes"])
    monkeypatch.setattr(report_folder, "add_file", lambda root, file, **kw: called.append((file, kw["report"])))
    script.to_site(source, results, tmp_path)
    assert len(called) == 4 and all("1 of 133" in title for _, title in called)
    assert sum("Comparison of the layouts" in title for _, title in called) == 2


def test_the_tab_shows_all_views(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        root.withdraw()
        book = ttk.Notebook(root)
        tab = sizes.SizeResults(book, tmp_path)
        tab.open()
        for view in sizes.VIEWS:
            tab.choose(view=view)
            assert tab.grid.get_children() and tab.canvas
            if view in sizes.layout_comparison.VIEWS:                          # a base overturning moment is no exceeded limit, and the names must be readable
                assert not any("over" in tab.grid.item(k, "tags") for k in tab.grid.get_children())
                assert all(int(tab.grid.column(h, "width")) >= 130 for h in tab.grid["columns"] if h in ("Measure", "System", "Goal", "Group", "Reading"))
        assert str(tab.filters.lists["Layout"].cget("state")) == "disabled" and "Weight sensitivity" in tab.line.cget("text")      # a comparison needs all layouts
        opened = []
        monkeypatch.setattr(sizes.os, "startfile", lambda path: opened.append(Path(path).name), raising=False)
        tab.report("xlsx")
        assert opened == ["Layout_Comparison_M0-M6.xlsx"]
        tab.choose(Earthquake="Loma Prieta")                                  # no complete set there
        assert not tab.grid.get_children() and "No interval" in tab.line.cget("text")
        tab.choose(view=sizes.VIEWS[1], Earthquake="Chi-Chi", Direction="YX")
        assert str(tab.filters.lists["Layout"].cget("state")) == "readonly"
        assert len(tab.grid.get_children()) >= 6 and "133" in tab.line.cget("text")
        tab.grid.selection_set(tab.grid.get_children()[0])
        assert tab.chosen() == "OutriggerBeamsT3_M0_Chi-Chi_YX_ULS_1"
        tab.choose(Layout="M3")
        assert len(tab.grid.get_children()) == 1 and tab.chosen() == "OutriggerBeamsT3_M3_Chi-Chi_YX_ULS_1"
    finally:
        root.destroy()


def test_the_publisher_renews_the_results_after_a_run(tmp_path, monkeypatch, script):
    import sys

    sys.path.insert(0, str(FINAL.parent / "20261230_OUTRIGGER_BEAMS"))
    import nonlinear_publish

    called = []
    monkeypatch.setattr(nonlinear_publish, "size_report", lambda: type("S", (), dict(update=staticmethod(lambda outputs, target: called.append((outputs, target)) or 3))))
    assert nonlinear_publish.renew_results(tmp_path, tmp_path / "queue") == 3 and called == [(tmp_path, tmp_path / "queue" / "Results")]


def test_damper_peaks_keep_each_schedule_and_storey_separate(script):
    data = sizes.read(sizes.FOLDER)
    peaks = {(r["layout"], r["bars"]): r for r in script.damper_peaks(data)}
    assert set(peaks) == {(m, b) for m in ("M2", "M4", "M6") for b in ("new", "earlier")}
    assert sum(p["count"] for p in peaks.values()) == sum(r["layout"] in ("M2", "M4", "M6") for r in data["Response"])
    assert "S25" in peaks["M6", "earlier"]["force_at"] and "S13" in peaks["M6", "earlier"]["stroke_at"]
    new = next(r for r in data["Response"] if r["layout"] == "M2" and r["bars"] == "new")
    data["Checks"] = [r for r in data["Checks"] if not (r["run"] == new["run"] and r["check"] == "damper_stroke")]
    changed = {(r["layout"], r["bars"]): r for r in script.damper_peaks(data)}
    assert changed["M2", "new"]["stroke"] is None and changed["M2", "new"]["stroke_at"] == "Check data"
    assert changed["M2", "earlier"] == peaks["M2", "earlier"]


def test_excel_has_one_sheet_for_every_method_and_for_the_dampers(script):
    data = sizes.read(sizes.FOLDER)
    made = script.tables(data)
    methods = made["By method"].rows
    assert {r["member"] for r in methods} >= {"Beams", "Columns", "Shear walls", "Coupling beams", "Steel braces"}
    assert all(r[k] is None or 0 < r[k] <= 1 for r in methods for k in ("Gravity", "ESM", "MRSM", "NLTHA"))
    dampers = made["Damper results"].rows
    runs = {r["run"] for r in data["Response"] if r["layout"] in ("M2", "M4", "M6")}
    assert {r["run"] for r in dampers} == runs and len(dampers) == sum(4 if "_M6_" in r else 2 for r in runs)
    highest = {r["run"]: sizes.number(r["use"]) for r in data["Checks"] if r["check"] == "damper_force"}
    for run in runs:                                                          # the new table and the member check give the same ratio
        assert max(r["force_use"] for r in dampers if r["run"] == run) == pytest.approx(highest[run], abs=1e-4)


def test_excel_and_word_name_the_clause_of_every_check(tmp_path, script):
    from docx import Document
    from openpyxl import load_workbook

    from components.validation import check_sources

    excel, word = script.office(sizes.FOLDER, tmp_path)
    book = load_workbook(excel, read_only=True)
    assert "Reference pages" in book["Dashboard"]["A3"].value
    assert len(list(book["Damper peaks"].iter_rows(min_row=5, values_only=True))) == 6
    for sheet in ("Checks", "Response"):
        assert {r[-1] for r in book[sheet].iter_rows(min_row=5, values_only=True)} == {"earlier", "new"}
    refs = list(book["References"].iter_rows(min_row=5, values_only=True))
    assert any(r[0:3] == ("M3", "Northridge", "YX") and r[7] == pytest.approx(1.12651, abs=1e-5)
               and r[8] == "Review >1" for r in refs)
    assert all(r[8] not in {"PASS", "FAIL"} for r in refs)
    rows = [r for r in book["Checks and clauses"].iter_rows(min_row=5, values_only=True) if r[0]]
    assert len(rows) >= len(check_sources.SOURCES) and {r["source"] for r in check_sources.rows()} <= {r[3] for r in rows}
    words = "\n".join(c.text for t in Document(word).tables for row in t.rows for c in row.cells)
    assert "Gorkha XY · S25 Y" in words and "Gorkha XY · S13 Y" in words
    assert f"{max(r[7] for r in refs if r[8] == 'Review >1'):.5f}" in words
    assert all(r["source"] in words for r in check_sources.rows()) and "10.1193/080118EQS193M" in words


def test_the_picture_by_layout_names_every_check_in_full():
    """The names were cut, as in "shear and torsion over the real …"."""
    data = sizes.read(sizes.FOLDER)
    names = [t.get_text() for t in sizes.figure(data, sizes.VIEWS[2]).axes[0].get_yticklabels()]
    assert names and not any("…" in n for n in names) and "Shear walls: shear of all walls of one direction" in names
    assert len(names) == len(set(names)) == len({(r["member"], r["check"]) for r in data["Checks"]})


def _damped_interval():
    run = _row("M2", "Kobe", "XY", ".8", "new")
    checks = [check("Dampers", ".8", run["run"], check=k) for k in ("damper_force", "damper_stroke")]
    checks += [check("Beams", ".6", run["run"], check=k) for k in ("beam_core", "beam_shear_expected")]
    return dict(Response=[run], Checks=checks, Sizes=[])


def _nltha_verdicts(data, earthquake=sizes.ALL):
    return {r[0]: r[3] for r in sizes.table(data, sizes.VIEWS[4], earthquake)[1]}


@pytest.mark.parametrize("problem", ["missing", "duplicate", "invalid", "direction", "member", "ambiguous", "no checks"])
def test_nltha_member_and_detail_need_every_applicable_check(problem):
    data = _damped_interval()
    run, rows = data["Response"][0], data["Checks"]
    assert _nltha_verdicts(data)["Dampers"] == "PASS"
    if problem == "missing":
        rows.pop(1)
    elif problem == "duplicate":
        rows.append(dict(rows[1]))
    elif problem == "direction":
        rows[1]["direction"] = "YX"
    elif problem == "member":
        rows[1]["member"] = "Columns"
    elif problem == "invalid":
        rows[1]["use"] = "NaN"
    elif problem == "ambiguous":
        data["Response"].append(dict(run, bars="earlier"))
    else:
        del rows[:2]
    verdicts = _nltha_verdicts(data, "Kobe XY")
    assert verdicts["Dampers"] == "Not checked"
    if problem != "ambiguous":
        assert verdicts["Beams"] == "PASS"
    assert {r[0]: r[2] for r in sizes.members_of(data, run["run"])}["Dampers"] == "Not checked"


def test_a_valid_excess_takes_precedence_and_inapplicable_devices_are_absent():
    data = _damped_interval()
    data["Checks"].pop(1)
    data["Checks"][0]["use"] = "1.00001"
    assert _nltha_verdicts(data)["Dampers"] == "FAIL"
    assert _nltha_verdicts(data)["Steel braces"] == "Absent"
    assert {r[0]: r[2] for r in sizes.members_of(data, "M2 Kobe XY")}["Dampers"] == "FAIL"
    data["Response"] = [_row("M0", "Kobe", "XY", ".7")]
    data["Checks"] = []
    assert _nltha_verdicts(data)["Dampers"] == "Absent"
    assert _nltha_verdicts(data)["Beams"] == "Not checked"


def test_a_complete_run_cannot_hide_another_run_missing_its_damper_rows():
    data = _damped_interval()
    data["Response"].extend([_row("M4", "Gorkha", "YX", ".7"), _row("M0", "Kobe", "XY", ".6")])
    assert _nltha_verdicts(data)["Dampers"] == "Not checked"
    assert _nltha_verdicts(data, "Kobe")["Dampers"] == "PASS"
    assert _nltha_verdicts(data, "Gorkha YX")["Dampers"] == "Not checked"


def test_strength_caption_points_to_each_runs_own_cores():
    for view in (sizes.VIEWS[1], sizes.VIEWS[2], sizes.VIEWS[4]):
        caption = sizes.STRENGTH[view]
        assert "39.6" not in caption and "63.4" not in caption
        assert "wall webs" in caption and "unconfined" in caption and "run" in caption


def test_misfiled_member_cannot_pass_the_run_summary():
    data = sizes.only(sizes.read(sizes.FOLDER), "M2")
    run = data["Response"][0]["run"]
    next(r for r in data["Checks"] if r["run"] == run and r["check"] == "damper_stroke")["member"] = "Columns"
    assert next(r for r in sizes.by_run(data) if r["run"] == run)["result"] == "Not checked"
    assert _nltha_verdicts(data)["Dampers"] == "Not checked"


def test_filtering_bars_does_not_resolve_ambiguous_evidence():
    data = _damped_interval()
    data["Response"].append(dict(data["Response"][0], bars="earlier"))
    assert _nltha_verdicts(sizes.only(data, sizes.EVERY, "latest"))["Dampers"] == "Not checked"


def test_check_families_cover_the_governing_list_exactly_once():
    assert tuple(sizes.FAMILY_CHECKS) == sizes.FAMILIES
    assert sorted(key for family in sizes.FAMILY_CHECKS.values() for key in family) == sorted(sizes.PLAIN)
