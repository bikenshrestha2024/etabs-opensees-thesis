"""Look up a paper or building code with its clause, table, figure, equation and page.

    python -m components.validation.source_locators "NBC 105:2025" --clause 5.2
    python -m components.validation.source_locators L034 --table 3
    python -m components.validation.source_locators 10.1016/j.engstruct.2021.112868

Reads the register that ``tools/build_source_locators.py`` writes. An empty page means that no page is recorded, and it is never filled in here.

[REF LITERATURE/SOURCE_LOCATORS.csv]
[REF docs/source/components/validation/source_locators.py.md]
"""
from __future__ import annotations

import argparse
import csv
import re
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "LITERATURE"
KINDS = {"Clause": "§", "Table": "Table ", "Figure": "Fig. ", "Equation": "Eq. "}


def _rows(name):
    with open(FOLDER / name, encoding="utf-8", newline="") as stream:
        return tuple(csv.DictReader(stream))


@lru_cache(maxsize=1)
def references():
    """One row for each paper and building code, by ID. [REF docs/source/components/validation/source_locators.py.md]"""
    return {row["ID"]: row for row in _rows("SOURCE_REFERENCES.csv")}


@lru_cache(maxsize=1)
def locators():
    """One row for each recorded place. [REF docs/source/components/validation/source_locators.py.md]"""
    return _rows("SOURCE_LOCATORS.csv")


def find(text):
    """Sources whose ID, older ID, DOI, title or author fits the text. An exact ID or DOI gives one source. [REF docs/source/components/validation/source_locators.py.md]"""
    wanted = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", text.strip(), flags=re.I).lower()
    if not wanted:
        return []
    exact = [r for r in references().values() if wanted in (r["ID"].lower(), r["DOI"].lower(), *r["Also_listed_as"].lower().split("; "))]
    if exact:
        return exact
    words = re.findall(r"\w+", wanted)
    whole = {r["ID"]: re.findall(r"\w+", f"{r['Title']} {r['Authors']} {r['Year']}".lower()) for r in references().values()}
    return [r for r in references().values() if all(any(w.startswith(word) for w in whole[r["ID"]]) for word in words)]


def places(source_id, **wanted):
    """Recorded places of one source, for example ``places("L105", clause="5.2")``. A clause also gives its sub-clauses.
    [REF docs/source/components/validation/source_locators.py.md]"""
    fields = {k.lower(): k for k in (*KINDS, "Page")}
    if unknown := set(wanted) - set(fields):
        raise ValueError(f"Unknown field: {', '.join(sorted(unknown))}")

    def fits(row):
        return all(any(item == value or (key == "clause" and re.match(rf"{re.escape(value)}[.(]", item)) for item in row[fields[key]].split("; "))
                   for key, value in wanted.items() if value)
    return [row for row in locators() if row["ID"] == source_id and fits(row)]


def citation(row):
    """Author, year, title, place, page and DOI in one line. [REF docs/source/components/validation/source_locators.py.md]"""
    source = references()[row["ID"]]
    parts = [f"{source['Authors']} ({source['Year'] or 'year not recorded'}). {source['Title']}"]
    if source["Publication"]:
        parts.append(source["Publication"])
    where = [", ".join(sign + item if not item.startswith(("Annex", "Appendix")) and (kind != "Clause" or re.match(r"[A-Z]?[.\d]", item)) else
                       item if kind == "Clause" else f"{sign}{item}" for item in row[kind].split("; ")) for kind, sign in KINDS.items() if row.get(kind)]
    if "Page" in row:
        many = lambda page: "pp." if re.search(r"\d\s*[–,;]|and", page) else "p."
        where.append(f"{many(row['Page'])} {row['Page']}" if row["Page"] else f"PDF {many(row['PDF_page'])} {row['PDF_page']}" if row["PDF_page"] else "page not recorded")
    if where:
        parts.append(", ".join(where))
    parts.append(f"DOI {source['DOI']}" if source["DOI"] else f"No DOI, {source['Link']}" if source["Link"] else "No DOI")
    return f"[{row['ID']}] " + ". ".join(part.rstrip(".") for part in parts)


def main(argv=None):
    """Print the sources and places that fit. [REF docs/source/components/validation/source_locators.py.md]"""
    parser = argparse.ArgumentParser(description="Find a paper or building code with clause, table, figure, equation and page.")
    parser.add_argument("source", help="ID, DOI, title or author")
    for kind in KINDS:
        parser.add_argument(f"--{kind.lower()}", default="")
    parser.add_argument("--page", default="")
    args = vars(parser.parse_args(argv))
    found = find(args.pop("source"))
    if not found:
        print("No source fits.")
        return 1
    if len(found) > 1:
        for row in found:
            print(citation({"ID": row["ID"]}))
        return 0
    rows = places(found[0]["ID"], **args)
    print("\n".join(map(citation, rows)) if rows else f"{citation({'ID': found[0]['ID']})}\nNo such place is recorded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
