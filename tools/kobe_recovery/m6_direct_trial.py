"""Separate full-model M6 integration trial. Run in its own OpenSeesPy process."""

import argparse
import hashlib
import json
import math
import os
import sys
from contextlib import contextmanager
from pathlib import Path

PROFILE = {
    "dt_s": 0.01,
    "tolerance": 1e-7,
    "max_iterations": 24,
    "test": "NormDispIncr",
    "max_depth": 7,
    "algorithm": "Newton",
    "adaptive_halving": True,
    "forced_microsteps": False,
}
TARGET = 40.94
HOME = Path("M6_Edge_Kobe/Load_Path")
DEST = HOME / "Step_Trials/Direct"
EARLY_DEST = DEST.with_name("EarlyCutback")
FULL_STEP_LIMIT = 8
SEVEN_DEST = DEST.with_name("SevenCutback")
SEVEN_LIMIT = 7
GUARDED_DEST = DEST.with_name("GuardedCutback")
GUARDED_LIMIT = 10
CARRY_DEST = DEST.with_name("CarryHalves")
PLANNED_DEST = DEST.with_name("GuardedPlan")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def direct_recorder(h, trial):
    """Extend the pinned gauges for new trials without editing the shared builder."""
    if __package__:
        from . import m6_member_history as members
        from . import m6_opening_history as openings
    else:
        import m6_member_history as members
        import m6_opening_history as openings

    source = Path(__file__).resolve().with_name("m6_opening_history.py")
    if Path(openings.__file__).resolve() != source:
        raise ValueError("Unexpected opening recorder source")
    member_source = source.with_name("m6_member_history.py")
    if Path(members.__file__).resolve() != member_source:
        raise ValueError("Unexpected member recorder source")
    trial.update(
        member_history_file=members.HISTORY_FILE,
        member_index_file=members.INDEX_FILE,
        member_recorder_sha256=digest(member_source),
        opening_recorder_sha256=digest(source),
        opening_history_file=openings.HISTORY_FILE,
    )

    class DirectGridRecorder(h.GridRecorder):
        def __init__(self, ops, attempt, *args, **kwargs):
            if digest(source) != trial["opening_recorder_sha256"]:
                raise ValueError("Changed opening recorder source")
            if digest(member_source) != trial["member_recorder_sha256"]:
                raise ValueError("Changed member recorder source")
            super().__init__(ops, attempt, *args, **kwargs)
            if getattr(self, "opening_history", None) is not None:
                raise ValueError("Base recorder already records opening histories")
            mapping = read(attempt / "model" / h.MAP_FILE)
            self._direct_openings = openings.OpeningHistory(
                ops, attempt, mapping, with_tangent=True
            )

            self._direct_members = members.MemberHistory(ops, attempt, mapping)

        def record(self, time_s):
            if not math.isfinite(time_s) or time_s <= self._direct_openings.clock:
                raise ValueError("Direct opening history clock")
            super().record(time_s)
            self._direct_openings.record(time_s)
            self._direct_members.record(time_s)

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
    if read(demand.parent / "Verified.json") != {
        "layout": "M6",
        "demand": digest(demand),
    }:
        raise ValueError("Unverified shared-node demand")
    return h, proof, demand


@contextmanager
def controls(h, trial, *, grid=None):
    """Override only the transient policy in this single-use child, then restore it."""
    carry = trial.get("carry_halves", False)
    split_next = False
    if carry and (
        grid is not None or trial.get("full_step_max_iterations") != GUARDED_LIMIT
    ):
        raise ValueError(
            "Carry requires the separate guarded trial without a prior grid"
        )
    if (grid is not None) != ("planned_grid" in trial):
        raise ValueError("Expected the declared M6 grid")
    planned = (
        grid is not None and trial.get("full_step_max_iterations") == GUARDED_LIMIT
    )
    if ("plan_policy" in trial) != planned:
        raise ValueError("Missing or unexpected guarded plan declaration")
    if planned:
        if __package__:
            from .m6_substep_plan import verify_guarded
        else:
            from m6_substep_plan import verify_guarded
        verify_guarded(trial, trial["planned_grid"]["axis"], grid)
    if grid is not None or carry:
        if __package__:
            from .m6_substep_plan import advance as advance_plan
        else:
            from m6_substep_plan import advance as advance_plan
        if (
            not carry
            and not planned
            and (not grid or trial.get("full_step_max_iterations") != FULL_STEP_LIMIT)
        ):
            raise ValueError("Missing M6 subdivision plan or early cutback policy")
    d = h.driver
    config = d._configure_nonlinear_transient
    rebuild = d._rebuild_transient_after_rejection
    advance = d._advance_nonlinear_interval
    original_targets = d.rec.kobe_step_targets
    save = d.atomic_json

    def settings(kwargs):
        if kwargs != {
            "tolerance": 1e-8,
            "max_iterations": 48,
            "linear_solver": "UmfPack",
        }:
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
        nonlocal split_next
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
        if "full_step_max_iterations" not in trial:
            return h.shared_advance(ops, dt, **kwargs)

        reject = kwargs.get("on_reject")
        if (
            trial["full_step_max_iterations"]
            not in (SEVEN_LIMIT, FULL_STEP_LIMIT, GUARDED_LIMIT)
            or not callable(reject)
            or kwargs.get("depth", 0) != 0
            or state.get("recovery_strategy") != "LINE_SEARCH_ON_SUBDIVISION"
        ):
            raise ValueError("Unexpected early cutback policy or missing rebuild")

        if grid is not None or carry:
            start = float(ops.getTime())
            tick = round(100 * start)
            if abs(start - tick / 100) > 1e-9:
                raise ValueError("M6 plan expected a source clock")
            if carry and split_next:
                # A rejected coarse interval already paid for a rebuild. On the next
                # interval, try the same two halves first. Only repeat this choice
                # when one of those halves itself needed a smaller accepted step.
                count = advance_plan(h.shared_advance, ops, dt, kwargs, (1, 1))
                split_next = count > 2
                state["carried_intervals"] = state.get("carried_intervals", 0) + 1
                return count
            if grid is not None and tick + 1 in grid:
                return advance_plan(h.shared_advance, ops, dt, kwargs, grid[tick + 1])

        # The pinned solver snapshots the limit once per depth. Restore the
        # recovery budget BEFORE the native rebuild and both recursive halves.
        def rebuild_for_recovery():
            state["convergence_max_iterations"] = PROFILE["max_iterations"]
            return reject()

        kwargs["on_reject"] = rebuild_for_recovery
        state["convergence_max_iterations"] = trial["full_step_max_iterations"]
        try:
            count = h.shared_advance(ops, dt, **kwargs)
            split_next = carry and count > 1
            return count
        finally:
            state["convergence_max_iterations"] = PROFILE["max_iterations"]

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
                for name in [
                    "total",
                    "limit",
                    "peak",
                    "physical",
                    "available",
                    "cache",
                    "kernel",
                    "paged",
                    "nonpaged",
                    "page_size",
                ]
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
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument(
        "--seven-cutback",
        action="store_true",
        help="Separate future study with 7 iterations per 10 ms attempt and 24 on subdivisions",
    )
    policy.add_argument(
        "--early-cutback",
        action="store_true",
        help="Separate research run with 8 iterations at 10 ms and 24 on subdivisions",
    )
    policy.add_argument(
        "--guarded-cutback",
        action="store_true",
        help="Separate research run with 10 iterations at 10 ms and 24 on subdivisions",
    )
    policy.add_argument(
        "--alongside",
        action="store_true",
        help="Use the measured Windows commit check alongside the reference jobs",
    )
    parser.add_argument(
        "--carry-halves",
        action="store_true",
        help="With --guarded-cutback, begin the interval after a cutback with two 5 ms steps",
    )
    parser.add_argument(
        "--reuse-through",
        type=float,
        metavar="SECONDS",
        help="Start previously cut intervals with their measured Direct step sizes",
    )
    args = parser.parse_args()
    if args.reuse_through is not None and (
        args.carry_halves or not (args.early_cutback or args.guarded_cutback)
    ):
        parser.error(
            "--reuse-through requires --early-cutback or --guarded-cutback without --carry-halves"
        )
    if args.carry_halves and not args.guarded_cutback:
        parser.error("--carry-halves requires --guarded-cutback")
    here = Path.cwd().resolve()
    dest = (
        GUARDED_DEST
        if args.guarded_cutback
        else (EARLY_DEST if args.early_cutback else DEST)
    )
    if args.seven_cutback:
        dest = SEVEN_DEST
    if args.carry_halves:
        dest = CARRY_DEST
    if args.guarded_cutback and args.reuse_through is not None:
        dest = PLANNED_DEST
    folder = here / dest / args.axis
    h, proof, demand = load_runtime(here)
    trial = dict(PROFILE, trial_sha256=digest(Path(__file__)), baseline="SharedPair")
    if args.seven_cutback:
        trial["full_step_max_iterations"] = SEVEN_LIMIT
        trial["effective_integration"] = (
            "SevenCutback. Newton first at 10 ms. Each full-step attempt allows 7 iterations, "
            "including same-size retries. Subdivisions start with NewtonLineSearch, 24 iterations "
            "per attempt through depth 7. No planned splits."
        )
        reservation = folder.parent / "Start.json"
        if reservation.exists():
            start = read(reservation)
            if (
                start["trial"] != trial["trial_sha256"]
                or start["profile"]
                != {**PROFILE, "full_step_max_iterations": SEVEN_LIMIT}
                or start["alongside"] is not False
                or start["reuse_through"] is not None
                or "planned_grids" in start
            ):
                raise ValueError("Changed SevenCutback reservation")
    elif args.early_cutback:
        trial["full_step_max_iterations"] = FULL_STEP_LIMIT
    elif args.guarded_cutback:
        trial["full_step_max_iterations"] = GUARDED_LIMIT
        if args.carry_halves:
            trial["carry_halves"] = True
    grid = None
    if args.reuse_through is not None:
        if __package__:
            from .m6_committed_summary import summary
            from .m6_substep_plan import (
                PLAN_POLICY,
                guarded_schedule,
                schedule,
                verify_guarded,
            )
        else:
            from m6_committed_summary import summary
            from m6_substep_plan import (
                PLAN_POLICY,
                guarded_schedule,
                schedule,
                verify_guarded,
            )
        reference = here / DEST / args.axis
        same_model(
            read(reference / "Native_Assembly_And_Gravity.json")["scope"],
            proof,
            args.axis,
        )
        if dest == PLANNED_DEST:
            grid, trial["planned_grid"] = guarded_schedule(
                reference, args.axis, args.reuse_through
            )
            trial["plan_policy"] = PLAN_POLICY
            trial["effective_integration"] = (
                "Fresh 10 ms Newton attempts allow 10 iterations. Planned leaves start "
                "at their recorded depth with NewtonLineSearch and 24 iterations. "
                "Depth limit 7. RECOVERY includes planned subdivisions. "
                "Only the rejection journal counts failed attempts."
            )
            verify_guarded(trial, args.axis, grid)
            reservation = folder.parent / "Start.json"
            if reservation.exists():
                start = read(reservation)
                if (
                    start["planned_grids"][args.axis] != trial["planned_grid"]
                    or start["trial"] != trial["trial_sha256"]
                    or start["reuse_through"][("XY", "YX").index(args.axis)]
                    != args.reuse_through
                    or start["profile"]
                    != {
                        **PROFILE,
                        "full_step_max_iterations": GUARDED_LIMIT,
                        "plan_policy": PLAN_POLICY,
                    }
                ):
                    raise ValueError("Changed GuardedPlan reservation or reference")
        else:
            grid, trial["planned_grid"] = schedule(
                reference, args.axis, args.reuse_through
            )
        report = summary(reference, args.reuse_through)
        if (
            report["incomplete_tail"]
            or abs(report["end_s"] - args.reuse_through) > 1e-9
        ):
            raise ValueError("Incomplete M6 reference response")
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
                {
                    "status": "INPUTS VERIFIED",
                    "axis": args.axis,
                    "trial": trial,
                    "model": case.model_sha256,
                }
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
    if "full_step_max_iterations" in trial:
        ready = ready and alongside_ready(ram, commit_gib(), storage_gib())
    if folder.exists() or folder.resolve() != folder or not ready:
        raise RuntimeError(
            "Trial folder already used, redirected or insufficient RAM, commit or disk space"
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

    with controls(h, trial, grid=grid):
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
