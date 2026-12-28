"""Bounded independent NLTHA process scheduler; no shared OpenSees domain.

Run from repository root: python -m components.nonlinear_time_history.batch_execution
--plan PLAN.json --output NEW_DIRECTORY --workers 2
[REF none: process scheduling and input-hash binding; no literature basis]
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.source_model_handoff import (
    REQUIRED_SOURCE_FILES, OPTIONAL_SOURCE_FILES, required_source_files, source_sha256,
)

DEFAULT_MEMORY_PER_WORKER_GIB = 6.0
_GIB = 2**30
_DESKTOP_RESERVE_BYTES = 2 * _GIB
_NATIVE_THREAD_ENV = {
    "MKL_THREADING_LAYER": "SEQUENTIAL",
    "MKL_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
}


def _native_worker_environment():
    return os.environ | _NATIVE_THREAD_ENV


def _cpu_sets():
    """(logical processor, efficiency class) of processor group 0, or an empty list off Windows."""
    if sys.platform != "win32":
        return []
    query = ctypes.WinDLL("kernel32").GetSystemCpuSetInformation
    query.argtypes = (ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p, ctypes.c_ulong)
    needed = ctypes.c_ulong()
    query(None, 0, ctypes.byref(needed), None, 0)
    data = ctypes.create_string_buffer(needed.value)
    if not needed.value or not query(data, needed.value, ctypes.byref(needed), None, 0):
        return []
    rows, at = [], 0
    while at + 19 <= needed.value:
        size = int.from_bytes(data.raw[at:at + 4], "little")
        if size < 19:
            break
        if not int.from_bytes(data.raw[at + 12:at + 14], "little"):
            rows.append((data.raw[at + 14], data.raw[at + 18]))
        at += size
    return rows


def fast_cores(rows=None):
    """Logical processors of the fastest core type. Empty when all cores are alike or unknown.

    [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]
    """
    try:
        rows = _cpu_sets() if rows is None else rows
    except (OSError, AttributeError):
        return []
    classes = {kind for _, kind in rows}
    return sorted(core for core, kind in rows if kind == max(classes)) if len(classes) > 1 else []


class _PowerThrottling(ctypes.Structure):
    _fields_ = [("version", ctypes.c_ulong), ("control", ctypes.c_ulong), ("state", ctypes.c_ulong)]


def _throttling(pid, state=None):
    """Read, or with ``state`` set, the Windows speed throttling of one process. None when it cannot be done."""
    if sys.platform != "win32" or not pid:
        return None
    system = ctypes.WinDLL("kernel32")
    system.OpenProcess.restype = ctypes.c_void_p
    system.CloseHandle.argtypes = (ctypes.c_void_p,)
    handle = system.OpenProcess(0x0200 if state else 0x1000, False, int(pid))    # set, or query limited information
    if not handle:
        return None
    try:
        call = system.SetProcessInformation if state else system.GetProcessInformation
        call.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong)
        data = _PowerThrottling(1, *(state or (0, 0)))
        return (data.control, data.state) if call(handle, 4, ctypes.byref(data), ctypes.sizeof(data)) else None    # 4: power throttling
    finally:
        system.CloseHandle(handle)


def power_throttling(pid):
    """(controlled, throttled) speed setting of one process on Windows, or None.

    [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]
    """
    return _throttling(pid)


def use_full_speed(pid):
    """Ask Windows not to slow a solver that has no window. Timing only; the results do not change.

    Microsoft Learn, SetProcessInformation: PROCESS_POWER_THROTTLING_EXECUTION_SPEED switched off (HighQoS).
    [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]
    """
    try:
        return _throttling(pid, (1, 0)) is not None
    except (AttributeError, OSError):
        return False


def use_fast_cores(pid):
    """Keep one long solver process on the fast cores and at full speed. Timing only; the results do not change.

    [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]
    """
    cores = fast_cores()
    try:
        import psutil
    except ImportError:
        return []
    try:
        if cores:
            psutil.Process(pid).cpu_affinity(cores)
            use_full_speed(pid)
    except (AttributeError, OSError, ValueError, psutil.Error):
        return []
    return cores


def _memory_sample(process_ids):
    try:
        import psutil
    except ImportError:
        return None, []
    resident = []
    for pid in process_ids:
        try:
            # Windows moves idle pages of a run out of its working set. They are allocated already and are no growth to come.
            info = psutil.Process(pid).memory_info()
            resident.append(max(info.rss, getattr(info, "private", 0)))
        except psutil.Error:
            resident.append(None)
    try:
        return psutil.virtual_memory().available, resident
    except OSError:
        return None, resident


def _can_start_parallel_worker(available, active_resident, budget):
    if available is None or None in active_resident:
        return False
    # Physical memory already in use is absent from available. Reserve only
    # the remaining growth of active workers to avoid double-counting RSS.
    active_growth = sum(max(0, budget - rss) for rss in active_resident)
    return available >= _DESKTOP_RESERVE_BYTES + budget + active_growth


def prepare_jobs(plan_path, output):
    """Bind unique research jobs to their source inputs. [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]"""
    from components.nonlinear_time_history.thesis_quality import validate_convergence_settings

    plan_path=Path(plan_path).resolve()
    output=Path(output).resolve()
    plan=json.loads(plan_path.read_text(encoding="utf-8-sig"))
    entries=plan.get("jobs")
    if not isinstance(entries,list) or not entries:
        raise ValueError("Plan must have a nonempty jobs list of configuration JSON paths")
    seen=set()
    jobs=[]
    for index,entry in enumerate(entries,1):
        if not isinstance(entry,str) or not entry.strip():
            raise ValueError("Each jobs entry must be a configuration JSON path")
        path=(plan_path.parent/entry).resolve()
        cfg=json.loads(path.read_text(encoding="utf-8-sig"))
        if cfg.get("analysis_intent")=="THESIS_NLTHA":
            raise ValueError("This scheduler is for exploratory research jobs only")
        try:
            tolerance, max_iterations, final_tolerance = validate_convergence_settings(cfg)
        except ValueError as exc:
            raise ValueError(f"Invalid convergence settings in {path.name}: {exc}") from exc
        cfg.update(convergence_tolerance=tolerance, transient_max_iterations=max_iterations,
                   final_relaxed_tolerance=final_tolerance)
        for key in ("model_folder","x_path","y_path"):
            value=Path(cfg[key]).expanduser()
            if not value.is_absolute():
                raise ValueError("Configuration paths must be absolute: "+key)
        source=required_source_files(cfg["model_folder"])
        if output==source or output in source.parents:
            raise ValueError("Batch output cannot contain or overwrite a source model")
        inputs={name:source_sha256(source/name) for name in REQUIRED_SOURCE_FILES}
        inputs.update({name:source_sha256(source/name) for name in OPTIONAL_SOURCE_FILES
                       if (source/name).is_file()})
        for key in ("x_path","y_path"):
            inputs[key]=source_sha256(cfg[key])
        for key in ("approved_frame_reinforcement_csv","wall_openings_manifest"):
            if cfg.get(key):
                if not Path(cfg[key]).is_absolute():
                    raise ValueError("Configuration paths must be absolute: "+key)
                inputs[key]=source_sha256(cfg[key])
        model_hash=inputs["OpenSees_Complete_Model_Data_V118.json"]
        if cfg.get("expected_model_sha256") not in (None,model_hash):
            raise ValueError("Model differs from previously bound configuration: "+str(path))
        cfg["expected_model_sha256"]=model_hash
        cfg.pop("output_dir",None)
        identity=hashlib.sha256(json.dumps({"config":cfg,"inputs":inputs},
                       sort_keys=True,allow_nan=False).encode("utf-8")).hexdigest()
        if identity in seen:
            raise ValueError("Duplicate batch job: "+str(path))
        seen.add(identity)
        dest=output/("%04d_%s"%(index,identity[:12]))
        cfg["output_dir"]=str(dest)
        jobs.append(dict(id=dest.name,config=cfg,inputs=inputs,identity=identity,
                         source_config=str(path),status="QUEUED"))
    return jobs

def verify_inputs(job):
    """Reject changed job input hashes before launch. [REF components/nonlinear_time_history/source_model_handoff.py]"""
    cfg=job["config"]; source=Path(cfg["model_folder"])
    for name,expected in job["inputs"].items():
        path=Path(cfg[name]) if name in ("x_path","y_path","approved_frame_reinforcement_csv","wall_openings_manifest") else source/name
        if source_sha256(path)!=expected:
            raise ValueError("Batch input changed before launch: "+str(path))

def execute_batch(plan_path, output, workers=1, *, memory_per_worker_gib=DEFAULT_MEMORY_PER_WORKER_GIB):
    """Run independent exploratory processes under a worker cap and estimated memory budget.

    [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]
    """
    if type(workers) is not int or not 1<=workers<=4:
        raise ValueError("workers must be an integer from 1 to 4")
    if (isinstance(memory_per_worker_gib, bool) or
            not math.isfinite(memory_per_worker_gib) or memory_per_worker_gib <= 0):
        raise ValueError("memory_per_worker_gib must be a positive finite number")
    budget = memory_per_worker_gib * _GIB
    output=Path(output).resolve()
    jobs=prepare_jobs(plan_path,output)
    output.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[2]
    runner=root/"OpenSees_Building_Exploratory_V138.py"
    pending=list(jobs); active={}
    queue_note = ""
    worker_env = _native_worker_environment()
    def save():
        target=output/"Batch_Status.json"
        atomic_json(target,{"scope":"RESEARCH_ONLY","workers":workers,
            "memory_per_worker_gib":memory_per_worker_gib,"queue_note":queue_note,
            "worker_thread_settings":_NATIVE_THREAD_ENV,
            "jobs":jobs}, durable=False)
    save()
    try:
        while pending or active:
            if (output/'STOP_REQUESTED').is_file():
                break
            while pending and len(active)<workers:
                if (output/'STOP_REQUESTED').is_file():
                    break
                if active:
                    available, resident = _memory_sample(proc.pid for proc, _, _, _ in active.values())
                    if not _can_start_parallel_worker(available, resident, budget):
                        reason = ("Waiting for memory telemetry or a free worker slot."
                                  if available is None or None in resident
                                  else "Waiting for memory headroom before adding another worker.")
                        if queue_note != reason:
                            queue_note = reason
                            save()
                        break
                queue_note = ""
                job=pending.pop(0)
                try:
                    verify_inputs(job)
                    dest=Path(job["config"]["output_dir"]);dest.mkdir(exist_ok=False)
                    cfgpath=dest/"Requested_Config.json"
                    cfgpath.write_text(json.dumps(job["config"],indent=2),encoding="utf-8")
                    log=(dest/"Run.log").open("w",encoding="utf-8")
                    try:
                        proc=subprocess.Popen([sys.executable,"-u",str(runner),"--config",str(cfgpath)],
                            cwd=str(root),stdout=log,stderr=subprocess.STDOUT,env=worker_env)
                    except BaseException:
                        log.close();raise
                    active[job["id"]]=(proc,log,job,time.monotonic())
                    job.update(status="RUNNING",pid=proc.pid,started_unix_s=time.time())
                except Exception as exc:
                    job.update(status="START_FAILED",error=str(exc))
                save()
            for key,(proc,log,job,started) in list(active.items()):
                code=proc.poll()
                if code is None:continue
                log.close();del active[key]
                cfg=job["config"];dest=Path(cfg["output_dir"])
                name=("Material_Sensitivity_Summary.json" if cfg.get("sensitivity_parameter")
                      else "Research_Batch_Summary_V161.json" if cfg.get("limit_state")=="Both"
                      else "Exploratory_Summary.json")
                summary=dest/name
                job.update(exit_code=code,summary=str(summary),
                    elapsed_s=round(time.monotonic()-started,2),
                    status="PROCESS_COMPLETED_REVIEW_REQUIRED" if code==0 and summary.is_file()
                    else "INCOMPLETE")
                save()
            if active:time.sleep(.5)
    finally:
        for proc,log,job,started in active.values():
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.wait()
            log.close();job.update(status="INTERRUPTED",exit_code=proc.returncode,
                                   elapsed_s=round(time.monotonic()-started,2))
        for job in pending:job["status"]="NOT_STARTED"
        queue_note = ""
        save()
    return jobs

def main():
    """Expose the research batch CLI. [REF docs/source/components/nonlinear_time_history/batch_execution.py.md]"""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--memory-per-worker-gib",type=float,default=DEFAULT_MEMORY_PER_WORKER_GIB)
    args=parser.parse_args()
    jobs=execute_batch(args.plan,args.output,args.workers,
                       memory_per_worker_gib=args.memory_per_worker_gib)
    return 0 if all(j["status"]=="PROCESS_COMPLETED_REVIEW_REQUIRED" for j in jobs) else 1

if __name__=="__main__":
    raise SystemExit(main())
