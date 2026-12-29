"""Build one register of every paper and building code with clause, table, figure, equation and page number.

[REF LITERATURE/MASTER_LITERATURE_INDEX.csv, title, authors and DOI of every source]
[REF docs/source/tools/build_source_locators.py.md]

Reads the registers that already hold locators and joins them by source ID:

  VALUE_REGISTER      LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv
  READING_REGISTER    LITERATURE/THESIS_READING_REGISTER.csv
  EVIDENCE_REGISTER   LITERATURE/CHS457_EVIDENCE.csv and CHS457_DETAIL_EVIDENCE.csv
  CODE_VALUE_REGISTER engineering/registry/CODE_VALUE_LOCATORS.csv
  NBC_REGISTER        docs/nbc105/normative_register/NORMATIVE_REGISTER.csv
  REPORT_SOURCES      components/validation/report_sources.py
  READING_DIGEST      LITERATURE/PAPER_DIGESTS/L*_digest.md
  DOCUMENT_CHECK      LITERATURE/CODE_PAGES.csv, pages looked up in the document itself
  CITED_IN_REPOSITORY code and paper citations in the program, the guides and the viva notes

A place is only split into columns, never guessed. ``Recorded_as`` keeps the original wording. ``Page_basis`` is RECORDED when the page stands in the
evidence, SAME_PLACE when another citation gives one page for the same table, figure or equation, NBC_REGISTER when it is the page where that clause, table
or figure starts in NORMATIVE_REGISTER.csv, and MISSING when no page is recorded. ``CODE_PAGES.csv`` also gives the PDF page of the other printed pages of
the same document.
No PDF is opened and no network is used.

    python tools/build_source_locators.py            write LITERATURE/SOURCE_LOCATORS.csv, SOURCE_REFERENCES.csv and SOURCE_REFERENCES.md
    python tools/build_source_locators.py --check    exit 1 when the committed files are out of date
    python tools/build_source_locators.py --xlsx F   also write the Excel copy
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import subprocess
import sys
import urllib.parse
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CODE_PAGES = "LITERATURE/CODE_PAGES.csv"
LOCATORS, REFERENCES, READABLE = "LITERATURE/SOURCE_LOCATORS.csv", "LITERATURE/SOURCE_REFERENCES.csv", "LITERATURE/SOURCE_REFERENCES.md"
PLACE = ("Clause", "Table", "Figure", "Equation")
LOCATOR_FIELDS = ("ID", "Type", "Authors", "Year", "Title", "DOI", *PLACE, "Page", "PDF_page", "Page_basis", "Subject", "Recorded_as", "Evidence", "Used_in", "Link")
REFERENCE_FIELDS = ("ID", "Type", "Authors", "Year", "Title", "Publication", "DOI", "Link", "Clauses", "Tables", "Figures", "Equations", "Pages", "PDF_pages",
                    "Places", "Reading", "Open_items", "Also_listed_as")
# The publisher reserves text and data mining for these papers, so only their bibliographic data is listed. [REF LITERATURE/PAPER_DIGESTS/README.md]
METADATA_ONLY = frozenset({"L018", "L021", "L023", "L176", "L177", "L178"})
SAME_SOURCE = {"L104": "L078"}

# ---------------------------------------------------------------- places inside a text
_NUM = r"(?:[A-Z]{1,3}[.\-]?)?\d+[A-Za-z]?(?:[.\-/]\d+[A-Za-z]?)*(?:-[A-Z](?![\w.\-]))?"
_ITEM = rf"(?:\((?:{_NUM}|[a-z])\)|{_NUM}(?:\s?\((?:\d{{1,2}}[a-z]?|[a-zA-Z]|[ivx]{{1,4}})\))*|[IVX]{{1,5}}\b)(?![\d])"
_RANGE = rf"{_ITEM}(?:\s?(?:–|—|-|\bto\b)\s?(?:{_ITEM}|\([a-z]\)))?"
_KINDS = {
    "Clause": r"§§?|[Cc]l(?:auses?|s)?\.?(?=\s?\(?[A-Z]?[.\-]?\d)|[Ss]ec(?:tions?|ts?|s)?\.?(?=\s?\(?[A-Z]?[.\-]?\d)",
    "Table": r"[Tt]ables?|Tab\.", "Figure": r"[Ff]ig(?:ures?|s)?\.?(?=\s?\(?[A-Z\d])", "Equation": r"[Ee]q(?:uations?|s|n)?\.?(?=\s?\(?[A-Z]?[.\-]?\d)",
    "Chapter": r"[Cc]h(?:apters?|ap|s)?\.?(?=\s?\d)"}
_PG = r"(?:(?:[A-Z]{1,2}[.\-])?\d+(?:[.\-]\d+)*|[ivxl]+\b)"
_PAGE = (rf"(?:(?P<pdf>PDF)\s+(?:pp?\.?\s*|pages?\s+)?(?=[\divx])|(?:[Pp]rinted|[Pp]rint|(?P<version>[Mm]anuscript|[Pp]reprint)|[Aa]rticle)?\s?(?:\bpp?\.|\b[Pp]ages?\b)\s*)"
         rf"(?P<pages>{_PG}(?:\s?(?:–|—|-|\bto\b|,|,?\s?\band\b|&)\s?{_PG}(?!\.?\d|\s?(?:mm|kN|MPa|m|s|per|storeys?|specimens?)\b|\s?%))*)")
_TOKEN = re.compile(
    rf"(?P<page>{_PAGE})|(?P<annex>Annex\s+[A-Z](?![.\-]?\d)\b|Appendix\s+[A-Z](?![.\-]?\d)\b)"
    rf"|(?P<app>(?:Annex|Appendix)\s+[A-Z]?[.\-]?\d+(?:[.\-]\d+)*(?:\([a-z0-9]\))*)"
    rf"|(?P<extra>ESM ?\d*\s+|Supplementary\s+)?(?:{'|'.join(f'(?P<{k}>(?<![A-Za-z]){v})' for k, v in _KINDS.items())})\s?(?P<first>{_RANGE})"
    r"|(?P<part>\b(?:[Aa]bstract|[Cc]onclusions?(?:\s\d+(?![.\d]))?)\b)")
_MORE = re.compile(rf"\s?(?:,\s?and|,|and|&|or)\s?({_RANGE})(?!\s?(?:mm|kN|MPa|m|s|storeys?|specimens?)\b|\s?%)")
_MORE_BRACKETED = re.compile(r"\s?(?:,\s?and|,|and|&|or)\s?(\((?:[A-Z]?\d+(?:[.\-]\d+)*[a-z]?)\)(?:\s?[–-]\s?\(\d+[a-z]?\))?)")
_PLURAL = re.compile(r"§§|s\.?$")
_BREAK = re.compile(r"\b(?:vs\.?|versus|against|compared)\b")


def _clean(item):
    item = re.sub(r"\((\d+[a-z]?)\)\s?(?:–|—|-)\s?\((\d+[a-z]?)\)", r"\1–\2", re.sub(r"\s+", " ", item).strip())
    return item[1:-1] if re.fullmatch(r"\([^()]*\)", item) else item


def _tokens(text):
    """Page and place tokens of a text in reading order, each as (kind, values, start, end)."""
    found, at = [], 0
    while m := _TOKEN.search(text, at):
        at = m.end()
        if m["page"]:
            found.append(["PDF_page" if m["pdf"] else "Page", [(f"{m['version'].lower()} " if m["version"] else "") + re.sub(r"\s+", " ", m["pages"]).strip()], m.start(), at])
        elif m["annex"]:
            found.append(["annex", [re.sub(r"\s+", " ", m["annex"])], m.start(), at])
        elif m["app"] or m["part"]:
            found.append(["Clause", [re.sub(r"\s+", " ", m["app"] or m["part"].capitalize())], m.start(), at])
        else:
            kind = next(k for k in _KINDS if m[k])
            values, more = [_clean(m["first"])], _MORE if _PLURAL.search(m[kind]) else _MORE_BRACKETED
            while n := more.match(text, at):
                values.append(_clean(n[1]))
                at = n.end()
            prefix = (m["extra"] or "").strip()
            values = [f"{prefix} {v}" if prefix else v for v in values if not (kind == "Clause" and re.match(r"0\.\d", v))]
            if not values:
                continue
            found.append(["Clause", [f"Chapter {v}" for v in values], m.start(), at] if kind == "Chapter" else [kind, values, m.start(), at])
    return found


def places(text):
    """Split a written locator into places, one dictionary with Clause, Table, Figure, Equation, Page and PDF_page for each.

    A page belongs to the places written before it, ``Table 1 p. 7, Fig. 5 p. 9``, or to the places after it when the text starts with its pages,
    ``PDF pp. 3–8 §§2–3, pp. 8–17 §4``. A place without a page stays without one.
    [REF docs/source/tools/build_source_locators.py.md]
    """
    tokens = _tokens(text)
    if not tokens:
        return []
    is_page = lambda t: t[0] in ("Page", "PDF_page")
    pages = sum(map(is_page, tokens))
    leading = is_page(tokens[0]) and not is_page(tokens[-1]) and ";" not in text[tokens[0][3]:tokens[-1][2]] and (
        pages > 1 or (len(tokens) > 1 and ("," not in (gap := text[tokens[0][3]:tokens[1][2]]) or (gap == ", " and tokens[0][1][0].isdigit()))))
    groups, group, annex, all_pdf = [], defaultdict(list), "", False

    def flush():
        nonlocal group
        if any(group.values()):
            groups.append({k: "; ".join(dict.fromkeys(group[k])) for k in (*PLACE, "Page", "PDF_page")})
        group = defaultdict(list)

    for i, (kind, values, start, end) in enumerate(tokens):
        gap = text[tokens[i - 1][3]:start] if i else ""
        has_page = bool(group["Page"] or group["PDF_page"])
        has_place = any(group[k] for k in PLACE)
        if _BREAK.search(gap):
            flush()
            has_page = has_place = False
        if kind == "annex":
            if has_page and not leading:
                flush()
            annex = values[0]
            following = tokens[i + 1] if i + 1 < len(tokens) else None
            if following is None or is_page(following) or following[2] - end > 3:
                group["Clause"].append(annex)
                annex = ""
            continue
        if kind in ("Page", "PDF_page"):
            joined = i and is_page(tokens[i - 1]) and re.fullmatch(r"[\s/,(]*", gap)
            if has_page and not joined:
                flush()
            elif leading and has_place:
                flush()
            if leading:
                all_pdf = all_pdf or kind == "PDF_page"
                kind = "PDF_page" if all_pdf and not (joined and kind == "Page") else kind
            group[kind] += values
            continue
        if (has_page and not leading) or (";" in gap and has_place):
            flush()
        if annex and i and ";" in gap:
            annex = ""
        named = annex and not re.match(r"Annex|Appendix|Abstract|Conclusion", values[0])
        group[kind] += [v if re.match(rf"{annex[-1]}[-.]?\d", v) else f"{annex} {'§' if kind == 'Clause' else ''}{v}" for v in values] if named else values
    flush()
    # "§5.2, p. 77, Eqs. 5.2.1 and 5.2.3": an equation or table that carries the number of the clause before it stands on the page of that clause.
    number = lambda v: re.sub(r"^.*?(?=[A-Z]?\d)", "", v)
    for before, after in reversed(list(zip(groups, groups[1:]))):
        items = [number(v) for k in PLACE[1:] for v in after[k].split("; ") if v]
        clauses = [number(v) for v in before["Clause"].split("; ") if v]
        if items and not (after["Clause"] or after["Page"] or after["PDF_page"]) and (before["Page"] or before["PDF_page"]) and all(
                any(re.match(rf"{re.escape(c)}(?![\d])", i) for c in clauses) for i in items):
            for kind in PLACE[1:]:
                before[kind] = "; ".join(filter(None, (before[kind], after[kind])))
            groups.remove(after)
    return groups


# ---------------------------------------------------------------- sources
# Building codes as they are written in the program and the guides. A plain "NBC 105" is the 2025 edition of this project.
CODES = {
    "L105": r"NBC[ -]?105(?:[-: ]+2025)?(?![-: ]?20[01]\d|[-: ]?2020|[-: ]?1994|\d)", "L354": r"NBC[ -]?105[-: ]2020", "L359": r"NBC[ -]?103\b", "L360": r"NBC[ -]?110\b",
    "L069": r"IS[ :]?456(?:[-: ]+2000)?\b", "L077": r"IS[ :]?1786(?:[-: ]+2008)?\b", "L078": r"IS[ :]?13920(?:[-: ]+2016)?\b(?![-: ]*1993)", "L341": r"IS[ :]?16700(?:[-: ]+2023)?\b",
    "L350": r"IS[ :]?800(?:[-: ]+2007)?\b", "L351": r"IS[ :]?1893(?: ?\(?Part ?1\)?)?(?:[-: ]+2016)?\b", "L358": r"IS[ :]?875 ?\(?Part ?2\)?(?:[-: ]+1987)?",
    "L342": r"ACI (?:CODE-)?318-25", "L343": r"ACI 318-19", "L344": r"AISC 341-22", "L345": r"AISC 342(?:-22)?\b", "L346": r"AISC 360-22", "L356": r"AISC 341-10", "L357": r"AISC 360-16",
    "L414": r"AISC 303(?:-22)?\b", "L415": r"AISC 313-21", "L416": r"AISC 313-25", "L417": r"AISC 370-21", "L418": r"AISC 370-25", "L421": r"AISC N690(?:-24)?\b", "L422": r"AISC 207-25",
    "L423": r"AISC 420-25", "L426": r"AISC 358(?:-22)?\b",
    "L347": r"ASCE(?:/SEI)? ?7-22", "L348": r"ASCE(?:/SEI)? ?41-23", "L349": r"ASCE(?:/SEI)? ?41-17", "L353": r"FEMA[ -]?356\b", "L355": r"LATBSDC(?: 2020)?\b",
    "L068": r"EN[ -]?1992-1-1:2023", "L352": r"EN[ -]?1992-1-1:2004(?:\+AC2?(?::2010)?)?"}
# Official pages of sources without a DOI, as already linked in this repository.
LINKS = {
    "L341": "https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf", "L069": "https://www.services.bis.gov.in/tmp/SR456.pdf", "L077": "https://services.bis.gov.in/tmp/SR1786.pdf",
    **dict.fromkeys(("L078", "L350", "L351", "L358"), "https://standards.bis.gov.in/website/standard-details"),
    "L342": "https://www.concrete.org/topicsinconcrete/318buildingcodeportal.aspx", "L344": "https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf",
    "L345": "https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf", "L346": "https://www.aisc.org/globalassets/aisc/publications/standards/a360-22w.pdf",
    "L414": "https://www.aisc.org/2022code", "L426": "https://www.aisc.org/aisc/publications/current-standards/aisc-358/", "L421": "https://www.aisc.org/aisc/publications/current-standards/aisc-n690/",
    **dict.fromkeys(("L416", "L418"), "https://www.aisc.org/news/aisc-releases-updated-structural-stainless-steel-standards-ansiaisc-370-25-and-ansiaisc-313-25/"),
    **dict.fromkeys(("L424", "L425"), "https://www.aisc.org/aisc/publications/steel-construction-manual/"),
    "L357": "https://www.aisc.org/globalassets/aisc/publications/standards/a360-16-spec-and-commentary_march-2021.pdf", "L353": "https://www.nehrp.gov/pdf/fema356.pdf",
    "L354": "https://iisee.kenken.go.jp/worldlist/37_Nepal/Nepal%20NBC%20105%202020.pdf", "L355": "https://www.latallbuildings.org/documents", "L359": "https://www.dudbc.gov.np/pages/24231978/",
    "L360": "https://www.dudbc.gov.np/pages/24231978/", "L406": "https://www.nehrp.gov/pdf/nistgcr10-917-5.pdf", "L407": "https://peer.berkeley.edu/publications/2002-08",
    "L413": "https://www.taylordevices.com/damper-manual/", "L006": "https://peer.berkeley.edu/publications/2015-12", "L046": "https://peer.berkeley.edu/publications/2017-06",
    "L053": "https://peer.berkeley.edu/publications/2008-08", "L079": "https://eurocodeapplied.com/design/en1992/concrete-design-properties"}
CITING = ("components/*.py", "VIVA/*.md", "KNOWLEDGE_BASE/*.md", "docs/*.md", "engineering/rules/*.md", "LITERATURE/*.md")
# Generated lists and records of old runs repeat the evidence, so they are not read again.
SKIP = re.compile(r"/QuickResults/|CODE_REFERENCES|VERIFIED_SOURCE_VALUES|LITERATURE_CODE_MAP|REMAINING_VERIFICATION|SOURCE_REFERENCES|docs/review/|docs/superpowers/|DOI_READING|/Components/")
_NAME_END = re.compile(r"[)\]>`'\"}]*")
_AFTER = re.compile(r"(?:\]\([^)\s]*\))?[\s,;:()/*|]*(?:(?:and|with|also|printed|through|main code|[Cc]ommentary|text|the|NOTE|Note|under|its)\b[\s,;:()/*]*)*")


def _read(path):
    with open(ROOT / path, encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _short(text, limit=140):
    text = re.sub(r"\s+", " ", re.sub(r"^(?:[A-Z0-9]+_)+[A-Z0-9]+:\s*", "", text)).strip(" .;,|")
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:(") + " …"


def _nbc_name(clause):
    """``A.5.2``, ``A 5.2`` and ``Annex A.5.2`` are the same place, written ``Annex A §5.2``."""
    found = re.fullmatch(r"(?:Annex )?([A-C])(?:[. ]?§?(\d.*))?", clause)
    return f"Annex {found[1]}" + (f" §{found[2]}" if found[2] else "") if found else clause


def _tidy(source, place):
    """Same spelling for the same place: a dash for a range of clauses, one form for an annex."""
    out = dict(place)
    names = []
    for name in filter(None, re.sub(r"(?<=\d)/(?=\d+\.\d)", "; ", out["Clause"]).split("; ")):
        name = re.sub(r"^((?:Annex [A-C] §)?\d+(?:\.\d+)+)\s?(?:-|—|to)\s?(\d+(?:\.\d+)+)$|^(\d+)\s?(?:-|—|to)\s?(\d+)$", lambda m: f"{m[1] or m[3]}–{m[2] or m[4]}", name)
        name = _nbc_name(name) if source in ("L105", "L354") else re.sub(r"^Appendix ([A-Z]) §(?=\1\.)", "", name)
        names.append(name)
    out["Clause"] = "; ".join(dict.fromkeys(names))
    if source == "L105":
        for kind in ("Table", "Figure"):
            out[kind] = re.sub(r"^(\d+)[.](\d+)$", r"\1-\2", out[kind])
    for kind in ("Page", "PDF_page"):
        out[kind] = re.sub(r",(?=\S)", ", ", re.sub(r"(?<=\d)\s?(?:–|—|\bto\b)\s?(?=[\dA-Z])", "–", out[kind]))
        out[kind] = re.sub(r"\b(9\.1|16\.1)–(?=\d)", r"\1-", out[kind])        # AISC prints 9.1-126 as the name of one page
        # "61-64" is a range, but "5-44" or "9.1-35" is the name of one page.
        out[kind] = re.sub(r"(?<![\d.\-–])(\d{%s,5})-(\d{%s,5})(?![\d.\-–])" % ((1, 1) if source == "L105" else (2, 2)), r"\1–\2", out[kind])
    return out


def _single(place):
    """Without a page every clause, table, figure and equation is a place of its own. With a page they stay together, because the page belongs to the group."""
    items = [(kind, value) for kind in PLACE for value in place[kind].split("; ") if value]
    if place["Page"] or place["PDF_page"] or len(items) < 2:
        return [place]
    return [dict.fromkeys(place, "") | {kind: value} for kind, value in items]


def _nbc_register():
    """Numbered clauses, tables, figures and equations of NBC 105:2025 with title, printed page and page of the government PDF."""
    from components.nbc105.constants import PRINTED_PAGE_OFFSET
    twice = {25: "46 or 48", 26: "47 or 49"}        # the code prints these two page numbers twice
    pdf = lambda page: twice.get(page, str(page + PRINTED_PAGE_OFFSET + 2 * (page > 26)))
    out, pages = [], {}
    for row in _read("docs/nbc105/normative_register/NORMATIVE_REGISTER.csv"):
        kind, locator = row["kind"], row["locator"]
        if kind not in ("CLAUSE", "TABLE", "FIGURE", "EQUATION") or " near " in locator:
            continue
        clause = _nbc_name(row["subclause"] or row["clause"])
        place = dict.fromkeys(PLACE, "") | {"Clause": clause}
        title = row["topic"]
        if kind != "CLAUSE":
            number, title = re.fullmatch(r"(?:Table|Figure|Equation) (\d+\.\d+ \(\d+\)|[A-Z\d]+[-.]\d+)\s*(.*)", locator).groups()
            number = number.replace(" ", "")
            annex = clause.split(" §")[0] + " " if clause.startswith("Annex") and not number.startswith("C") else ""
            place[kind.capitalize()] = annex + number
            title = re.sub(r"\s*(?:\(title not)?\s*\[.*", "", title)
            title = row["topic"] if not title or re.search(r"[^\x00-\u024f\u0370-\u03ff\u2010-\u2027]", title) else title
        page = row["printed_page"]
        for name in filter(None, (place[k] and (k, place[k]) for k in PLACE if k != "Clause" or kind == "CLAUSE")):
            pages.setdefault(name, (page, title))
        title = title.capitalize() if title.isupper() else title
        out.append(("L105", place | {"Page": page, "PDF_page": pdf(int(page))}, title, locator if title in locator else f"{locator.split(' ')[0]} {locator.split(' ')[1]}", "NBC_REGISTER",
                    row["implementation_ref"].split("::")[0].split(";")[0]))
    return out, pages, pdf


def _page_name(page):
    """The part of a printed page name before its number, such as 9.1- in 9.1-126."""
    return re.match(r"(?:[\d.]+-|[A-Z]+-)?(?=\d)", page)[0]


def _pdf_offsets():
    """PDF page minus printed page for each document and page name in CODE_PAGES.csv. [REF docs/source/tools/build_source_locators.py.md]"""
    number = lambda text: int(re.match(r"\d+", text)[0])
    found = defaultdict(set)
    for row in _read(CODE_PAGES):
        name = _page_name(row["Page"])
        found[row["ID"], name].add(number(row["PDF_page"]) - number(row["Page"][len(name):]))
    if wrong := [key for key, offsets in found.items() if len(offsets) > 1]:
        raise SystemExit(f"{CODE_PAGES} gives different PDF pages for the same printed pages: {wrong}")
    return {key: offsets.pop() for key, offsets in found.items()}


def _with_pdf_page(source, place, offsets):
    """Add the PDF page to a printed page of a document in CODE_PAGES.csv. [REF docs/source/tools/build_source_locators.py.md]"""
    if place["PDF_page"] or not re.match(r"(?:[\d.]+-|[A-Z]+-)?\d", place["Page"]):
        return place
    name = _page_name(place["Page"])
    if (source, name) not in offsets:
        return place
    return place | {"PDF_page": re.sub(r"\d+", lambda m: str(int(m[0]) + offsets[source, name]), place["Page"].replace(name, "") if name else place["Page"])}


def _add(out, source, text, subject, evidence, used="", pages=("", "")):
    if re.search(r"Not read here|^Full reading pending$|^Whole paper$", text):
        return
    found = places(text)
    if not found and evidence not in ("VALUE_REGISTER", "DOCUMENT_CHECK"):
        return
    if not found:       # a section without a number is named by its heading
        found = [dict.fromkeys((*PLACE, "Page", "PDF_page"), "") | {"Clause": _short(re.sub(r"^.{0,40}?\b(?:19|20)\d\d\b\s*", "", text), 80)}]
    if len(found) == 1:
        found[0]["Page"], found[0]["PDF_page"] = found[0]["Page"] or pages[0], found[0]["PDF_page"] or pages[1]
    out += [(source, place, subject, text, evidence, used) for one in found for place in _single(_tidy(source, one))]


def _registers(index):
    """Places of the registers that hold one locator per value, paper or check."""
    by_doi = {row["DOI"].lower(): row["ID"] for row in index if row["DOI"]}
    named, out = defaultdict(dict), []
    for row in _read("LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv"):
        used = re.search(r"(?:components|tools)/[\w/]+\.py", row["Consumer"])
        entry = named[row["Source"], row["Locator"]]
        entry.setdefault("subject", {})[_short(row["Meaning"], 90)] = None
        entry["pages"] = (row["Cited_pages"], row["PDF_pages"])
        if used:
            entry.setdefault("used", {})[used[0]] = None
    for (source, text), entry in named.items():
        subject = list(entry["subject"])
        _add(out, source, text, "; ".join(subject[:3]) + (" …" if len(subject) > 3 else ""), "VALUE_REGISTER", "; ".join(list(entry.get("used", ()))[:3]), entry["pages"])
    same = {}
    for row in _read("LITERATURE/THESIS_READING_REGISTER.csv"):
        source = row["ID"] if row["ID"].startswith("L") else by_doi.get(row["DOI"].lower()) or ("L341" if "IS 16700" in row["Title"] else None)
        if source is None:
            raise SystemExit(f"{row['ID']} of THESIS_READING_REGISTER.csv has no row in the master index.")
        if source != row["ID"]:
            same[row["ID"]] = source
        if row["Page_table_equation"].strip():
            _add(out, source, row["Page_table_equation"], _short(re.split(r"(?<=[a-z\d)])\. ", row["Key_finding"])[0]), "READING_REGISTER")
    for name in ("LITERATURE/CHS457_EVIDENCE.csv", "LITERATURE/CHS457_DETAIL_EVIDENCE.csv"):
        for row in _read(name):
            _add(out, row["ID"], row["Locator"], row["Use"], "EVIDENCE_REGISTER", row["Chapter"])
    for row in _read("engineering/registry/CODE_VALUE_LOCATORS.csv"):
        source = next(key for key, name in CODES.items() if re.match(name, row["code"]))
        number = re.match(r"(?:Annex )?[A-C]?[. ]?\d*(?:\.\d+)*(?:\([^)]*\))*", row["clause"])[0].strip()
        place = {k: "" for k in PLACE} | {k: v for found in places(row["table_or_figure"])[:1] for k, v in found.items() if k in PLACE and v}
        out.append((source, _tidy(source, place | {"Clause": number, "Page": row["printed_page"], "PDF_page": row["pdf_page"]}), _short(row["quantity"]),
                    _short(" · ".join(filter(None, (row["clause"], row["table_or_figure"])))), "CODE_VALUE_REGISTER", ""))
    for row in _read(CODE_PAGES):
        _add(out, row["ID"], row["Place"], row["Use"], "DOCUMENT_CHECK", "", (row["Page"], row["PDF_page"]))
    for path in sorted((ROOT / "LITERATURE/PAPER_DIGESTS").glob("L*_digest.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if (item := re.match(r"- ([^:]+): (.+)", line)) and places(item[2]):
                _add(out, path.name[:4], item[2], _short(item[1]), "READING_DIGEST", path.relative_to(ROOT).as_posix())
    from components.validation.report_sources import CLAUSES, PAPERS, nbc
    for clause in CLAUSES:
        for text in filter(None, (nbc(clause.clause), clause.item)):
            _add(out, "L105", text.removeprefix("NBC 105:2025 "), clause.use, "REPORT_SOURCES", "components/validation/report_sources.py")
    for paper in PAPERS:
        _add(out, paper.key, paper.where, paper.use, "REPORT_SOURCES", "components/validation/report_sources.py")
    return out, same


def _other_ids():
    """The older IDs R01 to R13 of docs/00_RESEARCH_REFERENCES.md with their row of the master index."""
    rows = _read("docs/validation/LITERATURE_CODE_MAP.csv")
    return {row["reference_id"]: row["also_listed_as"][:4] for row in rows if row["series"] == "REGISTER" and row["also_listed_as"]} | {"R10": "L105"}


def _tail(text, at):
    """End of the clauses, tables and pages that directly follow a source name."""
    end = _NAME_END.match(text, at).end()
    while m := _TOKEN.match(text, _AFTER.match(text, end).end()):
        start = m.start()
        end = start + _tokens(text[start:start + 300])[0][3]
    return end if end > _NAME_END.match(text, at).end() else at


def _citations(index, same):
    """Places that follow the name, the ID or the DOI of a source in the program, the guides and the viva notes."""
    names = [(source, re.compile(name)) for source, name in CODES.items()]        # starts with fixed letters, so the search is fast
    aliases = _other_ids() | same
    known = sorted(((row["DOI"].lower(), row["ID"]) for row in index if row["DOI"]), key=lambda d: -len(d[0]))
    prefix = defaultdict(list)
    for doi, source in known:
        prefix[doi.split("/")[0]].append((doi, source))
    ids = {row["ID"] for row in index}
    listed = subprocess.run(["git", "ls-files", "-z", "--", *CITING], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    found = defaultdict(dict)
    for path in sorted(p for p in listed if p and not SKIP.search(p) and (ROOT / p).is_file()):
        text = (ROOT / path).read_text(encoding="utf-8", errors="replace")
        hits = [(source, m.end()) for source, name in names for m in name.finditer(text) if not re.match(r"[A-Za-z0-9]", text[m.start() - 1:m.start()])]
        hits += [(aliases.get(m[1], m[1]), m.end()) for m in re.finditer(r"(?<=\[REF )([LRE]\d{2,3})\b", text)]
        for m in re.finditer(r"10\.\d{4,9}/[^\s\"<>|`\]]+", text):
            written = urllib.parse.unquote(m[0]).lower()
            for doi, source in prefix.get(written.split("/")[0], ()):
                if written.startswith(doi):
                    size = next(n for n in range(len(doi), len(m[0]) + 1) if len(urllib.parse.unquote(m[0][:n])) >= len(doi))
                    hits.append((source, m.start() + size))
                    break
        for source, at in hits:
            end = _tail(text, at)
            if end > at and source in ids:
                start = _AFTER.match(text, _NAME_END.match(text, at).end()).end()
                found[source, re.sub(r"\s+", " ", re.sub(r"\]\([^)\s]*\)?", "", text[start:end])).strip()][path] = None
        # "[REF NBC105-2025 §4.1.1, printed p. 22] Eq. 4.1(1)" names the equation that the function calculates.
        for m in re.finditer(r"\[" r"REF NBC105-2025 (§[\d.]+), printed (p\. \d+)\] (Eq\. [\d.]+\(\d+\))", text):
            found["L105", f"{m[1]}, {m[3]}, {m[2]}"][path] = None
    out = []
    order = lambda p: (not p.startswith("components/"), not p.startswith("VIVA/"), not p.startswith("KNOWLEDGE_BASE/"), p)
    for (source, text), paths in found.items():
        _add(out, source, text, "", "CITED_IN_REPOSITORY", "; ".join(sorted(paths, key=order)[:3]))
    return out


# ---------------------------------------------------------------- one row for each place
def source_type(row):
    """Building code, journal paper, report, thesis, dataset, book or web page. [REF docs/source/tools/build_source_locators.py.md]"""
    title, where, everything = row["Title"], row["Journal_or_report"], f"{row['Title']} {row['Journal_or_report']}".lower()
    if re.match(r"(?:NBC|IS|EN|(?:ANSI/)?AISC|ASCE/SEI|ACI(?: CODE)?|FEMA)[ -]?N?\d|RCSC Specification", title) or "LATBSDC" in where:
        return "Building code"
    if re.match(r"fib Model Code", title):
        return "Model code"
    for name, words in (("Dataset", r"dataset"), ("Thesis", r"thesis|dissertation"), ("Conference paper", r"conference|wcee|poster|smirt|anwenderforum|proceedings|computing in civil"),
                        ("Book", r"textbook|manual companion|iuss press|numerical techniques for"), ("Report", r"\bpeer report|nist|nceer|technical report|damper manual|iabse reports|technical document|report to the"),
                        ("Web page or slides", r"documentation|github|slides|design aid|website|presentation")):
        if re.search(words, everything):
            return name
    return "Preprint" if "posted-content" in everything else "Journal paper"


def _year(row):
    for text in (row["Publication_date_or_status"], row["Title"]):
        if found := re.search(r"\b(?:19|20)\d\d\b", text):
            return found[0]
    return ""


def collect():
    """Read all registers and citations. Returns the rows of SOURCE_LOCATORS.csv and SOURCE_REFERENCES.csv. [REF docs/source/tools/build_source_locators.py.md]"""
    from tools.build_remaining_literature_list import recorded_reading_evidence
    index = _read("LITERATURE/MASTER_LITERATURE_INDEX.csv")
    by_id = {row["ID"]: row for row in index}
    nbc_rows, nbc_pages, nbc_pdf = _nbc_register()
    registers, same = _registers(index)
    offsets, merged = _pdf_offsets(), {}
    for source, place, subject, text, evidence, used in (*nbc_rows, *registers, *_citations(index, same)):
        source = SAME_SOURCE.get(source, source)
        if source not in by_id:
            raise SystemExit(f"{source} is not in the master index: {text}")
        if source in METADATA_ONLY:
            continue
        basis = "RECORDED" if place["Page"] or place["PDF_page"] else "MISSING"
        if source == "L105" and basis == "MISSING":
            for kind in ("Table", "Figure", "Equation", "Clause"):
                hit = nbc_pages.get((kind, place[kind])) or (kind != "Equation" and nbc_pages.get((kind, re.sub(r"\([^)]*\).*$|–.*$|; .*$", "", place[kind]))))
                if hit:
                    place, basis = place | {"Page": hit[0]}, "NBC_REGISTER"
                    break
        if source == "L105":
            if not subject and (hit := next((h for k in ("Table", "Figure", "Equation", "Clause") if (h := nbc_pages.get((k, place[k])))), None)):
                subject = hit[1].capitalize() if hit[1].isupper() else hit[1]
            if place["Page"].isdigit() and not place["PDF_page"]:
                place = place | {"PDF_page": nbc_pdf(int(place["Page"]))}
        place = _with_pdf_page(source, place, offsets)
        key = (source, *(place[k] for k in (*PLACE, "Page", "PDF_page")))
        row = merged.setdefault(key, {"basis": basis, "Subject": {}, "Recorded_as": {}, "Evidence": {}, "Used_in": {}})
        row["basis"] = "RECORDED" if "RECORDED" in (basis, row["basis"]) else basis
        for name, value in (("Subject", subject), ("Recorded_as", text), ("Evidence", evidence)):
            if value:
                row[name][value] = None
        row["Used_in"].update(dict.fromkeys(filter(None, used.split("; "))))
    # A table, a figure and an equation stand on one page. Take it from another citation when it names one page and all of them agree.
    seen = defaultdict(set)
    for key in merged:
        for kind, value in zip(PLACE[1:], key[2:5]):
            if value and ";" not in value and (key[5] or key[6]) and not re.search(r"[–,;]|and", key[5] + key[6]):
                seen[key[0], kind, value].add(key[5:7])
    for key in [k for k in merged if any(k[2:5]) and not (k[5] or k[6])]:
        known = seen.get((key[0], *next((kind, value) for kind, value in zip(PLACE[1:], key[2:5]) if value)), ())
        if known and max(len({page for page, _ in known if page}), len({pdf for _, pdf in known if pdf})) == 1 and (all(page for page, _ in known) or all(pdf for _, pdf in known)):
            target = (*key[:5], max(page for page, _ in known), max(pdf for _, pdf in known))
            if target not in merged:        # otherwise the next step joins the two and keeps the evidence of both
                merged[target] = merged.pop(key) | {"basis": "SAME_PLACE"}
    # A citation without a page joins the same place that has one.
    paged = defaultdict(list)
    for key in merged:
        if key[5] or key[6]:
            paged[key[:5]].append(key)
    for key in [k for k in merged if not (k[5] or k[6]) and any(k[1:5]) and paged.get(k[:5])]:
        row = merged.pop(key)
        for name in ("Subject", "Recorded_as", "Evidence", "Used_in"):
            merged[paged[key[:5]][0]][name].update(row[name])
    # The same place and printed page with and without the PDF page is one place.
    for key in [k for k in merged if k[5] and not k[6]]:
        twin = next((k for k in paged.get(key[:5], ()) if k in merged and k[5] == key[5] and k[6]), None)
        if twin:
            row = merged.pop(key)
            for name in ("Subject", "Recorded_as", "Evidence", "Used_in"):
                merged[twin][name].update(row[name])
            merged[twin]["basis"] = "RECORDED" if "RECORDED" in (row["basis"], merged[twin]["basis"]) else row["basis"]
    link = {row["ID"]: f"https://doi.org/{urllib.parse.quote(row['DOI'], safe='/:;()<>.-_')}" if row["DOI"] else LINKS.get(row["ID"], "") for row in index}
    from components.nbc105.constants import NBC105_2025_SOURCE
    link["L105"] = NBC105_2025_SOURCE
    for name in ("LITERATURE/CHS457_EVIDENCE.csv", "LITERATURE/CHS457_DETAIL_EVIDENCE.csv"):
        for row in _read(name):
            link[row["ID"]] = link[row["ID"]] or row["URL"].split("#")[0]
    for row in _read("LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv"):
        if row["Source_URL"].startswith("http"):
            link[row["Source"]] = link[row["Source"]] or row["Source_URL"]
    types = {row["ID"]: source_type(row) for row in index}
    locators = []
    for key in sorted(merged, key=_order):
        row, source, at = merged[key], by_id[key[0]], dict(zip((*PLACE, "Page", "PDF_page"), key[1:]))
        first = re.match(r"\d+", at["PDF_page"])
        deep = link[key[0]] + f"#page={first[0]}" if first and link[key[0]].endswith(".pdf") and types[key[0]] == "Building code" else link[key[0]]
        subject = list(row["Subject"])
        locators.append(dict(zip(LOCATOR_FIELDS, (key[0], types[key[0]], source["Authors"], _year(source), source["Title"], source["DOI"], *key[1:], row["basis"],
                                                  "; ".join(subject[:3]) + (" …" if len(subject) > 3 else ""), " / ".join(list(row["Recorded_as"])[:3]),
                                                  "; ".join(sorted(row["Evidence"])), "; ".join(list(row["Used_in"])[:3]), deep))))
    listed = defaultdict(list)
    for alias, source in (_other_ids() | same | SAME_SOURCE).items():
        listed[source].append(alias)
    of = defaultdict(list)
    for row in locators:
        of[row["ID"]].append(row)
    status = {"RECORDED_FULL_TEXT": "Read in full, as recorded", "RECORDED_LEGACY_MARKER": "Read, older marker without scope", "PENDING_SCOPE": "Selected parts read",
              "PENDING_NO_FULL_READ": "Not read in full"}
    references = []
    for row in index:
        if row["ID"] in SAME_SOURCE:
            continue
        rows = of[row["ID"]]
        missing = sum(r["Page_basis"] == "MISSING" for r in rows)
        code = types[row["ID"]] in ("Building code", "Model code")
        open_items = [text for text, true in (
            ("Publisher reserves text and data mining, only bibliographic data listed", row["ID"] in METADATA_ONLY),
            ("No clause, table, figure or page recorded yet", not rows and row["ID"] not in METADATA_ONLY),
            (f"{missing} of {len(rows)} places without a page", missing), ("No DOI recorded", not row["DOI"] and not code), ("Year not recorded", not _year(row)),
            ("No link recorded", not link[row["ID"]])) if true]
        unique = lambda name: "; ".join(sorted({v for r in rows for v in r[name].split("; ") if v}, key=_natural))
        references.append(dict(zip(REFERENCE_FIELDS, (
            row["ID"], types[row["ID"]], row["Authors"], _year(row), row["Title"], row["Journal_or_report"], row["DOI"], link[row["ID"]], *(unique(k) for k in (*PLACE, "Page", "PDF_page")),
            len(rows), status[recorded_reading_evidence(row)], "; ".join(open_items), "; ".join(sorted(set(listed[row["ID"]])))))))
    return locators, references


def _natural(text):
    return [(0, int(part), "") if part.isdigit() else (1, 0, part) for part in re.findall(r"\d+|\D+", text)]


def _order(key):
    source, clause, table, figure, equation, page, pdf = key
    annex = clause.startswith(("Annex", "Appendix"))
    return (source, annex, _natural(clause) if clause else [(2, 0, "")], _natural(table), _natural(figure), _natural(equation), _natural(page), _natural(pdf))


# ---------------------------------------------------------------- files
def _csv(rows, fields):
    out = io.StringIO()
    writer = csv.DictWriter(out, fields, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def _cell(text):
    return str(text).replace("|", "/").replace("\n", " ").replace("<", "&lt;").strip() or "–"


def _doi(row):
    return f"[{_cell(row['DOI'])}](<{row['Link']}>)" if row["DOI"] else f"No DOI · [link](<{row['Link']}>)" if row["Link"] else "No DOI"


CODE_TYPES = ("Building code", "Model code")
SHOWN = ("Clause", "Table", "Figure", "Equation", "Page", "PDF page")


def readable(locators, references):
    """The register as one page to read: the building codes with every place, then the papers. [REF docs/source/tools/build_source_locators.py.md]"""
    of = defaultdict(list)
    for row in locators:
        of[row["ID"]].append(row)
    codes, papers = [r for r in references if r["Type"] in CODE_TYPES], [r for r in references if r["Type"] not in CODE_TYPES]
    open_pages = sum(r["Page_basis"] == "MISSING" for r in locators)
    out = ["# Papers and building codes with clause, table, figure and page", "",
           "Generated by `tools/build_source_locators.py`. Do not edit this file by hand. The same data is in [SOURCE_REFERENCES.csv](SOURCE_REFERENCES.csv), one row for each source, "
           "in [SOURCE_LOCATORS.csv](SOURCE_LOCATORS.csv), one row for each place, and in the [Excel copy](../REPORTS/STUDIES/SOURCES/Papers_And_Codes.xlsx).", "",
           f"**{len(codes)} building and model codes, {len(papers)} papers and reports, {len(locators):,} places.** {len(locators) - open_pages:,} places have a page number. "
           f"{open_pages:,} have none in the repository, and {sum(not r['Places'] for r in references)} sources have no place at all yet. They stay empty until somebody looks in the original.", "",
           "- **Page** is the page number printed in the document. **PDF page** is the page of the file that was read.",
           "- A dash means that nothing is recorded. It does not mean that the source has no clause, table or page there.",
           "- An entry shows where something stands. It does not show that the source was read in full or that the building complies.", "",
           "[Building codes](#building-codes) · [Places in the building codes](#places-in-the-building-codes) · [Papers and reports](#papers-and-reports)", "",
           "## Building codes", "", "| ID | Title | Issued by | Year | DOI or link | Places | Reading | Still open |", "|---|---|---|---|---|---:|---|---|"]
    out += [f"| {r['ID']} | {_cell(r['Title'])} | {_cell(r['Authors'])} | {_cell(r['Year'])} | {_doi(r)} | {r['Places']} | {_cell(r['Reading'])} | {_cell(r['Open_items'])} |" for r in codes]
    out += ["", "## Places in the building codes", ""]
    for code in filter(lambda r: r["Places"], codes):
        out += [f"<details><summary><b>{code['ID']}</b> {_cell(code['Title'])}, {code['Places']} places</summary>", "",
                f"| {' | '.join(SHOWN)} | Subject or use |", "|" + "---|" * (len(SHOWN) + 1)]
        for r in of[code["ID"]]:
            pdf = f"[{_cell(r['PDF_page'])}](<{r['Link']}>)" if r["PDF_page"] and "#page=" in r["Link"] else _cell(r["PDF_page"])
            out.append(f"| {' | '.join(_cell(r[k]) for k in SHOWN[:5])} | {pdf} | {_cell(r['Subject'] or r['Used_in'])} |")
        out += ["", "</details>", ""]
    out += ["## Papers and reports", "", "| ID | Authors, year, title and publication | DOI | Sections | Tables | Figures | Equations | Pages |", "|---|---|---|---|---|---|---|---|"]
    for r in papers:
        pages = r["Pages"] or (f"PDF {r['PDF_pages']}" if r["PDF_pages"] else "")
        cells = [_cell(v.replace("; ", ", ")) for v in (r["Clauses"], r["Tables"], r["Figures"], r["Equations"], pages)]
        out.append(f"| {r['ID']} | {_cell(r['Authors'])} ({r['Year'] or 'year not recorded'}). {_cell(r['Title'])}. {_cell(r['Publication'])} | {_doi(r)} | {' | '.join(cells)} |")
    return "\n".join(out) + "\n"


def write_workbook(path, locators, references):
    """Excel copy with one sheet for codes, papers, their places and the open items. [REF docs/source/tools/build_source_locators.py.md]"""
    import datetime

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.properties import PageSetupProperties
    book = Workbook()
    book.properties.creator = "tools/build_source_locators.py"
    book.properties.created = book.properties.modified = datetime.datetime(2026, 12, 29)
    width = {"ID": 7, "Type": 14, "Authors": 34, "Year": 7, "Title": 56, "Publication": 40, "DOI": 30, "Link": 34, "Clause": 22, "Table": 14, "Figure": 14, "Equation": 14, "Page": 14, "PDF page": 10,
             "Page from": 14, "Subject or use": 50, "Recorded as": 44, "Evidence": 24, "Used in": 44, "Sections": 30, "Clauses": 40, "Tables": 24, "Figures": 24, "Equations": 24, "Pages": 30,
             "PDF pages": 24, "Places": 8, "Reading": 24, "Still open": 44, "Also listed as": 14}

    def sheet(name, heads, rows):
        page = book.create_sheet(name)
        page.append([h for h, _ in heads])
        for row in rows:
            page.append([re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", v) if isinstance(v := row[key], str) else v for _, key in heads])
        for cell in page[1]:
            cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
        for column, (head, key) in enumerate(heads, 1):
            page.column_dimensions[get_column_letter(column)].width = width[head]
            for (cell,) in page.iter_rows(min_row=2, min_col=column, max_col=column):
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if isinstance(cell.value, str):
                    cell.data_type = "s"        # a text that starts with "=" is not a formula
                if key == "Link" and cell.value:
                    cell.hyperlink, cell.font = cell.value, Font(color="0563C1", underline="single")
        for number, row in enumerate(rows, 2):
            if max(len(str(row[key])) / width[head] for head, key in heads) > 8:
                page.row_dimensions[number].height = 120        # NBC 105 lists hundreds of clauses in one cell
        page.freeze_panes, page.auto_filter.ref = "B2", page.dimensions
        page.page_setup.orientation, page.page_setup.fitToHeight, page.sheet_properties.pageSetUpPr.fitToPage = "landscape", 0, True
        page.print_title_rows = "1:1"

    is_code = {r["ID"]: r["Type"] in CODE_TYPES for r in references}
    source = [("ID", "ID"), ("Type", "Type"), ("Authors", "Authors"), ("Year", "Year"), ("Title", "Title"), ("Publication", "Publication"), ("DOI", "DOI"), ("Link", "Link")]
    summary = [("Clauses", "Clauses"), ("Tables", "Tables"), ("Figures", "Figures"), ("Equations", "Equations"), ("Pages", "Pages"), ("PDF pages", "PDF_pages"), ("Places", "Places"),
               ("Reading", "Reading"), ("Still open", "Open_items"), ("Also listed as", "Also_listed_as")]
    place = [("ID", "ID"), ("Authors", "Authors"), ("Year", "Year"), ("Title", "Title"), ("DOI", "DOI"), ("Clause", "Clause"), ("Table", "Table"), ("Figure", "Figure"), ("Equation", "Equation"),
             ("Page", "Page"), ("PDF page", "PDF_page"), ("Page from", "Page_basis"), ("Subject or use", "Subject"), ("Recorded as", "Recorded_as"), ("Evidence", "Evidence"), ("Used in", "Used_in"),
             ("Link", "Link")]
    first = book.active
    first.title = "Read me"
    for line in (("Papers and building codes with clause, table, figure and page",), (), ("Codes", "One row for each building or model code"), ("Papers", "One row for each paper, report, thesis or dataset"),
                 ("Places in codes", "One row for each clause, table, figure or equation with its page"), ("Places in papers", "The same for the papers"), ("Open items", "Sources where something is still missing"), (),
                 ("Page", "Page number printed in the document"), ("PDF page", "Page of the file that was read"),
                 ("Page from", "RECORDED: stands in the evidence. SAME_PLACE: from another citation of the same table, figure or equation. NBC_REGISTER: page where the clause starts. MISSING: not recorded"),
                 ("Empty cell", "Nothing is recorded. It does not mean that the source has none"), (),
                 ("Source", "LITERATURE/SOURCE_REFERENCES.csv and LITERATURE/SOURCE_LOCATORS.csv, written by tools/build_source_locators.py")):
        first.append(line)
    first["A1"].font = Font(bold=True, size=14)
    first.page_setup.orientation, first.page_setup.fitToHeight, first.sheet_properties.pageSetUpPr = "landscape", 0, PageSetupProperties(fitToPage=True)
    first.column_dimensions["A"].width, first.column_dimensions["B"].width = 20, 110
    for (name, text) in first.iter_rows(min_row=3, max_col=2):
        name.font, text.alignment = Font(bold=True), Alignment(wrap_text=True, vertical="top")
    sheet("Codes", source + summary, [r for r in references if is_code[r["ID"]]])
    sheet("Papers", source + [("Sections" if h == "Clauses" else h, k) for h, k in summary], [r for r in references if not is_code[r["ID"]]])
    sheet("Places in codes", place, [r for r in locators if is_code[r["ID"]]])
    sheet("Places in papers", place, [r for r in locators if not is_code[r["ID"]]])
    sheet("Open items", [("ID", "ID"), ("Type", "Type"), ("Title", "Title"), ("Places", "Places"), ("Reading", "Reading"), ("Still open", "Open_items")], [r for r in references if r["Open_items"]])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def main(argv=None):
    """Write or check the register. [REF docs/source/tools/build_source_locators.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only compare with the committed files")
    parser.add_argument("--xlsx", metavar="FILE", help="also write the Excel copy")
    args = parser.parse_args(argv)
    locators, references = collect()
    files = {LOCATORS: _csv(locators, LOCATOR_FIELDS), REFERENCES: _csv(references, REFERENCE_FIELDS), READABLE: readable(locators, references)}
    if args.check:
        old = [name for name, text in files.items() if not (ROOT / name).is_file() or (ROOT / name).read_text(encoding="utf-8") != text]
        print("Out of date: " + ", ".join(old) if old else "Register is up to date.")
        return int(bool(old))
    for name, text in files.items():
        (ROOT / name).write_text(text, encoding="utf-8", newline="\n")
    if args.xlsx:
        write_workbook(args.xlsx, locators, references)
    missing = sum(r["Page_basis"] == "MISSING" for r in locators)
    print(f"{len(references)} sources, {len(locators)} places, {missing} without a page, {sum(not r['Places'] for r in references)} sources without a place.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
