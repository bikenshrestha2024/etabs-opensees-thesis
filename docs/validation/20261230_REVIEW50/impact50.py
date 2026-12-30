"""Stage one L5R40 Gorkha interval and the cumulative Review 50 impact register.

python -B docs/validation/20261230_REVIEW50/impact50.py ../outputs/Study50
The destination must exist. No analysis, control, network or publication calls.

[REF docs/source/docs/validation/20261230_REVIEW50/impact50.py.md]
"""

import argparse
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")

ROOT = Path(__file__).resolve().parents[3]
SERIES = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
PRIOR = SERIES / "REVIEW_48"
WINDOWS = SERIES / "REVIEW_42/TrialWindows.csv"
JOB = "L5R40_M5_Gorkha_XY_ULS_1"
RUN = "M5_Gorkha_XY_ULS_1"
MODEL = "a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0"
FINISHED = "4c999f6c4314e53449867a8fb3ecee19ab9cbfebf49342ef13bb2d5481938675"
REGISTER = "68f7a9ade51bc8e3e08b55de5b38d9bc4a63102f7a2d27307a33081ab38771e9"
FIELDS = ("study", "layout", "method", "event", "axis", "part")
WINDOW = ("L5R40", "M5", "NLTHA", "Gorkha", "XY", "1")
CUTS = (
    ("Shear wall", "Whole pier shear", "Screen", "pier_screen", "pier_cut"),
    ("Steel plate", "In-plane shear", "Screen", "plate_screen", "plate_cut"),
    ("Steel plate", "Concurrent N, M and V", "Comparison", "NMV_reference", "NMV_cut"),
    ("Shear wall", "Net concrete shear stress", "Comparison", "RC_stress_reference", "RC_cut"),
    ("Shear wall", "Storey shear", "Screen", "storey_screen", "storey"),
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path, expected=None):
    raw = path.read_bytes()
    if expected:
        assert hashlib.sha256(raw).hexdigest() == expected, path.name
    return json.loads(raw)


def decode(blob):
    data = list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"), newline=""), strict=True))
    assert data and all(None not in r and None not in r.values() for r in data)
    return data


def rows(path):
    return decode(path.read_bytes())


def encode(data):
    fp = io.StringIO(newline="")
    writer = csv.DictWriter(fp, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return fp.getvalue().encode("utf-8")


def impact(checks, summary):
    """Review 48 contains only Kocaeli NLTHA windows. Never replace by axis alone."""
    raw = (PRIOR / "Impact.csv").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == REGISTER
    old = decode(raw)
    assert len(old) == 656
    assert {(r["event"], r["part"]) for r in old if r["method"] == "NLTHA"} == {("Kocaeli", "1")}
    assert Counter(r["axis"] for r in old if (r["study"], r["layout"], r["method"]) == WINDOW[:3]) == {
        "XY": 34,
        "YX": 34,
    }
    assert summary["job"] == JOB and summary["model_sha256"] == MODEL
    new = []

    def append(member, check, role, ratio, location, basis):
        if ratio:
            value = float(ratio)
            assert math.isfinite(value) and value >= 0
            status = {"Screen": ("WITHIN", "OVER"), "Comparison": ("REFERENCE", "REVIEW")}[role][value > 1]
        else:
            assert member == "FVD" and role == "Coverage"
            status = "NA"
        new.append(
            {
                **dict(zip(FIELDS, WINDOW, strict=True)),
                "member": member,
                "check": check,
                "ratio": ratio,
                "status": status,
                "location": location,
                "basis": basis,
            }
        )

    keys = ("key", "member", "check", "role")
    assert len(checks) == 31 == len({r["key"] for r in checks})
    assert {tuple(r[k] for k in keys) for r in checks} == {
        tuple(r[k] for k in keys) for r in rows(PRIOR / "L5Checks.csv")
    }
    for r in checks:
        assert (r["source"], r["run"], r["model_sha256"], r["state"]) == (JOB, RUN, MODEL, "ULS")
        assert (r["layout"], r["method"], r["earthquake"], r["direction"], r["part"]) == WINDOW[1:]
        if r["key"] in {"plate_stream", "wall_stream"}:
            assert r["status"] == "SEPARATE" and not r["ratio"]
            continue
        if r["key"] == "damper_absent":
            assert r["status"] == "N/A" and not r["ratio"]
        else:
            assert r["ratio"] and r["status"] not in {"N/A", "SEPARATE"}
        location = " / ".join(x for x in ("S" + r["storey"] if r["storey"] else "", r["object"]) if x)
        append(r["member"], r["check"], r["role"], r["ratio"], location, r["basis"] or r["remark"])
    for member, check, role, ratio, location in CUTS:
        append(
            member,
            check,
            role,
            summary[ratio],
            summary[location],
            "All accepted states, signed RC + embedded plate + jamb link. See L5Cuts.csv.",
        )
    assert Counter(r["status"] for r in new)["NA"] == 1
    assert sum(r["status"] in ("WITHIN", "OVER") for r in new) == 18
    combined = old + new
    identity = (*FIELDS, "member", "check")
    assert len({tuple(r[k] for k in identity) for r in combined}) == len(combined) == 690
    assert encode(combined).startswith(raw)
    return combined


def verify_trial(out):
    assert digest(WINDOWS) == "6d99a0e194d64ce7d11b7853dcb2e46c578003abd9f1142c0177e8e0bf7a814d"
    (job,) = [r for r in rows(WINDOWS) if r["id"] == JOB]
    assert (job["study"], job["layout"], "NLTHA", job["event"], job["axis"], job["part"]) == WINDOW
    trials = out / "Study42/Trials"
    folder = trials / "Runs" / JOB
    run = folder / RUN
    done = load(folder / "Finished.json", FINISHED)
    ident = load(folder / "Identity.json", done["identity_sha256"])
    matrix = load(trials / "Matrix.json", ident["matrix_sha256"])
    assert [j for j in matrix if j["id"] == JOB] == [ident["job"]]
    binding = ident["binding"]
    assert job["model_sha256"] == MODEL == binding["model_sha256"]
    assert binding["job_sha256"] == job["job_sha256"] and binding["job"] == JOB and done["run"] == RUN
    assert digest(run / "Completed.json") == done["completed_sha256"]
    assert digest(run / "Inputs.json") == binding["inputs_sha256"]
    receipt = load(run / "SignedCuts/Receipt.json")
    assert receipt["identity"] == binding and receipt["data_sha256"] == done["signed"]["data_sha256"]
    source = run / "NONLINEAR_RC/XY/Case_Summary.json"
    case = load(source)
    gate, diag = done["gate"], case["diagnostics"]
    assert gate == case["completion_gate"] and case["model_sha256"] == MODEL
    assert (case["pair_id"], case["orientation"], case["record_start_s"]) == ("Gorkha", "XY", 41.785)
    assert gate["accepted_states"] == receipt["states"] == 3131
    assert done["signed"]["peak_matches"] == len(receipt["cuts"]) == 375
    assert gate["achieved_time_s"] == float(job["duration_s"]) == 7.5
    assert gate["accepted_channels_finite"] and gate["time_monotonic"] and not gate["full_record_completed"]
    assert gate["status"] == "TRUNCATED_DIAGNOSTIC" and case["energy_balance_status"] == "PASS"
    assert diag["bisections"] == diag["failed_attempts"] == 130
    assert diag["accepted_test_tolerance"] == 1e-7 and not diag.get("relaxed_tolerance_steps")
    assert diag["final_relaxed_tolerance"] is None
    return job, done, receipt, source


def publication(out, job, done):
    assets = list((out / "Study46/Archive" / JOB).glob("*.zip.verified.json"))
    if not assets:
        raise FileNotFoundError(f"Await verified archive readback for {JOB}")
    (asset,) = assets
    release = load(asset)
    assert (release["job"], release["run"], release["model_sha256"]) == (JOB, RUN, MODEL)
    assert release["finished_sha256"] == FINISHED and release["read_back_utc"]
    assert release["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", release["sha256"])
    name = f"trial_{JOB}_{job['job_sha256'][:12]}.zip"
    assert asset.name == name + ".verified.json" and release["url"].endswith("/" + name)
    assert release["url"].startswith(
        "https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/"
    )
    gate = done["gate"]
    record = {
        "id": JOB,
        "job_sha256": job["job_sha256"],
        "model_sha256": MODEL,
        "run": RUN,
        "completed_sha256": done["completed_sha256"],
        "signed_sha256": done["signed"]["data_sha256"],
        "archive_sha256": release["sha256"],
        "archive_url": release["url"],
        "bytes": release["bytes"],
        "states": gate["accepted_states"],
        "cuts": done["signed"]["peak_matches"],
        "elapsed_s": gate["achieved_time_s"],
        "relaxed": 0,
        "status": gate["status"],
    }
    blob = encode([record])
    for p in SERIES.glob("REVIEW_*/L5Published.csv"):
        for r in rows(p):
            if r["id"] == JOB or r["job_sha256"] == job["job_sha256"]:
                assert p.parent.name == "REVIEW_50" and [r] == decode(blob), p
    return blob


def tables(out):
    job, done, receipt, source = verify_trial(out)
    members = out / "Study45/Members" / JOB
    cuts = out / "Study45/CutCheck" / JOB
    audit = out / "Study42/Trials/CompletedAudits" / JOB
    for folder in (members, cuts):
        (entry,) = [r for r in rows(folder / "Sources.csv") if r["path"].endswith("/Case_Summary.json")]
        assert entry["path"] in {source.relative_to(origin).as_posix() for origin in (out.parent, out / "Study42")}
        assert entry["sha256"] == digest(source)
    mapping = {
        "L5Checks": members / "Governing.csv",
        "L5Inventory": members / "Inventory.csv",
        "L5CutSummary": cuts / "Summary.csv",
        "L5Cuts": cuts / "Cuts.csv",
        "L5Floors": cuts / "Floors.csv",
        "L5Audit": audit / "Summary.csv",
        "L5Braces": audit / "Braces.csv",
        "L5Channels": audit / "Channels.csv",
        "L5Coverage": audit / "Coverage.csv",
    }
    blobs = {k: p.read_bytes() for k, p in mapping.items()}
    # Pin the nine original tables in alphabetical L5 name order, independent of the publication receipt.
    hashes = "".join(hashlib.sha256(blobs[k]).hexdigest() for k in sorted(blobs))
    assert (
        hashlib.sha256(hashes.encode()).hexdigest()
        == "66909bf130039065fe22c77465b25fe998fb73debdc84a49f0309c1774597862"
    )
    data = {k: decode(blob) for k, blob in blobs.items()}
    (inv,) = data["L5Audit"]
    (summary,) = data["L5CutSummary"]
    assert (inv["run"], inv["event"], inv["orientation"], inv["model_sha256"]) == (RUN, "Gorkha", "XY", MODEL)
    assert not inv["errors"] and int(inv["brace"]) == len(data["L5Braces"]) == 112 and int(inv["fvd"]) == 0
    assert int(inv["accepted_states"]) == int(summary["states"]) == receipt["states"]
    assert int(summary["state_cut_pairs"]) == receipt["states"] * 375
    assert len(data["L5Cuts"]) == len({r["cut"] for r in data["L5Cuts"]}) == 375
    assert {(r["pier"], float(r["z_m"])) for r in data["L5Cuts"]} == {tuple(c) for c in receipt["cuts"]}
    assert len(data["L5Floors"]) == len({(r["storey"], r["axis"]) for r in data["L5Floors"]}) == 50
    for r in data["L5Cuts"]:
        for key in ("total_record_s", "plate_record_s", "NMV_record_s", "rc_record_s"):
            assert 41.785 - 1e-8 <= float(r[key]) <= 49.285 + 1e-8
    for _, _, _, field, location in CUTS:
        floors = field == "storey_screen"
        peak = max(data["L5Floors" if floors else "L5Cuts"], key=lambda r: float(r[field]))
        assert float(peak[field]) == float(summary[field])
        assert peak["storey" if floors else "cut"] == summary[location]
    combined = impact(data["L5Checks"], summary)
    blobs["Impact"] = encode(combined)
    blobs["L5Published"] = publication(out, job, done)
    for key, blob in blobs.items():
        assert list(decode(blob)[0]) == list(rows(PRIOR / (key + ".csv"))[0]), key
        assert not re.search(rb"(?<![a-zA-Z])[a-zA-Z]:[\\/]|[\\/]Users[\\/]", blob), key
    return blobs


def create(dest):
    dest = dest.resolve(strict=True)
    if not dest.is_dir():
        raise NotADirectoryError(dest)
    blobs = tables(ROOT.parent / "outputs")
    files = {dest / (key + ".csv"): blob for key, blob in blobs.items()}
    for path in files:
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    for path, blob in files.items():
        with path.open("xb") as stream:
            stream.write(blob)
    print(JOB, "656 retained + 34 new", dict(Counter(r["status"] for r in decode(blobs["Impact"])[656:])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    create(parser.parse_args().destination)
