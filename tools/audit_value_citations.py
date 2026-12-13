"""Index registered values and potential citations in tracked code, JSON and Excel.

[REF docs/source/tools/audit_value_citations.py.md]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.inputs.output_contract import stage_new_report_bundle  # noqa: E402
from tools import audit_literature_code_map as citations  # noqa: E402
from tools import build_verified_values_register as register  # noqa: E402

INDEX = "VALUE_CITATIONS.json"
CODE = {".py", ".tcl", ".js", ".mjs", ".bat", ".html", ".ps1", ".cpp", ".c"}
WORKBOOK = {".xlsx", ".xlsm"}
# Match only explicitly labelled references. Preserve compound numbers and panels.
NUMBER = r"[A-Z]?\d+(?:[.\-–]\d+)*(?:[a-z]|\([a-z]\))?(?!\w)"
LABEL = re.compile(rf"\b(?P<kind>Tables?|Tabs?\.?|Figures?|Figs?\.?)\s+{NUMBER}"
                   rf"(?:(?:,\s*|\s+and\s+|/){NUMBER})*", re.I)
KEY = re.compile(r"(?<![\w.\-])[\w-]+(?:\.[\w-]+)+(?![\w.\-])")
ID = re.compile(r"\b(?:L\d{3}|R(?:0[1-9]|1[0-3]))\b")
DOI = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
CARD = "Material_Catalog/PEER_Web_ESFI_Patch.json"
CARD_FIELD = re.compile(r"PEER_Web_ESFI_Patch(?:\.json)? (\w+)\.(\w+)")


def with_locators(row):
    """Expose explicit locator labels, retaining original evidence including comparisons."""
    labels = {"Table": [], "Figure": []}
    for field in ("Locator", "Rechecked_locator"):
        for match in LABEL.finditer(row[field]):
            kind = "Table" if match[0].lower().startswith("t") else "Figure"
            labels[kind].append(match[0])
    enriched = dict(row, **{k: " | ".join(dict.fromkeys(v)) for k, v in labels.items()})
    fields = ("Source_title", "Source_authors", "DOI", "Cited_pages", "PDF_pages", "Table", "Figure")
    enriched["Unrecorded"] = ", ".join(k for k in fields if not enriched[k].strip())
    return enriched


def _json_text(obj, pointer=""):
    if isinstance(obj, dict):
        for key, value in obj.items():
            child = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
            yield child, key
            yield from _json_text(value, child)
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            yield from _json_text(value, f"{pointer}/{i}")
    elif isinstance(obj, str):
        yield pointer, obj


def _text(data, suffix):
    if suffix in WORKBOOK:
        book = load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        try:
            for sheet in book.worksheets:
                sheet.reset_dimensions()
                for row in sheet:
                    for cell in row:
                        text = cell.value
                        if isinstance(text, str):
                            if cell.data_type == "f":
                                # L123 and R10 in a formula normally denote addresses.
                                text = " ".join(re.findall(r'"([^"]*)"', text))
                            if text:
                                yield f"'{sheet.title.replace(chr(39), chr(39)*2)}'!{cell.coordinate}", text
        finally:
            book.close()
    elif suffix == ".json":
        yield from _json_text(json.loads(data.decode("utf-8-sig")))
    else:
        for i, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
            yield str(i), line


class Scanner:
    """Separate key evidence and catalog comparisons from candidate source mentions."""

    def __init__(self, values, sources):
        self.keys = {row["Key"]: row["Source"] for row in values}
        self.sources = sources
        self.dois = defaultdict(list)
        self.linked = defaultdict(list)
        for source, item in sources.items():
            if item["DOI"]:
                self.dois[citations.canonical_doi(item["DOI"])].append(source)
        for row in values:
            key = row["Key"]
            for path in row["Runtime_module_paths"].split("; "):
                if path:
                    self.linked[path].append(("", "TEST_OBSERVED", row["Source"], key))
            match = CARD_FIELD.search(row.get("Consumer", ""))
            if match:
                self.linked[CARD].append((f"/{match[1]}/{match[2]}", "CATALOG_COMPARISON", row["Source"], key))

    def _matches(self, text):
        if "." in text:
            for key in KEY.findall(text):
                if key in self.keys:
                    yield "KEY_TEXT", self.keys[key], key
        for code in ID.findall(text):
            if code in self.sources:
                yield "ID", code, ""
        if "10." in text:
            for raw in DOI.findall(text):
                doi = citations.canonical_doi(raw)
                for code in self.dois.get(doi, ()):
                    yield "DOI", code, ""
        if "L105" in self.sources and re.search(r"\bNBC\s*105\s*:\s*2025\b", text, re.I):
            yield "STANDARD_EDITION", "L105", ""

    def scan(self, path, relative, data=None):
        """Return distinct mentions per line, JSON pointer or worksheet address."""
        matches = list(self.linked.get(relative, ()))
        for location, text in _text(path.read_bytes() if data is None else data, path.suffix.lower()):
            matches.extend((location, *item) for item in dict.fromkeys(self._matches(text)))
        return [dict(File=relative, Location=loc, Kind=kind, Source=code, Key=key)
                for loc, kind, code, key in matches]


def inventory(scanner, root, paths):
    """Report every path, including unreadable files and files without explicit links."""
    files, locations = [], []
    for rel in sorted(paths):
        path = root / rel
        rows, digest = [], ""
        try:
            if path.resolve() != path:
                raise OSError("Linked input")
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if data.startswith(b"version https://git-lfs.github.com/spec/"):
                status = "LFS_POINTER"
            else:
                rows = scanner.scan(path, rel, data)
                status = "INDEXED" if rows else "NO_EXPLICIT_LINK"
        except (OSError, ValueError, InvalidFileException, BadZipFile, KeyError, ParseError) as exc:
            status = f"UNREADABLE_{type(exc).__name__}"
        locations.extend(rows)
        files.append(dict(File=rel, Format=path.suffix.lower()[1:], Status=status,
                          Key_links=sum(bool(r["Key"]) for r in rows), Mentions=sum(not r["Key"] for r in rows),
                          SHA256=digest))
    return files, locations


def build(paths=None):
    """Build a companion index from live registrations and the current working tree."""
    values = [with_locators(row) for row in register.rows()]
    sources = {code: dict(Source=code, Title=item["Title"], Authors=item["Authors"], DOI=item["DOI"],
                          URL="https://doi.org/" + item["DOI"] if item["DOI"] else register.SOURCE_LINKS.get(code, ""))
               for code, item in register.source_index().items()}
    crosswalk = ROOT / citations.DEFAULT_OUT / citations.CSV_NAME
    with crosswalk.open(encoding="utf-8-sig", newline="") as handle:
        aliases = {row["reference_id"]: row["also_listed_as"] for row in csv.DictReader(handle)}
    for code, ref in citations.load_register(ROOT).items():
        target = aliases.get(code) or ("L105" if code == "R10" else "")
        if target in sources:
            sources[code] = dict(sources[target], Source=code, Alias=target)
            if ref["url"]:
                sources[code]["URL"] = ref["url"]
        else:
            sources[code] = dict(Source=code, Title=ref["title"], Authors="", DOI=ref["doi"], URL=ref["url"])
    if paths is None:
        names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
        paths = [name for name in names if Path(name).suffix.lower() in CODE | WORKBOOK | {".json"}]
    files, locations = inventory(Scanner(values, sources), ROOT, paths)
    inputs = (register.SOURCE_INDEX, register.LOCATION_CHECKS, crosswalk, ROOT / citations.REGISTER)
    return dict(head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                scope="Static working-tree references. Identifiers and DOIs are candidates only. "
                      "Blank fields are unrecorded or inapplicable. No numeric similarity matching.",
                input_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in inputs},
                engineering_acceptance="NOT_VERIFIED", values=values, sources=list(sources.values()),
                locations=locations, files=files)


def main():
    """Publish a new JSON index without changing the scanned files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    with stage_new_report_bundle(args.output_dir, [INDEX]) as (_, staging):
        report = build()
        (staging / INDEX).write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2),
                                     encoding="utf-8")
    print({k: len(report[k]) for k in ("values", "sources", "locations", "files")})


if __name__ == "__main__":
    main()
