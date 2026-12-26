"""CHS457 wall material view isolation. [REF docs/source/components/ui/chs457_material_studio.py.md]"""

from math import sqrt

import pytest

from components.ui import chs457_material_studio as ms


@pytest.mark.parametrize("py", [True, False])
def test_material_view_units_and_scope(py):
    k = "id" if py else "tag"
    sec = "section_id" if py else "sec"
    h = 0.6 if py else 600.0
    sections = [
        {k: i, "name": label, "h": value, "E": 33.5}
        for i, (label, value) in enumerate(
            (
                (ms.WALL, h),
                (ms.PLATE, h * 28 / 600),
                (ms.BEAM, h * 2.5),
                ("Slabs", h * 140 / 600),
            ),
            start=1,
        )
    ]
    data = {
        "sections": sections,
        "materials": [{k: 2, "E": 31.3}],
        "nodes": [],
        "elements": [
            {k: i, sec: i, "nodes": [1, 2, 3, 4], "mat": 2 if i != 2 else 7}
            for i in range(1, 5)
        ],
        "ground_motions": [{"path": "old"}],
    }
    if py:
        data.update(
            meta={"description": "bad", "units": "SI", "name": "old"},
            analyses=[1],
            time_series=[1],
            load_patterns=[1],
            groups=[{"name": "06 " + ms.WALL}],
        )
    else:
        data.update(
            title="old",
            settings={
                "thesis_chs457": "old",
                "thesis_linked_analysis_results": "old",
                "thesis_excitation_patterns": [1],
                "thesis_load_inputs": True,
                "mass_from_density": False,
            },
            structure_groups={"06 " + ms.WALL: [1]},
            cases=[1],
            combos=[1],
            elem_loads=[1],
            nodal_loads=[1],
        )
    ms._convert(data, py, "view", 1)
    E = 5000 * sqrt(60) * (1000 if py else 0.001)
    assert data["materials"][-1]["E"] == pytest.approx(E)
    assert sections[0]["h"] == h
    assert sections[1]["h"] == pytest.approx(h * 28 / 600)
    assert sections[2]["name"].startswith("M45") and sections[2]["E"] == 33.5
    assert sections[-1]["E"] == 33.5 and data["materials"][0]["E"] == 31.3
    assert data["ground_motions"] == [] and "old" not in str(data)
    if py:
        assert sections[0]["E"] == pytest.approx(E)
        assert data["analyses"] == data["time_series"] == data["load_patterns"] == []
    else:
        assert data["elements"][0]["mat"] == 8
        assert [x["mat"] for x in data["elements"][1:]] == [7, 2, 2]
        assert data["cases"] == data["combos"] == data["nodal_loads"] == []
        assert "thesis_linked_analysis_results" not in data["settings"]


def test_unknown_section_rejected():
    with pytest.raises(ValueError, match="section"):
        ms._convert({"sections": [], "materials": []}, True, "view", 1)
