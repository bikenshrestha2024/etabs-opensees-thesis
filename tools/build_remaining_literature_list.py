"""Generate the list of papers whose full text has not yet been read, with a Crossref DOI check.

[REF LITERATURE/MASTER_LITERATURE_INDEX.csv]
A paper counts as read when its catalog note records a full read. Explicit partial or scope-only markers remain pending.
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
READ_MARKERS = ("PRIMARY_READ", "READ_IN_FULL", "read in full", "READ_FULL", "full text read", "Table 1 equations")
# DOIs that Crossref does not hold but whose publisher page prints the same DOI (checked 2026-12-02).
PUBLISHER_CONFIRMED = {"10.2495/FSI050111": "PUBLISHER_PAGE_CONFIRMED (witpress.com/elibrary/wit-transactions-on-engineering-sciences/84/15718; not held by Crossref)"}
FIELDS = ["ID", "Authors", "Title", "DOI", "DOI_check", "Read_status", "Needed_for"]


def is_read(row: dict) -> bool:
    """Classify recorded reading evidence, not engineering acceptance.

    Explicit scope-only or partial primary reads remain pending. The access
    field can record a full-text read independently of redistribution rights.
    [REF docs/source/tools/build_remaining_literature_list.py.md]
    """
    text = " ".join((row["Thesis_relevance"], row["PDF_inventory"],
                     row["Journal_or_report"])).lower()
    access = row.get("PDF_access_and_license", "").lower()
    if re.search(r"primary_read_(?:scope|partial)", text) or re.search(
        r"\bread\s+\d{4}-\d{2}-\d{2}\s+for\s+eq\.", access
    ):
        return False
    if any(m.lower() in text for m in READ_MARKERS):
        return True
    return bool(re.search(
        r"(?<!not )(?<!never )(?<!not re-)(?:\bfull text read\b|\bread in full\b)",
        access,
    ))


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
        Reading status remains the existing recorded-evidence classifier.
        DOI title checks do not establish full-text or engineering verification.
    """
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    out = []
    with INDEX.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if is_read(row):
                continue
            doi = row["DOI"].strip()
            # Offline classification needs no network for empty or known DOI keys.
            if offline and doi and doi not in cache and doi not in PUBLISHER_CONFIRMED:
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
          "Generated by `tools/build_remaining_literature_list.py` from `MASTER_LITERATURE_INDEX.csv`. A paper is listed until its index note says its full text was read. `DOI_check` compares the index title with the Crossref title.", "",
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
