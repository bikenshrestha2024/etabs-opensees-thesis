"""Research NLTHA audit utilities; do not interpret exploratory output as design acceptance.

All helpers are pure/stdlib only, so they can be tested without native OpenSeesPy.
[REF none: finite-value, unit and hash checks; the default tolerances 1e-6 and 1e-7 are repository choices, not taken from a source]
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from components.shared.file_hashing import sha256_file

SUPPORTED_UNITS = {"g", "m/s2"}
DEFAULT_CONVERGENCE_TOLERANCE = 1e-6
STRICT_CONVERGENCE_TOLERANCE = 1e-7
# Research runs only. THESIS_NLTHA keeps the two values above. [REF docs/validation/20261223_NLTHA_SPEED/README.md]
RESEARCH_CONVERGENCE_TOLERANCE = 1e-5


def validate_convergence_settings(config):
    """Resolve the NLTHA NormDispIncr settings. [REF docs/source/components/nonlinear_time_history/thesis_quality.py.md]"""
    tolerance = config.get("convergence_tolerance", DEFAULT_CONVERGENCE_TOLERANCE)
    allowed = (DEFAULT_CONVERGENCE_TOLERANCE, STRICT_CONVERGENCE_TOLERANCE)
    if config.get("analysis_intent") != "THESIS_NLTHA":
        allowed += (RESEARCH_CONVERGENCE_TOLERANCE,)
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or tolerance not in allowed:
        raise ValueError("convergence_tolerance must be 1e-6 (default) or 1e-7 (strict). Research runs may also use 1e-5")
    iterations = config.get("transient_max_iterations", 40)
    if type(iterations) is not int or not 1 <= iterations <= 200:
        raise ValueError("transient_max_iterations must be an integer from 1 through 200")
    fallback = config.get("final_relaxed_tolerance")
    if fallback is not None:
        if config.get("analysis_intent") == "THESIS_NLTHA":
            raise ValueError("THESIS_NLTHA does not permit final_relaxed_tolerance")
        if (isinstance(fallback, bool) or not isinstance(fallback, (int, float))
                or not STRICT_CONVERGENCE_TOLERANCE < fallback <= 1e-5):
            raise ValueError("final_relaxed_tolerance must be above 1e-7 and at most 1e-5")
        # Legacy fallback values already covered by the selected base need no retry.
        fallback = float(fallback) if fallback > tolerance else None
    return float(tolerance), iterations, fallback


def audit_ground_motion_pair(records, source_paths):
    """Strict record preflight, without changing waveforms or their units. [REF docs/source/components/nonlinear_time_history/thesis_quality.py.md (source not stated in repo; physics rule to be sourced)]"""
    if len(records) != 2 or len(source_paths) != 2:
        raise ValueError("NLTHA requires exactly two paired acceleration records")
    summary = []
    for axis, (record, path) in enumerate(zip(records, source_paths)):
        values, dt, units = record
        unit = str(units)
        if unit not in SUPPORTED_UNITS:
            raise ValueError(f"Record {axis+1}: unsupported source acceleration unit {unit!r}")
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError(f"Record {axis+1}: time increment must be finite and > 0")
        samples = len(values)
        if samples < 2:
            raise ValueError(f"Record {axis+1}: fewer than two acceleration samples")
        maximum = 0.0
        for i, x in enumerate(values):
            try:
                value = float(x)
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(f"Record {axis+1} has invalid value at index {i}") from exc
            if not math.isfinite(value):
                raise ValueError(f"Record {axis+1} has non-finite value at index {i}")
            maximum = max(maximum, abs(value))
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(f"Record {axis+1} does not exist: {p}")
        summary.append({
            "axis": "XY"[axis], "path": str(p.resolve()),
            "sha256": sha256_file(p),
            "samples": samples, "dt_s": dt,
            "duration_s": (samples-1)*dt, "source_units": unit,
            "pga_source_units": maximum,
        })
    if summary[0]["samples"] != summary[1]["samples"] or not math.isclose(
        summary[0]["dt_s"], summary[1]["dt_s"], rel_tol=0, abs_tol=1e-10
    ):
        raise ValueError("Paired records have different sample counts or time increments")
    return {"status": "PRECHECK_PASSED", "records": summary,
            "warning": "Source waveform validity, orientation, spectral matching and calibration remain separately unverified."}


def classify_case_result(result, *, tolerance_s=1e-6):
    """Screen the reported duration without upgrading a native result.

    Args:
        result: Case summary with status and physical/full duration in seconds.
        tolerance_s: Finite clock roundoff allowance, at most the existing
            default 1e-6 s and strictly smaller than a valid record duration.
    Returns:
        Eligibility for further review only; no physical approval.
    References:
        [REF docs/source/components/nonlinear_time_history/thesis_quality.py.md (source not stated in repo; physics rule to be sourced)]
    Limitations:
        A reported duration is not an accepted-state history or convergence
        proof. Use the separate full-record and model evidence gates.
    """
    if isinstance(tolerance_s, bool):
        raise ValueError("Invalid duration tolerance")
    try:
        tolerance_s = float(tolerance_s)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid duration tolerance") from exc
    if not math.isfinite(tolerance_s) or not 0 <= tolerance_s <= 1e-6:
        raise ValueError("Invalid duration tolerance: expected 0 to 1e-6 s")
    status = str(result.get("status", ""))
    actual = result.get("physical_time_s")
    full = result.get("full_record_duration_s")
    try:
        if isinstance(actual, bool) or isinstance(full, bool):
            raise ValueError("Boolean clock evidence")
        actual, full = float(actual), float(full)
        valid = math.isfinite(actual) and math.isfinite(full) and actual > 0 and full > 0
    except (ValueError, TypeError, OverflowError):
        valid = False
    if valid and tolerance_s >= full:
        raise ValueError("Invalid duration tolerance: must be below record duration")
    full_completed = bool(valid and abs(actual-full) <= tolerance_s)
    permitted = status == "COMPLETED_EXPLORATORY_RECORD" and full_completed
    return {
        "orientation": result.get("orientation"),
        "reported_status": status,
        "record_duration_s": full if valid else None,
        "analyzed_duration_s": actual if valid else None,
        "full_record_completed": full_completed,
        "eligible_for_further_engineering_review": permitted,
        "experimentally_validated": False,
        "validated_thesis_result": False,
        "reason": ("Full duration reported; requires independent convergence, numerical and experimental verification."
                   if permitted else "Not a complete successful exploratory full-record run; exclude from thesis ranking."),
    }


def write_quality_report(output_folder, summaries):
    """Classify case summaries and write the NLTHA quality-gate JSON. [REF docs/source/components/nonlinear_time_history/thesis_quality.py.md (software rule; no external source)]"""
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=True)
    audited = [classify_case_result(case) for case in summaries]
    report = {
        "status": "RESEARCH_EVIDENCE_ONLY",
        "cases": audited,
        "any_ineligible": any(not c["eligible_for_further_engineering_review"] for c in audited),
        "experimental_calibration_verified": False,
        "design_acceptance": False,
    }
    target = folder / "NLTHA_Quality_Gates.json"
    target.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report


def generate_isolation_configs(config, output_dir):
    """Generate isolated ZERO/X/Y/XY short probes, never execute.

    Source ULS/SLS is preserved; probes must use the same input bytes,
    orientation, timestep, zero-damping flag, and material/solver settings.
    Never manufacture proof of physical model equality.

    [REF docs/source/components/nonlinear_time_history/thesis_quality.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    destination=Path(output_dir).resolve()
    base=dict(config)
    if not base.get("model_folder"):
        raise ValueError("model_folder missing from original nonlinear run config")
    state=str(base.get("limit_state","")).upper()
    if state not in ("ULS","SLS"):
        raise ValueError("Source limit_state must explicitly be ULS or SLS")
    if base.get("analysis_intent")=="THESIS_NLTHA":
        raise ValueError("First-step probes must be RESEARCH_DIAGNOSTIC, not production thesis acceptance")
    if base.get("orientations",["XY"]) not in (["XY"],["XY","YX"]):
        raise ValueError("Diagnostic baseline requires explicit XY source orientation")
    source=Path(base["model_folder"]).resolve()
    if not source.is_dir():
        raise FileNotFoundError("Source model_folder does not exist: "+str(source))
    if source==destination:
        raise ValueError("Diagnostic outputs must not overwrite the model source")
    dt=float(base.get("dt_s",0))
    if not math.isfinite(dt) or dt<=0:
        raise ValueError("Original configuration must specify finite positive dt_s")
    period=float(base.get("diagnostic_probe_duration_s",dt))
    if not math.isfinite(period) or period<=0 or period<dt-1e-12:
        raise ValueError("diagnostic_probe_duration_s must be >= dt_s")
    if not math.isclose(period/dt,round(period/dt),rel_tol=0,abs_tol=1e-8):
        raise ValueError("Probe duration must contain an integer number of solver steps")
    inputs={}
    model_file=source/"OpenSees_Complete_Model_Data_V118.json"
    if not model_file.is_file():
        raise FileNotFoundError("Current assembled model data missing: "+str(model_file))
    inputs["model_sha256"]=sha256_file(model_file)
    for axis,path in (("A",base.get("x_path")),("B",base.get("y_path"))):
        if not path or not Path(path).is_file():
            raise FileNotFoundError("Actual Kobe/source pair "+axis+" missing: "+str(path))
        inputs["record_"+axis+"_sha256"]=sha256_file(path)
    paths=[destination/f"Probe_{name}.json" for name in ("ZERO","X","Y","XY")]
    manifest_path=destination/"00_Probe_Evidence_Manifest.json"
    result_dirs=[destination/name for name in ("ZERO","X","Y","XY")]
    collisions=[p for p in [*paths,manifest_path,*result_dirs] if p.exists() or p.is_symlink()]
    if collisions:
        raise FileExistsError("Refusing to overwrite existing diagnostic evidence: "+str(collisions[0]))
    destination.mkdir(parents=True,exist_ok=True)
    probes=[]
    for label,path in zip(("ZERO","X","Y","XY"),paths):
        trial=dict(base)
        # The parent config keeps the design evidence. The isolated controls
        # cannot satisfy or inherit a two-orientation design screen.
        trial.pop("nbc105_2025_design_evidence", None)
        trial.update(
            diagnostic_excitation=label,limit_state=state,
            orientations=["XY"],duration_s=period,
            diagnostic_zero_damping=True,diagnostic_mass_damping=False,
            diagnostic_wall_probe=True,
            analysis_intent="RESEARCH_DIAGNOSTIC",
            expected_model_sha256=inputs["model_sha256"],
            output_dir=str(destination/label),
            diagnostic_suspect_tags=[110280,112778])
        # NEVER mutate source config or select different earthquake files.
        with path.open("x",encoding="utf-8") as stream:
            json.dump(trial,stream,indent=2)
        probes.append(str(path))
    manifest=dict(
        status="CONFIGS_ONLY_NO_SOLVER_RUN",
        limit_state=state,dt_s=dt,probe_duration_s=period,
        gravity_and_materials_unchanged=True,zero_damping_is_diagnostic=True,
        input_fingerprints=inputs,probe_configs=probes,
        relative_result_type="FIRST_STEP_DIAGNOSTIC_NOT_CODE_ACCEPTANCE",
        note="Native ZERO/X/Y/XY reruns and current wall element-map evidence required.")
    with manifest_path.open("x",encoding="utf-8") as stream:
        json.dump(manifest,stream,indent=2)
    return probes


def review_isolation_runs(folder):
    """Read saved evidence only. Missing output is UNKNOWN, not PASS. [REF docs/source/components/nonlinear_time_history/thesis_quality.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    root = Path(folder)
    manifest_path=root/"00_Probe_Evidence_Manifest.json"
    manifest=json.loads(manifest_path.read_text(encoding="utf-8-sig")) if manifest_path.exists() else None
    rows = []
    for label in ("ZERO", "X", "Y", "XY"):
        directory = root / label
        failure = directory / "INCOMPLETE.json"
        orientation_failure = directory / "XY" / "FAILED.json"
        summary = directory / "XY" / "Case_Summary.json"
        if failure.exists() or orientation_failure.exists():
            p = orientation_failure if orientation_failure.exists() else failure
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            stage = data.get("stage")
            preflight_blocked = stage in ("configuration_validation", "loading_analysis_dependencies",
                                          "reading_records_and_model_inputs")
            rows.append({"probe": label, "status": "BLOCKED" if preflight_blocked else "FAILED",
                         "stage": stage, "error": data.get("error"),
                         "evidence": str(p)})
        elif summary.exists():
            data = json.loads(summary.read_text(encoding="utf-8-sig"))
            valid = manifest is not None and data.get("status") == "COMPLETED_TRUNCATED_TRIAL"
            if valid:
                try:
                    inputs = manifest["input_fingerprints"]
                    quality = json.loads((directory / "NLTHA_Input_Quality.json")
                                         .read_text(encoding="utf-8-sig"))
                    digests = [row["sha256"] for row in quality["records"]]
                    clocks = (data["physical_time_s"], data["full_record_duration_s"],
                              manifest["probe_duration_s"])
                    if any(isinstance(value, bool) for value in clocks):
                        raise ValueError("Boolean probe clock evidence")
                    time_reached, record_end, expected = map(float, clocks)
                    valid = (
                        digests == [inputs["record_A_sha256"], inputs["record_B_sha256"]]
                        and data.get("model_sha256") == inputs["model_sha256"]
                        and data.get("limit_state") == manifest["limit_state"]
                        and data.get("orientation") == "XY"
                        and data.get("diagnostic_excitation") == label
                        and data.get("diagnostic_zero_damping") is True
                        and data.get("diagnostic_mass_damping") is False
                        and math.isfinite(expected) and expected > 0
                        and math.isclose(time_reached, expected,
                                         rel_tol=0, abs_tol=1e-8)
                        and math.isfinite(record_end)
                        and 0 < time_reached < record_end - 1e-8
                    )
                except (OSError, ValueError, TypeError, KeyError, OverflowError):
                    valid = False
            rows.append({"probe": label, "status": "PROBE_PASSED" if valid else "INCOMPLETE",
                         "evidence": str(summary),
                         "reason": "" if valid else "Saved time, model, motions or probe settings do not match the manifest",
                         "full_record_completed": False})
        else:
            rows.append({"probe": label, "status": "NOT_RUN", "evidence": None})
    states = {row["probe"]: row["status"] for row in rows}
    if "BLOCKED" in states.values():
        diagnosis = "Probe preflight blocked execution. Check the recorded input error before diagnosing the model."
    elif states["ZERO"] == "FAILED":
        diagnosis = "ZERO fails: investigate effective tangent/mass/constraint initialization; do not tune damping."
    elif states["ZERO"] == "PROBE_PASSED" and states["X"] == "FAILED":
        diagnosis = "X-specific trigger: inspect AREA:354/482 wall constitutive response, mapping and local stiffness."
    elif states["ZERO"] == "PROBE_PASSED" and states["Y"] == "FAILED":
        diagnosis = "Y-specific trigger: inspect the Y-load path and nonlinear wall/connection response."
    elif all(x == "PROBE_PASSED" for x in states.values()):
        diagnosis = "Short probes pass. This is NOT full-record convergence or calibration."
    else:
        diagnosis = "Inconclusive probes: gather missing runs and compare identical solver/material settings."
    return {"probe_results": rows, "interpretation": diagnosis,
            "thesis_validation": "NOT_ESTABLISHED"}


def resolve_research_transient_step(requested_dt_s, record_dt_s, initial_modes, *,
                                    refine=False):
    """Resolve an exploratory step using actual gravity-preloaded modal evidence.

    [REF R10 NBC 105:2025 §9.3.2.4, printed p. 47; docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md]
    T1 here is the lowest-frequency global mode, not a verified directional
    T1. Available Tn90 values constrain the step; missing participation
    remains explicitly unverified. This is a numerical screen, not a code
    acceptance claim. Never change the original earthquake sampling.
    """
    def positive(value, name):
        if type(value) not in (int,float) or not math.isfinite(value) or value<=0:
            raise ValueError(name+" must be positive finite seconds")
        return float(value)
    if type(refine) is not bool:
        raise ValueError("refine must be boolean")
    if not isinstance(initial_modes,dict):
        raise ValueError("Initial modal audit required")
    requested=positive(requested_dt_s,"requested_dt_s")
    record=positive(record_dt_s,"record_dt_s")
    t1=positive(initial_modes.get("model_period_T1_s"),"initial modal T1")
    bounds={"record_dt_s":record,"absolute_limit_s":.01,"global_T1_over_100_s":t1/100.}
    for axis in ("X","Y"):
        key="Tn90_"+axis+"_s"
        value=initial_modes.get(key)
        if value is not None:
            bounds[key]=positive(value,key)
    bound=min(bounds.values())
    if requested>min(record,.01)+1e-12:
        raise ValueError("Requested step exceeds source sampling or absolute limit")
    # Legacy research runs retain their first-mode rejection policy unless
    # opted into this stricter, automatic modal refinement.
    legacy_bound=min(record,.01,t1/100.)
    if not refine and requested>legacy_bound:
        raise ValueError(f"Chosen dt {requested} exceeds preliminary first-mode screen {legacy_bound:g}s; reduce dt")
    applied=min(requested,bound) if refine else requested
    return dict(status="RESEARCH_MODAL_STEP_SCREEN_NOT_CODE_ACCEPTANCE",
                requested_dt_s=requested,applied_dt_s=applied,modal_bound_s=bound,
                legacy_first_mode_bound_s=legacy_bound,component_bounds_s=bounds,
                automatic_refinement=refine,refined=applied<requested,
                within_available_modal_bounds=applied<=bound,
                both_directional_90_percent_periods_available=all(
                    "Tn90_"+axis+"_s" in bounds for axis in ("X","Y")),
                directional_T1_verified=False,source_waveform_changed=False,
                code_acceptance=False)
