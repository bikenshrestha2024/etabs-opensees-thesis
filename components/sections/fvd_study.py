"""Ordered FVD placement-optimization study: Tan lot first (storey-3 outrigger), Malik variant second, then compare.

[REF L116 Tan 2014 (lot 2 FVD sizing)] [REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 (eta 0.6-0.9 optimum)]
[REF docs/source/components/sections/fvd_study.py.md]

A study file lists runs in order, each with the one lot it may contain. This module enforces: (1) a run starts only when the runs it ``requires`` are
recorded in the ledger with their response package SHA256 still matching; (2) a run folder holds exactly its own lot (no mixing of sources);
(3) the comparison of two runs is a numeric ratio table, not a verdict. It reads and writes only new ledger/report files. Nothing here is a
solver run, a calibration or engineering acceptance. Units follow the tables compared.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

ELEVATION_STEP_NOTE = "storey elevation / H"


def sha256(path) -> str:
    """[REF docs/source/components/sections/fvd_study.py.md]"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def eta_levels(top_elevations_m: dict, height_m: float, lo: float = 0.6, hi: float = 0.9) -> list:
    """Storeys whose top elevation / H lies in [lo, hi] (Malik optimum eta 0.6-0.9, [REF L017 conclusion 3]). Input: {storey: elevation_m}."""
    return sorted(k for k, z in top_elevations_m.items() if lo - 1e-9 <= z / height_m <= hi + 1e-9)


def load_study(path) -> dict:
    """[REF docs/source/components/sections/fvd_study.py.md]"""
    study = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [r["id"] for r in study["runs"]]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate run id in study")
    for i, r in enumerate(study["runs"]):
        for need in r.get("requires", []):
            if need not in ids[:i]:
                raise ValueError(f"run {r['id']} requires {need}, which is not an earlier run")
    return study


def load_ledger(path) -> dict:
    """[REF docs/source/components/sections/fvd_study.py.md]"""
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"runs": {}}


def record_run(ledger_path, study: dict, run_id: str, response_zip, note: str = "") -> dict:
    """Record a COMPLETED run: store its response package path and SHA256. Refuses an unknown run, a missing zip, or a rerecord. [REF docs/source/components/sections/fvd_study.py.md]"""
    if run_id not in {r["id"] for r in study["runs"]}:
        raise ValueError(f"unknown run {run_id}")
    zp = Path(response_zip)
    if not zp.is_file():
        raise ValueError(f"response package not found: {zp}")
    ledger = load_ledger(ledger_path)
    if run_id in ledger["runs"]:
        raise ValueError(f"run {run_id} is already recorded; record a new study version instead of overwriting")
    ledger["runs"][run_id] = dict(package=str(zp), sha256=sha256(zp), note=note)
    Path(ledger_path).write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    return ledger


def check_order(study: dict, ledger: dict, run_id: str) -> dict:
    """Refuse to start ``run_id`` unless every run it requires is recorded and its package file still has the recorded SHA256. [REF docs/source/components/sections/fvd_study.py.md]"""
    run = next((r for r in study["runs"] if r["id"] == run_id), None)
    if run is None:
        raise ValueError(f"unknown run {run_id}")
    if run_id in ledger["runs"]:
        raise ValueError(f"run {run_id} is already recorded as complete")
    for need in run.get("requires", []):
        rec = ledger["runs"].get(need)
        if rec is None:
            raise ValueError(f"run {run_id} cannot start: required run {need} is not recorded as complete")
        if not Path(rec["package"]).is_file() or sha256(rec["package"]) != rec["sha256"]:
            raise ValueError(f"run {run_id} cannot start: package of {need} is missing or changed since it was recorded")
    return {"run": run_id, "lot": run["lot"], "ok": True}


def check_single_lot(run: dict, run_overrides: dict) -> dict:
    """The run folder's overrides may hold only this run's lot: every FRAME assignment must carry the run's citation tag and no other device lot. [REF docs/source/components/sections/fvd_study.py.md]"""
    tag = run["citation_contains"]
    bad = {k: s.get("citation", "") for k, s in run_overrides.get("assignments", {}).items()
           if str(s.get("target", "")).startswith(("FVD", "BRB")) and tag not in s.get("citation", "")}
    if bad:
        raise ValueError(f"run {run['id']} holds {len(bad)} device assignment(s) not from its lot ({tag}): {sorted(bad)[:3]}")
    n = sum(1 for s in run_overrides.get("assignments", {}).values() if str(s.get("target", "")).startswith(("FVD", "BRB")))
    if n != run["expected_device_count"]:
        raise ValueError(f"run {run['id']} expects {run['expected_device_count']} device assignments, found {n}")
    return {"run": run["id"], "devices": n}


def diff_tables(csv_a, csv_b, key_cols: list, value_cols: list = None) -> list:
    """Row-wise ratio B/A of numeric columns for rows sharing the key columns. A comparison of numbers, not a pass/fail.

    Rows present in only one table are reported with ``missing_in``. A zero or non-numeric A value gives ratio None.
    [REF docs/source/components/sections/fvd_study.py.md]
    """
    def read(p):
        with open(p, encoding="utf-8-sig", newline="") as f:
            return {tuple(r[k] for k in key_cols): r for r in csv.DictReader(f)}
    a, b = read(csv_a), read(csv_b)
    out = []
    for key in sorted(set(a) | set(b)):
        if key not in a or key not in b:
            out.append({"key": list(key), "missing_in": "A" if key not in a else "B"})
            continue
        cols = value_cols or [c for c in a[key] if c not in key_cols]
        row = {"key": list(key)}
        for c in cols:
            try:
                x, y = float(a[key][c]), float(b[key][c])
                row[c] = None if x == 0 or not (math.isfinite(x) and math.isfinite(y)) else y / x
            except (ValueError, KeyError):
                continue
        out.append(row)
    return out


def main(argv=None):
    """[REF docs/source/components/sections/fvd_study.py.md]"""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check-order", "check-lot"):
        p = sub.add_parser(name)
        p.add_argument("--study", required=True, type=Path)
        p.add_argument("--run", required=True)
        if name == "check-order":
            p.add_argument("--ledger", required=True, type=Path)
        else:
            p.add_argument("--run-overrides", required=True, type=Path)
    r = sub.add_parser("record")
    r.add_argument("--study", required=True, type=Path)
    r.add_argument("--ledger", required=True, type=Path)
    r.add_argument("--run", required=True)
    r.add_argument("--response-zip", required=True, type=Path)
    r.add_argument("--note", default="")
    d = sub.add_parser("diff")
    d.add_argument("--a", required=True, type=Path)
    d.add_argument("--b", required=True, type=Path)
    d.add_argument("--key", nargs="+", required=True)
    d.add_argument("--out", required=True, type=Path)
    o = ap.parse_args(argv)
    if o.cmd == "diff":
        rows = diff_tables(o.a, o.b, o.key)
        with open(o.out, "x", encoding="utf-8") as f:
            json.dump(rows, f, indent=2)
        print("wrote", o.out, len(rows), "rows")
        return
    study = load_study(o.study)
    if o.cmd == "check-order":
        print(check_order(study, load_ledger(o.ledger), o.run))
    elif o.cmd == "check-lot":
        run = next(x for x in study["runs"] if x["id"] == o.run)
        print(check_single_lot(run, json.loads(o.run_overrides.read_text(encoding="utf-8"))))
    else:
        record_run(o.ledger, study, o.run, o.response_zip, o.note)
        print("recorded", o.run)


if __name__ == "__main__":
    main()
