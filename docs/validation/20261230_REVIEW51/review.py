"""Freeze the eight pre-Kocaeli-critical reviews and compare the three tested coefficients."""
import argparse
import csv
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from components.ui import damper_review, trial_review, trial_runs  # noqa: E402


def _write(target, name, fields, data):
    with (target / (name + ".csv")).open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(data)


def _main(out, target):
    target.mkdir(parents=True, exist_ok=True)
    root = trial_review._report_root()
    sources = trial_review._sources(root)
    states = {}
    for _, saved in trial_runs.runs(out):
        p = saved["folder"]
        if p.parent.name in sources and (p / "Completed.json").exists():
            if not trial_review._matches(saved, sources[p.parent.name]):
                raise ValueError(f"Receipt mismatch in {p.parent.name}")
            states[p] = "Interval done"
    records = list(damper_review._review_rows(root, states))
    if len(records) != 8 or any(r[2] != "Reviewed" for r in records):
        raise ValueError("Expected eight prior verified receipts")
    flags = []
    for entry in sources.values():
        checks, extra = trial_review._checks(root, entry)
        labels = (entry["layout"] + " " + (entry.get("variant") or entry["study"]),
                  entry["event"] + " " + entry["axis"])
        for r in checks:
            if r["status"] in {"OVER", "REVIEW", "GAP"}:
                flags.append([*labels, r["member"], r["check"], r["status"], r["ratio"], r["location"], r["basis"]])
        if extra is not None:
            flags.append([*labels, "Column", "Sampled PMM", "SEPARATE", extra["peak_PMM"], "",
                          "Earlier Kocaeli report counts this comparison separately"])
    if sum(f[4] == "REVIEW" for f in flags) != sum(int(r[5]) for r in records):
        raise ValueError("Reference counts disagree")
    _write(target, "Reviews", "trial motion receipt screens over references_above gaps plate_NMV sampled_PMM", records)
    _write(target, "Flags", "trial motion family check status ratio location basis", flags)
    with (root / "FVD_T1/Sizing.csv").open(encoding="utf-8-sig", newline="") as f:
        sizing = list(csv.DictReader(f))
    with (root / "FVD_T1/Motions.csv").open(encoding="utf-8-sig", newline="") as f:
        motions = list(csv.DictReader(f))
    table = []
    for item in sorted(sizing, key=lambda r: (r["Cd"], r["layout"], r["level"])):
        key = ("Cd", "layout", "level")
        selected = [r for r in motions if all(r[k] == item[k] for k in key)]
        if len(selected) != 48 or len({(r["event"], r["axis"], r["factor"]) for r in selected}) != 48:
            raise ValueError("Incomplete coefficient sweep")
        def drift(r):
            return max(float(r["drift_x_pct"]), float(r["drift_y_pct"]))
        governing = max(selected, key=drift)
        if abs(max(drift(r) for r in selected if float(r["factor"]) == 1) - float(item["drift_pct"])) > 1e-7:
            raise ValueError("Check nominal drift")
        table.append([*(item[k] for k in key), item["force_check_kN"], item["travel_check_mm"],
                      item["work_kJ"], item["drift_pct"], drift(governing),
                      governing["event"] + " " + governing["axis"], governing["factor"]])
    _write(target, "Coefficients", "Cd layout level force_check_kN travel_check_mm work_kJ nominal_pct worst_pct motion factor", table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    _main(args.outputs.resolve(), args.target)
