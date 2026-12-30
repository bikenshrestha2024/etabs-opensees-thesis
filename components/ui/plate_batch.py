"""Process boundary for local, single-worker M5 plate checks. Never controls the P36 queue."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

# Exact identities of the three already assembled and independently checked M5 cases.
MODELS = {
    "L5R40": ("Lower5", "isolatedL5.py",
              "9b168a126fc7ddcb2491528c816330c7afd3e32a4e129ad22dd8537b4fc143ae",
              "9788f12184adb0d4298af31f715a09d5b0b11c97c125f3829a8aa6e13324f0e0"),
    "U55R39": ("", "isolated40.py",
               "8245685ab5d77ea569798f1d0671acc6e5427af08b1dc6cdf2cb6119538fc698",
               "2a24d5b117354123f8d038985707fa1203cb02c47f9fbe6b9a6aa8223af6232e"),
    "C36R40": ("Control", "isolatedC36.py",
               "39060608a03abc6162a2538cc62704012b9891fb301a8b10b5e1800c0da18135",
               "8b57346c029273cb557f423d8cb069534dc97f662b7fbb21e52d02cb6576c98e"),
}
KEYS = ("IS_INITIAL", "COMBINATIONS_ULS", "RAYLEIGH_ULS", "DRIFT_ULS", "MRSM_ULS")
LABELS = ("Initial P–Δ", "Combinations", "Rayleigh", "ESM drift", "MRSM")
CODE = Path(__file__).resolve().parents[2]
REPORT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_40")


def locate():
    """Locate local project output. Downloads can read the same study. [REF docs/source/components/ui/plate_batch.py.md]"""
    for parent in (CODE.parent, Path.home() / "Documents/ChatGPT/Opensees"):
        d = parent / "outputs/Study40"
        if (d / "Elastic/baselineReceipt.json").is_file():
            return d.resolve()
    return None


def read(p):
    """Read one JSON file. [REF docs/source/components/ui/plate_batch.py.md]"""
    return json.loads(p.read_bytes())


def digest(p):
    """SHA-256 of one file. [REF docs/source/components/ui/plate_batch.py.md]"""
    return hashlib.sha256(p.read_bytes()).hexdigest()


def paths(root, key):
    """Folder of the model, folder of its receipts and the script of one case. [REF docs/source/components/ui/plate_batch.py.md]"""
    sub, script, _, _ = MODELS[key]
    model = root / sub if sub else root.parent / "Study39/U55"
    return model, root / sub / "Elastic", root / sub / script


def metadata(root, key):
    """Baseline receipt of one case. Refuses a changed script or an unfinished baseline. [REF docs/source/components/ui/plate_batch.py.md]"""
    model, logs, script = paths(root, key)
    receipt = logs / "baselineReceipt.json"
    if digest(script) != MODELS[key][2] or digest(receipt) != MODELS[key][3]:
        raise ValueError(key + " script or baseline changed")
    a = read(receipt)
    if a["status"] != "FINISHED" or any(r["status"] != "DONE" for r in a["jobs"]):
        raise ValueError(key + " baseline incomplete")
    return a


# Verified, unloaded CQC inputs. Keep them separate from scaled MRSM results.
INPUT_FOLDER = Path("docs/validation/20261229_PLATE40")
IDENTITIES = {
    "L5R40": ("a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0",
              "9de742a2fb7829ad202bb0c993e1bf42951acfaa6a879f449c3992a6eb673497"),
    "C36R40": ("a7d57acecf3a4278ede51d0fbc09fd76ce78e4d144a23da462da14f2bead9918",
               "301795b5afd8f10c93a523346aa74b0816fe845da44e524d9e828ff7509e2729"),
    "U55R39": ("80165bc0a07cc0f4de0f85a740d4a1e6b9da0a1bfb23152896c235996cef07fe",
               "2b8f7e36b87756d56908a8b6d278d8f901593339f25f51adaf58f0a4c381b670"),
}


def coupling_rows(root, key):
    """Return only the matching raw shear values for the 100 known opening locations. [REF docs/source/components/ui/plate_batch.py.md]"""
    mid, cid = IDENTITIES[key]
    if root:
        a = metadata(root, key)
        if (a["model_sha256"], a["config_sha256"]) != (mid, cid):
            raise ValueError(key + " coupling identity changed")
        case = paths(root, key)[0] / "Cases/M5"
        f = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / (
            f"ULS_TBI_{mid[:12]}_{cid[:12]}.json")
    else:
        f = CODE / INPUT_FOLDER / (key + ".json")
    if not f.is_file():
        return []
    if not root:
        info = read(CODE / INPUT_FOLDER / (key + "-receipt.json"))
        if info["receipt_sha256"] != digest(f):
            raise ValueError(key + " unmatched archived receipt")
    data = read(f)
    if ((data["model_data_sha256"], data["model_config_sha256"]) != (mid, cid)
            or data["nmodes"] != 96 or data["modal_static_solves"] != 96
            or len(data["periods_s"]) != 96 or data["basis"] != "TBI"
            or data["support_case"] != "PHYSICAL_32" or not data["gravity_patterns_removed"]
            or data["modal_mass_gate"] != "PASS_90_PERCENT"
            or data["spectrum_config"]["limit_state"] != "ULS"
            or not all(.9 <= data["effective_modal_mass_ratio"][k] <= 1.000001 for k in "XY")):
        raise ValueError(key + " incomplete or mismatched CQC input")
    expected = read(CODE / "engineering/model_candidates/lintel_wall_objects.json")["objects"]
    rows = data["lintels"]
    if len(rows) != 100 or {(v["object"], v["bay"], v["story"]) for v in rows} != {
            (v["id"], v["bay"], v["story"]) for v in expected}:
        raise ValueError(key + " coupling beam locations changed")
    for row in rows:
        x, y = row["v_X_kN"], row["v_Y_kN"]
        if (not (0 <= x < float("inf") and 0 <= y < float("inf"))
                or not (row["vu_kN"] == max(x, y) > 0)
                or row["governing_axis"] not in ("X", "Y")
                or row["v_" + row["governing_axis"] + "_kN"] != row["vu_kN"]):
            raise ValueError(key + " invalid axis shear")
    return sorted(rows, key=lambda r: -r["vu_kN"])


def snapshot(root, key):
    """Read native evidence only. Never relaunch from a stale display. [REF docs/source/components/ui/plate_batch.py.md]"""
    if not root:
        records = coupling_rows(root, key)
        peak = f"{records[0]['vu_kN']:,.1f} kN" if records else "Archive"
        return peak, "Offline", {}
    model, logs, _ = paths(root, key)
    a = metadata(root, key)
    mid, cid = a["model_sha256"], a["config_sha256"]
    case = model / "Cases/M5"
    file = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / (
        f"ULS_TBI_{mid[:12]}_{cid[:12]}.json")
    header = "Pending"
    if file.exists():
        data = read(file)
        if len(data["lintels"]) != 100 or data["nmodes"] != 96:
            raise ValueError("Incomplete TBI data")
        header = f"{max(float(v['vu_kN']) for v in data['lintels']):,.1f} kN"
    elif (model / "Build/Elastic.lock").exists():
        header = "In progress"
    final = logs / "spectrumReceipt.json"
    stats = sorted(case.glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json"))
    if final.exists():
        current = read(final)
    elif len(stats) == 2:
        current = read(stats[-1])
    elif len(stats) == 1:
        return header, "Check log" if (logs / "spectrum.log").exists() else "Waiting", {}
    else:
        raise ValueError(key + " unexpected run inventory")
    if current["model_sha256"] != mid or current["config_sha256"] != cid:
        raise ValueError(key + " mismatched solver identity")
    jobs = {j["key"]: j for j in current["jobs"]}
    if len(current["jobs"]) != len(KEYS) or set(jobs) != set(KEYS):
        raise ValueError(key + " stage mismatch")
    active = next((k for k in KEYS if jobs[k]["status"] == "RUNNING"), None)
    if active:
        return header, LABELS[KEYS.index(active)], jobs
    if final.exists() and current["status"] == "FINISHED" and all(r["status"] == "DONE" for r in jobs.values()):
        return header, "Complete", jobs
    return header, "Review" if current["status"] != "RUNNING" else "Starting", jobs


def env_python():
    """The Python of the project environment. [REF docs/source/components/ui/plate_batch.py.md]"""
    exe = Path(sys.executable).with_name("python.exe")
    if exe.parent.name.lower() != "etabs_env312":
        exe = Path("D:/condaenvs/etabs_env312/python.exe")
    if not exe.is_file():
        raise FileNotFoundError("Open with the etabs_env312 Conda environment.")
    return str(exe)


PROBES = {
    "L5R40": ("223b4dc3e1a147a5b8c64bdbc7f8caaa767cef83b5a469c55ff4e6bdc0b41c4e",
              "f8e62ca038165b0b392b01f111d480f79fc2b2bed016b2a74c1682c4b233c9b9"),
    "U55R39": ("7020418a6673af6dd4273b41c8bb77d94bb401e32291c944503af5f5ec4b7262",
               "d44354475e2fad799b18880064a19b21b6ea299da43c1a0025318e5201134503"),
    "C36R40": ("32a1a7944c3ccf6c6184de256e317570f65318b827661f276b8d690034b52031",
               "00858691e35d289fc681284773d86c95ff78b6cb48e3b270f2bcfd65173abdea"),
}


def headers(root):
    """Serial isolated CQC inputs. Require an active Studio batch reservation. [REF docs/source/components/ui/plate_batch.py.md]"""
    if not __debug__ or root is None or os.name != "nt":
        raise RuntimeError("Requires the Windows study and enabled assertions")
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    directory = root / "Studio"
    master = directory / "Batch.lock"
    owner = master.read_bytes()
    reservation = directory / "Headers.lock"
    with reservation.open("x", encoding="ascii") as fp:
        fp.write(str(os.getpid()))
    try:
        for key in MODELS:
            _, _, script = paths(root, key)
            probe = script.parent / "Header/proxy96.py"
            if (digest(probe), digest(probe.with_name("header.py"))) != PROBES[key]:
                raise ValueError(key + " coupling scripts changed")
            for attempt in range(30):
                if (directory / "Pause").exists():
                    return
                if master.read_bytes() != owner or not psutil.pid_exists(int(owner)):
                    raise ValueError("No active Studio batch")
                if any((paths(root, k)[0] / "Build/Elastic.lock").exists() for k in MODELS):
                    raise ValueError("Another isolated analysis is active")
                header, stage, _ = snapshot(root, key)
                if header.endswith(" kN"):
                    break
                if stage != "Waiting" or header != "Pending" or list(probe.parent.glob("Verified_*.json")):
                    raise ValueError(key + " inspect the saved coupling evidence")
                print(time.ctime(), key, "checking RAM and the 96-mode input", flush=True)
                run = subprocess.run([env_python(), "-B", "-u", str(probe), "--run-m5-tbi96"],
                                     cwd=root.parent.parent / "kobe-y-drift-nltha-speed",
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     creationflags=subprocess.CREATE_NO_WINDOW | subprocess.IDLE_PRIORITY_CLASS)
                print(run.stdout.decode("utf8", "replace"), flush=True)
                if run.returncode == 2 and b"Insufficient RAM, commit or disk headroom" in run.stdout:
                    time.sleep(60)
                    continue
                if run.returncode or not snapshot(root, key)[0].endswith(" kN"):
                    raise ValueError(key + " coupling input failed. Inspect Headers.log.")
                break
            else:
                raise ValueError(key + " deferred for memory or disk headroom")
    finally:
        reservation.unlink()


def run_batch(root, *, wait_limit=7200):
    """Run isolated elastic requests sequentially after the dedicated header probes. [REF docs/source/components/ui/plate_batch.py.md]"""
    if not __debug__ or root is None or os.name != "nt":
        raise RuntimeError("Requires the Windows study and enabled assertions")
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    directory = root / "Studio"
    directory.mkdir(exist_ok=True)
    reservation = directory / "Batch.lock"
    state = directory / "Status.json"

    def update(message):
        tmp = state.with_suffix(".new")
        tmp.write_text(json.dumps(dict(message=message, pid=os.getpid(), time=time.time())), "utf8")
        os.replace(tmp, state)

    with reservation.open("x", encoding="ascii") as fp:
        fp.write(str(os.getpid()))
    try:
        pending = []
        for key in MODELS:
            metadata(root, key)
            _, stage, _ = snapshot(root, key)
            if stage == "Complete":
                continue
            if stage != "Waiting":
                raise ValueError(key + " has an existing attempt. Inspect it first.")
            pending.append(key)
        if not pending:
            update("All three elastic comparisons are complete")
            return
        until = time.monotonic() + wait_limit
        while True:
            if (directory / "Pause").exists():
                update("New isolated stages paused")
                return
            if not all((root.parent / d / "Cases/Nonlinear_Queue/PAUSE_STARTS").is_file()
                       for d in ("Depth650_4000", "Study33/TrialF")):
                raise ValueError("Old dispatch guards changed")
            if not any((paths(root, k)[0] / "Build/Elastic.lock").exists() for k in MODELS) and all(
                    snapshot(root, k)[0].endswith(" kN") for k in MODELS):
                break
            if time.monotonic() > until:
                raise ValueError("Check dedicated header receipts before continuing")
            update("Waiting for the three 96-mode coupling checks")
            if not (directory / "Headers.lock").exists() and not any(
                    (paths(root, k)[0] / "Build/Elastic.lock").exists() for k in MODELS):
                with (directory / "Headers.log").open("ab") as log:
                    result = subprocess.run([env_python(), "-B", "-u", "-m", "components.ui.plate_batch", "--headers"],
                                            cwd=CODE, stdout=log, stderr=subprocess.STDOUT,
                                            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.IDLE_PRIORITY_CLASS)
                if result.returncode:
                    raise ValueError("Inspect Headers.log before continuing")
            else:
                time.sleep(15)
        for key in pending:
            if (directory / "Pause").exists():
                update("Paused before " + key)
                return
            model, logs, script = paths(root, key)
            metadata(root, key)
            if snapshot(root, key)[1] != "Waiting":
                raise ValueError("Existing job for " + key)
            update(key + "  ·  Checking resources, then five ULS stages")
            with (directory / (key + ".log")).open("ab") as log:
                result = subprocess.run([env_python(), "-B", "-u", str(script), "spectrum"],
                                        cwd=root.parent.parent / "kobe-y-drift-nltha-speed", stdout=log, stderr=subprocess.STDOUT,
                                        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.IDLE_PRIORITY_CLASS)
            if result.returncode == 2 and not (logs / "spectrum.log").exists():
                update(key + " deferred. Check free RAM, commit and disk before retry.")
                return
            if result.returncode or snapshot(root, key)[1] != "Complete":
                raise ValueError(key + " incomplete. Review the stage log.")
        update("All three elastic comparisons are complete")
    except Exception as exc:
        update("Stopped  ·  " + str(exc))
        raise
    finally:
        reservation.unlink()


def start(root):
    """A detached local process owns the batch. The GUI owns no analysis workers. [REF docs/source/components/ui/plate_batch.py.md]"""
    if not root or (root / "Studio/Batch.lock").exists():
        raise ValueError("The local study is unavailable or already reserved.")
    for key in MODELS:
        metadata(root, key)
    directory = root / "Studio"
    directory.mkdir(exist_ok=True)
    if (directory / "Pause").exists():
        (directory / "Pause").unlink()
    with (directory / "Batch.log").open("ab") as log:
        return subprocess.Popen([env_python(), "-B", "-m", "components.ui.plate_batch", "--isolated"],
                                cwd=CODE, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.IDLE_PRIORITY_CLASS)


if __name__ == "__main__":
    if sys.argv[1:] == ["--isolated"]:
        run_batch(locate())
    elif sys.argv[1:] == ["--headers"]:
        headers(locate())
