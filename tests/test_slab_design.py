"""Floor slab panels on beams: moments, steel, shear, deflection and vibration."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from components.nbc105 import slab_design as slab


def test_moment_coefficients_follow_table_26():
    assert slab.coefficients(1, 1.) == pytest.approx((.032, .024, .032, .024))
    assert slab.coefficients(4, 1.5) == pytest.approx((.075, .056, .047, .035))
    assert slab.coefficients(3, 1.25) == pytest.approx((.0545, .0415, .037, .028))
    assert slab.coefficients(6, 1.) == pytest.approx((0., .035, .045, .035))          # both long edges free, no moment over them
    with pytest.raises(ValueError):
        slab.coefficients(1, 2.1)


def test_panel_case_comes_from_its_continuous_edges():
    assert slab.panel_case(short=2, long=2) == 1 and slab.panel_case(short=1, long=2) == 2 and slab.panel_case(short=2, long=1) == 3
    assert slab.panel_case(short=1, long=1) == 4 and slab.panel_case(short=0, long=2) == 5 and slab.panel_case(short=2, long=0) == 6
    assert slab.panel_case(short=0, long=1) == 7 and slab.panel_case(short=1, long=0) == 8 and slab.panel_case(short=0, long=0) == 9


def test_hand_calculation_of_a_corner_panel():
    """6 m square corner panel, 150 mm, 480 mm beams: clear span 5.52 m, effective span 5.52 + 0.125 m."""
    row = slab.design_panel(6., 6., case=4, thickness=.15, dead=6.75, live=4., beam_width=.48, fck=45., fy=500.)
    assert row["span_m"] == pytest.approx(5.52 + .125)
    load = 1.2 * 6.75 + 1.5 * 4.
    assert row["load_kN_m2"] == pytest.approx(load)
    assert row["strips"]["short top"]["M_kNm_m"] == pytest.approx(.047 * load * row["span_m"] ** 2)
    top = row["strips"]["short top"]
    # M = 0.87 fy As d (1 - As fy / (b d fck)), IS 456 Annex G
    area = top["needed_mm2_m"]
    d = top["d_mm"]
    assert d == 150 - 20 - top["bar_mm"] / 2
    assert .87 * 500 * area * d * (1 - area * 500 / (1000 * d * 45)) / 1e6 == pytest.approx(top["M_kNm_m"], rel=1e-6)
    assert top["provided_mm2_m"] >= area and top["spacing_mm"] <= 300 and row["use"] < 1 and row["reason"] == ""
    assert row["frequency_Hz"] > 3 and row["deflection_mm"] < row["deflection_limit_mm"]


def test_too_thin_slab_fails_by_deflection():
    row = slab.design_panel(9., 9., case=9, thickness=.13, dead=6.25, live=4., beam_width=.48, fck=45., fy=500.)
    assert "DEFLECTION" in row["reason"] and row["use"] > 1


def test_least_steel_governs_a_lightly_loaded_panel():
    row = slab.design_panel(3., 4., case=1, thickness=.15, dead=6.75, live=1., beam_width=.48, fck=45., fy=500.)
    assert all(s["needed_mm2_m"] == pytest.approx(.0012 * 150 * 1000) for s in row["strips"].values())
    assert min(s["provided_mm2_m"] for s in row["strips"].values()) >= 180 and row["reason"] == ""


def test_frequency_of_a_hinged_square_plate():
    """pi / L^2 * sqrt(D / m) for a square plate, D = E t^3 / 12 (1 - nu^2)."""
    rigidity = 5000 * 45 ** .5 * 1e6 * .13 ** 3 / (12 * .96)
    assert slab.frequency(6., 6., 130., 7.45, 45.) == pytest.approx(3.14159265 / 36 * (rigidity / (7450 / 9.81)) ** .5)


def test_panels_read_spans_loads_and_edges_from_the_model():
    nodes, shells = {}, []
    def cell(name, x, y, w=3., z=3.8):
        tags = []
        for point in ((x, y), (x + w, y), (x + w, y + w), (x, y + w)):
            tag = next((k for k, v in nodes.items() if v == [*point, z]), None) or str(len(nodes) + 1)
            nodes[tag] = [*point, z]
            tags.append(int(tag))
        shells.append(dict(category="FLOOR", object=name, nodes=tags, area=w * w, properties=dict(thickness=.15, material="M45")))
    for name, x0 in (("A", 0.), ("B", 6.)):
        for dx in (0., 3.):
            for dy in (0., 3.):
                cell(name, x0 + dx, dy)
    load = [dict(source=f"AREA:{n}", load_class=kind, unfactored_kN=kn) for n in "AB" for kind, kn in (("DEAD", "243"), ("LIVE", "144"))]
    found = slab.panels(dict(nodes=nodes, shells=shells), load)
    assert [(p["slab"], p["lx_m"], p["ly_m"], p["dead"], p["live"]) for p in found] == [("A", 6., 6., 6.75, 4.), ("B", 6., 6., 6.75, 4.)]
    assert all(p["case"] == 7 for p in found)            # one edge continuous


def test_plate_solution_gives_the_textbook_values():
    """Square plate under uniform load, Timoshenko and Woinowsky-Krieger, Tables 8 and 35: 0.00406 hinged and 0.00126 fixed."""
    sag, mx, my = slab.plate(9, 1.)
    assert sag == pytest.approx(.00406, rel=.01) and mx == pytest.approx(my) and mx == pytest.approx(.0368 * 1.2, rel=.02)
    assert slab.plate(1, 1.)[0] == pytest.approx(.00126, rel=.03)
    assert slab.plate(9, 1.5)[0] == pytest.approx(.00772, rel=.01)
    assert slab.plate(6, 1.5)[0] > slab.plate(5, 1.5)[0]            # free turning at the long edges sags more


def test_deflection_uses_the_two_way_plate():
    """An uncracked panel sags by the plate value, with creep on the lasting load and shrinkage added."""
    row = slab.design_panel(4., 4., case=9, thickness=.15, dead=3.75, live=0., beam_width=.4, fck=45., fy=500., self_weight=3.75)
    span, modulus = row["span_m"], 5000 * 45 ** .5
    now = slab.plate(9, 1.)[0] * 3.75 * span ** 4 / (modulus * .15 ** 3 / 12 / .96 * 1e3) * 1e3
    bottom = row["strips"]["short bottom"]
    pt = 100 * bottom["provided_mm2_m"] / (1e3 * bottom["d_mm"])
    shrink = .125 * .72 * pt ** .5 * .0003 / 150 * (span * 1e3) ** 2
    assert row["deflection_mm"] == pytest.approx(2.6 * now + shrink) and row["later_deflection_mm"] == pytest.approx(1.6 * now + shrink)


def test_every_panel_of_a_floor_becomes_one_named_row():
    nodes = {str(n): [x, y, 3.8] for n, (x, y) in enumerate(((0, 0), (6, 0), (12, 0), (0, 6), (6, 6), (12, 6)), 1)}
    prop = dict(thickness=.14, material="M45")
    shells = [dict(category="FLOOR", object=o, nodes=n, area=36., properties=prop) for o, n in (("A", [1, 2, 5, 4]), ("B", [2, 3, 6, 5]))]
    loads = [dict(source=f"AREA:{o}", load_class=c, component=k, unfactored_kN=v) for o in "AB"
             for c, k, v in (("DEAD", "self_weight_floor", 126.), ("DEAD", "area", 54.), ("LIVE", "area", 72.))]
    a, b = slab.design(dict(nodes=nodes, shells=shells), loads, beam_width=.48)
    assert (a["slab"], b["slab"], a["fck_MPa"], a["thickness_mm"]) == ("A", "B", 45., 140.)
    assert (a["dead_kN_m2"], a["live_kN_m2"]) == (5., 2.) and a["case"] == b["case"] == slab.panel_case(short=0, long=1)
    assert a["use"] == pytest.approx(b["use"]) and a["shear_kN_m"] == pytest.approx((1.2 * 5 + 1.5 * 2) * (6 - .48) / 2)


AFTER_OPENSEES = """
import openseespy.opensees as ops
ops.model("basic", "-ndm", 3, "-ndf", 6)
ops.section("ElasticMembranePlateSection", 1, 3.e7, .2, .2, 0.)
for i in range(9):
    for j in range(5):
        ops.node(1 + i + 9 * j, .25 * i, 0., .3 * j)
        if not i:
            ops.fix(1 + 9 * j, 1, 1, 1, 1, 1, 1)
for i in range(8):
    for j in range(4):
        a = 1 + i + 9 * j
        ops.element("ShellMITC4", 1 + i + 8 * j, a, a + 1, a + 10, a + 9, 1)
ops.timeSeries("Linear", 1)
ops.pattern("Plain", 1, 1)
ops.load(9, 0., 0., 1., 0., 0., 0.)
ops.constraints("Plain"); ops.numberer("RCM"); ops.system("BandGeneral")
ops.algorithm("Linear"); ops.integrator("LoadControl", 1.); ops.analysis("Static")
assert ops.analyze(1) == 0
from components.nbc105.slab_design import plate
print(*plate(3, 1.5))
"""


def test_the_plate_runs_after_an_opensees_solution_without_special_settings():
    """OpenSees and NumPy bring one thread library each, and Python stops when both start. The plate must not start NumPy's."""
    pytest.importorskip("openseespy.opensees")
    env = {k: v for k, v in os.environ.items() if k not in ("MKL_THREADING_LAYER", "OMP_NUM_THREADS", "KMP_DUPLICATE_LIB_OK")}
    run = subprocess.run([sys.executable, "-c", AFTER_OPENSEES], cwd=Path(__file__).parents[1], env=env, capture_output=True, text=True,
                         timeout=60)
    assert run.returncode == 0, run.stderr[:300]
    assert [float(v) for v in run.stdout.split()[-3:]] == pytest.approx([.00354538670558, .0471368303061, .0273158870955], rel=1e-9)
