"""Check the public Trial F evidence without access to a live model or solver."""

import csv
import gzip
import hashlib
import json
import math
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
R = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_33"


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(stem):
    return read(R / (stem + ".csv"))


if not __debug__:
    raise ValueError("Enable assertions")
manifest = read(D / "Evidence.csv")
assert len({r["path"] for r in manifest}) == len(manifest)
for r in manifest:
    path = ROOT / r["path"]
    assert (
        path.is_file()
        and path.stat().st_size == int(r["bytes"])
        and sha(path) == r["sha256"]
    ), r["path"]
index = read(ROOT / "REPORTS/INDEX.csv")
for p in R.iterdir():
    assert [
        r["sha256"]
        for r in index
        if r["file"] == p.relative_to(ROOT / "REPORTS").as_posix()
    ] == [sha(p)], p
for r in read(D / "M2/Done.csv"):
    file = (
        D / "M2/Schedule.csv"
        if r["file"] == "Schedule.csv"
        else R / ("M2_" + r["file"])
    )
    assert sha(file) == r["sha256"], file
layouts = [f"M{i}" for i in range(7)]
builds = {r["layout"]: r for r in rows("TrialBuilds")}
assert (
    list(builds) == layouts
    and len(rows("TrialBuilds"))
    == len(set(row["model_sha256"] for row in builds.values()))
    == 7
)
assert (
    len(rows("ZoneChanges")) == 184
    and len(
        {
            r["node"]
            for r in rows("JointProjections")
            if r["review"] == "Projected overlap"
        }
    )
    == 48
)
assert len({r["frame_schedule"] for r in builds.values()}) == 1
for m, r in builds.items():
    b = json.loads((D / "Build" / f"Built{m}.json").read_bytes())
    assert r["model_sha256"] == b["model_sha256"] and r["trial_sha256"] == b[
        "trial_sha256"
    ] == sha(R / "TrialF.csv")
    assert (
        r["parent"] != r["model_sha256"]
        and b["status"] == "ASSEMBLED_ONLY"
        and r["decision"] == "HELD"
    )
    assert (
        b["changed_beams"] == 56
        and b["changed_segments"] == 248
        and b["plated_piers"] == 225
    )
    assert (
        b["pairs"] * 2 == b["FVD"] + b["CHS"]
        and b["CHS"] == [0, 20, 0, 56, 36, 112, 72][int(m[1])]
    )
    assert math.isclose(b["full_D_L_kN"] - b["dead_kN"], 46800)
    assert math.isclose(
        b["full_D_L_kN"] - float(r["parent_DL_LL_kN"]), b["net_change_kN"]
    )
    assert math.isclose(
        b["model_D_03L_kN"] - b["removed_at_base_kN"], b["active_Table5_kN"]
    )
    frame = D / "Frames" / f"{m}.json.gz"
    assert sha(frame) == r["frame_sha256"]
    c = json.loads(gzip.decompress(frame.read_bytes()))
    assert (
        c["layout"] == m
        and c["preview50_model_sha256"] == r["parent"]
        and c["schedule_sha256"] == r["frame_schedule"]
    )
    assert len(c["beams"]) == 1778 and len(c["columns"]) == 450 and not c["approved"]
    assert (
        len({a["beam"] for a in c["beams"] if a["width_mm"] == a["depth_mm"] == 1250})
        == 56
    )
held = json.loads((D / "HeldManifest.json").read_bytes())
assert (
    sha(D / "HeldManifest.json")
    == "5155e5541f925dfe5a3c3978c058bb9763a92fc179ddf38399a94c95657f27a6"
)
assert len(rows("MatchedJobs")) == len({j["id"] for j in held["jobs"]}) == 14
for r, j in zip(rows("MatchedJobs"), held["jobs"], strict=True):
    a = builds[j["layout"]]
    assert r["job"] == j["id"] and j["state"] == r["status"] == "HELD"
    assert r["target_sha256"] == a["model_sha256"] == j["model_sha256"]
    assert r["parent"] == a["parent"] and r["config_sha256"] == a["config"]
    assert r["build_sha256"] == sha(D / "Build" / ("Built" + j["layout"] + ".json"))
assert held["jobs"][0]["id"] == "F_M5_Gorkha_XY_ULS_1"
m2 = next(r for r in rows("Preview50") if r["layout"] == "M2")
assert (
    m2["MRSM_ULS"] == "DONE" and m2["supports"] == "32" and m2["balanced_terms"] == "6"
)
assert min(float(m2[k]) for k in ["modal_x_pct", "modal_y_pct"]) >= 90
assert m2["stages"] == "13" and m2["MRSM_SLS"] == "DONE"
assert len(rows("M2_SLS_WallCuts")) == 450 and len(rows("M2_SLS_Sources")) == 6
assert all(
    row["state"] == "SLS" and row["model_sha256"] == m2["model_sha256"]
    for row in rows("M2_SLS_Sources")
)
assert len(rows("M2_WallCuts")) == 450 and len(rows("M2_Sources")) == 6
assert all(r["model_sha256"] == m2["model_sha256"] for r in rows("M2_Sources"))
assert len({r["combination"] for r in rows("M2_Inputs")}) == 49 and all(
    r["model_sha256"] == m2["model_sha256"] for r in rows("M2_Inputs")
)
for key in ("Inputs", "Peaks", "Checks", "Flags"):
    assert rows("M2_" + key) == [r for r in rows(key) if r["layout"] == "M2"]
assert len(rows("Summary")) == 35 and len(rows("Sizing")) == 2355
assert all(r["flags"] == "0" for r in rows("Summary") if r["trial"] == "F")
cut = json.loads((D / "GorkhaCut.json").read_bytes())
samples = rows("GorkhaSamples")
assert len(samples) == len({r["step"] for r in samples}) == 376
assert cut["governing_step"] == 2282 and all(int(r["step"]) != 2282 for r in samples)
assert math.isclose(
    cut["whole_screen"], cut["total_kN"] * 1.3 / cut["plate_reference_kN"]
)
assert [
    sum(float(r[k]) > 1 for r in samples)
    for k in ("whole_screen", "rc_reference", "plate_shear", "plate_interaction")
] == [2, 20, 0, 6]
for row in samples:
    assert (
        abs(
            float(row["total_kN"])
            - sum(float(row[k]) for k in ("plate_kN", "rc_residual_kN", "link_kN"))
        )
        < 1e-6
    )
for suffix in ("docx", "xlsx"):
    with zipfile.ZipFile(R / ("Depth650_Review_33." + suffix)) as z:
        assert not z.testzip()
        if suffix == "xlsx":
            tabs = [
                p
                for p in z.namelist()
                if p.startswith("xl/worksheets/sheet") and p.endswith(".xml")
            ]
            assert len(tabs) == 11
            cells = [
                c for p in tabs for c in ET.fromstring(z.read(p)).iterfind(".//{*}c")
            ]
            assert not any(c.get("t") == "e" for c in cells)
            assert sum(c.find("{*}f") is not None for c in cells) == 390
print(
    "Verified 7 Trial F exports and frame cages, 14 holds, M2 ULS and 49 inputs, 900 wall cuts, 376 P36 samples, 2355 sizing rows, Word and 11 Excel tabs."
)
