"""The coupling beam with the sign of its axial force and the whole wall section. [REF docs/source/components/ui/size_results.py.md]"""
import csv
import math
import re
from pathlib import Path
import shutil

import numpy as np
import pytest

from components.ui import size_results

FINAL = Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS"


@pytest.fixture
def real_sections(monkeypatch):
    monkeypatch.syspath_prepend(str(FINAL))
    import real_sections
    return real_sections


def wall(**changes):
    return dict(length_mm=2000., thickness_mm=600., plate_mm=55., end_zone_mm=400., end_bars=[6, 36.], vertical_steel_mm2=20068.5, fck_MPa=45.) | changes


def test_only_tension_loads_the_diagonals_of_a_coupling_beam(real_sections):
    cage = dict(diagonal_provided_mm2=14 * math.pi * 32 ** 2 / 4, diagonal_angle_deg=30.)
    strength = 2 * cage["diagonal_provided_mm2"] * .55 * .5
    use, bound, _ = real_sections.beam_use(np.array([strength, strength / 2, strength / 2]), np.array([0., -1000., 1000.]), np.array([0., 100., 100.]), cage, 550., 2.)
    extra = 1000 * math.tan(math.radians(30)) / strength
    assert use == pytest.approx([1., .5 + 100 / strength, .5 + 100 / strength + extra])      # compression adds nothing
    assert bound == pytest.approx([1., use[2], use[2]])                                       # the earlier comparison counts both alike


def test_wall_strength_follows_the_hand_calculation(real_sections):
    axial, moment = real_sections.wall_curve(wall(), 36.)
    steel, plate = 20068.5 * 550 / 1e3, 2000 * 55 * 379.5 / 1e3
    assert axial[0] == pytest.approx(-steel - plate) and moment[0] == moment[-1] == 0
    assert axial[-1] == pytest.approx(.85 * 36 * (2000 * 545 - 20068.5) / 1e3 + steel + plate)
    bend = np.interp(0, axial[1:-1], moment[1:-1])
    # Without plate and web bars, pulled bars of area A at 1.8 m and a pressed block of depth a give M = A fy (d - a / 2), ACI 318-25 §22.2.
    area = 6 * math.pi * 36 ** 2 / 4
    plain = real_sections.wall_curve(wall(plate_mm=0., vertical_steel_mm2=2 * area), 36.)
    load = 3000.                                                                                # kN
    block = (area * 550 + load * 1e3) / (.85 * 36 * 600)
    hand = (area * 550 * (1800 - block / 2) + load * 1e3 * (1000 - block / 2)) / 1e6
    assert hand < np.interp(load, plain[0][1:-1], plain[1][1:-1]) < 1.05 * hand                 # the pressed bars are not in the hand value
    assert bend > 55 * 2000 ** 2 / 4 * 379.5 / 1e6                                              # more than the plate alone
    assert real_sections.wall_use((axial, moment), axial[[5, 80, 150]], moment[[5, 80, 150]]) == pytest.approx([1, 1, 1], abs=1e-6)
    assert real_sections.wall_use((axial, moment), np.array([0.]), np.array([-2 * bend])) == pytest.approx([2.], rel=.01)
    confined = real_sections.wall_curve(wall(), 52.)[1]
    assert confined.max() > moment.max()


def test_plate_and_bars_of_the_same_steel_give_the_same_wall(real_sections):
    """The stiffness of the plate once entered in kN/m² beside bars in MPa. Codex found it on 2 January 2027. Steel is steel, so both must agree."""
    plated = wall(end_bars=[6, 36.], thickness_mm=600.)
    area = math.pi * 36 ** 2 / 4
    bars = wall(plate_mm=0., end_bars=[6 + 55 * 400 / area, 36.], vertical_steel_mm2=20068.5 + 55 * 2000)
    for fy in (345., 379.5):
        a, b = (real_sections.wall_curve(w, 36., fy, fy) for w in (plated, bars))
        assert a[0] == pytest.approx(b[0], rel=1e-9, abs=1e-6) and a[1] == pytest.approx(b[1], rel=1e-9, abs=1e-6)
    # A plate far below yield follows its strain: 200,000 MPa times 0.003 (c - x) / c.
    elastic = real_sections.wall_curve(wall(vertical_steel_mm2=12 * area), 36., 1e-9, 1e9)
    x = (np.arange(400) + .5) * 5
    depth = 2000 * np.geomspace(.01, 1.2, 160)[120]
    stress, pressed = .003 * (depth - x) / depth * 2e5, x < (.85 - .05 * 8 / 7) * depth
    net = np.where((x < 400) | (x > 1600), 545 * 5 - 12 * area / 160, 545 * 5)
    assert elastic[0][121] == pytest.approx(((stress * 55 * 5).sum() + .85 * 36 * (pressed * net).sum()) / 1e3, rel=1e-6)


def test_only_model_builders_take_the_stiffness_in_kn_per_m2():
    """``wall_steel_plates.E`` is in kN/m². Every strength check works in MPa, so none may import it."""
    root = Path(__file__).resolve().parents[1]
    takes = re.compile(r"wall_steel_plates import [^\n]*\bE\b|(?<![\"'.\w])(?:wall_steel_plates|steel|plate|plates|web|wp|wsp)\.E\b(?! */ *1e|/1000| *==)")
    found = {p.relative_to(root).as_posix() for base in ("components", "tools", "docs/validation/20261231_FINAL_RUNS", "docs/validation/20270102_FORM46", "docs/validation/20270102_NBC_BOOK")
             for p in (root / base).rglob("*.py") if takes.search(p.read_text(encoding="utf-8-sig"))}
    assert found == {"components/nbc105/p28_interaction.py"}                    # builds an OpenSees section in kN and m


def test_the_table_has_both_comparisons_for_every_published_run():
    data = size_results.read(size_results.FOLDER)
    runs = {r["run"] for r in data["Response"]}
    for key in ("coupling_signed", "wall_section"):
        rows = [r for r in data["Sections"] if r["check"] == key]
        assert len(rows) == len({r["run"] for r in rows}) and {r["run"] for r in rows} <= runs and len(rows) >= 44
        assert all(0 < float(r["use"]) <= float(r["beside"]) + 1e-6 for r in rows if key == "coupling_signed")
        assert all(float(r["use_345"]) > float(r["use"]) if key == "wall_section" else not r["use_345"] for r in rows)      # the weaker plate always uses more


def test_the_published_values_equal_the_separate_replay():
    """Codex repeats the wall section from the raw histories with its own program. Both must give one value for a run."""
    from components.ui import wall58
    import gzip
    import json

    replay = {r["Run"]: r for r in json.loads(gzip.decompress((wall58.STORE / "Wall58.json.gz").read_bytes()))}
    rows = [r for r in size_results.read(size_results.FOLDER)["Sections"] if r["check"] == "wall_section" and r["run"] in replay]
    assert len(rows) >= 44
    for r in rows:
        mine, other = (float(r["use"]), float(r["use_345"]), r["place_345"]), replay[r["run"]]
        assert mine == (pytest.approx(other["Expected D/C"], abs=6e-6), pytest.approx(other["Model Fy D/C"], abs=6e-6), other["Model pier"]), r["run"]


def test_update_reads_only_new_runs(real_sections, tmp_path, monkeypatch):
    read = []
    row = lambda job: [dict.fromkeys(real_sections.FIELDS, 1) | dict(run=job, check=k) for k in ("coupling_signed", "wall_section")]
    monkeypatch.setattr(real_sections, "read", lambda top: read.append(top.name) or row(top.name))
    assert len(real_sections.update([tmp_path / "A"], tmp_path, start=tmp_path)) == 2
    assert len(real_sections.update([tmp_path / "A", tmp_path / "B"], tmp_path, start=tmp_path)) == 4
    assert read == ["A", "B"]
    with (tmp_path / "Sections.csv").open(encoding="utf-8", newline="") as source:
        assert [r["run"] for r in csv.DictReader(source)] == ["A", "A", "B", "B"]


def test_a_new_run_needs_no_second_replay(monkeypatch):
    """Forms 46 and 47 take a run that the replay does not hold from the shared table, so both agents show one value after every run."""
    from components.ui import wall58

    data, records = size_results.read(size_results.FOLDER), wall58.archive()
    gone = records[-1]
    monkeypatch.setattr(wall58, "archive", lambda: records[:-1])
    found = wall58.envelopes(data)[gone["Run"]]
    for basis in ("Model", "Expected"):
        value = f"{basis} Fy D/C" if basis == "Model" else "Expected D/C"
        assert found[value] == pytest.approx(gone[value], abs=6e-6) and found[f"{basis} pier"] == gone[f"{basis} pier"]
        for field in ("time (s)", "N (kN)", "V (kN)", "M (kNm)"):
            assert found[f"{basis} {field}"] == pytest.approx(gone[f"{basis} {field}"], abs=.06), field
    assert found["Reduced Fy D/C"] is None and found.keys() == gone.keys()       # the 310.5 MPa case stays with the replay
    monkeypatch.undo()
    assert wall58.envelopes(data)[gone["Run"]] == gone


def test_rows_from_before_the_correction_are_read_again(real_sections, tmp_path, monkeypatch):
    monkeypatch.setattr(real_sections, "read", lambda top: [dict.fromkeys(real_sections.FIELDS, 2) | dict(run=top.name, check=k) for k in ("coupling_signed", "wall_section")])
    (tmp_path / "Sections.csv").write_text("run,check,use,beside\nA,coupling_signed,1,1\nA,wall_section,1,1\n", encoding="utf-8")
    assert [r["use"] for r in real_sections.update([tmp_path / "A"], tmp_path, start=tmp_path)] == [2, 2]


def test_reports_show_both_comparisons(real_sections, tmp_path, monkeypatch):
    from docx import Document
    from openpyxl import load_workbook
    import size_report

    data = size_results.read(size_results.FOLDER)
    wall_row, beam_row = (next(r for r in size_results.sections(data) if r["check"] == k) for k in ("wall_section", "coupling_signed"))
    assert wall_row["use"] == max(float(r["use_345"]) for r in data["Sections"] if r["check"] == "wall_section") < wall_row["beside"]      # the strength in the model leads
    assert wall_row["expected"] == max(float(r["use"]) for r in data["Sections"] if r["check"] == "wall_section") < wall_row["use"] and beam_row["expected"] is None
    assert beam_row["use"] < beam_row["beside"] and beam_row["decided_by"] == "Rotation" and wall_row["decided_by"] == "Strain of the steel plate"
    excel, word = size_report.office(size_results.FOLDER, tmp_path)
    book = load_workbook(excel, read_only=True)
    try:
        assert sum(1 for _ in book["Whole sections"].iter_rows(min_row=5)) >= len(data["Sections"])
    finally:
        book.close()
    assert any("Whole wall section" in p.text for p in Document(word).paragraphs)
    for name in (*size_results.TABLES, *size_results.MORE):
        shutil.copyfile(size_results.FOLDER / f"{name}.csv", tmp_path / f"{name}.csv")
    monkeypatch.setattr(size_report, "pictures", lambda target, data: ())
    size_report.page(tmp_path, [dict(r, use=float(r["use"])) for r in data["Checks"]])
    assert "## Whole sections" in (tmp_path / "README.md").read_text(encoding="utf-8")
