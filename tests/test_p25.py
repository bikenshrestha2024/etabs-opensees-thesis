"""Regression checks for isolated P25 recalculations and their separate comparison rows."""

import math

import numpy as np
import pytest

from components.nbc105 import p25, p25_review, p25_schedule, r90_plate_audit


def test_same_plate_mass_basis_as_history_export_and_complementary_sections():
    assert (p25.STEEL - 24.992618) * 80.75 == pytest.approx(4200.2824715)
    assert p25.T == 0.025
    assert p25.T + p25.EF * p25.TE == pytest.approx(0.6)
    assert p25.T**3 + p25.EF * p25.TE**3 == pytest.approx(0.6**3)
    assert p25.STEEL != p25.SHS


def test_unique_nodes_and_forces():
    block = {
        "nodes": np.array([2, 1]),
        "tags": np.array([7, 8]),
        "sizes": np.array([12, 24]),
        "displacements": np.zeros((2, 6)),
        "global_end_forces": np.zeros(36),
    }

    def check(b):
        p25_review.audit_arrays(b, np.array([1, 2]), np.array([7, 8]))

    check(block)
    for invalid in (
        {"tags": np.array([7, 7])},
        {"nodes": np.array([1, 1])},
        {"global_end_forces": np.zeros(35)},
        {"displacements": np.full((2, 6), np.nan)},
    ):
        with pytest.raises(ValueError):
            check(block | invalid)


def test_steel_cut_uses_m_and_kn_no_second_thickness_factor():
    demand = np.array([[-500.0, -100.0, 0.0, 0.0, -50.0, 0.0]])
    assert p25_review.yield_screen(demand, 2.0)[0] == pytest.approx(
        math.hypot(13, math.sqrt(3) * 3)
    )


def test_net_boundary_uses_same_web_and_does_not_credit_steel_plate():
    row = {
        "end_zone_mm": 400,
        "thickness_mm": 600,
        "fck_MPa": 45,
        "length_mm": 2000,
        "end_bars": [12, 32],
        "web_ratio": 0.01,
    }
    new = p25_schedule.net_wall(row)
    assert new["thickness_mm"] == 575 and row["thickness_mm"] == 600
    assert new["web_ratio"] * 575 == pytest.approx(6.0)
    assert 0.038 < new["end_ratio"] < 0.04
    assert new["end_schedule"] == "8D32 + 4D28"


def test_strength_screens_never_choose_larger_capacity_as_rc():
    wall = {
        "length_mm": 2000,
        "thickness_mm": 600,
        "plate_mm": 25,
        "horizontal_ratio": 0.01,
        "fck_MPa": 45,
    }
    row = r90_plate_audit.material_rows(wall, 500, 9000, 6200, 5100)
    assert row["plate_mean_MPa"] == pytest.approx(124.0)
    assert row["plate_only_kN"] == pytest.approx(7165.384615)
    assert row["plate_whole_demand_use"] > 1
    assert row["rc_link_NBC_MPa"] == pytest.approx(5100 / (0.8 * 2 * 0.575) / 1000)
    assert row["rc_link_ACI_use"] > row["rc_link_NBC_MPa"] * 0.8 / 5
    assert row["release"] == "OPEN"
    with pytest.raises(ValueError):
        r90_plate_audit.material_rows(wall, 500, 9000, float("nan"), 5100)
    bare = r90_plate_audit.material_rows(dict(wall, plate_mm=0), 500, 700, 0, 700)
    assert bare["plate_whole_demand_use"] is None
    assert bare["rc_link_ACI_use"] == bare["ACI_total_use"]


def test_tcl_parity_reads_each_tag_once(tmp_path):
    from components.nbc105.p25_parity import check

    layout = tmp_path / "M0"
    folder = layout / "M0_tcl_trial"
    folder.mkdir(parents=True)
    py = layout / "analysis"
    py.mkdir()
    supports = np.zeros((32, 7))
    supports[:, 0] = np.arange(32)
    for dest in (folder, py):
        np.savetxt(dest / "gravity_supports.csv", supports, delimiter=",")
    (folder / "complete.txt").write_text("gravity")
    (folder / "gravity_nodes.csv").write_text("node\n2\n3\n")
    (folder / "gravity_elements.csv").write_text("element,components\n9,12\n")
    np.zeros(24).tofile(folder / "gravity_domain.bin")
    np.savez(
        py / "gravity_domain.npz",
        nodes=[2, 3],
        tags=[9],
        sizes=[12],
        displacements=np.zeros((2, 6)),
        global_end_forces=np.zeros(12),
    )
    assert check(layout)["supports"] == 32
    (folder / "gravity_nodes.csv").write_text("node\n2\n2\n")
    with pytest.raises(ValueError):
        check(layout)


def test_published_plate_checks_and_dashboard():
    import csv
    from pathlib import Path

    from components.nbc105.p25_dashboard import html

    path = (
        Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    )

    def read(stem):
        with (path / (stem + ".csv")).open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    assert len(read("Proposed_checks")) == 825
    assert p25_review.score(read("Proposed_checks")) == (449275, 0)
    assert p25_review.score(read("Combinations")) == (449275, 2246)
    assert len(read("Proposed_net_shear")) == 4725
    assert all(x["result"] == "CHECKED" for x in read("Proposed_net_shear"))
    assert sum(x["result"] == "FLAG" for x in read("Proposed_Annex_B")) == 396
    assert sum(x["local_screen"] == "SHORT" for x in read("Piers")) == 700
    assert all(x["status"] == "SOURCE MATCH" for x in read("Source_check"))
    assert html(path) == (path / "P25.html").read_text("utf8")
    assert all(x["status"].endswith("DETAIL OPEN") for x in read("Diagonal_trial"))


def test_minimum_retained_steel_cannot_be_dropped():
    from components.nbc105 import rc_section_design as rc

    demand = np.zeros(1)
    args = {
        "width": 480,
        "depth": 1000,
        "edge": 55,
        "fck": 45,
        "fy": 500,
        "column_face": True,
    }
    a, b, _, _ = rc.select_beam_faces(
        demand, demand, demand, minimum_areas=(4000, 3000), **args
    )
    assert a.area >= 4000 and b.area >= 3000
    with pytest.raises(ValueError):
        rc.select_beam_faces(demand, demand, demand, minimum_areas=(1e6, 0), **args)


def test_a_model_that_already_has_the_plate_does_not_get_a_second_one(tmp_path):
    """The study Common480_SHS350x16_R90x14_P25 carries the plate in its model. Adding it here would count weight and stiffness twice."""
    from types import SimpleNamespace

    from components.nbc105 import p25, r90_plate_static

    wall = dict(category="SHEAR WALL", object="1", nodes=[1, 2, 3, 4], area=1., properties=dict(thickness=.6, weight=24.992618, steel_plate_m=.025))
    case = SimpleNamespace(root=tmp_path / "M1", payload=dict(shells=[wall]))
    with pytest.raises(ValueError, match="already has a steel plate"):
        p25.plan(case, tmp_path / "M1.py")
    with pytest.raises(ValueError, match="already has a steel plate"):
        r90_plate_static.trial(case)
