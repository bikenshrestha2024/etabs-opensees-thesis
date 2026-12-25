"""Run one modal, response spectrum or linear history stage without opening its form.

[REF docs/source/components/model/headless_stage_runs.py.md]

Each function writes the same run folder, inputs, log and status that the main GUI writes, by calling the
same solver code. Results are solver output. They are not design acceptance.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

from components.shared.file_hashing import sha256_file

ROOT = Path(__file__).resolve().parents[2]
DATA, CONFIG = "OpenSees_Complete_Model_Data_V118.json", "OpenSees_Complete_Model_Config_V118.json"
LINEAR_MODEL = "OpenSees_Complete_Linear_Model.py"
STORY_NODES = "OpenSees_Complete_Story_Masters_V118.csv"
MODAL_RESULT = "NBC105_Modal_V111.json"
LTHA_RESULT = "NBC105_Linear_Time_History_Summary_V115.json"
SUPPORT, MASS, GRAVITY = "PHYSICAL_32", "SOURCE_DISTRIBUTED", "SEISMIC_SOURCE"


def _environment():
    from components.nonlinear_time_history.batch_execution import _native_worker_environment

    env = {**_native_worker_environment(), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT), env.get("PYTHONPATH"))))
    return env


def _child(arguments, log, cwd):
    """Run a solver process, copying its output to the log and to this process."""
    with Path(log).open("w", encoding="utf-8") as stream:
        process = subprocess.Popen([sys.executable, "-u", *map(str, arguments)], cwd=cwd, env=_environment(),
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                   errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for line in process.stdout:
            stream.write(line)
            stream.flush()
            print(line, end="", flush=True)
        code = process.wait()
    if code:
        raise RuntimeError(f"The solver process stopped with code {code}. See {log}")


def _tracked(run, work, message):
    """Keep the run manifest honest: RUNNING, then the final state."""
    from components.inputs.output_contract import record_case_status

    record_case_status(run, "RUNNING")
    try:
        result = work()
    except BaseException as error:
        record_case_status(run, "FAILED", message=str(error)[:500])
        raise
    record_case_status(run, "COMPLETED_SOLVER_ONLY", message=message)
    print("[OUTPUT]", run, flush=True)
    return result


def run_modal(folder, state, *, nmodes=40, solver="PythonSparse"):
    """Solve the modes after seismic gravity, as the Modal window does.

    [REF NBC105-2025 §7.3, printed pp. 40–41 and docs/source/components/model/headless_stage_runs.py.md]
    """
    from components.modal.gui_and_reports import (_export_plot_and_excel, _runner_source, bind_canonical_modal_result,
                                                  prepare_canonical_modal_run)

    model = Path(folder).resolve() / LINEAR_MODEL
    run = prepare_canonical_modal_run(model.parent, state, model)

    def work():
        output = run / "02_RESULTS"
        runner = run / "00_INPUT_SOURCE" / "_run_nbc105_modal_v111.py"
        runner.write_text(_runner_source(model, output, nmodes, solver, None, None, None, state, SUPPORT, MASS),
                          encoding="utf-8")
        _child([runner], run / "01_LOGS" / "NBC105_Modal_V111_run.log", model.parent)
        result = json.loads((output / MODAL_RESULT).read_text(encoding="utf-8"))
        for warning in _export_plot_and_excel(result, output, run_root=run) or ():
            print("[WARNING]", warning, flush=True)
        bind_canonical_modal_result(run, model, result)
        return result

    result = _tracked(run, work, "Eigenanalysis completed; physical equivalence unverified.")
    mass = {a: result[f"cumulative_U{a}_percent"] for a in "XY"}
    print(f"[RESULT] MODAL {state}: T1 {result['rows'][0]['period_s']:.3f} s · mass X {mass['X']:.1f}% Y {mass['Y']:.1f}% "
          f"in {len(result['rows'])} modes · " + ("90% reached" if min(mass.values()) >= 90 else "BELOW 90%, use more modes"),
          flush=True)
    return run, result


def run_mrsm(folder, state, site, periods, *, nmodes=40, independent_axes=False):
    """Run X and Y response spectrum cases, centred and with ±5 % eccentricity, as the MRSM window does.

    ``periods`` holds the adopted X and Y periods of NBC §5.1.3 from the static stage.
    [REF NBC105-2025 §§5.1.3, 5.6, 7.1 to 7.5, printed pp. 30, 37, 40–41 and docs/source/components/model/headless_stage_runs.py.md]
    """
    from components.inputs.output_contract import atomic_json, create_case_run
    from components.response_spectrum.model_analysis import validate_mrsm_case_output

    folder = Path(folder).resolve()
    digest = sha256_file(folder / DATA)
    config = {key: site[key] for key in ("soil", "Z", "I", "rmu", "omegau", "omegas")}
    config.update(limit_state=state, T1_X=periods["X"], T1_Y=periods["Y"], nmodes=nmodes, damping=.05,
                  support_case=SUPPORT, seismic_mass_policy=MASS, gravity_profile=GRAVITY)
    trial = json.loads((folder / CONFIG).read_bytes()).get("core_trial") or {}
    if trial.get("guided_header") or trial.get("compatibility_candidates"):
        config["share_modal_basis"] = not independent_axes
    run = create_case_run(folder, "MRSM", "MRSM_" + GRAVITY, state=state, model_sha256=digest, run_layout="STATE_RUN")

    def work():
        output, path = run / "02_RESULTS", run / "00_INPUT_SOURCE" / "MRSM_Config_V132.json"
        atomic_json(path, config)
        _child(["-c", "import json,sys;from components.response_spectrum.model_analysis import run_model_spectrum;"
                "run_model_spectrum(sys.argv[1],json.load(open(sys.argv[2],encoding='utf-8')),sys.argv[3])",
                folder, path, output], run / "01_LOGS" / "MRSM_Run_V132.log", ROOT)
        if sha256_file(folder / DATA) != digest:
            raise ValueError("The model changed while the response spectrum was running.")
        gate = validate_mrsm_case_output(output, state=state, expected_model_sha256=digest,
                                         expected_support_case=SUPPORT, expected_mass_policy=MASS)
        atomic_json(run / "06_REVIEW" / "SAVED_CASE_COMPLETENESS.json", gate)
        for suffix, section in ((".xlsx", "03_EXCEL"), (".png", "04_FIGURES"), (".pdf", "04_FIGURES")):
            for artifact in output.glob("*" + suffix):
                shutil.copy2(artifact, run / section / artifact.name)
        return json.loads((output / "MRSM_Results_V132.json").read_text(encoding="utf-8-sig"))

    result = _tracked(run, work, "Six saved MRSM cases found; physical equivalence unverified")
    from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio

    for axis in "XY":
        cases = {key: case for key, case in result.items() if key.startswith(axis)}
        drift, storey, key = max((row["design_drift_ratio"], row["story_number"], key)
                                 for key, case in cases.items() for row in case["stories"])
        print(f"[RESULT] MRSM {state} {axis}: V {cases[axis + '_E0']['scaled_modal_base_shear_kN']:,.0f} kN · drift "
              f"{100 * drift:.3f}% of {100 * drift_limit_ratio(state):.2f}% at Storey {storey} ({key})", flush=True)
    return run, result


def damping_modes(modal):
    """Mode 1 and the first mode by which both directions hold 90 % of the mass.

    [REF NBC105-2025 §§7.3, 8.1.1, printed pp. 40–42 and docs/source/components/model/headless_stage_runs.py.md]
    """
    reached = modal["first_mode_reaching_target"]
    if any(reached.get(axis) is None for axis in "XY"):
        raise ValueError("The modal run did not reach 90% mass in both directions. Run it with more modes.")
    count = {axis: int(reached[axis]) for axis in "XY"}
    period = {int(row["mode"]): float(row["period_s"]) for row in modal["rows"]}
    last = max(count.values())
    if last < 2:
        raise ValueError("Two different modes are needed to set Rayleigh damping.")
    return dict(damping_period_1_s=period[1], damping_period_2_s=period[last], modes_to_check=last,
                Tn_x_s=period[count["X"]], Tn_y_s=period[count["Y"]])


def run_ltha(folder, state, event, orientation, duration, modal, periods, *, damping_percent=5.0, linear_mrsm=None, linear_static=None):
    """Run one registered pair in one direction on the elastic model. ``duration`` 0 is the full record.

    Fluid dampers are not elastic members, so this model never holds them.
    [REF NBC105-2025 §8.1, printed pp. 42–43 and docs/source/components/model/headless_stage_runs.py.md]
    """
    from components.inputs.output_contract import atomic_json, prepare_history_run
    from components.model.damper_hosts import require_hosts
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import linked_gui_pairs

    folder = Path(folder).resolve()
    if not math.isfinite(duration) or duration < 0:
        raise ValueError("Duration must be zero for the full record or a positive number of seconds.")
    pair_id = event.replace(" ", "-")
    case = load_case(folder)
    require_hosts(case.root, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  layout=json.loads(case.config_path.read_bytes()).get("outrigger_layout"))
    pairs = linked_gui_pairs(case)
    if pair_id not in {row["pair_id"] for row in pairs}:
        raise ValueError(f"{event} is not a linked earthquake pair of this export.")
    basis = None
    if linear_mrsm or linear_static:
        from components.model.r90_workflow import retained_history
        basis = retained_history(case, state, linear_static, linear_mrsm)
        modes = damping_modes(modal)
        if modal["model_config_sha256"] != case.config_sha256 or any(
            not math.isclose(modes[k], basis["damping_modes"][k], rel_tol=1e-5)
            for k in ("damping_period_1_s", "damping_period_2_s")
        ):
            raise ValueError("LTHA damping modes differ from the MRSM reference.")
    model = folder / LINEAR_MODEL
    run = prepare_history_run(model, "LTHA", state, "PAIRED_3D", model_length_unit="m")
    output = run / "02_RESULTS"
    config = dict(damping_modes(modal), model_script=str(model), python=sys.executable, model_length_unit="m",
                  story_nodes_csv=str(folder / STORY_NODES), output_dir=str(output), limit_state=state,
                  damping_ratio_percent=damping_percent, T1_x_s=periods["X"], T1_y_s=periods["Y"],
                  motion_mode="PAIRED_3D", use_preloaded_peer_pairs=True, peer_pairs=pairs,
                  selected_pair_ids=[pair_id], preliminary_selection=True, preliminary_orientation=orientation,
                  pair_scale_factor=1.0, linear_transient_solver="UmfPack", execute_linear_time_history=True, trial_duration_s=duration or None,
                  torsion_sensitive=True, support_case=SUPPORT, seismic_mass_policy=MASS, gravity_profile=GRAVITY)

    if basis:
        config["linear_reference"] = basis

    def work():
        path = run / "00_INPUT_SOURCE" / "LTHA_Config.json"
        atomic_json(path, config)
        _child([ROOT / "components" / "linear_time_history" / "runner_and_gui.py", "--run", path],
               run / "01_LOGS" / "LTHA_Run.log", ROOT)
        return json.loads((output / LTHA_RESULT).read_text(encoding="utf-8"))

    result = _tracked(run, work, "One linear history finished; record-set adequacy unverified.")
    record = result["records"][0]
    length = f"first {duration:g} s only" if record["is_truncated_trial"] else "full record"
    print(f"[RESULT] LTHA {state} {event} {orientation} ({length}): elastic drift X {100 * record['peak_story_drift_X']:.3f}% "
          f"Y {100 * record['peak_story_drift_Y']:.3f}%", flush=True)
    return run, result


def main(argv=None):
    """Command line entry. [REF docs/source/components/model/headless_stage_runs.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=("MODAL", "MRSM", "LTHA"))
    parser.add_argument("export", type=Path)
    parser.add_argument("--state", choices=("ULS", "SLS"), default="ULS")
    parser.add_argument("--modes", type=int, default=40)
    parser.add_argument("--independent-axes", action="store_true", help="Solve separate X and Y modal bases for MRSM")
    parser.add_argument("--site", type=Path, help="JSON with soil, Z, I, rmu, omegau and omegas (MRSM)")
    parser.add_argument("--linear-mrsm", type=Path)
    parser.add_argument("--static", type=Path, help="ESM_Drift_and_PDelta.json of the same export and state (MRSM, LTHA)")
    parser.add_argument("--modal", type=Path, help="Modal result of the same export and state (LTHA)")
    parser.add_argument("--event", default="Kobe")
    parser.add_argument("--orientation", choices=("XY", "YX"), default="XY")
    parser.add_argument("--duration", type=float, default=0.0, help="Seconds; 0 runs the full record (LTHA)")
    args = parser.parse_args(argv)

    def matching(path, label):
        if path is None:
            parser.error(f"{args.stage} needs --{label}")
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        if value["model_sha256"] != sha256_file(args.export / DATA) or value["limit_state"] != args.state:
            raise ValueError(f"The {label} result belongs to another model or limit state.")
        return value

    if args.stage == "MODAL":
        run_modal(args.export, args.state, nmodes=args.modes)
        return 0
    static = matching(args.static, "static")
    periods = {axis: static["esm_axes"][axis]["adopted_s"] for axis in "XY"}
    if args.stage == "MRSM":
        site = static["site"]
        if args.site:
            from components.nbc105.linear_foundation_combinations import entered_site

            site = entered_site(json.loads(args.site.read_text(encoding="utf-8")))[0]
            if any(site[key] != static["site"][key] for key in ("soil", "Z", "I", "rmu", "omegau", "omegas")):
                raise ValueError("The static stage used other site values. Run it again with these values.")
        run_mrsm(args.export, args.state, site, periods, nmodes=args.modes, independent_axes=args.independent_axes)
    else:
        run_ltha(args.export, args.state, args.event, args.orientation, args.duration,
                 matching(args.modal, "modal"), periods, linear_mrsm=args.linear_mrsm,
                 linear_static=args.static if args.linear_mrsm else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
