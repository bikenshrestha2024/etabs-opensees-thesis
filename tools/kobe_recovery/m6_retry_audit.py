"""Join M6 failed trials to native warnings, retained corrections and later commits."""

import csv
import json
import math
import re
from itertools import zip_longest
from pathlib import Path

if __package__:
    from . import m6_header_corrections as hinge
    from . import m6_locations as locations
else:
    import m6_header_corrections as hinge
    import m6_locations as locations

from components.nonlinear_time_history.failure_evidence import (
    is_maxwell_rollback_response,
)

EPS = 1e-9
WARNING = "WARNING: CTestNormDispIncr::test() - failed to converge"
DETAILS = (
    r"after:\s*(\d+) iterations\s+current Norm:\s*(\S+)\s+\(max:\s*([^,]+), Norm deltaR:\s*([^)]+)\)",
    r"(NewtonRaphson|NewtonLineSearch)::solveCurrentStep\(\)\s*-\s*the ConvergenceTest object failed in test\(\)",
    r"DirectIntegrationAnalysis::analyze\(\)\s*-\s*the Algorithm failed at time\s+(\S+)",
    r"OpenSees > analyze failed, returned:\s*(-?\d+) error flag",
)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def complete_lines(path, report):
    if not path.exists():
        return
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for line in stream:
            if not line.endswith("\n"):
                report["pending"] = True
                return
            yield line


class LinearSolveError(ValueError):
    """A native factorization or equation solve failed before a test result."""


def warnings(path, report):
    """Parse whole native warning blocks in order, including repeated targets."""
    markers = (
        "CTestNorm",
        "current Norm:",
        "failed at time",
        "analyze failed,",
        "ConvergenceTest object failed",
    )
    lines = complete_lines(path, report)
    for raw in lines:
        if re.search(
            r"numeric analysis returns\s+1\s+--\s+Umfpackgenlinsolver::solve",
            raw,
            re.IGNORECASE,
        ):
            raise LinearSolveError(
                "UmfPack reported a singular matrix. Check the tangent and constraints."
            )
        if "LinearSysOfEqn failed in solve()" in raw:
            raise LinearSolveError("Linear solve failed. Check the native solver log.")
        if raw.strip() != WARNING:
            check(
                not any(k in raw for k in markers),
                "Orphan or unrecognized native failure",
            )
            continue
        fields = []
        for pattern in DETAILS:
            line = next(lines, None)
            if line is None:
                report["pending"] = True
                return
            match = re.fullmatch(pattern, line.strip())
            check(match, "Incomplete native displacement-test warning")
            fields.extend(match.groups())
        iterations, norm, limit, delta, method, t, code = fields
        values = tuple(map(float, (norm, limit, delta, t)))
        check(
            all(map(math.isfinite, values)) and min(values) >= 0,
            "Invalid native norm or time",
        )
        yield {
            "iterations": int(iterations),
            "norm": values[0],
            "limit": values[1],
            "norm_deltaR": values[2],
            "algorithm": "Newton" if method == "NewtonRaphson" else method,
            "native_target_s": values[3],
            "code": int(code),
        }


def journal(folder, name, report):
    for row in csv.DictReader(complete_lines(folder / name, report), strict=True):
        check(None not in row and None not in row.values(), f"Ragged {name}")
        yield row


def commits(folder, progress, tolerance, report):
    """Freeze the visible prefix at the progress receipt, excluding in-flight writes."""
    accepted = float(progress["accepted_s"])
    check(0 <= accepted <= 40.94 + EPS, "Invalid accepted clock")
    rows = []
    prior = 0.0
    failures = 0
    for row in journal(folder, "Committed_Iterations.csv", report):
        t, dt = float(row["time_s"]), float(row["dt_s"])
        if t > accepted + EPS:
            report["pending"] = True
            break
        count = int(row["failed_attempts"])
        check(
            prior < t
            and 0 < dt <= 0.01 + EPS
            and abs(t - prior - dt) < EPS
            and failures <= count
            and float(row["tolerance"]) == tolerance,
            "Invalid committed clock, failure count or tolerance",
        )
        rows.append(row)
        prior, failures = t, count
    if prior < accepted - EPS:
        report["pending"] = True
    else:
        check(
            abs(prior - accepted) < EPS
            and len(rows) + 1 == progress["accepted_states"]
            and failures <= progress["failed_attempts"],
            "Inconsistent progress receipt",
        )
    return rows


def iteration_limit(settings, dt):
    if abs(dt - 0.01) < EPS and "full_step_max_iterations" in settings:
        return settings["full_step_max_iterations"]
    return settings["max_iterations"]


def iteration_cost(rows, events, settings):
    """Count outer iterations, without pricing line searches as Newton steps."""
    success = []
    for row in rows:
        dt = float(row["dt_s"])
        n = int(row["iterations"])
        check(0 < n <= iteration_limit(settings, dt), "Invalid committed iterations")
        success.append((float(row["time_s"]) - dt, dt, n))

    def count(start, stop):
        accepted = [(dt, n) for s, dt, n in success if start - EPS <= s < stop - EPS]
        failed = [e for e in events if start - EPS <= e["start_s"] < stop - EPS]
        full = [n for dt, n in accepted if abs(dt - 0.01) < EPS]
        spent = sum(e["iterations"] for e in failed)
        total = spent + sum(n for _, n in accepted)
        return {
            "accepted_steps": len(accepted),
            "accepted_full_steps": len(full),
            "max_full_iterations": max(full, default=None),
            "max_substep_iterations": max(
                (n for dt, n in accepted if abs(dt - 0.01) >= EPS), default=None
            ),
            "rejected_full_steps": sum(abs(e["dt_s"] - 0.01) < EPS for e in failed),
            "rejected_iterations": spent,
            "total_iterations": total,
            "rejected_pct": 100 * spent / total if total else None,
        }

    return {"all": count(0, 40.94), "window": count(2.45, 3.45)}


def event_at(i, attempt, log, entry, index, headers, rows, settings):
    scan = entry["scan"]
    trace = scan["last_iterate_correction"]
    start = float(attempt["committed_s"])
    dt = float(attempt["dt_s"])
    target = start + dt
    check(
        0 <= start < target <= 40.94 + EPS and dt <= 0.01 + EPS,
        "Invalid attempted clock",
    )
    # OpenSees stderr uses six significant digits, unlike the two full precision journals.
    precision = 0.501 * 10 ** (math.floor(math.log10(target)) - 5)
    check(
        i == int(attempt["failure_index"])
        and entry["attempt"] == int(attempt["attempt"])
        and abs(scan["analysis_time_s"] - start) < EPS
        and abs(scan["attempt_dt_s"] - dt) < EPS
        and abs(log["native_target_s"] - target) <= precision + EPS
        and scan["algorithm"] == attempt["algorithm"] == log["algorithm"]
        and scan["return_code"] == int(attempt["code"]) == log["code"] == -3
        and log["iterations"] == iteration_limit(settings, dt)
        and log["limit"] == settings["tolerance"]
        and trace["test_iterations"]
        == int(attempt["iterations"])
        == log["iterations"] + 1,
        f"Native warning, scan or journal mismatch at rejection {i}",
    )
    _, coords, members, _, equations, active = index
    check(
        scan["scan_scope"] == "FULL_DOMAIN"
        and scan["nodes_scanned"] == len(coords)
        and trace["number_of_equations"] == equations
        and trace["nonfinite_equations"] == 0
        and trace["largest"]
        and trace["status"] == "RETAINED_SOLVER_CORRECTION",
        f"Missing native correction at rejection {i}",
    )
    lead = trace["largest"][0]
    check(
        lead["node_dofs"] == json.loads(attempt["node_dofs"])
        and 0 <= lead["equation"] == int(attempt["leading_equation"]) < equations
        and lead["correction"] == float(attempt["correction"])
        and all(
            abs(r["correction"]) <= abs(lead["correction"]) for r in trace["largest"]
        ),
        f"Leading correction mismatch at rejection {i}",
    )
    point = locations.point(lead, index)
    node = point["node"]
    xyz = list(map(float, coords[node]))
    check(len(xyz) == 3 and all(map(math.isfinite, xyz)), "Invalid owner coordinates")
    bad = {r["tag"] for r in scan["nonfinite_elements"]}
    check(
        int(attempt["active_links"]) == 40
        and int(attempt["flagged_links"]) == len(bad & active)
        and int(attempt["nonfinite_nodes"]) == len(scan["nonfinite_nodes"])
        and int(attempt["nonfinite_elements"]) == len(bad),
        "Inconsistent rollback counts",
    )
    # Every earlier attempt either committed or appears in this journal.
    at = entry["attempt"] - i
    check(
        0 <= at <= len(rows)
        and abs((float(rows[at - 1]["time_s"]) if at else 0.0) - start) < EPS
        and (not at or int(rows[at - 1]["failed_attempts"]) < i)
        and (at == len(rows) or int(rows[at]["failed_attempts"]) >= i),
        f"Unmatched committed origin at rejection {i}",
    )
    # Only the next and latest commits are needed even for a long history.
    recovery = locations.recovery(
        [rows[at], rows[-1]] if at < len(rows) else [], start, dt
    )
    # The native failure counter advances once more than the printed test count.
    norms = trace.get("test_norms")
    if norms is not None:
        check(
            isinstance(norms, list)
            and all(
                type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in norms
            ),
            "Invalid retained test norms",
        )
        norms = norms[: log["iterations"]] or None
    item = {
        **log,
        "failure_index": i,
        "attempt": entry["attempt"],
        "start_s": start,
        "target_s": target,
        "dt_s": dt,
        "scan_iterations": trace["test_iterations"],
        "test_norms": norms,
        "exhausted": log["norm"] > log["limit"],
        "node": node,
        "dof": point["dof"],
        "xyz": xyz,
        "members": sorted(members[node]),
        "equation": lead["equation"],
        "correction": lead["correction"],
        "unit": point["unit"],
        "rollback40": bad == active and is_maxwell_rollback_response(scan, active),
        "next_s": recovery["next_s"],
        "next_dt_s": recovery["next_dt_s"],
        "recovered": recovery["reached_target"],
    }
    if headers is not None:
        values = hinge.retained(trace)
        if detail := jamb(item, values, headers):
            item["jamb"] = detail
        matches = [
            m
            for h in headers.values()
            if (m := hinge.localize(h, values))
            and m["adjacent_rank"] == 1
            and m["both_ends"]
        ]
        if len(matches) == 1:
            item["header"] = matches[0]
    return item


def jamb(event, values, headers):
    """Identify a shared lower jamb from the actual header stations.

    For an X-running header, compare UX to -depth * RY from the same rejected
    correction. This is a kinematic indicator only. The top can translate too.
    """
    members = event["members"]
    if not any(name.startswith("SHEAR WALL ") for name in members):
        return None
    candidates = [
        headers.get(name[7:]) for name in members if name.startswith("HEADER ")
    ]
    if len(candidates) != 1 or not candidates[0]:
        return None
    h = candidates[0]
    node = event["node"]
    for side, (lower, _, upper) in zip(("left", "right"), h.get("ends", ())):
        if node != lower:
            continue
        ratio = None
        if event["dof"] == "UX" and (node, 5) in values and (node, 1) in values:
            ux, ry = values[node, 1][1], values[node, 5][1]
            if ux and math.isfinite(candidate := -h["depth_m"] * ry / ux):
                ratio = candidate
        return {
            **{k: h[k] for k in ("object", "story", "bay", "spandrel")},
            "side": side,
            "upper": upper,
            "rotation_fraction": ratio,
        }
    return None


def region(trace, index, headers):
    """Report overlap of the retained equations, without inferring material state."""
    _, _, members, _, _, _ = index
    ranked = trace["largest"]
    wall_sets = []
    wall_ranks = {}
    for entry in ranked:
        owners = entry["node_dofs"]
        names = members.get(owners[0]["node"], ()) if len(owners) == 1 else ()
        wall_sets.append({n for n in names if n.startswith("SHEAR WALL ")})
        for name in sorted(wall_sets[-1]):
            wall_ranks.setdefault(name, []).append(len(wall_sets))
    common = set.intersection(*wall_sets) if len(ranked) >= 2 else set()
    values = hinge.retained(trace) if headers else {}
    pairs = []
    partial = []
    for h in (headers or {}).values():
        m = hinge.localize(h, values)
        if not m:
            continue
        if m["both_ends"]:
            pairs.append(str(m["object"]))
        elif m["adjacent_rank"] == 1:
            partial.append(str(m["object"]))
    return {
        "ranked": len(ranked),
        "common_walls": sorted(common),
        "wall_ranks": wall_ranks,
        "paired_headers": sorted(pairs),
        "partial_lead_headers": sorted(partial),
    }


def intervals(events, rows):
    """Associate failed subdivisions and accepted increments with the first failed target."""
    result = []
    for r in events:
        if not result or r["start_s"] >= result[-1]["target_s"] - EPS:
            result.append(
                {
                    "start_s": r["start_s"],
                    "target_s": r["target_s"],
                    "failures": [],
                    "steps": [],
                    "recovered": r["recovered"],
                }
            )
        group = result[-1]
        check(
            group["start_s"] - EPS <= r["start_s"] < group["target_s"]
            and r["target_s"] <= group["target_s"] + EPS,
            "Rejected step crosses its original interval",
        )
        group["failures"].append(r["failure_index"])
    cursor = 0
    for group in result:
        while (
            cursor < len(rows)
            and float(rows[cursor]["time_s"]) <= group["start_s"] + EPS
        ):
            cursor += 1
        while cursor < len(rows):
            row = rows[cursor]
            t = float(row["time_s"])
            if t > group["target_s"] + EPS:
                break
            group["steps"].append(
                {
                    "time_s": t,
                    "dt_s": float(row["dt_s"]),
                    "iterations": int(row["iterations"])
                    if row.get("iterations")
                    else None,
                }
            )
            cursor += 1
        closed = (
            bool(group["steps"])
            and abs(group["steps"][-1]["time_s"] - group["target_s"]) <= EPS
        )
        check(
            closed == group["recovered"],
            "Original target has no matching final increment",
        )
    return result


def audit(folder: Path, axis: str, index=None, *, headers=None):
    """Read one case. Only complete matched failures may appear in events."""
    report = {"events": [], "pending": False}
    progress = locations.read(folder / "Progress.json")
    scope = progress["scope"]
    check(
        axis in ("XY", "YX")
        and progress["orientation"] == scope["orientation"] == axis
        and progress["layout"] == scope["layout"] == "M6"
        and len(set(scope["active_fvd_tags"])) == len(scope["active_fvd_tags"]) == 40,
        "Wrong M6 case",
    )
    settings = progress.get(
        "step_trial", {"test": "NormDispIncr", "tolerance": 1e-8, "max_iterations": 48}
    )
    check(
        settings["test"] == "NormDispIncr" and settings["tolerance"] > 0,
        "Unexpected convergence test",
    )
    planned = folder.parent.name == "GuardedPlan"
    if folder.parent.name in (
        "SevenCutback",
        "EarlyCutback",
        "GuardedCutback",
        "CarryHalves",
        "GuardedPlan",
    ):
        check("full_step_max_iterations" in settings, "Missing cutback policy")
    if "full_step_max_iterations" in settings:
        check(
            settings["full_step_max_iterations"] in (7, 8, 10)
            and (settings["full_step_max_iterations"] == 7)
            == (folder.parent.name == "SevenCutback")
            and (
                folder.parent.name != "SevenCutback"
                or (
                    settings.get("algorithm") == "Newton"
                    and settings.get("max_depth") == 7
                    and settings.get("adaptive_halving") is True
                    and settings.get("forced_microsteps") is False
                    and "planned_grid" not in settings
                    and "carry_halves" not in settings
                )
            )
            and (settings["full_step_max_iterations"] == 10)
            == (folder.parent.name in ("GuardedCutback", "CarryHalves", "GuardedPlan"))
            and settings.get("carry_halves", False)
            is (folder.parent.name == "CarryHalves")
            and ("plan_policy" in settings) == planned
            and (
                settings["full_step_max_iterations"] != 10
                or ("planned_grid" in settings) == planned
            )
            and settings["max_iterations"] == 24
            and settings["tolerance"] == 1e-7
            and settings.get("dt_s") == 0.01,
            "Unexpected early cutback settings",
        )
    if planned:
        if __package__:
            from .m6_substep_plan import verify_guarded
        else:
            from m6_substep_plan import verify_guarded
        verify_guarded(settings, axis)
    rows = commits(folder, progress, settings["tolerance"], report)
    sources = (
        journal(folder, "Rejected_Iterations.csv", report),
        warnings(folder.parent / (axis + ".err"), report),
        hinge.scan_lines(folder / "Rejected_Scans.jsonl.gz"),
    )
    for i, (attempt, log, raw) in enumerate(zip_longest(*sources), 1):
        if attempt is None or log is None or raw is None:
            report["pending"] = True
            break
        if float(attempt["committed_s"]) > progress["accepted_s"] + EPS or (
            report["pending"] and int(attempt["attempt"]) - i > len(rows)
        ):
            report["pending"] = True
            break
        if index is None:
            index = locations.source_index(folder, axis)
        if i == 1:
            check(
                index[0] == scope["model_sha256"]
                and index[-1] == set(scope["active_fvd_tags"]),
                "Cached index differs from the assembly",
            )
        entry = json.loads(raw)
        report["events"].append(
            event_at(i, attempt, log, entry, index, headers, rows, settings)
        )
        report.setdefault("regions", []).append(
            region(entry["scan"]["last_iterate_correction"], index, headers)
        )
    if report["events"]:
        try:
            report["intervals"] = intervals(report["events"], rows)
        except ValueError as exc:
            # A crossed or rounded target must not be shown as an exact recovery.
            report["interval_warning"] = str(exc)
    if progress["failed_attempts"] > len(report["events"]):
        report["pending"] = True
    if not report["pending"] and rows and "iterations" in rows[0]:
        report["cost"] = iteration_cost(rows, report["events"], settings)
    return report
