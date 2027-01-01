"""[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]
Verify and pack the completed T3 M1 and M3 windows using the project release format.

Use stage63.py M1 or M3 from the repository root in the Windows project environment. This script
does not contact GitHub or execute any model, dispatcher or report generator.
"""

import csv
import re
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

if not __debug__ or os.name != "nt":
    raise RuntimeError("Use project Windows Python with assertions enabled")
import msvcrt

REPO = Path.cwd()
OUT = REPO.parent / "outputs"
ARCHIVE = OUT / "Study63/Archive"
ROOT = OUT / "OutriggerBeams/T3/Critical"
REGISTER = (
    REPO
    / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv"
)
PINS = {
    "M1": {
        "finish": "ed173e5539f6d6e3404b074a6087f768bb0bebb75a963a106ade56f1f89b4914",
        "reports": {
            "Member_Checks.csv": "2bb59512e41013f07b62ac51d0a2d2e3cac8807decf62d0c7e2d574f2f188c5e",
            "Run_Report.docx": "6491377d6eada98859b91eb568a0e5d1fc82964083ee566b5fddcddcc75a17c9",
            "Run_Report.json": "7af4709c9e1b00a608435a21a384b1b60495cd54d50e7e0f1b2c4d0bcf804f23",
            "Run_Report.xlsx": "36f5a63aa0bade2851f598414f464e6eada14195f4d289ad8443b05f9de358be",
        },
    },
    "M3": {
        "finish": "4c16ab0e4a8dd7e12e7a90d00b04c02cdf67745569be779ed6dc2f5a3ae23d5f",
        "reports": {
            "Member_Checks.csv": "d2650d75ff72a21b4e8fbda7a7162e49eff8a5764866359df9762866fdce2a58",
            "Run_Report.docx": "66ded05e965f0d1e25b24d994598ba220984be98796fa9ec44fd03c662f35e65",
            "Run_Report.json": "ae73934df37016bc861f054b9c394ca6e0dac3525c14605524f8e17fda79721f",
            "Run_Report.xlsx": "c4d370da409fccd360394031b555fde3ca9c0696b0a9fc7b18be14022185f826",
        },
    },
}
EXPECTED = {
    "M1": ("Gorkha", 41.785, 123, 20, 0, 39),
    "M3": ("Gorkha", 41.785, 121, 56, 0, 39),
}
SAFE_JSON = {
    "Accepted_History_Completion_Gate.json",
    "Device_Demand_Summary.json",
    "Member_History_Index.json",
    "Full_Recorder_Index.json",
    "Energy_Balance.json",
    "Transient_Performance.json",
    "Case_Summary.json",
    "Buckling_Braces.json",
}
SAFE_CSV = {
    "BaseShear_RoofDisplacement_XY.csv",
    "Brace_Envelopes.csv",
    "Brace_History.csv",
    "Building_Nonlinear_history.csv",
    "Column_Axial_History.csv",
    "Concurrent_Final_Frame_Actions.csv",
    "Coupling_Beam_Checks.csv",
    "Coupling_Beam_History.csv",
    "Device_Accepted_Step_History.csv",
    "Device_Demand_Summary.csv",
    "Drift_Check_EXPLORATORY_XY_V132.csv",
    "Energy_Balance.csv",
    "Energy_By_Member_Kind.csv",
    "Floor_Edge_Drift_EXPLORATORY_XY_V132.csv",
    "Material_States.csv",
    "Member_Energy.csv",
    "Member_States.csv",
    "Member_States_by_Storey.csv",
    "Step_Performance.csv",
    "Storey_Force_Envelopes.csv",
    "Storey_Forces_History.csv",
    "Tracked_Element_Force_Displacement.csv",
    "Tracked_Frame_Moment_Curvature.csv",
    "Tracked_Wall_Stress_Strain.csv",
    "Wall_Pier_Checks.csv",
    "Wall_Plane_Checks.csv",
    "Wall_Shear_ACI_Checks.csv",
}
DERIVED = {
    "Full_Recorder_Index.json",
    "Case_Summary.json",
    "Energy_Balance.json",
    "Buckling_Braces.json",
}
OFFICE_ID = re.compile(
    r"(?i)\bnodes?\b|node_[ij]|\bjoint[_ :#]+[0-9]+|\bsupport[_ :#]+[0-9]+|\bN[0-9]+_[FM]|\bground[_ ](?:accel|[xy]_)|\bconnectivity\b"
)
MASK = {
    "Building_Nonlinear_history.csv": ["ground_AccelX_m_s2", "ground_AccelY_m_s2"]
    + [
        f"Storey_{s}_U{axis}_relative_accel_m_s2"
        for s in range(1, 26)
        for axis in ("X", "Y")
    ],
}


def run_key(layout):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""
    event = EXPECTED[layout][0]
    return f"OutriggerBeamsT3_{layout}_{event}_XY_ULS_1"


def helpers():
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""
    assert (
        Path(sys.executable).resolve()
        == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
    )
    assert ARCHIVE.resolve() == ARCHIVE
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
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""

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


def inspect_fields(obj):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md] Reject identifiers of nodes including numeric dictionary keys."""
    if isinstance(obj, dict):
        for key, item in obj.items():
            assert not re.search(
                r"(?i)^[-+]?\d+$|node|joint|coord|connect|support|^ends$|^active_tags$|^xyz|^x_m$|^y_m$|^z_m$",
                key,
            ), key
            inspect_fields(item)
    elif isinstance(obj, list):
        for item in obj:
            inspect_fields(item)
    elif isinstance(obj, str):
        assert not OFFICE_ID.search(obj), obj[:60]


def projected(p, pack):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md] Only output responses and member associations, never model geometry or supports."""
    doc = pack.read(p)
    if p.name == "Full_Recorder_Index.json":
        doc = {
            k: doc[k]
            for k in (
                "samples",
                "status",
                "through_s",
                "units",
                "native",
                "unavailable_responses",
                "unread_elements",
            )
        }
        doc["native"] = [
            item
            for item in doc["native"]
            if not item["file"].startswith("Slab_Peak_Nodal_Actions")
        ]
        for item in doc["native"]:
            assert set(item) == {"channels", "file", "request", "source", "tags"}
            assert all(isinstance(t, int) and t >= 100000 for t in item["tags"])
    elif p.name == "Buckling_Braces.json":
        doc = {
            "braces": [
                {
                    k: b[k]
                    for k in (
                        "tag",
                        "source",
                        "buckling_kN",
                        "design_tension_kN",
                        "design_compression_kN",
                        "nominal_tension_kN",
                        "nominal_compression_kN",
                        "yield_kN",
                        "slenderness",
                    )
                }
                for b in doc["braces"]
            ]
        }
    elif p.name == "Case_Summary.json":
        diag = doc["diagnostics"]
        doc = {
            k: doc[k]
            for k in (
                "completion_gate",
                "pair_id",
                "orientation",
                "record_start_s",
                "status",
                "model_sha256",
                "peak_base_shear_X_kN",
                "peak_base_shear_Y_kN",
                "max_story_drift_X",
                "max_story_drift_Y",
                "peak_roof_UX_m",
                "peak_roof_UY_m",
            )
        }
        doc["diagnostics"] = {
            k: diag[k]
            for k in (
                "accepted_steps",
                "accepted_test_tolerance",
                "bisections",
                "failed_attempts",
                "final_relaxed_tolerance",
                "last_accepted_time_s",
            )
        }
    elif p.name == "Energy_Balance.json":
        doc.pop("mass_node_count", None)
    inspect_fields(doc)
    raw = pack.ra.dump(doc) if p.name in DERIVED else p.read_bytes()
    assert not pack.ra.PRIVATE.search(raw.decode("utf-8-sig"))
    return raw


def sources(pack, release, layout):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""
    event, start, cuts, braces, devices, figures = EXPECTED[layout]
    JOB = run_key(layout)
    R = JOB.removeprefix("OutriggerBeamsT3_")
    TOP = ROOT / "Runs" / JOB
    RUN = TOP / R
    REPORT = ROOT / "Reports" / JOB
    FINISH = PINS[layout]["finish"]
    REPORTS = PINS[layout]["reports"]
    SCOPE = (
        f"{layout} T3 {event} XY short diagnostic. The original automatic reports are preserved "
        "unchanged as evidence. Use Review 63 for reconciled checks and interpretation. "
        "Member acceptance remains separate."
    )
    read, digest = pack.read, pack.ra.digest
    assert (
        digest(REGISTER)
        == "fc843310c55a41c30ae8625fda00becb54e24153706d292c6ea7ca75de2fc20c"
    )
    with REGISTER.open(encoding="utf-8-sig", newline="") as stream:
        (row,) = [r for r in csv.DictReader(stream) if r["job"] == JOB]
    assert not (ROOT / "Publisher.lock").exists()
    for folder in ("Published", "Uploaded"):
        assert not any((ROOT / folder).glob(f"*{layout}*"))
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
        and job["layout"] == layout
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
    assert gate["achieved_time_s"] == float(row["duration_s"]) == 7.5
    assert case["record_start_s"] == float(row["start_s"]) == start
    assert case["pair_id"] == event and case["orientation"] == "XY"
    assert case["model_sha256"] == job["model_sha256"]
    diag = case["diagnostics"]
    assert diag["accepted_test_tolerance"] <= 1e-7 and not diag.get(
        "relaxed_tolerance_steps"
    )
    assert (
        diag["final_relaxed_tolerance"] is None
        and read(data / "Energy_Balance.json")["status"] == "PASS"
    )
    assert float(row["tolerance_m"]) == 1e-7 and float(row["dt_s"]) == 0.0025
    assert row["axis"] == "XY" and row["part"] == "1" and row["event"] == event
    assert diag["failed_attempts"] == diag["bisections"] == cuts
    index = read(data / "Full_Recorder_Index.json")
    assert (
        index["status"] == "COMPLETE"
        and not index["unread_elements"]
        and not index["unavailable_responses"]
    )
    assert index["through_s"] == diag["last_accepted_time_s"] == gate["achieved_time_s"]
    groups = read(data / "Member_History_Index.json")["groups"]
    counts = {g["category"]: len(g["tags"]) for g in groups if "tags" in g}
    counts.setdefault("BRACE", 0)
    assert counts == {
        "BEAM": 3300,
        "COLUMN": 450,
        "BRACE": braces,
        "COUPLING BEAM": 100,
        "WALL": 3200,
    }
    assert (
        len(index["wall_shell_tags"]) == 3200 and len(index["coupling_hinges"]) == 100
    )
    tags = set(index["devices"])
    assert len(tags) == int(row["FVD"]) == len(card["devices"]) == devices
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
        == 3001 + cuts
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
            file.name in SAFE_JSON
            or file.name in SAFE_CSV
            or file.name == "Member_History.f32"
        ):
            pass
        elif not re.fullmatch(
            r"(?:Beam|Column|Coupling_Beam|Wall|Slab|Brace)_[a-zA-Z_0-9]+\.out(?:\.first_time)?",
            file.name,
        ):
            continue
        if file.name.startswith("Slab_Peak_Nodal_Actions"):
            continue
        if file.suffix == ".csv":
            with file.open("r", encoding="utf-8-sig") as src:
                header = src.readline().rstrip().split(",")
            assert all(
                not re.search(
                    r"(?i)node|joint|coord|^N\d+_|^Support_\d+_|^x_m$|^y_m$|^z_m$|^ground_",
                    c,
                )
                for c in header
                if c not in MASK.get(file.name, [])
            )
        files.append((file.relative_to(RUN).as_posix(), file))
    files += [
        ("SignedCuts/" + name, RUN / "SignedCuts" / name)
        for name in ("Receipt.json", "Actions.f64")
    ]
    files += [
        ("Controls/" + name, TOP / name) for name in ("Finished.json", "Capture.json")
    ]
    info = read(REPORT / "Run_Report.json")
    assert (
        info["layout"] == row["layout"]
        and info["status"] == "COMPLETED_TRUNCATED_TRIAL"
    )
    assert not info["missing"] and info["design_acceptance"] == "NOT_VERIFIED"
    assert info["tables"].get("Braces", 0) == braces == int(row["braces"])
    assert info["tables"].get("Dampers", 0) == devices
    for name, pin in REPORTS.items():
        file = REPORT / name
        assert digest(file) == pin and time.time() - file.stat().st_mtime > 180
        if file.suffix in (".xlsx", ".docx"):
            pack.ra.review_office(file)
            with zipfile.ZipFile(file) as archive:
                assert archive.testzip() is None
                for part in archive.namelist():
                    if part.endswith(".rels"):
                        for link in ET.fromstring(archive.read(part)):
                            if link.get("TargetMode") == "External":
                                target = urlparse(link.get("Target"))
                                assert link.get("Type").endswith("/hyperlink")
                                assert target.scheme == "https" and target.netloc in {
                                    "bookstore.eucentre.it",
                                    "doi.org",
                                    "giwmscdnone.gov.np",
                                    "www.iitk.ac.in",
                                    "ceae.ku.edu",
                                    "peer.berkeley.edu",
                                }
                    if part.endswith((".xml", ".rels")):
                        assert not OFFICE_ID.search(
                            archive.read(part).decode("utf-8")
                        ), part
                assert not any(
                    "embeddings/" in part or "externalLinks/" in part
                    for part in archive.namelist()
                )
        files.append(("Reports/" + name, file))
    figs = sorted((REPORT / "figures").glob("*.png"))
    assert all(time.time() - f.stat().st_mtime > 180 for f in figs)
    assert sorted(info["figures"]) == [f.stem for f in figs] and len(figs) == figures
    files += [("Reports/figures/" + f.name, f) for f in figs]
    assert len({n.casefold() for n, _ in files}) == len(files)
    assert all(
        f.resolve() == f and f.is_file() and not pack.ra.PRIVATE.search(n)
        for n, f in files
    )
    assert {f.name for _, f in files} >= set(MASK)
    for _, src in files:
        if src.suffix == ".json":
            projected(src, pack)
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
        projected_json=sorted(DERIVED),
        omitted="Source ground motions, nodal identifiers and connectivity, individual supports, geometry decks, commands, model copies, scripts, paths and process files.",
    )
    pins = {
        "SignedCuts/Actions.f64": signed["data_sha256"],
        "NONLINEAR_RC/XY/Member_History.f32": done["member_sha256"],
    }
    pins.update({"Reports/" + key: value for key, value in REPORTS.items()})
    return meta, sorted(files), pins


def stripped(file, gate):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md] Drop both recorded ground acceleration columns, retaining other fields exactly."""
    previous = -1
    with file.open("rb") as stream:
        for i, row in enumerate(stream):
            fields = row.split(b",")
            t = fields[0]
            if not i:
                header = row.decode("utf-8-sig").strip().split(",")
                removed = {header.index(key) for key in MASK[file.name]}
                assert len(removed) == len(MASK[file.name])
                keep = [j for j in range(len(header)) if j not in removed]
                assert keep[-1] == len(header) - 1
                assert not any(
                    "relative_accel" in header[j] or "ground_" in header[j]
                    for j in keep
                )
            else:
                assert float(t) > previous
                previous = float(t)
            assert len(fields) == len(header)
            yield b",".join(fields[j] for j in keep)
        assert i == gate["accepted_states"] and previous == gate["achieved_time_s"]


def stage(path, meta, files, pack):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""
    resources(sum(f.stat().st_size for _, f in files) + 128 * 2**20)
    with zipfile.ZipFile(
        path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=4
    ) as z:
        entries = []
        for name, file in files:
            resources()
            if file.name not in MASK and file.name not in DERIVED:
                entries.append(pack.write_asset(z, name, file))
                continue
            raw = (
                projected(file, pack)
                if file.name in DERIVED
                else b"".join(stripped(file, meta["gate"]))
            )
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
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("Archive.json"))
        records = manifest.pop("files")
        assert manifest == meta and z.namelist() == [n for n, _ in files] + [
            "Archive.json"
        ]
        for r, (name, f) in zip(records, files, strict=True):
            resources()
            assert (name, pack.ra.digest(f), z.getinfo(name).file_size) == (
                r["file"],
                r["source_sha256"],
                r["bytes"],
            )
            with z.open(name) as src:
                assert (
                    hashlib.file_digest(src, "sha256").hexdigest() == r["sha256"]
                ), name
            if f.name in DERIVED:
                expected = hashlib.sha256(projected(f, pack)).hexdigest()
            elif f.name in MASK:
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


def main(layout):
    """[REF docs/source/docs/validation/20261231_REVIEW63/stage63.py.md]"""
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    process = ctypes.c_void_p(kernel.GetCurrentProcess())
    assert kernel.SetPriorityClass(process, 0x40)
    assert kernel.GetPriorityClass(process) == 0x40
    for key in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[key] = "1"
    resources()
    pack, release = helpers()
    resources()
    assert layout in PINS
    DEST = release.guarded(ARCHIVE / layout)
    DEST.mkdir(parents=True, exist_ok=True)
    with release.guarded(DEST / "Archive.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        meta, files, pins = sources(pack, release, layout)
        name = meta["name"] + ".zip"
        path = release.guarded(DEST / name)
        prepared = release.guarded(DEST / "Prepared.json")
        base = dict(
            url=pack.url(name),
            run=meta["run"],
            job=meta["job"],
            model_sha256=meta["model_sha256"],
            finished_sha256=meta["finished_sha256"],
            scope=meta["scope"],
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
    import argparse

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("layout", choices=tuple(PINS))
    main(parser.parse_args().layout)
