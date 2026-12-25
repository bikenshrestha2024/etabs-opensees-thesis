"""Build the live case and result links shared by both Studio editions.

[REF docs/source/components/ui/opensees_studio_runs.py.md]
"""
from __future__ import annotations

import csv
from hashlib import sha256
from html import escape
from io import StringIO
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
from components.inputs.output_contract import atomic_json, inspect_case_manifest, iter_stage_case_runs
from components.inputs.output_layout import canonical_stage_folder, export_root_for
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT, FOUNDATION_STATES
from components.nonlinear_time_history import core_wall_history, coupled_wall_history
from components.nonlinear_time_history.taylor_uls_pilot import (
    FIVE_SECOND_STATE, PILOT_RESULT, PILOT_STATE,
    RC_COUPLING_RECEIPT as RC_COUPLING_PILOT_RECEIPT, RC_COUPLING_STATE as RC_COUPLING_PILOT_STATE,
)
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_direct_history import DIRECT_HISTORY_STATE, DIRECT_INPUTS
from components.ui.opensees_studio_exchange import (
    exchange_artifacts, exchange_revisions, exchange_runs, revision_artifacts,
)
from components.ui.opensees_studio_fvd import studio_fvd_scenario


STAGES = {
    "GRAVITY": "Gravity",
    "MODAL": "Modal",
    "ESM": "Equivalent static (ESM)",
    "MRSM": "Response spectrum (MRSM)",
    "LTHA": "Linear time history",
    "NLTHA": "Nonlinear time history",
}
RESULT_STAGES = {**STAGES, "ETABS_COMPARISONS": "ETABS comparisons"}
SIGNED_ETABS_AUDIT_STATE = "ETABS_SIGNED_EQ_PDELTA_AUDIT"
SIGNED_ETABS_AUDIT_RECEIPT = "ETABS_Signed_EQ_PDelta_Audit.json"
_PREVIEW_BYTES = 196_608
PILOT_MODAL_STATE = "TAYLOR_MODAL_PILOT_ULS"
RC_STARTUP_STATE = "RESEARCH_RC_STARTUP_0P10S"
RC_STARTUP_RECEIPT = "Preliminary_Kobe_Startup.json"
RC_STARTUP_REACTIONS = "Support_Reactions.csv"
PHYSICAL_FOUNDATION_AUDIT_STATE = "PHYSICAL_FOUNDATION_MAPPING_AUDIT"
PHYSICAL_FOUNDATION_AUDIT_TABLE = "Physical_32_ETABS_vs_OpenSees.csv"
PHYSICAL_FOUNDATION_AUDIT_RECEIPT = "Physical_32_ETABS_vs_OpenSees.json"
SLAB_WEIGHT_AUDIT_STATE = "SLAB_JOINT_WEIGHT_AUDIT"
SLAB_WEIGHT_AUDIT_RECEIPT = "Slab_Joint_Weight_Audit.json"
COMBINED_COMPONENT_TRIAL_STATE = "KOBE_COMBINED_COMPONENT_TRIAL"
COMBINED_COMPONENT_TRIAL_RECEIPT = "Combined_Trial_Receipt.json"
LIVE_PROGRESS = "Linked_NLTHA_Progress.json"
BATCH_PROGRESS = "Linked_NLTHA_Batch_Progress.json"
LIVE_COLUMNS = ("case", "status", "accepted", "target", "estimated_finish_local", "remaining")
MODEL_CHECK_PREVIEWS = {
    SLAB_WEIGHT_AUDIT_STATE: ("Slab_Joint_Weight_Audit.csv", "Slab self-weight at receiving joints"),
    COMBINED_COMPONENT_TRIAL_STATE: ("Combined_Trial_Envelopes.csv", "Kobe XY isolated component envelopes"),
    SIGNED_ETABS_AUDIT_STATE: ("ETABS_EQ_Combination_Signs.csv", "ETABS signed EQ combination check"),
}
_BOUND_RECEIPTS = {DIRECT_HISTORY_STATE: DIRECT_INPUTS,
                   **dict.fromkeys(FOUNDATION_STATES.values(), FOUNDATION_RECEIPT),
                   PHYSICAL_FOUNDATION_AUDIT_STATE: PHYSICAL_FOUNDATION_AUDIT_RECEIPT,
                   SLAB_WEIGHT_AUDIT_STATE: SLAB_WEIGHT_AUDIT_RECEIPT,
                   COMBINED_COMPONENT_TRIAL_STATE: COMBINED_COMPONENT_TRIAL_RECEIPT,
                   SIGNED_ETABS_AUDIT_STATE: SIGNED_ETABS_AUDIT_RECEIPT,
                   PILOT_STATE: PILOT_RESULT, PILOT_MODAL_STATE: PILOT_RESULT, FIVE_SECOND_STATE: PILOT_RESULT,
                   RC_STARTUP_STATE: RC_STARTUP_RECEIPT, RC_COUPLING_PILOT_STATE: RC_COUPLING_PILOT_RECEIPT,
                   coupled_wall_history.STATE: coupled_wall_history.RECEIPT,
                   **dict.fromkeys(core_wall_history.STATES, core_wall_history.RECEIPT)}


def matching_saved_runs(case):
    """Discover all six stages on the owning export using the assembly hash.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    owner = export_root_for(case.root)
    matches = []
    for stage in RESULT_STAGES:
        folder = owner / canonical_stage_folder(stage)
        for run, linked_level in iter_stage_case_runs(folder):
            if linked_level is not None:
                continue
            record = inspect_case_manifest(run, expected_stage=stage)
            if record["valid"] and _run_matches(case, record):
                matches.append(record)
    return matches + exchange_runs(case)


def _run_matches(case, record):
    if record["model_sha256"] != case.model_sha256:
        return False
    name = _BOUND_RECEIPTS.get(record["state"])
    if name is None:
        return True
    run = Path(record["run"])
    try:
        index = require_unlinked_export_path(run / "00_INPUT_SOURCE" / "GUI_ANALYSIS_OUTPUTS.json")
        path = require_unlinked_export_path(run / "02_RESULTS" / name)
        snapshot = path.read_bytes()
        digest_by_path = {Path(row["path"]): row["sha256"] for row in json.loads(index.read_bytes())}
        if digest_by_path.get(path) != sha256(snapshot).hexdigest():
            return False
        receipt = json.loads(snapshot)
        if record["state"] == PHYSICAL_FOUNDATION_AUDIT_STATE:
            # The assembly SHA binds its embedded model config fingerprint.
            return (receipt["model_sha256"], receipt["source_edb_sha256"]) == (
                case.model_sha256, case.source_edb_sha256)
        return (receipt["model_sha256"], receipt["config_sha256"], receipt["source_edb_sha256"]) == (
            case.model_sha256, case.config_sha256, case.source_edb_sha256)
    except (OSError, KeyError, TypeError, ValueError):
        return False


def results_page(case):
    """Give each verified assembly in a case its own stable local URL.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    return require_unlinked_export_path(
        case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" /
        case.model_sha256 / "Linked_Analysis_Results.html")


def _anchor(path, label):
    return f'<a href="{escape(path.as_uri(), quote=True)}" target="_blank">{escape(label)}</a>'


def _recorded_links(run):
    manifest = require_unlinked_export_path(run / "00_INPUT_SOURCE" / "GUI_ANALYSIS_OUTPUTS.json")
    if not manifest.is_file():
        return None
    try:
        evidence = json.loads(manifest.read_bytes())
        if not isinstance(evidence, list):
            raise ValueError("Invalid results index")
        links = []
        for item in evidence:
            path = require_unlinked_export_path(Path(item["path"]))
            if path.is_absolute() and path.is_file() and sha256_file(path) == item["sha256"]:
                links.append(_anchor(path, path.name))
            else:
                links.append(escape(f"Changed or unavailable: {path.name}"))
        return links
    except (OSError, KeyError, TypeError, ValueError):
        return ["Output links could not be verified. See the run manifest."]


def native_run_artifacts(case, record, *, verify=True):
    """Return local evidence files for a run rechecked against the selected assembly.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    if record.get("stage") == "STUDIO":
        return exchange_artifacts(case, record, verify=verify)
    if record.get("stage") == "STUDIO_REVISION":
        return revision_artifacts(case, record)
    run = Path(record["run"])
    checked = inspect_case_manifest(run, expected_stage=record["stage"])
    if not checked["valid"] or not _run_matches(case, checked):
        raise ValueError("This run no longer matches the selected assembly.")
    allowed = {".csv", ".json", ".txt", ".log", ".xlsx", ".pdf", ".html", ".png"}
    inputs = run / "00_INPUT_SOURCE"
    index = require_unlinked_export_path(inputs / "GUI_ANALYSIS_OUTPUTS.json")
    artifacts = [require_unlinked_export_path(inputs / "CASE_MANIFEST.json")]
    if index.is_file():
        for item in json.loads(index.read_bytes()):
            path = require_unlinked_export_path(Path(item["path"]))
            if (path.is_absolute() and path.suffix.casefold() in allowed
                    and path.is_file() and sha256_file(path) == item["sha256"]):
                artifacts.append(path)

    def collect(folder, depth):
        if is_linked_path(folder) or not folder.is_dir():
            return
        for path in sorted(folder.iterdir()):
            if is_linked_path(path):
                continue
            if depth and path.is_dir():
                collect(path, depth - 1)
            elif (path.is_file() and path.suffix.casefold() in allowed
                  and not path.name.endswith(".processing.json")):
                expected = checked.get("modal_result_sha256") if path.name == "NBC105_Modal_V111.json" else None
                if expected is None or sha256_file(path) == expected:
                    artifacts.append(path)

    for folder in ("00_INPUT_SOURCE", "01_LOGS", "02_RESULTS", "03_EXCEL", "04_FIGURES", "05_COMPARISONS"):
        # Separate GUI receipts pin the results themselves. Only present verified
        # receipt entries when one exists, even if a snapshot was later modified.
        if index.is_file() and folder == "02_RESULTS":
            continue
        collect(run / folder, 2)
    return tuple(dict.fromkeys(artifacts))


def read_result_preview(path):
    """Display a small CSV, JSON or text result without loading the whole artifact.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    path = require_unlinked_export_path(path)
    with path.open("rb") as stream:
        raw = stream.read(_PREVIEW_BYTES + 1)
    clipped = len(raw) > _PREVIEW_BYTES
    text = raw[:_PREVIEW_BYTES].decode("utf-8-sig", errors="replace")
    if path.suffix.casefold() == ".csv":
        rows = list(csv.reader(StringIO(text)))
        if clipped and rows:
            rows.pop()
        return rows[:251], clipped or len(rows) > 251
    if path.suffix.casefold() == ".json" and not clipped:
        try:
            text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
        except ValueError:
            pass
    return text, clipped


def _run_row(record, case):
    run = Path(record["run"])
    if record["stage"] == "STUDIO":
        links = _anchor(run, "Run files")
        cells = [escape(record["kind"]), escape(record["case_id"]),
                 escape(record["solver_status"]), escape(record["revision"][:12]), links]
        return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
    inputs = run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
    result = run / "02_RESULTS"
    links = _recorded_links(run)
    if links is None:
        links = []
        for path in sorted(result.iterdir()):
            if is_linked_path(path) or not path.is_file() or path.suffix.casefold() not in (".json", ".html", ".csv"):
                continue
            expected = record.get("modal_result_sha256") if path.name == "NBC105_Modal_V111.json" else None
            if expected and sha256_file(path) != expected:
                links.append(escape(f"Changed or unavailable: {path.name}"))
            else:
                links.append(_anchor(path, path.name))
    links.extend([_anchor(inputs, "Run manifest"), _anchor(run, "Run folder")])
    cells = [escape(record["state"]), escape(record.get("case_label", record["case_id"])),
             escape(record["solver_status"]), escape(record["run_id"]), " · ".join(dict.fromkeys(links))]
    return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def _fvd_text(case):
    try:
        from components.sections import retained_fvd
        retained = retained_fvd.selection(case)
        if retained:
            return retained_fvd.label(retained) + ". No viscous credit in ESM or MRSM. Verify full nonlinear response separately."
        scenario = studio_fvd_scenario(case)
        devices = sum(isinstance(item, dict) and item.get("target") == "FVD_MAXWELL"
                      for item in scenario.get("assignments", {}).values())
        if scenario.get("studio_review_only") and scenario.get("taylor_workbook_sha256"):
            locations = scenario.get("taylor_locations", [])
            axes = [sum(row["axis"] == axis for row in locations) for axis in ("X", "Y")]
            split = f" ({axes[0]} X, {axes[1]} Y)" if sum(axes) == devices else ""
            return (f"{devices} Maxwell FVDs{split} linked for nonlinear research review from the nominal Taylor workbook. "
                    "The source assembly is the brace baseline. See each nonlinear run for applied devices.")
        if scenario.get("studio_review_only"):
            return f"{devices} FVD links in the Studio review. The thesis solver uses the saved case's assignments."
        if devices:
            state = "enabled in the saved override" if scenario.get("active") else "staged for review"
            return f"{devices} FVD assignments {state}. Check each run's evidence for applied devices."
        return "No FVD assignment profile is linked to this assembly. Check individual runs for applied devices."
    except (OSError, ValueError, TypeError, KeyError):
        return "FVD assignment evidence could not be read."


def publish_live_nltha_progress(case, *, title, observed_local, rows, batch=False):
    """Write model-bound, mutable progress for the two Studio companions.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    page = results_page(case)
    destination = page.with_name(BATCH_PROGRESS if batch else LIVE_PROGRESS)
    destination.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(require_unlinked_export_path(destination), dict(
        model_sha256=case.model_sha256, config_sha256=case.config_sha256,
        source_edb_sha256=case.source_edb_sha256, title=title, observed_local=observed_local,
        rows=[{column: str(row[column]) for column in LIVE_COLUMNS} for row in rows]), durable=False)
    # A suite can publish to many model-bound readers without rebuilding every saved-results index.
    return page if batch else publish_results_page(case)


def read_live_nltha_progress(case):
    """Read a bounded progress receipt for the exact linked assembly.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    page = results_page(case)
    batch, batch_modified = _read_progress_receipt(case, page.with_name(BATCH_PROGRESS))
    if batch is None:
        return _read_progress_receipt(case, page.with_name(LIVE_PROGRESS))[0]
    single, single_modified = _read_progress_receipt(case, page.with_name(LIVE_PROGRESS))
    # Allow a regular run to replace a batch receipt once the suite stops updating.
    if single is not None and single_modified > batch_modified + 120:
        return single
    return batch


def _read_progress_receipt(case, path):
    try:
        receipt = require_unlinked_export_path(path)
        info = receipt.stat()
        if info.st_size > _PREVIEW_BYTES:
            return None, 0
        data = json.loads(receipt.read_bytes())
        keys = ("model_sha256", "config_sha256", "source_edb_sha256")
        if any(data[key] != getattr(case, key, None) for key in keys):
            return None, 0
        if (not isinstance(data["rows"], list) or not isinstance(data["title"], str)
                or not isinstance(data["observed_local"], str)
                or any(not all(isinstance(row[key], str) for key in LIVE_COLUMNS) for row in data["rows"])):
            return None, 0
        return data, info.st_mtime
    except (OSError, ValueError, TypeError, KeyError):
        return None, 0


def _live_progress_html(case):
    data = read_live_nltha_progress(case)
    if not data or not data["rows"]:
        return ""
    rows = "".join("<tr>" + "".join(f"<td>{escape(row[key])}</td>" for key in LIVE_COLUMNS) + "</tr>"
                   for row in data["rows"])
    return (f"<section><h2>{escape(data['title'])}</h2><p>Observed {escape(data['observed_local'])}</p>"
            "<table><thead><tr><th>Case</th><th>Status</th><th>Accepted (s)</th><th>Target (s)</th>"
            "<th>Est. finish (local)</th><th>Time left</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></section>")


def matched_linear_review(case):
    """Find the current model's review. [REF docs/source/components/ui/opensees_studio_runs.py.md]"""
    if case.root.name not in {f"M{i}" for i in range(7)}:
        return None
    folder = case.root.parent / "Linear_review"
    try:
        source = max(folder.glob("*/Sources.csv"), default=None)
        if source is None:
            return None
        with require_unlinked_export_path(source).open(encoding="utf-8-sig", newline="") as stream:
            own = [r for r in csv.DictReader(stream) if r["layout"] == case.root.name]
        if not own or any(r["model"] != case.model_sha256 or r["config"] != case.config_sha256
                          or case.root not in Path(r["ESM"]).resolve().parents for r in own):
            return None
        page = require_unlinked_export_path(source.with_name("Review.html"))
        return page if page.is_file() else None
    except (OSError, ValueError, KeyError, TypeError, csv.Error):
        return None


def _recorder_links(case):
    try:
        page = matched_linear_review(case)
        if page is None or not page.with_name("Recorders.csv").is_file():
            return ""
        links = " · ".join(f'<a href="{escape(page.as_uri())}#{key}">{text}</a>' for key, text in (
            ("References", "Code clauses and papers"), ("Sources", "Model hashes and solver files"),
            ("Storeys", "Roof and storeys"), ("Recorders", "Recorder files"), ("Core", "Piers and headers"),
            ("ShearSummary", "Shear by layout"), ("Locations", "Shared pier and opening checks"),
            ("ShearChanges", "Before and after shear"),
            ("Sections", "Wall and coupling beam dimensions"),
            ("NBCDesign", "NBC wall and coupling beam checks"),
            ("SectionRanges", "All frame, pier and coupling cuts"),
            ("OpenSeesMesh", "OpenSees nodes and elements"),
            ("StoreySizes", "Sizes by storey"), ("MemberSizes", "Individual section assignments"),
            ("MemberChecks", "Concrete and steel checks"), ("XBraces", "Earlier X-brace study"),
            ("SteelBraces", "Steel leg slenderness"), ("BraceNeighbours", "Annex B demands"),
            ("AdjacentCapacity", "Adjoining RC members"), ("TrialBars", "Trial reinforcement"),
            ("OpeningMembers", "Opening comparison"), ("OpeningTransfer", "Brace joint changes"),
            ("OpeningResponse", "Opening response"), ("OpeningGroups", "Opening load cases"),
            ("OpeningPins", "Opening FVD hosts"), ("OpeningDemands", "Opening peak actions"),
            ("OpeningDetail", "Wall and coupling shear"),
            ("FVDsizing", "R90 FVD envelope"), ("Devices", "Proposed FVDs"), ("Transfer", "M3 transfer study"),
            ("PinActions", "FVD connection actions"),
            ("Sizing", "M5 section alternatives"),
            ("ShearByMethod", "Gravity, ESM and MRSM shear"),
            ("PeakActions", "Six component actions"), ("HistoryScope", "History scope"),
            ("Initial", "Initial P-Delta"), ("Combinations", "Load combinations"))
            if page.with_name(key + ".csv").is_file())
        from components.ui.opensees_studio_run_all import anchored480_report
        from components.sections import retained_fvd
        row = retained_fvd.selection(case)
        if row:
            checks = (retained_fvd.REPORT / "Checks.html").as_uri()
            links += f' · <a href="{escape(checks)}">{escape(retained_fvd.check_label(row))}</a>'
            url = (retained_fvd.REPORT / "Review.html").as_uri()
            links += f' · <a href="{escape(url)}">R90 · {escape(retained_fvd.label(row))} · comparison</a>'
        anchored = anchored480_report(case.root.parent, page)
        if anchored:
            links += f' · <a href="{escape(anchored.as_uri())}">Revised bars, anchorage, confinement and separate sensitivities</a>'
        for filename, label in (("Recorders.xlsx", "Excel dashboard"), ("Recorders.docx", "Word report")):
            if page.with_name(filename).is_file():
                target = require_unlinked_export_path(page.with_name(filename))
                links += f' · <a href="{escape(target.as_uri())}">{label}</a>'
        return f"<section><h2>M0–M6 linear comparison</h2><p>{links}</p>Saved {escape(page.parent.name)}</section>"
    except (OSError, ValueError, KeyError, csv.Error):
        return ""


def publish_results_page(case, *, stale=False):
    """Refresh the Studio companion from current local evidence.

    [REF docs/source/components/ui/opensees_studio_runs.py.md]
    """
    destination = results_page(case)
    runs = [] if stale else matching_saved_runs(case)
    sections = [] if stale else [_recorder_links(case), _live_progress_html(case)]
    if not stale and case.root.name in {f"M{i}" for i in range(7)}:
        from components.ui import element_sizes
        try:
            if json.loads(case.config_path.read_bytes()).get("core_trial"):
                rows = element_sizes.inventory(case)
                link = element_sizes.save(case, rows)
                line = "<br>".join(map(escape, element_sizes.lines(rows)))
                sections.insert(0, f'<section><h2>Element sizes</h2>{line}<p>'
                                   f'<a href="{escape(link.as_uri())}">Browse members by storey</a></p></section>')
        except (OSError, ValueError, TypeError, KeyError) as error:
            sections.append(f"<p>Element sizes unavailable · {escape(str(error))}</p>")
    for stage, label in RESULT_STAGES.items():
        stage_rows = [_run_row(row, case) for row in runs if row["stage"] == canonical_stage_folder(stage)]
        rows = "".join(stage_rows) or '<tr><td colspan="5">No verified run links for this assembly.</td></tr>'
        sections.append(f"<section><h2>{escape(label)}</h2><table><thead><tr><th>State</th>"
                        "<th>Case</th><th>Solver status</th><th>Run</th><th>Results and evidence</th>"
                        f"</tr></thead><tbody>{rows}</tbody></table></section>")
    native_rows = [_run_row(row, case) for row in runs if row["stage"] == "STUDIO"]
    editions = {"openseespy": "OpenSeesPy Studio", "tcl": "Tcl-capable Studio"}
    revisions = [] if stale else exchange_revisions(case)
    models = "".join(f"<li>{escape(editions[row['producer']])} · {escape(row['revision'][:12])} · "
                     f"{_anchor(Path(row['project_path']), 'Model revision')}</li>" for row in revisions)
    sections.append("<section><h2>Studio model revisions</h2><ul>" + models + "</ul>"
                    "<h2>Studio runs</h2><table><thead><tr><th>Analysis</th><th>Case</th>"
                    "<th>Solver status</th><th>Revision</th><th>Outputs</th></tr></thead>"
                    "<tbody>" + "".join(native_rows) + "</tbody></table></section>")
    status = ("The selected export changed. Open the current model in Module 37 to view its runs."
              if stale else _fvd_text(case))
    html = ("<!doctype html><html lang='en'><meta charset='utf-8'>"
            "<meta http-equiv='refresh' content='8'>"
            "<title>Linked OpenSees analysis results</title>"
            "<style>body{font:16px system-ui,sans-serif;margin:2rem;color:#172437}"
            "section{margin:1.3rem 0}table{border-collapse:collapse;width:100%}"
            "td,th{padding:.6rem;text-align:left;border:1px solid #cbd5e1}"
            "th{background:#edf2f7}code{overflow-wrap:anywhere}a{color:#174f8b}</style>"
            f"<h1>Linked OpenSees analysis results</h1><p>{escape(str(case.root))}</p>"
            f"<p>Assembly SHA-256 <code>{escape(case.model_sha256)}</code></p>"
            f"<p>{escape(status)}</p>" + "".join(sections) + "</html>")
    if destination.is_file() and destination.read_bytes() == html.encode("utf-8"):
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                            dir=destination.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(html)
    try:
        temporary.replace(require_unlinked_export_path(destination))
    finally:
        temporary.unlink(missing_ok=True)
    return destination
