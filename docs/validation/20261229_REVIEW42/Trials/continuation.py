"""Finish the six L5 series sequentially, only after the entire M5 batch clears its clock checks."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import m5_batch as first

HERE = first.HERE

def read(file):
    return json.loads(file.read_bytes())

def verified(target, job):
    first.finished(target, job)
    item = read(target / "Finished.json")
    folder = target / item["run"] / "NONLINEAR_RC" / job["plan"]["orientation"]
    assert first.digest(target / "Identity.json") == item["identity_sha256"]
    assert first.digest(folder / "Member_History.f32") == item["member_sha256"]
    if job["layout"] != "M5":
        for name, digest in item["channels"].items():
            assert first.digest(target / "Audit" / name) == digest
    return folder

def audit_m5(job, folder):
    from tools.preview50_wall.coverage import CHANNELS
    groups = read(folder / "Member_History_Index.json")["groups"]
    pier, = [g for g in groups if g["category"] == "PIER"]
    assert tuple(pier["channels"]) == CHANNELS and len(pier["members"]) == 375
    audit = HERE / "CompletedAudits" / job["id"]
    if not audit.exists():
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(HERE / "audit_channels.py"),
                        str(folder), str(audit)], check=True)
    with (audit / "Summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        summary, = csv.DictReader(stream)
    assert summary["status"] == "INVENTORY CHECKED" and int(summary["sampled_plate_channels"]) == 6
    assert int(summary["accepted_states"]) == read(HERE / "Runs" / job["id"] / "Finished.json")["signed"]["states"]

def sequence(start, audit_only):
    import psutil
    import msvcrt
    sys.path.insert(0, str(Path.cwd()))
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    first.check_files()
    jobs = read(HERE / "Matrix.json")
    m5 = [j for j in jobs if j["layout"] == "M5"]
    rest = [j for j in jobs if j["layout"] != "M5"]
    assert len(m5) == 19 and len(rest) == 114 and len({j["id"] for j in jobs}) == 133
    assert all(not j["enable"] and j["study"] == "L5R40" for j in jobs)
    if not (start or audit_only):
        print("Verified 133 plans. Finished receipts by layout", {
            k: sum((HERE / "Runs" / j["id"] / "Finished.json").exists()
                   for j in jobs if j["layout"] == k) for k in sorted({j["layout"] for j in jobs})})
        return
    with (HERE / "Continuation.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        for job in m5:
            first.check_files()
            target = HERE / "Runs" / job["id"]
            if not (target / "Finished.json").is_file():
                if audit_only:
                    continue
                print("Awaiting M5", job["id"])
                raise SystemExit(2)
            audit_m5(job, verified(target, job))
        if audit_only:
            return
        with (HERE / "M5Batch.lock").open("a+b") as lock5:
            lock5.seek(0)
            msvcrt.locking(lock5.fileno(), msvcrt.LK_NBLCK, 1)
            program = HERE / "other.py"
            digest = first.digest(program)
            logs = HERE / "Logs"
            assert logs.resolve() == logs
            for job in rest:
                first.check_files()
                assert digest == first.digest(program)
                name = job["id"]
                target = HERE / "Runs" / name
                assert target.resolve() == target
                if not target.exists():
                    command = [sys.executable, "-u", "-B", "-X", "utf8", str(program), name]
                    subprocess.run(command, check=True)
                    subprocess.run(command + ["--resources"], check=True)
                    first.check_files()
                    assert digest == first.digest(program)
                    log = logs / f"{name}_{time.time_ns()}.log"
                    print("Resource checks", name, log, flush=True)
                    with log.open("xb") as stream:
                        subprocess.run(command + ["--run-one"], stdout=stream, stderr=subprocess.STDOUT, check=True)
                verified(target, job)
                print("Checked interval", name, flush=True)

if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise RuntimeError("Enable checks on the local Windows workstation")
    parser = argparse.ArgumentParser(allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--start", action="store_true")
    group.add_argument("--audit-m5", action="store_true")
    args = parser.parse_args()
    sequence(args.start, args.audit_m5)
