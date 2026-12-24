"""Seven-variant, source-hashed outrigger comparison (M0 through M6).

Consumes existing, completed research case summaries and verified source
cross-model invariants. Does NOT run OpenSees or label preliminary metrics as
an experimentally validated optimum. Context: NBC 105:2025, three orthogonal
pairs for torsionally sensitive 3D models; Korkmaz & Kircil 2026 FVD studies.
[REF L010 Korkmaz & Kircil (2026) (FVD studies, context); NBC105-2025 (three orthogonal pairs for torsionally sensitive 3D models; clause not stated in the code)]
"""
from __future__ import annotations
import json
import math
from pathlib import Path

VARIANTS = {
    "M0": "Baseline without outriggers",
    "M1": "Conventional outriggers",
    "M2": "Damped outriggers",
    "M3": "Conventional outriggers with belt truss",
    "M4": "Damped outriggers with belt truss",
    "M5": "Conventional outriggers with belt and cap trusses",
    "M6": "Damped outriggers with belt and cap trusses",
}
METRICS=("peak_roof_UX_m","peak_roof_UY_m","max_story_drift_X",
         "max_story_drift_Y","peak_base_shear_X_kN","peak_base_shear_Y_kN",
         "peak_roof_torsion_rad")
INVARIANTS=("geometry_basis_sha256","mass_basis_sha256",
            "ground_motion_set_sha256","analysis_settings_sha256")


def validate_variant_manifest(payload):
    """Accept only explicit source provenance, not assumed equal models. [REF docs/source/components/nonlinear_time_history/variant_comparison.py.md (software rule; no external source)]"""
    if not isinstance(payload,dict):
        raise ValueError("Variant manifest must be an object")
    rows=payload.get("variants")
    if (not isinstance(rows,list) or
            any(not isinstance(r,dict) for r in rows) or
            {r.get("variant") for r in rows}!=set(VARIANTS)):
        raise ValueError("Exactly one entry is required for each M0–M6 variant")
    if len(rows)!=len(VARIANTS):
        raise ValueError("Duplicate or extra model variant")
    for key in INVARIANTS:
        values={str(r.get(key,"")).strip() for r in rows}
        if len(values)!=1 or not next(iter(values)):
            raise ValueError(f"Comparison cannot hold {key} invariant")
        val=next(iter(values))
        if len(val)!=64 or any(ch not in "0123456789abcdefABCDEF" for ch in val):
            raise ValueError(f"Invalid fingerprint for {key}")
    seen_export_paths={}
    seen_export_hashes={}
    for r in rows:
        raw_path=r.get("model_export_path")
        if not isinstance(raw_path,str) or not raw_path.strip() or not r.get("model_file_sha256"):
            raise ValueError(f"{r['variant']}: missing independent model export/hash")
        canonical=str(Path(raw_path).expanduser().resolve())
        if canonical in seen_export_paths:
            raise ValueError(
                "M0–M6 require distinct model export paths: "
                +seen_export_paths[canonical]+" and "+r["variant"])
        seen_export_paths[canonical]=r["variant"]
        digest=r["model_file_sha256"]
        if (not isinstance(digest,str) or len(digest)!=64 or
                any(ch not in "0123456789abcdefABCDEF" for ch in digest)):
            raise ValueError(f"{r['variant']}: invalid model export SHA256")
        digest=digest.lower()
        if digest in seen_export_hashes:
            raise ValueError("M0–M6 require distinct model export SHA256 values: "
                             + seen_export_hashes[digest] + " and " + r["variant"])
        seen_export_hashes[digest]=r["variant"]
        if not isinstance(r.get("outrigger_floors"),list):
            raise ValueError(f"{r['variant']}: outrigger floors must be listed")
        if r["variant"]=="M0" and r["outrigger_floors"]:
            raise ValueError("M0 must be the no-outrigger baseline")
    return rows


def compare_completed_cases(payload, summaries, *, require_pairs=3):
    """Compare matched full-duration, finite research outcomes, not code approval.

    Args:
        payload: M0–M6 manifest with matching source invariants.
        summaries: One list of case mappings per variant; one row for each
            limit-state, pair ID and orientation.
        require_pairs: Minimum number of distinct pairs per limit state.

    Returns:
        Research-only pooled maxima and separate ULS/SLS aggregation reports.

    References:
        [REF docs/source/components/nonlinear_time_history/variant_comparison.py.md]
        [REF NBC105-2025 §9.3.3, printed pp. 47–48]

    Limitations:
        Require equivalent case sets and complete numerical-screen evidence.
        Conservative maximum-of-orientations is an engineering interpretation.
        No omitted failures, native verification or automatic code approval.
    """
    validate_variant_manifest(payload)
    if set(summaries)!=set(VARIANTS):
        raise ValueError("All M0–M6 case collections are required")
    variant_manifest={r["variant"]:r for r in payload["variants"]}
    grouped={}
    duration_tolerance_s=1e-7
    for variant,cases in summaries.items():
        if not isinstance(cases,list) or not cases:raise ValueError(variant+" has no completed cases")
        keyed={}
        for c in cases:
            key=(c.get("limit_state"),c.get("pair_id"),c.get("orientation"))
            if key in keyed:raise ValueError(f"{variant} duplicate case {key}")
            if key[0] not in ("ULS","SLS") or key[2] not in ("XY","YX") or not key[1]:
                raise ValueError(f"{variant} unsupported case key {key}")
            if c.get("status")!="COMPLETED_EXPLORATORY_RECORD":
                raise ValueError(f"{variant} case {key} lacks completed exploratory record status")
            if c.get("diagnostic_excitation")!="XY":
                raise ValueError(f"{variant} case {key} requires simultaneous XY excitation")
            gate=c.get("completion_gate",{})
            if (not isinstance(gate,dict) or gate.get("full_record_completed") is not True
                    or gate.get("status")!="FULL_DURATION_NUMERIC_SCREEN"):
                raise ValueError(f"{variant} case {key} not a full-duration numerical screen")
            if gate.get("accepted_channels_finite") is not True:
                raise ValueError(f"{variant} case {key} has unverified finite channels")
            if gate.get("time_monotonic") is not True:
                raise ValueError(f"{variant} case {key} has unverified chronological history")
            # Same duration evidence is mandatory for the 224-case completion
            # audit and for the M0–M6 aggregation. A status flag alone is
            # insufficient evidence of a complete accepted history.
            durations={}
            for field in ("full_record_duration_s","requested_duration_s",
                          "achieved_time_s"):
                raw=gate.get(field)
                if isinstance(raw,bool):
                    raise ValueError(f"{variant} case {key}: invalid {field}")
                try:
                    val=float(raw)
                except (ValueError,TypeError,OverflowError) as exc:
                    raise ValueError(f"{variant} case {key}: missing/invalid {field}") from exc
                if not math.isfinite(val) or val<=0:
                    raise ValueError(f"{variant} case {key}: invalid {field}")
                durations[field]=val
            if (abs(durations["full_record_duration_s"]-
                    durations["requested_duration_s"])>duration_tolerance_s or
                abs(durations["requested_duration_s"]-
                    durations["achieved_time_s"])>duration_tolerance_s):
                raise ValueError(f"{variant} case {key}: incomplete accepted duration")
            raw_states=gate.get("accepted_states")
            if isinstance(raw_states,bool) or not isinstance(raw_states,int) or raw_states<2:
                raise ValueError(f"{variant} case {key}: invalid accepted state count")
            if c.get("variant_id")!=variant:
                raise ValueError(f"{variant} case {key} reports a different variant ID")
            if c.get("model_sha256")!=variant_manifest[variant]["model_file_sha256"]:
                raise ValueError(f"{variant} case {key} source export hash differs from manifest")
            digest=c.get("record_sha256")
            if (not isinstance(digest,str) or len(digest)!=64 or
                    any(ch not in "0123456789abcdefABCDEF" for ch in digest)):
                raise ValueError(f"{variant} case {key} has missing/invalid ground motion SHA256")
            metrics={}
            for name in METRICS:
                raw=c.get(name)
                if isinstance(raw,bool):
                    raise ValueError(f"{variant} invalid metric {name}")
                try:
                    value=float(raw)
                except (TypeError,ValueError,OverflowError) as exc:
                    raise ValueError(f"{variant} invalid metric {name}") from exc
                if not math.isfinite(value) or value<0:
                    raise ValueError(f"{variant} invalid metric {name}")
                metrics[name]=value
            keyed[key]={**c, **metrics, "completion_gate":{**gate, **durations}}
        grouped[variant]=keyed
    reference=grouped["M0"]
    keys=set(reference)
    for variant,cases in grouped.items():
        if set(cases)!=keys:
            raise ValueError(f"{variant}: missing/extra paired case relative to M0")
        for key,c in cases.items():
            if c["record_sha256"]!=reference[key]["record_sha256"]:
                raise ValueError(f"{variant}: motion source SHA differs in {key}")
            duration=c["completion_gate"]["full_record_duration_s"]
            reference_duration=reference[key]["completion_gate"]["full_record_duration_s"]
            if abs(duration-reference_duration)>duration_tolerance_s:
                raise ValueError(f"{variant}: full record duration differs in {key}")
    # XY and YX represent orientation swaps of the SAME recorded pair.
    # Cross-variant equality alone cannot catch a mismatched pair that
    # appears identically in all seven configurations. Keep ULS and SLS
    # independent because their independently scaled inputs may differ.
    for limit,pair,orientation in keys:
        if orientation != "XY":
            continue
        counterpart=reference.get((limit,pair,"YX"))
        if counterpart is not None:
            original=reference[(limit,pair,"XY")]
            if original["record_sha256"] != counterpart["record_sha256"]:
                raise ValueError(f"{limit} {pair}: XY/YX orientation record SHA differs")
            if abs(original["completion_gate"]["full_record_duration_s"]-
                   counterpart["completion_gate"]["full_record_duration_s"])>duration_tolerance_s:
                raise ValueError(f"{limit} {pair}: XY/YX orientation full record duration differs")
    # A distinct earthquake ID cannot be used to disguise the SAME raw
    # paired motion as an independent sample. Check source identity within
    # each limit state; ULS and SLS may have separately scaled sources.
    for limit in ("ULS","SLS"):
        seen_motion_sources={}
        for state,pair,orientation in sorted(keys):
            if state != limit or orientation != "XY":
                continue
            digest=reference[(state,pair,orientation)]["record_sha256"].lower()
            if digest in seen_motion_sources:
                raise ValueError(
                    f"{limit}: duplicate motion source for distinct pair IDs "
                    f"{seen_motion_sources[digest]} and {pair}")
            seen_motion_sources[digest]=pair
    for limit in ("ULS","SLS"):
        pairs={key[1] for key in keys if key[0]==limit}
        if len(pairs)<require_pairs:
            raise ValueError(f"{limit}: fewer than {require_pairs} pairs")
        if any((limit,p,o) not in keys for p in pairs for o in ("XY","YX")):
            raise ValueError(f"{limit}: both XY and YX must exist for each pair")
    # The existing pooled maxima are research-only summaries. For actual
    # comparison, do not mix ULS and SLS into one governing demand.
    from components.nonlinear_time_history.nbc105_2025_audit import response_aggregation_rule
    aggregation_by_state={}
    by_limit_state={"ULS":{}, "SLS":{}}
    for limit in ("ULS","SLS"):
        count=len({key[1] for key in keys if key[0]==limit})
        aggregation_by_state[limit]=response_aggregation_rule(count)
        # All variant case keys have already been verified equal to M0.
        base_subset={key:case for key,case in reference.items() if key[0]==limit}
        pair_ids=sorted({key[1] for key in base_subset})
        rule=aggregation_by_state[limit]
        reference_metrics={}
        for metric in METRICS:
            base=max(case[metric] for case in base_subset.values())
            m0_pair_governing={
                pair:max(base_subset[(limit,pair,orientation)][metric]
                         for orientation in ("XY","YX"))
                for pair in pair_ids}
            m0_code_aggregate=(sum(m0_pair_governing.values())/len(pair_ids)
                 if rule=="AVERAGE" else
                 max(m0_pair_governing.values()) if rule=="MAXIMUM" else None)
            reference_metrics[metric]=(base,m0_code_aggregate)
        for variant,by in grouped.items():
            subset={key:case for key,case in by.items() if key[0]==limit}
            by_limit_state[limit][variant]={}
            for metric in METRICS:
                maximum=max(case[metric] for case in subset.values())
                base,m0_code_aggregate=reference_metrics[metric]
                # For 8 pairs the response aggregation rule is AVERAGE.
                # Within each pair, report the larger XY/YX demand as a
                # CONSERVATIVE ENGINEERING ORIENTATION RULE, explicitly
                # distinguished from the wording of NBC §9.3.3.
                # This never includes a failed or missing response-history case.
                pair_governing={
                    pair:max(subset[(limit,pair,orientation)][metric]
                             for orientation in ("XY","YX"))
                    for pair in pair_ids}
                code_aggregate=(sum(pair_governing.values())/len(pair_ids)
                     if rule=="AVERAGE" else
                     max(pair_governing.values()) if rule=="MAXIMUM" else None)
                by_limit_state[limit][variant][metric]=dict(
                    maximum=maximum,M0_maximum=base,
                    reduction_percent=100*(base-maximum)/base if base>0 else None,
                    conservative_pair_orientation_rule="MAX_OF_XY_AND_YX",
                    nbc105_aggregation_rule=rule,
                    response_per_pair_governing=pair_governing,
                    nbc105_aggregate=code_aggregate,
                    M0_nbc105_aggregate=m0_code_aggregate,
                    nbc105_aggregate_reduction_percent=(
                      100*(m0_code_aggregate-code_aggregate)/m0_code_aggregate
                      if m0_code_aggregate and code_aggregate is not None else None),
                    aggregate_is_code_approval=False)
    pooled_reference={metric:max(case[metric] for case in reference.values())
                      for metric in METRICS}
    results={}
    for variant,by in grouped.items():
        results[variant]={}
        for metric in METRICS:
            worst=max(case[metric] for case in by.values())
            base=pooled_reference[metric]
            results[variant][metric]={"maximum":worst,
                "M0_maximum":base,
                "reduction_percent":100*(base-worst)/base if base>0 else None}
    return dict(status="RESEARCH_SCREEN_ONLY_NOT_THESIS_VALIDATION",
                compared_variants=list(VARIANTS),
                paired_case_keys=len(keys),results=results,
                by_limit_state=by_limit_state,
                nbc105_2025_response_aggregation_by_limit_state=aggregation_by_state,
                exactly_seven_rule_requires_interpretation=any(
                    value.startswith("REVIEW_REQUIRED") for value in aggregation_by_state.values()),
                no_experimental_approval=True,
                warning="Numerical comparative screens only; all model/component acceptance gates still required.")


def load_case_manifest(path, *, output=None):
    """Read a variant manifest and load each variant case summary file. [REF docs/source/components/nonlinear_time_history/variant_comparison.py.md (software rule; no external source)]"""
    manifest=Path(path)
    payload=json.loads(manifest.read_text(encoding="utf-8-sig"))
    variants=validate_variant_manifest(payload)
    # Model exports are inputs too; resolve relative paths beside the manifest.
    # [REF docs/source/components/nonlinear_time_history/variant_comparison.py.md]
    protected=[manifest]
    for record in variants:
        model_path=Path(record["model_export_path"]).expanduser()
        if not model_path.is_absolute():
            # Protect legacy working-directory-relative references as well.
            protected.append(model_path)
            model_path=manifest.parent/model_path
        protected.append(model_path)
    if output is not None:
        from components.inputs.output_contract import refuse_source_overwrite
        refuse_source_overwrite(output,protected)
    collected={}
    for record in variants:
        files=record.get("case_summary_files",[])
        if not files:raise ValueError(record["variant"]+" missing case summary file list")
        items=[]
        for name in files:
            p=Path(name)
            if not p.is_absolute():p=manifest.parent/p
            data=json.loads(p.read_text(encoding="utf-8-sig"))
            protected.append(p)
            items.append(data)
        collected[record["variant"]]=items
    if output is not None:
        from components.inputs.output_contract import refuse_source_overwrite
        refuse_source_overwrite(output,protected)
    return compare_completed_cases(payload,collected)
