"""Read-only independent Review 36 receipt checks. No solver, network or queue actions."""

from pathlib import Path
import csv, json, math, hashlib, zipfile
from collections import Counter
from xml.etree import ElementTree as ET

if not __debug__:
    raise ValueError("Enable assertions")
d = Path(__file__).resolve().parent
root = d.parents[2]
p = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_36"


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def read(f):
    with f.open(encoding="utf-8-sig", newline="") as s:
        return list(csv.DictReader(s))


def rows(name):
    return read(p / (name + ".csv"))


def close(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6), (a, b)


manifest = read(d / "Evidence.csv")
assert len(manifest) == len({r["path"] for r in manifest})
for r in manifest:
    f = root / r["path"]
    assert (
        f.resolve().is_relative_to(root)
        and f.stat().st_size == int(r["bytes"])
        and sha(f) == r["sha256"]
    ), f
idx = read(root / "REPORTS/INDEX.csv")
for f in p.iterdir():
    name = f.relative_to(root / "REPORTS").as_posix()
    assert [r["sha256"] for r in idx if r["file"] == name] == [sha(f)], name
assert len(rows("Sizing")) == 2655 and len(rows("ReviewChecks")) == 1789
assert len(rows("Preview50")) == 7 and all(
    r["state"] == "FINISHED" and r["stages"] == "13" for r in rows("Preview50")
)
assert len(rows("Windows")) == len({r["run"] for r in rows("Response")}) == 39
assert len(read(d / "Readback.csv")) == 3
base = rows("Inputs")
assert len(base) == len({(r["layout"], r["combination"]) for r in base}) == 343
assert len(rows("AssignmentAudit")) == 7
for r in rows("AssignmentAudit"):
    (t,) = [i for i in rows("TrialBuilds") if i["layout"] == r["layout"]]
    assert (r["model_sha256"], r["cage_sha256"], r["frame_schedule"]) == (
        t["model_sha256"],
        t["frame_sha256"],
        t["frame_schedule"],
    )
    assert r["release"] == "HELD" and r["nonlinear_cages"] == "UNVERIFIED"
for i in range(7):
    name = "M" + str(i)
    assert len([r for r in base if r["layout"] == name]) == 49
    sums = [r for r in rows("FrameSummary") if r["layout"] == name]
    assert [r["trial"] for r in sums] == ["F", "G36", "H36"]
    assert all(
        r["over"] == "0" and r["release"] == "HELD" and float(r["SCWB"]) > 1.2
        for r in sums
    )
    assert len({tuple(v for k, v in r.items() if k != "trial") for r in sums}) == 1
    for s in sums:
        c = [
            r
            for r in rows("FrameChecks")
            if r["trial"] == s["trial"] and r["layout"] == name
        ]
        assert len(c) == (10 if i in (0, 2) else 12) and all(
            r["above"] == "0" and float(r["ratio"]) <= 1 for r in c
        )
        by = {r["check"]: float(r["ratio"]) for r in c}
        close(by["Flexure and torsion"], s["flexure"])
        close(by["Links"], s["links"])
        close(1.2 / by["SCWB required / available"], s["SCWB"])
assert len(rows("SecondaryEnds")) == 84 and len(rows("MethodPeaks")) == 360
for t, v in zip(
    ("F", "G36", "H36"), (0.953927573, 0.957496866, 0.849963265), strict=True
):
    a = [r for r in rows("SecondaryEnds") if r["trial"] == t]
    assert len({(r["layout"], r["beam"], r["zone"]) for r in a}) == 28
    close(v, max(float(r["links"]) for r in a))
for t in ("G36", "H36"):
    a = [r for r in rows("Pairs") if r["profile"] == t]
    assert len(a) == 214 and len({r["node"] for r in a}) == 54
    clear = [r for r in a if r["trial_centre_mm"]]
    assert len(clear) == 184 and sum(float(r["F_centre_mm"]) < 0 for r in clear) == 180
    assert all(
        min(float(r["trial_centre_mm"]), float(r["trial_flush_mm"])) >= 7 for r in clear
    )
    assert sum(float(r["trial_centre_mm"]) == 7 for r in clear) == 24
a = rows("WallEnds")
assert len(a) == 26 and [
    sum(int(r[k]) for r in a)
    for k in ("bars_per_face", "in_plate", "outside_cover", "in_strip")
] == [154, 26, 100, 28]
assert {r["beam"] for r in a if int(r["bars_per_face"]) > int(r["max_one_layer"])} == {
    "287",
    "295",
    "321",
    "331",
}
c = json.loads((d / "Coverage.json").read_bytes())
assert (
    c["accepted_states"] - c["signed_states"] == 2753
    and c["missing_cells"] == 2753 * 375 * 12
)
assert (
    len(rows("PierCoverage")) == 375
    and sum(bool(r["sample"]) for r in rows("PierCoverage")) == 46
)
assert (
    c["focus"]["sample"] is None
    and c["focus"]["peak_step"] == 2282
    and not c["peaks_with_direct_shear_split"]
)
r = rows("M5Peak")[1]
assert r["step"] == "2282" and not r["plate_kN"] and not r["rc_residual_kN"]
close(1.3 * float(r["total_kN"]) / 40240.8, 1.051820637)
(over,) = [i for i in rows("ReviewChecks") if i["status"] == "OVER"]
assert (over["layout"], over["earthquake"], over["direction"]) == ("M5", "Gorkha", "XY")
close(r["whole_screen"], over["ratio"])
assert len(rows("LatestCuts")) == 750
for z in rows("LatestCuts"):
    close(z["total_kN"], sum(float(z[k + "_kN"]) for k in ("plate", "rc", "link")))
m = rows("MotionAudit")
assert len(m) == 14 and sum(int(i["accepted_states"]) for i in m) == 37828
jobs = {r["job"]: r for r in rows("MatchedJobs")}
assert len(jobs) == len({r["job"] for r in m}) == 14
for r in m:
    ref = jobs[r["job"]]
    assert (
        r["trial_f_model_sha256"] == ref["target_sha256"]
        and r["p36_model_sha256"] != ref["target_sha256"]
    )
    assert (
        ref["status"] == r["job_state"] == "HELD" and r["trial_f_scale"] == "UNASSIGNED"
    )
for ext in ("docx", "xlsx"):
    with zipfile.ZipFile(p / ("Depth650_Review_36." + ext)) as z:
        assert z.testzip() is None
        if ext == "xlsx":
            xml = ET.fromstring(z.read("xl/worksheets/sheet2.xml"))
            cells = {e.attrib["r"]: e for e in xml.findall(".//{*}c")}
            assert cells["G7"].find("{*}f") is not None
            close(cells["G7"].findtext("{*}v"), over["ratio"])
print(
    len(manifest),
    "hashes verified. 39 indexed windows plus M4 YX local. 343 sources, 21 frame summaries, 54 nodes. All 14 jobs held.",
)
