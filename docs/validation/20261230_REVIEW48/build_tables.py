"""Stage the single M5 Kocaeli YX publication from verified local outputs.

Run from the repository root using Python 3.12. The local sibling outputs tree
and the verified readback are required. Existing files must be byte-identical.
No solver, network, production publisher or editable model is opened.
"""
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re


if not __debug__:
    raise RuntimeError("Enable assertions")

JOB = "L5R40_M5_Kocaeli_YX_ULS_1"
XY = JOB.replace("_YX_", "_XY_")
MODEL = "a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0"
MATRIX = "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
PRIOR_IMPACT = "e52aa465c7dbb560ae96771089a5326bc78fdf20b47c246820607835c2205273"
SERIES = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
PREVIOUS = SERIES / "REVIEW_45"
REGISTER = SERIES / "REVIEW_42/TrialWindows.csv"


def digest(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp, strict=True))


def encode(records):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue().encode("utf8")


def job_record(root):
    jobs = rows(root / REGISTER)
    assert len({r["id"] for r in jobs}) == len(jobs) == 133
    rec, = [r for r in jobs if r["id"] == JOB]
    assert rec["model_sha256"] == MODEL
    assert (rec["layout"], rec["event"], rec["axis"], rec["part"]) == ("M5", "Kocaeli", "YX", "1")
    return rec


def impact(root, checks, summary):
    """Preserve all prior identities except seven verified Kocaeli YX placeholders."""
    file = root / PREVIOUS / "Impact.csv"
    assert digest(file) == PRIOR_IMPACT
    old = rows(file)
    assert len(old) == 629
    windows = rows(root / REGISTER)
    assert {(r["axis"], r["part"]) for r in windows if r["event"] == "Kocaeli"} == {("XY", "1"), ("YX", "1")}
    # Review 45 includes only the Kocaeli interval for each orientation.
    assert {(r["earthquake"], r["part"]) for r in rows(root / PREVIOUS / "L5Checks.csv")} == {("Kocaeli", "1")}
    prior, = rows(root / PREVIOUS / "L5Published.csv")
    assert prior["id"] == XY and prior["model_sha256"] == MODEL
    output, replaced = [], []
    for r in old:
        nl = r["method"] == "NLTHA"
        if nl:
            assert r["axis"] in {"XY", "YX"}
        if nl and (r["study"], r["layout"], r["axis"]) == ("L5R40", "M5", "YX"):
            replaced.append((r["member"], r["check"], r["status"]))
            continue
        output.append(dict(r, event="Kocaeli" if nl else "", part="1" if nl else ""))
    assert len(replaced) == 7
    assert set(replaced) == {("FVD", "Installation", "NA")} | {
        (member, "Kocaeli interval", "PENDING") for member in
        ("Beam", "Column", "Shear wall", "Coupling beam", "Steel plate", "Brace")}
    assert len(output) == 622

    def append(member, check, role, ratio, location, basis):
        if ratio:
            status = {"Screen": ("WITHIN", "OVER"), "Comparison": ("REFERENCE", "REVIEW")}[role][float(ratio) > 1]
        else:
            assert member == "FVD" and role == "Coverage"
            status = "NA"
        output.append(dict(study="L5R40", layout="M5", method="NLTHA", axis="YX", member=member,
                           check=check, ratio=ratio, status=status, location=location, basis=basis,
                           event="Kocaeli", part="1"))

    for r in checks:
        assert r["source"] == JOB and r["model_sha256"] == MODEL
        assert (r["earthquake"], r["direction"], r["part"]) == ("Kocaeli", "YX", "1")
        if r["status"] == "SEPARATE":
            continue
        location = " / ".join(x for x in ("S" + r["storey"] if r["storey"] else "", r["object"]) if x)
        append(r["member"], r["check"], r["role"], r["ratio"], location, r["basis"] or r["remark"])
    assert summary["job"] == JOB and summary["model_sha256"] == MODEL
    for member, check, role, ratio, location in [
        ("Shear wall", "Whole pier shear", "Screen", "pier_screen", "pier_cut"),
        ("Steel plate", "In-plane shear", "Screen", "plate_screen", "plate_cut"),
        ("Steel plate", "Concurrent N, M and V", "Comparison", "NMV_reference", "NMV_cut"),
        ("Shear wall", "Net concrete shear stress", "Comparison", "RC_stress_reference", "RC_cut"),
        ("Shear wall", "Storey shear", "Screen", "storey_screen", "storey")]:
        append(member, check, role, summary[ratio], summary[location],
               "All accepted states, signed RC + embedded plate + jamb link. See L5Cuts.csv.")
    keys = ("study", "layout", "method", "event", "axis", "part", "member", "check")
    assert len({tuple(r[k] for k in keys) for r in output}) == len(output) == 656
    assert Counter(r["status"] for r in output[622:]) == dict(WITHIN=18, REFERENCE=6, REVIEW=9, NA=1)
    return output


def put(path, blob):
    text = gzip.decompress(blob) if path.suffix == ".gz" else blob
    assert not re.search(rb"(?<![a-zA-Z])[a-zA-Z]:[\\/]|[\\/]Users[\\/]", text), path.name
    assert path.resolve() == path
    if path.exists():
        assert path.read_bytes() == blob, path.name
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as fp:
        fp.write(blob)


def create(root, outputs):
    study = outputs / "Study48"
    tables, evidence = study / "Tables", study / "Verify"
    trials = outputs / "Study42/Trials"
    folder = trials / "Runs" / JOB
    finished = load(folder / "Finished.json")
    run = folder / finished["run"]
    assert run.name == "M5_Kocaeli_YX_ULS_1"
    job = job_record(root)
    identity = load(folder / "Identity.json")
    assert digest(trials / "Matrix.json") == identity["matrix_sha256"] == MATRIX
    assert digest(folder / "Identity.json") == finished["identity_sha256"]
    assert digest(run / "Completed.json") == finished["completed_sha256"]
    assert digest(run / "Inputs.json") == identity["binding"]["inputs_sha256"]
    assert job["job_sha256"] == identity["binding"]["job_sha256"]
    assert identity["job"] == next(j for j in load(trials / "Matrix.json") if j["id"] == JOB)
    data = run / "NONLINEAR_RC/YX"
    case = load(data / "Case_Summary.json")
    gate, diag = case["completion_gate"], case["diagnostics"]
    assert case["model_sha256"] == MODEL and gate == finished["gate"]
    assert gate["accepted_states"] == 2359 and gate["accepted_channels_finite"] and gate["time_monotonic"]
    assert not gate["full_record_completed"] and gate["status"] == "TRUNCATED_DIAGNOSTIC"
    assert diag["bisections"] == diag["failed_attempts"] == 158
    assert diag["accepted_test_tolerance"] == 1e-7 and not diag.get("relaxed_tolerance_steps")
    assert diag["final_relaxed_tolerance"] is None and case["energy_balance_status"] == "PASS"
    audit = trials / "CompletedAudits" / JOB
    member = outputs / "Study45/Members" / JOB
    cuts = outputs / "Study45/CutCheck" / JOB
    mapping = {"L5Checks": member / "Governing.csv", "L5Inventory": member / "Inventory.csv",
               "L5CutSummary": cuts / "Summary.csv", "L5Cuts": cuts / "Cuts.csv", "L5Floors": cuts / "Floors.csv",
               "L5Audit": audit / "Summary.csv", "L5Braces": audit / "Braces.csv",
               "L5Channels": audit / "Channels.csv", "L5Coverage": audit / "Coverage.csv"}
    for name, source in mapping.items():
        filename = name + ".csv"
        assert list(rows(source)[0]) == list(rows(root / PREVIOUS / filename)[0])
        put(tables / filename, source.read_bytes())
    summary, = rows(mapping["L5CutSummary"])
    put(tables / "Impact.csv", encode(impact(root, rows(mapping["L5Checks"]), summary)))
    for parent, files in [(folder, ["Finished.json", "Identity.json", "Capture.json"]),
                          (run, ["Inputs.json"]), (run / "SignedCuts", ["Receipt.json"]), (audit, ["Pier.csv"])]:
        for filename in files:
            put(evidence / "Trial" / filename, (parent / filename).read_bytes())
    # Only mechanical fields go into the public summary. Native absolute paths stay local.
    values = {k: case[k] for k in ("model_sha256", "pair_id", "orientation", "physical_time_s",
              "record_start_s", "max_floor_edge_drift_X", "max_floor_edge_drift_Y", "max_story_drift_X",
              "max_story_drift_Y", "peak_base_shear_X_kN", "peak_base_shear_Y_kN", "peak_roof_UX_m",
              "peak_roof_UY_m", "energy_balance_status")}
    values.update({k: diag[k] for k in ("bisections", "failed_attempts", "accepted_test_tolerance")})
    values.update(relaxed=0, summary_sha256=digest(data / "Case_Summary.json"))
    put(evidence / "Trial/Response.json", (json.dumps(values, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    for label, source in (("Members", member), ("CutCheck", cuts)):
        put(evidence / label / JOB / "Sources.csv", (source / "Sources.csv").read_bytes())
    put(evidence / "Members" / JOB / "Details.csv.gz", (member / "Details.csv.gz").read_bytes())
    put(evidence / "CutCheck" / JOB / "Peaks.csv.gz", gzip.compress((cuts / "Peaks.csv").read_bytes(), mtime=0))
    assets = list((outputs / "Study46/Archive" / JOB).glob("*.zip.verified.json"))
    if not assets:
        raise FileNotFoundError("Await verified archive readback before adding publication")
    asset, = assets
    release = load(asset)
    assert release["job"] == JOB and release["run"] == run.name and release["model_sha256"] == MODEL
    assert release["finished_sha256"] == digest(folder / "Finished.json") and release["read_back_utc"]
    assert release["url"].endswith("/trial_" + JOB + "_" + job["job_sha256"][:12] + ".zip")
    assert release["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", release["sha256"])
    put(evidence / "Archive" / JOB / asset.name, asset.read_bytes())
    published = dict(id=JOB, job_sha256=job["job_sha256"], model_sha256=MODEL, run=run.name,
                     completed_sha256=finished["completed_sha256"], signed_sha256=finished["signed"]["data_sha256"],
                     archive_sha256=release["sha256"], archive_url=release["url"], bytes=release["bytes"],
                     states=gate["accepted_states"], cuts=finished["signed"]["peak_matches"],
                     elapsed_s=gate["achieved_time_s"], relaxed=0, status=gate["status"])
    assert list(published) == list(rows(root / PREVIOUS / "L5Published.csv")[0])
    put(tables / "L5Published.csv", encode([published]))
    print(JOB, "staged with verified archive", release["sha256"])


if __name__ == "__main__":
    create(Path.cwd().resolve(), Path.cwd().resolve().parent / "outputs")
