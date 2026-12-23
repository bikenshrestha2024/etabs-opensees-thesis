"""Bounded post-failure evidence capture; responses may be contaminated. [REF none: bounded diagnostic capture of solver state; no literature basis]"""
from __future__ import annotations

import json
import math
from heapq import nlargest
from itertools import islice
from pathlib import Path

from components.inputs.output_contract import atomic_json


def _solver_time_evidence(value):
    """Record a nonfinite solver clock without emitting illegal JSON numbers."""
    clock=float(value)
    if math.isfinite(clock):
        return clock, "FINITE"
    return None, "NONFINITE_" + ("NAN" if math.isnan(clock) else "INFINITY")


def _validate_capture_limits(maximum_findings, max_values=None):
    if type(maximum_findings) is not int or maximum_findings < 1 or maximum_findings > 100000:
        raise ValueError("maximum_findings must be an integer from 1 to 100000")
    if max_values is not None and (
            type(max_values) is not int or max_values < 1 or max_values > 10000):
        raise ValueError("max_values must be an integer from 1 to 10000")


def _exact_element_tag(value):
    """Validate one tag without applying the focused-selection size limit."""
    if type(value) is int and value>0:
        return value
    if isinstance(value,str) and value.isdecimal() and int(value)>0:
        return int(value)
    raise ValueError("Focused element tag must be a positive integer")


def _focus_tags(raw):
    """Do not coerce fractional/boolean element identities into other tags."""
    if raw is None:
        raise ValueError("Focused diagnostic requires explicitly selected element tags")
    tags=set()
    for value in raw:
        tags.add(_exact_element_tag(value))
        if len(tags)>16:
            raise ValueError("At most 16 focused element tags")
    if not tags:
        raise ValueError("Focused diagnostic requires at least one element tag")
    return sorted(tags)


def _numbers(raw):
    if raw is None:
        return []
    if isinstance(raw, (int, float)):
        return [float(raw)]
    try:
        return [float(value) for value in raw]
    except TypeError:
        return [float(raw)]


def snapshot_selected_state(ops, output_path, *, suspect_tags,
                            stage="LAST_ACCEPTED_COMMITTED", max_values=24):
    """Minimal element/node evidence for a committed (not failed) state.

    Only actual live solver tags are queried. Unsupported eleResponse
    channels are identified explicitly. This never updates the solver
    state, alters the material, or assumes that a nonfinite response is
    the initiating cause. Use immediately after gravity and each accepted
    diagnostic step; the last committed snapshot survives a failed attempt.

    [REF OpenSees manual eleResponse and getEleTags commands; committed-state evidence only]
    """
    _validate_capture_limits(1,max_values)
    tags=_focus_tags(suspect_tags)
    existing=set(map(int,ops.getEleTags()))
    clock,time_status=_solver_time_evidence(ops.getTime())
    report={"status":stage,"time_s":clock,"time_status":time_status,
            "tag_count":len(tags),"elements":[],"missing_tags":[],
            "warning":"Committed response evidence is not material qualification."}
    for tag in tags:
        if tag not in existing:
            report["missing_tags"].append(tag)
            continue
        item={"tag":tag,"nodes":[],"responses":{}}
        try:
            elements_nodes=[int(x) for x in ops.eleNodes(tag)]
        except Exception as exc:
            item["node_query_error"]=str(exc)
            elements_nodes=[]
        for node in elements_nodes:
            entry={"tag":node}
            for name in ("nodeCoord","nodeDisp","nodeVel","nodeAccel"):
                try:
                    values=_numbers(getattr(ops,name)(node))
                    entry[name]={"status":"FINITE" if all(math.isfinite(v) for v in values) else "NONFINITE",
                                 "values":[str(v) for v in values[:max_values]]}
                except Exception as exc:
                    entry[name]={"status":"UNSUPPORTED_OR_ERROR","error":str(exc)}
            item["nodes"].append(entry)
        for name,args in (
            ("localForce",("localForce",)),
            ("basicDeformation",("basicDeformation",)),
            ("globalForce",("globalForce",)),
            ("ShearDef",("ShearDef",)),
            ("Curvature",("Curvature",)),
            ("RCPanel1_panel_stress",("RCPanel",1,"panel_stress")),
            ("RCPanel1_panel_strain",("RCPanel",1,"panel_strain"))):
            try:
                value=_numbers(ops.eleResponse(tag,*args))
                item["responses"][name]={
                    "status":("UNSUPPORTED_EMPTY" if not value else
                              "FINITE" if all(math.isfinite(v) for v in value) else "NONFINITE"),
                    "values":[str(v) for v in value[:max_values]]}
            except Exception as exc:
                item["responses"][name]={"status":"UNSUPPORTED_OR_ERROR","error":str(exc)}
        report["elements"].append(item)
    atomic_json(output_path,report)
    return report


def transformed_equation_owners(ops, wanted=None):
    """Yield independent (equation, node, physical DOF) triples under Transformation.

    [REF OpenSees SRC/analysis/dof_grp/TransformationDOF_Group.cpp, doneID]
    The first block contains the node's own unconstrained DOFs in order.
    The final block refers to the retained node, whose equations are emitted
    at that node. Assumes one MP per dependent node and no chained MPs.
    """
    dependent = set(ops.getConstrainedNodes())
    nodes = list(ops.getNodeTags())
    remaining = None if wanted is None else set(wanted)
    # Resolve retained equations first. A floor can have many thousands of aliases.
    for is_dependent in (False, True):
        for node in nodes:
            if remaining is not None and not remaining:
                return
            if (node in dependent) != is_dependent:
                continue
            equations = ops.nodeDOFs(node)
            if remaining is not None and remaining.isdisjoint(equations):
                continue
            if is_dependent:
                count = len(ops.nodeDisp(node))
                tied = set(ops.getConstrainedDOFs(node))
                if not tied or not tied <= set(range(1, count + 1)):
                    raise ValueError(f"Invalid MP DOFs for node {node}")
                free = [d for d in range(1, count + 1) if d not in tied]
                if len(equations) < len(free):
                    raise ValueError(f"Incomplete transformed equation map at node {node}")
            else:
                free = range(1, len(equations) + 1)
            for dof, equation in zip(free, equations[:len(free)], strict=True):
                if equation >= 0 and (remaining is None or equation in remaining):
                    yield int(equation), int(node), dof
                    if remaining is not None:
                        remaining.remove(equation)


def _retained_test_norms(ops, iterations):
    """Read a bounded native prefix. The counter may include a padded final slot."""
    try:
        raw = ops.testNorm()
        if isinstance(raw, (int, float)):
            raw = (raw,)
        if isinstance(raw, (str, bytes, bytearray, dict, set)):
            return None
        norms = []
        for value in islice(raw, min(iterations, 256)):
            if isinstance(value, (bool, str, bytes)):
                return None
            norm = float(value)
            if not math.isfinite(norm) or norm < 0:
                return None
            norms.append(norm)
        return norms or None
    except Exception:  # noqa: BLE001 - optional native bindings raise build-specific errors
        # Unsupported queries must never change recovery eligibility.
        return None


def _last_iterate_correction(ops):
    """Map the retained linear solution vector to node DOFs.

    [REF OpenSeesPy nodeDOFs, OpenSees OPS_printX and CTestNormDispIncr]
    The equation correction is diagnostic. Rollback can clear the residual
    vector and leave the correction. Report independent equation owners.
    """
    try:
        iterations = int(ops.testIter())
        if iterations < 1:
            return {"status": "NO_TEST_ITERATION"}
        values = _numbers(ops.printX("-ret"))
        if not values:
            return {"status": "NO_EQUATION_VECTOR"}
        ranked = nlargest(12, ((index, value) for index, value in enumerate(values)
                              if math.isfinite(value) and value != 0.), key=lambda entry: abs(entry[1]))
        mappings = {index: [] for index, _ in ranked}
        for equation, node, dof in transformed_equation_owners(ops, mappings):
            mappings[equation].append({"node": node, "dof": dof})
    except Exception as error:
        # Some OpenSees builds raise their own exception class for unavailable equation data.
        return {"status": "UNAVAILABLE", "error": str(error)}
    return {"status": "RETAINED_SOLVER_CORRECTION", "test_iterations": iterations,
            "test_norms": _retained_test_norms(ops, iterations),
            "number_of_equations": len(values),
            "square_sum": math.fsum(value * value for value in values if math.isfinite(value)),
            "nonfinite_equations": sum(not math.isfinite(value) for value in values),
            "largest": [{"equation": index, "correction": value, "node_dofs": mappings[index]}
                        for index, value in ranked]}


def snapshot_failed_step(
    ops, output_path, *, algorithm, dt, return_code,
    element_map_path=None, maximum_findings=150, suspect_tags=None, scan_all=False,
    include_equation_correction=False,
):
    """Collect observed non-finite responses without treating missing responses as zero.

    A standalone focused snapshot can restrict queries. Recovery callers must
    use scan_all=True: focus then only prioritizes selected live element tags.
    An output path persists the observation for other consumers.
    [REF docs/source/components/nonlinear_time_history/failure_evidence.py.md]
    """
    _validate_capture_limits(maximum_findings)
    out = Path(output_path) if output_path is not None else None
    inverse = {}
    mapping_error = None
    if element_map_path:
        try:
            candidate=Path(element_map_path)
            if candidate.is_symlink():
                raise ValueError("Linked element source mapping refused")
            if not candidate.is_file():
                raise FileNotFoundError("Source element mapping not found")
            mapping=json.loads(candidate.read_text(encoding="utf-8-sig"))
            if not isinstance(mapping,dict):
                raise ValueError("Element source mapping must be a JSON object")
            for source,tags in mapping.items():
                if not isinstance(source,str) or not isinstance(tags,list):
                    raise ValueError("Invalid element source mapping record")
                for raw in tags:
                    tag=_exact_element_tag(raw)
                    if tag in inverse and inverse[tag]!=source:
                        raise ValueError("Conflicting source mapping for element "+str(tag))
                    inverse[tag]=source
        except (OSError,ValueError,TypeError,OverflowError) as exc:
            mapping_error=str(exc)
            inverse={}
    clock,time_status=_solver_time_evidence(ops.getTime())
    attempt=float(dt)
    if not math.isfinite(attempt) or attempt<=0:
        raise ValueError("Failed-step evidence requires a positive finite attempted time step")
    report = {
        "status": "FAILED_STEP_DIAGNOSTIC",
        "analysis_time_s": clock,
        "analysis_time_status":time_status,
        "attempt_dt_s": attempt,
        "return_code": int(return_code),
        "algorithm": str(algorithm),
        "element_map": str(element_map_path) if element_map_path else None,
        "element_map_status":("NOT_SUPPLIED" if not element_map_path else
                               "INVALID_SOURCE_MAPPING" if mapping_error else
                               "SOURCE_MAPPING_PARSED_NOT_PHYSICALLY_VERIFIED"),
        "element_map_error":mapping_error,
        "warning": (
            "Post-failure responses may be rollback/contaminated states; "
            "the first observed non-finite element is not necessarily the cause."
        ),
        "nodes_scanned": 0,
        "elements_scanned": 0,
        "nonfinite_nodes": [],
        "nonfinite_elements": [],
        "nonfinite_element_response_count": 0,
        "unsupported_responses": {},
        "query_errors": [],
    }

    if include_equation_correction and return_code == -3:
        report["last_iterate_correction"] = _last_iterate_correction(ops)

    focus=set(_focus_tags(suspect_tags)) if suspect_tags is not None else None
    report["focused_element_tags"]=sorted(focus) if focus is not None else None
    report["scan_scope"]="FULL_DOMAIN" if scan_all or focus is None else "FOCUSED_ONLY"
    if scan_all:
        live_tags=set(map(int,ops.getEleTags()))
        prioritized=sorted((focus or set()) & live_tags)
        report["missing_focused_element_tags"]=sorted((focus or set())-live_tags)
        element_tags=prioritized+sorted(live_tags-set(prioritized))
    else:
        element_tags=sorted(focus) if focus is not None else ops.getEleTags()
    for tag in (ops.getNodeTags() if scan_all or focus is None else []):
        report["nodes_scanned"] += 1
        try:
            values = _numbers(ops.nodeDisp(tag))
            if any(not math.isfinite(value) for value in values):
                report["nonfinite_nodes"].append(
                    {"tag": int(tag), "displacement": [str(v) for v in values]}
                )
        except Exception as exc:
            if len(report["query_errors"]) < maximum_findings:
                report["query_errors"].append({"node": int(tag), "error": str(exc)})

    for tag in element_tags:
        report["elements_scanned"] += 1
        source = inverse.get(int(tag))
        queries = [
            ("localForce", ("localForce",)),
            ("basicDeformation", ("basicDeformation",)),
            ("globalForce", ("globalForce",)),
        ]
        if source and source.startswith("AREA:"):
            queries.extend([
                ("ShearDef", ("ShearDef",)),
                ("Curvature", ("Curvature",)),
                ("RCPanel1_panel_stress", ("RCPanel", 1, "panel_stress")),
                ("RCPanel1_panel_strain", ("RCPanel", 1, "panel_strain")),
            ])
        for label, args in queries:
            try:
                values = _numbers(ops.eleResponse(int(tag), *args))
                if not values:
                    unsupported = report["unsupported_responses"]
                    unsupported[label] = unsupported.get(label, 0) + 1
                elif any(not math.isfinite(value) for value in values):
                    report["nonfinite_element_response_count"] += 1
                    if len(report["nonfinite_elements"]) < maximum_findings:
                        report["nonfinite_elements"].append({
                            "tag": int(tag),
                            "source": source,
                            "response": label,
                            "values": [str(value) for value in values[:30]],
                        })
            except Exception as exc:
                if len(report["query_errors"]) < maximum_findings:
                    report["query_errors"].append({
                        "element": int(tag),
                        "response": label,
                        "error": str(exc),
                    })

    if out is not None:
        atomic_json(out,report)
    return report


def is_maxwell_rollback_response(report, device_tags):
    """Recognize the zero-time NaN trial-force signature after native rollback.

    [REF OpenSees Domain::revertToLastCommit and ViscousDamper::setTrialStrain]
    With zero domain time increment, the latter evaluates a nonzero strain
    rate divided by zero, although the committed material history is still intact.
    The twoNodeLink can expose the same failed trial in both force coordinates.
    """
    bad = report["nonfinite_elements"]
    correction = report.get("last_iterate_correction", {})
    global_force_tags = {row["tag"] for row in bad if row["response"] == "globalForce"}
    return (
        report["scan_scope"] == "FULL_DOMAIN"
        and report["return_code"] == -3
        and not report["query_errors"]
        and not report["nonfinite_nodes"]
        and correction.get("status") == "RETAINED_SOLVER_CORRECTION"
        and correction.get("nonfinite_equations") == 0
        and 0 < len(bad) == report["nonfinite_element_response_count"]
        and all(row["tag"] in device_tags and row["tag"] in global_force_tags
                and row["response"] in {"globalForce", "localForce"}
                and row["values"] and all(value == "nan" for value in row["values"])
                for row in bad)
    )
