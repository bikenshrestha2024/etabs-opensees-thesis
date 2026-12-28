"""Material-card units and read-only checks.
[REF docs/source/components/nbc105/p28_material_card.py.md]
"""

from types import SimpleNamespace

import pytest

from components.nbc105 import p28_material_card as m


def test_frame_and_wall_units():
    ops = m._Capture()
    ops.uniaxialMaterial("ConcreteCM", 1, -36000, -0.002)
    ops.uniaxialMaterial("SteelMPF", 2, 500000, 500000, 200000000)
    ops.nDMaterial("FSAM", 3, 0, 2, 2, 1)
    rows = [
        {
            "kind": "BEAM",
            "cover_law": ["Concrete01", -36000, -0.002, 0, -0.006],
            "core_law": ["Concrete04", -45000, -0.003, -0.009, 36000000],
        },
        {"kind": "WALL_WEB", "panel_tag": 3, "eps_cover_lost": 0.006},
    ]
    model = SimpleNamespace(rows=rows, bar_law=lambda: ["Steel02", 500000, 200000000])
    out = list(m._lines(model, ops))
    assert [(x["peak_MPa"], x["limit_reference"]) for x in out] == [
        (36, 0.006),
        (45, 0.009),
        (36, 0.006),
    ]
    assert all(x["fy_MPa"] == 500 and x["E_steel_MPa"] == 200000 for x in out)
    rows[0]["core_law"][3] = -0.001
    with pytest.raises(ValueError):
        list(m._lines(model, ops))


def test_output_separation(tmp_path):
    folder = tmp_path / "Common480_SHS350x16_R84x15_P28"
    with pytest.raises(ValueError):
        m.build(folder, folder / "M1")
