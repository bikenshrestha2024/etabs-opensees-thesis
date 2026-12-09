"""[REF docs/source/tools/build_charney_storey_csv.py.md]
Build the storey CSV for ``tools/charney_pdelta_damping_sensitivity.py`` from an ETABS analysis export workbook.

Reads two ETABS database tables (row 1 ``TABLE:  <name>``, row 2 headers, row 3 units, data from row 4):
  Story Stiffness : ``Stiff X`` or ``Stiff Y`` (kN/m) for one output case;
  Story Forces    : axial ``P`` (kN) at ``Location`` = Bottom for one gravity case (for example the full 1.0D+1.0L case).
Storey heights come from a small CSV you supply (ETABS tables carry no elevations): ``story,height_m,elevation_m`` (``story_name`` accepted).
The weight of storey i is the increase of |P| at the bottom of storey i over the storey above, so the cumulative sum reproduces the ETABS axial load.
Nothing is written unless ``--out`` is given; the source workbook is opened read-only. Diagnostic input only: not a model, not acceptance.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

STIFF_UNIT = "kN/m"
FORCE_UNIT = "kN"


def _sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_etabs_table(workbook, sheet_name):
    """Return (headers, units, rows-as-dicts) of one ETABS table sheet; the layout is validated."""
    from openpyxl import load_workbook
    book = load_workbook(workbook, read_only=True, data_only=True)
    try:
        if sheet_name not in book.sheetnames:
            raise ValueError(f"sheet '{sheet_name}' not found in {Path(workbook).name}")
        rows = iter(book[sheet_name].iter_rows(values_only=True))
        title = next(rows, ())
        if not title or not isinstance(title[0], str) or title[0].split(":", 1)[0] != "TABLE" \
                or title[0].partition(":")[2].strip() != sheet_name:
            raise ValueError(f"{sheet_name}: expected 'TABLE:  {sheet_name}' in row 1")
        headers = next(rows, ())
        if not headers or any(not isinstance(h, str) or not h.strip() for h in headers) or len(set(headers)) != len(headers):
            raise ValueError(f"{sheet_name}: missing or repeated column headers in row 2")
        units = dict(zip(headers, next(rows, ())))
        data = []
        for row in rows:
            if all(v is None for v in row):
                continue
            data.append(dict(zip(headers, row)))
        return headers, units, data
    finally:
        book.close()


def read_heights(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    out = []
    for n, r in enumerate(rows, start=2):
        name = (r.get("story") or r.get("story_name") or "").strip()
        if not name:
            raise ValueError(f"heights CSV row {n}: missing story name")
        try:
            height = float(r["height_m"]); elevation = float(r["elevation_m"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"heights CSV row {n}: height_m and elevation_m must be numbers")
        if height <= 0 or elevation <= 0:
            raise ValueError(f"heights CSV row {n}: height_m and elevation_m must be positive")
        out.append((name, height, elevation))
    if len({o[0] for o in out}) != len(out):
        raise ValueError("heights CSV repeats a story name")
    return sorted(out, key=lambda o: -o[2])      # top storey first


def build(workbook, heights_csv, stiffness_case, gravity_case, direction="X"):
    """Return (rows, provenance); rows are (story, height_m, weight_kN, stiffness_kN_per_m), top storey first."""
    if direction not in ("X", "Y"):
        raise ValueError("direction must be X or Y")
    column = f"Stiff {direction}"
    h_s, u_s, stiff = read_etabs_table(workbook, "Story Stiffness")
    if column not in h_s or u_s.get(column) != STIFF_UNIT:
        raise ValueError(f"Story Stiffness: column '{column}' missing or its unit is not {STIFF_UNIT}")
    h_f, u_f, forces = read_etabs_table(workbook, "Story Forces")
    if "P" not in h_f or u_f.get("P") != FORCE_UNIT:
        raise ValueError(f"Story Forces: column 'P' missing or its unit is not {FORCE_UNIT}")
    k_by = {}
    for r in stiff:
        if r.get("Output Case") != stiffness_case:
            continue
        if r["Story"] in k_by:
            raise ValueError(f"Story Stiffness: more than one row for story {r['Story']} and case {stiffness_case} (steps?)")
        k_by[r["Story"]] = r[column]
    p_by = {}
    for r in forces:
        if r.get("Output Case") != gravity_case or r.get("Location") != "Bottom":
            continue
        if r["Story"] in p_by:
            raise ValueError(f"Story Forces: more than one Bottom row for story {r['Story']} and case {gravity_case}")
        p_by[r["Story"]] = r["P"]
    storeys = read_heights(heights_csv)
    missing = [n for n, _, _ in storeys if n not in k_by or n not in p_by]
    if missing:
        raise ValueError("stories missing from the stiffness or force table for the chosen cases: " + ", ".join(missing))
    p = [p_by[n] for n, _, _ in storeys]
    if any(not isinstance(v, (int, float)) for v in p) or any(not isinstance(k_by[n], (int, float)) for n, _, _ in storeys):
        raise ValueError("non-numeric stiffness or axial force in the selected rows")
    signs = {v < 0 for v in p if v != 0}
    if len(signs) != 1:
        raise ValueError("axial forces P at storey bottoms must all have the same sign (gravity case expected)")
    cumulative = [abs(v) for v in p]
    rows, previous = [], 0.0
    for (name, height, _), total in zip(storeys, cumulative):
        weight = total - previous
        if weight <= 0:
            raise ValueError(f"|P| at the bottom of {name} does not exceed the storey above; weight would be non-positive")
        k = float(k_by[name])
        if k <= 0:
            raise ValueError(f"{name}: stiffness must be positive")
        rows.append((name, height, weight, k))
        previous = total
    provenance = dict(source_workbook=Path(workbook).name, source_sha256=_sha256(workbook), stiffness_case=stiffness_case,
                      stiffness_column=column, gravity_case=gravity_case, axial_force_sign="compression negative" if signs == {True} else "compression positive",
                      storeys=len(rows), total_weight_kN=previous,
                      limitations="Weight = increase of |P| at storey bottoms (load carried by the vertical elements in the ETABS gravity case); "
                                  "ETABS story stiffness belongs to the chosen case; heights come from the user CSV; diagnostic input only.")
    return rows, provenance


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("workbook", help="ETABS analysis export workbook containing 'Story Stiffness' and 'Story Forces'")
    ap.add_argument("--heights", required=True, help="CSV story,height_m,elevation_m (story names must match ETABS)")
    ap.add_argument("--stiffness-case", required=True, help="Output Case to read in Story Stiffness (for example the EQX case)")
    ap.add_argument("--gravity-case", required=True, help="Output Case to read in Story Forces (full 1.0D+1.0L gravity case)")
    ap.add_argument("--direction", choices=("X", "Y"), default="X")
    ap.add_argument("--out", help="output CSV path (never inside a source export folder); a .provenance.json sidecar is written beside it")
    args = ap.parse_args(argv)
    rows, prov = build(args.workbook, args.heights, args.stiffness_case, args.gravity_case, args.direction)
    print(f"{len(rows)} storeys; total weight {prov['total_weight_kN']:.1f} kN; axial force sign: {prov['axial_force_sign']}")
    if args.out:
        out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as handle:
            w = csv.writer(handle); w.writerow(["storey", "height_m", "weight_kN", "stiffness_kN_per_m"]); w.writerows(rows)
        out.with_suffix(".provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
        print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
