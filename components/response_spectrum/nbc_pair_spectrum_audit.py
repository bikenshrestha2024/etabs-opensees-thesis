"""NBC105:2025 §9.3.2.2 pair-spectrum audit using EXISTING spectrum engine.

The existing source module computes 5%-damped pseudo acceleration from actual
recorded accelerograms; this module checks X/Y candidates and selects the
smaller factor for BOTH components. Its mean-ordinate fitting method is a
screening convention, not a codified spectral fitting algorithm or design PASS.
"""
from __future__ import annotations
import math
from pathlib import Path
from components.inputs.output_contract import atomic_json, refuse_source_overwrite
from components.shared.file_hashing import sha256_file
from components.nbc105.clause_04_seismic_hazard import TABLE_4_1, T_MAX_S, validate_zoning_factor
from components.nonlinear_time_history.nbc105_2025_audit import paired_ground_motion_scale,scaling_period_range

def validate_candidate_inputs(*, soil_type, Z, I, omega_u, R_mu, T1_s, Tn_s):
    """Validate declared ULS inputs and the entire required spectral window.

    Reject unsupported periods instead of clipping the code interval.
    [REF NBC105-2025 §§4.1.2,9.3.2.2]
    """
    soil = str(soil_type).strip().upper()
    if soil not in TABLE_4_1:
        raise ValueError("Soil type must be A, B, C or D")
    values = {}
    for name, value in (("Z", Z), ("I", I), ("omega_u", omega_u),
                        ("R_mu", R_mu), ("T1_s", T1_s), ("Tn_s", Tn_s)):
        if isinstance(value, bool):
            raise ValueError(name + " must be numeric, not boolean")
        number = float(value)
        if not math.isfinite(number) or number <= 0:
            raise ValueError(name + " must be finite positive")
        values[name] = number
    values["Z"] = validate_zoning_factor(values["Z"])
    low, high = scaling_period_range(values["Tn_s"], values["T1_s"], values["R_mu"])
    if not math.isfinite(high) or high > T_MAX_S:
        raise ValueError("Required matching interval exceeds NBC spectrum domain 0..6 s; no clipping or extrapolation")
    return dict(soil_type=soil, **values), (low, high)


def pair_spectrum_audit(x_path,y_path,*,soil_type,Z,I,omega_u,R_mu,
                        t1_x_s,t1_y_s,tn90_x_s,tn90_y_s,evaluator=None):
    """Generate a reproducible research-only paired component spectrum report.

    evaluator is an injected test hook; production evaluates actual accelerogram
    spectra using site_spectrum_and_scaling.candidate_scale_factor.

    [REF NBC105-2025 §9.3.2.2, printed p. 46]
    """
    x,y=(Path(p).expanduser().resolve() for p in (x_path,y_path))
    for path in (x,y):
        if not path.is_file() or path.stat().st_size==0:
            raise FileNotFoundError("Missing/empty original record: "+str(path))
    if x==y:raise ValueError("Paired orthogonal components must be different source files")
    source_hashes = {path: sha256_file(path) for path in (x, y)}
    if source_hashes[x] == source_hashes[y]:
        raise ValueError("Paired orthogonal components cannot have identical contents")
    inputs = []
    for path, t1, tn in ((x, t1_x_s, tn90_x_s), (y, t1_y_s, tn90_y_s)):
        parameters, window = validate_candidate_inputs(
            soil_type=soil_type, Z=Z, I=I, omega_u=omega_u, R_mu=R_mu,
            T1_s=t1, Tn_s=tn)
        inputs.append((path, parameters, window))
    injected_evaluator = evaluator is not None
    if evaluator is None:
        from components.response_spectrum.site_spectrum_and_scaling import candidate_scale_factor
        evaluator=candidate_scale_factor
    items=[]
    for path, parameters, window in inputs:
        r = evaluator(str(path), **parameters)
        if isinstance(r["candidate_factor"], bool):
            raise ValueError("Component factor must be numeric, not boolean")
        factor=float(r["candidate_factor"])
        if not math.isfinite(factor) or factor<=0:
            raise ValueError("Nonfinite/nonpositive derived component factor")
        items.append({"source_file":str(path),
          "source_sha256":source_hashes[path],
          "independent_candidate_scale":factor,
          "required_period_range_s":list(window),
          "spectral_diagnostic":r})
    for path, digest in source_hashes.items():
        if sha256_file(path) != digest:
            raise ValueError("Ground motion source changed during spectral evaluation: " + str(path))
    factors=[r["independent_candidate_scale"] for r in items]
    allowed=all(.33<=v<=3 for v in factors)
    lower=min(factors)
    if allowed:
        # Also enforce the source range with the canonical pure helper.
        lower=paired_ground_motion_scale(*factors)
    return {
        "status":"REJECT_PAIR_OUTSIDE_0.33_TO_3" if not allowed
                 else "PAIR_FACTOR_COMPUTED_SPECTRAL_SCREEN_ONLY",
        "nbc_clause":"NBC 105:2025 §§9.3.2.2(a–d), 9.3.2.3",
        "components":items,"shared_scale_both_components":lower if allowed else None,
        "spectral_evaluator_injected":injected_evaluator,
        "input_snapshot_binding":"PRE_POST_FILE_DIGESTS_ONLY",
        "input_record_processing_and_units_verified":False,
        "both_orientation_period_coverage_verified":False,
        "both_component_factors_in_code_range":allowed,
        "scaling_method":"Existing 5pct Newmark candidate_scale_factor: ratio of mean target to mean recorded spectral ordinates",
        "target_basis":"ULS elastic C(T) / Omega_u; not the ESM Cd spectrum",
        "original_record_files_modified":False,
        "spectral_match_independently_approved":False,
        "seismic_hazard_record_selection_approved":False,
        "final_nbc_design_approval":False,
        "limitations":[
           "Candidate mean-spectrum matching is a research diagnostic; no acceptance deviation was invented.",
           "Review site-specific magnitude, fault distance, mechanism and record frequency content.",
           "Distinct source file hashes do not establish component orientation; review record metadata.",
           "Apply the same lower factor to both orthogonal accelerations and run XY and YX.",
           "Do not automatically rescale out-of-range pairs; replace the record pair.",
           "Check T1 and Tn90 from modal effective participation and sample data units."
        ]
    }

def write_pair_audit(destination,x_path,y_path,**kwargs):
    """Run the pair spectrum audit and write its report to a JSON file. [REF docs/source/components/response_spectrum/nbc_pair_spectrum_audit.py.md (software rule; no external source)]"""
    path=Path(destination).expanduser()
    refuse_source_overwrite(path,(x_path,y_path))
    report=pair_spectrum_audit(x_path,y_path,**kwargs)
    refuse_source_overwrite(path,(x_path,y_path))
    atomic_json(path, report)
    return report
