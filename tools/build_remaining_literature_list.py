"""Generate the list of papers whose full text has not yet been read, with a Crossref DOI check.

[REF LITERATURE/MASTER_LITERATURE_INDEX.csv]
Explicit full-read wording and inherited reading markers are distinguished. Partial or scope-only records remain pending.
Writes LITERATURE/REMAINING_VERIFICATION_LIST.{csv,md}. Network: api.crossref.org (DOI title check, cached in
LITERATURE/.doi_check_cache.json). Offline runs reuse the cache. [REF docs/source/tools/build_remaining_literature_list.py.md]
"""
from __future__ import annotations

import csv
import difflib
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv"
CACHE = ROOT / "LITERATURE" / ".doi_check_cache.json"
# Explicit negation prefixes are excluded for both prose and legacy tokens.
# Do not infer full reading from a table/equation locator alone.
_NEGATED = r"(?<!not )(?<!never )(?<!not yet )(?<!not re-)(?<!never re-)(?<!not yet re-)(?<!not_)(?<!never_)"
_FULL_READ = re.compile(_NEGATED + r"(?:\bfull text read\b|\bread in full\b)")
_LEGACY_READ = re.compile(_NEGATED + r"(?:primary_read|read_in_full|read_full)")
_SCOPE_ONLY = re.compile(r"primary_read_(?:scope|partial)")
_EQUATION_ONLY = re.compile(r"\bread\s+\d{4}-\d{2}-\d{2}\s+for\s+eq\.")
_CATALOG_ALIAS = re.compile(r"Alias of (L[0-9]{3})")
# DOIs that Crossref does not hold but whose publisher page prints the same DOI (checked 2026-12-02).
PUBLISHER_CONFIRMED = {"10.2495/FSI050111": "PUBLISHER_PAGE_CONFIRMED (witpress.com/elibrary/wit-transactions-on-engineering-sciences/84/15718; not held by Crossref)"}
# DataCite-registered DOIs (datasets, theses, repositories) are absent from Crossref by design;
# metadata checked on api.datacite.org 2026-12-21 and 2026-12-29 against the citing text.
DATACITE_CONFIRMED = {doi: "DATACITE_RECORD_CONFIRMED (api.datacite.org; not a Crossref DOI)"
                      for doi in ("10.17603/ds22951", "10.17603/ds2sq2k", "10.26021/16632", "10.5281/zenodo.6795612",
                                  "10.5169/seals-13741", "10.5281/zenodo.22087404", "10.5281/zenodo.17478025", "10.17603/ds2-46wc-n185")}
FIELDS = ["ID", "Authors", "Title", "DOI", "DOI_check", "Read_status", "Needed_for"]
RECORDED_READING_EVIDENCE = frozenset({"RECORDED_FULL_TEXT", "RECORDED_LEGACY_MARKER"})


def recorded_reading_evidence(row: dict) -> str:
    """Distinguish explicit catalog wording from inherited reading markers.

    Args:
        row: Master literature index record.
    Returns:
        RECORDED_FULL_TEXT, RECORDED_LEGACY_MARKER, PENDING_SCOPE or
        PENDING_NO_FULL_READ.
    References:
        [REF docs/source/tools/build_remaining_literature_list.py.md]
    Limitations:
        Classify recorded text, not independent review of a publication.
        Explicit scope markers take precedence; known immediate negation
        prefixes are excluded, not arbitrary natural-language inference.
        The legacy class preserves earlier review records for follow-up.
    """
    text = " ".join((row["Thesis_relevance"], row["PDF_inventory"],
                     row["Journal_or_report"])).lower()
    access = row.get("PDF_access_and_license", "").lower()
    if _SCOPE_ONLY.search(text) or _EQUATION_ONLY.search(access):
        return "PENDING_SCOPE"
    if _FULL_READ.search(text) or _FULL_READ.search(access):
        return "RECORDED_FULL_TEXT"
    if _LEGACY_READ.search(text):
        return "RECORDED_LEGACY_MARKER"
    return "PENDING_NO_FULL_READ"


def is_read(row: dict) -> bool:
    """Keep historical pending-list membership for recorded reading evidence.

    [REF docs/source/tools/build_remaining_literature_list.py.md]
    A recorded marker is not an independently verified full-text read,
    redistribution permission or engineering acceptance.
    """
    return recorded_reading_evidence(row) in RECORDED_READING_EVIDENCE


def resolved_catalogue_aliases(rows):
    """Map aliases that point directly to a canonical catalogue entry."""
    entries = [(row, _CATALOG_ALIAS.fullmatch(row["PDF_inventory"])) for row in rows]
    canonical_ids = {row["ID"] for row, alias in entries if alias is None}
    return {row["ID"]: alias[1] for row, alias in entries if alias and alias[1] in canonical_ids}


def pending_sources(rows):
    """Project unread works once and leave unresolved aliases visible for review."""
    rows = list(rows)
    aliases = resolved_catalogue_aliases(rows)
    for row in rows:
        if row["ID"] not in aliases and not is_read(row):
            yield row


def crossref_title(doi: str, cache: dict) -> str:
    if doi in cache:
        return cache[doi]
    try:
        url = "https://api.crossref.org/works/" + urllib.parse.quote(doi)
        msg = json.load(urllib.request.urlopen(url, timeout=20))["message"]
        cache[doi] = (msg.get("title") or [""])[0]
    except Exception as exc:  # network or unknown DOI
        cache[doi] = "ERROR " + str(exc)[:40]
    return cache[doi]


def doi_check(row: dict, cache: dict) -> str:
    doi = row["DOI"].strip()
    if doi in PUBLISHER_CONFIRMED:
        return PUBLISHER_CONFIRMED[doi]
    if doi in DATACITE_CONFIRMED:
        return DATACITE_CONFIRMED[doi]
    if not doi:
        return "NO_DOI_IN_INDEX"
    got = crossref_title(doi, cache)
    if got.startswith("ERROR"):
        return "NOT_RESOLVED_BY_CROSSREF (" + got + ")"
    a = re.sub(r"\W+", " ", row["Title"].lower()).strip()
    b = re.sub(r"\W+", " ", got.lower()).strip()
    ratio = difflib.SequenceMatcher(None, a[:80], b[:80]).ratio()
    return "CROSSREF_TITLE_MATCH" if ratio >= 0.6 else "TITLE_DIFFERS: " + got[:70]


def build(offline: bool = False) -> list:
    """Project unread source records without truncating bibliographic details.

    Args:
        offline: Reuse existing DOI metadata without network or cache writes.
    Returns:
        Pending rows in master-index order, retaining complete source fields.
    References:
        [REF docs/source/tools/build_remaining_literature_list.py.md]
    Limitations:
        Reading status is catalog evidence, not independent verification.
        DOI title checks do not establish full-text or engineering verification.
    """
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    out = []
    with INDEX.open(encoding="utf-8", newline="") as stream:
        for row in pending_sources(csv.DictReader(stream)):
            doi = row["DOI"].strip()
            # Offline classification needs no network for empty or known DOI keys.
            if offline and doi and doi not in cache and doi not in PUBLISHER_CONFIRMED and doi not in DATACITE_CONFIRMED:
                check = "NOT_CHECKED_OFFLINE"
            else:
                check = doi_check(row, cache)
            out.append(dict(
                ID=row["ID"], Authors=row["Authors"], Title=row["Title"],
                DOI=row["DOI"], DOI_check=check, Read_status="NOT_READ_IN_FULL",
                Needed_for=row["Thesis_relevance"],
            ))
    # An offline audit is read-only with respect to the metadata cache.
    if not offline:
        CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True), encoding="utf-8")
    return out


def render(rows: list) -> tuple:
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, FIELDS, quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    md = ["# Papers still to verify (generated)", "",
          "Generated by `tools/build_remaining_literature_list.py` from `MASTER_LITERATURE_INDEX.csv`. A paper is listed until its index note records full-text wording or an inherited reading marker. Resolved aliases follow the canonical entry. `DOI_check` compares the index title with the Crossref title.", "",
          f"{len(rows)} papers listed.", "", "| ID | Authors | Title | DOI | DOI check | Needed for |", "|---|---|---|---|---|---|"]
    for r in rows:
        md.append("| " + " | ".join(str(r[k]).replace("|", "/") for k in ("ID", "Authors", "Title", "DOI", "DOI_check", "Needed_for")) + " |")
    return buf.getvalue(), "\n".join(md) + "\n"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    rows = build(offline="--offline" in argv)
    csv_text, md_text = render(rows)
    (ROOT / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv").write_text(csv_text, encoding="utf-8", newline="")
    (ROOT / "LITERATURE" / "REMAINING_VERIFICATION_LIST.md").write_text(md_text, encoding="utf-8", newline="")
    print(f"rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
