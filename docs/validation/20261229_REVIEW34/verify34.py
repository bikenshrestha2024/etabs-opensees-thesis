"""Read the reviewed evidence independently of any active project or solver."""

import csv, gzip, hashlib, json, math, struct, zipfile
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
R = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_34"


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
later = read(D / "Readback38.csv")
assert {Path(r["url"]).suffix for r in later} == {".docx", ".xlsx", ".zip"} and len(later)==3
receipt = ROOT / "docs/validation/20261227_DEPTH650_4000/Build/Published/window_04_M2.json"
arch = json.loads(receipt.read_bytes())["archive"]
for asset in later:
    assert len(asset["sha256"]) == 64 and int(asset["bytes"]) > 0
    if asset["url"].endswith(".zip"):
        assert asset["url"].endswith("/window_04_M2.zip")
        assert asset["sha256"] == arch["sha256"] and int(asset["bytes"]) == arch["bytes"]
    else:
        assert Path(asset["url"]).name.startswith("04_M2_Chi-Chi_YX_Results_" + asset["sha256"][:6])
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
assert len(runs) == len(inventory) == 37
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
    6: 29,
    1: 6,
    3: 2,
}
samples = rows("ChannelAudit")
assert len({r["run"] for r in samples}) == len(samples) == 4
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
    for r in rows("M3_PreviewModal")
)
for r in read(D / "M3/Done.csv"):
    assert sha(D / "M3" / r["file"]) == r["sha256"]
walls = rows("M3_WallCuts") + rows("M3_SLS_WallCuts")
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
    len(rows("IFC")) == 28 and len(rows("Summary")) == 42 and len(rows("Inputs")) == 294
)
assert len(rows("Sizing")) == 2536
assert len(rows("DeviceWork")) == 80
for ext in ("xlsx", "docx"):
    with zipfile.ZipFile(R / ("Depth650_Review_34." + ext)) as z:
        assert z.testzip() is None
        if ext == "xlsx":
            pages = [
                ET.fromstring(z.read(f))
                for f in z.namelist()
                if f.startswith("xl/worksheets/sheet") and f.endswith(".xml")
            ]
            assert len(pages) == 11
            assert not any(page.findall('.//{*}c[@t="e"]') for page in pages)
            assert sum(len(page.findall(".//{*}f")) for page in pages) == 12 + len(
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
    "sizing rows. M3 ULS and SLS, releases and Office files verified.",
)
