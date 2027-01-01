"""The published page of one finished run. No solver is started. [REF docs/source/tests/test_run_page.py.md]"""
import csv
import json

import pytest

from components.nonlinear_time_history import run_health, record_demands, report_tables, result_book, run_page
from test_result_book import _run


def row(check, use, storey=1, member="a", limit=1.):
    return dict(check=check, storey=storey, member=member, demand=use * limit, limit=limit, use=use)


ROWS = [row("drift", .5, 2, "X"), row("beam_shear_expected", .7, 1, "b7", 1000.), row("beam_shear_expected", .9, 2, "b9", 1000.), row("brace_tension", 1.1, 1, "12", 8000.)]


@pytest.fixture
def finished(tmp_path):
    folder = _run(tmp_path / "run", scale=2.)
    (folder / "Inputs.json").write_text(json.dumps(dict(layout="M1", model_sha256="a" * 64, plan=dict(
        event="Kobe", orientation="XY", limit_state="ULS", level="ELASTIC_TOWER", damping_percent=2.5, start_s=1.28, duration_s=7.5, peak_part=1))))
    return result_book.load_run(folder)


def test_a_page_holds_every_check_with_its_place_and_source(finished, tmp_path):
    archive = dict(url="https://example.org/window_01_M1.zip", sha256="b" * 64, bytes=5_000_000)
    values = run_page.write(finished, ROWS, tmp_path / "Runs" / "01_M1_Kobe_XY", archive=archive)
    names = {p.name for p in (tmp_path / "Runs" / "01_M1_Kobe_XY").iterdir()}
    assert {"README.md", "Checks.csv", "Use_By_Storey.csv", "Values.json", "01_Use.png", "02_Drift.png", "03_Top_Movement.png"} <= names
    text = (tmp_path / "Runs" / "01_M1_Kobe_XY" / "README.md").read_text(encoding="utf-8")
    assert "Every deciding check is met" in text and "0.90" in text and "b9" in text and record_demands.CHECKS["beam_shear_expected"].basis in text
    assert archive["url"] in text and "b" * 64 in text and "no design approval" in text and str(tmp_path) not in text
    assert values["highest_use"] == .9 and values["highest_check"] == "beam_shear_expected"                    # a side value of 1.1 does not decide
    checks = list(csv.DictReader((tmp_path / "Runs" / "01_M1_Kobe_XY" / "Checks.csv").open(encoding="utf-8-sig")))
    assert [(c["check"], c["counts"], c["storey"]) for c in checks] == [("drift", "decides", "2"), ("beam_shear_expected", "decides", "2"), ("brace_tension", "side value", "1")]
    storeys = list(csv.DictReader((tmp_path / "Runs" / "01_M1_Kobe_XY" / "Use_By_Storey.csv").open(encoding="utf-8-sig")))
    assert [(s["storey"], s["beam_shear_expected"], s["drift"]) for s in storeys] == [("1", "0.7", ""), ("2", "0.9", "0.5")]


def test_a_page_with_a_report_gives_curves_all_forces_and_both_files(finished, tmp_path):
    """The curves come from the report, as small pictures. Excel and Word are linked, because they are too large for the repository."""
    from components.nonlinear_time_history import run_report

    book = run_report.build(finished["folder"], tmp_path / "report", workbook=False, word=False, run=finished)
    assert finished["tables"] and {n for n, *_ in finished["figures"]} >= {"07_Base_Shear_Roof"} and (book / "figures" / "07_Base_Shear_Roof.png").is_file()
    finished["tables"]["Beams"] = report_tables.Table("Beams", "Beams", (report_tables.Column("storey", "Storey", "0"), report_tables.Column("member", "Member", "@"), report_tables.Column(
        "T_kNm", "Torsion (kN·m)")), [dict(storey=1, member="b1", T_kNm=-7.), dict(storey=2, member="b2", T_kNm=5.)])
    reports = [dict(kind="Excel workbook", url="https://example.org/a.xlsx", sha256="c" * 64, bytes=6_600_000)]
    values = run_page.write(finished, ROWS, tmp_path / "page", reports=reports)
    page = tmp_path / "page"
    text = (page / "README.md").read_text(encoding="utf-8")
    assert values["edition"] == run_page.EDITION and values["reports"] == reports and "[Excel workbook](https://example.org/a.xlsx), 6.6 MB" in text
    assert "Base_Shear_Roof.png" in text and (page / "Base_Shear_Roof.png").stat().st_size < 90_000
    peak, = [r for r in csv.DictReader((page / "Member_Peaks.csv").open(encoding="utf-8-sig")) if r["members"] == "Beams"]
    assert (peak["action"], peak["unit"], float(peak["peak"]), peak["storey"], peak["member"]) == ("Torsion", "kN·m", 7., "1", "b1")
    storeys = list(csv.DictReader((page / "Storeys.csv").open(encoding="utf-8-sig")))
    assert len(storeys) == 2 and float(storeys[1]["disp_X"]) > 0


def test_a_small_picture_keeps_the_colour_of_a_small_mark(tmp_path):
    """Two member types must not share one colour after the picture is made small."""
    from PIL import Image, ImageDraw

    image = Image.linear_gradient("L").resize((1840, 1200)).convert("RGB")
    draw, colours = ImageDraw.Draw(image), [(244, 114, 48), (242, 166, 0), (0, 184, 148)]
    for k, colour in enumerate(colours):
        draw.ellipse((100 + 60 * k, 100, 116 + 60 * k, 116), fill=colour)
    image.save(tmp_path / "big.png")
    run_page.small(tmp_path / "big.png", tmp_path / "small.png")
    with Image.open(tmp_path / "small.png") as made:
        made = made.convert("RGB")
        assert made.width == 920
        for k, colour in enumerate(colours):
            assert max(abs(a - b) for a, b in zip(made.getpixel((54 + 30 * k, 54)), colour)) < 25


def test_a_check_above_its_limit_is_named_first(finished, tmp_path):
    values = run_page.write(finished, ROWS + [row("coupling_turn", 1.2, 4, "c3")], tmp_path / "page")
    text = (tmp_path / "page" / "README.md").read_text(encoding="utf-8")
    assert "Above the limit" in text and "Every deciding check is met" not in text and values["above"] == ["coupling_turn"]


def test_the_list_of_runs_is_made_from_the_pages(finished, tmp_path):
    for name in ("02_M1_Kobe_XY", "01_M1_Kobe_XY"):
        run_page.write(finished, ROWS, tmp_path / "Runs" / name)
    assert run_page.write_list(tmp_path / "Runs", tmp_path / "Runs.csv", total=133, building="Trial 1") == 2
    assert "runs of the Trial 1 building" in (tmp_path / "Runs/README.md").read_text(encoding="utf-8")
    assert run_page.write_list(tmp_path / "Runs", tmp_path / "Runs.csv", total=133) == 2
    text = (tmp_path / "Runs" / "README.md").read_text(encoding="utf-8")
    assert "2 of 133" in text and text.index("01_M1_Kobe_XY/README.md") < text.index("02_M1_Kobe_XY/README.md")
    rows = list(csv.DictReader((tmp_path / "Runs.csv").open(encoding="utf-8")))
    assert len(rows) == 2 and rows[0]["layout"] == "M1" and rows[0]["members"] == "All deciding checks inside their limits" and float(rows[0]["top_X_mm"]) > 0


def test_a_run_with_incomplete_plate_forces_says_that_it_is_repeated(finished, tmp_path):
    run, rows = finished, ROWS
    group = dict(category="PIER", channels=["V_kN", "N_kN", "V_PLATE_kN"])
    members = run["members"]
    kept = dict(members.index) if members is not None else {}
    shear = dict(run, members=type("Members", (), dict(index=dict(kept, groups=[group]), time=(), group=lambda self, name: (_ for _ in ()).throw(KeyError(name))))())
    run_page.write(shear, rows, tmp_path / "shear")
    text = (tmp_path / "shear" / "README.md").read_text(encoding="utf-8")
    assert "**Remark.**" in text and "only the in-plane shear of the steel plates" in text and "after all other runs" in text
    run_page.write(run, rows, tmp_path / "plain")
    assert "**Remark.**" not in (tmp_path / "plain" / "README.md").read_text(encoding="utf-8")


def test_the_remark_counts_the_plate_forces():
    piers = lambda *names: [dict(category="BEAM", channels=["N_kN"]), dict(category="PIER", channels=["V_kN", *names])]
    six = [f"{n}_PLATE" for n in ("V", "N", "M", "V_OUT", "M_OUT", "T")]
    assert run_health.repeat_remark(run_health.plate_forces(piers(*six[:1]))) == "Repeat last: plate shear only"
    assert run_health.repeat_remark(run_health.plate_forces(piers(*six[:3]))) == "Repeat last: 3 of 6 plate forces"
    assert run_health.repeat_remark(run_health.plate_forces(piers(*six))) == "" == run_health.repeat_remark(run_health.plate_forces(piers()))


def test_every_page_names_the_highest_value_of_the_results(finished, tmp_path):
    """The page of M0 Chi-Chi XY said 0.66 and the results 0.68 on 1 January 2027, because the results also judge joints, columns bent in
    both directions and the wall shear beside the plate."""
    runs, page = tmp_path / "Runs", tmp_path / "Runs" / "01_M1_Kobe_XY"
    run_page.write(finished, ROWS, page)
    result = lambda use, **other: dict(dict(layout="M1", event="Kobe", direction="XY", part="1", member="Joints", compared="Shear over the strength of the joint concrete", check="joint_shear", use=str(use)), **other)
    checks = [result(.95, compared="Shear over the strength of the RC joint"), result(.9, member="Beams", check="beam_shear_expected"), result(3., layout="M2"), result(3., direction="YX"), result(3., part="2")]
    assert run_page.agree(runs, checks) == 1
    text, values = (page / "README.md").read_text(encoding="utf-8"), json.loads((page / "Values.json").read_text(encoding="utf-8"))
    assert "Every deciding check is met.** The highest use is **0.95**: joints, shear over the strength of the RC joint." in text and text.count("The highest use is") == 1
    assert values["highest_use"] == .95 and values["highest_check"] == "joint_shear" and values["above"] == []
    run_page.write_list(runs, tmp_path / "Runs.csv", total=133)
    assert "| **0.95** | Joints: shear over the strength of the RC joint |" in (runs / "README.md").read_text(encoding="utf-8")
    assert run_page.agree(runs, checks) == 0                                   # a page that agrees stays as it is
    run_page.agree(runs, [result(1.2)])
    text, values = (page / "README.md").read_text(encoding="utf-8"), json.loads((page / "Values.json").read_text(encoding="utf-8"))
    assert "**Above the limit: joints, shear over the strength of the joint concrete.** The highest use is **1.20**" in text
    assert values["above"] == ["joint_shear"] and values["members"] == "Above the limit: joint_shear"
