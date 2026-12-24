"""Guarded headless NLTHA workflow for single runs and parallel batches.

[REF docs/00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md] RunConfig keys;
[REF components/model/load_case_purpose.py require_nbc_seismic_basis] mass gate;
[REF components/model/assembly.py prepare_complete_export, build_complete_model] rebuild and
config-hash gate; [REF NBC105-2025 9.3.2.4, printed p. 47] time step.

Why this exists. A first container run of the exploratory runner showed four avoidable
failures: (1) the runner module imports tkinter, so a machine without it stops before the
model is read; (2) an export assembled before the 2026-11-21 gravity decision (the superseded standard-gravity value;
this value is retired) is refused by the mass gate, but only after the process has started;
(3) an export whose config file changed after assembly is refused by the config-hash gate,
which is only reached after the mass gate; (4) nothing told the user that one full record
costs many hours before the job was launched. This tool checks (2) and (3) up front, wraps
the project's own rebuild for the fix, prints a cost plan for (4), and writes a manifest.

It never edits an export in place, never relaxes a gate, and never promotes a gate. A run
that reaches the end of the requested time is reported with the runner's own completion
status (for example TRUNCATED_DIAGNOSTIC), not as an accepted result.

Usage:
  python tools/run_nltha_headless.py preflight EXPORT_FOLDER
  python tools/run_nltha_headless.py rebuild SOURCE_FOLDER NEW_FOLDER
  python tools/run_nltha_headless.py plan RunConfig.json [--seconds-per-step S] [--gravity-seconds G]
  python tools/run_nltha_headless.py run  RunConfig.json [--output-root EXPORT_FOLDER]
      [--seconds-per-step S] [--max-hours H] [--allow-long]
  python tools/run_nltha_headless.py batch CONFIG [CONFIG ...] --output-root EXPORT_FOLDER
      [--workers N] [--seconds-per-step S] [--max-hours H] [--allow-long]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
import types
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATA_NAME = "OpenSees_Complete_Model_Data_V118.json"
CONFIG_NAME = "OpenSees_Complete_Model_Config_V118.json"
MANIFEST_NAME = "Run_Manifest.json"
BATCH_MANIFEST_NAME = "Batch_Manifest.json"
HEADLESS_CASE = "HEADLESS_NLTHA"
BATCH_CASE = "HEADLESS_NLTHA_BATCH"
EVIDENCE_PATH = ROOT / "docs" / "validation" / "20261202_NLTHA_CONTAINER_RUN_EVIDENCE.json"
POLICY_KEYS = ("etabs_beam_weight_policy", "joint_volume_weight_policy", "wall_base_restraint_policy",
               "etabs_clear_beam_weight_confirmed", "joint_volume_geometry_verified",
               "etabs_wall_auto_mesh_restraints_confirmed")
DEFAULT_MAX_HOURS = 6.0


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def install_tk_stub_if_missing() -> bool:
    """Let the headless runner import on a machine without tkinter. Returns True if a stub was installed.

    The runner module imports tkinter at module level for its GUI classes; a headless run never
    opens a window. Nothing is stubbed when tkinter exists. The manifest records the stub.
    """
    try:
        import tkinter  # noqa: F401
        return False
    except ModuleNotFoundError:
        pass

    class _Dummy:
        def __init__(self, *args, **kwargs):
            pass

        def __getattr__(self, name):
            return _Dummy()

        def __call__(self, *args, **kwargs):
            return _Dummy()

    def make(name):
        module = types.ModuleType(name)
        module.__getattr__ = lambda attr: attr if attr.isupper() else type(attr, (_Dummy,), {})
        return module

    names = ("tkinter", "tkinter.ttk", "tkinter.filedialog", "tkinter.messagebox",
             "tkinter.scrolledtext", "tkinter.simpledialog", "tkinter.font")
    for name in names:
        sys.modules[name] = make(name)
    for sub in ("ttk", "filedialog", "messagebox"):
        setattr(sys.modules["tkinter"], sub, sys.modules["tkinter." + sub])
    return True


def preflight_export(folder) -> dict:
    """Run the two source gates the runner would hit, without starting a solve.

    Returns {'ok', 'seismic_basis', 'config_hash', 'remedy'}. 'seismic_basis' is PASS or the gate's
    message; 'config_hash' is PASS or a message. Both are checked independently.
    """
    return _preflight_snapshot(folder)[0]


def _preflight_snapshot(folder):
    """Return the public preflight result and hash the exact data checked."""
    from components.model.load_case_purpose import require_nbc_seismic_basis
    folder = Path(folder)
    data_bytes = (folder / DATA_NAME).read_bytes()
    data = json.loads(data_bytes.decode("utf-8"))
    cfg_bytes = (folder / CONFIG_NAME).read_bytes()
    cfg = json.loads(cfg_bytes.decode("utf-8"))
    try:
        require_nbc_seismic_basis(data, cfg)
        seismic = "PASS"
    except ValueError as exc:
        seismic = str(exc)
    if data.get("config_sha256") == hashlib.sha256(cfg_bytes).hexdigest():
        config_hash = "PASS"
    else:
        config_hash = "Model config changed after assembly (stored hash differs from the config file)"
    ok = seismic == "PASS" and config_hash == "PASS"
    remedy = None if ok else (
        "Rebuild from the saved export with the project's own assembler: "
        "python tools/run_nltha_headless.py rebuild SOURCE_FOLDER NEW_FOLDER")
    check = {"ok": ok, "seismic_basis": seismic, "config_hash": config_hash, "remedy": remedy}
    return check, hashlib.sha256(data_bytes).hexdigest()


def rebuild(source, dest) -> dict:
    """Copy a saved export to a new folder and run ``prepare_complete_export`` there.

    The source folder is never modified. Policies that the current assembler fills in as defaults
    are reported with their confirmation flags; they are not user confirmations.
    """
    from components.model.assembly import prepare_complete_export
    source, dest = Path(source).resolve(), Path(dest).resolve()
    if source == dest or source in dest.parents or dest in source.parents:
        raise ValueError("Destination must be a separate folder outside the source folder")
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Destination folder must be empty or absent: " + str(dest))
    before = _sha256(source / DATA_NAME)
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("OpenSees_Analysis_Results", "__pycache__"))
    prepare_complete_export(dest)
    check = preflight_export(dest)
    cfg = json.loads((dest / CONFIG_NAME).read_text(encoding="utf-8"))
    data = json.loads((dest / DATA_NAME).read_text(encoding="utf-8"))
    return {
        "source_data_sha256": before,
        "source_unchanged": _sha256(source / DATA_NAME) == before,
        "rebuilt_data_sha256": _sha256(dest / DATA_NAME),
        "preflight": check,
        "support_count_mapped_ids": len(data.get("supports", {})),
        "policies_in_rebuilt_config": {k: cfg.get(k) for k in POLICY_KEYS},
        "note": "Policies shown are assembler defaults unless a confirmation flag is true; "
                "confirm them before reporting results. This is a rebuild from the saved export, "
                "not from the ETABS model itself.",
    }


def record_end_s(path) -> float:
    """Last time value of a PEER-style two-column export (time, acceleration)."""
    last = None
    with Path(path).open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.split()
            if len(parts) >= 2:
                try:
                    last = (float(parts[0]), float(parts[1]))
                except ValueError:
                    continue
    if last is None:
        raise ValueError("No numeric time/acceleration rows in " + str(path))
    return last[0]


def recorded_seconds_per_step():
    """Container-measured seconds per step from the committed evidence file, or None."""
    try:
        return float(json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))["measured"]["seconds_per_transient_step"])
    except (OSError, KeyError, ValueError, TypeError):
        return None


def plan(config: dict, *, seconds_per_step=None, gravity_seconds=None) -> dict:
    dt = float(config["dt_s"])
    if not (math.isfinite(dt) and dt > 0):
        raise ValueError("dt_s must be positive")
    record_end = min(record_end_s(config["x_path"]), record_end_s(config["y_path"]))
    requested = float(config.get("duration_s") or 0.0)
    end = record_end if requested <= 0 else min(requested, record_end)
    orientations = list(config.get("orientations", ["XY", "YX"]))
    steps_each = int(round(end / dt))
    total = steps_each * len(orientations)
    out = {"dt_s": dt, "record_end_s": record_end, "run_end_s": end, "full_record": requested <= 0 or requested >= record_end,
           "orientations": orientations, "steps_per_orientation": steps_each, "total_steps": total,
           "estimate_hours": None, "estimate_basis": "no seconds-per-step available; run a short trial first"}
    if seconds_per_step is not None:
        sps = float(seconds_per_step)
        if not (math.isfinite(sps) and sps > 0):
            raise ValueError("seconds_per_step must be positive")
        grav = float(gravity_seconds or 0.0) * len(orientations)
        out["estimate_hours"] = (total * sps + grav) / 3600.0
        out["estimate_basis"] = (f"{total} steps x {sps:g} s/step plus gravity {grav:g} s; dt-dependent and "
                                 "machine-dependent, not a guarantee")
    return out


def check_budget(plan_info: dict, *, max_hours: float, allow_long: bool) -> None:
    hours = plan_info["estimate_hours"]
    if hours is not None and hours > max_hours and not allow_long:
        raise SystemExit(f"Estimated {hours:.1f} h exceeds --max-hours {max_hours:g}. "
                         "Run on a machine that can hold the job, or pass --allow-long to start it anyway.")


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def _openseespy_version() -> str:
    try:
        import importlib.metadata as md
        return md.version("openseespy")
    except Exception:
        return "not importable"


def run(config_path, *, seconds_per_step=None, max_hours=DEFAULT_MAX_HOURS,
        allow_long=False, output_root=None, _batch_run_path=None) -> dict:
    """Run preflight and publish headless output under the selected owner.

    [REF docs/source/tools/run_nltha_headless.py.md]
    An explicit output root selects a fresh managed diagnostics case. Other
    callers keep the standalone output directory specified in their config.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

    config_path = Path(config_path)
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes.decode("utf-8"))
    check, model_hash = _preflight_snapshot(config["model_folder"])
    if not check["ok"]:
        raise SystemExit("Preflight failed: " + json.dumps(check, indent=2))
    if config.get("expected_model_sha256") and config["expected_model_sha256"] != model_hash:
        raise SystemExit("Preflight failed: selected model does not match expected_model_sha256")
    config["expected_model_sha256"] = model_hash
    info = plan(config, seconds_per_step=seconds_per_step if seconds_per_step is not None else recorded_seconds_per_step())
    check_budget(info, max_hours=max_hours, allow_long=allow_long)
    stubbed = install_tk_stub_if_missing()
    from components.nonlinear_time_history import building_exploratory as be
    managed_run = None
    if output_root is not None:
        owner = require_unlinked_export_path(output_root)
        if not owner.is_dir():
            raise NotADirectoryError(f"Select an existing export root: {owner}")
        if _batch_run_path is not None:
            from components.inputs.output_layout import canonical_stage_folder, export_root_for

            _batch_run_path = require_unlinked_export_path(_batch_run_path)
            batch_root = (export_root_for(owner) / canonical_stage_folder("SOFTWARE_DIAGNOSTICS")
                          / "RUNS" / "AS_CONFIGURED" / BATCH_CASE)
            logs = _batch_run_path.parent
            if (logs.name != "01_LOGS" or logs.parent.parent != batch_root or not logs.is_dir()
                    or _batch_run_path.suffixes != [".run", ".json"]
                    or not _batch_run_path.name.removesuffix(".run.json").isdigit()
                    or _batch_run_path.exists()):
                raise ValueError("Use a fresh worker handoff in the managed batch logs folder")
        managed_run = create_case_run(owner, "SOFTWARE_DIAGNOSTICS", HEADLESS_CASE,
                                      state=config.get("limit_state", "ULS"), model_sha256=model_hash)
        out_dir = managed_run / "02_RESULTS"
        config["output_dir"] = str(out_dir)
        if _batch_run_path is not None:
            try:
                atomic_json(_batch_run_path, {"managed_run": str(managed_run)})
            except (OSError, ValueError) as exc:
                record_case_status(managed_run, "FAILED", message=f"Worker handoff failed: {exc}")
                raise
        record_case_status(managed_run, "RUNNING")
        print(f"Managed headless NLTHA run: {managed_run}", file=sys.stderr, flush=True)
    else:
        if config["output_dir"] == "EDIT_ME_OUTPUT_FOLDER":
            raise ValueError("Set output_dir in your copied config or supply --output-root")
        out_dir = require_unlinked_export_path(config["output_dir"])
        _, out_dir = be.validate_output_separation(config["model_folder"], out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if any(out_dir.iterdir()):
            raise FileExistsError(f"Use a fresh output directory for the headless NLTHA run: {out_dir}")
        marker = require_unlinked_export_path(out_dir / ".headless-nltha-run")
        with marker.open("x", encoding="utf-8") as stream:
            stream.write("Reserved headless NLTHA run\n")
    started = time.time()
    status, error = "COMPLETED_CALL", None
    case_status = "INCOMPLETE"
    result = None
    try:
        result = be.run(config)
    except BaseException as exc:  # recorded, then re-raised after the manifest is written
        status, error = "RAISED", f"{type(exc).__name__}: {exc}"[:800]
        case_status = "INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "FAILED"
    cases = (result or {}).get("cases", []) if isinstance(result, dict) else []
    completion = [case.get("completion_gate", {}).get("status") for case in cases if isinstance(case, dict)]
    manifest = {
        "statement": "Exploratory run record. Not an accepted result; no gate promoted.",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": _git_commit(), "python": sys.version.split()[0], "openseespy": _openseespy_version(),
        "tkinter_stub_installed": stubbed,
        "config_path": str(config_path), "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
        "model_folder": config["model_folder"], "model_data_sha256": model_hash,
        "preflight": check, "plan": info, "wall_seconds": round(time.time() - started, 1),
        "call_status": status, "error": error,
        "completion_status_per_case": completion,
    }
    if managed_run is not None:
        manifest["managed_run"] = str(managed_run)
        orientations = [case.get("orientation") for case in cases if isinstance(case, dict)]
        if completion and orientations == info["orientations"]:
            if set(completion) == {"TRUNCATED_DIAGNOSTIC"}:
                case_status = "EXPLORATORY_TRUNCATED_TRIAL_ONLY"
            elif set(completion) == {"FULL_DURATION_NUMERIC_SCREEN"}:
                case_status = "COMPLETED_SOLVER_ONLY"
    target = out_dir / MANIFEST_NAME
    try:
        atomic_json(target, manifest)
    except (OSError, ValueError) as exc:
        if managed_run is not None:
            record_case_status(managed_run, "INCOMPLETE", message=f"Run receipt publication failed: {exc}")
        raise
    if managed_run is not None:
        record_case_status(managed_run, case_status, message=error)
    if status == "RAISED":
        raise SystemExit(f"Run raised; see {target}. {error}")
    return manifest


def _record_batch_exit(job, handoff, runs_root, exit_code, *, interrupted=False):
    from components.inputs.output_contract import inspect_case_manifest, record_case_status

    job["exit_code"] = exit_code
    job["status"] = "INTERRUPTED" if interrupted else "FAILED" if exit_code else "INCOMPLETE"
    if exit_code:
        job["error"] = f"Worker exited with code {exit_code}. See the job log."
    if not handoff.is_file():
        return
    try:
        run_dir = Path(json.loads(handoff.read_bytes())["managed_run"])
        if run_dir.parent.name != HEADLESS_CASE or run_dir.parents[2] != runs_root:
            raise ValueError(f"Unexpected managed run directory: {run_dir}")
        inspected = inspect_case_manifest(run_dir, expected_stage="SOFTWARE_DIAGNOSTICS")
        if not inspected["valid"]:
            raise ValueError(", ".join(inspected["issues"]))
        job["managed_run"] = str(run_dir)
        solver_status = inspected["solver_status"]
        if solver_status in {"CREATED", "RUNNING"}:
            solver_status = job["status"]
            record_case_status(run_dir, solver_status, message=job["error"])
        job["solver_status"] = solver_status
        receipt = run_dir / "02_RESULTS" / MANIFEST_NAME
        if receipt.is_file():
            job["run_receipt"] = str(receipt)
            if exit_code == 0 and not interrupted and solver_status in {
                "COMPLETED_SOLVER_ONLY", "EXPLORATORY_TRUNCATED_TRIAL_ONLY",
            }:
                job["status"] = "PUBLISHED"
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        job["error"] = f"Could not reconcile managed run status: {exc}"


def batch(config_paths, *, output_root, workers=1, seconds_per_step=None,
          max_hours=DEFAULT_MAX_HOURS, allow_long=False) -> dict:
    """Schedule each config in a fresh process and write an ordered batch receipt.

    [REF docs/source/tools/run_nltha_headless.py.md]
    Each child uses the ordinary run command and owns its OpenSees domain.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, create_case_run, record_case_status

    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    configs = [str(Path(path).expanduser().absolute()) for path in config_paths]
    if not configs:
        raise ValueError("Provide at least one run config")
    owner = require_unlinked_export_path(output_root)
    if not owner.is_dir():
        raise NotADirectoryError(f"Select an existing export root: {owner}")
    started = time.monotonic()
    batch_dir = create_case_run(owner, "SOFTWARE_DIAGNOSTICS", BATCH_CASE)
    runs_root = batch_dir.parents[2]
    receipt = batch_dir / "02_RESULTS" / BATCH_MANIFEST_NAME
    print(f"Managed headless NLTHA batch: {receipt}", file=sys.stderr, flush=True)
    jobs = [
        {"config_path": path, "log_path": str(batch_dir / "01_LOGS" / f"{index:04d}.log"),
         "status": "QUEUED", "pid": None, "exit_code": None, "managed_run": None,
         "run_receipt": None, "solver_status": None, "error": None}
        for index, path in enumerate(configs, start=1)
    ]
    result = {"batch_receipt": str(receipt), "workers": workers, "status": "RUNNING", "wall_seconds": None,
              "jobs": jobs, "max_hours": max_hours, "allow_long": allow_long,
              "seconds_per_step": seconds_per_step}
    options = ["--output-root", str(owner), "--max-hours", str(max_hours)]
    if seconds_per_step is not None:
        options.extend(["--seconds-per-step", str(seconds_per_step)])
    if allow_long:
        options.append("--allow-long")
    queue = deque(jobs)
    active = {}
    interrupted = False
    atomic_json(receipt, result)
    record_case_status(batch_dir, "RUNNING")
    try:
        while queue or active:
            while queue and len(active) < workers:
                job = queue.popleft()
                log = Path(job["log_path"])
                handoff = log.with_suffix(".run.json")
                command = [sys.executable, "-u", str(Path(__file__).resolve()), "run", job["config_path"],
                           *options, "--_batch-run-path", str(handoff)]
                try:
                    with log.open("xb") as stream:
                        process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                                   stdout=stream, stderr=subprocess.STDOUT)
                        active[process] = job, handoff
                    job.update(status="RUNNING", pid=process.pid)
                except OSError as exc:
                    job.update(status="FAILED", error=f"Could not start worker: {exc}")
                atomic_json(receipt, result)
            for process, (job, handoff) in list(active.items()):
                exit_code = process.poll()
                if exit_code is not None:
                    _record_batch_exit(job, handoff, runs_root, exit_code)
                    del active[process]
                    atomic_json(receipt, result)
            if active and (not queue or len(active) >= workers):
                time.sleep(0.2)
    except KeyboardInterrupt:
        interrupted = True
    finally:
        for process in active:
            process.terminate()
        for process, (job, handoff) in active.items():
            try:
                exit_code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                exit_code = process.wait()
            _record_batch_exit(job, handoff, runs_root, exit_code, interrupted=True)
        for job in jobs:
            if job["status"] == "QUEUED":
                job["status"] = "NOT_STARTED"
        result["wall_seconds"] = round(time.monotonic() - started, 1)
        status = "INCOMPLETE"
        if interrupted:
            result["status"] = status = "INTERRUPTED"
        elif all(job["status"] == "PUBLISHED" for job in jobs):
            result["status"] = "COMPLETED"
            status = "COMPLETED_SOLVER_ONLY"
            if any(job["solver_status"] == "EXPLORATORY_TRUNCATED_TRIAL_ONLY" for job in jobs):
                status = "EXPLORATORY_TRUNCATED_TRIAL_ONLY"
        else:
            result["status"] = "INCOMPLETE"
        record_case_status(batch_dir, status)
        atomic_json(receipt, result)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preflight")
    p.add_argument("folder")
    p = sub.add_parser("rebuild")
    p.add_argument("source")
    p.add_argument("dest")
    for name in ("plan", "run", "batch"):
        p = sub.add_parser(name)
        if name == "batch":
            p.add_argument("configs", nargs="+", help="Independent run configurations")
            p.add_argument("--workers", type=int, default=1, help="Maximum simultaneous solver processes")
        else:
            p.add_argument("config")
        p.add_argument("--seconds-per-step", type=float, default=None)
        if name == "plan":
            p.add_argument("--gravity-seconds", type=float, default=None)
        else:
            p.add_argument("--max-hours", type=float, default=DEFAULT_MAX_HOURS)
            p.add_argument("--allow-long", action="store_true")
            p.add_argument("--output-root", type=Path, required=name == "batch",
                           help="Publish fresh managed cases under this export root")
            if name == "run":
                p.add_argument("--_batch-run-path", type=Path, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.cmd == "preflight":
        result = preflight_export(args.folder)
        print(json.dumps(result, indent=2))
        return 0 if result["ok"] else 2
    if args.cmd == "rebuild":
        print(json.dumps(rebuild(args.source, args.dest), indent=2, sort_keys=True))
        return 0
    if args.cmd == "plan":
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        sps = args.seconds_per_step if args.seconds_per_step is not None else recorded_seconds_per_step()
        print(json.dumps(plan(config, seconds_per_step=sps, gravity_seconds=args.gravity_seconds), indent=2))
        return 0
    options = dict(seconds_per_step=args.seconds_per_step, max_hours=args.max_hours,
                   allow_long=args.allow_long, output_root=args.output_root)
    if args.cmd == "batch":
        if args.workers < 1:
            ap.error("--workers must be a positive integer")
        result = batch(args.configs, workers=args.workers, **options)
        print(json.dumps(result, indent=2, sort_keys=True))
        return {"COMPLETED": 0, "INCOMPLETE": 1, "INTERRUPTED": 130}[result["status"]]
    print(json.dumps(run(args.config, _batch_run_path=args._batch_run_path, **options), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
