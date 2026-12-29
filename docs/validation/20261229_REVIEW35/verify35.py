"""Read the reviewed evidence independently of any active project or solver."""

import csv, gzip, hashlib, json, math, struct, zipfile
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
R = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_35"


def read(f):
    with f.open(encoding="utf-8-sig", newline="") as s:
        return list(csv.DictReader(s))


def rows(name):
    return read(R / (name + ".csv"))


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def key(r):
    return r["run"], r["pier"], float(r["z_m"])


def close(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1.0e-7, abs_tol=1.0e-5), (a, b)


if not __debug__:
    raise ValueError("Enable assertions")
manifest = read(D / "Evidence.csv")
assert len({r["path"] for r in manifest}) == len(manifest)
for r in manifest:
    f = ROOT / r["path"]
    assert (
        f.resolve().is_relative_to(ROOT)
        and f.stat().st_size == int(r["bytes"])
        and sha(f) == r["sha256"]
    ), r
idx = read(ROOT / "REPORTS/INDEX.csv")
for f in R.iterdir():
    assert [
        r["sha256"]
        for r in idx
        if r["file"] == f.relative_to(ROOT / "REPORTS").as_posix()
    ] == [sha(f)]
inventory = rows("Windows")
runs = {r["run"]: r for r in inventory}
assert len(runs) == len(inventory) == 38
old = read(R.parent / "REVIEW_30/ReviewChecks.csv")
checks = rows("ReviewChecks")
assert {tuple(r.values()) for r in old} <= {tuple(r.values()) for r in checks}
assert len(
    {
        tuple(
            r[k]
            for k in "layout method state member key check object storey run".split()
        )
        for r in checks
    }
) == len(checks)
nh = [r for r in checks if r["method"] == "NLTHA"]
assert len(checks) - len(nh) == 491
assert {r["run"] for r in nh} == runs.keys()
for r in nh:
    assert all(
        r[k] == runs[r["run"]][k]
        for k in ("model_sha256", "layout", "earthquake", "direction", "part")
    )
    if r["ratio"]:
        assert r["role"] in ("Comparison", "Screen") and float(r["ratio"]) >= 0
        assert (float(r["ratio"]) > 1) == (r["status"] in ("REVIEW", "OVER"))
        assert r["key"] != "wall_bars_concrete"
    else:
        assert r["status"] in ("NO DATA", "N/A")
(bad,) = [r for r in checks if r["status"] == "OVER"]
assert bad["run"].startswith("M5_Gorkha_XY_") and bad["key"] == "wall_shear_pier"
close(bad["ratio"], 1.0518206367956968)
assert sum(bool(r["note"]) for r in rows("Response")) == 8
cuts = rows("CompositeCuts")
assert len({key(r) for r in cuts}) == len(cuts) == 375 * len(runs)
assert Counter(r["run"] for r in cuts) == {k: 375 for k in runs}
for r in cuts:
    close(r["total_kN"], float(r["plate_kN"]) + float(r["residual_kN"]))
    if r["status"] == "RC_RESOLVED":
        close(r["residual_kN"], float(r["rc_kN"]) + float(r["link_kN"]))
    if r["rc_reference_status"] == "AT_OR_ABOVE_STRESS_REFERENCE":
        assert not r["rc_bars_mm2_per_spacing"]
assert Counter(int(r["plate_channels"]) for r in rows("CompositeWindows")) == {
    6: 30,
    1: 6,
    3: 2,
}
samples = rows("ChannelAudit")
assert len({r["run"] for r in samples}) == len(samples) == 5
for r in samples:
    assert [
        int(r[k]) for k in ("cuts", "samples", "sample_channels", "checked_envelopes")
    ] == [375, 201, 12, 8]
    assert int(r["states"]) > 201
for asset in read(D / "Readback.csv"):
    assert len(asset["sha256"]) == 64 and int(asset["bytes"]) > 0
    assert asset["url"].startswith(
        "https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/"
    )
    if asset["url"].endswith(".zip"):
        assert runs[asset["run"]]["archive_sha256"] == asset["sha256"]
assert Counter(r["run"] for r in read(D / "Readback.csv")) == {
    r["run"]: 3 for r in samples
}
e = json.loads(gzip.decompress((D / "AllStepBounds.json.gz").read_bytes()))
assert len(e) == len(cuts) and {key(r) for r in e} == {key(r) for r in cuts}
traces = json.loads(gzip.decompress((D / "PlateSamples.json.gz").read_bytes()))
assert {key(r) for r in e if (r["lower_fy_bound"] or 0) > 1} == {key(r) for r in traces}
for r in traces:
    b = b"".join(struct.pack("<4f", *line) for line in r["series"])
    assert hashlib.sha256(b).hexdigest() == r["sha256"]
for r in rows("PreviewMRSM"):
    close(r["force_scale"], max(1, float(r["ESM_kN"]) / float(r["raw_kN"])))
    close(r["scaled_kN"], float(r["force_scale"]) * float(r["raw_kN"]))
    close(r["displacement_scale"], 1)
    close(r["use"], float(r["drift"]) / float(r["limit"]))
assert len(rows("PreviewMRSM")) == 12 and all(
    int(r["modes"]) == 96 and float(r["mass_percent"]) >= 90
    for r in rows("PreviewModal")
)
for r in read(D / "M4/Done.csv"):
    assert sha(D / "M4" / r["file"]) == r["sha256"]
walls = rows("M4_WallCuts")
assert (
    len(walls)
    == len({(r["state"], r["storey"], r["line"], r["cut"]) for r in walls})
    == 900
)
for r in walls:
    close(r["gross_m2"], float(r["net_RC_m2"]) + float(r["steel_m2"]))
    assert r["scope"] == "MRSM_INDEPENDENT_NONCONCURRENT"
assert len(rows("MatchedJobs")) == 14 and all(
    r["status"] == "HELD" for r in rows("MatchedJobs")
)
assert (
    len(rows("IFC")) == 28 and len(rows("Summary")) == 49 and len(rows("Inputs")) == 343
)
assert len(rows("Sizing")) == 2624
assert len(rows("DeviceWork")) == 100
# Independent checks on the seven layouts. All analyses are evaluated under their own identity.
names = {f"M{i}" for i in range(7)}
p = {r["layout"]: r for r in rows("Preview50")}
b = {r["layout"]: r for r in rows("TrialBuilds")}
assert p.keys() == b.keys() == names
stages = rows("Stages")
assert len(stages) == 91 and all(r["state"] == "DONE" for r in stages)
for m in names:
    assert len({r["stage"] for r in stages if r["layout"] == m}) == 13
    assert (
        p[m]["state"] == "FINISHED"
        and p[m]["stages"] == "13"
        and p[m]["supports"] == "32"
        and p[m]["balanced_terms"] == "6"
    )
    assert min(float(p[m][a]) for a in ("modal_x_pct", "modal_y_pct")) >= 90
    assert (
        b[m]["parent"] == p[m]["model_sha256"] != b[m]["model_sha256"]
        and b[m]["decision"] == "HELD"
    )
    close(p[m]["gravity_kN"], p[m]["rz_kN"])
    close(b[m]["parent_DL_LL_kN"], p[m]["gravity_kN"])
    x = [r for r in rows("Inputs") if r["layout"] == m]
    assert len(x) == len({r["combination"] for r in x}) == 49 and all(
        r["model_sha256"] == b[m]["parent"] for r in x
    )
    t = [r for r in rows("Summary") if r["layout"] == m]
    assert len(t) == len(set(r["trial"] for r in t)) == 7
    assert [r["trial"] for r in t if r["flags"] == "0"] == ["F"] or m not in (
        "M0",
        "M2",
    )
    ff = [r for r in rows("Checks") if r["trial"] == "F" and r["layout"] == m]
    assert len(ff) == (10 if m in ("M0", "M2") else 12)
    assert all(int(r["above"]) == 0 and 0 <= float(r["ratio"]) <= 1 for r in ff)
    assert {
        r["method"] for r in rows("Peaks") if r["layout"] == m and r["trial"] == "F"
    } == {"ESM SLS", "ESM ULS", "MRSM SLS", "MRSM ULS", "Gravity"}
assert {
    t
    for t in {r["trial"] for r in rows("Summary")}
    if all(r["flags"] == "0" for r in rows("Summary") if r["trial"] == t)
} == {"F"}
for name in [
    "Inputs",
    "Summary",
    "Peaks",
    "Checks",
    "Flags",
    "TrialF",
    "ReviewChecks",
    "CompositeCuts",
    "Response",
    "MethodChecks",
    "Windows",
    "WallCuts",
    "RevitMapping",
    "IFC",
]:
    prior = read(R.parent / "REVIEW_34" / (name + ".csv"))
    assert {tuple(r.values()) for r in prior} <= {
        tuple(r.values()) for r in rows(name)
    }, name
assert len(rows("TrialF")) == 184 and len(set(r["beam"] for r in rows("TrialF"))) == 66
assert len(rows("IFCReview")) == 7
for rel in rows("IFCReview"):
    k = rel["layout"]
    assert (rel["parent"], rel["target"]) == (b[k]["parent"], b[k]["model_sha256"])
    assert len({i["global_id"] for i in rows("RevitMapping") if i["layout"] == k}) == 66
    assert [i["sha256"] for i in rows("IFC") if i["file"] == rel["file"]] == [
        rel["file_sha256"]
    ]
periods = rows("Periods")
floors = rows("FloorActions")
assert (
    len(periods)
    == len(set((i["layout"], i["state"], i["axis"]) for i in periods))
    == 28
)
assert len(floors) == 700
weights = {r["layout"]: r for r in rows("Weight")}
for k, t in weights.items():
    close(t["DL_LL_kN"], p[k]["gravity_kN"])
    close(
        t["seismic_preload_kN"],
        float(t["DL_LL_kN"])
        - 0.7 * float(t["live_general_kN"])
        - float(t["roof_live_kN"]),
    )
    close(t["active_kN"], float(t["seismic_preload_kN"]) - float(t["restrained_kN"]))
for case in periods:
    k = case["layout"]
    assert case["model_sha256"] == b[k]["parent"]
    tt = [
        r for r in floors if all(r[z] == case[z] for z in ("layout", "state", "axis"))
    ]
    assert [int(i["storey"]) for i in tt] == list(range(1, 26))
    z = 0.0
    for i in tt:
        z += 3.8 if i["storey"] in ("13", "25") else 4
        close(i["z_m"], z)
    close(sum(float(i["W_kN"]) for i in tt), weights[k]["active_kN"])
    u = sum(float(i["W_kN"]) * float(i["d_m"]) ** 2 for i in tt)
    v = sum(float(i["F_kN"]) * float(i["d_m"]) for i in tt)
    t = 2 * math.pi * math.sqrt(u / 9.81 / v)
    close(case["rayleigh_s"], t)
    close(case["cap_s"], 1.25 * float(case["empirical_s"]))
    close(case["used_s"], min(t, float(case["cap_s"])))
    if k == "M4":
        (a,) = [
            i
            for i in rows("PreviewESM")
            if i["axis"] == case["axis"] and i["state"] == case["state"]
        ]
        close(a["used_s"], case["used_s"])
        close(a["rayleigh_s"], case["rayleigh_s"])
assert len(rows("M4_Sources")) == 12
for r in rows("M4_Sources"):
    assert r["model_sha256"] == p["M4"]["model_sha256"]
    (a,) = [
        i
        for i in rows("PreviewMRSM")
        if i["state"] == r["state"] and i["case"] == r["case"]
    ]
    close(r["force_scale"], a["force_scale"])
joints = rows("Joints")
assert len(joints) == len({r["node"] for r in joints}) == 54 and all(
    r["status"] == "HELD" for r in joints
)
assert sum(int(r["no_column_ends"]) for r in joints) == 26
assert sum(int(r["column_pairs"]) + int(r["beam_pairs"]) for r in joints) == 176
prior, peak, later = rows("M5Peak")
assert [r["step"] for r in (prior, peak, later)] == ["2277", "2282", "2285"]
for r in prior, peak, later:
    close(r["whole_screen"], 1.3 * float(r["total_kN"]) / 40240.8)
    assert float(r["whole_screen"]) > 1
    if r is peak:
        assert not any(
            r[t]
            for t in ["plate_kN", "rc_residual_kN", "plate_interaction", "rc_reference"]
        )
    else:
        close(r["total_kN"], float(r["plate_kN"]) + float(r["rc_residual_kN"]))
        assert min(float(r["plate_interaction"]), float(r["rc_reference"])) > 1
assert len(checks) == 1758 and len(nh) == 1267
for ext in ("xlsx", "docx"):
    with zipfile.ZipFile(R / ("Depth650_Review_35." + ext)) as z:
        assert z.testzip() is None
        if ext == "xlsx":
            pages = [
                ET.fromstring(z.read(f))
                for f in z.namelist()
                if f.startswith("xl/worksheets/sheet") and f.endswith(".xml")
            ]
            assert len(pages) == 17
            assert not any(page.findall('.//{*}c[@t="e"]') for page in pages)
            assert sum(len(page.findall(".//{*}f")) for page in pages) == 26 + len(
                rows("ChiChi")
            )
        else:
            assert b"1.051821" in z.read("word/document.xml")
print(
    len(runs),
    "windows,",
    len(checks),
    "member checks,",
    len(cuts),
    "wall cuts,",
    len(rows("Sizing")),
    "sizing rows. M4 ULS and SLS, releases and Office files verified.",
)
