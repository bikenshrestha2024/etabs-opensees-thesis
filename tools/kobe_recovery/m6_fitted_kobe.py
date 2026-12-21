"""Fresh-domain Kobe verification with two native convergence criteria.

[REF m6_fitted_kobe.py.md] Use from One_Metre with the pinned builder.
"""

import argparse
import csv
import math
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from . import m6_direct_trial as direct
from . import m6_fitted_sections as sections

ROOT = Path("Fitted_Kobe")
DT = 0.01
DISP = 1e-8
RHS = 0.01
DUAL = "NormDispAndUnbalance"


def check_norms(values, iterations, limit, tolerance, rhs):
    """Check both native norm arrays. A finish code alone is insufficient."""
    if not 0 < iterations <= limit or len(values) != 2 * limit:
        raise ValueError("Unexpected dual-test output")
    dx, residual = values[iterations - 1], values[limit + iterations - 1]
    if not (0 <= dx <= tolerance and 0 <= residual <= rhs):
        raise ValueError("Accepted increment failed its dual convergence test")
    return dx, residual


class DualTest:
    """Retain native rollback, algorithm and step handling. Augment every displacement test."""

    def __init__(self, ops, stream, rhs):
        self.ops, self.stream, self.rhs = ops, stream, rhs
        self.log = csv.writer(stream)
        self.log.writerow(
            [
                "from_s",
                "dt_s",
                "method",
                "result",
                "iterations",
                "solve_s",
                "correction_norm",
                "mixed_rhs_norm",
                "max_iterations",
                "rhs_limit",
            ]
        )
        self.limit = None
        self.method = None

    def __getattr__(self, key):
        return getattr(self.ops, key)

    def test(self, name, tol, limit, flag):
        if name != "NormDispIncr" or flag or tol != DISP:
            raise ValueError("Unexpected or relaxed baseline test")
        self.limit = limit
        self.ops.test(DUAL, DISP, self.rhs, limit, 0)

    def algorithm(self, method):
        self.method = method
        self.ops.algorithm(method)

    def analyze(self, count, dt):
        if self.limit is None or self.method is None or count != 1:
            raise ValueError("Missing convergence setup")
        t, start = self.ops.getTime(), perf_counter()
        code = self.ops.analyze(count, dt)
        elapsed = perf_counter() - start
        n = self.ops.testIter()
        norms = self.ops.testNorm()
        measured = (
            (norms[n - 1], norms[self.limit + n - 1])
            if (0 < n <= self.limit and len(norms) == 2 * self.limit)
            else ("", "")
        )
        self.log.writerow(
            [t, dt, self.method, code, n, elapsed, *measured, self.limit, self.rhs]
        )
        self.stream.flush()
        if code == 0:
            check_norms(norms, n, self.limit, DISP, self.rhs)
        self.limit = self.method = None
        return code


def check_equilibrium(gauge, rhs):
    totals = []
    for quantity in ("force_kN", "moment_kNm"):
        value = gauge["ASSEMBLED_EQUILIBRIUM/0/l2_" + quantity]
        if not 0 <= value <= rhs:
            raise ValueError("Free-equation residual outside the trial limit")
        totals.append(value)
    if math.hypot(*totals) > rhs * (1 + 1e-9) or any(
        gauge["ASSEMBLED_EQUILIBRIUM/0/" + key] != 0
        for key in (
            "unclassified_equation_count",
            "ambiguous_equation_count",
            "node_equation_query_failures",
        )
    ):
        raise ValueError("Incomplete or unbalanced free equations")


def run(axis, reference=False, check=False, *, sensitivity45=False):
    here = Path.cwd().resolve()
    h, proof, demand = direct.load_runtime(here)
    props, materials, evidence = sections.preflight(
        h, axis, proof, sensitivity45=sensitivity45
    )
    d = h.driver
    variant = ("Primary", "Half") if sensitivity45 else ("Cube", "CubeHalf")
    path = here / ROOT / variant[int(reference)]
    folder = path / axis
    trial = {
        "test": DUAL,
        "tolerance": DISP,
        "mixed_rhs_limit": RHS / 10 if reference else RHS,
        "algorithm": "Newton" if reference else "ModifiedNewton",
        "dt_s": DT / 2 if reference else DT,
        "max_depth": 7,
        "max_iterations": 12,
        "coupons": evidence,
        "assignment": sections.REFERENCE_CARD,
        "source": digest_sources(),
        "software": h.ops.version(),
        "basis": (
            "Sensitivity only. 45 MPa web with 36 MPa confinement basis."
            if sensitivity45
            else "M45 cube. Assumed cylinder ratio 0.8 for web and confinement. Research only."
        ),
        "wall_concrete": materials["wall_concrete"],
        "cylinder_factor": None if sensitivity45 else 0.8,
        "trial_type": "FITTED_WALL_RESEARCH",
        "scope": "M6",
    }
    recorder = direct.direct_recorder(h, trial)
    if check:
        print(
            axis,
            trial["algorithm"],
            len(evidence),
            "coupon checks",
            evidence[0]["peak_mpa"],
            flush=True,
        )
        return
    import psutil

    if (
        path.resolve() != path
        or folder.exists()
        or folder.is_symlink()
        or not direct.alongside_ready(
            psutil.virtual_memory().available / 2**30,
            direct.commit_gib(),
            direct.storage_gib(),
        )
    ):
        raise RuntimeError("Check output identity, free RAM, commit and disk space")
    path.mkdir(parents=True, exist_ok=True)
    save = d.atomic_json
    rhs = trial["mixed_rhs_limit"]

    def checked(*args, **kwargs):
        save(folder / "Trial.json", trial)
        with sections.fitted(h, props, materials, evidence):
            result = h.build(*args, edge=True, **kwargs)
        scope = result[7]
        direct.same_model(scope, proof, axis)
        if direct.digest(folder / sections.audit.GENERIC) != sections.REFERENCE_CARD:
            raise ValueError("Staged assignment has changed")
        scope.update(
            wall_control=trial["trial_type"],
            wall_card_sha256=trial["assignment"],
            fitted_trial_sha256=direct.digest(folder / "Trial.json"),
            recovery_policy="Dual convergence, bounded halving, native rollback",
        )
        return result

    def persist(file, data, **kwargs):
        if file.name == "Progress.json" and data.get("status") == "DYNAMIC":
            check_equilibrium(data["gauge"], rhs)
        return save(file, data, **kwargs)

    def integrate(ops, dt, **kwargs):
        if ops is not h.ops or abs(dt - trial["dt_s"]) > 1e-9:
            raise ValueError("Changed prescribed step clock")
        state = kwargs["diagnostics"]
        if (
            state.get("final_relaxed_tolerance") is not None
            or len(state["maxwell_rollback_tags"]) != 40
        ):
            raise ValueError("Different rollback or tolerance policy")
        state.update(
            convergence_tolerance=DISP,
            convergence_max_iterations=trial["max_iterations"],
            primary_algorithm=trial["algorithm"],
        )
        kwargs["max_depth"] = trial["max_depth"]
        return h.shared_advance(dual, dt, **kwargs)

    def targets(step, *, refine_at_s=None):
        (end,) = direct.targets(step, refine_at_s=refine_at_s)
        return (end - DT / 2, end) if reference else (end,)

    with (
        path.joinpath(axis + "_attempts.csv").open("x", newline="") as stream,
        patch.object(d, "_advance_nonlinear_interval", integrate),
        patch.object(d.rec, "kobe_step_targets", targets),
        patch.object(d, "atomic_json", persist),
    ):
        dual = DualTest(h.ops, stream, rhs)
        d.run(
            folder,
            axis,
            target=direct.TARGET,
            gauge_start_s=0.0,
            layout="M6",
            layout_demand=demand,
            builder=checked,
            gravity_check=h.gravity_check,
            recorder_type=recorder,
        )


def digest_sources():
    from . import m6_cube_wall, m6_wall_law_calibration

    return {
        Path(p).name: direct.digest(Path(p))
        for p in (
            __file__,
            sections.__file__,
            direct.__file__,
            sections.walls.__file__,
            m6_cube_wall.__file__,
            m6_wall_law_calibration.__file__,
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axis", choices=["XY", "YX"])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--reference", action="store_true")
    parser.add_argument(
        "--sensitivity45",
        action="store_true",
        help="Reproduce the earlier unconverted 45 MPa web sensitivity",
    )
    args = parser.parse_args()
    run(args.axis, args.reference, args.check, sensitivity45=args.sensitivity45)
