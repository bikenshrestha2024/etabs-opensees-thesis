"""Publish one local comparison bundle after both Gorkha finish receipts validate.

Run in the original checkout with Python 3.12 and the comparison destination.
No scheduler, worker, model, or repository changes. Pending returns 2 without writes.
"""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import compare49 as checks


def build(dest):
    out = Path.cwd().parent / "outputs"
    result = checks.compare(out)
    if result["pending"]:
        print("PENDING", ", ".join(result["pending"]))
        return 2
    checks.require(result["status"] == "DIAGNOSTIC_COMPARED", "Comparison unavailable")
    checks.require(not dest.exists(), "Comparison already present. Review it before any further work.")
    checks.require(dest.is_relative_to((out / "Study49").resolve()), "Use a new location in Study49")
    dest.parent.mkdir(exist_ok=True, parents=True)
    tool = Path(__file__).resolve().parents[1] / "Columns/pmm49.py"
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "comparison"
        stage.mkdir()
        columns = {}
        for case, name in [("L5", checks.BASE), ("T1", checks.FIRST)]:
            target = stage / case
            subprocess.run([sys.executable, "-B", str(tool), str(target), "--case", case], check=True)
            with (target / "Summary.csv").open(encoding="utf-8-sig", newline="") as stream:
                (row,) = csv.DictReader(stream)
            checks.require(row["variant"] == name and int(row["columns"]) == 450, "Wrong frame schedule")
            checks.require(int(row["unresolved_samples"]) == 0, "Column comparison incomplete")
            columns[name] = row
        result["sampled_column_interaction"] = columns
        file = stage / "GorkhaXY.json"
        file.write_text(
            json.dumps(result, indent=2, default=checks.scalar, allow_nan=False), encoding="utf-8"
        )
        files = {
            f.relative_to(stage).as_posix(): checks.sha(f) for f in sorted(stage.rglob("*")) if f.is_file()
        }
        (stage / "Evidence.json").write_text(json.dumps(files, indent=2), encoding="utf-8")
        checks.require(not dest.exists(), "Another review has completed")
        stage.rename(dest)
        for name, digest in files.items():
            checks.sha(dest / name, digest)
    print("Verified comparison", dest.name)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Provide a new output folder under ../outputs/Study49")
    raise SystemExit(build(Path(sys.argv[1]).resolve()))
