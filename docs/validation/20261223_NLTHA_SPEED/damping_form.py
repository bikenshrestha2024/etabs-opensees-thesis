"""Time the usual and the faster damping form in turn, ten steps each, on one saved nonlinear building run.

python docs/validation/20261223_NLTHA_SPEED/damping_form.py SAVED_RUN NEW_FOLDER [--seconds 1]

SAVED_RUN holds Inputs.json and Nonlinear_RC_Config.json. The saved run is not changed. Both forms are timed in the
same process, so other programs slow them alike. Loading the model and gravity take about two minutes first.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import statistics
import time

BLOCK = 10


def prepare(run, out, seconds):
    """The configuration of the saved run with a new folder and a short record, and its model switches."""
    from components.model import beam_axial_release

    config = json.loads((run / "Nonlinear_RC_Config.json").read_bytes())
    plan = json.loads((run / "Inputs.json").read_bytes())["plan"]
    config.update(output_dir=str(out / "run"), duration_s=seconds)
    os.environ.update({beam_axial_release.SETTING: repr(plan.get("beam_axial", beam_axial_release.HELD))},
                      OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                      OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",
                      OPENSEES_CONFINE_ALL_WALL_ENDS="1" if plan["wall_boundaries"] == "ALL_ENDS" else "",
                      OPENSEES_LINTEL_HINGE_STIFFNESS=f"{plan['hinge_stiffness']:g}",
                      OPENSEES_LINTEL_BEAM_HINGE="TBI" if plan["coupling_beams"] == "HINGE" else "",
                      OPENSEES_LINTEL_DEMAND_JSON=str(run / "Coupling_Beam_Strength.json") if plan["coupling_beams"] == "HINGE" else "")
    return config


def summary(rows):
    """Median seconds per step of each form and iteration count. The first step of a block is left out."""
    out = []
    for iterations in sorted({r["iterations"] for r in rows}):
        for form in ("usual", "faster"):
            some = [r["seconds"] for r in rows if (r["iterations"], r["form"]) == (iterations, form) and not r["first"]]
            if some:
                out.append((iterations, form, len(some), statistics.median(some)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seconds", type=float, default=1.0)
    args = parser.parse_args()
    import openseespy.opensees as ops
    from components.nonlinear_time_history import batch_execution, building_exploratory, damping_regions

    batch_execution.use_fast_cores(os.getpid())
    (args.out / "run").mkdir(parents=True)
    config, kept, rows = prepare(args.run, args.out, args.seconds), {}, []
    analyze, choose = ops.analyze, damping_regions._use_constant_matrices

    def remember(solver, structural, alpha_m, beta_k, shells):
        kept.update(tags=structural, alpha=alpha_m, beta=beta_k, shells=set(shells))
        return choose(solver, structural, alpha_m, beta_k, shells)

    def switch(faster):
        a, b = kept["alpha"], kept["beta"]
        for tag in kept["tags"]:
            factors = (a, 0., 0., b) if not faster else (0., 0., b, 0.) if tag in kept["shells"] else (0., 0., 0., b)
            ops.setElementRayleighDampingFactors(tag, *factors)

    def timed(count, *step):
        if not kept or not step:
            return analyze(count, *step)
        at, faster = len(rows), len(rows) // BLOCK % 2 == 1
        if rows:        # the step before ends here, so its time includes the recording of the response
            rows[-1]["seconds"] = time.perf_counter() - kept["start"]
        if at % BLOCK == 0:
            switch(faster)
        kept["start"] = time.perf_counter()
        code = analyze(count, *step)
        rows.append(dict(form="faster" if faster else "usual", first=at % BLOCK == 0, iterations=ops.testIter(), seconds=time.perf_counter() - kept["start"]))
        return code

    ops.analyze, damping_regions._use_constant_matrices = timed, remember
    try:
        building_exploratory.run(config)
    finally:
        ops.analyze, damping_regions._use_constant_matrices = analyze, choose
        with (args.out / "steps.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, ("form", "first", "iterations", "seconds"))
            writer.writeheader()
            writer.writerows(rows)
        for iterations, form, count, seconds in summary(rows):
            print(f"{iterations} iterations, {form} form: {seconds:.3f} s per step (median of {count})")


if __name__ == "__main__":
    main()
