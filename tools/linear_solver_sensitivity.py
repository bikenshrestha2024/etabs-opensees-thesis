"""Tolerance and load-step sensitivity of the elastic P-Delta solution of one saved export.

[REF docs/source/tools/linear_solver_sensitivity.py.md]

Every case solves gravity and then a lateral probe (a share of the seismic mass times g, in X) with the solver preset of
the exported models (components/gravity/solver_stack.py ELASTIC_SOLVER), and is compared with a reference case that has
the most steps and the tightest tolerance. Results are written beside the chosen output name; the export is not changed.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
REFERENCE = (20, 1e-12)
CASES = ((5, 1e-4), (5, 1e-6), (5, 1e-8), (5, 1e-10), (1, 1e-8), (2, 1e-8), (10, 1e-8), (20, 1e-8), REFERENCE)
G = 9.81


def solve_case(folder, steps, tolerance, *, share=0.1, solver=None):
    """Displacements and element forces of the gravity state and of the lateral increment for one setting.

    [REF docs/source/tools/linear_solver_sensitivity.py.md]
    """
    import openseespy.opensees as ops

    from components.gravity.solver_stack import ELASTIC_SOLVER
    from components.model.assembly import build_complete_model

    os.environ.update(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32")
    build_complete_model(folder, mode="elastic", preload=False, limit_state="ULS")
    solver = solver or ELASTIC_SOLVER
    nodes, elements = sorted(ops.getNodeTags()), sorted(ops.getEleTags())
    result = {}

    def state():
        return np.array([ops.nodeDisp(n) for n in nodes]), np.concatenate([ops.eleForce(e) for e in elements])

    def stage(name):
        ops.wipeAnalysis()
        ops.constraints("Transformation"); ops.numberer("RCM")
        ops.system(solver["system"], *solver["system_options"])
        ops.test("NormDispIncr", tolerance, 50, 0)
        ops.algorithm(*solver["algorithm"])
        ops.integrator("LoadControl", 1.0 / steps); ops.analysis("Static")
        started, iterations = time.perf_counter(), 0
        for step in range(steps):
            if ops.analyze(1):
                raise RuntimeError(f"{name} did not converge at step {step + 1} (tolerance {tolerance:g})")
            iterations += ops.testIter()
        result[name + "_s"], result[name + "_iterations"] = time.perf_counter() - started, iterations

    stage("gravity")
    result["gravity_u"], result["gravity_f"] = state()
    ops.loadConst("-time", 0.0)
    ops.timeSeries("Linear", 990001); ops.pattern("Plain", 990001, 990001)
    for node in nodes:
        mass = ops.nodeMass(node, 1)
        if mass > 0:
            ops.load(node, share * G * mass, 0.0, 0.0, 0.0, 0.0, 0.0)
    stage("lateral")
    u, f = state()
    result["lateral_u"], result["lateral_f"] = u - result["gravity_u"], f - result["gravity_f"]
    ops.wipe()
    return result


def compare(result, reference):
    """Largest displacement and force error relative to the largest reference value. [REF docs/source/tools/linear_solver_sensitivity.py.md]"""
    row = {}
    for stage in ("gravity", "lateral"):
        for key, label in (("u", "displacement"), ("f", "element_force")):
            a, b = result[f"{stage}_{key}"], reference[f"{stage}_{key}"]
            if key == "u":
                a, b = a[:, :3], b[:, :3]
            row[f"{stage}_max_relative_{label}_error"] = float(np.abs(a - b).max() / np.abs(b).max())
        row[f"{stage}_iterations"], row[f"{stage}_solve_s"] = int(result[f"{stage}_iterations"]), round(float(result[f"{stage}_s"]), 2)
    return row


def main(argv=None):
    """Command line entry. [REF docs/source/tools/linear_solver_sensitivity.py.md]"""
    parser = argparse.ArgumentParser(description="Tolerance and load-step sensitivity of the elastic P-Delta solution.")
    parser.add_argument("export", help="saved export folder, for example Saved_Project_V156_1M_CRACKED")
    parser.add_argument("output", help="CSV file to write")
    parser.add_argument("--jobs", type=int, default=3, help="cases solved at the same time (default 3)")
    parser.add_argument("--case", nargs=3, metavar=("STEPS", "TOLERANCE", "NPZ"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.case:
        np.savez(args.case[2], **solve_case(args.export, int(args.case[0]), float(args.case[1])))
        return 0
    output = Path(args.output).resolve()
    if output.is_relative_to(Path(args.export).resolve()):
        parser.error("Write the result outside the export folder.")
    output.parent.mkdir(parents=True, exist_ok=True)
    files = {case: output.with_name(f"{output.stem}_{case[0]}_{case[1]:g}.npz") for case in CASES}
    waiting, running = list(CASES), {}
    while waiting or running:
        while waiting and len(running) < max(1, args.jobs):
            case = waiting.pop(0)
            running[case] = subprocess.Popen([sys.executable, __file__, args.export, str(output), "--case", str(case[0]),
                                              repr(case[1]), str(files[case])], env=dict(os.environ, OMP_NUM_THREADS="1"),
                                             stdout=subprocess.DEVNULL)
        time.sleep(0.2)
        for case in [case for case, process in running.items() if process.poll() is not None]:
            if running.pop(case).returncode:
                raise RuntimeError(f"Case {case} failed; run it alone with --case to see the message")
    reference, rows = np.load(files[REFERENCE]), []
    for case in CASES:
        with np.load(files[case]) as result:
            rows.append(dict(load_steps=case[0], displacement_tolerance_m=case[1], **compare(result, reference)))
    reference.close()
    for path in files.values():
        path.unlink()
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0])); writer.writeheader(); writer.writerows(rows)
    print(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
