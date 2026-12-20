"""Separate full-model M6 integration trial. Run in its own OpenSeesPy process."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import sys

PROFILE = dict(
    dt_s=0.01,
    tolerance=1e-7,
    max_iterations=24,
    test="NormDispIncr",
    max_depth=7,
    algorithm="Newton",
    adaptive_halving=True,
    forced_microsteps=False,
)
TARGET = 40.94
HOME = Path("M6_Edge_Kobe/Load_Path")
DEST = HOME / "Step_Trials/Direct"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def direct_recorder(h, trial):
    """Extend the pinned gauges for new trials without editing the shared builder."""
    if __package__:
        from . import m6_opening_history as openings
    else:
        import m6_opening_history as openings

    source = Path(__file__).resolve().with_name("m6_opening_history.py")
    if Path(openings.__file__).resolve() != source:
        raise ValueError("Unexpected opening recorder source")
    trial.update(
        opening_recorder_sha256=digest(source),
        opening_history_file=openings.HISTORY_FILE,
    )

    class DirectGridRecorder(h.GridRecorder):
        def __init__(self, ops, attempt, *args, **kwargs):
            if digest(source) != trial["opening_recorder_sha256"]:
                raise ValueError("Changed opening recorder source")
            super().__init__(ops, attempt, *args, **kwargs)
            if getattr(self, "opening_history", None) is not None:
                raise ValueError("Base recorder already records opening histories")
            mapping = read(attempt / "model" / h.MAP_FILE)
            self._direct_openings = openings.OpeningHistory(
                ops, attempt, mapping, with_tangent=True
            )

        def record(self, time_s):
            if not math.isfinite(time_s) or time_s <= self._direct_openings.clock:
                raise ValueError("Direct opening history clock")
            super().record(time_s)
            self._direct_openings.record(time_s)

    return DirectGridRecorder


def targets(step, *, refine_at_s=None):
    """Every source knot exactly once, with subdivisions delegated to the solver."""
    if type(step) is not int or not 1 <= step <= 4094 or refine_at_s is not None:
        raise ValueError("Unexpected Kobe grid or extra refinement")
    return (step / 100,)


def same_model(scope, reference, axis):
    keys = (
        "model_sha256",
        "source_edb_sha256",
        "builder_sha256",
        "driver_sha256",
        "recovery_sha256",
        "energy_sha256",
        "input_sha256",
        "physical_supports",
        "active_fvd_tags",
        "formulation",
        "wall_panels",
        "boundary_panels",
        "wall_405_panel_tags",
        "grid_m",
        "motion",
    )
    if (
        axis not in ("XY", "YX")
        or scope["orientation"] != axis
        or scope["layout"] != "M6"
        or scope["header_attachment"] != "SHARED_NODES"
        or scope.get("wall_control")
        or scope["slab_panels"] != 14800
        or scope["edge_members"] != 50
        or scope["shear_hinges"] != 100
        or not scope["wall_405_panel_tags"]
        or len(set(scope["physical_supports"])) != 32
        or len(set(scope["active_fvd_tags"])) != 40
        or any(scope[key] != reference[key] for key in keys)
    ):
        raise ValueError("Changed M6 assembly, input, wall law or runtime")


def load_runtime(here):
    if sys.flags.optimize or os.environ.get("KOBE_REVIEW_WORKER") != "1":
        raise ValueError("Use the pinned native worker with assertions enabled")
    sys.path[:0] = [str(here / "RevisionDriver"), str(here)]
    import history as h
    from m6_dispatch import validate

    root = here / HOME / "SharedPair"
    proof = read(root / "XY/Native_Assembly_And_Gravity.json")["scope"]
    same_model(proof, proof, "XY")
    builder = here / "RevisionDriver/history.py"
    if Path(h.__file__).resolve() != builder:
        raise ValueError("Unexpected native builder")
    # validate checks the opposite orientation, using the existing XY evidence.
    validate(root, builder, "YX")
    modules = {
        "builder": h,
        "driver": h.driver,
        "recovery": sys.modules[h.native_advance.__module__],
        "energy": sys.modules[h.driver.EnergyBalanceRecorder.__module__],
    }
    for name, module in modules.items():
        path = Path(module.__file__).resolve()
        if digest(path) != proof[name + "_sha256"] or (
            name in ("recovery", "energy") and not path.is_relative_to(h.REPO)
        ):
            raise ValueError("Changed solver dependency: " + name)
    demand = root / "Modal_96/Demand.json"
    if read(demand.parent / "Verified.json") != dict(
        layout="M6", demand=digest(demand)
    ):
        raise ValueError("Unverified shared-node demand")
    return h, proof, demand


@contextmanager
def controls(h, trial):
    """Override only the transient policy in this single-use child, then restore it."""
    d = h.driver
    config = d._configure_nonlinear_transient
    rebuild = d._rebuild_transient_after_rejection
    advance = d._advance_nonlinear_interval
    original_targets = d.rec.kobe_step_targets
    save = d.atomic_json

    def settings(kwargs):
        if kwargs != dict(tolerance=1e-8, max_iterations=48, linear_solver="UmfPack"):
            raise ValueError("Unexpected baseline transient settings")
        return dict(
            kwargs,
            tolerance=PROFILE["tolerance"],
            max_iterations=PROFILE["max_iterations"],
        )

    def configure(ops, **kwargs):
        return config(ops, **settings(kwargs))

    def retry(ops, diagnostics, **kwargs):
        return rebuild(ops, diagnostics, **settings(kwargs))

    def integrate(ops, dt, **kwargs):
        state = kwargs["diagnostics"]
        if (
            not math.isclose(dt, PROFILE["dt_s"], rel_tol=0, abs_tol=1e-10)
            or state.get("final_relaxed_tolerance") is not None
            or state.get("convergence_test", "NormDispIncr") != PROFILE["test"]
            or state.get("newmark_reference_dt_s") is not None
            or len(state["maxwell_rollback_tags"]) != 40
        ):
            raise ValueError("Unexpected transient or rollback settings")
        state.update(
            convergence_tolerance=PROFILE["tolerance"],
            convergence_max_iterations=PROFILE["max_iterations"],
        )
        kwargs["max_depth"] = PROFILE["max_depth"]
        return h.shared_advance(ops, dt, **kwargs)

    def receipt(path, data, **kwargs):
        if path.name in ("Progress.json", "Native_Assembly_And_Gravity.json"):
            data = dict(data, step_trial=trial, engineering_acceptance="RESEARCH_ONLY")
        return save(path, data, **kwargs)

    try:
        d._configure_nonlinear_transient = configure
        d._rebuild_transient_after_rejection = retry
        d._advance_nonlinear_interval = integrate
        d.rec.kobe_step_targets = targets
        d.atomic_json = receipt
        yield
    finally:
        d._configure_nonlinear_transient = config
        d._rebuild_transient_after_rejection = rebuild
        d._advance_nonlinear_interval = advance
        d.rec.kobe_step_targets = original_targets
        d.atomic_json = save


def commit_gib():
    """Windows system commit headroom, distinct from currently available physical RAM."""
    import ctypes
    from ctypes import wintypes

    class Performance(ctypes.Structure):
        _fields_ = (
            [("cb", wintypes.DWORD)]
            + [
                (name, ctypes.c_size_t)
                for name in "total limit peak physical available cache kernel paged nonpaged page_size".split()
            ]
            + [(name, wintypes.DWORD) for name in ("handles", "processes", "threads")]
        )

    info = Performance()
    info.cb = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.cb):
        raise ctypes.WinError()
    return (info.limit - info.total) * info.page_size / 2**30


def alongside_ready(available, headroom, capacity):
    # Based on the local 9.3 GiB peak private allocation. No OS setting changes.
    return available >= 1.5 and headroom >= 10.5 and capacity >= 24


def storage_gib():
    from shutil import disk_usage

    return disk_usage(Path.cwd()).free / 2**30


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axis", choices=("XY", "YX"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--alongside",
        action="store_true",
        help="Use the measured Windows commit check alongside the reference jobs",
    )
    args = parser.parse_args()
    here = Path.cwd().resolve()
    folder = here / DEST / args.axis
    h, proof, demand = load_runtime(here)
    trial = dict(PROFILE, trial_sha256=digest(Path(__file__)), baseline="SharedPair")
    recorder = direct_recorder(h, trial)
    if args.check:
        case = h.edge_case("M6")
        (motion,) = [
            row for row in h.driver.linked_gui_pairs(case) if row["pair_id"] == "Kobe"
        ]
        pair, _, steps = h._trial_motion(
            Path(motion["x_path"]), Path(motion["y_path"]), TARGET, args.axis
        )
        if (
            steps != 4094
            or pair != proof["motion"]
            or case.model_sha256 != proof["model_sha256"]
        ):
            raise ValueError("Different Kobe source or assembly")
        print(
            json.dumps(
                dict(
                    status="INPUTS VERIFIED",
                    axis=args.axis,
                    trial=trial,
                    model=case.model_sha256,
                )
            )
        )
        return

    import psutil

    ram = psutil.virtual_memory().available / 2**30
    ready = (
        alongside_ready(ram, commit_gib(), storage_gib())
        if args.alongside
        else ram >= 10
    )
    if folder.exists() or folder.resolve() != folder or not ready:
        raise RuntimeError(
            "Trial folder already used, redirected or insufficient available RAM"
        )

    if args.alongside:
        trial.update(
            alongside=True,
            available_at_launch_gib=ram,
            commit_free_at_launch_gib=commit_gib(),
        )

    def checked_build(*a, **kw):
        result = h.build(*a, edge=True, **kw)
        same_model(result[7], proof, args.axis)
        return result

    with controls(h, trial):
        h.driver.run(
            folder,
            args.axis,
            target=TARGET,
            gauge_start_s=0.0,
            layout="M6",
            layout_demand=demand,
            builder=checked_build,
            gravity_check=h.gravity_check,
            recorder_type=recorder,
        )


if __name__ == "__main__":
    main()
