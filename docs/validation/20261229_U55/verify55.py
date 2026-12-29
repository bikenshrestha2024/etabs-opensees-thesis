"""Check archived U55 evidence without importing a solver. Run from repository root."""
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
pub = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/U55_AUDIT"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def data(name):
    return read(pub / (name + ".csv"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def near(a, b):
    assert math.isclose(float(a), float(b), abs_tol=1e-7, rel_tol=1e-7), (a, b)


def identity(row):
    return tuple(row[k] for k in ("layout", "earthquake", "direction", "part"))


def records():
    win = data("Windows40")
    assert len({identity(r) for r in win}) == len(win) == 40
    sources = {identity(r): r for r in data("Sources40")}
    assert set(sources) == {identity(r) for r in win}
    setups = data("RunSettings")
    assert len(setups) == len(set(map(identity, setups))) == 40
    for r in setups:
        s = sources[identity(r)]
        assert r["model_sha256"] == s["model_sha256"] and r["inputs_sha256"] == s["inputs_sha256"]
        assert int(r["accepted_steps"]) + 1 == int(s["accepted_states"])
        assert float(r["energy_max_relative_error"]) <= .05
    assert sum(int(r["accepted_steps"]) for r in setups) == 98084
    assert sum(int(r["bisections"]) for r in setups) == 4684
    assert len(data("M4Readback")) == 3
    assert sources["M4", "Chi-Chi", "YX", "1"]["archive_sha256"] in {r["sha256"] for r in data("M4Readback")}
    raw = data("ArchivedChecks")
    evidence = {(r["source"], r["digest"]) for r in raw}
    assert len(raw) == 1168 and len(evidence) == 40
    for path, sha in evidence:
        assert digest(root / path) == sha
    assert [(r["layout"], r["check"]) for r in raw if r["role"] == "Screen" and float(r["use"]) > 1] == [("M5", "wall_shear_pier")]
    assert all(float(r["yield_ratio"]) > 1 for r in data("BeamYield"))
    return {r["run"] for r in win}


def wall(runs):
    with gzip.open(here / "Cuts40.csv.gz", "rt", encoding="utf8") as f:
        cuts = list(csv.DictReader(f))
    assert len(cuts) == len({(r["run"], r["cut"]) for r in cuts}) == 15000
    assert collections.Counter(r["run"] for r in cuts) == {k: 375 for k in runs}
    assert sum(r["exact_signed_row"] == "True" for r in cuts) == 1884
    assert sum(r["sample_345"] == "" for r in cuts) == 2250
    assert sum(r["rc_sample"] == "" for r in cuts) == 6000
    for r in cuts:
        length = float(r["width_mm"])
        total = float(r["total_abs_kN"])
        for fy in [345, 335]:
            s = .9 * fy * 55 * length / 1000
            near(r["whole_" + str(fy)], 1.3 * total / (.6 * s))
            if r["sample_" + str(fy)]:
                n, m, v = (float(r[k + str(fy)]) for k in ("N_kN_", "M_kNm_", "V_kN_"))
                rem = math.sqrt(s*s - 3*v*v)
                near(r["sample_" + str(fy)], max(abs(v)/(.6*s), (n/rem)**2 + 4000*abs(m)/(length*rem)))
        if r["rc_peak_lower"]:
            cap = .8 * length * 545 * .62 * math.sqrt(45) / 1000
            near(r["rc_peak_lower"], max(0, total - float(r["plate_abs_kN"])) / cap)
    for key, count in [("P36_screen", 1), ("whole_345", 0), ("sample_345", 0),
                       ("sample_335", 0), ("upper_345", 78), ("upper_335", 99),
                       ("rc_sample", 1461), ("rc_peak_lower", 378)]:
        assert sum(float(r[key] or 0) > 1 for r in cuts) == count
        near(max(float(r[key] or 0) for r in cuts), data("Layouts40")[-1][key])
    assert all(float(r["rc_peak_lower"]) > 1 for r in data("Windows40"))
    for r in data("Direct"):
        near(r["total_kN"], sum(float(r[k + "_kN"]) for k in ("plate", "link", "rc")))


def members():
    for name, count in dict(ModelIdentity=7, PlateObjects=275, BeamZones=1778, ColumnCages=450,
                            WallEndFit=26, P36Rebar=325, P36Brace=298, FMethods=120, FEnvelope=80,
                            FLayouts=7, Members=49, MethodStatus=294, Settings=28, ESMCases=168,
                            Spectra=84, Profiles=2100, CombinationSpectra=56, LoadCases=343,
                            Direct=750, BeamYield=40, Receipts=792, DualFrame=14).items():
        assert len(data(name)) == count, name
    assert len({r["frame_sha256"] for r in data("ModelIdentity")}) == 1
    assert all(r["U55_status"] in {"HELD", "ABSENT"} for r in data("Members"))
    assert all(r["uniform55"] in {"UNSOLVED", "ABSENT"} for r in data("MethodStatus"))
    assert all(r["trial"] == "F" and int(r["above"]) == 0 for r in data("FEnvelope"))
    assert {r["beam"] for r in data("WallEndFit") if int(r["excess_bars"])} == {"287", "295", "321", "331"}
    plates = data("PlateObjects")
    assert all(int(r["net_concrete_mm"]) + int(r["trial_mm"]) == 600 for r in plates)
    assert sum(float(r["taper_mm"]) != 55 for r in plates) == 253
    near(sum(float(r["steel_volume_m3"]) for r in plates), 186.252)
    assert sum(r["status"] == "REQUIRES_RESPONSE_BASIS" for r in data("LoadCases")) == 336
    for r in data("Spectra"):
        near(r["force_scale"], max(1., float(r["reference_ESM_kN"]) / float(r["raw_kN"])))
        near(r["displacement_scale"], 1)
        assert float(r["mass_pct"]) >= 90
    for r in data("DualFrame"):
        near(r["frame_25pct_kN"], .25 * float(r["reference_base_kN"]))


def office():
    with zipfile.ZipFile(pub / "Depth650_U55_Audit.docx") as z:
        assert z.testzip() is None
        assert len(ET.fromstring(z.read("word/document.xml")).findall(".//{*}tbl")) == 5
    with zipfile.ZipFile(pub / "Depth650_U55_Audit.xlsx") as z:
        assert z.testzip() is None
        sheets = ET.fromstring(z.read("xl/workbook.xml")).findall(".//{*}sheet")
        assert len(sheets) == 15 and sheets[2].get("name") == "M5 pier"
        for i in range(1, 16):
            ws = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
            assert ws.find(".//{*}c[@t='e']") is None
            if i == 3:
                for cell, value in (("I6", 1.051820637), ("I7", .68846446), ("J7", 1.436123745)):
                    v = ws.find(f".//{{*}}c[@r='{cell}']")
                    assert v.find("{*}f") is not None
                    assert abs(float(v.findtext("{*}v")) - value) < 1e-6


if __name__ == "__main__":
    wall(records())
    members()
    office()
    receipt = read(here / "Evidence.csv")
    for item in receipt:
        assert digest(root / item["path"]) == item["sha256"], item["path"]
    print("Verified 40 intervals, 15000 cuts, seven layouts, both Office files and", len(receipt), "digests")
