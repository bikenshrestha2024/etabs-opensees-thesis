"""P25 coupling-beam force and dimensional checks without a solver."""

from types import SimpleNamespace

import numpy as np
import pytest

from components.nbc105 import p25_coupling as cb
from components.nbc105 import r90_plate_detail as detail
from components.nbc105 import rc_section_design as rc


def data(roof=False):
    z = 93.5 if roof else 2.3
    beam = {
        "beam": f"X6_Z{z}_gap8-10",
        "z_m": z,
        "wall_line": "X6",
        "opening_m": [8, 10],
        "wall_bar_face_mm": 80,
        "diagonal_bars": [4, 25],
        "diagonal_provided_mm2": 4 * rc.bar_area(25),
        "diagonal_angle_deg": 30,
        "span_m": 2,
        "depth_m": 1.5,
        "thickness_m": 0.6,
        "fck_MPa": 45,
        "seat_lengths_mm": [2000, 2000],
        "width_matches_wall": True,
    }
    wall = {"web_bars": [20, 100], "horizontal_bars": [20, 100]}
    walls = [
        dict(wall, pier=f"X6_Z{z - 2.3:g}-{z}_{run}") for run in ("X6-8", "X10-14")
    ]
    return beam, walls


def cases():
    return ["ULS_GRAVITY"] + [
        f"{method}_{state}_{i}"
        for method in ("ESM", "MRSM")
        for state, n in (("ULS", 8), ("SLS", 4))
        for i in range(n)
    ]


def test_attribute_each_retained_flag_once():
    beam, _ = data()
    total = np.zeros((25, 2, 6))
    total[1, 0, 1] = 900
    total[2, 0, 4] = 910
    total[3, 1, 0] = 1600
    # Each action alone fits at the two different ends. Combining their maxima would fail.
    total[4, 0, 1] = 800
    total[4, 1, 0] = 1300
    row = cb._forces(cases(), total, beam, detail.cage(False))
    assert row["saved_flags"] == row["esm_uls_saved_flags"] == 3
    assert (
        row["saved_shear_flags"]
        == row["saved_moment_added"]
        == row["saved_axial_added"]
        == 1
    )
    assert row["proposed_flags"] == 0
    assert row["equivalent_shear_kN"] == 910
    assert row["case"] == "ESM_ULS_1"


def test_preserve_reversal_and_report_unresolved_overload():
    beam, _ = data()
    total = np.zeros((25, 2, 6))
    total[-1, 1, 1] = 5000
    row = cb._forces(cases(), total, beam, detail.cage(False))
    assert row["mrsm_sls_flags"] == 1 and row["end"] == "RIGHT"
    assert row["use"] > 1
    total[0, 0, 4] = np.nan
    with pytest.raises(ValueError, match="actions"):
        cb._forces(cases(), total, beam, detail.cage(False))


def test_input_signature():
    beam, _ = data()
    with pytest.raises(ValueError, match="pairs"):
        cb._forces(cases()[:-1], np.zeros((24, 2, 6)), beam, detail.cage(False))
    with pytest.raises(ValueError, match="inventory"):
        cb.trial("M0", SimpleNamespace(walls=[]), {"coupling_beams": [beam]})


def test_common_schedule_follows_identity_and_not_row_position():
    beams, walls, labels = [], [], []
    for level in range(25):
        z = round(2.3 + 3.8 * level, 1)
        for side in ("A", "B", "C", "D"):
            beam, piers = data()
            key = f"{side}_Z{z}_gap8-10"
            beams.append(dict(beam, beam=key, z_m=z, wall_line=side))
            for p in piers:
                run = p["pier"].split("_")[-1]
                walls.append(dict(p, pier=f"{side}_Z{z - 2.3:g}-{z}_{run}"))
            labels.append(
                {
                    "member": key,
                    "kind": "COUPLING_BEAM",
                    "cut": "LEFT",
                    "material": "M45",
                    "z_low_m": z,
                    "z_high_m": z + 1.5,
                    "length_m": 2,
                    "thickness_m": 0.6,
                }
            )
    m = {"coupling_beams": beams, "walls": walls, "steel_fy_MPa": 500}
    forces = np.zeros((25, 100, 2, 6))
    a = SimpleNamespace(
        walls=labels[::-1], names=cases(), wall_g=np.zeros_like(forces), wall_e=forces
    )
    forces[1, 0, 1, 1] = -5000
    rows = cb.trial("M6", a, m)
    assert len(rows) == 100
    assert sum(r["proposed_flags"] for r in rows) == 1
    assert rows[-1]["status"] == "FORCE REVIEW"
    assert rows[-1]["end"] == "RIGHT" and rows[-1]["roof"]
    assert all(r["count"] == (24 if r["roof"] else 14) for r in rows)
    assert all(r["status"] == "FORCE WITHIN - DETAIL OPEN" for r in rows[:-1])


@pytest.mark.parametrize("roof", [False, True])
def test_trim_and_projected_anchorage(roof):
    beam, walls = data(roof)
    cage = detail.roof_split() if roof else detail.cage(False)
    row = cb._detail(beam, walls, roof, cage)
    assert row["dimension_area_screen"] == "WITHIN"
    assert row["anchor_mm"] == (1350 if roof else 1944)
    assert row["trim_mm2"] >= row["trim_need_mm2"]
    assert row["jamb_mm2"] >= row["jamb_need_mm2"]
    assert row["shift_mm"] == (0 if roof else 183)
    beam["wall_bar_face_mm"] = 102
    assert cb._detail(beam, walls, roof, cage)["dimension_area_screen"] == "REVIEW"
    beam["seat_lengths_mm"] = [2000, 1500]
    with pytest.raises(ValueError, match="seat"):
        cb._detail(beam, walls, roof, cage)
