"""Archive the closed B21 diagnostic only. Default is local. Use --publish for one verified release.

Run from the repository root in the project Python 3.12 environment with the Study45 and Study46
archive helpers available. [REF docs/source/docs/validation/20261230_REVIEW52/archive52.py.md]
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile

if not __debug__ or os.name != "nt":
    raise RuntimeError("Use project Windows Python with assertions enabled")

import msvcrt

REPO = Path(__file__).resolve().parents[3]
OUT = REPO.parent / "outputs"
BASE = OUT / "OutriggerBeams/B21"
KEY = "OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"
RUN = "M5_Gorkha_XY_ULS_1"
TOP = BASE / "Nonlinear/Runs" / KEY
STAGE = OUT / "Study52/Archive"
FINISH = "9670b0851d72da87b527358b6d0c2e43bbd919fd1878d81d09139eee27f031ce"
SCOPE = "M5 B21 Gorkha XY short diagnostic. Member acceptance remains separate."
MASK = {
    "Base_Motion_Audit.csv": ["ground_X_m_s2", "ground_Y_m_s2"],
    "Building_Nonlinear_history.csv": ["ground_AccelX_m_s2", "ground_AccelY_m_s2"],
}


def _helpers():
    assert Path.cwd() == REPO and STAGE.resolve() == STAGE
    assert sys.executable and Path(sys.executable).resolve() == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
    for name, pin in (
        ("Study45/Archive/archive45.py", "4e7c2c0f8a2d86102d59e9e6d0ab0f31cda7fdc603228649878b50d334978bc0"),
        ("Study46/Archive/archive46.py", "1d2208fa7df00a55eea22091ded98d88334b41ff5f31f904108cdc2298699cb6"),
        ("Depth650_4000/Build/results_archive.py", "734add80c350141afaf775e9d9dbcde475cf4a1ce783dca5be3480b000a2cdee"),
    ):
        path = OUT / name
        assert path.resolve() == path and hashlib.sha256(path.read_bytes()).hexdigest() == pin
        sys.path.insert(0, str(path.parent))
    sys.dont_write_bytecode = True
    import archive45 as pack
    import archive46 as release

    assert pack.ra.REPO == release.REPO and pack.ra.TAG == release.TAG == "depth650-records-20261227"
    return pack, release


def _sources(pack):
    read, digest = pack.read, pack.ra.digest
    run = TOP / RUN
    data = run / "NONLINEAR_RC/XY"
    assert digest(TOP / "Finished.json") == FINISH
    done = read(TOP / "Finished.json")
    assert done["run"] == RUN and digest(run / "Completed.json") == done["completed_sha256"]
    assert digest(TOP / "Identity.json") == done["identity_sha256"]
    ident = read(TOP / "Identity.json")
    assert ident == read(BASE / "Nonlinear/Prepared" / KEY / "Identity.json")
    job, card = ident["job"], read(run / "Inputs.json")
    assert job["id"] == KEY and job["study"] == "OutriggerBeamsB21" and job["layout"] == "M5"
    assert job["plate_schedule_mm"] == [55] * 5 + [36] * 20
    assert card["plan"] == job["plan"] and not card["devices"]
    assert all(card[k] == job[k] for k in ("layout", "model_sha256", "config_sha256"))
    assert digest(run / "Inputs.json") == ident["inputs_sha256"] == ident["binding"]["inputs_sha256"]
    assert [r["source_sha256"] for r in card["records"]] == [job["source_x_sha256"], job["source_y_sha256"]]
    case = read(data / "Case_Summary.json")
    gate = done["gate"]
    complete = read(run / "Completed.json")
    assert complete["status"] == "NONLINEAR_RC_PROCESS_FINISHED" and case in complete["summary"]["cases"]
    assert gate == case["completion_gate"] and gate["status"] == "TRUNCATED_DIAGNOSTIC"
    assert gate["time_monotonic"] and gate["accepted_channels_finite"] and not gate["full_record_completed"]
    assert gate["achieved_time_s"] == 7.5 and case["record_start_s"] == 41.785
    assert case["pair_id"] == "Gorkha" and case["orientation"] == "XY" and case["model_sha256"] == job["model_sha256"]
    diag = case["diagnostics"]
    assert diag["accepted_test_tolerance"] <= 1e-7 and not diag.get("relaxed_tolerance_steps")
    assert diag["final_relaxed_tolerance"] is None and read(data / "Energy_Balance.json")["status"] == "PASS"
    index = read(data / "Full_Recorder_Index.json")
    assert index["status"] == "COMPLETE" and not index["unread_elements"] and not index["unavailable_responses"]
    groups = read(data / "Member_History_Index.json")["groups"]
    counts = {g["category"]: len(g["tags"]) for g in groups if "tags" in g}
    assert counts == {"BEAM": 3300, "COLUMN": 450, "BRACE": 112, "COUPLING BEAM": 100, "WALL": 3200}
    assert not index["devices"] and len(index["wall_shell_tags"]) == 3200
    capture = read(TOP / "Capture.json")
    signed = read(run / "SignedCuts/Receipt.json")
    assert signed["identity"] == capture["binding"] == ident["binding"]
    assert digest(run / "SignedCuts/Receipt.json") == capture["receipt_sha256"]
    assert signed["states"] == gate["accepted_states"] == index["samples"] == capture["states"] == 3128
    assert len(signed["cuts"]) == done["cuts"]["peak_matches"] == 375 and len(signed["channels"]) == 24
    assert signed["data_sha256"] == done["cuts"]["data_sha256"]
    config = read(run / "Nonlinear_RC_Config.json")
    files = []
    for file in sorted(data.glob("*")):
        if file.name == "OpenSees_Bidirectional_Input_Commands.json" or file.suffix in (".py", ".pdf", ".png"):
            continue
        assert file.suffix in (".json", ".csv", ".first_time", ".f32", ".out"), file.name
        files.append((file.relative_to(run).as_posix(), file))
    files += [("SignedCuts/" + name, run / "SignedCuts" / name) for name in ("Receipt.json", "Actions.f64")]
    files += [("Controls/" + name, TOP / name) for name in ("Finished.json", "Identity.json", "Capture.json")]
    files += [("Controls/" + name, run / name) for name in ("Completed.json", "Inputs.json", "Nonlinear_RC_Config.json")]
    for name, key in (("Coupling_Beam_Strength.json", "coupling_beam_demand_sha256"),
                      ("Reinforcement_Design.json", "expected_reinforcement_sha256"),
                      ("Wall_Boundary_Zones.json", "expected_boundary_sha256")):
        assert digest(run / name) == config[key]
        files.append(("Controls/" + name, run / name))
    assert digest(BASE / "Report/Member_Checks.csv") == "d4752c4259a9c874e1365372e35d6df5590d89ff72c896668426e8184aca9404"
    files.append(("Audit/Member_Checks.csv", BASE / "Report/Member_Checks.csv"))
    assert len({n.casefold() for n, _ in files}) == len(files)
    assert all(f.resolve() == f and f.is_file() and not pack.ra.PRIVATE.search(n) for n, f in files)
    assert {f.name for _, f in files} >= set(MASK)
    meta = dict(name="trial_" + KEY + "_" + ident["binding"]["job_sha256"][:12], scope=SCOPE, kind="window",
                job=KEY, layout="M5", orientation="XY", event="Gorkha", run=RUN, gate=gate, counts=counts,
                model_sha256=job["model_sha256"], config_sha256=job["config_sha256"], plan=job["plan"],
                plate_schedule_mm=job["plate_schedule_mm"], finished_sha256=FINISH, removed_columns=MASK,
                omitted="Ground motions, commands, model copies, scripts, paths, figures and process files.")
    return meta, sorted(files), {"SignedCuts/Actions.f64": signed["data_sha256"],
                                 "NONLINEAR_RC/XY/Member_History.f32": done["member_sha256"]}


def _strip(file):
    """Exclude the two direct waveform columns, preserving every other field exactly."""
    with file.open("rb") as stream:
        for i, row in enumerate(stream):
            t, x, y, rest = row.split(b",", 3)
            if not i:
                assert [x.decode(), y.decode()] == MASK[file.name]
            yield t + b"," + rest
        assert i == 3128


def _stage(path, meta, files, pins, pack):
    pack.resources(sum(f.stat().st_size for _, f in files) + 128 * 2**20)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as z:
        entries = []
        for name, file in files:
            if file.name not in MASK:
                entries.append(pack.write_asset(z, name, file))
                continue
            raw = b"".join(_strip(file))
            assert not pack.ra.PRIVATE.search(raw.decode("utf-8-sig"))
            z.writestr(zipfile.ZipInfo(name), raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)
            entries.append(dict(file=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                                source_sha256=pack.ra.digest(file)))
        body = pack.ra.dump(dict(meta, files=entries))
        assert not pack.ra.PRIVATE.search(body.decode())
        z.writestr(zipfile.ZipInfo("Archive.json"), body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)


def _verify(path, meta, files, pins, pack, release):
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("Archive.json"))
        records = manifest.pop("files")
        assert manifest == meta and z.namelist() == [n for n, _ in files] + ["Archive.json"]
        for r, (name, f) in zip(records, files, strict=True):
            assert (name, pack.ra.digest(f), z.getinfo(name).file_size) == (r["file"], r["source_sha256"], r["bytes"])
            with z.open(name) as src:
                assert hashlib.file_digest(src, "sha256").hexdigest() == r["sha256"], name
            if f.name in MASK:
                expected = hashlib.sha256(b"".join(_strip(f))).hexdigest()
            elif f.suffix == ".json" and r["source_sha256"] != r["sha256"]:
                expected = hashlib.sha256(pack.ra.dump(pack.ra.clean(pack.read(f)))).hexdigest()
            else:
                expected = r["source_sha256"]
            assert expected == r["sha256"] == pins.get(name, expected), name
        assert set(pins) <= set(z.namelist())
    with path.open("rb") as stream:
        return release.fingerprint(stream)

def _publish(pack, release, name, path, spec, proof):
    remote = release.Remote(pack.ra)
    asset = remote.existing(name)
    if asset is None:
        pack.resources()
        with path.open("rb") as stream:
            asset = remote.upload(name, stream, spec["bytes"])
    assert asset["name"] == name and asset["state"] == "uploaded" and asset["size"] == spec["bytes"]
    assert asset["digest"] == "sha256:" + spec["sha256"] and asset["browser_download_url"] == spec["url"]
    h, size = hashlib.sha256(), 0
    for chunk in remote.readback(name):
        h.update(chunk)
        size += len(chunk)
        assert size <= spec["bytes"]
    assert size == spec["bytes"] and h.hexdigest() == spec["sha256"]
    release.record(proof, dict(spec, read_back_utc=datetime.now(timezone.utc).isoformat()))


def _main(publish):
    pack, release = _helpers()
    pack.resources()
    STAGE.mkdir(parents=True, exist_ok=True)
    with release.guarded(STAGE / "Archive.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        meta, files, pins = _sources(pack)
        name = meta["name"] + ".zip"
        path = release.guarded(STAGE / name)
        proof = STAGE / (name + ".verified.json")
        prepared = STAGE / "Prepared.json"
        base = dict(url=pack.url(name), run=RUN, job=KEY, model_sha256=meta["model_sha256"],
                    finished_sha256=FINISH, scope=SCOPE)
        old, saved = release.ledger(prepared), release.ledger(proof)
        if saved is not None:
            release.validate(saved, base)
            assert old is not None and all(saved[k] == v for k, v in old.items())
            assert datetime.fromisoformat(saved["read_back_utc"]).tzinfo
            print("Already verified", saved["sha256"])
            return
        assert all(f == path for f in STAGE.glob("*.zip*")), "Resolve conflicting local archive"
        if not path.exists():
            assert old is None and not publish, "Prepare once locally before publication"
            _stage(path, meta, files, pins, pack)
        spec = dict(base, **_verify(path, meta, files, pins, pack, release))
        release.validate(spec, base)
        if old is None:
            assert not publish
            release.record(prepared, spec)
        else:
            assert spec == old, "Staged bytes changed"
        print("Local verified", name, len(files), spec["bytes"], spec["sha256"], flush=True)
        if publish:
            _publish(pack, release, name, path, spec, proof)
            print("Readback verified", proof.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--publish", action="store_true")
    _main(parser.parse_args().publish)
