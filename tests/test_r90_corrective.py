"""R90 fixed-force and detailing regression checks."""

import numpy as np
import pytest

from components.nbc105 import r90_plate_static as plate
from components.nbc105.r90_corrective import practical_wall, roof_case
from components.nbc105.r90_plate_audit import split


def test_signed_samples_do_not_subtract_peaks():
    meta = {
        "columns": 4,
        "first_column": "time_s",
        "groups": [
            {
                "category": "PIER",
                "first": 1,
                "members": ["X@0"],
                "channels": ["V_kN", "V_PLATE_kN"],
            }
        ],
    }
    data = np.array([[0, 99, 10, 6], [0.02, 99, -9, 4]], float)
    _, v, s, rc = split(data, meta, 0.02)
    assert np.max(abs(rc)) == 13
    assert np.allclose(s + rc, v)
    with pytest.raises(ValueError):
        split(data, meta, 0.03)
    data[1, 3] = float("nan")
    with pytest.raises(ValueError):
        split(data, meta, 0.02)


def test_wall_area_and_input_unchanged():
    w = {
        "length_mm": 2000,
        "thickness_mm": 600,
        "end_zone_mm": 400,
        "end_bars": [12, 32],
        "web_ratio": 0.005,
        "fck_MPa": 45,
    }
    t = practical_wall(w)
    assert t["end_ratio"] == pytest.approx(0.038641589639)
    assert t["vertical_steel_mm2"] == pytest.approx(
        0.038641589639 * 480000 + 0.005 * 1200 * 600
    )
    assert "end_ratio" not in w
    with pytest.raises(ValueError):
        practical_wall(dict(w, thickness_mm=500))


def test_roof_fit_is_conditional():
    s = {"layout": "M0", "bar_mm": 32, "face_layers": 2}
    b = {
        "beam": "B",
        "depth_m": 1.5,
        "thickness_m": 0.6,
        "span_m": 2,
        "wall_bar_face_mm": 85,
        "design_shear_kN": 1000,
        "N_kN": 100,
        "M_kNm": 500,
        "seat_lengths_mm": [2000, 4000],
    }
    row = roof_case(b, s)
    assert row["result"] == "ENVELOPE ONLY"
    assert row["development_mm"] == 1080
    assert row["roof_margin_mm"] == pytest.approx(15.8022, abs=0.001)
    assert roof_case(dict(b, seat_lengths_mm=[900, 2000]), s)["result"] == "REVIEW"
    assert roof_case(dict(b, M_kNm=5000), s)["result"] == "REVIEW"


def test_pier_grouping():
    assert plate.pier(1, 18, 6, 7) == (18, 6, 12)
    with pytest.raises(ValueError):
        plate.pier(0, 6, 7.5, 8.5)
    with pytest.raises(ValueError):
        plate.sensitivity([])


def test_envelopes_and_seal(tmp_path, monkeypatch):
    import csv
    from types import SimpleNamespace

    case = SimpleNamespace(root=tmp_path / "M0")
    monkeypatch.setattr(plate, "reports_root", lambda root: tmp_path)
    monkeypatch.setattr(plate, "identity", lambda case: "match")
    out = tmp_path / plate.TOGETHER / "Plate_static" / "version"
    out.mkdir(parents=True)
    designs = {}
    for i in range(7):
        name = f"M{i}"
        designs[name] = "match"
        rows = [
            {
                "layout": name,
                "axis": axis,
                "line": line,
                "start_m": a,
                "end_m": b,
                "storey": z,
                "ecc": e,
                "bare_MPa": 4 if e == 1 else 1,
                "plated_MPa": 3 if z > 1 else 5,
            }
            for axis in "XY"
            for line in ([6, 12] if axis == "X" else [6, 12, 18])
            for a, b in ([(6, 8), (10, 14), (16, 18)] if axis == "X" else [(6, 12)])
            for z in range(1, 26)
            for e in [-1, 1]
        ]
        with (out / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    assert plate.sensitivity(rows)[0]["increased"] == 6
    assert plate.sensitivity(rows)[1]["peak_drop_pct"] == -25
    plate.publish(out, designs)
    assert plate.plate_page(case) == out / "Plate.html"
    (out / "M6.csv").write_text("edited")
    assert plate.plate_page(case) is None


def test_roof_uses_coincident_end_actions():
    from types import SimpleNamespace
    from components.nbc105.r90_corrective import roof_trials

    tables = {
        "Schedule": [{"layout": "M0", "member": "B", "bar_mm": 32, "face_layers": 2}],
        "Roof_option": [],
    }
    beam = {
        "beam": "B",
        "depth_m": 1.5,
        "thickness_m": 0.6,
        "span_m": 2,
        "wall_bar_face_mm": 85,
        "design_shear_kN": 1000,
        "N_kN": 500,
        "M_kNm": 1100,
        "seat_lengths_mm": [2000, 4000],
        "z_m": 93.5,
    }
    g = np.zeros((2, 1, 2, 6))
    g[0, 0, 0, 1] = 1000
    g[1, 0, 1, 4] = -1100
    g[0, 0, 1, 0] = 500
    actions = SimpleNamespace(
        walls=[{"member": "B"}], wall_g=g, wall_e=g * 0, names=["A", "B"]
    )
    roof_trials(tables, {"coupling_beams": [beam]}, actions, "M0")
    row = tables["Roof_option"][0]
    assert (row["pair"], row["face"]) == ("B", "RIGHT")
    assert row["paired_use"] < row["use"]
