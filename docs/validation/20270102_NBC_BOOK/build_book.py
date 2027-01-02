"""Build static M0–M6 calculation tables, then Office reports. No solvers.

[REF docs/validation/20270102_NBC_BOOK/README.md]
"""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from components.ui import nbc_book as book


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshots(target):
    """Keep output quantities only. Never publish models, input records or local paths."""
    from components.ui import nbc_methods, nbc_periods
    target.mkdir(exist_ok=True, parents=True)
    manifest, views = {}, {}
    for name in book.LAYOUTS:
        tables = nbc_periods.build(name)
        methods = nbc_methods.build(name)
        if set(tables) & set(methods):
            raise ValueError("Duplicate tables")
        tables.update(methods)
        for key, group in tables.items():
            if not group or any(list(r) != list(group[0]) for r in group):
                raise ValueError((name, key, "inconsistent table"))
        weights = sum(r["W (kN)"] for r in tables["Seismic weights"])
        periods = {(r["State"], r["Axis"]): r["Adopted (s)"] for r in tables["Periods"]}
        for row in tables["ESM factors"]:
            if abs(weights - row["W (kN)"]) > .001 or abs(periods[row["State"], row["Axis"]] - row["Period (s)"]) > 1e-6:
                raise ValueError("Unmatched periods or loads")
        payload = json.dumps(dict(layout=name, tables=tables), allow_nan=False, ensure_ascii=False, separators=(",", ":"))
        if re.search(r"(?i)(?:[a-z]:[\\/]|file:///|node_id|support_tag|\.AT2\b|accelerogram|/outputs/)", payload):
            raise ValueError("Unexpected private field")
        path = target / f"{name}.json.gz"
        with path.open("wb") as handle, gzip.GzipFile(filename="", fileobj=handle, mode="wb", mtime=0) as stream:
            stream.write(payload.encode("utf8"))
        manifest[name] = digest(path)
        root = nbc_periods.CASES.parent
        meta = json.loads((root / "Revit" / f"{name}.json").read_bytes())
        basis = {r["Item"]:r["Calculation or source"] for r in tables["Period basis"]}
        if (meta["model_sha256"] != basis["Model SHA256"] or meta["config_sha256"] != basis["Configuration SHA256"]
                or digest(root / "Revit" / f"T3_{name}.ifc") != meta["sha256"]):
            raise ValueError("IFC source identity")
        for key in (f"Revit/Member_data/T3_{name}_data.ifc", f"Studios/Beam_{name}_OpenSeesPy.osmodel",
                    f"Studios/Beam_{name}_Tcl.ospj"):
            views[key] = digest(root / key)
        print(name, len(tables), round(weights, 3), path.stat().st_size)
    for file, data in (("Manifest", manifest), ("Views", views)):
        (target / (file + ".json")).write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


def collect():
    data = book.sizes.read(book.sizes.FOLDER)
    joined = book.evidence(data)
    result = defaultdict(list)
    for layout in book.LAYOUTS:
        tables = book.tables(layout, data, joined)
        for name, rows in tables.items():
            result[name].extend({"Layout": layout, **r} for r in rows)
    result["Acceptance guide"] = book.policy()
    if len(result["NLTHA checks"]) != len(data["Checks"]) or len(result["NLTHA windows"]) != len(data["Response"]):
        raise ValueError("Incomplete published summary")
    return dict(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--snapshot", action="store_true")
    args = parser.parse_args()
    if args.snapshot:
        snapshots(args.target)
    else:
        from office import export
        export(args.target, collect())
