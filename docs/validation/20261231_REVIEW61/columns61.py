"""Offline T3 column reconciliation. [REF docs/source/docs/validation/20261231_REVIEW61/columns61.py.md]

From the repository root give one destination folder. Reads published tables only.
No section or building analysis. The archived confined peaks have no time field.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
from pathlib import Path

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
SOURCE = Path("docs/validation/20261230_CONFINED_STRENGTH/confined_columns.py")
REVIEWS = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}
PINS = {
    "Column_Ends.csv": "d936b220011e0fa9ecc7b6cfbe242a7a3d0816dc5f668e5069304ab6626d899b",
    "Column_Strength.csv": "5ea9738d7f60543ee7531480eb0dfe24d14f135e66f2cd71c6018f926fc6bfca",
    "M0Column60.csv": "96d93dcb9f72b41f23deadf1a4aed159ae9a5e2a42c93651b4975502fd550309",
    "M0ColumnFlags60.csv": "2e2e1318441e6c20d3a0f4a58911a91c19b89046e9a7408661f979b25e316a79",
    "M0Window60.csv": "e498145b6eb7b9896f363d046adca674cec3952d7379717e96aba41563825b7e",
    "M2Column59.csv": "d88fd39082498247cf214a11cbb6123cb4ef135fed6c2e821261751e1d3b01ae",
    "M2ColumnFlags59.csv": "e49ad66cc4e3514bc35b963a370b3b5bddf5a8ea1a4844d1f22e6f8f13bdcd33",
    "M2Window59.csv": "d12965983804e4885f9af17e18a98222825a35a6705fd164242a05e2eda8ffbb",
    "M4Column58.csv": "9b44f069a3aef0b8da0c8bfe5ad1ff4f6fd4b6b095ca150323871548d40c28dd",
    "M4ColumnFlags58.csv": "ddc17911ef62460fb1356bd4c744644382c3f59c5581fba5c3ef882679ce78ec",
    "M4Window58.csv": "13561d5a93864ed097b2a261ce93d93f7977bdd95b7c80ffd2a75727d2f7d6e0",
    "M5Column59.csv": "ffa3225322bf86779fffaafeb75f339dd5c1f7f75dc4c8ac388cca069b80e703",
    "M5ColumnFlags59.csv": "3591ba9d4eade9a125d59d5ad370e8cdae90d580fc55705ffe87c9141df94476",
    "M5Window59.csv": "ae7a196e8bb38b72900887474c7d2683eb40ed56b19d35ba028e4016d1b44654",
    "M6Column59.csv": "0a390dde412427f7edd9bbda6f7108649e72bad2dd968d06d3bccf2171fbaa90",
    "M6Window59.csv": "4a90fc2491e6115b8901f39767b1d83df6de888de1e3ca8f910e5ae894af7205",
    "T3_Inputs57.csv": "fc843310c55a41c30ae8625fda00becb54e24153706d292c6ea7ca75de2fc20c",
    "confined_columns.py": "30c573b006d420c3ade6b83da8f60f99396873f9daf1701d904940f98b55cbfd",
}


def _read(path):
    raw = path.read_bytes()
    if path.suffix == ".py":
        raw = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != PINS[path.name]:
        raise ValueError(f"Changed source: {path}")
    if path.suffix == ".csv":
        return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _key(row):
    return int(row["column"]), row["end"]


def _case(layout, prepared, strengths, ends):
    rev = REVIEWS[layout]
    folder = BASE / f"REVIEW_{rev}"
    job = prepared["job"]
    (window,) = _read(folder / f"{layout}Window{rev}.csv")
    (summary,) = [r for r in strengths if r["run"] == job]
    _require(
        window["job"] == job
        and window["identity"] == prepared["identity_sha256"]
        and window["model"] == prepared["model_sha256"]
        and window["relaxed"] == "0"
        and float(window["tolerance"]) == float(prepared["tolerance_m"]) == 1e-7
        and float(window["start_s"]) == float(prepared["start_s"])
        and float(window["achieved_s"]) == float(prepared["duration_s"]),
        "job or window",
    )
    frames = round(float(window["achieved_s"]) / 0.02) + 1
    table = _read(folder / f"{layout}Column{rev}.csv")
    by_end = {_key(row): row for row in table}
    physical = {i for i, end in by_end}
    _require(
        len(physical) == 450
        and len(table) == float(summary["ends"]) == 900
        and set(by_end) == {(i, e) for i in physical for e in ("I", "J")},
        "end coverage",
    )
    _require(
        all(
            r["job"] == job
            and int(r["samples"]) == frames
            and float(window["start_s"])
            <= float(r["record_s"])
            <= float(window["end_s"]) + 1e-7
            for r in table
        ),
        "record attribution",
    )
    high = {k: int(r["above"]) for k, r in by_end.items() if float(r["ratio"]) > 1}
    _require(len(high) == float(summary["over_design_use"]), "design count")
    flags = _read(folder / f"{layout}ColumnFlags{rev}.csv") if layout != "M6" else []
    _require(
        Counter(map(_key, flags)) == high
        and all(r["job"] == job and float(r["ratio"]) > 1 for r in flags),
        "flag counts",
    )
    peak = max(table, key=lambda r: float(r["ratio"]))
    _require(
        round(float(peak["ratio"]), 5) == float(summary["design_use"]), "design peak"
    )
    if flags:
        saved = max(flags, key=lambda r: float(r["ratio"]))
        _require(
            all(peak[k] == saved[k] for k in saved), "peak and flagged sample disagree"
        )

    # Each published end survives only for the largest design ratio across the five runs.
    # In Claude's compare(), record_s and actions are indexed by design.argmax().
    # M45_confined_use is a separate maximum without its corresponding argmax.
    retained = []
    for r in ends:
        if r["run"] != job:
            continue
        key = int(float(r["column"])), {"top": "J", "foot": "I"}[r["end"]]
        design = by_end[key]
        for a, b in (
            ("design_use", "ratio"),
            ("axial_kN", "compression_kN"),
            ("record_s", "record_s"),
            ("My_kNm", "My_kNm"),
            ("Mz_kNm", "Mz_kNm"),
        ):
            _require(round(float(design[b]), 5) == float(r[a]), f"{key} {a}")
        _require(
            float(r["M45_confined_use"]) <= float(summary["M45_confined_use"]),
            "confined maximum",
        )
        retained.append(
            dict(
                layout=layout,
                column=key[0],
                end=key[1],
                storey=design["storey"],
                design_ratio=design["ratio"],
                design_record_s=r["record_s"],
                design_N_kN=r["axial_kN"],
                design_My_kNm=r["My_kNm"],
                design_Mz_kNm=r["Mz_kNm"],
                confined_end_max=r["M45_confined_use"],
                confined_record_s="",
                confined_time_status="ARGMAX_NOT_EXPORTED",
            )
        )
    matches = [
        f"{r['column']}/{r['end']}"
        for r in retained
        if float(r["confined_end_max"]) == float(summary["M45_confined_use"])
    ]
    return (
        dict(
            layout=layout,
            job=job,
            source_review=rev,
            states=window["states"],
            frames=frames,
            ends=len(table),
            design_above=len(high),
            samples_above=len(flags),
            design_peak=peak["ratio"],
            design_column=peak["column"],
            design_end=peak["end"],
            design_storey=peak["storey"],
            design_record_s=round(float(peak["record_s"]), 6),
            design_N_kN=peak["compression_kN"],
            design_My_kNm=peak["My_kNm"],
            design_Mz_kNm=peak["Mz_kNm"],
            plain_reported=summary["M45_plain_use"],
            confined_reported=summary["M45_confined_use"],
            confined_above_reported=summary["over_M45_confined_use"],
            retained_rows=len(retained),
            retained_confined_matches_5dp=", ".join(matches),
            confined_record_s="",
            confined_time_status="ARGMAX_NOT_EXPORTED",
            finished_sha256=window["finished_sha256"],
        ),
        retained,
        table,
    )


def _write(target, rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    if target.exists():
        _require(target.read_bytes() == data, f"Different output exists: {target}")
    else:
        with target.open("xb") as output:
            output.write(data)


def _main(dest):
    _read(SOURCE)  # Check the archived method without importing or executing it.
    plans = {r["layout"]: r for r in _read(BASE / "REVIEW_57/T3_Inputs57.csv")}
    strength = _read(BASE / "FINAL_SIZES/Column_Strength.csv")
    ends = _read(BASE / "FINAL_SIZES/Column_Ends.csv")
    cases, retained, worst, errors = [], [], {}, []
    for layout in REVIEWS:
        try:
            case, rows, all_ends = _case(layout, plans[layout], strength, ends)
        except (ValueError, OSError, KeyError, TypeError, csv.Error) as exc:
            errors.append(f"{layout} unavailable: {exc}")
            continue
        cases.append(case)
        retained.extend(rows)
        for row in all_ends:
            key, ratio = _key(row), float(row["ratio"])
            if ratio > worst.get(key, (0.8, ""))[0]:
                worst[key] = ratio, layout
    if errors:
        raise ValueError("\n".join(errors))
    _require(
        len(retained) == len(ends) == len(worst)
        and {(_key(r), r["layout"]) for r in retained}
        == {(k, x[1]) for k, x in worst.items()},
        "retained design envelope",
    )
    dest.mkdir(parents=True, exist_ok=True)
    _write(dest / "ColumnBasis61.csv", cases)
    _write(dest / "ColumnTiming61.csv", retained)
    print(
        f"{len(cases)} windows, {sum(c['ends'] for c in cases)} ends, {len(retained)} retained rows"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    _main(parser.parse_args().destination)
