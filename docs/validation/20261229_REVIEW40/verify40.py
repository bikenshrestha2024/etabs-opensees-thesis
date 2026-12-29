"""Check archived Review 40 evidence without importing a solver. Run from repository root."""
import collections
import csv
import gzip
import hashlib
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Do not disable assertions")

here = Path(__file__).resolve().parent
root = here.parents[2]
pub = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_40"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def data(name):
    return read(pub / (name + ".csv"))


def compressed(name):
    with gzip.open(here / (name + ".csv.gz"), "rt", encoding="utf-8-sig", newline="") as s:
        yield from csv.DictReader(s)


def near(a, b, eps=1e-7):
    assert math.isclose(float(a),float(b),rel_tol=eps,abs_tol=eps), (a,b)



def histories():
    counts = collections.Counter()
    seen = set()
    archive = collections.defaultdict(list)
    peaks = {}
    for r in compressed("Storeys/SignedPeaks"):
        key = r["layout"], r["event"], r["axis"], int(r["storey"])
        location = (*key, r["cut"])
        assert location not in seen
        seen.add(location)
        archive[key].append(r)
        length = int(r["width_mm"])
        for t in ("36", "55"):
            area = int(t) * length
            cap = .9 * .6 * 345 * area / 1000
            near(r["whole"+t], 1.3 * abs(float(r["total_kN"])) / cap)
            near(r["web"+t], abs(float(r["steel_peak_kN"])) / cap)
            if not r["ref"+t]:
                assert key[0] != "M6" and key[1:3] == ("Loma Prieta", "XY")
                assert all(not r[x+t] for x in "sVNM")
                continue
            v, n, m = (float(r[k+t]) for k in "VNM")
            sig = math.sqrt((.9 * 345)**2 - 3 * (1000 * v / area)**2)
            near(r["ref"+t], abs(m)*4e6 / (sig*area*length) + (n*1000/(sig*area))**2)
            counts[t] += 1
        if location == ("M5", "Gorkha", "XY", 2, "Y12_Z4-8_X6-12@4"):
            near(r["whole_peak_s"], 47.4575)
            near(r["whole36"], 1.0518206368)
            near(r["whole55"], .6884644168)
            peaks["matched"] = True
    assert len(seen) == 15750 and counts == {"36": 13500, "55": 13500}
    assert len(archive) == 1050 and peaks["matched"]
    cases = data("CaseStoreys")
    assert len(cases) == 1050
    for r in cases:
        members = archive.pop((r["layout"], r["event"], r["axis"], int(r["storey"])))
        assert len(members) == 15
        for label in ("whole36", "web36", "ref36", "ref55"):
            if r[label]:
                near(r[label], max(float(item[label]) for item in members))
                assert any(s["cut"] == r[label+"_cut"] and s[label] == r[label] for s in members)
            else:
                assert not any(s[label] for s in members)
    assert not archive
    cross = data("Crosscheck")
    assert len(cross) == 42 and sum(int(i["signed_states"]) for i in cross if i["native"]) == 10461
    for r in cross:
        if r["native"]:
            near(r["native"], r["recovered"])
    assert {int(r["storey"]) for r in cases if float(r["ref36"] or 0)>1} == set(range(1,6))
    print("Verified 15,750 cuts, 1,050 floor envelopes and the M5 Gorkha XY exceedance.")


def models():
    actual = {r["study"]: r for r in data("M5")}
    assert set(actual) == {"C36R40", "L5R40", "U55R39"}
    assert len({r["model_sha256"] for r in actual.values()}) == 3
    near(float(actual["U55R39"]["volume_m3"])-float(actual["L5R40"]["volume_m3"]), 51.4216)
    for study, r in actual.items():
        stages = [x for x in data("Stages") if x["study"] == study]
        assert len(stages) == 3 and {x["stage"] for x in stages} == {"GRAVITY","LOAD_PATH","MODAL_ULS"}
        assert all(x["status"]=="DONE" and x["model_sha256"]==r["model_sha256"] for x in stages)
        g = [x for x in data("Gravity") if x["study"] == study]
        assert len(g) == len(set(x["pattern"] for x in g)) == 6
        for x in g:
            assert x["status"] == "PASS" and x["supports"] == "32"
            near(x["rounded_load_kN"], x["rounded_reaction_kN"])
        modes = [m for m in data("Modes") if m["study"] == study]
        assert [int(m["mode"]) for m in modes] == list(range(1,97))
        for m in modes:
            near(1 / float(m["T_s"]), m["Hz"])
            assert float(m["Hz"]) < 33
        near(modes[0]["T_s"], r["T1_s"])
        for k in "XY":
            near(modes[-1]["sum"+k], r[k+"_pct"])
            assert float(r[k+"_pct"]) >= 90
        levels = int(r["levels"])
        near(r["added_kN"], float(r["dead_kN"])-float(actual["C36R40"]["dead_kN"]))
        near(r["old_whole"], max(float(x["whole36"]) * (36/55 if int(x["storey"])<=levels else 1)
                                 for x in data("Storeys")))
        near(r["old_ref"], max(float(x["ref55" if int(x["storey"])<=levels else "ref36"])
                               for x in data("Storeys")))
    assert len(data("Native")) == 16
    for r in data("Native"):
        near(float(r["RC_kN"])+float(r["plate_nodal_kN"]), r["total_kN"])
        near(abs(float(r["RC_kN"]))/float(r["RC_ref_kN"]), r["RC_reference_ratio"])
    assert len(data("Sizing")) == 3136
    with zipfile.ZipFile(here/"Plate40_IFC.zip") as z:
        assert z.testzip() is None and z.read("IFC40.csv") == (pub/"IFC40.csv").read_bytes()
        for row in data("IFC40"):
            content = z.read(row["file"])
            assert hashlib.sha256(content).hexdigest() == row["sha256"]
            assert content.count(b"IFCPLATE(") == 225
            near(row["steel_m3"], actual[row["file"].split("_")[0]]["volume_m3"])
    print("Matched gravity, 288 modes, panel force balances, fixed-force comparisons and two IFCs verified.")


def packages():
    entries = read(here/"Evidence.csv")
    assert len(entries) == len({r["path"] for r in entries})
    for row in entries:
        f = root/row["path"]
        assert f.stat().st_size == int(row["bytes"]) and hashlib.sha256(f.read_bytes()).hexdigest()==row["sha256"], f
    with zipfile.ZipFile(pub/"Depth650_Review_40.docx") as z:
        assert z.testzip() is None and b"55 mm" in z.read("word/document.xml")
    with zipfile.ZipFile(pub/"Depth650_Review_40.xlsx") as z:
        assert z.testzip() is None
        assert len(ET.fromstring(z.read("xl/workbook.xml")).findall(".//{*}sheet")) == 12
        sheets = [ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml")) for i in range(1,13)]
        assert not any(s.findall(".//{*}c[@t='e']") for s in sheets)
        formulas = [c for s in sheets for c in s.findall(".//{*}c") if c.find("{*}f") is not None]
        assert len(formulas) == 664 and all(c.findtext("{*}v") for c in formulas)
    print(len(entries), "hashes verified with Word and 664 Excel formula caches.")


if __name__ == "__main__":
    histories()
    models()
    packages()
