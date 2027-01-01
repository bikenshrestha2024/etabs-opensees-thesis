"""Local Trial 3 summaries. [REF docs/source/components/ui/trial_t3_reports.py.md]"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile


class Pending(ValueError):
    """The controller may still be writing the report. [REF docs/source/components/ui/trial_t3_reports.py.md]"""


# The first seven runs, and the queue with the final sizes. Both keep their reports beside their runs.
PLACES = {"Critical": "T3 critical", "Nonlinear_M0_M6": "Final sizes"}


def applies(folder):
    """Check the exact variant before opening local files. [REF docs/source/components/ui/trial_t3_reports.py.md]"""
    return any(Path(folder).match(f"OutriggerBeams/T3/{place}/Runs/*/*") for place in PLACES)


def report_files(folder):
    """The isolated controller writes these files after Finished.json. [REF docs/source/components/ui/trial_t3_reports.py.md]"""
    base = folder.parents[2] / "Reports" / folder.parent.name
    return tuple(
        base / name
        for name in (
            "Run_Report.json",
            "Member_Checks.csv",
            "Run_Report.xlsx",
            "Run_Report.docx",
        )
    )


def _check(ok, message):
    if not ok:
        raise ValueError("Check T3 " + message)


def _bound(path, digest):
    data = path.read_bytes()
    _check(hashlib.sha256(data).hexdigest() == digest, path.name)
    return json.loads(data)


def _finished(folder):
    """Check the controller's small receipts only. Never load a history."""
    from components.nonlinear_time_history.bar_pack import setup_folder
    from components.nonlinear_time_history.result_book import _title

    _check(
        applies(folder) and not (folder / "Failed.json").exists(),
        "run or failure marker",
    )
    parent = folder.parent
    if (
        not (folder / "Completed.json").is_file()
        or not (parent / "Finished.json").is_file()
    ):
        raise Pending("Awaiting final receipt")
    end = json.loads((parent / "Finished.json").read_bytes())
    identity = _bound(parent / "Identity.json", end["identity_sha256"])
    done = _bound(folder / "Completed.json", end["completed_sha256"])
    card = _bound(folder / "Inputs.json", identity["inputs_sha256"])
    job, plan, layout = identity["job"], card["plan"], card["layout"]
    setup = _bound(setup_folder(folder.parents[2], identity["setup_sha256"]) / "Setup.json", identity["setup_sha256"])
    run = f"{layout}_{plan['event'].replace(' ', '-')}_{plan['orientation']}_ULS_{plan['peak_part']}"
    _check(
        end["run"] == folder.name == run
        and parent.name == job["id"] == "OutriggerBeamsT3_" + run
        and setup["study"] == job["study"] == "OutriggerBeamsT3"
        and job["layout"] == layout
        and job["plan"] == plan
        and plan["limit_state"] == "ULS"
        and plan["level"] == "NONLINEAR_RC"
        and done["model_sha256"]
        == card["model_sha256"]
        == job["model_sha256"]
        == setup["cases"][layout]["model_sha256"]
        and done["status"] == "NONLINEAR_RC_PROCESS_FINISHED",
        "model or interval identity",
    )
    (case,) = done["summary"]["cases"]
    gate = end["gate"]
    _check(
        case["pair_id"] == plan["event"]
        and case["orientation"] == plan["orientation"]
        and case["status"] == "COMPLETED_TRUNCATED_TRIAL"
        and gate == case["completion_gate"]
        and gate["accepted_states"] == end["cuts"]["states"] > 0
        and end["cuts"]["peak_matches"] == 375
        and gate["time_monotonic"]
        and gate["accepted_channels_finite"]
        and math.isclose(gate["achieved_time_s"], plan["duration_s"], abs_tol=1e-7),
        "completion evidence",
    )
    title = _title(
        {
            "plan": plan,
            "result": case,
            "complete": False,
            "time": [gate["achieved_time_s"]],
        }
    )
    return layout, title, case


def _gap(
    check, family="Report", note="This local report has no result for this check."
):
    return {
        "member": family,
        "check": check,
        "status": "GAP",
        "ratio": "",
        "location": "—",
        "basis": note,
    }


# Three checks need the whole history and all members together. size_report.py writes them beside the queue after every finished run.
_MEASURED = {
    "both_axes_use": ("Columns", "Axial force with bending in both directions", "Axial and biaxial interaction",
                      "Confined strength of the column, NBC 105:2025 Annex A §4.2, p. 65, and ACI 318-25 §A.11.3.2, p. 630. Every saved step counts"),
    "axial_use": ("Columns", "Axial force over 0.80 P0", "Axial force over 0.80 P0",
                  "Largest axial force of a column without confinement, ACI 318-25 §22.4.2, p. 440. Every saved step counts"),
    "joint_shear": ("Joints", "Shear of the beam-column joint", "Joint demand",
                    "Concrete of the joint and its hoops, NBC 105:2025 Annex A §4.4.1, pp. 70–72. Every saved step counts"),
}


# It is a comparison in the report of a run. The results judge it, so the form does too.
_ALSO_DECIDES = frozenset({"wall_concrete_share"})


def _measured(folder, seen):
    """The checks of this run that its report does not have, from the results of all runs, or a gap until they are written."""
    from components.nonlinear_time_history.record_demands import CHECKS
    from components.ui import size_results

    place = folder.parents[2].with_name(Path(size_results.QUEUE).name) / "Results"
    found = {r["check"]: r for r in size_results.read(place)["Checks"] if r["run"] == folder.parent.name}
    later = {k: (CHECKS[k].member, CHECKS[k].title, CHECKS[k].title, CHECKS[k].basis) for k in sorted(_LATER_CHECKS - seen) if not CHECKS[k].side or k in _ALSO_DECIDES}
    for key, (member, title, before, basis) in {**_MEASURED, **later}.items():
        row = found.get(key)
        if not row:
            yield _gap(before, member)
            continue
        use = float(row["use"])
        _check(math.isfinite(use) and use >= 0, "saved result")
        yield {
            "key": key,
            "member": member,
            "check": title,
            "status": "OVER" if use > 1 else "WITHIN",
            "ratio": f"{use:.3f}",
            "location": f"S{row['storey']} / {row['place']}",
            "basis": f"Screen · {basis}",
        }


# The first five native reports predate the expected-strength comparisons.
# Match the stored declaration, never infer it from layout, date or ratio.
_ORIGINAL_PLATE = (
    "share of the strength",
    "0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². "
    "The plate bends with the wall, so the wall strains decide",
)
_LATER_CHECKS = frozenset({
    "beam_shear_expected", "column_shear_expected", "wall_concrete_share", "plate_strain",
})
_EARLIER_RESIDUAL = (
    "Walls: Shear in the concrete of a plated pier",
    "Expected strength 1.5 (2 √f'ce + ρ fy), ACI 318-25 §A.11.3.2.1.1, p. 630, without safety factors. "
    "The shear that the plate does not carry at the same moment",
)


# Before 31 December 2026 the design shear strength decided and the real strength of the hoops informed.
_HOOPS = "Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. The concrete "
_EARLIER_SHEAR = {
    "column_shear": (False, "Design shear strength of the section and its hoops, IS 456:2000 §40"),
    "beam_shear": (False, "Design shear strength of the section and its hoops, IS 456:2000 §40. "
                   "Use the smaller effective depth when both faces are scheduled."),
    "beam_shear_torsion": (False, "Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the "
                           "cracking torque, ACI 318-25 §22.7.3.2, p. 462"),
    "column_shear_expected": (True, _HOOPS + "does not count, §18.7.6.2.1, p. 340. The design strength above decides"),
    "beam_shear_expected": (True, _HOOPS + "of a yielding end does not count, §18.6.5.2, p. 333. The design strength above decides"),
}


def _roles(rows, specs):
    """The roles that a report was written with. They check the file. The form judges by the rule of today."""
    declared = {(r["check"], r["basis"]) for r in rows}
    return {k: s._replace(side=_EARLIER_SHEAR[k][0], basis=_EARLIER_SHEAR[k][1])
            if k in _EARLIER_SHEAR and (f"{s.member}: {s.title}", _EARLIER_SHEAR[k][1]) in declared else s for k, s in specs.items()}


def _catalogue(rows):
    from components.nonlinear_time_history import record_demands

    CHECKS = _roles(rows, record_demands.CHECKS)
    plate = CHECKS["plate_use"]
    title = f"{plate.member}: {plate.title}"
    declared = [(r["unit"], r["basis"]) for r in rows if r["check"] == title]
    if not declared:
        return CHECKS, "plate basis missing"
    _check(len(declared) == 1, "duplicate plate declaration")
    if declared[0] == _ORIGINAL_PLATE:
        specs = {k: v for k, v in CHECKS.items() if k not in _LATER_CHECKS}
        specs["plate_use"] = plate._replace(unit=_ORIGINAL_PLATE[0], basis=_ORIGINAL_PLATE[1])
        return specs, "0.9 Fy"
    _check(declared[0] == (plate.unit, plate.basis), "plate check basis")
    return CHECKS, "1.1 Fy"


def _checks(rows, layout, drift, catalogue):
    from components.nonlinear_time_history import record_demands

    expected = {
        f"{spec.member}: {spec.title}": (key, spec) for key, spec in catalogue.items()
    }
    absent = set()
    if layout in ("M0", "M2"):
        absent.add("Braces")
    if layout not in ("M2", "M4", "M6"):
        absent.add("Dampers")
    if not rows:
        raise Pending("Member checks pending")
    seen = set()
    for row in rows:
        if (row["check"], row["basis"]) == _EARLIER_RESIDUAL:
            # Only the name changed. Resolve through the same slot so two aliases cannot both count.
            residual = catalogue.get("wall_concrete_share")
            _check(residual is not None, "incompatible residual")
            row = dict(row, check=f"{residual.member}: {residual.title}", basis=residual.basis)
        _check(row["check"] in expected, "duplicate or incompatible check")
        key, spec = expected.pop(row["check"])
        _check(
            spec.member not in absent
            and row["decides"] == ("no" if spec.side else "yes")
            and row["basis"] == spec.basis
            and row["unit"] == spec.unit,
            "check basis",
        )
        demand, limit, ratio = map(float, (row["demand"], row["limit"], row["use"]))
        _check(
            all(math.isfinite(v) for v in (demand, limit, ratio))
            and demand >= 0
            and limit > 0
            and ratio >= 0
            and abs(demand / limit - ratio) <= 0.000501 + ratio * 0.000011,
            "rounded demand and limit",
        )
        if key == "drift":
            _check(
                row["member"] in drift
                and math.isclose(demand, max(drift.values()), rel_tol=1e-5)
                and math.isclose(demand, drift[row["member"]], rel_tol=1e-5),
                "CSV drift against final record",
            )
        seen.add(key)
        now = record_demands.CHECKS[key] if key in _EARLIER_SHEAR else spec            # the rule of today for every run
        side = now.side and key not in _ALSO_DECIDES
        if ratio == 1:
            status = "ROUND"
        elif side:
            status = "REVIEW" if ratio > 1 else "REFERENCE"
        else:
            status = "OVER" if ratio > 1 else "WITHIN"
        yield {
            "key": key,
            "member": spec.member,
            "check": spec.title,
            "status": status,
            "ratio": row["use"],
            "location": f"S{row['storey']} / {row['member']}",
            "basis": f"{'Reference' if side else 'Screen'} · {row['demand']} / {row['limit']} {spec.unit} · {now.basis}",
        }
    _check("drift" in seen, "CSV identity")
    for key, spec in expected.values():
        if spec.member not in absent and key not in _LATER_CHECKS:                     # those come from the results
            yield dict(_gap(spec.title, spec.member), key=key)
    for member in sorted(absent):
        yield {
            "member": member,
            "check": "Assignment",
            "status": "NA",
            "ratio": "",
            "location": "—",
            "basis": "Absent in this layout.",
        }


def read(folder):
    """Bind local report data to the selected job. [REF docs/source/components/ui/trial_t3_reports.py.md]"""
    layout, title, case = _finished(folder)
    card, checks, excel, word = report_files(folder)
    _check(
        all(p.resolve() == p.absolute() for p in (card, checks, excel, word)),
        "report location",
    )
    if not card.is_file():
        raise Pending("T3 report not available")
    report = json.loads(card.read_bytes())
    _check(
        (report["layout"], report["run"], report["status"], report["design_acceptance"])
        == (layout, title, case["status"], "NOT_VERIFIED"),
        "report card",
    )
    drift = {
        a: max(
            float(case[f"max_{point}_drift_{a}"]) for point in ("floor_edge", "story")
        )
        for a in "XY"
    }
    _check(all(math.isfinite(v) and v >= 0 for v in drift.values()), "drift")
    plate_basis = None
    if checks.is_file():
        with checks.open(encoding="utf-8-sig", newline="") as stream:
            records = list(csv.DictReader(stream))
        catalogue, plate_basis = _catalogue(records)
        rows = list(_checks(records, layout, drift, catalogue))
    else:
        rows = [_gap("Member checks pending")]
    rows.extend(_gap(name, "Missing table") for name in report["missing"])
    rows.extend(_measured(folder, {r.get("key") for r in rows if r["status"] != "GAP"}))
    files = {}
    for path in (excel, word):
        if path.name in report["files"] and path.is_file() and path.stat().st_size:
            files[path.suffix[1:]] = path
        else:
            rows.append(_gap(path.name))
    counts = Counter(row["status"] for row in rows)
    return {
        "layout": layout,
        "title": title,
        "rows": rows,
        "files": files,
        "card": report,
        "drift": drift,
        "gaps": counts["GAP"],
        "over": counts["OVER"],
        "refs": counts["REVIEW"],
        "near": counts["ROUND"],
        "screens": counts["WITHIN"] + counts["OVER"],
        "states": case["completion_gate"]["accepted_states"],
        "plate_basis": plate_basis,
        "summary": f"Local · rounded · {plate_basis}" if plate_basis else "No checks CSV",
    }


def office(folder, ext):
    """Recheck receipt, package and document contents on click. [REF docs/source/components/ui/trial_t3_reports.py.md]"""
    report = read(folder)
    path = report["files"][ext]
    title = report["layout"] + " nonlinear time history"
    subtitle = report["title"] + "."
    try:
        with ZipFile(path) as book:

            def xml(name):
                _check(book.getinfo(name).file_size < 16 * 1024**2, "Office XML length")
                return ET.fromstring(book.read(name))

            if ext == "xlsx":
                strings = ["".join(s.itertext()) for s in xml("xl/sharedStrings.xml")]
                cells = {
                    c.attrib["r"]: c.findtext("{*}v")
                    for c in xml("xl/worksheets/sheet1.xml").iterfind(".//{*}c")
                }
                _check(
                    strings[int(cells["A1"])] == title
                    and strings[int(cells["A2"])].startswith(subtitle)
                    and all(
                        math.isclose(float(cells[k]), report["drift"][a], rel_tol=1e-5)
                        for k, a in (("A5", "X"), ("D5", "Y"))
                    ),
                    "workbook layout, motion and drift",
                )
            else:
                texts = [n.text for n in xml("word/document.xml").iterfind(".//{*}t")]
                findings = report["card"]["findings"]
                _check(
                    texts[:2] == [title + " report", subtitle]
                    and texts[3:5] == findings[:2]
                    and all(
                        f"{v:.2%}" in findings[0] for v in report["drift"].values()
                    ),
                    "Word layout, motion and findings",
                )
    except (BadZipFile, ET.ParseError, RuntimeError) as exc:
        raise ValueError("Invalid local Office package") from exc
    return path
