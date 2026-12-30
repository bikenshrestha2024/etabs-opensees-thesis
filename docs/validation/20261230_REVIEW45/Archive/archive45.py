"""Publish one previously audited L5R40 diagnostic. No solver or queue operations.

From kobe-y-drift-nltha-speed, pass a registered ID to stage a local ZIP.
Pass the same ID with --publish to upload and stream-verify the ZIP once.
Only the combined review carries the new comparison workbook and Word report.
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

if not __debug__ or os.name != "nt":
    raise RuntimeError("Use the Windows project environment with assertions enabled")
import msvcrt
import psutil

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OUT = Path.cwd().parent / "outputs"
TRIALS = OUT / "Study42/Trials"
BASE = OUT / "Depth650_4000/Build"
assert HERE == OUT / "Study45/Archive"
assert Path(sys.executable).resolve() == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
sys.path[:0] = [str(BASE), str(Path.cwd())]
import results_archive as ra

assert ra.BASE == BASE and ra.REPO == "bikenshrestha2024/etabs-opensees-thesis"
assert ra.TAG == "depth650-records-20261227"
MATRIX = "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
SCOPE = "Isolated L5R40 short diagnostic. Member acceptance remains separate."
GIB = 2**30


def read(path):
    assert path.resolve() == path and path.is_file(), path
    return json.loads(path.read_bytes())


def resources(extra=0):
    if shutil.disk_usage(HERE).free < 18 * GIB + extra or psutil.virtual_memory().available < 2 * GIB:
        raise RuntimeError("Resource deferral. Preserve the existing attempt and staged archive.")


def evidence(key):
    matrix = TRIALS / "Matrix.json"
    assert ra.digest(matrix) == MATRIX
    job, = [j for j in read(matrix) if j["id"] == key]
    assert job["study"] == "L5R40" and job["enable"] is False
    assert job["plate_schedule_mm"] == [55] * 5 + [36] * 20
    target = TRIALS / "Runs" / key
    done = read(target / "Finished.json")
    assert done["run"] == key.removeprefix("L5R40_")
    run = target / done["run"]
    plan = job["plan"]
    axis, layout = plan["orientation"], job["layout"]
    data = run / "NONLINEAR_RC" / axis
    prior = "InspectedV2" if layout == "M5" else "OtherInspected"
    ident = read(target / "Identity.json")
    assert ident == read(TRIALS / prior / key / "Identity.json")
    assert ident["job"] == job and ident["matrix_sha256"] == MATRIX
    assert ra.digest(target / "Identity.json") == done["identity_sha256"]
    assert ra.digest(run / "Completed.json") == done["completed_sha256"]
    card = read(run / "Inputs.json")
    assert card["plan"] == plan and all(card[k] == job[k] for k in ("layout", "model_sha256", "config_sha256"))
    assert [x["source_sha256"] for x in card["records"]] == [job["source_x_sha256"], job["source_y_sha256"]]
    finished = read(run / "Completed.json")
    summary = read(data / "Case_Summary.json")
    gate = done["gate"]
    assert finished["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
    assert gate == summary["completion_gate"] == finished["summary"]["cases"][0]["completion_gate"]
    assert summary["model_sha256"] == job["model_sha256"] and summary["orientation"] == axis
    assert summary["pair_id"] == plan["event"] and gate["status"] == "TRUNCATED_DIAGNOSTIC"
    assert gate["time_monotonic"] and gate["accepted_channels_finite"] and not gate["full_record_completed"]
    assert abs(gate["achieved_time_s"] - plan["duration_s"]) <= 1e-8
    diag = summary["diagnostics"]
    assert diag["accepted_test_tolerance"] <= 1e-7 and not diag.get("relaxed_tolerance_steps")
    assert diag["final_relaxed_tolerance"] is None and read(data / "Energy_Balance.json")["status"] == "PASS"
    n = gate["accepted_states"]
    capture = read(target / "Capture.json")
    receipt = read(run / "SignedCuts/Receipt.json")
    assert receipt["identity"] == capture["binding"] == ident["binding"]
    assert receipt["identity"]["inputs_sha256"] == ra.digest(run / "Inputs.json")
    assert ra.digest(run / "SignedCuts/Receipt.json") == capture["receipt_sha256"]
    assert n == done["signed"]["states"] == receipt["states"] == capture["states"]
    assert len(receipt["cuts"]) == done["signed"]["peak_matches"] == 375 and len(receipt["channels"]) == 24
    assert (run / "SignedCuts/Actions.f64").stat().st_size == n * 72008
    assert receipt["data_sha256"] == done["signed"]["data_sha256"]
    audit = TRIALS / "CompletedAudits" / key if layout == "M5" else target / "Audit"
    with (audit / "Summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        stats, = csv.DictReader(stream)
    assert stats["status"] == done.get("audit_status", "INVENTORY CHECKED") and not stats["errors"]
    assert stats["status"] in ("INVENTORY CHECKED", "COVERAGE OPEN")
    assert stats["run"] == run.name and stats["event"] == plan["event"] and stats["orientation"] == axis
    assert all(stats[k] == job[k] for k in ("layout", "model_sha256", "config_sha256"))
    assert list(map(float, stats["plate_mm"].split())) == job["plate_schedule_mm"]
    i = int(layout[1])
    counts = dict(accepted_states=n, beam=3300, column=450, wall=3200, plate=3200, coupling_beam=100,
                  pier_cuts=375, simultaneous_shear=375, sampled_plate_channels=6,
                  brace=(0, 20, 0, 56, 36, 112, 72)[i], fvd=(0, 0, 20, 0, 20, 0, 40)[i])
    assert all(int(stats[k]) == v for k, v in counts.items())
    files = {}

    def add(name, src):
        assert src.is_file() and src.resolve() == src and not src.is_symlink(), src
        assert not ra.PRIVATE.search(name) and name.casefold() not in files
        files[name.casefold()] = (name, src)

    for f in sorted(data.rglob("*")):
        if f.is_file() and f.suffix.lower() in {".json", ".csv", ".first_time", ".f32", ".out", ".pdf", ".png"}:
            if f.name != "OpenSees_Bidirectional_Input_Commands.json":
                add(f.relative_to(run).as_posix(), f)
    for name in ("Receipt.json", "Actions.f64"):
        add("SignedCuts/" + name, run / "SignedCuts" / name)
    for name in ("Finished.json", "Identity.json", "Capture.json"):
        add("Controls/" + name, target / name)
    for name in ("Completed.json", "Inputs.json", "Nonlinear_RC_Config.json", "Coupling_Beam_Strength.json"):
        add("Controls/" + name, run / name)
    config = read(run / "Nonlinear_RC_Config.json")
    for field, pin in (("reinforcement_design", "expected_reinforcement_sha256"),
                       ("wall_boundary_manifest", "expected_boundary_sha256")):
        source = run / Path(config[field]).name
        assert ra.digest(source) == config[pin]
        add("Controls/" + source.name, source)
    assert ra.digest(run / "Coupling_Beam_Strength.json") == config["coupling_beam_demand_sha256"]
    for name in ("Summary", "Coverage", "Channels", "Pier", "Braces", "Devices"):
        f = audit / (name + ".csv")
        if f.is_file():
            add("Audit/" + f.name, f)
    assert {"audit/summary.csv", "audit/coverage.csv", "audit/channels.csv", "audit/pier.csv"} <= files.keys()
    if counts["brace"]:
        assert "audit/braces.csv" in files
    if counts["fvd"]:
        assert "audit/devices.csv" in files
    pins = {"SignedCuts/Actions.f64": receipt["data_sha256"],
            f"NONLINEAR_RC/{axis}/Member_History.f32": done["member_sha256"],
            **{"Audit/" + k: v for k, v in done.get("channels", {}).items()}}
    meta = dict(name="trial_" + key + "_" + ident["binding"]["job_sha256"][:12],
                scope=SCOPE, kind="window", job=key, layout=layout, orientation=axis, gate=gate,
                model_sha256=job["model_sha256"], config_sha256=job["config_sha256"], matrix_sha256=MATRIX,
                plan=plan, plate_schedule_mm=job["plate_schedule_mm"], audit_status=stats["status"],
                counts=counts, event=plan["event"], run=run.name, finished_sha256=ra.digest(target / "Finished.json"),
                omitted="Source motions, solver scripts, model copies, machine paths, input commands and local process files.")
    return meta, sorted(files.values()), pins


def write_asset(z, name, source):
    before = source.stat()
    sig = hashlib.sha256()
    original = None
    if source.suffix == ".json":
        raw = source.read_bytes()
        if ra.PRIVATE.search(raw.decode("utf-8-sig")):
            original = hashlib.sha256(raw).hexdigest()
            raw = ra.dump(ra.clean(json.loads(raw)))
        assert not ra.PRIVATE.search(raw.decode("utf-8-sig")), name
        z.writestr(zipfile.ZipInfo(name), raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)
        sig.update(raw)
    else:
        item = zipfile.ZipInfo(name)
        item.compress_type = zipfile.ZIP_DEFLATED
        with source.open("rb") as src, z.open(item, "w", force_zip64=True) as dst:
            tail = b""
            for block in iter(lambda: src.read(2**20), b""):
                if source.suffix in (".csv", ".first_time", ".out"):
                    window = tail + block
                    assert not re.search(rb"(?i)[a-z]:[\\/]|[/\\](users|home)[/\\]|gh[pousr]_[a-z0-9]{25,}", window), name
                    tail = window[-64:]
                sig.update(block)
                dst.write(block)
    after = source.stat()
    assert (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
    return dict(file=name, bytes=z.getinfo(name).file_size, sha256=sig.hexdigest(), source_sha256=original or sig.hexdigest())


def inspect(asset, meta, files, pins):
    with zipfile.ZipFile(asset) as z:
        manifest = json.loads(z.read("Archive.json"))
        records = manifest.pop("files")
        assert manifest == meta and [r["file"] for r in records] == [f for f, _ in files]
        assert z.namelist() == [f for f, _ in files] + ["Archive.json"]
        for r, (name, src) in zip(records, files, strict=True):
            assert z.getinfo(name).file_size == r["bytes"] and ra.digest(src) == r["source_sha256"], name
            if r["source_sha256"] != r["sha256"]:
                assert src.suffix == ".json" and ra.PRIVATE.search(src.read_text(encoding="utf-8-sig"))
                assert hashlib.sha256(ra.dump(ra.clean(read(src)))).hexdigest() == r["sha256"], name
            with z.open(name) as stream:
                assert hashlib.file_digest(stream, "sha256").hexdigest() == r["sha256"], name
        by_name = {r["file"]: r["sha256"] for r in records}
        assert all(by_name[name] == sha for name, sha in pins.items())


def stream_check(asset, target=None):
    assert target is None and asset["browser_download_url"] == url(asset["name"])
    h, size = hashlib.sha256(), 0
    with ra.requests.get(asset["browser_download_url"], stream=True, timeout=(20, 240)) as response:
        response.raise_for_status()
        for block in response.iter_content(2**20):
            h.update(block)
            size += len(block)
    assert size == asset["size"] and "sha256:" + h.hexdigest() == asset["digest"]
    return h.hexdigest()


def url(name):
    return f"https://github.com/{ra.REPO}/releases/download/{ra.TAG}/{name}"


def archive(key, publish):
    resources()
    meta, files, pins = evidence(key)
    report = HERE / key
    assert report.resolve() == report
    report.mkdir(exist_ok=True)
    package = report / (meta["name"] + ".zip")
    staged = report / (package.name + ".staging")
    verified = report / (package.name + ".verified.json")
    pending = report / (verified.name + ".staging")
    for path in (package, staged, verified, pending):
        assert path.resolve() == path
    if not package.exists():
        assert not (verified.exists() or pending.exists() or publish), "Local staging required"
        if not staged.exists():
            resources(sum(f.stat().st_size for _, f in files) + 128 * 2**20)
            with zipfile.ZipFile(staged, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as z:
                entries = [write_asset(z, name, src) for name, src in files]
                body = ra.dump(dict(meta, files=entries))
                assert not ra.PRIVATE.search(body.decode())
                z.writestr(zipfile.ZipInfo("Archive.json"), body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)
        inspect(staged, meta, files, pins)
        staged.rename(package)
    else:
        assert not staged.exists()
        inspect(package, meta, files, pins)
    size, sha = package.stat().st_size, ra.digest(package)
    assert size < 2**31
    expected = dict(url=url(package.name), bytes=size, sha256=sha, run=meta["run"], job=key,
                    model_sha256=meta["model_sha256"], finished_sha256=meta["finished_sha256"], scope=SCOPE)
    if publish and not (verified.exists() or pending.exists()):
        resources()
        assert subprocess.check_output(["git", "remote", "get-url", "origin"], text=True).strip() == ra.REMOTE
        assert (ra.SITE / ".git").is_dir()
        ra.readback = stream_check
        asset, h = ra.upload(package)
        assert asset["browser_download_url"] == expected["url"] and asset["size"] == size and h == sha
        receipt = dict(expected, read_back_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        with pending.open("xb") as dst:
            dst.write(ra.dump(receipt))
            dst.flush()
            os.fsync(dst.fileno())
    if pending.exists():
        assert not verified.exists() and read(pending).items() >= expected.items()
        pending.rename(verified)
    if verified.exists():
        assert read(verified).items() >= expected.items() and read(verified)["read_back_utc"]
    print(package.name, size, sha, "verified release" if verified.exists() else "local ZIP checked", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("job")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    with (HERE / "Archive.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        archive(args.job, args.publish)
