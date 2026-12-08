"""Index the local thesis evidence and tracked registers in Excel.

[REF docs/source/tools/build_thesis_delivery_workbook.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path, PureWindowsPath
import sys
from zipfile import BadZipFile

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path  # noqa: E402
from components.inputs.output_contract import inspect_case_manifest, stage_new_report_bundle, style_workbook  # noqa: E402
from components.nonlinear_time_history.lot_comparison import (  # noqa: E402
    ORIENTATIONS, RESPONSE_RECEIPT_FILE, STATUS_FILE, verify_linked_response_package,
)
from tools.build_remaining_literature_list import INDEX, recorded_reading_evidence  # noqa: E402
from tools.verify_matched_waveforms import REGISTER  # noqa: E402


FILE_TYPES = {".csv", ".docx", ".ebk", ".edb", ".et", ".$et", ".gz", ".json", ".jsonl", ".log",
              ".md", ".pdf", ".png", ".py", ".txt", ".xlsx", ".zip"}
CASE_MANIFEST = Path("00_INPUT_SOURCE", "CASE_MANIFEST.json")
INPUT_PROVENANCE = ROOT / "REVIEW_MAIN/00_INPUT_PROVENANCE/SOURCE_FINGERPRINT_REVIEW.csv"


def _catalog(directory):
    root = require_unlinked_export_path(directory).resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    files = []
    for folder, children, names in os.walk(root):
        parent = Path(folder)
        children[:] = [name for name in children
                       if not name.startswith(".") and not is_linked_path(parent / name)]
        files.extend(parent / name for name in names
                     if not name.startswith(".") and Path(name).suffix.casefold() in FILE_TYPES
                     and not is_linked_path(parent / name) and (parent / name).is_file())
    return root, sorted(files)


def _append(sheet, values, links=None):
    sheet.append([ILLEGAL_CHARACTERS_RE.sub("", value) if isinstance(value, str) else value
                  for value in values])
    row = sheet[sheet.max_row]
    for cell in row:
        if cell.data_type == "f":
            cell.data_type = "s"
    for column, path in (links or {}).items():
        row[column - 1].hyperlink = path.as_uri()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def _saved_status(path):
    try:
        content = json.loads(path.read_text(encoding="utf-8-sig"))
        status = content["status"]
        if not isinstance(status, str) or not status.strip():
            raise ValueError("Invalid status")
    except (OSError, ValueError, TypeError, KeyError):
        return "UNREADABLE_STATUS", [None] * len(ORIENTATIONS)

    histories = content.get("independently_checked_case_histories")
    histories = histories if isinstance(histories, dict) else {}
    endpoints = []
    for direction in ORIENTATIONS:
        history = histories.get(direction)
        value = history.get("last_time_s") if isinstance(history, dict) else None
        endpoints.append(value if type(value) in (int, float) and 0 <= value <= sys.float_info.max else None)
    return status, endpoints


def _response_package_check(receipt, known_files):
    """Verify a local Stage 38 package through the canonical archive reader.

    [REF docs/source/tools/build_thesis_delivery_workbook.py.md]
    The candidate must come from the already scanned evidence, including when
    the saved receipt contains a path from another machine.
    """
    if receipt not in known_files:
        return ("NO_RECEIPT", None, None, None), None
    try:
        saved_path = json.loads(receipt.read_text(encoding="utf-8-sig"))["response_package_path"]
        name = PureWindowsPath(saved_path).name
        if Path(name).suffix.casefold() != ".zip":
            raise ValueError("The receipt does not name a ZIP archive")
        folder = receipt.parent
        candidates = [folder / name, Path(saved_path)]
        if folder.name == "02_RESULTS":
            candidates[:0] = [folder.parent / "07_EXPORT_ZIP" / name, folder.parent / name]
        package = next((path for path in candidates if path in known_files), None)
        if package is None:
            return ("ZIP_NOT_FOUND_LOCALLY", None, None, "Archive is outside the selected evidence or was moved."), None
        verdict = verify_linked_response_package(folder, require_unlinked_export_path(package))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, BadZipFile) as exc:
        return ("VERIFICATION_FAILED", None, None, str(exc)), None
    transfer = verdict.get("etabs_import_completion", {})
    values = (verdict["status"], verdict["comparison_scope"], "Open verified ZIP", None,
              verdict["lot"], verdict["response_package_sha256"], transfer.get("source_edb_sha256"),
              transfer.get("assembly_report_sha256"), transfer.get("receipt_sha256"))
    return values, package


def _managed_runs(sheet, root, paths):
    """Index saved manifests with the shared case checker and return artifact owners.

    [REF docs/source/tools/build_thesis_delivery_workbook.py.md]
    """
    _append(sheet, ("Run path", "Manifest check", "Output stage", "State", "Case ID", "Solver status",
                    "Engineering state", "Issues", "Manifest SHA-256", "Manifest"))
    manifests = {path.parent.parent: path for path in paths if path.parts[-2:] == CASE_MANIFEST.parts}
    for run, manifest in manifests.items():
        checked = inspect_case_manifest(run)
        verified = checked if checked["valid"] else {}
        _append(sheet, (run.relative_to(root).as_posix(), "VALID" if verified else "CHECK_FAILED",
                        verified.get("stage"), verified.get("state"), verified.get("case_id"),
                        verified.get("solver_status", "UNKNOWN"),
                        verified.get("engineering_acceptance", "NOT_VERIFIED"),
                        ", ".join(checked["issues"]) or None, checked.get("manifest_sha256"), "Open manifest"),
                {10: manifest})
    return manifests


def _workbook(evidence, attachments, output, *, verify_packages=False):
    root, evidence_files = _catalog(evidence)
    catalogs = [("Evidence", root, evidence_files)]
    if attachments is not None:
        upload_root, uploads = _catalog(attachments)
        catalogs.append(("Uploads", upload_root, uploads))

    book = Workbook()
    start = book.active
    start.title = "Start here"
    _append(start, ("Resource", "Where to start", "Scope"))
    for title, path, scope in (
        ("Thesis workflow", "docs/00_THESIS_DELIVERY_INDEX.md", "Transfer, native runs, outputs and open work."),
        ("Input provenance review", "REVIEW_MAIN/00_INPUT_PROVENANCE/REVIEW.md", "EDB and workbook identity, original source and conversion checks."),
        ("Review register", "07_REVIEW_MAIN/README.md", "Discrepancies, archived evidence and review workflow."),
        ("Output layout", "docs/OUTPUT_FOLDER_STANDARD.md", "Managed run folders, report locations and compatibility."),
        ("Engineering acceptance", "docs/00_THESIS_ACCEPTANCE_GATES.md", "Independent structural approval criteria."),
        ("Stage 38", "docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md", "Run, publish and verify an accepted XY/YX pair."),
        ("Conventional, FVD and BRB", "docs/source/components/nonlinear_time_history/lot_comparison.py.md",
         "Member and device output definitions and comparison options."),
        ("Matched-record source", str(REGISTER.relative_to(ROOT)), "Registered file identity. Use the waveform audit to recheck files."),
        ("Master literature index", str(INDEX.relative_to(ROOT)), "Recorded review markers and the use of each source."),
    ):
        _append(start, (title, "Open source", scope), {2: ROOT / path})
    known_files = set(evidence_files)
    local_index = root / "THESIS_EVIDENCE_INDEX.md"
    if local_index in known_files:
        _append(start, ("Local evidence index", "Open index", "Saved project workbooks, figures and response packages."),
                {2: local_index})
    for title, scope in (
        ("Input provenance", "Dated ETABS and workbook hash checks, with separate Windows transfer binding."),
        ("Saved runs", "Reported endpoints come from saved JSON. Process status requires a live check."),
        ("Managed runs", "Recorded solver state, engineering state and manifest check. Filter Files by the same run path."),
        ("Matched records", "Registered components, sampling, end time, PGA and source fingerprint."),
        ("Literature", "Catalogue reading evidence, citations and relevance."),
        ("Files", "Browse local project and supplied artifacts, including original and replayed copies."),
    ):
        _append(start, (title, "Open sheet", scope))
        target = start.cell(start.max_row, 2)
        target.hyperlink = Hyperlink(ref=target.coordinate, location=f"'{title}'!A1")
    if verify_packages:
        _append(start, ("Response packages", "See Saved runs",
                        "Checks lot, archive identity and XY/YX scope. Shows ETABS fingerprints when recorded."))

    provenance = book.create_sheet("Input provenance")
    provenance_fields = ("Check date", "Check ID", "Artifact", "Byte check", "Public SHA-256",
                         "Windows transfer binding", "Evidence and limits")
    _append(provenance, provenance_fields)
    for record in _rows(INPUT_PROVENANCE):
        _append(provenance, tuple(record[field] or None for field in provenance_fields))

    runs = book.create_sheet("Saved runs")
    headers = ("Case path", "Saved status", "Reported XY (s)", "Reported YX (s)", "Receipt", "Status file")
    if verify_packages:
        headers += ("Package check", "Verified scope", "Verified archive", "Package details", "Verified lot",
                    "Verified ZIP SHA-256", "Recorded EDB SHA-256", "Recorded assembly report SHA-256",
                    "Recorded ETABS import receipt SHA-256")
        runs.freeze_panes = "C2"
    _append(runs, headers)
    for path in evidence_files:
        if path.name != STATUS_FILE:
            continue
        status, endpoints = _saved_status(path)
        receipt = path.with_name(RESPONSE_RECEIPT_FILE)
        present = receipt in known_files
        links = {6: path}
        if present:
            links[5] = receipt
        values = (path.parent.relative_to(root).as_posix(), status, *endpoints,
                  "Open receipt" if present else None, "Open JSON")
        if verify_packages:
            checked, package = _response_package_check(receipt, known_files)
            values += checked
            if package is not None:
                links[9] = package
        _append(runs, values, links)

    managed = book.create_sheet("Managed runs")
    manifests = _managed_runs(managed, root, evidence_files)

    motions = book.create_sheet("Matched records")
    _append(motions, ("Event", "Component", "Registered filename", "Digitization step (s)",
                      "Recorded end (s)", "Matched PGA (g)", "Registered SHA-256"))
    for row in _rows(REGISTER):
        _append(motions, (row["event"], row["component"], row["source_filename"], float(row["matched_dt_s"]),
                          float(row["matched_end_time_s"]), float(row["matched_pga_g"]), row["matched_sha256"]))

    papers = book.create_sheet("Literature")
    _append(papers, ("ID", "Topic", "Reading evidence", "Title", "Authors", "DOI", "Recorded relevance"))
    for row in _rows(INDEX):
        _append(papers, (row["ID"], row["Category"], recorded_reading_evidence(row), row["Title"],
                         row["Authors"], row["DOI"], row["Thesis_relevance"]))

    files = book.create_sheet("Files")
    _append(files, ("Collection", "Type", "File", "Parent folder", "Open", "Run path"))
    for collection, catalog_root, paths in catalogs:
        for path in paths:
            if path == output:
                continue
            run = next((parent for parent in path.parents if parent in manifests), None)
            file_suffix = path.suffix.lower()
            # Python source artifacts are locatable without launching them through Excel.
            link_file = file_suffix != ".py"
            links = {5: path} if link_file else {}
            if run is not None:
                links[6] = manifests[run]
            _append(files, (collection, file_suffix.lstrip("."), path.name,
                            path.parent.relative_to(catalog_root).as_posix(), "Open file" if link_file else "Path only",
                            run.relative_to(root).as_posix() if run is not None else None), links)

    style_workbook(book)
    for sheet, columns, height in ((start, (3,), 30), (provenance, (7,), 55), (papers, (4, 5, 7), 44)):
        for row in sheet.iter_rows(min_row=2):
            sheet.row_dimensions[row[0].row].height = height
            for index in columns:
                row[index - 1].alignment = Alignment(wrap_text=True, vertical="top")
    for sheet, columns in ((runs, (3, 4)), (motions, (4, 5, 6))):
        for column in columns:
            for cell in sheet[get_column_letter(column)][1:]:
                cell.number_format = "0.00000" if sheet == motions and column == 6 else "0.000"
    return book


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--evidence-root", type=Path, required=True, help="Local folder with saved Stage 38 evidence")
    parser.add_argument("--attachments-root", type=Path, help="Optional folder of supplied research files")
    parser.add_argument("--output", type=Path, required=True, help="New private .xlsx filename")
    parser.add_argument("--verify-response-packages", action="store_true",
                        help="Check Stage 38 response archives inside the selected local evidence")
    options = parser.parse_args(argv)
    output = require_unlinked_export_path(options.output)
    if output.suffix.lower() != ".xlsx":
        parser.error("--output must be a new .xlsx file")
    with stage_new_report_bundle(output.parent, (output.name,)) as (_, staged):
        workbook = _workbook(options.evidence_root, options.attachments_root, output.resolve(),
                             verify_packages=options.verify_response_packages)
        workbook.save(staged / output.name)
        workbook.close()
    print(output.resolve())


if __name__ == "__main__":
    main()
