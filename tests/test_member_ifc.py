"""Strengths, cover, bars and hoops as properties of the members in the Revit files."""
from __future__ import annotations

import re

from components.nbc105 import member_details as details
from components.ui import member_ifc


def _source(layout="M5"):
    beam, column = details.members(layout, "Beam", 13)[0]["member"], details.members(layout, "Column", 1)[0]["member"]
    wall, brace = details.members(layout, "Shear wall", 1)[0]["member"], details.members(layout, "Steel brace")[0]["member"]
    names = [f"BEAM-{beam}", f"COLUMN-{column}", f"W-{wall}", f"P-{wall}", f"BRACE-{brace}", "SLAB-1"]
    kinds = ["IFCBEAM", "IFCCOLUMN", "IFCWALL", "IFCPLATE", "IFCMEMBER", "IFCSLAB"]
    rows = [f"#{10 + i}={k}('{i:022d}',#5,'{n} text',$,'KIND',#1,#2,'{n}');" for i, (k, n) in enumerate(zip(kinds, names))]
    return "\n".join(["ISO-10303-21;", "DATA;", "#5=IFCOWNERHISTORY(#3,#4,$,.ADDED.,$,$,$,1);", *rows, "ENDSEC;", "END-ISO-10303-21;", ""]), names


def _found(text):
    """{element: {(set, property): value}} read back from the text."""
    single = {m[1]: (m[2], m[3]) for m in re.finditer(r"#(\d+)=IFCPROPERTYSINGLEVALUE\('([^']*)',\$,IFCLABEL\('([^']*)'\),\$\);", text)}
    sets = {m[1]: (m[2], re.findall(r"#(\d+)", m[3])) for m in re.finditer(r"#(\d+)=IFCPROPERTYSET\('[^']{22}',#5,'([^']*)',\$,\(([^)]*)\)\);", text)}
    out = {}
    for m in re.finditer(r"IFCRELDEFINESBYPROPERTIES\('[^']{22}',#5,\$,\$,\(([^)]*)\),#(\d+)\);", text):
        for element in re.findall(r"#(\d+)", m[1]):
            out.setdefault(element, {}).update({(sets[m[2]][0], single[p][0]): single[p][1] for p in sets[m[2]][1]})
    return out


def test_every_member_gets_its_data_and_nothing_else_changes():
    source, _ = _source()
    text, count = member_ifc.add_member_data(source, "M5")
    assert count == 5                                                         # the slab has no entry
    head, tail = source.split("ENDSEC;\nEND")
    assert text.startswith(head) and text.endswith("ENDSEC;\nEND" + tail) and text.isascii()
    found = _found(text)
    assert set(found) == {"10", "11", "12", "13", "14"}
    column = found["11"]
    assert column["OpenSees Concrete", "Cube strength (grade)"] == "45 MPa (M45)" and column["OpenSees Cover", "Clear cover to the hoop"] == "40 mm"
    assert ("OpenSees Hoops", "Size and spacing") in column
    assert found["12"]["OpenSees Bars", "Horizontal"].endswith("in two curtains") and found["12"] == found["13"]
    assert "7,523 kN" in found["14"]["OpenSees Strength", "Compression, buckling"]


def test_beam_zones_have_their_own_bars():
    source, _ = _source()
    found = _found(member_ifc.add_member_data(source, "M5")[0])["10"]
    assert {name for name, _ in found if name.startswith("OpenSees Bars")} == {"OpenSees Bars, start", "OpenSees Bars, middle", "OpenSees Bars, end"}


def test_letters_outside_ascii_follow_the_ifc_rule():
    assert member_ifc.encoded("4Ø25 at 100 × 2") == r"4\X2\00D8\X0\25 at 100 \X2\00D7\X0\ 2"
    assert member_ifc.encoded("it's") == "it''s"


def test_numbers_and_identifiers_are_not_used_twice():
    text, _ = member_ifc.add_member_data(_source()[0], "M5")
    numbers = re.findall(r"^#(\d+)=", text, re.M)
    names = re.findall(r"=IFC(?:PROPERTYSET|RELDEFINESBYPROPERTIES)\('([^']{22})'", text)
    assert len(numbers) == len(set(numbers)) and len(names) == len(set(names)) and names


def test_a_second_pass_is_refused():
    text, _ = member_ifc.add_member_data(_source()[0], "M5")
    try:
        member_ifc.add_member_data(text, "M5")
    except ValueError as error:
        assert "already" in str(error)
    else:
        raise AssertionError("The data were added twice.")
