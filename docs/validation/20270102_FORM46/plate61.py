"""Build a small record of concurrent pier shear from finished T3 outputs, without running OpenSees.

[REF docs/source/docs/validation/20270102_FORM46/plate61.py.md]
[REF ANSI/AISC 341-22 §§H6.3, H6.5b–c, H6.6c–d and Eq. H6-1]
"""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _require(ok, location):
    if not ok:
        raise ValueError("Plate audit mismatch at " + location)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _one(root, run):
    name = run["Run"]
    job = root/"Runs"/name
    tag = name.removeprefix("OutriggerBeamsT3_")
    finished = json.loads((job/"Finished.json").read_bytes())
    identity = json.loads((job/"Identity.json").read_bytes())["job"]
    _require(_sha(job/"Identity.json") == run["Identity SHA256"] == finished["identity_sha256"]
             and finished["run"] == tag and identity["id"] == name
             and identity["model_sha256"] == run["Model SHA256"], name)
    data = job/tag/"NONLINEAR_RC"/identity["plan"]["orientation"]
    sources = [data/s for s in ("Wall_Pier_Section_Forces.json", "Wall_Pier_Checks.csv", "Wall_Shear_ACI_Checks.csv")]
    raw = json.loads(sources[0].read_bytes())
    cuts = raw["cuts"]
    _require(len(cuts) == len({(r["pier"], r["z_m"]) for r in cuts}) == 375
             and raw["samples"] == run["States"] and math.isclose(raw["through_s"], identity["plan"]["duration_s"]), name)
    grouped = {}
    for r in cuts:
        grouped.setdefault(r["pier"], []).append(r)
    piers, checks = map(_rows, sources[1:])
    by_id = {r["member"]: r for r in checks if r["scope"] == "PIER"}
    storeys = [r for r in checks if r["scope"] == "STOREY"]
    _require(len(checks) == 275 and len(storeys) == len({(r["member"],r["storey"]) for r in storeys}) == 50
             and len(piers) == len(grouped) == 225 and set(grouped) == set(by_id) == {r["pier"] for r in piers}
             and all(r["decides"] == "plate" for r in checks), name)
    for r in checks:
        _require(math.isclose(float(r["stress_MPa"])/float(r["limit_MPa"]), float(r["use"])), name)
    saved = {}
    for w in piers:
        pier = w["pier"]
        scope = name + " " + pier
        f = {k:float(w[k]) for k in ("peak_cut_m","peak_s","shear_kN","plate_mm","length_mm","rc_peak_abs_kN")}
        cuts = grouped[pier]
        chosen, = [r for r in cuts if math.isclose(r["z_m"], f["peak_cut_m"])]
        total, steel, rc, link = [float(w["signed_"+k+"_kN"]) for k in ("total","plate","rc","link")]
        check = by_id[pier]
        comparisons = [
            (total, steel + rc + link), (abs(total), f["shear_kN"]),
            (abs(total), max(abs(v) for r in cuts for v in r["shear_kN"])),
            (f["rc_peak_abs_kN"], max(abs(v) for r in cuts for v in r["rc_shear_kN"])),
            (chosen["peak_shear_time_s"], f["peak_s"]),
            (float(check["stress_MPa"]), abs(total)*1000/(600*f["length_mm"])),
            (float(check["limit_MPa"]), .9*.6*345*f["plate_mm"]/(600*1.3))]
        comparisons += [(chosen["at_peak_shear_kN"][k], x) for k,x in
                        (("total",total),("plate",steel),("rc",rc),("link",link))]
        _require(all(math.isfinite(x) and math.isclose(x,y,abs_tol=1.e-6) for x,y in comparisons), scope)
        saved[pier] = [int(check["storey"]), f["length_mm"], f["plate_mm"], f["peak_cut_m"], f["peak_s"],
                       total, steel, rc, link, f["rc_peak_abs_kN"], float(check["use"])]
    return {"identity":run["Identity SHA256"], "files":{p.name:_sha(p) for p in sources},
            "piers":saved, "storey_peak":max(float(r["use"]) for r in storeys)}


def build(outputs, windows, destination):
    """Accept only the verified edition and never inspect an unclosed worker."""
    root = Path(outputs)/"OutriggerBeams/T3"
    _require(len(windows) == len({r["Run"] for r in windows}) == 55, "window list")
    result = {}
    for r in windows:
        folder, = [d for d in (root/"Critical", root/"Nonlinear_M0_M6")
                   if (d/"Runs"/r["Run"]/"Finished.json").is_file()]
        result[r["Run"]] = _one(folder, r)
    raw = json.dumps(result, sort_keys=True, allow_nan=False, separators=(",",":")).encode()
    with Path(destination).open("xb") as f:
        f.write(gzip.compress(raw, compresslevel=6, mtime=0))
