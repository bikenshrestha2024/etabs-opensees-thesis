"""Check Office values against data49.json rebuilt in a separate staging directory.

Use python -B verify_office49.py <report folder> <path to rebuilt data49.json>.
The source tables must be verified separately before rebuilding the JSON.
"""
import json
import math
import sys
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from openpyxl import load_workbook


def same(left, right):
    if isinstance(right,(int,float)):
        return isinstance(left,(int,float)) and math.isclose(left,right,rel_tol=1e-10,abs_tol=1e-11)
    return left == right


def verify(root, evidence):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    data = json.loads(evidence.read_bytes())
    path = root / "Depth650_Review_49.xlsx"
    word = root / "Depth650_Review_49.docx"
    for file in (word,path):
        with ZipFile(file) as z:
            assert z.testzip() is None
    values = load_workbook(path, data_only=True)
    formulae = load_workbook(path, data_only=False)
    assert values.sheetnames == ["Findings","Groups","Columns","Beams","Cuts"]
    assert not formulae._external_links
    assert all(values[s].freeze_panes == "A6" for s in ("Groups","Cuts"))
    count = 0

    def check(sheet, row, column, expected, calculated=False):
        nonlocal count
        cell = values[sheet].cell(row,column)
        assert same(cell.value,expected), (sheet,cell.coordinate,cell.value,expected)
        if calculated:
            assert formulae[sheet][cell.coordinate].data_type == "f"
            count += 1

    for sheet, start, col, table in [
        ("Groups",6,2,data["source"]), ("Beams",6,2,data["beams"][:4]),
        ("Beams",18,2,data["beams"][4:]), ("Cuts",6,2,data["cuts"]),
        ("Columns",6,2,data["columns"]), ("Columns",15,2,data["variants"]),
        ("Findings",35,4,data["refs"])
    ]:
        for i, record in enumerate(table,start):
            for j, expected in enumerate(record,col):
                check(sheet,i,j,expected)
    for i, row in enumerate(data["source"]):
        check("Groups",6+i,11,"Within" if row[3] <= 1 else "Review",True)
        if i < 9:
            for j, expected in enumerate([row[0],row[1],row[3],row[4],*row[6:],row[7]/row[6]],2):
                check("Findings",6+i,j,expected,True)
            for j, expected in enumerate((row[0],row[1]),2):
                check("Findings",35+i,j,expected,True)
            check("Findings",35+i,8,row[3],True)
    for i, expected in enumerate([max(row[7] for row in data["columns"]),5,18,
                                  max(row[3] for row in data["source"] if row[2] == "Screen"),9],18):
        check("Findings",i,4,expected,True)
    assert count == sum(cell.data_type=="f" for s in formulae for row in s for cell in row)
    assert not any(cell.data_type=="e" for s in values for row in s for cell in row)
    doc = Document(word)
    assert len(doc.tables) == 2 and len(doc.tables[0].rows) == 10
    for tr, row in zip(doc.tables[0].rows[1:],data["source"][:9],strict=True):
        assert tr.cells[1].text == f"{row[3]:.6f}"
        assert tr.cells[4].text == f"{row[7]}/{row[6]}"
    for tr, idx in zip(doc.tables[1].rows[1:],(4,6,8),strict=True):
        peak = max(data["cuts"], key=lambda row: row[idx])
        assert int(tr.cells[1].text) == peak[1] and int(tr.cells[2].text) == peak[2]
        assert tr.cells[4].text == f"{peak[idx]:.6f}"
    content = " ".join(p.text for p in doc.paragraphs)
    for phrase in ("1.060988","0.862695","Gorkha XY comparison remains open","original Trial 1 terminal"):
        assert phrase in content
    print(f"Verified all {count} cached formulas, source cells, both Word tables and key findings")


if __name__ == "__main__":
    verify(*map(Path,sys.argv[1:]))
