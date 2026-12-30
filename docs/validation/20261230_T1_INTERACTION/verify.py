"""Check the published Studio, ledger and Office results without raw worker directories.

[REF docs/source/docs/validation/20261230_T1_INTERACTION/verify.py.md]
"""
import csv
import hashlib
import math
from pathlib import Path
import sys
from zipfile import ZipFile

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from components.ui import trial_review, damper_review


def _main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    folder = trial_review._report_root() / "T1_INTERACTION"
    pins = damper_review._index(folder)
    assert set(pins) == {p.name for p in folder.iterdir() if p.is_file()} and len(pins) == 15
    for name, digest in pins.items():
        value = (folder/name).read_bytes()
        assert digest in {hashlib.sha256(b).hexdigest() for b in (value, value.replace(b"\r\n", b"\n"))}, name

    def read(name):
        with (folder/(name+".csv")).open(encoding="utf-8-sig", newline="") as fp:
            return list(csv.DictReader(fp,strict=True))

    def close(a,b):
        assert math.isfinite(float(a)) and math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-8), (a,b)

    runs = read("ClosedRuns")
    checks = read("ClosedChecks")
    assert len(runs)==6 and len(set(q["identity_sha256"] for q in runs)) == len(runs)
    assert len(checks)==266 and runs[-1]["variant"]=="L5R40"
    close(runs[-1]["pmm"],1.2982260089045363)
    for item in runs:
        group = [r for r in checks if r["job"]==item["job"]]
        assert len(group)==int(item["checks"]) and int(item["over"])==0
        close(item["largest_screen"],max(float(r["ratio"]) for r in group if r["role"]=="Screen"))
        for key, names in (("plate",("signed_plate_NMV","plate_NMV")), ("pmm",("column_pmm_sample",))):
            one, = [r for r in group if r["key"] in names]
            close(one["ratio"],item[key])
    evidence, actions, levels = damper_review._interaction_rows(folder)
    # Studio also displays the two older Kocaeli intervals. Match the six historical rows by variant and motion.
    expected = {(f"{r['layout']} {r['variant']}", f"{r['event']} {r['axis']}"): r for r in runs}
    displayed = [r for r in evidence if r[:2] in expected]
    assert len(expected) == len(runs) == len(displayed) == len({r[:2] for r in displayed})
    assert (len(actions),len(levels))==(9,8)
    for row in displayed:
        source = expected[row[:2]]
        assert row[3:7] == tuple(source[k] for k in ("screens", "over", "references_above", "gaps"))
        assert row[7:] == tuple(f"{float(source[k]):.5f}" for k in ("plate", "pmm"))
    assert len(read("ColumnElastic"))==180 and len(read("ColumnBars"))==72
    assert len(read("ColumnEnds"))==908 and len(read("ColumnFlags"))==5
    assert len(read("WallLevels"))==100 and len(read("ColumnEvidence"))==3
    assert {r["layout"] for r in read("Coverage") if int(r["nonlinear_windows"])}=={"M2"}
    for r in read("WallEvidence"):
        close(float(r["plate_V_kN"])+float(r["RC_V_kN"])+float(r["link_V_kN"]),r["total_V_kN"])
        source, = [x for x in runs if x["layout"]==r["layout"]]
        assert r["finished_sha256"]==source["finished_sha256"] and r["states"]==source["states"]
        close(r["peak_ref"],source["plate"])
    book = load_workbook(folder/"T1_INTERACTION.xlsx", data_only=True)
    assert len(book.worksheets)==8
    assert book["Intervals"].max_row == 6+len(runs) and book["Checks"].max_row == 6+len(checks)
    for sheet in book:
        assert not any(c.data_type=="e" for row in sheet for c in row)
    for i, name in enumerate(dict.fromkeys(r["option"] for r in read("WallOptions")),7):
        wall = [p for p in read("WallOptions") if p["option"]==name]
        m2, = [r for r in wall if r["layout"]=="M2"]
        close(book["Decision"]["C"+str(i)].value,m2["ref_345"])
        for col,k in zip("DEF",("ref_345","ref_335","ref_335_plus5pct"),strict=True):
            close(book["Decision"][col+str(i)].value,max(float(x[k]) for x in wall))
    for i in range(6):
        rows=[r for r in read("CommonEnds") if int(r["column"])==(193 if i<3 else 199) and int(r["bars"])==20+4*(i%3)]
        assert len(rows)==8
        for col,field in zip("CDEF",["sample_max","upper_bound"]*2,strict=True):
            close(book["Decision"][col+str(17+i)].value,max(float(r[field]) for r in rows if col>"D" or r["layout"]=="M2"))
    with ZipFile(folder/"T1_INTERACTION.docx") as doc:
        assert doc.testzip() is None
        xml = doc.read("word/document.xml").decode()
        for value in ("1.343425","0.844139","0.993888","0.876872","0.765114","1.029974","0.99661"):
            assert value in xml
    print("Verified",len(pins),"files,",len(runs),"closed runs,",len(checks),"entries, member comparisons and both Office reports.")


if __name__=="__main__":
    _main()
