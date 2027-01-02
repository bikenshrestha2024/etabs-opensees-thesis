"""The coupling beam with the sign of its axial force and the whole wall section. [REF docs/source/components/ui/size_results.py.md]"""
import csv
import math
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


def test_the_table_has_both_comparisons_for_every_published_run():
    data = size_results.read(size_results.FOLDER)
    runs = {r["run"] for r in data["Response"]}
    for key in ("coupling_signed", "wall_section"):
        rows = [r for r in data["Sections"] if r["check"] == key]
        assert len(rows) == len({r["run"] for r in rows}) and {r["run"] for r in rows} <= runs and len(rows) >= 44
        assert all(0 < float(r["use"]) <= float(r["beside"]) + 1e-6 for r in rows if key == "coupling_signed")


def test_update_reads_only_new_runs(real_sections, tmp_path, monkeypatch):
    read = []
    row = lambda job: [dict.fromkeys(real_sections.FIELDS, 1) | dict(run=job, check=k) for k in ("coupling_signed", "wall_section")]
    monkeypatch.setattr(real_sections, "read", lambda top: read.append(top.name) or row(top.name))
    assert len(real_sections.update([tmp_path / "A"], tmp_path, start=tmp_path)) == 2
    assert len(real_sections.update([tmp_path / "A", tmp_path / "B"], tmp_path, start=tmp_path)) == 4
    assert read == ["A", "B"]
    with (tmp_path / "Sections.csv").open(encoding="utf-8", newline="") as source:
        assert [r["run"] for r in csv.DictReader(source)] == ["A", "A", "B", "B"]


def test_reports_show_both_comparisons(real_sections, tmp_path, monkeypatch):
    from docx import Document
    from openpyxl import load_workbook
    import size_report

    data = size_results.read(size_results.FOLDER)
    wall_row, beam_row = (next(r for r in size_results.sections(data) if r["check"] == k) for k in ("wall_section", "coupling_signed"))
    assert wall_row["use"] == max(float(r["use"]) for r in data["Sections"] if r["check"] == "wall_section") < wall_row["beside"]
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
    assert "## Whole sections at the real strength" in (tmp_path / "README.md").read_text(encoding="utf-8")
