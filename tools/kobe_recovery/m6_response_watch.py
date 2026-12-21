"""Display verified M6 direct histories without writing to any solver directory."""

import argparse
import csv
import html
import json
import math
import os
import time
import zlib
from collections import Counter
from datetime import datetime

if __package__:
    from .m6_checks import rejected_count
    from .m6_committed_summary import summary
    from .m6_direct_queue import (
        AXES,
        CUTBACK_LABELS,
        DEST,
        FIELDS,
        NPT,
        PROFILE,
        TARGET,
        pace_estimates,
        read,
        remaining,
        stamp,
        trial_budget,
        trial_profile,
        write,
    )
    from .m6_direct_view import (
        comparison_file,
        direct_kobe_file,
        link_materials,
        material_file,
        mesh_file,
        snapshot_rows,
        stress_file,
        verify,
    )
    from .m6_substep_plan import PLAN_POLICY, verify_guarded
else:
    from m6_checks import rejected_count
    from m6_committed_summary import summary
    from m6_direct_queue import (
        AXES,
        CUTBACK_LABELS,
        DEST,
        FIELDS,
        NPT,
        PROFILE,
        TARGET,
        pace_estimates,
        read,
        remaining,
        stamp,
        trial_budget,
        trial_profile,
        write,
    )
    from m6_direct_view import (
        comparison_file,
        direct_kobe_file,
        link_materials,
        material_file,
        mesh_file,
        snapshot_rows,
        stress_file,
        verify,
    )
    from m6_substep_plan import PLAN_POLICY, verify_guarded

METRICS = (
    "Case",
    "Checked (s)",
    "s per 10 ms",
    "Wall Fz (kN)",
    "Strain (µε)",
    "FVDs",
    "Force (kN)",
    "Residual (kN)",
    "Moment (kN·m)",
    "Gap (%)",
)
UNAVAILABLE = ("—",) * (len(METRICS) - 1)
CANDIDATES = {path.name: path for path in CUTBACK_LABELS}


def destination(candidate):
    if candidate is None:
        return DEST
    if candidate not in CANDIDATES:
        raise ValueError("Unknown cutback candidate")
    path = CANDIDATES[candidate]
    if path.resolve() != path.absolute() or path.resolve() == DEST.resolve():
        raise ValueError("Redirected candidate directory")
    return path


def candidate_rows(dest, data):
    """Require the candidate's own reservation and queue labels, even before gravity."""
    start = read(dest / "Start.json")
    expected = trial_profile(dest)
    label = CUTBACK_LABELS[dest]
    ends = start.get("reuse_through")
    guarded = expected.get("plan_policy") == PLAN_POLICY
    if guarded or ends is not None:
        if (
            not isinstance(ends, list)
            or len(ends) != len(AXES)
            or any(type(t) not in (int, float) or not 0 < t <= TARGET for t in ends)
            or (not guarded and expected["full_step_max_iterations"] == 10)
        ):
            raise ValueError("Invalid cutback endpoints")
        if guarded:
            grids = start.get("planned_grids")
            if not isinstance(grids, dict) or set(grids) != set(AXES):
                raise ValueError("Required both GuardedPlan grids")
            for axis, end in zip(AXES, ends, strict=True):
                verify_guarded(dict(expected, planned_grid=grids[axis]), axis)
                if grids[axis]["through_s"] != end:
                    raise ValueError("Unmatched GuardedPlan endpoint")
    if (
        start["profile"] != expected
        or start["alongside"] is not False
        or ("planned_grids" in start) != guarded
        or data["controller"] != start["pid"]
        or [r[0] for r in data["rows"]]
        != [f"{prefix} {a}" for prefix in (label, "Direct") for a in AXES]
        or any(len(r) != len(FIELDS) for r in data["rows"])
    ):
        raise ValueError("Unexpected cutback queue or profile")
    data["candidate"] = dest.name
    data["budget"] = trial_budget(dest)
    return start


def candidate_receipt(p, start):
    settings = p["step_trial"]
    expected = start["profile"]
    reuse = start.get("reuse_through")
    axis = p["orientation"]
    return (
        settings["trial_sha256"] == start["trial"]
        and settings.get("plan_policy") == expected.get("plan_policy")
        and all(settings.get(k) == v for k, v in expected.items())
        and (
            expected.get("plan_policy") != PLAN_POLICY
            or settings.get("planned_grid") == start["planned_grids"][axis]
        )
        and settings.get("carry_halves", False) is expected.get("carry_halves", False)
        and (
            ("planned_grid" not in settings)
            if reuse is None
            else settings["planned_grid"]["axis"] == axis
            and settings["planned_grid"]["through_s"] == reuse[AXES.index(axis)]
        )
    )


def trial_links(data):
    if data.get("candidate"):
        return (
            '<p><a href="Progress.html">Queue progress and matched comparisons</a></p>'
        )
    records = (
        '<p><a href="Recorders.html" target="_blank" rel="noopener">Open all recorders '
        "· base shear, roof displacement, storey drifts and force–deformation loops</a></p>"
        if (DEST / "Recorders.html").is_file()
        else ""
    )
    review = (
        '<p><a href="Solver_Review.html" target="_blank" rel="noopener">Thesis review · timing evidence, wall properties, dampers and braces</a></p>'
        if (DEST / "Solver_Review.html").is_file()
        else ""
    )
    materials = (
        '<p><a href="Materials.html" target="_blank" rel="noopener">Material register · tables, Excel and Word</a></p>'
        if material_file(DEST) is not None
        else ""
    )
    studies = []
    for path, title in (
        (comparison_file(DEST), "M0–M6 screening"),
        (mesh_file(DEST), "Mesh check"),
        (stress_file(DEST), "Stress checks"),
        (direct_kobe_file(DEST), "Direct Kobe pilots"),
    ):
        if path is not None:
            url = html.escape(
                os.path.relpath(path, DEST).replace(os.sep, "/"), quote=True
            )
            studies.append(
                f'<a href="{url}" target="_blank" rel="noopener">{title}</a>'
            )
    screening = "<p>" + " · ".join(studies) + "</p>" if studies else ""
    return screening + records + review + materials + candidate_link()


def active_elapsed(receipt, intervals):
    """Remove only confirmed sleep inside a complete recorded worker gap."""
    elapsed = float(receipt["elapsed_dynamic_s"])
    accepted = float(receipt["accepted_s"])
    if not all(math.isfinite(x) and x >= 0 for x in (elapsed, accepted)):
        raise ValueError("Invalid timer")
    prior = 0.0
    for event in intervals:
        left, right = event["previous"], event["following"]
        start, end = event["sleep_utc_s"], event["wake_utc_s"]
        if not (
            event["source"] == "Windows Power-Troubleshooter, event 1"
            and prior <= left["wall"] <= start < end <= right["wall"]
            and 0 <= left["elapsed_s"] < right["elapsed_s"]
            and 0 <= left["t"] < right["t"]
            and right["elapsed_s"] - left["elapsed_s"] >= end - start
        ):
            raise ValueError("Unverified or overlapping sleep interval")
        prior = right["wall"]
        if accepted + 1e-9 >= right["t"]:
            if receipt["elapsed_dynamic_s"] + 1.0 < right["elapsed_s"]:
                raise ValueError("Sleep interval belongs to a different run")
            elapsed -= end - start
    if not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("Invalid running time")
    return elapsed


def metrics(label, r, intervals=()):
    if not r:
        return (label, *UNAVAILABLE)
    speed = r["receipt"]["wall_s_per_10ms"]
    if intervals:
        receipt = r["receipt"]
        speed = active_elapsed(receipt, intervals) * 0.01 / receipt["accepted_s"]
    wall = r["wall_405"]
    fvd = r["fvd"]
    residual = r["residual"]
    gap = r["energy"]["gap_to_peak_input"]
    return (
        label,
        f"{r['end_s']:.2f}",
        f"{speed:.2f}",
        f"{wall['Fz_kN']['signed']:,.1f}",
        f"{wall['vertical_strain']['signed'] * 1e6:,.2f}",
        str(fvd["finite_tags"]),
        f"{fvd['force_kN']['peak_abs']:,.4g}",
        f"{residual['force_kN']['peak_abs']:.4g}",
        f"{residual['moment_kNm']['peak_abs']:.4g}",
        "—" if gap is None else f"{gap * 100:.4g}",
    )


def override_holds(data, hold, now):
    for row in data["rows"][2:]:
        axis = row[0].split()[-1]
        info = hold.get("cases", {}).get(axis, {})
        if info.get("status") == "Paused in memory":
            row[1] = (
                "Paused in memory"
                if 0 <= now - hold.get("updated", 0) < 90
                else "Verify pause"
            )
            row[-1] = "—"
    return data


def table(names, rows):
    def cells(tag, values):
        return (
            "<tr>"
            + "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)
            + "</tr>"
        )

    return (
        "<div><table>"
        + cells("th", names)
        + "".join(cells("td", r) for r in rows)
        + "</table></div>"
    )


RETRIES = (
    "Case",
    "In window",
    "3.45 s NPT",
    "Attempt end (s)",
    "Leading DOF",
    "Header",
    "Norm / limit",
    "Next ms",
    "Attempt",
)
LOW, HIGH = 2.45, 3.45


def in_window(values):
    return [r for r in values if LOW - 1e-9 <= r["start_s"] < HIGH - 1e-9]


def latest_text(axis, report):
    if (
        report.get("pending")
        or report.get("linear_error")
        or report.get("interval_warning")
    ):
        return interval_text(axis, report)
    latest = report.get("events", [])
    if latest and latest[-1]["start_s"] >= HIGH - 1e-9:
        last = latest[-1]
        state = "reached" if last["recovered"] else "open"
        return (
            f"{axis} · Latest retry #{last['failure_index']} · {last['start_s']:.8g}–{last['target_s']:.8g} s {state}"
            f" · {last['node']} {last['dof']} · {last['algorithm']} · {last['iterations']} iterations"
        )
    return interval_text(axis, report)


def interval_text(axis, report):
    if report.get("linear_error"):
        return f"{axis} · {report['linear_error']}"
    if report.get("pending"):
        return f"{axis} · Checking the latest interval"
    if report.get("interval_warning"):
        return f"{axis} · Verify original interval and accepted clocks"
    groups = in_window(report.get("intervals", []))
    if not groups:
        return f"{axis} · No verified cutbacks in the window"
    last = groups[-1]
    trials = last["failures"]
    first = f"#{trials[0]}" + (f"–{trials[-1]}" if len(trials) > 1 else "")
    steps = last["steps"]
    if len(steps) > 5:
        accepted = (
            f"{len(steps)} steps, minimum {min(t['dt_s'] for t in steps) * 1000:.5g} ms"
        )
    else:
        accepted = (
            (" + ".join(f"{t['dt_s'] * 1000:.5g}" for t in steps) + " ms")
            if steps
            else "No step accepted yet"
        )
    count = sum(g["recovered"] for g in groups)
    status = "reached" if last["recovered"] else "still open"
    share = report.get("cost", {}).get("window", {}).get("rejected_pct")
    suffix = (
        f" · Rejected attempts used {share:.0f}% of window iterations"
        if share is not None
        else ""
    )
    return (
        f"{axis} · {count}/{len(groups)} intervals recovered · {first} · "
        f"Original {last['start_s']:.9g}–{last['target_s']:.9g} s {status} · {accepted}{suffix}"
    )


def interval_table(data):
    groups = []
    for axis, report in data["rejections"].items():
        if report.get("interval_warning") or report.get("pending"):
            continue
        by_id = {r["failure_index"]: r for r in report["events"]}
        for g in reversed(report.get("intervals", [])):
            ids = g["failures"]
            rejected = [by_id[i] for i in ids]
            steps = g["steps"]
            groups.append(
                (
                    axis,
                    f"{g['start_s']:.9g}–{g['target_s']:.9g}",
                    "Reached" if g["recovered"] else "Open",
                    " → ".join(f"#{i}" for i in ids),
                    " → ".join(f"{r['node']} {r['dof']}" for r in rejected),
                    " → ".join(
                        f"Header {r['header']['object']} {r['header']['story']}"
                        if r.get("header")
                        else attachment(r)
                        for r in rejected
                    ),
                    sum(r["iterations"] for r in rejected),
                    " → ".join(f"{r['dt_s'] * 1000:.6g}" for r in rejected),
                    " → ".join(f"{r['dt_s'] * 1000:.6g}" for r in steps) or "—",
                    " → ".join(str(r["iterations"] or "—") for r in steps) or "—",
                    " → ".join(f"{r['time_s']:.9g}" for r in steps) or "—",
                )
            )
    if not groups:
        return ""
    return (
        "<h2>Original intervals and accepted subdivisions</h2>"
        "<p>One failed increment can produce several rejected attempts. An interval closes only "
        "when a committed step reaches the original target. A shorter retry can finish first. "
        "Read each row left to right to match the node with a nearby opening or wall. "
        "The accepted durations show how the solver recovered. These locations alone cannot "
        "distinguish a local mechanism from a correction transmitted through a shared joint.</p>"
        + table(
            (
                "Case",
                "Original s",
                "Interval",
                "Rejections",
                "Leading DOF",
                "Paired header or attached objects",
                "Iterations rejected",
                "Rejected ms",
                "Accepted ms",
                "Accepted iterations",
                "Accepted times s",
            ),
            groups,
        )
    )


def region_text(report, index):
    regions = report.get("regions", [])
    if not regions or not 0 <= index < len(regions):
        return "—"
    info = regions[index]
    labels = []
    if info["common_walls"]:
        labels.append(f"All {info['ranked']} touch " + ", ".join(info["common_walls"]))
    for name, ranks in info.get("wall_ranks", {}).items():
        if name not in info["common_walls"]:
            labels.append(name + " at ranks " + ", ".join(map(str, ranks)))
    if info["paired_headers"]:
        labels.append("Paired ends " + ", ".join(info["paired_headers"]))
    if info["partial_lead_headers"]:
        labels.append("Incomplete pair " + ", ".join(info["partial_lead_headers"]))
    return " · ".join(labels) or "Unresolved"


def header_label(event):
    if j := event.get("jamb"):
        return f"{j['object']} jamb"
    return event.get("header", {}).get("object", "—")


def attachment(event):
    label = ", ".join(event["members"])
    if j := event.get("jamb"):
        label += f" · {j['spandrel']} {j['bay']} {j['story']} · lower {j['side']} jamb"
    return label


def retry_row(axis, report, t, eta):
    events = report["events"]
    subset = in_window(events)
    count = str(len(subset)) if t >= LOW - 1e-9 else "Before"
    if report["pending"]:
        return (axis, "Checking", eta, *("—",) * 5, "Pending")
    if not subset:
        return (axis, count, eta, *("—",) * 6)
    r = subset[-1]
    return (
        axis,
        count,
        eta,
        f"{r['target_s']:.7f}".rstrip("0").rstrip("."),
        f"{r['node']} {r['dof']}",
        header_label(r),
        f"{r['norm'] / r['limit']:.3g}×",
        "—" if r["next_s"] is None else f"{r['next_dt_s'] * 1000:.6g}",
        "Reached" if r["recovered"] else "Unreached",
    )


def retry_table(data):
    if not data.get("retry_rows"):
        return ""
    notes = []
    for axis, report in data["rejections"].items():
        events = in_window(report["events"])
        if report["pending"]:
            notes.append(
                f"{axis} · Checking the rejection log and the next accepted state."
            )
        elif events:
            r = events[-1]
            src = attachment(r)
            coords = ", ".join(f"{v:g}" for v in r["xyz"])
            header = r.get("header")
            extra = (
                f" · Header {header['object']} on storey {header['story']} · j−i correction {header['correction_j_minus_i_m'] * 1000:+.6g} mm"
                if header
                else ""
            )
            notes.append(
                f"{axis} · {r['algorithm']} {r['code']} after {r['iterations']} iterations · norm {r['norm']:.5g} / limit {r['limit']:.5g} · {src} at ({coords}) m{extra}."
            )
    return (
        "<h2>Rejected attempts &amp; recovery · 2.45–3.45 s</h2>"
        + table(RETRIES, data["retry_rows"])
        + "<p>"
        + "<br>".join(html.escape(line) for line in data.get("interval_lines", ()))
        + "</p>"
        + "<p>"
        + "<br>".join(html.escape(n) for n in notes)
        + "</p>"
        + '<a target="_blank" href="Retry_History.html">Review each rejected attempt</a>'
        + layout_link(data)
        + trial_links(data)
        + "<small>Counts use attempt start time. The 3.45 s estimate needs two minutes of accepted timing and uses up to the last 30 minutes. The last target may precede this interval. A smaller accepted step can leave a target unreached. Leading corrections describe iterations, not damage.</small>"
    )


def reversal_links(data):
    """Expose the optional local study only for its matching XY event."""
    xy = data.get("rejections", {}).get("XY", {})
    if xy.get("pending") or not xy.get("events"):
        return ""
    folder = DEST.parent / "Direct_W42"
    try:
        raw = json.loads((folder / "W42.json").read_bytes())
        event = raw["direct_event"]

        # The original 722 receipt predates the optional jamb annotations.
        # Compare every recorded field, ignoring only the two newer annotations
        # if the archived header did not contain them.
        def same_event(row):
            h = dict(row.get("header") or {})
            for key in ("depth_m", "spandrel"):
                if key not in event["header"]:
                    h.pop(key, None)
            return event == {**row, "header": h}

        if (
            not any(same_event(row) for row in xy["events"])
            or event["header"]["object"] != "722"
            or abs(event["start_s"] - 2.54) > 1e-9
            or not event["recovered"]
            or not (folder / "W42.png").is_file()
        ):
            return ""
    except (KeyError, TypeError, OSError, ValueError, AttributeError):
        return ""
    return """<p><a href="../Direct_W42/W42.png">XY · opening 722 at 2.54 s · slip and shear</a> ·
<a href="../Direct_W42/W42.json">Six local solver controls</a><br>
The recorded spring unloaded after a force plateau. The local controls use recorded force and slip
as input. They cannot independently predict building response.</p>"""


def layout_link(data):
    if data.get("level_layout"):
        return '<p><a target="_blank" href="Level_Layout.html">Storeys 13 and 25 · FVD bays, spandrels and jambs</a></p>'
    return ""


def candidate_link():
    return "".join(
        f'<p><a href="../{folder}/Progress.html">Separate {budget}/24 trial · progress and ETA</a></p>'
        for folder, budget in (
            ("EarlyCutback", 8),
            ("GuardedCutback", 10),
            ("CarryHalves", "carry 10"),
            ("GuardedPlan", "same-axis plan 10"),
        )
        if (DEST.parent / folder / "Progress.html").is_file()
    )


def pace_line(axis, report):
    """Summarize scenarios in active wall time, excluding documented sleep."""
    p = report.get("pace")
    if not p or report.get("pending"):
        return f"{axis} · Finish estimate held until fresh accepted progress"
    text = f"{axis} · Mean {p['mean_s_per_10ms']:.1f} s per 10 ms → {p['remaining_hours_mean']:.1f} h left"
    if "recent_s_per_10ms" not in p:
        return text + " · Collecting recent pace"
    return text + (
        f" · Last {p['recent_duration_s'] / 60:.1f} min {p['recent_s_per_10ms']:.1f} s per 10 ms"
        f" → {p['remaining_hours_recent']:.1f} h · 60/40 estimate {p['remaining_hours']:.1f} h"
    )


def pace_table(data):
    if data.get("historical"):
        return ""
    rows = []
    for axis, report in data.get("rejections", {}).items():
        p = report.get("pace")
        if not p or report.get("pending"):
            continue
        recent = "recent_s_per_10ms" in p
        rows.append(
            (
                axis,
                f"{p['mean_s_per_10ms']:.1f}",
                f"{p['remaining_hours_mean']:.1f}",
                f"{p['recent_duration_s'] / 60:.1f}" if recent else "Collecting",
                f"{p['recent_s_per_10ms']:.1f}" if recent else "—",
                f"{p['remaining_hours_recent']:.1f}" if recent else "—",
                f"{p['remaining_hours']:.1f}",
            )
        )
    if not rows:
        return ""
    return (
        '<section id="pace"><h2>How much time remains if this pace continues?</h2>'
        + table(
            (
                "Case",
                "Mean s / 10 ms",
                "Mean hours left",
                "Recent min",
                "Recent s / 10 ms",
                "Recent hours left",
                "Estimated hours left",
            ),
            rows,
        )
        + "<p>The finish estimate uses 60% of the mean cost since shaking began and 40% of the recent cost. "
        "Until at least three observations span five active minutes it uses the mean alone. "
        "The recent window covers up to 30 active minutes of accepted progress. A cluster of retries can raise this estimate sharply. "
        "Each orientation has its own clock. Concurrent finish times overlap.</p></section>"
    )


def retry_focus(data):
    """Count leading corrections once per failed attempt in the study window."""
    rows = []
    direct = not data.get("candidate")
    for axis, report in data["rejections"].items():
        if report.get("pending") or report.get("linear_error"):
            continue
        history = report.get("events", [])
        for period, events in (
            ("2.45–3.45 s", in_window(history)),
            ("From 3.45 s", [e for e in history if e["start_s"] >= HIGH - 1e-9]),
        ):
            if not events:
                continue
            leaders = Counter(
                f"{e['node']} {e['dof']}" for e in events if e.get("node") is not None
            )
            counts = Counter()
            exhausted = 0
            for e in events:
                if e.get("header"):
                    counts["paired"] += 1
                elif e.get("jamb"):
                    counts["jamb"] += 1
                elif e.get("members") and all(
                    name.startswith("SHEAR WALL ") for name in e["members"]
                ):
                    counts["wall"] += 1
                else:
                    counts["other"] += 1
                if (
                    e.get("exhausted")
                    and e.get("iterations") == 24
                    and e.get("code") == -3
                    and e.get("algorithm") == "Newton"
                    and abs(e["dt_s"] - 0.01) < 1e-9
                ):
                    exhausted += 1
            rows.append(
                (
                    axis,
                    period,
                    len(events),
                    counts["paired"],
                    counts["jamb"],
                    counts["wall"],
                    counts["other"],
                    ", ".join(f"{node} × {n}" for node, n in leaders.most_common(3))
                    or "—",
                    *((exhausted, 14 * exhausted) if direct else ()),
                )
            )
    if not rows:
        return ""
    return (
        "<h2>Where to inspect first</h2>"
        + table(
            (
                "Case",
                "Attempt start",
                "Retries",
                "Paired header",
                "Jamb",
                "Wall only",
                "Other",
                "Most frequent leading DOFs",
                *(("Exhausted 10 ms", "Iterations above 10") if direct else ()),
            ),
            rows,
        )
        + "<p>Each rejection counts once, from left to right by the first matching location. "
        "Check the accepted slip and shear at openings, then wall strains and the largest free force and moment residuals at the same times. "
        "A leading correction alone cannot identify damage or the cause of nonconvergence.</p>"
        + (
            "<p>The last column counts iterations 11–24 on exhausted full Newton steps. "
            "The guarded trial cuts those attempts at 10. A separate repeat can also reuse the verified subdivision times for the same orientation. "
            "It recomputes gravity and all response states. Neither count predicts seconds saved in the building.</p>"
            if direct
            else ""
        )
    )


def cost_table(data):
    rows = []
    for axis, report in data["rejections"].items():
        if report.get("pending"):
            continue
        for scope, c in report.get("cost", {}).items():
            if c["total_iterations"]:
                rows.append(
                    (
                        axis,
                        "Since start" if scope == "all" else "2.45–3.45 s",
                        c["accepted_full_steps"],
                        c["rejected_full_steps"],
                        c["max_full_iterations"] or "—",
                        c["max_substep_iterations"] or "—",
                        c["rejected_iterations"],
                        c["total_iterations"],
                        f"{c['rejected_pct']:.1f}%",
                    )
                )
    if not rows:
        return ""
    explanation = (
        f"<p>{html.escape(data['candidate'])} allows {html.escape(data['budget'])}. "
        "Additional subdivisions can change the response and total cost.</p>"
        if data.get("candidate")
        else "<p>Direct attempts allow 24 iterations. The separate guarded trial stops a "
        "10 ms attempt after 10 iterations and retains 24 on smaller steps. "
        "Each exhausted full step would avoid up to 14 outer iterations on that "
        "attempt. New substeps can change the subsequent response and total cost.</p>"
    )
    return (
        "<h2>Where the solver spends iterations</h2>"
        "<p>Counts cover recorded attempts by start time through this snapshot. "
        "Each rejected attempt adds solve work before the clock advances. "
        "The percentage measures outer iterations. Elapsed time also includes "
        "line searches, rebuilding the analysis and recording results.</p>"
        + explanation
        + table(
            (
                "Case",
                "Period",
                "10 ms accepted",
                "10 ms rejected",
                "Most iterations at 10 ms¹",
                "Most on a substep¹",
                "Rejected iterations",
                "All iterations",
                "Rejected share",
            ),
            rows,
        )
        + "<p>¹ Maximum on an accepted step. A short step can need more iterations "
        "than an entire 10 ms interval.</p>"
    )


def history_html(data):
    entries = []
    owners = []
    work = []
    for axis, report in data["rejections"].items():
        for r in reversed(report["events"]):
            h = r.get("header")
            entries.append(
                (
                    axis,
                    r["failure_index"],
                    f"{r['start_s']:.8g}",
                    f"{r['target_s']:.8g}",
                    f"{1000 * r['dt_s']:.6g}",
                    r["algorithm"],
                    r["code"],
                    r["iterations"],
                    f"{r['norm']:.6g}",
                    f"{r['limit']:.3g}",
                    f"{r['norm_deltaR']:.6g}",
                    f"{r['node']} {r['dof']}",
                    attachment(r),
                    region_text(report, r["failure_index"] - 1),
                    ", ".join(f"{v:g}" for v in r["xyz"]),
                    f"{r['correction']:+.5g} {r['unit']}",
                    f"{h['object']} · {h['story']}" if h else "—",
                    f"{1000 * h['correction_j_minus_i_m']:+.6g}" if h else "—",
                    "40 matched" if r["rollback40"] else "Review",
                    "—" if r["next_s"] is None else f"{r['next_s']:.9g}",
                    "Reached" if r["recovered"] else "Unreached",
                    " ".join(f"{x:.5g}" for x in (r.get("test_norms") or ()))
                    or "Unavailable",
                )
            )
        sample = data.get("results", {}).get(axis, {})
        energy = sample.get("energy", {})
        if "integrated_device_kJ" in energy:
            work.append(
                (
                    axis,
                    sample["end_s"],
                    f"{energy['device_kJ']:.6g}",
                    f"{energy['integrated_device_kJ']:.6g}",
                    f"{energy['device_work_difference_kJ']['peak_abs']:.3g}",
                )
            )
        for k in ("force_kN", "moment_kNm"):
            v = data.get("results", {}).get(axis, {}).get("residual", {}).get(k)
            if v and "owner" in v:
                owners.append(
                    (axis, k, f"{v['signed']:+.6g}", v["time_s"], v["owner"], v["dof"])
                )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>Kobe M6 · rejection history</title>
<style>body{{margin:2em;color:#18334a;font:15px/1.5 system-ui}}p{{max-width:78em}}div{{overflow:auto;max-height:55vh}}
table{{border-spacing:0;font-variant-numeric:tabular-nums}}td,th{{padding:6px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #dbe3eb}}
th{{background:#203e58;color:white;position:sticky;top:0}}tr:nth-child(even){{background:#eef7f5}}a{{color:#00665d}}</style>
<a href="Evidence.html">Live response and ETA</a> · {html.escape(data["sample_npt"])} · Reload for a new snapshot
<h1>{html.escape(data.get("candidate", "Optimized"))} Kobe M6 · rejected steps</h1>
<p>{html.escape(data["audit"])}</p>
{layout_link(data)}
{trial_links(data)}
{pace_table(data)}
{retry_focus(data)}
{cost_table(data)}
{interval_table(data)}
<h2>Individual attempts</h2>
<p>Paired ends means the scan retained vertical corrections on both sides of a shear spring. An incomplete pair cannot establish relative movement. Shared wall membership localizes the corrections without identifying a material failure.</p>
<p>Newton and line search check the displacement increment. Compare the norm with its limit.
The mixed residual norm from the solver log has no single force unit. A jamb marks a shared wall and coupling-beam endpoint. The paired header column requires both vertical spring ends and an adjacent leading slab rotation in the same retained correction. The correction is not an accepted slip.
The rollback column checks all 40 device responses after rollback. Inspect accepted forces separately.</p>
{table(("Case", "#", "Start s", "Target s", "Step ms", "Method", "Code", "Iterations", "Norm", "Limit", "Norm ΔR", "Node / DOF", "Attached to", "Other retained corrections", "XYZ m", "Correction", "Paired header · storey", "j−i mm", "Rollback", "Next s", "Target", "Retained test norms"), entries)}
{"" if data.get("candidate") else reversal_links(data)}
<h2>Largest residuals on accepted steps</h2>
{table(("Case", "Quantity", "Signed peak", "At s", "Node", "DOF"), owners)}
<p>DOFs 1–3 are translations along X, Y and Z. DOFs 4–6 are rotations about those axes. Signed values are unbalanced equation components, not member forces. The peak can occur on a step with no rejection. A low energy gap does not resolve local imbalance.</p>
<h2>Work across all 40 damper links</h2>
{table(("Case", "Through s", "Native kJ", "Integrated kJ", "Peak difference kJ"), work)}
<p>Trapezoidal integration of signed basic force against relative link displacement includes every accepted subdivision. The work includes elastic storage. Both calculations use the same model.</p>
<a href="Evidence.json">Verified rows and event data</a></html>"""


class RetryMonitor:
    """Cache validated model ownership only. Read time-dependent records afresh."""

    def __init__(self):
        self.geometry = {}
        self.layout = None
        self.journals = {}
        self.samples = {a: [] for a in AXES}
        self.intervals = {a: [] for a in AXES}

    def events(self, folder, axis):
        if __package__:
            from . import m6_header_corrections, m6_locations, m6_retry_audit
        else:
            import m6_header_corrections
            import m6_locations
            import m6_retry_audit

        sources = [
            folder / f
            for f in (
                "model/OpenSees_Complete_Model_Data_V118.json",
                "model/OpenSees_Complete_Element_Map_V118.json",
                "M6_Coupling_Research_Demand.json",
                "Native_Assembly_And_Gravity.json",
                "Failure_Window_Gauges.json",
                "Base_Transfer.json",
                "Native_Device_Assignment.json",
            )
        ]

        def key():
            return tuple(
                (p.resolve(), p.stat().st_size, p.stat().st_mtime_ns) for p in sources
            )

        before = key()
        if axis not in self.geometry:
            index = m6_locations.source_index(folder, axis)
            headers, _ = m6_header_corrections.inventory(folder)
            if key() != before:
                raise ValueError("Case changed during indexing")
            self.geometry[axis] = (before, index, headers)
        stamp0, index, headers = self.geometry[axis]
        if stamp0 != before:
            raise ValueError("Source files changed during monitoring")
        try:
            return self.audit_if_changed(
                folder, axis, index, headers, m6_retry_audit.audit
            )
        except m6_retry_audit.LinearSolveError as error:
            return {"events": [], "pending": True, "linear_error": str(error)}

    def audit_if_changed(self, folder, axis, index, headers, audit):
        """Cache only matched immutable report contents until any input advances."""
        files = [
            folder / name
            for name in (
                "Progress.json",
                "Committed_Iterations.csv",
                "Rejected_Iterations.csv",
                "Rejected_Scans.jsonl.gz",
            )
        ] + [folder.parent / (axis + ".err")]

        def revision():
            values = []
            for path in files:
                try:
                    st = path.stat()
                except FileNotFoundError:
                    values.append(None)
                else:
                    values.append((st.st_ino, st.st_size, st.st_mtime_ns))
            return tuple(values)

        before = revision()
        if axis in self.journals and self.journals[axis][0] == before:
            return dict(self.journals[axis][1])
        result = audit(folder, axis, index, headers=headers)
        if not result["pending"] and before == revision():
            self.journals[axis] = before, dict(result)
        else:
            self.journals.pop(axis, None)
        return result

    def publish_layout(self, data):
        dest = destination(data.get("candidate"))
        if not all(
            a in self.geometry and data["rejections"].get(a, {}).get("events")
            for a in AXES
        ):
            return
        if __package__:
            from . import m6_level_layout as layouts
        else:
            import m6_level_layout as layouts
        if self.layout is None:
            self.layout = layouts.compare(dest, self.geometry["YX"][2])
        write(
            dest / "Level_Layout.html",
            layouts.page(
                self.layout,
                data["rejections"],
                comparison=(dest / "X_Bay_Comparison.html").is_file(),
            ),
        )
        data["level_layout"] = self.layout["sha256"]

    def inspect(self, folder, axis, p, upper, now, stale):
        # The journal advances on failure. Progress advances only on commit.
        n = rejected_count(folder, p)
        t = p["accepted_s"]
        report = self.events(folder, axis) if n else {"events": [], "pending": False}
        report = dict(report)
        if len(report["events"]) != n:
            report["pending"] = True
        if read(folder / "Progress.json") != p:
            report["pending"] = True
        if abs(t - float(upper[2])) > 5.1e-7:
            report["pending"] = True
        upper[3] = str(n)
        if upper[1] in ("DYNAMIC", "Awaiting step"):
            if report.get("linear_error"):
                upper[1] = "Check linear solve"
            elif report["pending"]:
                upper[1] = "Checking records"
            elif n > p["failed_attempts"]:
                upper[1] = "Retrying"
        if (
            upper[1] == "DYNAMIC"
            and now - (folder / "Progress.json").stat().st_mtime > 180
        ):
            upper[1] = "Awaiting step"
        if stale or upper[1] != "DYNAMIC":
            upper[-1] = "—"
        eta = "Reached" if t >= HIGH - 1e-9 else "—"
        samples = self.samples[axis]
        path = folder.parent / "Window_245_345" / "Sleep_Intervals.json"
        intervals = [event[axis] for event in read(path)] if path.is_file() else []
        elapsed = active_elapsed(p, intervals)
        if intervals != self.intervals[axis]:
            samples.clear()
            self.intervals[axis] = intervals
        if intervals:
            p = dict(p, elapsed_dynamic_s=elapsed)
        if samples and (t < samples[-1][1] or elapsed < samples[-1][0]):
            raise ValueError("Worker time decreased")
        if not samples or samples[-1][1] != t:
            samples.append((elapsed, t))
            samples[:] = [s for s in samples if elapsed - s[0] <= 1800]
        # Recompute the finish using observed rates even with an older queue process.
        if upper[-1] != "—" and not report["pending"]:
            age = now - (folder / "Progress.json").stat().st_mtime
            left = remaining(p, age, samples)
            if left is None:
                upper[-1] = "—"
            else:
                report["pace"] = pace_estimates(p, age, samples)
                upper[-1] = stamp(now + left)
        if eta == "—" and upper[-1] != "—" and not report["pending"]:
            # Do not fall back to the fast initial average when retries slow the clock.
            wall0, t0 = samples[0]
            if elapsed - wall0 >= 120 and t > t0:
                rate = (elapsed - wall0) / (t - t0)
                eta = stamp(now + (HIGH - t) * rate)
        return report, retry_row(axis, report, t, eta)


def render(data, now):
    candidate = data.get("candidate")
    title = (
        f"M6 · {html.escape(candidate)} · Kobe nonlinear histories"
        if candidate
        else "M6 · Kobe nonlinear histories"
    )
    note = (
        "The lower table and retries cover only the candidate pair. Direct rows are reference clocks."
        if candidate
        else "Check the current worker state before interpreting any pause."
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="refresh" content="20"><title>M6 · Kobe nonlinear results</title>
<style>body{{font:15px/1.45 system-ui;color:#18334a;background:#fff;max-width:1160px;margin:14px auto;padding:0 12px}}
header{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;border-bottom:3px solid #088073}}h1{{font-size:22px}}
h2{{font-size:17px;margin:16px 0 7px}}div{{overflow:auto}}table{{border-collapse:collapse;width:100%;text-align:right;font-variant-numeric:tabular-nums}}
td,th{{padding:7px 9px;border-bottom:1px solid #d8e0eb;white-space:nowrap}}th{{background:#203e58;color:white;font-size:13px}}td:first-child,th:first-child{{text-align:left}}
tr:nth-child(2),tr:nth-child(3){{background:#e8f7f3}}small{{color:#465d6e}}a{{color:#00665d;margin-right:1.2em}}
#age{{color:#994619}}</style>
<header><h1>{title}</h1><b>{data["updated"]} · <span id="age">{"Historical snapshot" if data.get("historical") else ""}</span></b></header>
<p>Full 40.94 s target · 25 storeys · 32 supports · 40 FVDs · 10 ms adaptive · 10⁻⁷ · {html.escape(data.get("budget", "24 iterations"))}</p>
{table(FIELDS, data["rows"])}
{pace_table(data)}
{retry_table(data)}
<h2>Peaks through the last verified sample</h2>
{table(METRICS, data["metrics"])}
<p>{html.escape(data["audit"])}</p>
<small>¹ The upper table shows the latest recorded residual. The lower table includes every accepted subdivision through the checked time. Wall 405 shows signed peaks at the bottom cut and the vertical strain gauges. Device force is the maximum magnitude across the 40 dampers. Residuals are separate maxima across free equations. Gap is peak absolute energy error divided by peak absolute input work. Small early inputs can exaggerate percentages.</small>
<p><small>Time per 10 ms includes retries and excludes gravity. {"The display also excludes recorded Windows sleep. Raw logs retain elapsed time." if data.get("sleep_adjusted") else ""} Finish times are estimates from accepted progress. They can change rapidly with shaking and memory pressure. {note} These partial results do not establish structural safety or engineering acceptance.</small></p>
<p><a target="_blank" href="Evidence.html">Full view</a><a target="_blank" href="../Timing.html">Timing study</a><a target="_blank" href="Evidence.json">Numerical evidence</a></p>
<script>if(Date.now()/1000-{now:.2f}>90){{document.getElementById('age').textContent='Historical snapshot · check controller';document.querySelectorAll('table:first-of-type td:nth-child(2)').forEach(e=>{{if(e.closest('table')===document.querySelector('table')&&!['FAILED','FULL SOLVER COMPLETE'].includes(e.textContent))e.textContent='Historical'}});document.getElementById("pace")?.remove();document.querySelectorAll("table td:last-child, table td:nth-child(3)").forEach(e=>{{if((e.closest("table")===document.querySelector("table") && e.cellIndex===6) || (e.closest("table").rows[0].cells[2].textContent==="3.45 s NPT" && e.cellIndex===2 && e.textContent!=="Reached"))e.textContent='—'}})}}</script></html>"""


def publish(cache, monitor=None, *, candidate=None):
    monitor = monitor or RetryMonitor()
    now = time.time()
    dest = destination(candidate)
    live = dest / "Live.json"
    data = read(live)
    data.pop("candidate", None)
    data.pop("budget", None)
    start = candidate_rows(dest, data) if candidate else None
    if candidate and any(
        item.get("folder") != str(dest / a) for a, item in cache.items()
    ):
        raise ValueError("Mixed trial evidence cache")
    hold = dest / "Reference_Hold.json"
    if not candidate and hold.exists():
        override_holds(data, read(hold), now)
    warnings = []
    data["rejections"] = {}
    data["retry_rows"] = []
    stale = now - live.stat().st_mtime > 90 and not (dest / "Exit.json").exists()
    if stale:
        warnings.append("Queue update is stale. Check the worker processes.")
        for row in data["rows"]:
            row[-1] = "—"
    for axis in AXES:
        folder = dest / axis
        path = folder / "Progress.json"
        if candidate and path.resolve() != path.absolute():
            raise ValueError("Redirected candidate receipt")
        if not path.exists():
            if candidate:
                cache.pop(axis, None)
            continue
        p = read(path)
        label = CUTBACK_LABELS[dest] if candidate else "Trial"
        upper = next(row for row in data["rows"] if row[0] == label + " " + axis)
        validated = False
        if len(upper) == len(FIELDS) and p.get("status") in (
            "DYNAMIC",
            "FAILED",
            "FULL SOLVER COMPLETE",
        ):
            try:
                if (
                    p.get("layout") != "M6"
                    or p.get("orientation") != axis
                    or p["target_s"] != TARGET
                    or (
                        not candidate_receipt(p, start)
                        if candidate
                        else "full_step_max_iterations" in p["step_trial"]
                    )
                    or any(p["step_trial"][k] != v for k, v in PROFILE.items())
                ):
                    raise ValueError("Invalid M6 case or integration settings")
                validated = True
                report, display = monitor.inspect(folder, axis, p, upper, now, stale)
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                IndexError,
                RuntimeError,
                ImportError,
                csv.Error,
                zlib.error,
            ) as err:
                warnings.append(
                    f"{axis} · Retry evidence unavailable ({type(err).__name__})."
                )
                report = {"events": [], "pending": True}
                display = retry_row(axis, report, 0, "—")
                upper[-1] = "—"
                if upper[1] == "DYNAMIC":
                    upper[1] = "Verify retries"
            data["rejections"][axis] = report
            data["retry_rows"].append(display)
            if report.get("linear_error"):
                warnings.append(interval_text(axis, report))
            elif report["pending"]:
                warnings.append(f"{axis} · Checking the latest records.")
        if candidate and not validated:
            cache.pop(axis, None)
            continue
        stop = math.floor(100 * min(float(upper[2]), p["accepted_s"]) + 1e-5) / 100
        if stop < 0.01:
            continue
        try:
            if (
                p["orientation"] != axis
                or not p.get("step_trial")
                or p["target_s"] != TARGET
            ):
                raise ValueError("Unexpected trial identity")
            previous = cache.get(axis)
            interval = 0.01 if p["accepted_s"] < 0.50 else 0.10
            if (
                not previous
                or stop - previous["end_s"] >= interval - 1e-9
                or (
                    stop > previous["end_s"]
                    and (
                        p["failed_attempts"] != previous["failed_attempts"]
                        or previous["end_s"] < HIGH <= stop
                    )
                )
                or p["status"] != previous["receipt"]["status"]
            ):
                current = summary(folder, stop)
                if current["incomplete_tail"]:
                    warnings.append(axis + " still writing the latest interval.")
                else:
                    cache[axis] = current
        except (OSError, ValueError, KeyError, StopIteration) as err:
            warnings.append(f"{axis} awaiting verified rows. {err}")
    data["interval_lines"] = [latest_text(a, r) for a, r in data["rejections"].items()]
    if isinstance(monitor, RetryMonitor):
        try:
            monitor.publish_layout(data)
        except (
            OSError,
            ImportError,
            KeyError,
            ValueError,
            IndexError,
            TypeError,
            RuntimeError,
        ) as err:
            warnings.append(f"Storey comparison unavailable ({type(err).__name__}).")
    data["audit"] = (
        " ".join(warnings)
        or "Times begin at zero. Blank cells indicate that a complete sample is pending."
    )
    data["sleep_adjusted"] = False
    data["metrics"] = []
    for a in AXES:
        intervals = getattr(monitor, "intervals", {}).get(a, [])
        try:
            data["metrics"].append(metrics(a, cache.get(a), intervals))
            if intervals:
                data["sleep_adjusted"] = True
        except (ValueError, KeyError, TypeError, ZeroDivisionError):
            data["metrics"].append(metrics(a, cache.get(a)))
            data["audit"] += f" {a} uses raw elapsed time. Verify the sleep record."
    if not candidate:
        data["note"] = (
            "See individual process status, including any paused reference histories."
        )
    data["results"] = cache
    data["historical"] = stale or (dest / "Exit.json").is_file()
    if data["historical"]:
        data["rows"] = snapshot_rows(data["rows"])
        data["retry_rows"] = list(map(list, data["retry_rows"]))
        for row in data["retry_rows"]:
            if row[2] != "Reached":
                row[2] = "—"
        data["pace_lines"] = []
    else:
        data["pace_lines"] = [pace_line(a, r) for a, r in data["rejections"].items()]
    data["sample_npt"] = datetime.fromtimestamp(now, NPT).isoformat()
    if data["retry_rows"]:
        write(dest / "Retry_History.html", history_html(data))
    write(dest / "Evidence.json", json.dumps(data, allow_nan=False, indent=2))
    write(dest / "Evidence.html", render(data, now))


def link_studios():
    link_evidence()
    if any(
        resolve(DEST) is not None
        for resolve in (
            material_file, comparison_file, mesh_file, stress_file, direct_kobe_file
        )
    ):
        link_materials()


def link_evidence():
    page, _ = verify()
    text = page.read_text(encoding="utf-8")
    # Fold the temporary window monitor into the full view without changing either project.
    if 'id="m6-window-watch"' in text:
        marker = '<iframe id="m6-window-watch"'
        start, found, tail = text.partition(marker)
        block, end, after = tail.partition("</iframe>")
        path = os.path.relpath(
            (DEST / "Window_245_345/Window.html").resolve(), page.parent
        ).replace(os.sep, "/")
        if (
            not found
            or not end
            or text.count(marker) != 1
            or "<" in block
            or f'src="{html.escape(path, quote=True)}"' not in block
            or 'id="m6-evidence"' not in start
            or not (DEST / "Retry_History.html").exists()
        ):
            raise ValueError("Review unexpected Studio frame before migration")
        with (DEST / "Before_Retry_Link.html").open("xb") as f:
            f.write(page.read_bytes())
        if page.read_text(encoding="utf-8") != text:
            raise ValueError("Studio page changed during migration")
        text = start + after
        write(page, text)
    legacy = (DEST.parents[1] / "SharedPair/Progress.html").resolve().as_uri()
    frame_old = f'<iframe title="M6 progress" style="width:100%;height:355px;border:0" src="{legacy}"></iframe>'
    if frame_old in text:
        text = text.replace(frame_old, "", 1).replace(
            "Shared node trial | M6 Kobe XY and YX, live timing and reports",
            "Earlier shared-joint reference reports",
            1,
        )
        if 'id="m6-evidence"' in text:
            if not (DEST / "Before_Evidence_Link.html").is_file():
                raise ValueError("Missing previous Studio page backup")
            write(page, text)
    if 'id="m6-evidence"' in text:
        return
    if text.count("</h1>") != 1 or not (DEST / "Evidence.html").exists():
        raise ValueError("Expected the linked dashboard and one page heading")
    link = html.escape(
        os.path.relpath((DEST / "Evidence.html").resolve(), page.parent).replace(
            os.sep, "/"
        ),
        quote=True,
    )
    frame = f'<section id="m6-evidence"><a href="{link}">Live M6 response and ETA</a><iframe title="M6 nonlinear histories" style="display:block;width:100%;height:700px;border:0" src="{link}"></iframe></section>'
    if '<p id="m6-direct">' in text:
        before, _, rest = text.partition('<p id="m6-direct">')
        if "</p>" not in rest or "Progress.html" not in rest.partition("</p>")[0]:
            raise ValueError("Unexpected older monitor link")
        text = before + rest.partition("</p>")[2]
    with (DEST / "Before_Evidence_Link.html").open("xb") as f:
        f.write(page.read_bytes())
    write(page, text.replace("</h1>", "</h1>" + frame, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--link-studios", action="store_true")
    mode.add_argument(
        "--candidate",
        choices=tuple(CANDIDATES),
        help="Publish only this cutback queue's evidence",
    )
    args = parser.parse_args()
    cache = {}
    monitor = RetryMonitor()
    dest = destination(args.candidate)
    if args.candidate and args.watch:
        while not (dest / "Live.json").is_file():
            if (dest / "Exit.json").exists():
                raise ValueError("Candidate exited without a live queue receipt")
            time.sleep(8)
    publish(cache, monitor, candidate=args.candidate)
    if args.link_studios:
        link_studios()
    while args.watch:
        time.sleep(8)
        try:
            publish(cache, monitor, candidate=args.candidate)
            if (dest / "Exit.json").exists():
                break
        except (PermissionError, FileNotFoundError, json.JSONDecodeError) as error:
            print(error, flush=True)


if __name__ == "__main__":
    main()
