"""[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]
Verify and pack the completed T3 M4 window using the project release format.

Run from the repository root in the Windows project environment. This script
does not contact GitHub or execute any model, dispatcher or report generator.
"""

import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile

if not __debug__ or os.name != "nt":
    raise RuntimeError("Use project Windows Python with assertions enabled")
import msvcrt

REPO = Path.cwd()
OUT = REPO.parent / "outputs"
DEST = OUT / "Study58/Archive"
ROOT = OUT / "OutriggerBeams/T3/Critical"
REGISTER = (
    REPO
    / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv"
)
JOB = "OutriggerBeamsT3_M4_Loma-Prieta_XY_ULS_1"
R = JOB.removeprefix("OutriggerBeamsT3_")
TOP = ROOT / "Runs" / JOB
RUN = TOP / R
REPORT = ROOT / "Reports" / JOB
FINISH = "46c390493337ce3e77cd9f4232c2dbe27aefbe9d30d1089a9fb7c515d1ef5d6e"
REPORTS = {
    "Run_Report.json": "57b7b90d9b6b534b46ea0c5438d5fe408605a72566d11d4024756ff5e378bd5f",
    "Member_Checks.csv": "51d926feea5daf2ef0bceb9fadf1d42cb34048b47de8259e1833e77283b7f86f",
    "Run_Report.xlsx": "1da6b129dbd807192c5d80df0166bb11e575b5e67f495e59857183a5cb14ed95",
    "Run_Report.docx": "361e8fdf46c75243d1ad82911f8e6d7bf9bd88ed3c33b0b44e7c2eef5c4e88d4",
}
MASK = {
    "Base_Motion_Audit.csv": ["ground_X_m_s2", "ground_Y_m_s2"],
    "Building_Nonlinear_history.csv": ["ground_AccelX_m_s2", "ground_AccelY_m_s2"],
}
SCOPE = (
    "M4 T3 Loma Prieta XY short diagnostic. The original automatic reports are preserved "
    "unchanged as evidence. Use Review 58 for the corrected brace count and interpretation. "
    "Member acceptance remains separate."
)


def helpers():
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]"""
    assert (
        Path(sys.executable).resolve()
        == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
    )
    assert DEST.resolve() == DEST
    sys.dont_write_bytecode = True
    for name, pin in (
        (
            "Study45/Archive/archive45.py",
            "4e7c2c0f8a2d86102d59e9e6d0ab0f31cda7fdc603228649878b50d334978bc0",
        ),
        (
            "Study46/Archive/archive46.py",
            "1d2208fa7df00a55eea22091ded98d88334b41ff5f31f904108cdc2298699cb6",
        ),
        (
            "Depth650_4000/Build/results_archive.py",
            "734add80c350141afaf775e9d9dbcde475cf4a1ce783dca5be3480b000a2cdee",
        ),
    ):
        path = OUT / name
        assert (
            path.resolve() == path
            and hashlib.sha256(path.read_bytes()).hexdigest() == pin
        )
        sys.path.insert(0, str(path.parent))
    import archive45 as pack
    import archive46 as release

    assert pack.ra.REPO == release.REPO == "bikenshrestha2024/etabs-opensees-thesis"
    assert pack.ra.TAG == release.TAG == "depth650-records-20261227"
    return pack, release


def resources(extra=0):
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]"""

    class Memory(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (k, ctypes.c_uint64)
            for k in "phys ram page commit virt vfree extended".split()
        ]

    m = Memory()
    m.size = ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    assert m.ram > 5 * 2**30 and m.commit > 7 * 2**30
    assert shutil.disk_usage(OUT).free > 25 * 2**30 + extra


def sources(pack, release):
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]"""
    read, digest = pack.read, pack.ra.digest
    assert (
        digest(REGISTER)
        == "fc843310c55a41c30ae8625fda00becb54e24153706d292c6ea7ca75de2fc20c"
    )
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        (row,) = [r for r in csv.DictReader(stream) if r["job"] == JOB]
    assert not (ROOT / "Publisher.lock").exists()
    for folder in ("Published", "Uploaded"):
        assert not any((ROOT / folder).glob("*M4*"))
    assert digest(TOP / "Finished.json") == FINISH
    done = read(TOP / "Finished.json")
    assert (
        done["run"] == R and digest(RUN / "Completed.json") == done["completed_sha256"]
    )
    assert (
        digest(TOP / "Identity.json")
        == done["identity_sha256"]
        == row["identity_sha256"]
    )
    ident = read(TOP / "Identity.json")
    assert ident == read(ROOT / "Prepared" / JOB / "Identity.json")
    job, card = ident["job"], read(RUN / "Inputs.json")
    assert (
        job["id"] == JOB
        and job["study"] == "OutriggerBeamsT3"
        and job["layout"] == "M4"
    )
    assert (
        hashlib.sha256(release.canonical(job)).hexdigest()
        == ident["binding"]["job_sha256"]
    )
    assert job["plate_schedule_mm"] == [55] * 5 + [36] * 20
    assert card["plan"] == job["plan"]
    assert all(
        card[k] == job[k] == row[k] for k in ("layout", "model_sha256", "config_sha256")
    )
    assert (
        digest(RUN / "Inputs.json")
        == ident["inputs_sha256"]
        == ident["binding"]["inputs_sha256"]
    )
    assert [r["source_sha256"] for r in card["records"]] == [
        job["source_x_sha256"],
        job["source_y_sha256"],
    ]
    data = RUN / "NONLINEAR_RC/XY"
    case, gate, complete = (
        read(data / "Case_Summary.json"),
        done["gate"],
        read(RUN / "Completed.json"),
    )
    assert (
        complete["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
        and case in complete["summary"]["cases"]
    )
    assert (
        gate
        == case["completion_gate"]
        == read(data / "Accepted_History_Completion_Gate.json")
    )
    assert (
        gate["status"] == "TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    )
    assert (
        gate["time_monotonic"]
        and gate["accepted_channels_finite"]
        and gate["first_time_s"] == 0
    )
    assert gate["achieved_time_s"] == float(row["duration_s"]) == 5.5
    assert case["record_start_s"] == float(row["start_s"]) == 4.355
    assert case["pair_id"] == "Loma Prieta" and case["orientation"] == "XY"
    assert case["model_sha256"] == job["model_sha256"]
    diag = case["diagnostics"]
    assert diag["accepted_test_tolerance"] <= 1e-7 and not diag.get(
        "relaxed_tolerance_steps"
    )
    assert (
        diag["final_relaxed_tolerance"] is None
        and read(data / "Energy_Balance.json")["status"] == "PASS"
    )
    assert diag["failed_attempts"] == diag["bisections"] == 61
    index = read(data / "Full_Recorder_Index.json")
    assert (
        index["status"] == "COMPLETE"
        and not index["unread_elements"]
        and not index["unavailable_responses"]
    )
    assert index["through_s"] == diag["last_accepted_time_s"] == gate["achieved_time_s"]
    groups = read(data / "Member_History_Index.json")["groups"]
    counts = {g["category"]: len(g["tags"]) for g in groups if "tags" in g}
    assert counts == {
        "BEAM": 3300,
        "COLUMN": 450,
        "BRACE": 36,
        "COUPLING BEAM": 100,
        "WALL": 3200,
    }
    assert (
        len(index["wall_shell_tags"]) == 3200 and len(index["coupling_hinges"]) == 100
    )
    tags = set(index["devices"])
    assert len(tags) == int(row["FVD"]) == len(card["devices"]) == 20
    assert {d["tag"] for d in card["devices"]} == tags
    for device in card["devices"]:
        assert device["parameters"] == dict(Cd=5200, K=float(row["K_kN_m"]), alpha=0.4)
    capture, signed = read(TOP / "Capture.json"), read(RUN / "SignedCuts/Receipt.json")
    assert signed["identity"] == capture["binding"] == ident["binding"]
    assert digest(RUN / "SignedCuts/Receipt.json") == capture["receipt_sha256"]
    states = gate["accepted_states"]
    assert (
        signed["states"]
        == states
        == index["samples"]
        == capture["states"]
        == diag["accepted_steps"] + 1
        == 2262
    )
    assert (
        len(signed["cuts"]) == done["cuts"]["peak_matches"] == 375
        and len(signed["channels"]) == 24
    )
    assert signed["data_sha256"] == done["cuts"]["data_sha256"]
    assert (RUN / "SignedCuts/Actions.f64").stat().st_size == states * 72008
    config = read(RUN / "Nonlinear_RC_Config.json")
    for name, key in (
        ("Coupling_Beam_Strength.json", "coupling_beam_demand_sha256"),
        ("Reinforcement_Design.json", "expected_reinforcement_sha256"),
        ("Wall_Boundary_Zones.json", "expected_boundary_sha256"),
    ):
        assert digest(RUN / name) == config[key]
    files = []
    for file in sorted(data.glob("*")):
        if (
            file.name == "OpenSees_Bidirectional_Input_Commands.json"
            or file.suffix in (".py", ".pdf", ".png")
        ):
            continue
        assert file.suffix in (
            ".json",
            ".csv",
            ".first_time",
            ".f32",
            ".out",
        ), file.name
        files.append((file.relative_to(RUN).as_posix(), file))
    files += [
        ("SignedCuts/" + name, RUN / "SignedCuts" / name)
        for name in ("Receipt.json", "Actions.f64")
    ]
    files += [
        ("Controls/" + name, TOP / name)
        for name in ("Finished.json", "Identity.json", "Capture.json")
    ]
    files.append(("Controls/Completed.json", RUN / "Completed.json"))
    info = read(REPORT / "Run_Report.json")
    assert (
        info["layout"] == row["layout"]
        and info["status"] == "COMPLETED_TRUNCATED_TRIAL"
    )
    assert not info["missing"] and info["design_acceptance"] == "NOT_VERIFIED"
    assert (info["tables"]["Braces"], info["tables"]["Dampers"]) == (36, 20)
    for name, pin in REPORTS.items():
        file = REPORT / name
        assert digest(file) == pin and time.time() - file.stat().st_mtime > 180
        if file.suffix in (".xlsx", ".docx"):
            pack.ra.review_office(file)
            with zipfile.ZipFile(file) as archive:
                assert archive.testzip() is None
                assert not any(
                    "embeddings/" in part or "externalLinks/" in part
                    for part in archive.namelist()
                )
        files.append(("Reports/" + name, file))
    figs = sorted((REPORT / "figures").glob("*.png"))
    assert sorted(info["figures"]) == [f.stem for f in figs] and len(figs) == 41
    files += [("Reports/figures/" + f.name, f) for f in figs]
    assert len({n.casefold() for n, _ in files}) == len(files)
    assert all(
        f.resolve() == f and f.is_file() and not pack.ra.PRIVATE.search(n)
        for n, f in files
    )
    assert {f.name for _, f in files} >= set(MASK)
    meta = dict(
        name="trial_" + JOB + "_" + ident["binding"]["job_sha256"][:12],
        scope=SCOPE,
        kind="window",
        job=JOB,
        layout=row["layout"],
        orientation="XY",
        event=row["event"],
        run=R,
        gate=gate,
        counts=dict(counts, FVD=len(tags)),
        model_sha256=job["model_sha256"],
        config_sha256=job["config_sha256"],
        plan=job["plan"],
        plate_schedule_mm=job["plate_schedule_mm"],
        finished_sha256=FINISH,
        removed_columns=MASK,
        omitted="Source ground motions, commands, input decks, model copies, scripts, paths and process files.",
    )
    pins = {
        "SignedCuts/Actions.f64": signed["data_sha256"],
        "NONLINEAR_RC/XY/Member_History.f32": done["member_sha256"],
    }
    pins.update({"Reports/" + key: value for key, value in REPORTS.items()})
    return meta, sorted(files), pins


def stripped(file, gate):
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md] Drop both recorded ground acceleration columns, retaining other fields exactly."""
    previous = -1
    with file.open("rb") as stream:
        for i, row in enumerate(stream):
            t, x, y, rest = row.split(b",", 3)
            if not i:
                assert [x.decode(), y.decode()] == MASK[file.name]
            else:
                assert float(t) > previous
                previous = float(t)
            yield t + b"," + rest
        assert i == gate["accepted_states"] and previous == gate["achieved_time_s"]


def stage(path, meta, files, pack):
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]"""
    resources(sum(f.stat().st_size for _, f in files) + 128 * 2**20)
    with zipfile.ZipFile(
        path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=4
    ) as z:
        entries = []
        for name, file in files:
            if file.name not in MASK:
                entries.append(pack.write_asset(z, name, file))
                continue
            raw = b"".join(stripped(file, meta["gate"]))
            assert not pack.ra.PRIVATE.search(raw.decode("utf-8-sig"))
            z.writestr(
                zipfile.ZipInfo(name),
                raw,
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=4,
            )
            entries.append(
                dict(
                    file=name,
                    bytes=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),
                    source_sha256=pack.ra.digest(file),
                )
            )
        body = pack.ra.dump(dict(meta, files=entries))
        assert not pack.ra.PRIVATE.search(body.decode())
        z.writestr(
            zipfile.ZipInfo("Archive.json"),
            body,
            compress_type=zipfile.ZIP_DEFLATED,
            compresslevel=4,
        )


def verify(path, meta, files, pins, pack, release):
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]"""
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("Archive.json"))
        records = manifest.pop("files")
        assert manifest == meta and z.namelist() == [n for n, _ in files] + [
            "Archive.json"
        ]
        for r, (name, f) in zip(records, files, strict=True):
            assert (name, pack.ra.digest(f), z.getinfo(name).file_size) == (
                r["file"],
                r["source_sha256"],
                r["bytes"],
            )
            with z.open(name) as src:
                assert (
                    hashlib.file_digest(src, "sha256").hexdigest() == r["sha256"]
                ), name
            if f.name in MASK:
                expected = hashlib.sha256(
                    b"".join(stripped(f, meta["gate"]))
                ).hexdigest()
            elif f.suffix == ".json" and r["source_sha256"] != r["sha256"]:
                expected = hashlib.sha256(
                    pack.ra.dump(pack.ra.clean(pack.read(f)))
                ).hexdigest()
            else:
                expected = r["source_sha256"]
            assert expected == r["sha256"] == pins.get(name, expected), name
        assert set(pins) <= set(z.namelist())
    with path.open("rb") as stream:
        return release.fingerprint(stream)


def main():
    """[REF docs/source/docs/validation/20261231_REVIEW58/stage58.py.md]"""
    pack, release = helpers()
    resources()
    with release.guarded(DEST / "Archive.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        meta, files, pins = sources(pack, release)
        name = meta["name"] + ".zip"
        path = release.guarded(DEST / name)
        prepared = release.guarded(DEST / "Prepared.json")
        base = dict(
            url=pack.url(name),
            run=R,
            job=JOB,
            model_sha256=meta["model_sha256"],
            finished_sha256=FINISH,
            scope=SCOPE,
        )
        assert not list(DEST.glob("*.staging"))
        assert all(
            f.name in (name, name + ".verified.json") for f in DEST.glob("*.zip*")
        )
        if not path.exists():
            assert not prepared.exists() and not list(DEST.glob("*.verified.json"))
            stage(path, meta, files, pack)
        spec = dict(base, **verify(path, meta, files, pins, pack, release))
        release.validate(spec, base)
        if prepared.exists():
            assert spec == pack.read(prepared)
        else:
            release.record(prepared, spec)
        print(
            "Local verified",
            name,
            len(files),
            spec["bytes"],
            spec["sha256"],
            flush=True,
        )


if __name__ == "__main__":
    main()
