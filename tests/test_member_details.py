"""Data of every designed member: strengths, cover, bars, hoops and curves. [REF docs/source/components/nbc105/member_details.py.md]"""
import collections
import csv
import json
import math
from pathlib import Path

import numpy as np
import pytest

from components.nbc105 import member_details as details

ROOT = Path(__file__).resolve().parents[1]
LAYOUTS = [f"M{k}" for k in range(7)]


def value(rows, group, item):
    return next(v for g, i, v in rows if (g, i) == (group, item))


def test_every_layout_has_all_its_members():
    braces, dampers = dict(M1=20, M3=56, M4=36, M5=112, M6=72), dict(M2=20, M4=20, M6=40)
    for layout in LAYOUTS:
        found = collections.Counter(m["family"] for m in details.members(layout))
        assert found["Beam"] == 750 and found["Column"] == 450 and found["Shear wall"] == 225 and found["Coupling beam"] == 100
        assert found["Steel brace"] == braces.get(layout, 0) and found["Damper"] == dampers.get(layout, 0)


def test_members_can_be_picked_by_storey():
    beams = details.members("M3", "Beam", 13)
    assert len(beams) == 30 and {m["storey"] for m in beams} == {13}
    assert details.storeys("M3", "Steel brace") == [13]
    assert {25} < set(details.storeys("M5", "Steel brace"))


def test_the_kinds_of_concrete_strength_are_named_apart():
    column = details.members("M0", "Column", 1)[0]
    rows = details.rows(column)
    assert value(rows, "Concrete", "Cube strength (grade)") == "45 MPa (M45)"
    assert value(rows, "Concrete", "Cylinder strength, unconfined").startswith("36 MPa")
    assert value(rows, "Concrete", "Design stress, gravity, ESM and MRSM").startswith("20.1 MPa")
    assert 56 < float(value(rows, "Concrete", "Confined strength inside the hoops").split()[0]) < 63
    assert value(rows, "Cover", "Clear cover to the hoop") == "40 mm"


def test_bars_and_hoops_come_from_the_published_tables():
    """The latest table drives the drawings. The earlier schedule is a reference only."""
    beam = next(m for m in details.members("M0", "Beam") if m["member"] == "251")
    rows = details.rows(beam, "START")
    assert details.bar_text(details.running_section(beam)) == dict(top="3Ø40", bottom="3Ø40", side="6Ø16")
    assert details.bar_text(details.sections()[beam["start"]]) == dict(top="5Ø32", bottom="5Ø32", side="6Ø16")
    assert value(rows, "Bars", "Top") == "5Ø32" and value(rows, "Bars", "Earlier schedule") == "earlier bars, top 3Ø40, bottom 3Ø40"
    assert value(rows, "Hoops", "Size and spacing") == "Ø10 at 100 mm"
    assert value(rows, "Hoops", "Legs") == "5 across the width, 5 over the depth"
    column = details.members("M0", "Column", 1)[0]
    for member in (beam, column):
        labels = [item for group, item, _ in details.rows(member) if group == "Bars"]
        assert labels.count("Earlier schedule") == 1
        assert all("January" not in item for item in labels)


def test_six_legs_or_more_above_the_braces():
    """28 beams of storey 13 above the braces. In the new table every main bar has its own leg: 4 to 6 in beams of 650 mm, 6 to 8 in beams of 950 mm."""
    legs = lambda m, find: {find(m, zone)["legs_y"] for zone in details.ZONES if m[zone.lower()]}
    assert sum(6 in legs(m, details.running_section) for m in details.members("M0", "Beam", 13)) == 28
    for m in details.members("M0", "Beam"):
        assert legs(m, lambda m, zone: details.sections()[m[zone.lower()]]) == {len([b for b in details.end_section(m, "START")["bars"] if b[1] > details.end_section(m, "START")["depth_mm"] / 2 - 110])}, m["member"]
        assert details.end_section(m, "START")["legs_y"] in ((6, 7, 8) if details.end_section(m, "START")["width_mm"] > 900 else (4, 5, 6))


def test_the_saved_strengths_are_those_of_the_model_code():
    from components.nonlinear_time_history import designed_reinforcement as model
    from components.nonlinear_time_history.bar_pack import frame_row
    from components.sections.column_confinement_option import resolve_ecu_coefficient

    saved = details.curves()["sections"]
    with (details.RUNNING / "Sections.csv").open(encoding="utf-8-sig", newline="") as file:
        raw = {**{r["id"]: r for r in csv.DictReader(file)}, **details.raw_sections()}
    assert set(saved) == set(raw) == {*details.sections(), *(s["id"] for s in details._running().values())}
    for name, row in raw.items():
        core = model.frame_core(frame_row(row)["model_section"], 36., .002, 550., resolve_ecu_coefficient())
        assert [saved[name][k] for k in ("fcc", "ecc", "ecu")] == pytest.approx([core[k] for k in ("fcc", "ecc", "ecu")], rel=1e-9)


def test_the_stress_strain_curves_reach_the_named_strengths():
    law = details.law("cover")
    assert max(law["stress"]) == pytest.approx(36, rel=1e-3)
    assert law["strain"][int(np.argmax(law["stress"]))] == pytest.approx(.002, abs=2e-4)
    for name, core in details.curves()["sections"].items():
        law = details.law(core["law"])
        assert max(law["stress"]) == pytest.approx(core["fcc"], rel=2e-3), name
        assert law["stress"][-1] == pytest.approx(0, abs=1e-6)              # the solver drops the core at its limit strain
    bar = details.law("bar")
    assert np.interp(.0028, bar["strain"], bar["stress"]) == pytest.approx(550, rel=.06)


def test_a_section_loop_takes_energy_and_reaches_its_moment():
    for name in ("3bb27e4c6cb75870", *(n for n, s in details.sections().items() if s["kind"] == "COLUMN")):
        loop = details.section_loop(name)
        turn, moment = np.array(loop["curvature"]), np.array(loop["moment"])
        assert np.trapezoid(moment, turn) > 0
        assert loop["yield_curvature"] > 0 and max(moment) > 1000 and min(moment) < -1000


def test_walls_name_plate_curtains_and_end_hoops():
    pier = next(m for m in details.members("M6", "Shear wall", 1) if m["length_m"] == 2)
    rows = details.rows(pier)
    assert value(rows, "Size", "Thickness") == "600 mm, of which 55 mm steel plate and 545 mm concrete"
    assert value(rows, "Bars", "Vertical, between the ends") == "Ø25 at 150 mm in two curtains"
    assert value(rows, "Bars", "Horizontal") == "Ø20 at 100 mm in two curtains"
    assert value(rows, "Bars", "Each end, 400 mm long") == "6Ø36"
    assert 51 < float(value(rows, "Concrete", "Confined strength inside the hoops").split()[0]) < 63


def test_exact_values_are_not_rounded_and_places_are_short():
    rows = details.rows(details.members("M0", "Beam", 13)[0])
    assert value(rows, "Bar steel", "Elastic modulus and hardening").startswith("199,948 MPa")
    assert value(details.rows(details.members("M2", "Damper")[0]), "Damper", "Spring in line") == "362,478 kN/m"
    assert " to " in value(rows, "Place", "Position") and not any(a == b for a, b in __import__("re").findall(r"([\d.-]+) to ([\d.-]+) m", value(rows, "Place", "Position")))


def test_coupling_beams_name_their_diagonals():
    found = {k: value(details.rows(details.members("M0", "Coupling beam", k)[0]), "Bars", "Each diagonal") for k in (1, 11, 18, 25)}
    assert found == {1: "14Ø32 at 24.8°", 11: "10Ø32 at 27.8°", 18: "6Ø36 at 29.0°", 25: "12Ø32 at 10.2°"}      # the roof has no wall above for steep bars
    rows = details.rows(details.members("M0", "Coupling beam", 25)[0])
    assert "2 m clear span" in value(rows, "Size", "Section")
    assert float(value(rows, "Shear hinge", "Strength Vn").split()[0].replace(",", "")) > 1000


def test_steel_braces_and_dampers():
    brace = details.members("M1", "Steel brace")[0]
    rows = details.rows(brace)
    assert value(rows, "Size", "Round tube") == "406.4 × 20 mm"
    assert value(rows, "Strength", "Compression, buckling") == "7,523 kN"
    damper = details.members("M2", "Damper")[0]
    rows = details.rows(damper)
    assert value(rows, "Damper", "Force law") == "F = 5,200 · v^0.4 kN, v in m/s"
    assert value(rows, "Damper", "Rated force and stroke") == "3,000 kN, ±125 mm"


def test_no_private_path_in_the_tables():
    for file in details.FOLDER.iterdir():
        text = file.read_text(encoding="utf-8-sig")
        assert "Users" not in text and ":\\" not in text, file.name


def test_the_source_of_the_curves_is_named():
    source = details.curves()["source"]
    assert source["study"] == "OutriggerBeamsT3" and len(source["design_sha256"]) == 64
    assert json.dumps(source).count("M0") >= 1


def test_strengths_agree_with_the_table_of_the_run_queue_tab():
    """One building, one set of strengths: the ranges of the drawn sections are the ones read from the models of the new runs."""
    with (ROOT / "docs/validation/20261231_FINAL_RUNS/Strengths.csv").open(encoding="utf-8-sig", newline="") as file:
        published = {r["element"]: r for r in csv.DictReader(file)}
    found = collections.defaultdict(list)
    curves = details.curves()
    for name, section in {r["id"]: details.section_of_row(r) for r in details._rows(details.BARS / "Sections.csv")}.items():
        kind = "Columns" if section["depth_mm"] == section["width_mm"] else "Beams"
        found[f"{kind} {section['width_mm']:.0f} × {section['depth_mm']:.0f}"].append(curves["sections"][name])
    found["Wall ends 600"] = list(curves["walls"].values())
    assert set(found) == set(published)
    for kind, cores in found.items():
        row = published[kind]
        assert (details.CUBE, curves["concrete"]["cylinder_MPa"]) == (float(row["cube_MPa"]), float(row["unconfined_cylinder_MPa"]))
        assert min(c["fcc"] for c in cores) == pytest.approx(float(row["confined_low_MPa"]), abs=.06) and max(c["fcc"] for c in cores) == pytest.approx(float(row["confined_high_MPa"]), abs=.06), kind
        assert min(c["ecu"] for c in cores) == pytest.approx(float(row["limit_strain_low"]), abs=6e-5) and max(c["ecu"] for c in cores) == pytest.approx(float(row["limit_strain_high"]), abs=6e-5), kind


def test_a_small_earthquake_loop_is_shown_enlarged():
    """Beside the calculated cycles the loop of a short run was only a small spot."""
    from components.ui import member_drawings

    member = details.members("M2", "Damper")[0]
    angle = [.1 * k for k in range(64)]
    loop = dict(run="M2 Kobe XY", where="damper", xlabel="Terminal movement (mm)", ylabel="Force (kN)", x=[3 * math.cos(a) for a in angle], y=[900 * math.sin(a) for a in angle])
    ax, = member_drawings.figure(member, "M2", "Hysteresis", loop=loop).axes
    assert len(ax.child_axes) == 1 and len(ax.child_axes[0].lines[0].get_xdata()) == 64
    assert [t.get_text() for t in ax.get_legend().get_texts()][:3] == [
        f"Calculated sine, ±{amplitude} mm, 2.30 s" for amplitude in (25, 50, 75)
    ]
    ax, = member_drawings.figure(member, "M2", "Hysteresis").axes
    assert not ax.child_axes
