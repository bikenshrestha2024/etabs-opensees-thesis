"""Strengths, cover, bars and hoops of every member as properties in the IFC files for Revit.

Writes a new file beside the geometry and leaves the geometry file as it is. Revit shows the sets in the properties of a member. Members with
the same data share one set, so the file stays small.

    python -B -m components.ui.member_ifc <folder with T3_M0.ifc to T3_M6.ifc>

[REF docs/source/components/ui/member_ifc.py.md]
[REF ISO 10303-21:2016 §6.4.3 for letters outside ASCII, and IFC2x3 IfcPropertySet and IfcRelDefinesByProperties]
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

from components.nbc105 import member_details as details

KINDS = {"BEAM": "Beam", "COLUMN": "Column", "W": "Shear wall", "P": "Shear wall", "COUPLING": "Coupling beam", "BRACE": "Steel brace", "FVD": "Damper"}
BY_ZONE = ("Size", "Bars", "Hoops", "Concrete", "Section curve")
LETTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
TARGET = "Member_data"


def encoded(text):
    """Text for an IFC file. [REF docs/source/components/ui/member_ifc.py.md]"""
    return re.sub(r"[^\x20-\x7e]+", lambda m: "\\X2\\" + "".join(f"{ord(c):04X}" for c in m[0]) + "\\X0\\", text.replace("\\", "\\\\").replace("'", "''"))


def _guid(*parts):
    number = int.from_bytes(hashlib.sha256("|".join(parts).encode()).digest()[:16], "big")
    out = ""
    for _ in range(22):
        number, k = divmod(number, 64)
        out = LETTERS[k] + out
    return LETTERS[LETTERS.index(out[0]) % 4] + out[1:]                       # 128 bits: the first letter holds two of them


def member_sets(member):
    """{name of the set: ((item, value), ...)} of one member. A beam has its own bars in each zone. [REF docs/source/components/ui/member_ifc.py.md]"""
    beam = member["family"] == "Beam"
    out = {}
    for zone in (("START", *(("MIDDLE",) if member["middle"] else ()), *(("END",) if member["end"] else ())) if beam else ("START",)):
        for group, item, value in details.rows(member, zone):
            if group == "Place":
                continue                                                      # Revit knows the place, and it would make every set different
            name = f"OpenSees {group}" + (f", {zone.lower()}" if beam and group in BY_ZONE else "")
            out.setdefault(name, {})[item] = value
    return {name: tuple(rows.items()) for name, rows in out.items()}


def add_member_data(text, layout):
    """Add the sets to the text of an IFC file. Returns the new text and the number of members with data. [REF docs/source/components/ui/member_ifc.py.md]"""
    if "'OpenSees " in text and "IFCPROPERTYSET(" in text:
        raise ValueError("This file already has the member data.")
    end = text.rindex("ENDSEC;")
    owner = re.search(r"^#(\d+)=IFCOWNERHISTORY\(", text, re.M)[1]
    number = max(map(int, re.findall(r"^#(\d+)=", text, re.M)))
    known = {(m["family"], m["member"]): m for m in details.members(layout)}
    users, count = {}, 0
    for m in re.finditer(r"^#(\d+)=IFC(?:BEAM|COLUMN|WALL|PLATE|MEMBER|BUILDINGELEMENTPROXY)\(.*'([A-Z]+)-([^']+)'[^']*\);\r?$", text, re.M):
        member = known.get((KINDS.get(m[2]), m[3]))
        if member is None:
            continue
        count += 1
        for item in member_sets(member).items():
            users.setdefault(item, []).append(m[1])
    lines, singles = [], {}
    for (name, rows), elements in users.items():
        for row in rows:
            if row not in singles:
                number += 1
                singles[row] = number
                lines.append(f"#{number}=IFCPROPERTYSINGLEVALUE('{encoded(row[0])}',$,IFCLABEL('{encoded(row[1])}'),$);")
        key = f"{layout}|{name}|{rows}"
        number += 2
        lines.append(f"#{number - 1}=IFCPROPERTYSET('{_guid('set', key)}',#{owner},'{encoded(name)}',$,({','.join(f'#{singles[r]}' for r in rows)}));")
        lines.append(f"#{number}=IFCRELDEFINESBYPROPERTIES('{_guid('link', key)}',#{owner},$,$,({','.join('#' + e for e in elements)}),#{number - 1});")
    return text[:end] + "\n".join(lines) + "\n" + text[end:], count


def export(folder):
    """Write T3_M0_data.ifc to T3_M6_data.ifc in a folder of their own. [REF docs/source/components/ui/member_ifc.py.md]"""
    folder, done = Path(folder), {}
    (folder / TARGET).mkdir(exist_ok=True)
    for layout in (f"M{k}" for k in range(7)):
        text, done[layout] = add_member_data((folder / f"T3_{layout}.ifc").read_text(encoding="ascii"), layout)
        (folder / TARGET / f"T3_{layout}_data.ifc").write_text(text, encoding="ascii", newline="\n")
    return done


if __name__ == "__main__":
    print(export(sys.argv[1]))
