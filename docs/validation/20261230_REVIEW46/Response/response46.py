"""Read only closed M5 phases. Default is console only. --save NAME creates a fresh review."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys

if not __debug__:
    raise RuntimeError("Enable assertions")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "BuildPair"
CONTROL = HERE.parents[1] / "Study40/Lower5"
RUNNER = "396a9b76b313f72f3b56af73189f3884d6cd6148b9863e9d499dd3f2b9e2f828"
PINS = {
    "baselineReceipt": "9788f12184adb0d4298af31f715a09d5b0b11c97c125f3829a8aa6e13324f0e0",
    "spectrumReceipt": "7150f2f314f7e70ea0f3714e9b0a7f96b35c66449ac7174c711edb2c41a9b17c",
    "gravity": "49a921e2b1dc79f315f1217a5740258bb6dcfcd201c7293ba04080f6b9993541",
    "modal": "142c62cdddeb11e76153b36938f07b6d451bfac82aba52884d2c613ff0f866df",
    "esm": "f4a7b22b4003ef595770889072a2325914dda917c8362338987b9b3f3f1ce3e6",
    "mrsm": "fa5fb552b637a9b36a249581492870a79ed2e1846812e2cb6b957df3b71d17d8",
}
assert hashlib.sha256((BUILD/"elastic_pair.py").read_bytes()).hexdigest() == RUNNER
assert hashlib.sha256((BUILD/"build_pair.py").read_bytes()).hexdigest() == "eb5001449651f016cbf929e2f2f30acad49d3df014c5ae912ba53f1b52d4b52c"
sys.path.insert(0, str(BUILD))
import elastic_pair as ep


def extract(label, pin, evidence):
    parent = label == "L5R40"
    root = CONTROL if parent else BUILD / "EA" / label
    case, proof = root / "Cases/M5", root / "Elastic"
    row = dict(variant=label, layout="M5", baseline="PENDING", spectrum="PENDING",
               model_sha256=pin["model_sha256"], config_sha256=pin["config_sha256"],
               scope="Elastic response only. ESM reference. Member checks separate.")
    assert root.resolve() == root
    for key, filename in (("model_sha256", ep.MODEL), ("config_sha256", ep.CONFIG)):
        ep.gate.check(case/filename, row[key])

    def fetch(kind, path, expected=None):
        assert path.resolve() == path and path.is_relative_to(root)
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if expected:
            assert sha == expected, (label, kind, path)
        if parent and kind in PINS:
            assert sha == PINS[kind], kind
        evidence.append(dict(variant=label, kind=kind, path=path.relative_to(root).as_posix(),
                             sha256=sha, bytes=len(raw)))
        return json.loads(raw)

    for phase in ("baseline", "spectrum"):
        receipt = proof / (phase + "Receipt.json")
        reservation = proof / (phase + "Resources.json")
        if not receipt.exists():
            assert not parent
            if reservation.exists():
                row[phase] = "RESERVED"
            if phase == "baseline":
                assert not (proof/"spectrumReceipt.json").exists()
                break
            continue
        record = fetch(phase + "Receipt", receipt)
        assert record["status"] == "FINISHED" and record["design_acceptance"] == "NOT_VERIFIED"
        status, = [s for s in ep.gate.status(case) if ep.digest(s) == ep.digest(receipt)]
        assert fetch(phase + "Status", status) == record
        if not parent:
            res = fetch(phase + "Resources", reservation)
            assert res["script_sha256"] == RUNNER and res["model"] == row["model_sha256"]
            assert res["section_sha256"] == ep.digest(root / "Engine" / ep.CS) == ep.digest(case / ep.RT / ep.CS)
            assert len(res["samples"]) == 3
            times = [s["clock"]["time_s"] for s in res["samples"]]
            assert times[0] < times[1] < times[2]
        checks = (ep.baseline(case, pin, record) if phase == "baseline"
                  else ep.spectrum(case, pin, record, status))
        if not parent:
            assert checks == fetch(phase + "Checks", proof / (phase + "Checks.json"))
        row[phase] = "VERIFIED"
        row[phase + "_jobs"] = len(record["jobs"])
        row[phase + "_seconds"] = sum(job["seconds"] for job in record["jobs"])
        if phase == "baseline":
            gravity, = case.glob("02_GRAVITY/**/Direct_OpenSees_Gravity_Summary.json")
            modal, = case.glob("04_MODAL/RUNS/ULS/*/02_RESULTS/NBC105_Modal_V111.json")
            g = fetch("gravity", gravity, checks["gravity_sha256"])
            m = fetch("modal", modal, checks["modal_sha256"])
            row.update(supports=g["support_count"], applied_kN=g["applied_downward_load_kN"],
                       reaction_kN=g["total_vertical_reaction_kN"], residual_kN=g["global_vertical_residual_kN"],
                       modes=m["returned_modes"], T1_s=m["rows"][0]["period_s"])
            ep.match(row["reaction_kN"], row["applied_kN"], 1e-4)
            assert row["T1_s"] > 0
            for axis in "XY":
                mass = m["cumulative_U" + axis + "_percent"]
                cumulative = "U" + axis + "_cumulative_percent"
                ep.match(m["rows"][-1][cumulative], mass)
                row[f"mass_{axis}_pct"] = mass
                row[f"mode90_{axis}"] = next(r["mode"] for r in m["rows"] if r[cumulative] >= 90)
                assert row[f"mode90_{axis}"] == m["reached_90_at_mode"][axis]
            continue
        drifts = status.parent / "DRIFT_ULS/ESM_Drift_and_PDelta.json"
        spectrum, = case.glob("05_MRSM/RUNS/ULS/*/02_RESULTS/MRSM_Results_V132.json")
        e = fetch("esm", drifts, checks["esm_sha256"])
        r = fetch("mrsm", spectrum, checks["mrsm_sha256"])
        for axis in "XY":
            a, d = e["esm_axes"][axis], e["summary"][axis]
            cases = {k: v for k,v in r.items() if k.startswith(axis)}
            assert len(cases) == 3
            for key, item in cases.items():
                assert item["axis"] == axis and {s["story_number"] for s in item["stories"]} == set(range(1, 26))
                ep.match(item["mass_participation_percent"], row[f"mass_{axis}_pct"], .001)
                ep.match(item["modal_rows"][0]["period_s"], row["T1_s"], .0001)
            peak, floor, event = max((s["design_drift_ratio"], s["story_number"], k)
                                     for k,v in cases.items() for s in v["stories"])
            central = cases[axis + "_E0"]
            vals = dict(rayleigh_s=a["rayleigh_s"], adopted_s=a["adopted_s"], ESM_eligible=a["eligible"],
                        ESM_V_kN=a["base_shear_kN"], ESM_drift_pct=100*d["design_drift"],
                        ESM_storey=d["storey"], ESM_case=d["case"], theta_max=d["theta_max"],
                        MRSM_E0_V_kN=central["scaled_modal_base_shear_kN"],
                        MRSM_E0_raw_kN=central["unscaled_modal_base_shear_kN"],
                        MRSM_E0_force_scale=central["force_scale"], MRSM_peak_drift_pct=100*peak,
                        MRSM_storey=floor, MRSM_case=event, drift_limit_pct=100*d["limit"],
                        MRSM_drift="WITHIN" if peak <= d["limit"] else "OVER")
            assert all(math.isfinite(v) for v in vals.values() if isinstance(v, float))
            row.update({k + "_" + axis: v for k,v in vals.items()})
    return row


def collect():
    ep.gate.check(BUILD/"v1/Summary.csv", ep.PIN)
    pins = ep.table(BUILD/"v1/Summary.csv")
    assert [p["variant"] for p in pins] == ["A","B"]
    parent = ep.read(CONTROL / "Build/BuiltM5.json")
    assert parent["model_sha256"] == ep.PARENT
    evidence = []
    rows = [extract("L5R40", parent, evidence)]
    rows.extend(extract(p["variant"], p, evidence) for p in pins)
    return rows, evidence


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", metavar="NAME")
    name = p.parse_args().save
    rows, evidence = collect()
    if name:
        assert re.fullmatch("[A-Za-z0-9_-]+", name)
        folder = HERE / name
        folder.mkdir(exist_ok=False)
        for filename, items in (("Response.csv", rows), ("Evidence.csv", evidence)):
            with (folder/filename).open("x", newline="", encoding="utf8") as stream:
                w = csv.DictWriter(stream, list(items[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(items)
    print(json.dumps(rows, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
