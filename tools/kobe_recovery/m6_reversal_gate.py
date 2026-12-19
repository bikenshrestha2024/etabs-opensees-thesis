"""Read archived header 829 controls before a separate fallback diagnostic.

[REF m6_beam829.py probe, summarize and run]
"""

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .m6_beam829 import FIELDS, METHODS
else:
    from m6_beam829 import FIELDS, METHODS

MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
ASSEMBLY = "Native_Assembly_And_Gravity.json"
DEMAND = "M6_Coupling_Research_Demand.json"
FLOOR = "Thin_Floor_Trial.json"
LIMITS = {
    "time_s": 1e-10,
    "displacement_m": 1e-10,
    "shear_kN": 2e-5,
    "slip_m": 1e-11,
    "RY_rad": 1e-11,
    "left_Z_kN": 2e-5,
    "right_Z_kN": 2e-5,
    "work_kJ": 4e-9,
}
RESIDUALS = ("free_force_kN", "free_moment_kNm", "balance_kN")
GRID = {
    (n, transient, slab)
    for transient in (False, True)
    for slab in (False, True)
    for n in ((40, 80, 160, 320) if transient else (10, 40, 100))
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inputs(root):
    source = root / "SharedPair/XY"
    target = root / "FallbackPair/Modal_96"
    hashes = {name: sha(source / name) for name in (MODEL, ASSEMBLY, DEMAND, FLOOR)}
    scope = json.loads((source / ASSEMBLY).read_bytes())["scope"]
    demand = json.loads((source / DEMAND).read_bytes())
    slab = json.loads((source / FLOOR).read_bytes())
    modal = json.loads((target / "Verified.json").read_bytes())
    need(
        scope["orientation"] == "XY"
        and scope["layout"] == modal["layout"] == "M6"
        and scope["header_attachment"] == demand["header_attachment"] == "SHARED_NODES"
        and "top_edge_transfer" not in demand
        and hashes[MODEL]
        == scope["model_sha256"]
        == demand["model_data_sha256"]
        == sha(target / MODEL)
        and hashes[DEMAND]
        == scope["input_sha256"]
        == modal["demand"]
        == sha(target / "Demand.json")
        and slab["element"] == "ShellDKGQ"
        and slab["bending_factor"] == 0.25,
        "Mismatched staged inputs",
    )
    proof = json.loads((target / "All_Cyclic_Checks.json").read_bytes())
    table = target / "All_Cyclic_Checks.csv"
    need(
        proof["demand_sha256"] == hashes[DEMAND]
        and proof["summary_sha256"] == sha(table),
        "Unverified cyclic summary",
    )
    with table.open(encoding="utf-8-sig", newline="") as stream:
        (control,) = [r for r in csv.DictReader(stream) if r["object"] == "829"]
    return {
        "hashes": hashes,
        "native": proof["opensees"],
        "case": "829",
        "sy_m": float(control["yield_mm"]) * 0.001,
        "vn_kN": float(control["Vn_kN"]),
    }


def check_path(rows, n, dynamic, slab, smooth):
    need(len(rows) == 4 * n, "Incomplete four-leg path")
    targets = (0.0, 0.005, -0.005, 0.005, 0.0)
    slip = shear = work = 0.0
    for i, r in enumerate(rows, 1):
        need(all(math.isfinite(r[k]) for k in FIELDS), "Nonfinite history")
        need(
            1 <= r["iterations"] <= 48 and r["iterations"] == int(r["iterations"]),
            "Invalid iterations",
        )
        leg, j = divmod(i - 1, n)
        q = (j + 1) / n
        if smooth:
            q = math.sin(0.5 * math.pi * q) ** 2
        command = targets[leg] * (1 - q) + targets[leg + 1] * q
        need(
            abs(r["time_s"] - i * 0.4 / n) < 1e-10
            and abs(r["displacement_m"] - command) < 1e-10,
            "Unexpected clock or imposed motion",
        )
        need(
            0 <= r["free_force_kN"] < 1e-8
            and 0 <= r["free_moment_kNm"] < 1e-8
            and abs(r["balance_kN"]) < 1e-8,
            "Force or moment residual",
        )
        if not dynamic:
            need(
                abs(r["right_Z_kN"] + r["left_Z_kN"]) < 1e-8
                and r["right_Z_kN"] + r["left_Z_kN"] == r["balance_kN"],
                "Static balance",
            )
        if not slab:
            need(r["RY_rad"] == 0.0, "Unexpected bare rotation entry")
        if i in (n, 2 * n, 3 * n):
            need(
                command * r["shear_kN"] > 0 and command * r["slip_m"] > 0,
                "Reversal sign mismatch",
            )
        work += 0.5 * (shear + r["shear_kN"]) * (r["slip_m"] - slip)
        slip, shear = r["slip_m"], r["shear_kN"]
        need(abs(work - r["work_kJ"]) < 1e-10, "Cumulative signed work mismatch")


def compare(actual, reference):
    errors = {
        k: max(abs(a[k] - b[k]) for a, b in zip(actual, reference, strict=True))
        for k in LIMITS
    }
    for key, threshold in LIMITS.items():
        need(errors[key] < threshold, f"Reference mismatch in {key}")
    return errors


def load(folder, expected, smooth, fallback):
    raw = (folder / "Results.json").read_bytes()
    receipt = json.loads(raw)
    method = "fallback" if fallback else "initial_current"
    need(
        receipt.get("smooth", False) is smooth
        and receipt["hashes"] == expected["hashes"]
        and receipt["case"] == expected["case"]
        and receipt["native"] == expected["native"]
        and abs(receipt["sy_m"] - expected["sy_m"]) < 1e-14
        and abs(receipt["vn_kN"] - expected["vn_kN"]) < 1e-8,
        f"Wrong identity in {folder.name}",
    )
    csv_data = (folder / "History.csv").read_bytes()
    history_sha = hashlib.sha256(csv_data).hexdigest()
    need(
        history_sha == receipt["history_sha256"],
        f"History digest mismatch in {folder.name}",
    )
    allowed = {method} if fallback else set(METHODS)
    summaries = {}
    for case in receipt["cases"]:
        need(case["method"] in allowed, "Unexpected algorithm")
        if case["method"] != method:
            continue
        key = case["steps_per_leg"], case["transient"], case["slab"]
        need(
            key not in summaries
            and type(key[1]) is bool
            and type(key[2]) is bool
            and case["code"] == 0
            and case["accepted"] == 4 * key[0],
            f"Incomplete or duplicate trial {key}",
        )
        summaries[key] = case
    need(summaries.keys() == GRID, "Missing reference or fallback trials")
    reader = csv.DictReader(io.StringIO(csv_data.decode("utf-8-sig")))
    need(
        reader.fieldnames
        == ["method", "steps_per_leg", "transient", "slab", *FIELDS]
        + (["accepted_method"] if fallback else []),
        "Unexpected history columns",
    )
    groups = defaultdict(list)
    for row in reader:
        need(
            None not in row and row["method"] in allowed,
            "Unexpected algorithm or extra fields",
        )
        if row["method"] != method:
            continue
        need(
            row["transient"] in ("True", "False") and row["slab"] in ("True", "False"),
            "Invalid case flags",
        )
        key = (
            int(row["steps_per_leg"]),
            row["transient"] == "True",
            row["slab"] == "True",
        )
        values = {k: float(row[k]) for k in FIELDS}
        if fallback:
            need(row["accepted_method"] in METHODS, "Unknown fallback decision")
            values["accepted_method"] = row["accepted_method"]
        groups[key].append(values)
    need(groups.keys() == GRID, "Incomplete history grid")
    for key, rows in groups.items():
        case = summaries[key]
        check_path(rows, *key, smooth)
        need(
            case["time_s"] == rows[-1]["time_s"]
            and case["work_kJ"] == rows[-1]["work_kJ"]
            and case["max_iter"] == max(r["iterations"] for r in rows)
            and case["iterations"] == sum(r["iterations"] for r in rows)
            and all(
                case[k] == max(abs(r[k]) for r in rows)
                for k in ("shear_kN", "slip_m", "RY_rad", *RESIDUALS)
            )
            and case["shear_kN"] <= expected["vn_kN"] + 1e-8,
            "Receipt summary mismatch",
        )
        if fallback:
            counts = Counter(r["accepted_method"] for r in rows)
            need(
                case["recoveries"] == {k: counts[k] for k in METHODS},
                "Recovery counts disagree",
            )
    return groups, history_sha, hashlib.sha256(raw).hexdigest()


def evaluate(study):
    root = study / "Load_Path"
    expected = inputs(root)
    reference = (
        "Reversal829_2" if (root / "Reversal829_2").exists() else "Reversal829_1"
    )
    histories = {}
    evidence = {}
    trials = []
    counts = Counter()
    for smooth, ref in ((False, reference), (True, "Reversal829_smooth")):
        name = "Reversal829_recovery" + ("_smooth" if smooth else "")
        actual, hist, receipt = load(root / name, expected, smooth, True)
        benchmark, rhist, rreceipt = load(root / ref, expected, smooth, False)
        histories[f"../{name}/History.csv"] = hist
        evidence.update(
            {
                f"../{name}/Results.json": receipt,
                f"../{ref}/History.csv": rhist,
                f"../{ref}/Results.json": rreceipt,
            }
        )
        for key in sorted(GRID):
            rows = actual[key]
            errors = compare(rows, benchmark[key])
            selected = Counter(r["accepted_method"] for r in rows)
            counts.update(selected)
            trials.append(
                {
                    "smooth": smooth,
                    "steps_per_leg": key[0],
                    "transient": key[1],
                    "slab": key[2],
                    "accepted": len(rows),
                    "accepted_method": dict(selected),
                    "max_abs_difference": errors,
                    "peak_residual": {
                        k: max(abs(r[k]) for r in rows) for k in RESIDUALS
                    },
                    "work_kJ": rows[-1]["work_kJ"],
                }
            )
    need(
        len(trials) == 28 and counts.total() == 12000 and 0 < counts["newton"] < 12000,
        "Incomplete or unexercised recovery matrix",
    )
    for name, expected_sha in {**histories, **evidence}.items():
        need(
            sha(root / "FallbackPair" / name) == expected_sha,
            "Concurrent history or receipt change",
        )
    return {
        "eligible": True,
        "histories": histories,
        "other_evidence": evidence,
        "identity": expected,
        "trials": len(trials),
        "steps": counts.total(),
        "recovered": counts.total() - counts["newton"],
        "accepted_method": {k: counts[k] for k in METHODS},
        "limits": LIMITS,
        "max_abs_difference": {
            k: max(c["max_abs_difference"][k] for c in trials) for k in LIMITS
        },
        "peak_residual": {
            k: max(c["peak_residual"][k] for c in trials) for k in RESIDUALS
        },
        "checks": trials,
        "script_sha256": sha(Path(__file__)),
        "scope": "Local header 829 diagnostic eligibility only. The dynamic vertical residual is "
        "recorded. Separate acceleration histories are unavailable. No full-record, "
        "time-step accuracy, material or design acceptance.",
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=Path)
    root = cli.parse_args().study.resolve()
    results = evaluate(root)
    target = root / "Load_Path/FallbackPair/Controls.json"
    text = json.dumps(results, allow_nan=False, indent=2) + "\n"
    if target.exists():
        need(
            json.loads(target.read_bytes()) == results,
            "Preserving differing existing Controls.json",
        )
    else:
        with target.open("x", encoding="utf-8") as f:
            f.write(text)
    print(
        target,
        results["trials"],
        results["accepted_method"],
        results["max_abs_difference"],
    )


if __name__ == "__main__":
    main()
