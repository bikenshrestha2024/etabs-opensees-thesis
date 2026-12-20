"""Compare truncated M6 Maxwell screens against the saved 96-mode Kobe histories."""

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    for key in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMBA_NUM_THREADS",
    ):
        os.environ[key] = "1"

import numpy as np

from .m6_checks import selected
from .m6_extender import check_shared

METHOD = "3f01b663768fc93c8c763e0bde4fd7153373b4968c60d5729d3a5ba767bce170"
COUNTS = (96, 13, 40, 64)
STEP = 0.00125
HEADER = [
    "model",
    "axis",
    "scale",
    "modes",
    "peak_kN",
    "max_force_delta_pct",
    "tag_F",
    "max_stroke_mm",
    "max_stroke_delta_pct",
    "tag_D",
    "max_energy_kNm",
    "max_energy_delta_pct",
    "tag_E",
    "roofX_m",
    "roofY_m",
    "driftX",
    "driftY",
]
METRICS = (
    ("force", "force_kN", 1),
    ("piston_travel", "stroke_mm", 1000),
    ("energy", "energy_kNm", 1),
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def vector(values, shape, name, *, signed=False):
    data = np.asarray(values, dtype=float)
    if (
        data.shape != shape
        or not np.isfinite(data).all()
        or (not signed and (data < 0).any())
    ):
        raise ValueError(f"Invalid {name} values or dimensions")
    return data


def load_motion(folder):
    from components.nonlinear_time_history.soil_c_nltha_suite import register_rows
    from components.nonlinear_time_history.taylor_native_research import _trial_motion

    register = register_rows()
    paths = [folder / register["Kobe", key]["source_filename"] for key in "AB"]
    pair, values, steps = _trial_motion(*paths, 40.94, "XY")
    if not (
        pair["event"] == "Kobe"
        and steps == 4094
        and pair["runtime_dt_s"] == 0.01
        and pair["runtime_duration_s"] == 40.94
        and pair["additional_spectral_scale"] == 1
        and pair["opensees_path_unit_factor"] == 9.81
    ):
        raise ValueError("Expected the full registered Kobe pair in g")
    waves = vector(values, (2, 4095), "Kobe", signed=True)
    # The historical solver swaps A and B internally for YX.
    record = {key: (0.01, wave * 9.81) for key, wave in zip("AB", waves, strict=True)}
    return record, {
        "x_sha256": pair["source_sha256_A"],
        "y_sha256": pair["source_sha256_B"],
    }


def inputs(root, motion):
    """Require the same geometry and selected link schedule on two distinct bases."""
    shared = root / "Load_Path/SharedPair/Sizing"
    comparison = read(shared / "Comparison.json")
    basis = read(shared / "Basis.json")
    hashes = comparison["motion"]
    if (
        comparison["basis"] != sha(shared / "Basis.json")
        or comparison["cases"]["Selected"]["screen"]
        != sha(shared / "Selected/Sizing.json")
        or len(hashes) != 2
    ):
        raise ValueError("Changed shared sizing evidence")
    plan = read(shared / "Plan.json")
    if plan["model_sha256"] != sha(
        root / "Layouts/M6/OpenSees_Complete_Model_Data_V118.json"
    ):
        raise ValueError("Changed M6 source model")
    tags = [r["tag"] for r in plan["links"]]
    trials = {}
    for name, folder in (("Shared", shared), ("Original", root / "Sizing")):
        screen = selected(folder, plan, sha)
        if screen["method"] != METHOD or screen["plan"] != sha(shared / "Plan.json"):
            raise ValueError("Different sizing method or plan")
        if name == "Shared":
            check_shared(basis, screen["basis"], hashes, motion)
        elif screen["basis"] == basis["artifacts"]["Modes.npz"]:
            raise ValueError("Original and shared modes must be distinct")
        shapes = {
            "periods": (96,),
            "gammas": (96, 2),
            "axial": (40, 96),
            "stories": (25, 96, 3),
            "z_m": (25,),
            "pct": (2,),
        }
        with np.load(folder / "Modes.npz", allow_pickle=False) as archive:
            modes = {
                k: vector(archive[k], shape, k, signed=True)
                for k, shape in shapes.items()
            }
        if (
            np.any(modes["periods"] <= 0)
            or np.any(np.diff(modes["periods"]) > 0)
            or np.any(np.diff(np.r_[0, modes["z_m"]]) <= 0)
            or modes["pct"].tolist() != screen["modal_mass_pct"]
        ):
            raise ValueError("Invalid periods, elevations or participation")
        with (folder / "Selected/Link_Screen.csv").open(
            newline="", encoding="utf-8"
        ) as f:
            rows = list(csv.DictReader(f))
        trials[name] = modes, cases(rows, tags)
    return trials


def cases(rows, tags):
    result = {}
    for axis in ("XY", "YX"):
        for scale in (0.85, 1.0, 1.15):
            ref = [
                r
                for r in rows
                if r["direction"] == axis and float(r["coefficient_scale"]) == scale
            ]
            if (
                len(ref) != 40
                or [int(r["tag"]) for r in ref] != tags
                or any(float(r["dt_s"]) != STEP for r in ref)
            ):
                raise ValueError("Link order or reference integration step changed")
            for _, key, _ in METRICS:
                vector([r[key] for r in ref], (40,), key)
            result[axis, scale] = ref
    return result


def compare(response, ref, count):
    """Report the largest absolute percentage change over corresponding device tags."""
    if not (0 < response["dt_internal"] <= STEP and response["duration"] == 40.94):
        raise ValueError("Incomplete history or coarse integration")
    vector(response["q_peak"], (count,), "modal peak")
    values = []
    for key, column, factor in METRICS:
        baseline = vector([r[column] for r in ref], (40,), column)
        current = vector(response[key], (40,), key) * factor
        delta = 100 * np.abs(current - baseline) / np.maximum(1e-8, baseline)
        i = int(np.argmax(delta))
        if not np.isfinite(delta).all() or (count == 96 and delta[i] >= 1e-5):
            raise ValueError(f"Unverified {key} response for tag {ref[i]['tag']}")
        values.extend((float(current.max()), float(delta[i]), int(ref[i]["tag"])))
    for key in ("peak_roof", "peak_drift"):
        values.extend(vector(response[key], (2,), key).tolist())
    return values


def calculate(trials, record, history):
    rows = []
    for name, (modes, groups) in trials.items():
        for (axis, scale), ref in groups.items():
            stiffness = [float(r["stiffness"]) for r in ref]
            coefficient = [float(r["Cd"]) for r in ref]
            for count in COUNTS:
                response = history(
                    modes,
                    record,
                    axis,
                    stiffness,
                    coefficient,
                    True,
                    step=STEP,
                    count=count,
                )
                rows.append([name, axis, scale, count, *compare(response, ref, count)])
    if len(rows) != 48:
        raise ValueError("Expected two complete M6 screens")
    return rows


def run(root, solver, motions, output, *, check=False):
    if not check and (output.exists() or output.is_symlink()):
        raise FileExistsError(output)
    if solver.suffix != ".py" or sha(solver) != METHOD:
        raise ValueError("Unrecognized coupled sizing solver")
    record, motion = load_motion(motions)
    trials = inputs(root, motion)
    if check:
        print("Verified two 96-mode screens, solver digest and Kobe A/B. No solves.")
        return
    import psutil

    if psutil.virtual_memory().available <= 2 * 2**30:
        raise RuntimeError("Require more than 2 GiB available RAM")
    # The archived solver modifies sys.path on import. Isolate that change.
    spec = importlib.util.spec_from_file_location("run_coupled_sizing", solver)
    module = importlib.util.module_from_spec(spec)
    prior = sys.path.copy()
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = prior
    rows = calculate(trials, record, module.history)
    with output.open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerows(rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="Prepared M6_Edge_Kobe directory")
    cli.add_argument(
        "--solver", type=Path, required=True, help="Historical run_coupled_sizing.py"
    )
    cli.add_argument(
        "--motions", type=Path, required=True, help="Registered matched files"
    )
    cli.add_argument("--output", type=Path)
    cli.add_argument(
        "--check", action="store_true", help="Verify inputs without solving"
    )
    args = cli.parse_args()
    run(
        args.root,
        args.solver,
        args.motions,
        args.output or args.root / "Load_Path/Mode_Sensitivity.csv",
        check=args.check,
    )


if __name__ == "__main__":
    main()
