"""Checks for the Net60 review copy. [REF docs/source/components/ui/chs457_material_ifc.py.md]"""

import pytest

from components.ui import chs457_material_ifc as material


def test_leaf_grade_is_exclusive():
    assert material.GRADES["WALL"] == "M60"
    for family in ("COLUMN", "BEAM", "COUPLING", "SLAB"):
        assert material.GRADES[family] == "M45"
    assert material.GRADES["PLATE"] == "Steel P28"
    assert not material.GRADES.keys() & {"FVD", "BRACE"}


def test_pair_matches_source_objects():
    wall = {
        "member": "W13-Y12-6",
        "storey": "13",
        "section": "600 incl centre plate",
        "family": "WALL",
        "model_objects": "12/14",
    }
    plate = {**wall, "member": "P13-Y12-6", "family": "PLATE", "section": "Steel 28 mm"}
    data = {row["member"]: row for row in (wall, plate)}
    assert material._pair(wall, data) == plate["member"]
    for wrong in (
        {"model_objects": "12"},
        {"section": "Steel 25 mm"},
        {"family": "WALL"},
    ):
        with pytest.raises(ValueError):
            material._pair(wall, {plate["member"]: plate | wrong})
    with pytest.raises(ValueError):
        material._pair(wall, {})


def test_misidentified_members_rejected():
    line = "#23=IFCBEAM('123',#5,'CB351 600x1500',$,'COUPLING',#2,#3,'CB351');"
    record = {"member": "CB351", "family": "COUPLING", "global_id": "123"}
    assert material._members(line, [record]) == {"CB351": "#23"}
    with pytest.raises(ValueError):
        material._members(line, [record | {"family": "WALL"}])
    with pytest.raises(ValueError):
        material._members(line, [record | {"global_id": "124"}])
    with pytest.raises(ValueError):
        material._members(line + "\n" + line, [record])


def test_step_relationships_remain_separate_across_line_wrap():
    text = material._properties(
        "M2", {"M60": [f"#{i}" for i in range(100, 145)], "M45": ["#400"]}, 500
    )
    assert text.count("IFCRELASSOCIATESMATERIAL") == 2
    assert text.count("IFCRELDEFINESBYPROPERTIES") == 2
    assert text.count("IFCPROPERTYSET(") == 2
    assert text.count("IFCMATERIAL(") == 2
    assert text.count("#139,\n#140") == 2
    assert "IFCLABEL('M60')" in text
    assert "#400" not in text.split("IFCMATERIAL('M60')")[1]


def test_incomplete_manifest_cannot_publish(tmp_path):
    folder = tmp_path / "REPORTS" / "ALL_LAYOUTS" / "Revit"
    folder.mkdir(parents=True)
    (folder / "Revit.json").write_text('{"layouts":{"M6":{}}}')
    with pytest.raises(ValueError, match="study"):
        material.build(tmp_path)
    assert not (folder / "Net60").exists()
