"""Current Trial 3 detailing views. [REF docs/source/tests/test_current_detail46.py.md]"""
from collections import Counter
import json

import pytest

from components.ui import current_detail46 as view


@pytest.fixture(scope="module")
def tabs():
    return view.tables()


def test_frames_by_zone(tabs):
    rows = tabs["Frame detailing"]
    assert len(rows) == len({(r["Family"], r["Member"], r["Zone"]) for r in rows}) == 2228
    assert all(r["Latest ID"] and r["Earlier baseline ID"] for r in rows)
    assert sum(r["Zone"] == "MIDDLE" for r in rows) == 278
    columns = Counter((r["Edge bars"], r["Legs"], r["Hoop (mm)"], r["Pitch (mm)"])
                      for r in rows if r["Family"] == "Column")
    assert columns == {("20Ø36", "6×6", 12, 75):276, ("28Ø36", "8×8", 12, 75):112,
                       ("48Ø36", "8×8", 12, 75):48, ("44Ø40 + 12Ø36", "8×8", 10, 60):14}
    assert Counter((r["Legs"],r["Hoop (mm)"],r["Pitch (mm)"]) for r in rows
                   if r["Storey"] == 13 and r["Zone"] == "MIDDLE") == {("8×6",12,75):16, ("6×6",16,100):12}
    assert all(r["Cube (MPa)"] == 45 and r["Cylinder (MPa)"] == 36
               and r["Confined (MPa)"] > 36 and r["Peak strain"] < r["Cutoff strain"] for r in rows)


def test_walls_headers_and_devices(tabs):
    walls = tabs["Wall detailing"]
    assert Counter(r["Plate (mm)"] for r in walls) == {55:45, 36:180}
    assert all(r["Curtains"] == 2 and r["Net RC (mm)"] + r["Plate (mm)"] == 600 for r in walls)
    headers = tabs["Coupling detailing"]
    assert Counter(r["Each diagonal"] for r in headers) == {"14Ø32":40,"10Ø32":28,"6Ø36":28,"12Ø32":4}
    links = tabs["Braces and FVDs"]
    assert len(links) == 152
    for i, (nb, nf) in enumerate(zip((0,20,0,56,36,112,72), (0,0,20,0,20,0,40))):
        part = [r for r in links if f"M{i}" in r["Layouts"].split()]
        assert len(part) == len({r["Member"] for r in part}) == nb + nf
        assert sum(r["Cd"] == 5200 for r in part) == nf
        assert sum(r["Tube OD (mm)"] == 406.4 for r in part) == nb
    for part in tabs.values():
        assert all(list(r) == list(part[0]) for r in part)


def test_refuse_changed_table(tmp_path):
    folder = view.md.BARS
    for name in ("Digest.json", *json.loads((folder/"Digest.json").read_bytes())):
        (tmp_path/name).write_bytes((folder/name).read_bytes().replace(b"\r\n", b"\n"))
    view._verify(tmp_path)
    with (tmp_path/"Sections.csv").open("ab") as f:
        f.write(b"wrong")
    with pytest.raises(ValueError, match="Sections.csv"):
        view._verify(tmp_path)


def test_reject_missing_shared_layout(monkeypatch):
    members = list(view.md._all_members())
    members[0] = dict(members[0], layouts="M0 M1 M2 M3 M4 M5")
    monkeypatch.setattr(view.md, "_all_members", lambda: members)
    with pytest.raises(ValueError, match="member counts in M6"):
        view.tables()
