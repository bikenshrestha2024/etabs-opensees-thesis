"""Map every thesis literature reference to the code and tests that cite it.

[REF docs/00_RESEARCH_REFERENCES.md R01-R13 and evidence-tier policy]
[REF LITERATURE/README.md rules 1-7]

Reads only metadata and source text: ``docs/00_RESEARCH_REFERENCES.md``,
``LITERATURE/MASTER_LITERATURE_INDEX.csv`` and ``*.py`` files under
``components/``, ``src/`` and ``tests/``.  It never opens a PDF, never uses the
network. Citation map regeneration stays inside ``--root``.
The optional ``--project`` mode publishes the joined inventory to a private
export instead of regenerating the repository maps.

Citation matching (provenance only, never validation):
  * register IDs ``R01``-``R13`` and master IDs ``L###`` inside a ``[REF ...]``
    tag, a comment or a docstring (plain string literals such as test data are
    ignored so that ``assertIn("R01", ...)`` is not counted as a citation);
  * the reference DOI anywhere in the file text (case-insensitive);
  * the register Source URL when it has a path (``URL``), and the register
    author-year (``AUTHOR-YEAR``: first two surnames joined by comma/and/&, or
    ``Surname et al.`` followed by the year) anywhere in the file text, string
    literals included, because these are specific enough not to be test data.

Cross-links: a register row and a master row are the same source when they share
a DOI, or when the master title is contained in the register title, the years
agree and the master first-author surname appears in the register author part
(``TITLE_YEAR_AUTHOR``).  Citations propagate across a link.  No match is shown
as ``UNKNOWN``.

Files scanned are the git-tracked ones (``git ls-files``) so untracked scratch
files cannot make ``--check`` stale; without a git work tree at ``--root`` the
filesystem is walked instead.  ``--check`` compares with normalised newlines.

Status values:
  CITED_IN_CODE        at least one components/ or src/ file cites the reference
  CITED_IN_TESTS_ONLY  only tests/ files cite it
  UNIMPLEMENTED        no components/, src/ or tests/ file cites it
A citation records where a source is *used as provenance*; it does not mean the
source's formulation was reproduced or the building model was verified.

Output is sorted and has no timestamps, so repeated runs are byte-identical.

    python tools/audit_literature_code_map.py            # write docs/validation/LITERATURE_CODE_MAP.{md,csv}
    python tools/audit_literature_code_map.py --check    # exit 1 if committed files are stale

Windows / Spyder / Python 3.12; standard library only.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tokenize
from collections import deque
from pathlib import Path

if __package__:
    from .build_remaining_literature_list import (
        RECORDED_READING_EVIDENCE, recorded_reading_evidence, resolved_catalogue_aliases,
    )
else:
    from build_remaining_literature_list import (
        RECORDED_READING_EVIDENCE, recorded_reading_evidence, resolved_catalogue_aliases,
    )

ROOT = Path(__file__).resolve().parents[1]
REGISTER = "docs/00_RESEARCH_REFERENCES.md"
MASTER = "LITERATURE/MASTER_LITERATURE_INDEX.csv"
SCAN_DIRS = ("components", "src", "tests")
CODE_DIRS = ("components", "src")
DEFAULT_OUT = "docs/validation"
MD_NAME = "LITERATURE_CODE_MAP.md"
CSV_NAME = "LITERATURE_CODE_MAP.csv"
# The tool's own test names every R-ID on purpose; it is not a citation.
SELF_EXCLUDE = frozenset({"tests/test_literature_code_map.py"})
MAX_BYTES = 2_000_000
READING_EVIDENCE_LABELS = {
    "RECORDED_FULL_TEXT": "Explicit full-text notes",
    "RECORDED_LEGACY_MARKER": "Inherited reading markers",
    "PENDING_SCOPE": "Scope-limited reading",
    "PENDING_NO_FULL_READ": "No full-text reading recorded",
}

ID_RE = re.compile(r"\b(?:R(?:0[1-9]|1[0-3])|L\d{3})\b")
TAG_RE = re.compile(r"\[REF [^\]]+\]")
REGISTER_ROW = re.compile(r"^\|\s*(R(?:0[1-9]|1[0-3]))\s*\|(.*)\|\s*$")
DOI_IN_URL = re.compile(r"https?://(?:dx\.)?doi\.org/([^\s)]+)", re.I)
URL_IN_CELL = re.compile(r"\((https?://[^\s)]+)\)")
AUTHOR_YEAR_HEAD = re.compile(r"^(?P<names>.+?)\s*\((?P<year>(?:19|20)\d{2})\)")
CSV_FIELDS = (
    "reference_id", "series", "doi", "also_listed_as", "link_basis", "status",
    "citing_code_files", "citing_test_files", "match_kinds", "title",
)


def canonical_doi(raw):
    """Return a lower-case DOI without resolver prefix or trailing punctuation.

    [REF LITERATURE/README.md rule 1 (DOI is the canonical identity)]
    """
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", raw.strip(), flags=re.I)
    value = value.rstrip(".,;:]}")
    while value.endswith(")") and value.count(")") > value.count("("):
        value = value[:-1]
    return value.lower()


def load_register(root):
    """Parse R01-R13 rows from the research register table (no network)."""
    text = (root / REGISTER).read_text(encoding="utf-8-sig")
    entries = {}
    for line in text.splitlines():
        match = REGISTER_ROW.match(line)
        if not match:
            continue
        cells = [c.strip() for c in match.group(2).split("|")]
        title = cells[0] if cells else ""
        doi_match = DOI_IN_URL.search(cells[1]) if len(cells) > 1 else None
        url_match = URL_IN_CELL.search(cells[1]) if len(cells) > 1 else None
        entries[match.group(1)] = {
            "id": match.group(1), "series": "REGISTER", "title": title,
            "doi": canonical_doi(doi_match.group(1)) if doi_match else "",
            "url": url_match.group(1) if url_match and not doi_match else "",
        }
    return entries


def load_master(root):
    """Read MASTER_LITERATURE_INDEX.csv rows that carry an ID or DOI."""
    entries = {}
    with (root / MASTER).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            ident = (row.get("ID") or "").strip()
            doi = canonical_doi(row.get("DOI") or "")
            if not ident and not doi:
                continue
            ident = ident or "DOI:" + doi
            entries[ident] = {
                "id": ident, "series": "MASTER", "doi": doi,
                "title": (row.get("Title") or "").strip(),
                "authors": (row.get("Authors") or "").strip(),
                "year": (re.search(r"(?:19|20)\d{2}", row.get("Publication_date_or_status") or "")
                         or [""])[0],
            }
    return entries


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def url_pattern(url):
    """Regex for a register Source URL that has a path (a bare host is too generic); else None."""
    bare = re.sub(r"^https?://(?:www\.)?", "", url.strip()).rstrip("/")
    if "/" not in bare:
        return None
    return re.compile(r"(?<![a-z0-9])" + re.escape(bare.lower()) + r"(?![a-z0-9])")


def register_author_year(entry):
    """``(names_text, year, regex)`` from a register title like 'A, B and C (2015), ...'; else None.

    Two or more surnames: first two joined by comma/and/&.  ``X et al.``: needs the year
    within 30 characters after.  A single author is too generic and is not matched.
    """
    head = AUTHOR_YEAR_HEAD.match(entry["title"])
    if not head:
        return None
    names, year = head.group("names"), head.group("year")
    if re.search(r"\bet al\b", names):
        first = re.split(r"\s+et al", names)[0].strip()
        return names, year, re.compile(r"\b" + re.escape(first) + r"\s+et\s+al\.?[^\n]{0,30}?" + year)
    surnames = [n for n in re.split(r",\s*|\s+and\s+|\s*&\s*", names) if n.strip()]
    if len(surnames) < 2:
        return None
    return names, year, re.compile(
        r"\b" + re.escape(surnames[0]) + r"(?:,|\s+and|\s+&)\s+" + re.escape(surnames[1]) + r"\b")


def title_year_author_link(reg, mas):
    """True when a master row is exactly the register source: title contained, same year, first author in names."""
    parsed = register_author_year(reg)
    first = re.sub(r"\s+et al\.?$", "", re.split(r"\s*;\s*", mas.get("authors", ""))[0]).split()
    if not parsed or not first or len(_norm(mas["title"])) < 20:
        return False
    names, year, _ = parsed
    return (year == mas.get("year") and _norm(mas["title"]) in _norm(reg["title"])
            and re.search(r"\b" + re.escape(first[-1]) + r"\b", names) is not None)


def _git_tracked(root):
    """Tracked ``*.py`` paths under SCAN_DIRS, or None when root is not a git work-tree top level."""
    try:
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=True).stdout.strip()
        if Path(top).resolve() != Path(root).resolve():
            return None
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--"] + list(SCAN_DIRS),
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [p for p in out.decode("utf-8", errors="replace").split("\0") if p.endswith(".py")]


def scan_files(root):
    """Sorted repo-relative ``*.py`` paths under components/, src/ and tests/.

    Uses ``git ls-files`` when ``root`` is a git work tree (untracked scratch files are
    ignored); otherwise walks the filesystem.
    """
    root = Path(root)
    candidates = _git_tracked(root)
    if candidates is None:
        candidates = []
        for name in SCAN_DIRS:
            base = root / name
            if base.is_dir():
                candidates.extend(p.relative_to(root).as_posix() for p in base.rglob("*.py"))
    found = []
    for rel in candidates:
        path = root / rel
        if "__pycache__" in path.parts or rel in SELF_EXCLUDE:
            continue
        if path.is_file() and path.stat().st_size <= MAX_BYTES:
            found.append(rel)
    return sorted(set(found))


_DOC_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
_STATEMENT_NODES = (ast.stmt, ast.excepthandler, ast.match_case)


def _owner_nodes(tree):
    """Yield docstring-capable nodes in the same breadth-first order as ``ast.walk``.

    Purpose:
        Module, class and function definitions can only be reached through statement
        containers (``body``, ``orelse``, ``handlers``, ``cases`` ...), never through
        expressions, so expression subtrees (the bulk of the AST) are not visited.
    Assumptions:
        Child order follows ``_fields`` exactly as ``ast.iter_child_nodes`` does, so
        the yielded order equals the order ``ast.walk`` would produce for these nodes.

    [REF docs/source/tools/audit_literature_code_map.py.md]
    """
    todo = deque([tree])
    while todo:
        node = todo.popleft()
        for name in node._fields:
            value = getattr(node, name, None)
            if isinstance(value, list):
                todo.extend(item for item in value if isinstance(item, _STATEMENT_NODES))
            elif isinstance(value, _STATEMENT_NODES):
                todo.append(value)
        if isinstance(node, _DOC_OWNERS):
            yield node


def _docstring_and_comment_text(text, comments_needed=True):
    """Return text of comments and docstrings only (plain literals excluded).

    Purpose:
        Feed ``file_ids`` with the only text where a bare ID counts as a citation.
    Args:
        text: Python source text.
        comments_needed: ``False`` lets a caller that only searches the result for
            IDs skip tokenising when no ID occurs anywhere in ``text``.
    Assumptions:
        A ``COMMENT`` token always begins with ``#`` in the source, so tokenising is
        skipped for text without one, and (``comments_needed=False``) for text with no
        ID match at all, because a comment is a verbatim source substring bounded by
        ``#`` and end of line so any ID inside it is also an ID match of ``text``;
        Python 3.12 ``ast`` and ``tokenize`` share one C tokenizer, so a tree that
        parses cannot fail to tokenise.
    Validation:
        ``tests/test_literature_code_map.py`` pins this against a retained
        ``ast.walk`` plus full-tokenise reference; see
        ``docs/source/tools/audit_literature_code_map.py.md``.
    """
    pieces = []
    try:
        tree = ast.parse(text)
        for node in _owner_nodes(tree):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                pieces.append(doc)
        if comments_needed and "#" in text:
            for token in tokenize.generate_tokens(io.StringIO(text).readline):
                if token.type == tokenize.COMMENT:
                    pieces.append(token.string)
    except (SyntaxError, tokenize.TokenError, ValueError):
        pieces = [ln for ln in text.splitlines() if ln.lstrip().startswith("#")]
    return "\n".join(pieces)


_ID_CACHE_LIMIT = 4096
_ID_CACHE = {}  # blake2b(content) -> ((ID, frozenset(kinds)), ...); content-keyed, never path-keyed


def _extract_ids(text):
    """Extract IDs from one file's text without caching; return {ID: set(kinds)}.

    [REF docs/source/tools/audit_literature_code_map.py.md]
    """
    found = {}
    for tag in TAG_RE.findall(text):
        for ident in ID_RE.findall(tag):
            found.setdefault(ident, set()).add("REF-tag")
    # Docstring values are decoded (escapes, implicit concatenation), so they are always
    # extracted; comments are verbatim, so tokenising is only needed if an ID occurs.
    has_id = ID_RE.search(text) is not None
    for ident in ID_RE.findall(_docstring_and_comment_text(text, comments_needed=has_id)):
        found.setdefault(ident, set()).add("ID")
    return found


def file_ids(text):
    """Return ({ID: kinds}) cited by tag, comment or docstring in one file.

    Purpose:
        Per-file citation extraction, memoised on a digest of the file *content* so a
        changed file is never served stale and differently-rooted calls cannot share
        state (the key contains no path, root or mtime).
    Returns:
        A fresh ``{ID: set(kinds)}`` dict on every call (callers may mutate it).
    Limitations:
        The memo is per process and bounded by ``_ID_CACHE_LIMIT`` entries; it is
        cleared when full rather than evicting selectively.
    """
    key = hashlib.blake2b(text.encode("utf-8", errors="surrogatepass"), digest_size=16).digest()
    cached = _ID_CACHE.get(key)
    if cached is None:
        cached = tuple((ident, frozenset(kinds)) for ident, kinds in _extract_ids(text).items())
        if len(_ID_CACHE) >= _ID_CACHE_LIMIT:
            _ID_CACHE.clear()
        _ID_CACHE[key] = cached
    return {ident: set(kinds) for ident, kinds in cached}


def _has_top_level_alternation(source):
    """Return True when regex ``source`` has a ``|`` outside any group or character class.

    [REF docs/source/tools/audit_literature_code_map.py.md]
    """
    depth, in_class, i = 0, False, 0
    while i < len(source):
        ch = source[i]
        if ch == "\\":
            i += 1
        elif in_class:
            in_class = ch != "]"
        elif ch == "[":
            in_class = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "|" and depth == 0:
            return True
        i += 1
    return False


def _required_literal(pattern):
    """Return the literal text every match of ``pattern`` must contain, or ``""`` if none is known.

    Purpose:
        Cheap ``needle in text`` prefilter ahead of the slower regex search.  Reads the
        leading run of literal characters of an ``re.escape``-built pattern after an
        optional ``(?<![a-z0-9])`` or ``\\b`` anchor; the run stops at the first regex
        metacharacter or class escape, and drops its last character when a quantifier
        follows (that character would be optional).

    [REF docs/source/tools/audit_literature_code_map.py.md]
    """
    source = pattern.pattern
    for anchor in ("(?<![a-z0-9])", "\\b"):
        if source.startswith(anchor):
            source = source[len(anchor):]
            break
    if _has_top_level_alternation(source):
        return ""  # "a|b": the leading literal is not required by every match
    literal, i = [], 0
    while i < len(source):
        ch = source[i]
        if ch == "\\" and i + 1 < len(source) and not source[i + 1].isalnum():
            literal.append(source[i + 1])
            i += 2
        elif ch in "()[]{}*+?|^$.\\":
            break
        else:
            literal.append(ch)
            i += 1
    if i < len(source) and source[i] in "*+?{" and literal:
        literal.pop()
    needle = "".join(literal)
    # IGNORECASE or inline flags would make a case-sensitive needle unsafe.
    return "" if pattern.flags & re.IGNORECASE or "(?i" in pattern.pattern else needle


def _title_year_candidates(register, master):
    """Yield possible title/year/author pairs in original traversal order.

    Args:
        register: Parsed research-register entries keyed by source ID.
        master: Parsed master-index entries keyed by source ID.
    Returns:
        Iterator of register and master entry pairs sharing a parsed year.
    References:
        [REF docs/source/tools/audit_literature_code_map.py.md]
    Limitations:
        Only a candidate filter for already parsed metadata. The original
        title, year and author predicate and DOI precedence remain decisive.
        This does not establish publication validity or full-text review.
    """
    by_year = {}
    for mas in master.values():
        by_year.setdefault(mas.get("year"), []).append(mas)
    for reg in register.values():
        parsed = register_author_year(reg)
        if parsed:
            for mas in by_year.get(parsed[1], ()):
                yield reg, mas


def build_map(root):
    """Return sorted row dicts mapping each reference to citing files."""
    root = Path(root).resolve()
    register = load_register(root)
    master = load_master(root)
    entries = list(register.values()) + list(master.values())
    doi_patterns = {}
    dois = {}
    for entry in entries:
        if entry["doi"]:
            dois.setdefault(entry["doi"], []).append(entry["id"])
            doi_patterns.setdefault(entry["doi"], re.compile(
                r"(?<![a-z0-9])" + re.escape(entry["doi"]) + r"(?![a-z0-9])"))
    # links: id -> {other id: basis}
    links = {e["id"]: {} for e in entries}
    for ids in dois.values():
        for a in ids:
            for b in ids:
                if a != b:
                    links[a][b] = "DOI"
    for reg, mas in _title_year_candidates(register, master):
        if mas["id"] not in links[reg["id"]] and title_year_author_link(reg, mas):
            links[reg["id"]][mas["id"]] = links[mas["id"]][reg["id"]] = "TITLE_YEAR_AUTHOR"
    text_patterns = []  # (kind, ref id, regex, fold, required literal) matched against whole lower/original text
    for reg in register.values():
        pattern = url_pattern(reg["url"]) if reg.get("url") else None
        if pattern:
            text_patterns.append(("URL", reg["id"], pattern, True, _required_literal(pattern)))
        parsed = register_author_year(reg)
        if parsed:
            text_patterns.append(("AUTHOR-YEAR", reg["id"], parsed[2], False,
                                  _required_literal(parsed[2])))
    hits = {}  # ref id -> {"code": set, "tests": set, "kinds": set}

    def record(ref, rel, kind):
        for target in (ref, *links.get(ref, {})):
            slot = hits.setdefault(target, {"code": set(), "tests": set(), "kinds": set()})
            slot["code" if rel.split("/", 1)[0] in CODE_DIRS else "tests"].add(rel)
            slot["kinds"].add(kind)

    for rel in scan_files(root):
        text = (root / rel).read_text(encoding="utf-8-sig", errors="replace")
        for ident, kinds in file_ids(text).items():
            for kind in kinds:
                record(ident, rel, kind)
        lowered = text.lower()
        for doi, pattern in doi_patterns.items():
            if doi in lowered and pattern.search(lowered):
                for ident in dois[doi]:
                    record(ident, rel, "DOI")
        for kind, ident, pattern, fold, needle in text_patterns:
            haystack = lowered if fold else text
            if needle in haystack and pattern.search(haystack):
                record(ident, rel, kind)
    rows = []
    for entry in entries:
        slot = hits.get(entry["id"], {"code": set(), "tests": set(), "kinds": set()})
        linked = links[entry["id"]]
        status = ("CITED_IN_CODE" if slot["code"] else
                  "CITED_IN_TESTS_ONLY" if slot["tests"] else "UNIMPLEMENTED")
        basis = ("DOI" if "DOI" in linked.values() else
                 "TITLE_YEAR_AUTHOR" if linked else "UNKNOWN")
        rows.append({
            "reference_id": entry["id"], "series": entry["series"],
            "doi": entry["doi"], "also_listed_as": ";".join(sorted(linked)),
            "link_basis": basis, "status": status,
            "citing_code_files": ";".join(sorted(slot["code"])),
            "citing_test_files": ";".join(sorted(slot["tests"])),
            "match_kinds": ";".join(sorted(slot["kinds"])),
            "title": entry["title"],
        })
    rows.sort(key=lambda r: (r["series"] != "REGISTER", r["reference_id"]))
    return rows


def normalise_newlines(data):
    """CRLF -> LF so a Windows (autocrlf) checkout compares equal to the generated bytes."""
    return data.replace(b"\r\n", b"\n")


def render_csv(rows):
    """Deterministic CSV text (LF line endings)."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _cell(value):
    return (value or "-").replace("|", "\\|").replace(";", "<br>") if value else "-"


def _doi_cell(value):
    """A DOI may contain ';' (SICI DOIs), so it is never split onto two lines."""
    return value.replace("|", "\\|") if value else "-"


def render_markdown(rows):
    """Deterministic Markdown map (no timestamps, no counts that depend on order)."""
    totals = {}
    for row in rows:
        key = (row["series"], row["status"])
        totals[key] = totals.get(key, 0) + 1
    lines = [
        "# Literature-to-code map (generated)",
        "",
        "Generated by `python tools/audit_literature_code_map.py`; do not edit by hand. "
        "Inputs: `docs/00_RESEARCH_REFERENCES.md`, `LITERATURE/MASTER_LITERATURE_INDEX.csv`, "
        "and `*.py` under `components/`, `src/`, `tests/`. No PDF is read.",
        "",
        "**A citation here is provenance only.** `CITED_IN_CODE` does not mean the "
        "source formulation was reproduced, and nothing in this file is `PROJECT_VERIFIED`. "
        "`UNIMPLEMENTED` means no tag, comment, docstring or DOI in those folders cites "
        "the reference; the source may still be a background reference. Citations "
        "that give none of an ID, a DOI, a Source URL with a path or the register author "
        "names are not detected by this map. Match kinds: `REF-tag` "
        "(ID inside a `[REF ...]` tag), `ID` (ID in a comment or docstring), `DOI`, `URL` "
        "(register Source URL), `AUTHOR-YEAR` (register author names). Rows listed in "
        "`Also listed as` are the same source (`DOI` or exact `TITLE_YEAR_AUTHOR` match; "
        "`UNKNOWN` means no exact match was found) and share citations.",
        "",
        "## Totals",
        "",
        "| Series | Status | Count |",
        "|---|---|---|",
    ]
    for (series, status), count in sorted(totals.items()):
        lines.append("| %s | %s | %d |" % (series, status, count))
    for series, heading in (("REGISTER", "Research register R01-R13"),
                            ("MASTER", "Master literature index (ID or DOI)")):
        lines += ["", "## " + heading, "",
                  "| ID | DOI | Status | components/ and src/ | tests/ | Match kinds | Also listed as | Link basis |",
                  "|---|---|---|---|---|---|---|---|"]
        for row in rows:
            if row["series"] == series:
                lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    row["reference_id"], _doi_cell(row["doi"]), row["status"],
                    _cell(row["citing_code_files"]), _cell(row["citing_test_files"]),
                    _cell(row["match_kinds"]), _cell(row["also_listed_as"]), row["link_basis"]))
    lines += ["", "Titles are in the CSV beside this file.", ""]
    return "\n".join(lines)


def write_outputs(root, out_dir):
    """Write MD and CSV to ``out_dir`` (must be inside ``root``); return paths."""
    root = Path(root).resolve()
    out_dir = Path(out_dir)
    if not out_dir.is_absolute():
        out_dir = root / out_dir
    out_dir = out_dir.resolve()
    if out_dir != root and root not in out_dir.parents:
        raise ValueError("output directory must stay inside the repository root")
    rows = build_map(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path, csv_path = out_dir / MD_NAME, out_dir / CSV_NAME
    md_path.write_bytes(render_markdown(rows).encode("utf-8"))
    csv_path.write_bytes(render_csv(rows).encode("utf-8"))
    return md_path, csv_path



def integration_coverage(root, citation_rows=None):
    """Join the canonical generated value register with the live citation map.

    [REF docs/source/tools/audit_literature_code_map.py.md]
    One row per MASTER source, not one per R alias; numerical keys are counted
    once. The Check field is retained exactly as generated, not upgraded to
    project qualification. Does not open papers, execute solvers or regenerate
    the numeric register; callers must independently verify register currency.
    """
    root = Path(root).resolve()
    citation_rows = build_map(root) if citation_rows is None else citation_rows
    master = {}
    for row in citation_rows:
        if row["series"] != "MASTER":
            continue
        source = row["reference_id"]
        if source in master:
            raise ValueError("Duplicate master source: " + source)
        master[source] = row
    statuses = ("MATCH", "MISMATCH", "DIFFERS_DOCUMENTED", "BY_CONSTRUCTION",
                "NOT_APPLIED_TO_MODEL", "RUNTIME_CONSUMED")
    counts = {source: dict.fromkeys(statuses, 0) for source in master}
    keys = set()
    path = root / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"Key", "Source", "Check"} <= set(reader.fieldnames or ()):
            raise ValueError("Verified value register is missing required columns")
        for row in reader:
            key, source, status = (row.get(k) for k in ("Key", "Source", "Check"))
            if not key or key in keys:
                raise ValueError("Missing or duplicate numerical key: " + str(key))
            if source not in master:
                raise ValueError("Unresolved numerical source: " + str(source))
            if status not in statuses:
                raise ValueError("Unknown numerical evidence status: " + str(status))
            keys.add(key)
            counts[source][status] += 1
    sources = []
    for source, citation in sorted(master.items()):
        n = sum(counts[source].values())
        sources.append(dict(source=source, title=citation["title"],
                            doi=citation["doi"], aliases=citation["also_listed_as"],
                            citation_status=citation["status"],
                            citing_code_files=citation["citing_code_files"],
                            citing_test_files=citation["citing_test_files"],
                            numerical_rows=n, numerical_status_counts=counts[source],
                            disposition=("NUMERICAL_EVIDENCE_REGISTERED" if n else
                                         "NO_NUMERICAL_ROWS_REVIEW_APPLICABILITY"),
                            project_acceptance="NOT_ASSESSED_BY_THIS_AUDIT"))
    return dict(scope="CATALOGUE_AND_REGISTER_COVERAGE_ONLY",
                value_register="LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv",
                source_count=len(sources), numerical_row_count=len(keys),
                numerical_status_counts={status: sum(d[status] for d in counts.values())
                                         for status in statuses},
                sources=sources,
                project_acceptance="NOT_ASSESSED_BY_THIS_AUDIT",
                limitations=["A citation is provenance, not implementation or validation.",
                             "Runtime consumption includes opt-in accessors.",
                             "No numerical rows may be appropriate for a qualitative source.",
                             "Value-register freshness requires the independent generator check."])



def uploaded_pdf_coverage(path, catalogue_ids, pending_ids):
    """Reconcile dated file records; reported SHA prefixes are not full fingerprints.

    Candidate IDs and conflicting mappings are retained without promotion. Reading
    status is inherited from the master source, not proof that a file was read.
    """
    required = {"file", "sha12", "matched_ID", "duplicate_of", "candidate_ID_UNVERIFIED"}
    rows, by_name, groups = [], {}, {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not required <= set(reader.fieldnames or ()):
            raise ValueError("Uploaded PDF inventory is missing required columns")
        for raw in reader:
            name, prefix = raw["file"].strip(), raw["sha12"].strip().lower()
            sid, duplicate = raw["matched_ID"].strip(), raw["duplicate_of"].strip()
            if not name or name in by_name or not re.fullmatch(r"[0-9a-f]{12}", prefix):
                raise ValueError("Invalid or duplicate uploaded PDF record: " + name)
            if sid and sid not in catalogue_ids:
                raise ValueError("Unknown matched source ID: " + sid)
            status = ("NOT_READ_IN_FULL" if sid in pending_ids else "RECORDED_READ_IN_FULL") if sid else None
            entry = {"file": name, "sha12": prefix, "matched_source_id": sid or None,
                     "candidate_source_id_unverified": raw["candidate_ID_UNVERIFIED"].strip() or None,
                     "duplicate_of": duplicate or None, "recorded_source_read_status": status}
            rows.append(entry)
            by_name[name] = entry
            groups.setdefault(prefix, []).append(entry)
    for entry in rows:
        duplicate = entry["duplicate_of"]
        if duplicate and (duplicate == entry["file"] or duplicate not in by_name
                          or by_name[duplicate]["sha12"] != entry["sha12"]):
            raise ValueError("Invalid recorded duplicate link: " + entry["file"])
    source_sets = {prefix: {r["matched_source_id"] for r in group if r["matched_source_id"]}
                   for prefix, group in groups.items()}
    mapped = {r["matched_source_id"] for r in rows if r["matched_source_id"]}
    return {"scope": "REPORTED_FILE_METADATA_ONLY_NOT_ORIGINAL_PDF_VERIFICATION",
            "file_row_count": len(rows), "reported_hash_prefix_group_count": len(groups),
            "unmapped_file_rows": sum(r["matched_source_id"] is None for r in rows),
            "wholly_unmapped_prefix_groups": sum(not ids for ids in source_sets.values()),
            "mapped_source_count": len(mapped),
            "reported_hash_prefix_conflicts": [
                {"sha12": prefix, "source_ids": sorted(ids)}
                for prefix, ids in sorted(source_sets.items()) if len(ids) > 1],
            "rows": rows}


def inventory_coverage(root):
    """Reconcile recorded reading, bibliography, citations and numeric coverage.

    [REF L037 Box 2; L028 pp. 61-65]
    Reuse the existing reading classifier. No original PDFs, access rights or
    model qualification are established by this metadata-only audit.
    """
    root = Path(root).resolve()
    report = integration_coverage(root)
    index = root / MASTER
    pending = root / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv"
    required = {"ID", "Title", "Authors", "DOI", "Category", "PDF_access_and_license",
                "PDF_inventory", "Thesis_relevance", "Journal_or_report",
                "Publication_date_or_status"}
    catalogue = {}
    with index.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not required <= set(reader.fieldnames or ()):
            raise ValueError("Master literature index is missing inventory metadata")
        for row in reader:
            sid = row["ID"].strip()
            if not sid or sid in catalogue:
                raise ValueError("Missing or duplicate inventory ID: " + sid)
            catalogue[sid] = row
    expected = {s["source"] for s in report["sources"]}
    if set(catalogue) != expected:
        raise ValueError("Master inventory and citation coverage disagree")
    aliases = resolved_catalogue_aliases(catalogue.values())
    evidence_by_source = {
        sid: recorded_reading_evidence(row) for sid, row in catalogue.items() if sid not in aliases
    }
    unread = {sid for sid, evidence in evidence_by_source.items() if evidence not in RECORDED_READING_EVIDENCE}
    with pending.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"ID", "Read_status"} <= set(reader.fieldnames or ()):
            raise ValueError("Remaining-verification register is missing metadata")
        pending_rows = list(reader)
    pending_ids = [row["ID"] for row in pending_rows]
    if (set(pending_ids) != unread or len(pending_ids) != len(unread)
            or any(row["Read_status"] != "NOT_READ_IN_FULL" for row in pending_rows)):
        raise ValueError("Remaining-verification register is stale; regenerate it offline")
    reading_counts = dict.fromkeys(READING_EVIDENCE_LABELS, 0)
    for entry in report["sources"]:
        sid = entry["source"]
        row = catalogue[sid]
        canonical_id = aliases.get(sid, sid)
        evidence = evidence_by_source[canonical_id]
        if sid == canonical_id:
            reading_counts[evidence] += 1
        entry["inventory"] = {
            "category": row["Category"], "authors": row["Authors"],
            "publication": row["Journal_or_report"],
            "publication_date_or_status": row["Publication_date_or_status"],
            "recorded_read_status": "NOT_READ_IN_FULL" if canonical_id in unread else "RECORDED_READ_IN_FULL",
            "reading_evidence": evidence,
            "access_and_license_note_present": bool(row["PDF_access_and_license"].strip()),
            "pdf_inventory_note_present": bool(row["PDF_inventory"].strip()),
            "thesis_relevance": row["Thesis_relevance"], "record_location": MASTER,
        }
        if sid in aliases:
            entry["inventory"]["canonical_source_id"] = canonical_id
    report["scope"] = "CATALOGUE_READING_CITATION_AND_NUMERICAL_COVERAGE_ONLY"
    report["recorded_full_text_count"] = len(evidence_by_source) - len(unread)
    report["pending_full_text_count"] = len(unread)
    report["reading_aliases"] = aliases
    report["reading_evidence_counts"] = reading_counts
    report["pending_source_ids"] = sorted(unread)
    report["input_sha256"] = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in (index, pending, root / report["value_register"])}
    uploaded = root / "LITERATURE" / "UPLOADED_PDF_INVENTORY_20261203.csv"
    if uploaded.is_file():
        pending_including_aliases = unread | {sid for sid, target in aliases.items() if target in unread}
        report["uploaded_pdf_inventory"] = uploaded_pdf_coverage(
            uploaded, expected, pending_including_aliases,
        )
        report["input_sha256"][uploaded.relative_to(root).as_posix()] = hashlib.sha256(uploaded.read_bytes()).hexdigest()
    else:
        report["uploaded_pdf_inventory"] = {"scope": "DATED_FILE_REGISTER_UNAVAILABLE"}
    report["limitations"].extend([
        "Reading status is inherited from the catalogue classifier, not an independent re-read.",
        "Resolved aliases inherit their canonical reading status and are excluded from reading totals.",
        "The index includes standards, software and metadata-only resources.",
        "No PDF identity, access permission, material adoption or native verification is inferred.",
        "PDF source notes are not copied to this derived JSON."
    ])
    return report


def publish_project_inventory(root, project):
    """Save a manifested research inventory and review table for an export.

    [REF docs/source/tools/audit_literature_code_map.py.md]
    """
    from components.inputs.output_contract import (
        atomic_json, create_case_run, record_case_status, stage_new_report_bundle,
    )
    from components.inputs.output_layout import existing_export_root

    export_root = existing_export_root(project)
    report = inventory_coverage(root)
    script_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    run = create_case_run(export_root, "SOFTWARE_DIAGNOSTICS", "LITERATURE_INVENTORY_AUDIT",
                          state="SOURCE_ONLY", source_script_sha256=script_hash)
    report_names = ("LITERATURE_COVERAGE.csv", "READ_FIRST.md", "LITERATURE_INVENTORY.json")
    status_columns = tuple(report["numerical_status_counts"])
    try:
        with stage_new_report_bundle(run / "02_RESULTS", report_names) as (output, staged):
            csv_name, readme_name, json_name = report_names
            with (staged / csv_name).open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("source_id", "recorded_read_status", "citation_status", "numerical_rows",
                                 *status_columns, "project_acceptance", "reading_evidence", "canonical_source_id"))
                for source in report["sources"]:
                    source_id = source["source"]
                    if source_id.lstrip().startswith(("=", "+", "-", "@")):
                        source_id = "'" + source_id
                    writer.writerow((source_id, source["inventory"]["recorded_read_status"],
                                     source["citation_status"], source["numerical_rows"],
                                     *(source["numerical_status_counts"][status] for status in status_columns),
                                     source["project_acceptance"], source["inventory"]["reading_evidence"],
                                     source["inventory"].get("canonical_source_id", "")))
            reading_counts = report["reading_evidence_counts"]
            readme = ["# Literature inventory", "",
                      f"- Catalogue sources ({report['source_count']:,})",
                      f"- Resolved aliases ({len(report['reading_aliases']):,})",
                      *(f"- {label} ({reading_counts[status]:,})"
                        for status, label in READING_EVIDENCE_LABELS.items()),
                      f"- Numerical evidence rows ({report['numerical_row_count']:,})", "",
                      f"Filter the [coverage table]({csv_name}) by source ID or `reading_evidence`. "
                      "Only alias rows have a `canonical_source_id`. "
                      f"The [JSON inventory]({json_name}) includes source details and input hashes.",
                      "Reading status comes from the catalogue. Project engineering acceptance remains unverified.", ""]
            (staged / readme_name).write_text("\n".join(readme), encoding="utf-8")
            atomic_json(staged / json_name, report)
    except (OSError, ValueError):
        record_case_status(run, "FAILED", message="Literature inventory publication failed")
        raise
    record_case_status(run, "INCOMPLETE", message="Literature inventory published. Native analysis remains unverified.")
    return output


def main(argv=None):
    """CLI entry point; ``--check`` compares against committed files."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="do not write; exit 1 when committed outputs differ")
    mode.add_argument("--integration-json", action="store_true",
                      help="print source-by-source numerical and citation coverage; no writes")
    mode.add_argument("--inventory-json", action="store_true",
                      help="join reading and catalogue evidence with numerical coverage")
    mode.add_argument("--project", type=Path,
                      help="publish a fresh inventory bundle under an existing project export")
    options = parser.parse_args(argv)
    root = options.root.resolve()
    if options.project is not None:
        if options.out_dir is not None:
            parser.error("--project cannot be combined with --out-dir")
        try:
            output = publish_project_inventory(root, options.project)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        print(f"AUDIT_REPORT_DIR={output}")
        return 0
    if options.inventory_json:
        print(json.dumps(inventory_coverage(root), indent=2, ensure_ascii=True, allow_nan=False))
        return 0
    if options.integration_json:
        print(json.dumps(integration_coverage(root), indent=2, ensure_ascii=True, allow_nan=False))
        return 0
    if options.check:
        rows = build_map(root)
        out_dir = root / (options.out_dir or DEFAULT_OUT)
        stale = []
        for name, text in ((MD_NAME, render_markdown(rows)), (CSV_NAME, render_csv(rows))):
            path = out_dir / name
            if not path.is_file() or normalise_newlines(path.read_bytes()) != normalise_newlines(text.encode("utf-8")):
                stale.append(name)
        print("STALE: " + ", ".join(stale) if stale else "UP_TO_DATE")
        return 1 if stale else 0
    md_path, csv_path = write_outputs(root, options.out_dir or DEFAULT_OUT)
    print("wrote %s and %s" % (md_path.relative_to(root).as_posix(),
                               csv_path.relative_to(root).as_posix()))
    return 0


if __name__ == "__main__":
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    sys.exit(main())
