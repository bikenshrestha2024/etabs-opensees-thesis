"""Finished runs against confined and real strengths. [REF docs/validation/20261231_NONLINEAR_STRENGTH/README.md]"""
import csv
import importlib
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs/validation/20261231_NONLINEAR_STRENGTH"
REPORT = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NONLINEAR_STRENGTH"


@pytest.fixture
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(FOLDER))
    return importlib.import_module("review_runs"), importlib.import_module("brace_test")


def _table(name):
    with (REPORT / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_a_buckled_brace_keeps_the_force_of_the_tests_up_to_twice_its_yield(scripts):
    pytest.importorskip("openseespy.opensees")
    rows, curve = scripts[1].compare()
    at = {r["ductility"]: r for r in rows}
    assert at[2]["slenderness"] == pytest.approx(.468, abs=.001)
    assert at[2]["tests_kN"] == pytest.approx((.058 + .23 * .468 ** -1.4) * 8376, rel=.003)
    assert abs(at[2]["model_second_kN"] - at[2]["tests_kN"]) < at[2]["tests_scatter_kN"]
    assert at[5]["model_over_tests"] > 1.2                                   # no local buckling and no fracture in the model
    assert 7523 < -curve[:, 1].min() < 8376 < curve[:, 1].max()


def test_the_largest_use_of_a_storey_keeps_its_run(scripts):
    row = lambda storey, use: dict(check="beam_core", storey=storey, member="B1", demand=use, limit=1., use=use)
    runs = [dict(name="M0", rows=[row(1, .2), row("2", .5)]), dict(name="M5", rows=[row(1, .4), row(2, .3)])]
    assert [(r["storey"], r["run"], r["use"]) for r in scripts[0].by_storey(runs, {})] == [(1, "M5", .4), (2, "M0", .5)]


def test_a_reference_can_carry_a_safety_factor(scripts):
    runs = [dict(name="M0", job="a", rows=[dict(check="beam_shear_expected", storey=3, member="B", use=.6)]), dict(name="M1", job="b", rows=[])]
    row, = scripts[0].table_of(runs, [("Beams", "Shear", "beam_shear_expected", 1 / .75)], dict(a={}, b={}))
    assert (row["M0"], row["M1"], row["run"]) == (pytest.approx(.8), None, "M0")


def test_six_legs_add_half_of_the_hoop_steel_and_change_nothing_else(scripts):
    zone = dict(width_mm=950, hoops=dict(legs=4, provided_mm2_per_m=8042., bar_mm=16))
    more = scripts[0]._with_legs(zone)
    assert more["hoops"] == dict(legs=6, provided_mm2_per_m=pytest.approx(12063.), bar_mm=16) and more["width_mm"] == 950
    assert zone["hoops"]["legs"] == 4
    assert scripts[0]._with_legs(dict(hoops=dict(legs=8, provided_mm2_per_m=9.)))["hoops"]["provided_mm2_per_m"] == 9.


def test_every_published_member_is_inside_its_limit():
    rows = _table("Members")
    assert {"Beams", "Columns", "Shear walls", "Steel plates", "Coupling beams", "Braces", "Dampers", "Storeys"} == {r["member"] for r in rows}
    assert max(float(r["largest"]) for r in rows) < 1


def test_the_final_sizes_show_the_values_of_these_runs():
    with (REPORT.parent / "FINAL_SIZES/Beams_By_Storey.csv").open(encoding="utf-8", newline="") as f:
        shown = {int(r["storey"]): float(r["nonlinear"]) for r in csv.DictReader(f)}
    found = {}
    for r in _table("Use_By_Storey"):
        if r["check"] in ("beam_core", "beam_shear_expected"):
            found[int(r["storey"])] = max(found.get(int(r["storey"]), 0.), float(r["use"]))
    assert shown == pytest.approx(found)


def test_a_thicker_plate_lowers_the_strain_less_than_its_thickness_grows(scripts):
    now, thicker = scripts[0].thicker_plates(.002, others=(80.,))
    # hand sum per mm of wall: 33,541 × (600 − t − 6.55) + 200,000 × (t + 6.55)
    assert thicker["stiffness"] == pytest.approx((33541 * 513.45 + 2e5 * 86.55) / (33541 * 538.45 + 2e5 * 61.55), abs=.001)
    assert now["strain"] == .002 and thicker["strain"] == pytest.approx(.002 / thicker["stiffness"])
    assert thicker["strain"] > .0017                                        # 45 % more plate still yields


def test_unfinished_layouts_are_named_until_their_run_is_there(scripts):
    names = [f"M{k} Gorkha XY" for k in range(7)]
    assert scripts[0].missing(names) == []
    assert scripts[0].missing(names[:3] + names[4:]) == ["M3 with Gorkha XY is still running. The same command adds it to this report."]


def test_the_brace_table_separates_the_shortening_after_buckling():
    """The limit of ANSI/AISC 342-22 Table C3.4 is for the part after buckling, not for the whole shortening."""
    import csv

    folder = Path(__file__).parents[1] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NONLINEAR_STRENGTH"
    table = lambda name: list(csv.DictReader((folder / name).open(encoding="utf-8-sig")))
    members = {r["compared"]: r for r in table("Members.csv") if r["member"] == "Braces"}
    for run in ("M1 Gorkha XY", "M3 Gorkha XY", "M5 Gorkha XY"):
        rows = [r for r in table("Braces.csv") if r["run"] == run]
        assert all(0 <= float(r["after_buckling_mm"]) <= float(r["shortening_mm"]) for r in rows)
        assert max(float(r["after_buckling_mm"]) / float(r["shortening_limit_mm"]) for r in rows) == pytest.approx(float(members["Shortening over the limit"][run]), abs=2e-3)
        assert max(float(r["after_yield_mm"]) / float(r["extension_limit_mm"]) for r in rows) == pytest.approx(float(members["Extension over the limit"][run]), abs=2e-3)


def test_a_brace_one_millimetre_thicker_helps_only_the_brace():
    rows = {(r["member"], r["compared"].split(" (")[0]): (float(r["mm20"]), float(r["mm21"])) for r in _table("Braces_21mm")}
    before, after = rows["Braces", "Shortening over the limit"]
    assert after < before < .3
    assert all(abs(b - a) < .02 for (member, _), (a, b) in rows.items() if member in ("Shear walls", "Steel plates", "Storeys"))
    before, after = rows["Beams", "Shear and torsion over the design strength"]
    assert before < after < 1


def test_only_ties_that_hold_a_bar_count(scripts):
    bars = [(x, y, 1256.6) for y in (399., -399.) for x in (-264., 0., 264.)] + [(x, 0., 201.) for x in (-276., 276.)]
    section = ("BEAM", 650., 1050., 45., bars, 25., 10., 100., 40., 4, 3)
    model, drawn, bare = scripts[0].tied_sections(section)
    assert model == section
    assert drawn[9:] == (3, 3)                                              # four legs, three bars above and below
    assert bare[9:] == (3, 2)                                               # no tie at the side bars


def test_the_beam_core_holds_with_the_drawn_ties_alone():
    rows = _table("Beam_Ties")
    worst = {ties: max(float(r["use"]) for r in rows if r["ties"] == ties) for ties in {r["ties"] for r in rows}}
    assert len(worst) == 3
    assert max(worst.values()) < .6 and max(worst.values()) - min(worst.values()) < .05
