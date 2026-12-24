"""NBC105:2025 §9.3.2.2 pair-spectrum audit using EXISTING spectrum engine.

The existing source module computes 5%-damped pseudo acceleration from actual
recorded accelerograms; this module checks X/Y candidates and selects the
smaller factor for BOTH components. Its mean-ordinate fitting method is a
screening convention, not a codified spectral fitting algorithm or design PASS.
"""
from __future__ import annotations
import math
from itertools import islice
from pathlib import Path
from components.inputs.output_contract import atomic_json, refuse_source_overwrite
from components.shared.file_hashing import sha256_file
from components.nbc105.clause_04_seismic_hazard import TABLE_4_1, T_MAX_S, validate_zoning_factor
from components.nonlinear_time_history.nbc105_2025_audit import paired_ground_motion_scale,scaling_period_range

def validate_candidate_inputs(*, soil_type, Z, I, omega_u, R_mu, T1_s, Tn_s):
    """Validate declared ULS inputs and the entire required spectral window.

    Reject unsupported periods instead of clipping the code interval.
    [REF NBC105-2025 §§4.1.2,9.3.2.2, printed pp. 22–24, 46–47]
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


def refuse_matched_as_original(path):
    """Reject matched filename/header declarations before original scaling.

    [REF docs/programs/32_NBC105_PAIR_SPECTRUM_AUDIT.md (owner input policy)]
    """
    path = Path(path)
    marker = "time series matched accelerogram"
    prefix_limit = 4096
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        prefix = stream.read(prefix_limit)
        matched_header = marker in prefix.lower()
        if not matched_header and len(prefix) == prefix_limit and prefix.count("\n") < 8:
            # The strict matched verifier checks the first eight lines, even
            # when a long comment puts the signature outside the prefix.
            stream.seek(0)
            matched_header = any(marker in line.lower() for line in islice(stream, 8))
    if ("matched" in path.name.casefold() or "matched" in path.resolve().name.casefold()
            or matched_header):
        raise ValueError("Matched SeismoMatch export requires registered Soil C verification, not original-record scaling")


def _matched_pair_audit(x, y, source_hashes, entries, event, *,
                        soil_type, Z, I, omega_u, R_mu,
                        t1_x_s, t1_y_s, tn90_x_s, tn90_y_s):
    """Recompute as-supplied spectra; never propose a second scale.

    [REF NBC105-2025 §9.3.2.2, printed p. 46]
    """
    import numpy as np
    from components.nonlinear_time_history import soil_c_nltha_suite as suite
    from components.response_spectrum.site_spectrum_and_scaling import (
        elastic_site_spectrum_g, response_spectrum_5pct,
    )
    from tools.verify_matched_waveforms import read_checked_matched

    if str(soil_type).strip().upper() != suite.SOIL:
        raise ValueError("Registered matched records are for Soil C only")
    for value, expected in ((Z, suite.Z), (I, suite.I),
                            (omega_u, suite.OMEGA_U), (R_mu, suite.R_MU)):
        if isinstance(value, bool) or float(value) != expected:
            raise ValueError("Declared target factors must match registered Soil C target")
    windows = {}
    for axis, t1, tn in (("X", t1_x_s, tn90_x_s), ("Y", t1_y_s, tn90_y_s)):
        if any(isinstance(v, bool) or not math.isfinite(float(v)) or float(v) <= 0
               for v in (t1, tn)):
            raise ValueError("Modal periods must be finite positive")
        low, high = scaling_period_range(float(tn), float(t1), suite.R_MU)
        if not math.isfinite(high):
            raise ValueError("Nonfinite required period interval")
        windows[axis] = [low, high]
    start, end = suite.MATCHED_INTERVAL_S
    covered = all(start <= w[0] < w[1] <= end for w in windows.values())
    # Include every available required window endpoint on a common diagnostic
    # grid so both A and B are evaluated over both axes, without clipping a
    # required range or pretending that the original matching session is proven.
    periods = np.unique(np.concatenate((np.linspace(start, end, 100),
        np.asarray([v for w in windows.values() for v in w if start <= v <= end]))))
    target = elastic_site_spectrum_g(periods, suite.SOIL, suite.Z, suite.I) / suite.OMEGA_U
    items = []
    for path, component in ((x, "A"), (y, "B")):
        metadata, values = read_checked_matched(path, entries[event, component])
        if metadata["status"] != "SOURCE_REGISTER_MATCH" or metadata["sha256"] != source_hashes[path]:
            raise ValueError("Registered matched source metadata mismatch")
        dt = metadata["dt_s"]
        # Keep the existing solver-input zero-start eligibility check; do not
        # prepend a zero, change acceleration, or adjust the actual time step.
        if abs(values[0]) > 1e-8:
            raise ValueError("Matched accelerogram must start at zero acceleration")
        actual = response_spectrum_5pct(values, dt, periods)
        errors = 100. * np.abs(actual / target - 1.)
        if not np.all(np.isfinite(errors)):
            raise ValueError("Nonfinite matched spectrum deviation")
        items.append(dict(source_file=str(path), source_sha256=source_hashes[path],
            source_component=component, independent_candidate_scale=None,
            source_units="g", record_dt_s=dt, record_sample_count=len(values),
            spectral_diagnostic=dict(periods_s=periods.tolist(),
                target_Sa_g=target.tolist(), record_Sa_g=actual.tolist(),
                damping_ratio=.05, mean_abs_percent_deviation=float(np.mean(errors)),
                max_abs_percent_deviation=float(np.max(errors)),
                absolute_percent_deviation=errors.tolist(),
                independently_approved=False)))
    for path, digest in source_hashes.items():
        if sha256_file(path) != digest:
            raise ValueError("Ground motion source changed during spectral evaluation: " + str(path))
    return dict(status="MATCHED_SOIL_C_SPECTRAL_REVIEW_REQUIRED",
        input_kind="matched-soil-c", registered_event=event, components=items,
        research_field_type=suite.FIELD_TYPE[event],
        research_suite_pair_counts={field: sum(v == field for v in suite.FIELD_TYPE.values())
                                    for field in ("Near-field", "Far-field")},
        field_classification_independently_verified=False,
        source_records_already_scaled=True, shared_scale_both_components=1.0,
        additional_spectral_scale=1.0, both_component_factors_in_code_range=None,
        original_SeismoMatch_0_33_to_3_scale_logs_verified=False,
        declared_required_period_ranges_s=windows,
        registered_matching_interval_s=list(suite.MATCHED_INTERVAL_S),
        declared_windows_within_registered_interval=covered,
        both_orientation_period_coverage_verified=False,
        source_register_metadata_verified=True,
        input_snapshot_binding="EXACT_PARSED_MATCHED_BYTES_WITH_PRE_POST_DIGESTS",
        original_record_files_modified=False, spectral_match_independently_approved=False,
        final_nbc_design_approval=False, native_execution_approved=False,
        source_processing_review_required=suite.EXPLICIT_REVIEW.get(event),
        limitations=["Additional scale 1.0 is a no-rescaling policy, not run approval.",
            "Errors are recomputed on a finite diagnostic grid; no acceptance tolerance is inferred.",
            "Original matching logs, site, modal evidence and timing policies require review."])


def pair_spectrum_audit(x_path,y_path,*,soil_type,Z,I,omega_u,R_mu,
                        t1_x_s,t1_y_s,tn90_x_s,tn90_y_s,evaluator=None,input_kind="auto"):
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
    from components.nonlinear_time_history.soil_c_nltha_suite import register_rows
    if input_kind not in ("auto", "original", "matched-soil-c"):
        raise ValueError("Unknown spectrum input kind")
    entries = register_rows()
    by_hash = {row["matched_sha256"]: key for key, row in entries.items()}
    identities = [by_hash.get(source_hashes[path]) for path in (x, y)]
    if input_kind == "matched-soil-c" or any(identity is not None for identity in identities):
        if input_kind == "original":
            raise ValueError("Registered matched motions cannot be treated as original records")
        a, b = identities
        if a is None or b is None or a[0] != b[0] or a[1] != "A" or b[1] != "B":
            raise ValueError("Expected exact registered Soil C A/B pair in A/B order")
        if evaluator is not None:
            raise ValueError("Matched source verification cannot use injected scaling evaluator")
        return _matched_pair_audit(x, y, source_hashes, entries, a[0],
            soil_type=soil_type,Z=Z,I=I,omega_u=omega_u,R_mu=R_mu,
            t1_x_s=t1_x_s,t1_y_s=t1_y_s,tn90_x_s=tn90_x_s,tn90_y_s=tn90_y_s)
    for path in (x_path, y_path):
        refuse_matched_as_original(Path(path).expanduser())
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
        "input_kind":"original", "source_records_already_scaled":False,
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
