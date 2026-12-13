"""Storey 13 component screen with an optional geometric cross-check at the cap.

[REF docs/source/tools/screen_outrigger_fvd.py.md]
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.soil_c_nltha_suite import verify_runner_pair
from components.nonlinear_time_history.thesis_quality import DEFAULT_CONVERGENCE_TOLERANCE, STRICT_CONVERGENCE_TOLERANCE
from components.sections import devices, fvd_placement, fvd_nonlinear_resize as resize
from components.sections.fvd_maxwell_chalarca2022 import maxwell_integrate
from components.sections.verified_source_values import value
from components.shared.file_hashing import sha256_file

# Rounded historical project outputs, not published material values.
# [REF engineering/proposals/fvd_storey13_exterior_diagonals/README.md]
# [REF LITERATURE/THESIS_VALUE_RECHECK.md Storey 13 FVD]
CASES = {
    "X": dict(period_s=1.596, amplitude_mm=12.671, ideal_kNm=232., K=297672., Cd=23447., alpha=.5),
    "Y": dict(period_s=2.224, amplitude_mm=27.614, ideal_kNm=1101.53, K=297622., Cd=40847., alpha=.5),
}
ZETA = .025  # Existing SDOF screening assumption, not a code requirement.


def kobe():
    """Check the registered pair before reading the complete records in g.

    [REF components/nonlinear_time_history/soil_c_nltha_suite.py verify_runner_pair]
    """
    paths = [ROOT / "Input_Records_V141/RSN1120_KOBE_TAK000" / name for name in ("X.txt", "Y.txt")]
    audit = verify_runner_pair(*paths, registered_event="Kobe")
    series = {}
    for component, path in zip("AB", paths):
        acc, dt = resize.read_at2_g(path)
        if (dt != audit["runtime_dt_s"] or sha256_file(path) != audit["source_sha256_" + component]
                or len(acc) != audit["source_sample_counts"]["AB".index(component)]):
            raise ValueError("Registered Kobe source changed during reading")
        series[component] = (acc, dt)
    return series, audit


def cycle_screen(axis):
    """Compare complete single-link laws at one prescribed harmonic amplitude.

    [REF L011 Section 2.2 Table 6 p.4388; LITERATURE/THESIS_VALUE_RECHECK.md]
    """
    row = CASES[axis]
    def solve(card):
        return devices.maxwell_harmonic_cycle(amplitude_m=row["amplitude_mm"]/1000,
            period_s=row["period_s"], K_kN_m=card["K"], Cd_kN_s_m_alpha=card["Cd"], alpha=card["alpha"])
    prior = solve(row)
    ref = solve(devices.fvd_card_from_literature("ozkaya2026"))
    units = math.ceil(row["ideal_kNm"] / ref["cycle_heat_kNm"])
    return dict(axis=axis, **row, prior_heat_fraction=prior["cycle_heat_kNm"]/row["ideal_kNm"],
                prior_heat_kNm=prior["cycle_heat_kNm"], prior_peak_kN=prior["peak_sampled_force_kN"],
                reference_units=units, reference_heat_kNm=ref["cycle_heat_kNm"],
                reference_peak_kN=ref["peak_sampled_force_kN"],
                reference_stroke_mm=1000*ref["peak_sampled_dashpot_stroke_m"],
                reference_velocity_m_s=ref["peak_sampled_dashpot_velocity_m_s"],
                parallel_peak_kN=units*ref["peak_sampled_force_kN"],
                reference_limit_kN=value("ozkaya2026.fvd.Fmax_kips"),
                cycle_energy_residual=ref["relative_energy_residual"])


def _transient(row, card, series, projection, dt, tol):
    import openseespy.opensees as ops
    acc, source_dt = series
    steps = round(3/dt)
    # One extra sample avoids Path's post-end zero at the observation boundary.
    times = np.arange(steps+2)*dt
    ag = np.interp(times, np.arange(len(acc))*source_dt, acc)
    states = np.asarray(list(resize.sdof_history(ag, dt, row["period_s"], ZETA)))
    disp, vel, accel = (states*projection).T
    w = 2*math.pi/row["period_s"]
    output = []
    ops.wipe()
    try:
        # Nodes 1-2 carry the prescribed link. Node 3 is a separate unit-mass
        # oscillator, independently checking the Newmark motion generator.
        ops.model("basic", "-ndm", 1, "-ndf", 1)
        for i in (1, 2, 3):
            ops.node(i, float(i))
        ops.fix(1, 1)
        ops.mass(3, 1.)
        devices.define_fvd_material(ops, material_tag=1, **{k:card[k] for k in ("K","Cd","alpha")})
        devices.add_fvd_link(ops, element_tag=1, i_node=1, j_node=2, material_tag=1)
        ops.uniaxialMaterial("Elastic", 2, w*w)
        ops.element("twoNodeLink", 2, 1, 3, "-mat", 2, "-dir", 1)
        ops.rayleigh(2*ZETA*w, 0., 0., 0.)
        for i, values in enumerate((disp, vel, accel), 1):
            ops.timeSeries("Path", i, "-dt", dt, "-values", *values)
        ops.pattern("MultipleSupport", 1)
        ops.groundMotion(1, "Plain", "-disp", 1, "-vel", 2, "-accel", 3)
        ops.imposedMotion(2, 1, 1)
        ops.timeSeries("Path", 4, "-dt", source_dt, "-values", *acc)
        ops.pattern("Plain", 4, 4)
        ops.load(3, -resize.G)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.test("NormDispIncr", tol, 40)
        ops.algorithm("Newton")
        ops.integrator("Newmark", .5, .25)
        ops.analysis("Transient")
        for i in range(1, steps+1):
            if ops.analyze(1, dt) != 0 or abs(ops.getTime()-times[i]) > 1e-9:
                raise RuntimeError(f"Failed committed step {i}")
            if not math.isclose(ops.nodeDisp(3, 1), states[i, 0], abs_tol=1e-8):
                raise RuntimeError("Independent SDOF response differs")
            if not math.isclose(ops.nodeVel(2, 1), vel[i], abs_tol=1e-9):
                raise RuntimeError("Imposed link motion differs")
            force = ops.eleResponse(1, "basicForce")[0]
            output.append((times[i], disp[i]*1000, vel[i], force, 1000*(disp[i]-force/card["K"])))
    finally:
        ops.wipe()
    history = np.asarray(output)
    if not np.isfinite(history).all():
        raise ArithmeticError("Nonfinite component history")
    return history, vel[:-1]


def axis_trial(axis, records, component, *, reference=False, history=None):
    """Run 0–3 s with both tolerances and report 2–3 s only. No structural feedback.

    [REF L004 Eqs. 1–2; docs/source/tools/screen_outrigger_fvd.py.md]
    """
    row = CASES[axis]
    card = devices.fvd_card_from_literature("ozkaya2026") if reference else row
    peak = max(resize.sdof_peak_response(a, dt, row["period_s"], ZETA) for a, dt in records.values())
    factor = .001*row["amplitude_mm"]/peak
    def run(step, tol):
        return _transient(row, card, records[component], factor, step, tol)
    default, _ = run(.005, DEFAULT_CONVERGENCE_TOLERANCE)
    strict, _ = run(.005, STRICT_CONVERGENCE_TOLERANCE)
    fine, v = run(.0025, STRICT_CONVERGENCE_TOLERANCE)
    independent = np.array(maxwell_integrate(v, .0025, card["Cd"], card["alpha"], card["K"]))
    def amplitude(h):
        return float(np.max(abs(h[h[:,0] >= 2,3])))
    segment = fine[fine[:,0] >= 2]
    peak_force = amplitude(fine)
    if history is not None:
        history.extend(dict(axis=axis, component=component, law="L011" if reference else "prior",
                            time_s=t, axial_mm=u, velocity_m_s=vel, force_kN=f, piston_mm=p)
                       for t,u,vel,f,p in segment)
    return dict(axis=axis, component=component, law="L011" if reference else "prior",
                start_s=2, end_s=3, warmup_s=2, projection=factor,
                peak_kN=peak_force, piston_peak_mm=float(max(abs(segment[:,4]))),
                tolerance_change_pct=100*abs(amplitude(strict)-amplitude(default))/peak_force,
                refinement_pct=100*abs(peak_force-amplitude(strict))/peak_force,
                independent_force_error_pct=100*float(max(abs(independent-fine[:,3])))/max(abs(fine[:,3])))


def _references():
    locators = {
        "L004": "Eqs. 1–2, Fig. 2 for series topology",
        "L011": "Section 2.2, Table 6, p. 4388 (PDF 12)",
        "L017": "Eq. 5, Section 4.2.4, Table 1 (historical method)",
        "L116": "Section 2, Table 2, Section 6 p. 304 (historical method)",
        "L158": "Eq. 15 (historical method)",
    }
    with (ROOT/"LITERATURE/MASTER_LITERATURE_INDEX.csv").open(encoding="utf-8-sig") as src:
        return [dict(id=r["ID"], title=r["Title"], authors=r["Authors"], doi=r["DOI"],
                     publication=r["Journal_or_report"], locator=locators[r["ID"]])
                for r in csv.DictReader(src) if r["ID"] in locators]


def main(argv=None):
    """Write a new private numerical screen and Excel companion. No overrides are activated.

    [REF docs/source/tools/screen_outrigger_fvd.py.md]
    """
    import openseespy.opensees as ops
    from components.model.case_review_workbook import export_nltha_review
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("placement", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model-folder", type=Path, help="Match both levels to a Storey 13 export")
    args = parser.parse_args(argv)
    source_hash = sha256_file(args.placement)
    rows = fvd_placement.read_pairs(args.placement)
    if sha256_file(args.placement) != source_hash:
        raise ValueError("Placement changed during review")
    binding = (fvd_placement.bind_pairs(rows, args.model_folder) if args.model_folder else
               dict(status="BAYS_ONLY_NO_SOLVER_TAGS", placement=rows))
    records, audit = kobe()
    args.output.mkdir(parents=True, exist_ok=False)
    atomic_json(args.output/"Placement.json", dict(**binding, workbook_sha256=source_hash, active=False))
    cycles = [cycle_screen(a) for a in "XY"]
    history = []
    trials = [axis_trial(a, records, c, reference=ref, history=history)
              for a in "XY" for c in "AB" for ref in (False, True)]
    with (args.output/"Window.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(history[0]))
        writer.writeheader()
        writer.writerows(history)
    report = dict(status="PRESCRIBED_COMPONENT_ONLY_NO_BUILDING_NLTHA", active=False,
                  engine=ops.version(), motion=audit, modal_damping_fraction=ZETA,
                  time_steps_s=[.005,.0025], tolerances=[DEFAULT_CONVERGENCE_TOLERANCE,STRICT_CONVERGENCE_TOLERANCE],
                  reference=devices.fvd_card_from_literature("ozkaya2026"), cycles=cycles, trials=trials,
                  references=_references(), missing=["Storey 13 coupled modal/link histories", "cap device sizing",
                  "project force, stroke, rate, thermal, cyclic and connection qualification"],
                  placement_sha256=sha256_file(args.output/"Placement.json"),
                  history_sha256=sha256_file(args.output/"Window.csv"))
    atomic_json(args.output/"Screen.json", report)
    export_nltha_review(args.output, args.output/"NLTHA_JSON_Review.xlsx")
    print(report["status"], binding["status"], len(history), "component samples")


if __name__ == "__main__":
    main()
