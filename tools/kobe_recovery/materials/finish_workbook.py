"""Finalize filters and native source links in the artifact-tool export, then verify every record."""

import json
import math
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as xml

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RID = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"


def letter(n):
    return (letter((n - 1) // 26) if n > 26 else "") + chr(65 + (n - 1) % 26)


def records(data, name):
    fields = {
        "Parameters": (
            "rows",
            "id group model parameter value unit status sensitivity refs",
        ),
        "Basis": ("rows", "id basis impact source"),
        "Sources": ("references", "id authors year title venue locator use doi url"),
    }
    if name in fields:
        key, names = fields[name]
        for item in data[key]:
            yield [
                ", ".join(item[f]) if f == "refs" else item[f] for f in names.split()
            ]
    else:
        source = data["tables"][name]
        for item in source:
            yield [item[f] for f in source[0]]


def verify(sheet, source, name):
    rows = {int(row.get("r")): row for row in sheet.find(NS + "sheetData")}
    for i, expected in enumerate(records(source, name), 5):
        cells = {e.get("r"): e for e in rows[i]}
        for col, v in enumerate(expected, 1):
            key = f"{letter(col)}{i}"
            cell = cells.get(key)
            actual = cell.findtext(NS + "v") if cell is not None else None
            if isinstance(v, (int, float)):
                ok = actual is not None and math.isclose(
                    float(actual), v, rel_tol=1e-12
                )
            else:
                ok = (actual or "") == (v or "")
            if not ok:
                raise ValueError(
                    f"{name} {key} differs from source: {actual!r} vs {v!r}"
                )


def main(root):
    data = json.loads((root / "Materials.json").read_bytes())
    dest = root / "outputs" / "M6_Research"
    proof = dest / "proof"
    meta = json.loads((proof / "layout.json").read_bytes())
    if meta["id"] != data["id"]:
        raise ValueError("Rebuild workbook from the latest edition")
    out = dest / "M6_Material_Register.xlsx"
    part = out.with_suffix(".part")
    with (
        ZipFile(proof / "source.xlsx") as raw,
        ZipFile(part, "w", ZIP_DEFLATED) as final,
    ):
        sheets = {
            f"xl/worksheets/sheet{i}.xml": tab
            for i, tab in enumerate(meta["layout"], 1)
        }
        for path in raw.namelist():
            blob = raw.read(path)
            if path in sheets:
                tab = sheets[path]
                name = tab["name"]
                sheet = xml.fromstring(blob)
                if sheet.findall(".//" + NS + "c[@t='e']"):
                    raise ValueError(name + " has an Excel error")
                if tab["count"]:
                    verify(sheet, data, name)
                    pane = sheet.find(".//" + NS + "pane")
                    pane.attrib.update(
                        {
                            "xSplit": str(tab["freeze"]),
                            "topLeftCell": letter(tab["freeze"] + 1) + "5",
                            "activePane": "bottomRight",
                        }
                    )
                    if sheet.find(NS + "autoFilter") is None:
                        sheet.find(NS + "sheetData").addnext(
                            xml.Element(
                                NS + "autoFilter",
                                ref=f"A4:{letter(tab['width'])}{4 + tab['count']}",
                            )
                        )
                else:
                    checks = {
                        c.get("r"): float(c.findtext(NS + "v"))
                        for c in sheet.iter(NS + "c")
                        if c.find(NS + "f") is not None
                    }
                    if (
                        len(checks) != 26
                        or checks.get("A17") != len(data["rows"])
                        or checks.get("F12") != 136
                        or checks.get("F13") != 80
                    ):
                        raise ValueError("Check summary calculations")
                if name == "Sources":
                    links = xml.Element(NS + "hyperlinks", nsmap={"r": RID})
                    rels = xml.Element("Relationships", nsmap={None: PKG})
                    for i, ref in enumerate(data["references"], 5):
                        url = ref["url"]
                        if not url:
                            continue
                        key = f"rId{i}"
                        xml.SubElement(
                            links,
                            NS + "hyperlink",
                            {"ref": f"I{i}", "{" + RID + "}id": key},
                        )
                        xml.SubElement(
                            rels,
                            "Relationship",
                            Id=key,
                            Target=url,
                            Type=RID + "/hyperlink",
                            TargetMode="External",
                        )
                    sheet.find(NS + "pageMargins").addprevious(links)
                    final.writestr(
                        path.replace("worksheets/", "worksheets/_rels/") + ".rels",
                        xml.tostring(rels),
                    )
                blob = xml.tostring(sheet, encoding="UTF-8", xml_declaration=True)
            final.writestr(path, blob)
    part.replace(out)
    print(out.name, len(sheets), "sheets verified", data["id"])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
