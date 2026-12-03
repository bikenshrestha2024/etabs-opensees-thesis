"""Map the literature cited by the NLTHA modules into the LITERATURE folder.

[REF LITERATURE/README.md rules 1-7] provenance only; a citation is not validation.
[REF LITERATURE/NLTHA_SOURCE_KEYS.csv] how each ``[REF ...]`` tag is resolved to a source.
[REF LITERATURE/MASTER_LITERATURE_INDEX.csv; docs/00_RESEARCH_REFERENCES.md] indexed sources.

Reads ``components/nonlinear_time_history/*.py`` and the two index files only. It never opens a
PDF and never uses the network. Each ``[REF text]`` tag (in a docstring or a comment) is split into
the sources it names. A tag naming no known source and no repository file is UNRESOLVED, which the
test suite treats as an error, so a new citation cannot be added without a catalogue row.
A module must carry a module-docstring ``[REF ...]`` tag, or ``[REF none: reason]`` when no
literature underlies its logic (scheduling, file handling and similar).

    python tools/audit_nltha_literature_use.py          # write LITERATURE/NLTHA_LITERATURE_USE_MAP.{md,csv}
    python tools/audit_nltha_literature_use.py --check  # exit 1 when the committed map is stale
"""
from __future__ import annotations

import argparse
import ast
import csv
import io
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_DIR = ROOT / "components" / "nonlinear_time_history"
KEYS_CSV = ROOT / "LITERATURE" / "NLTHA_SOURCE_KEYS.csv"
INDEX_CSV = ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv"
OUT_MD = ROOT / "LITERATURE" / "NLTHA_LITERATURE_USE_MAP.md"
OUT_CSV = ROOT / "LITERATURE" / "NLTHA_LITERATURE_USE_MAP.csv"

TAG = re.compile(r"\[REF\s+([^\]]+)\]", re.S)
INTERNAL = re.compile(r"\.py\b|\.md\b|MATERIAL_PARAMETER_REFERENCES|^\d{4}-\d\d-\d\d run\b|^docs/|^components/|^[a-z_]+\.[a-z_]+ ")
NONE_TAG = re.compile(r"^none\b[:\s]*(.*)$", re.S | re.I)


def _norm(text: str) -> str:
    return " ".join(text.split())


def load_keys() -> list[dict]:
    with KEYS_CSV.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_index() -> dict[str, str]:
    with INDEX_CSV.open(encoding="utf-8", newline="") as handle:
        return {r["ID"]: r["Title"] for r in csv.DictReader(handle)}


def resolve(text: str, keys: list[dict]) -> tuple[list[str], bool]:
    """Return (source labels, internal_reference_found) for one tag text."""
    labels: list[str] = []
    for key in keys:
        kind, _, pattern = key["Match_type"].partition(":")
        if kind == "regex":
            found = re.findall(pattern, text)
            if key["Key"] == "L###":
                labels += sorted(set(found))
            elif key["Key"] == "R##":
                labels += sorted(set(found))
            elif found:
                labels.append(key["Key"])
        elif pattern in text:
            labels.append(key["Key"])
    return sorted(set(labels)), bool(INTERNAL.search(text))


def module_docstring_span(tree: ast.Module) -> tuple[int, int] | None:
    if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(getattr(tree.body[0], "value", None), ast.Constant) \
            and isinstance(tree.body[0].value.value, str):
        return tree.body[0].lineno, tree.body[0].end_lineno
    return None


def _located_tags(source: str) -> list[tuple[int, str]]:
    """Return normalized tags and their original one-based source lines.

    References:
        [REF docs/source/tools/audit_nltha_literature_use.py.md]

    Limitations:
        Preserve the original regex and newline-counting convention.
        This is citation discovery, not validation of cited publications.
    """
    line, previous = 1, 0
    tags = []
    for match in TAG.finditer(source):
        start = match.start()
        line += source.count("\n", previous, start)
        tags.append((line, _norm(match.group(1))))
        previous = start
    return tags


def scan_module(path: Path, keys: list[dict]) -> dict:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    span = module_docstring_span(tree)
    module_text = ""
    if span:
        module_text = "\n".join(source.splitlines()[span[0] - 1:span[1]])
    tags = _located_tags(source)
    module_tags = [_norm(m.group(1)) for m in TAG.finditer(module_text)]
    none_reason = ""
    module_has_tag = bool(module_tags)
    module_none = False
    for text in module_tags:
        match = NONE_TAG.match(text)
        if match:
            module_none, none_reason = True, _norm(match.group(1))
    sources: dict[str, int] = defaultdict(int)
    internal = 0
    unresolved: list[str] = []
    # Catalogue and normalized tag text are fixed within this module scan.
    # Cache resolution only, not occurrence counts or source-line evidence.
    resolved = {}
    for line, text in tags:
        if NONE_TAG.match(text):
            continue
        if text not in resolved:
            resolved[text] = resolve(text, keys)
        labels, has_internal = resolved[text]
        for label in labels:
            sources[label] += 1
        if has_internal:
            internal += 1
        if not labels and not has_internal:
            unresolved.append(f"line {line}: {text[:90]}")
    return dict(module=path.stem, lines=source.count("\n") + 1, tags=len(tags), module_tagged=module_has_tag,
                module_none=module_none, none_reason=none_reason, sources=dict(sorted(sources.items())),
                internal_refs=internal, unresolved=unresolved)


def build() -> dict:
    keys, index = load_keys(), load_index()
    modules = [scan_module(p, keys) for p in sorted(MODULE_DIR.glob("*.py")) if p.name != "__init__.py"]
    by_source: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for m in modules:
        for label, count in m["sources"].items():
            by_source[label].append((m["module"], count))
    return dict(modules=modules, by_source=dict(sorted(by_source.items())), index=index, keys=keys)


def _kind_of(label: str, keys: list[dict]) -> tuple[str, str]:
    if re.fullmatch(r"L\d{3}", label):
        return "INDEXED", ""
    if re.fullmatch(r"R\d\d", label):
        return "REGISTER", ""
    for key in keys:
        if key["Key"] == label:
            return key["Kind"], key["Full_citation"]
    return "UNKNOWN", ""


def render_csv(data: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Source", "Kind", "Title_or_citation", "Module", "Tag_count"])
    for label, uses in data["by_source"].items():
        kind, citation = _kind_of(label, data["keys"])
        title = data["index"].get(label, "") or citation
        for module, count in uses:
            writer.writerow([label, kind, title, module, count])
    return out.getvalue()


def render_md(data: dict) -> str:
    modules, keys = data["modules"], data["keys"]
    lines = ["# NLTHA literature use map", "",
             "Generated by `python tools/audit_nltha_literature_use.py`; do not edit by hand. "
             "It lists the sources named in `[REF ...]` tags inside `components/nonlinear_time_history/`. "
             "A citation records where a source is used as provenance for a formula, parameter or clause. "
             "It does not mean the source was reproduced in full, that a PDF was read here, or that the building model is verified.", "",
             "Resolution rules and the full citation of every source that is not in the master index are in "
             "[NLTHA_SOURCE_KEYS.csv](NLTHA_SOURCE_KEYS.csv). The per-source rows are in [NLTHA_LITERATURE_USE_MAP.csv](NLTHA_LITERATURE_USE_MAP.csv).", "",
             "## Sources and the modules that cite them", "",
             "| Source | Kind | Title or citation | Modules (tag count) |", "|---|---|---|---|"]
    for label, uses in data["by_source"].items():
        kind, citation = _kind_of(label, keys)
        title = (data["index"].get(label, "") or citation).replace("|", "/")
        lines.append(f"| {label} | {kind} | {title} | " + ", ".join(f"`{m}` ({c})" for m, c in uses) + " |")
    unindexed = [lbl for lbl in data["by_source"] if _kind_of(lbl, keys)[0] == "CITED_NOT_INDEXED"]
    lines += ["", "## Cited in code but not in the master index", ""]
    if unindexed:
        lines += ["These are named in code comments and have no master-index row. `NLTHA_SOURCE_KEYS.csv` records the citation and what is known about each; "
                  "page and equation references are not verified there. Add a master-index row when the publication record is checked.", ""]
        lines += [f"- {lbl}" for lbl in unindexed]
    else:
        lines.append("None.")
    lines += ["", "## Module coverage", "",
              "| Module | Lines | Tags | Module-level tag | Sources cited | Internal cross-references |", "|---|---|---|---|---|---|"]
    for m in modules:
        if m["module_none"]:
            tag = "none: " + (m["none_reason"] or "no reason given")
        else:
            tag = "yes" if m["module_tagged"] else "MISSING"
        lines.append(f"| `{m['module']}` | {m['lines']} | {m['tags']} | {tag} | {', '.join(m['sources']) or '-'} | {m['internal_refs']} |")
    bad = [(m["module"], u) for m in modules for u in m["unresolved"]]
    lines += ["", "## Unresolved tags", ""]
    lines += [f"- `{mod}` {text}" for mod, text in bad] if bad else ["None."]
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = build()
    md, csv_text = render_md(data), render_csv(data)
    if args.check:
        stale = [p.name for p, text in ((OUT_MD, md), (OUT_CSV, csv_text))
                 if not p.exists() or p.read_text(encoding="utf-8").replace("\r\n", "\n") != text]
        print("STALE: " + ", ".join(stale) if stale else "UP_TO_DATE")
        return 1 if stale else 0
    OUT_MD.write_text(md, encoding="utf-8", newline="\n")
    OUT_CSV.write_text(csv_text, encoding="utf-8", newline="\n")
    print(f"modules={len(data['modules'])} sources={len(data['by_source'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
