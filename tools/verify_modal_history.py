"""Check the modal time history against a direct integration of the whole elastic building.

[REF docs/source/components/linear_time_history/modal_history.py.md]

Both solve the first seconds of one registered pair with the same Rayleigh damping: ``modal_history.py`` with the retained
modes and the static response of the truncated ones, OpenSees with every degree of freedom (Newmark average acceleration).
The direct run uses ``StepRecorder``, so the check covers the recorder of a running analysis as well.

    python tools/verify_modal_history.py --model-folder PROJECT --mrsm-dir MRSM_OUTPUT --output-dir OUT --event Kobe --seconds 8
    python tools/verify_modal_history.py --sensitivity --mrsm-dir MRSM_OUTPUT --output-dir OUT
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.linear_time_history import modal_history as modal  # noqa: E402
from components.shared.component_history import StepRecorder  # noqa: E402


def direct(folder, record, order, seconds, dt, damping, periods, output_dir, state="ULS"):
    """Direct integration of the assembled elastic model with ``StepRecorder``; return the recorder and its timings.

    [REF OpenSees 'integrator Newmark', 'algorithm Linear -factorOnce' and 'rayleigh' commands]
    """
    os.environ.update(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32",
                      OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED")
    import openseespy.opensees as ops
    from OpenSees_Complete_Export_V118 import build_complete_model
    from OpenSees_Step13_Analysis_Basis_V115 import rayleigh_coefficients
    folder = Path(folder)
    built = build_complete_model(folder, mode="elastic", preload=True, limit_state=state)
    data = json.loads((folder / "OpenSees_Complete_Model_Data_V118.json").read_text(encoding="utf-8-sig"))
    config = json.loads((folder / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8-sig"))
    from components.model.support_case_contract import solver_reaction_support_tags
    supports = solver_reaction_support_tags(built, "PHYSICAL_32")
    ops.loadConst("-time", 0.0)
    recorder = StepRecorder(ops, data, output_dir, f"{state}_DIRECT", roles=config.get("display_member_roles"),
                            support_nodes=supports, joint_states=False, case="DIRECT", state=state, method="LTHA_DIRECT",
                            basis="ELASTIC_CHANGE_FROM_GRAVITY", model_sha256=None)
    alpha, beta = rayleigh_coefficients(periods[0], periods[1], damping)
    ops.rayleigh(alpha, 0.0, 0.0, beta)
    ground = np.column_stack([modal.refine(record["a"][k], record["dt"], dt)[0] for k in order])
    for direction in (1, 2):
        ops.timeSeries("Path", direction, "-dt", dt, "-values", *ground[:, direction - 1].tolist())
        ops.pattern("UniformExcitation", direction, direction, "-accel", direction)
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("SparseGeneral", "-piv")
    ops.algorithm("Linear", "-factorOnce")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")
    steps, solve, start = int(round(seconds / dt)), 0.0, time.perf_counter()
    recorder.step(ground[0])
    for k in range(1, steps + 1):
        tick = time.perf_counter()
        if ops.analyze(1, dt) != 0:
            raise RuntimeError(f"Direct step {k} failed")
        solve += time.perf_counter() - tick
        recorder.step(ground[k])
        if k % 100 == 0:
            print(f"[DIRECT] {k}/{steps} steps, solve {solve:.1f} s, total {time.perf_counter() - start:.1f} s", flush=True)
    recorder.history.close()
    return recorder, dict(steps=steps, solve_s=solve, total_s=time.perf_counter() - start)


def compare(layout, direct_tracker, modal_tracker):
    """Largest and typical peak difference of every channel, relative to the largest direct peak of that channel.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    rows = []
    for name, t in layout.items():
        a, b = direct_tracker.absolute(name), modal_tracker.absolute(name)
        for k, channel in enumerate(t["channels"]):
            top = float(a[:, k].max())
            if top <= 1e-9:
                continue
            error, big = b[:, k] - a[:, k], a[:, k] > 0.2 * top
            rows.append(dict(table=name, channel=channel, direct_peak=top, modal_peak=float(b[:, k].max()),
                             worst_difference_percent=float(100 * np.abs(error).max() / top),
                             mean_ratio_large_rows=float((b[big, k] / a[big, k]).mean()),
                             worst_ratio_large_rows=float((b[big, k] / a[big, k])[np.abs(b[big, k] / a[big, k] - 1).argmax()])))
    return rows


VARIANTS = (  # label, options of ``run_suite``; the first one is the reference
    ("30 modes, static correction, 5 % in every mode, step 0.01 s or that of the record", {}),
    ("no static correction", dict(static_correction=False)),
    ("20 modes", dict(modes=20)), ("12 modes", dict(modes=12)), ("9 modes", dict(modes=9)), ("6 modes", dict(modes=6)),
    ("6 modes, no static correction", dict(modes=6, static_correction=False)),
    ("step 0.02 s at most", dict(max_step_s=0.02)), ("step 0.0025 s at most", dict(max_step_s=0.0025)),
    ("Rayleigh damping, 5 % at modes 1 and 9", "rayleigh"),
    ("damping 2.5 %", dict(damping=0.025)), ("damping 3 %", dict(damping=0.03)), ("damping 4 %", dict(damping=0.04)))
CHECKED = (("storey_family", "Fx_kN"), ("storey_family", "Fy_kN"), ("storey", "drift_X"), ("storey", "drift_Y"), ("coupling_beam", "V_mid_kN"),
           ("coupling_beam", "rotation_rate_rad_per_s"), ("brace", "N_kN"), ("brace", "axial_velocity_m_per_s"), ("pier", "N_kN"),
           ("pier", "M_X_kNm"), ("member", "N_kN"), ("member", "My_i_kNm"), ("support", "Fz_kN"), ("storey", "total_accel_X_m_s2"))


def sensitivity(mrsm_dir, output_dir, events=None):
    """Suite values of the modal history for every variant relative to the first; write ``Modal_History_Sensitivity.csv``.

    A cell is the largest change of a channel over all its rows, in percent of the largest reference value of the channel.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    import csv
    import tempfile
    model = modal.ModalModel(mrsm_dir)
    periods = (float(2 * np.pi / model.omega[0]), float(2 * np.pi / model.omega[8]))
    records, reference, rows = modal.registered_records(events=events), None, []
    for label, options in VARIANTS:
        options = dict(rayleigh_periods=periods) if options == "rayleigh" else options
        with tempfile.TemporaryDirectory() as folder:
            tick = time.perf_counter()
            result = modal.run_suite(mrsm_dir, folder, records=records, case_tables=False, progress=lambda text: None, **options)
            elapsed = time.perf_counter() - tick
        values = {(n, c): result["chosen"][n][:, result["layout"][n]["channels"].index(c)] for n, c in CHECKED}
        reference = reference or values
        rows.append(dict(variant=label, wall_time_s=round(elapsed, 1), **{
            f"{n}.{c}": 100.0 * float((v - reference[n, c])[np.abs(v - reference[n, c]).argmax()]) / float(reference[n, c].max())
            for (n, c), v in values.items()}))
        print(label, {k: round(v, 3) for k, v in rows[-1].items() if k != "variant"}, flush=True)
    path = Path(output_dir) / "Modal_History_Sensitivity.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: f"{v:.4g}" if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    return path


def main(argv=None):
    """Run both solutions and write ``Modal_History_Verification.json`` and ``.csv``, or the sensitivity table.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model-folder", help="Assembled project, for the direct integration")
    parser.add_argument("--sensitivity", action="store_true", help="Modes, step, damping and static correction of the suite instead")
    parser.add_argument("--mrsm-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--event", default="Kobe")
    parser.add_argument("--orientation", choices=("XY", "YX"), default="XY")
    parser.add_argument("--seconds", type=float, default=8.0)
    parser.add_argument("--dt", type=float, default=0.01)
    parser.add_argument("--damping", type=float, default=0.05)
    options = parser.parse_args(argv)
    out = Path(options.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    if options.sensitivity:
        return sensitivity(options.mrsm_dir, out)
    if not options.model_folder:
        parser.error("--model-folder is needed for the direct integration")
    order = (0, 1) if options.orientation == "XY" else (1, 0)
    record = modal.registered_records(events=[options.event])[0]
    model = modal.ModalModel(options.mrsm_dir)
    periods = (float(2 * np.pi / model.omega[0]), float(2 * np.pi / model.omega[8]))
    recorder, timing = direct(options.model_folder, record, order, options.seconds, options.dt, options.damping, periods, out)
    steps = timing["steps"] + 1
    ratios = modal.rayleigh_ratios(model.omega, options.damping, *periods)
    fine = [modal.refine(record["a"][k], record["dt"], options.dt)[0][:steps] for k in order]
    results = {}
    for label, use_static in (("with_static_correction", True), ("modes_only", False)):
        model.static_correction = use_static
        tracker, _ = modal.run_case(model, [modal.oscillators(model.omega, ratios, a, options.dt) for a in fine],
                                    np.column_stack(fine), options.dt)
        layout = {name: t for name, t in model.layout.items() if name in recorder.layout and len(t["keys"]) == len(recorder.layout[name]["keys"])}
        results[label] = compare(layout, recorder.tracker, tracker)
    import csv
    path = out / "Modal_History_Verification.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=["variant", *results["modes_only"][0]])
        writer.writeheader()
        writer.writerows(dict(variant=label, **row) for label, rows in results.items() for row in rows)
    summary = dict(event=options.event, orientation=options.orientation, seconds=options.seconds, dt_s=options.dt,
                   rayleigh_damping=options.damping, rayleigh_periods_s=periods, modes=len(model.omega), timing=timing,
                   scope="Numerical comparison of two solvers of the same elastic model; not acceptance.")
    (out / "Modal_History_Verification.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    for label, rows in results.items():
        print(label)
        for row in rows:
            if row["table"] in ("support", "storey", "brace", "coupling_beam", "pier"):
                print("  {table:14s}{channel:24s} direct {direct_peak:12.5g} modal {modal_peak:12.5g} mean ratio {mean_ratio_large_rows:.4f} "
                      "worst {worst_ratio_large_rows:.4f}".format(**row))
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    main()
