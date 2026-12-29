"""Reproduce the M5 Gorkha XY P36 cut from archived output only.

Run python -B tools/preview50_wall/gorkha.py ../outputs ../outputs/Study33/Wall
from the repository root with a fresh destination. No solver or queue imports.
The ratios reproduce project comparisons for this truncated record. Neither
the force split nor the plate interaction verifies interface transfer.

[REF docs/source/components/nonlinear_time_history/composite_shear.py.md]
[REF docs/source/components/nonlinear_time_history/wall_coupling_checks.py.md]
[REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
"""

import argparse
import bisect
import csv
import hashlib
import itertools
import json
import math
import os
import struct
from pathlib import Path

RUN = "M5_Gorkha_XY_ULS_1798468643291522400_31336"
PIER = "Y12_Z4-8_X6-12"
MODEL = "OpenSees_Complete_Model_Data_V118.json"
HASHES = {
    MODEL: "dbd061abdc84fa95a318197090f10d96ed49aea602790cc3d86a844239a90847",
    "Inputs.json": "0dc00ac57f6a5f06c83a57a44345df7a69167ffe4b5fb389f1ac5451f86abbe4",
    "Wall_Pier_Section_Forces.json": "539fd088763d9ba89063131150068cd16da3b6d5015b1a6f4a480faae3ba0646",
    "Wall_Coupling_Checks.json": "f1cc74ff1d30962047ba7b0acf9bf1173d94cabe79b1a2ad79271fe328af96e5",
    "Wall_Coupling_Targets.json": "c9a4c816cf771b0c7cdeabd6d7abaea580467032461c29d1d6ef8773cb06ce25",
    "Wall_Peak_Global_Force.out": "e0eaa0748869cf3173cce10a41a060c6b6d037f20ac07bd21f996a412378f422",
    "Member_History_Index.json": "601a22073792ffebbcce10faee0d98dbb0dac8dbde6e3f89bf2e83b0cfada25f",
    "Member_History.f32": "c83d1cd52979036c14ab20154963830d0f03262f4e95d1d52b7de523cbd452b6",
    "BaseShear_RoofDisplacement_XY.csv": "3798f4e76cd6ae3ba277b8e7f8032f25384e47e9f31aaa0429b5001fc9f5022f",
    "Step_Performance.csv": "0c74d746e0c9221da407170aa939bc94d412f3978bb8d0ace369d54aa3227759",
    "Wall_Shear_ACI_Checks.csv": "fe1b6cd1ad31399a6fb086a5ad0482bdeab0c72cb0bdb3cb83fe14b3c6ff3ce3",
    "Accepted_History_Completion_Gate.json": "a14484cd7bc24fe4cb2811c907e622003d291ede3720218bd2f067bffb25638c",
    "Full_Recorder_Index.json": "36704231b2a8cb9d33643c93f4c9845aded7c093c3600fafdb2b0fd4bba74a3f",
    "Wall_Plate_Peak_Force_Per_Metre.out": "1c988ea8c36552cc34cfd341f214f702304c9abaea2fa1fc59d34ab2279e1ba7",
}
# Pinned model, M45 and 36 mm plate in a 600 mm wall, 6 m pier.
BOTTOM = (120, 13505, 10921, 13506, 123, 13507, 10910, 13508, 121)
P = 0.9 * 345 * 36 * 6000 / 1000  # kN
V = 0.6 * P
RC = 0.62 * math.sqrt(45) * 0.8 * 6000 * (600 - 36) / 1000  # kN, diagnostic


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _json(path):
    with path.open(encoding="utf-8-sig") as f:
        return json.load(f)


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def _ratios(total, plate, axial, moment):
    """One signed simultaneous cut with identically zero link shear."""
    _require(all(map(math.isfinite, (total, plate, axial, moment))), "Nonfinite action")
    left = 1 - 3 * (plate / P) ** 2
    _require(left > 0, "No residual stress in the project interaction model")
    reduced = P * math.sqrt(left)
    return {
        "whole_screen": 1.3 * abs(total) / V,
        "rc_reference": abs(total - plate) / RC,
        "plate_shear": abs(plate) / V,
        "plate_interaction": max(
            abs(plate) / V, (axial / reduced) ** 2 + 4 * abs(moment) / (6 * reduced)
        ),
    }


def _bounds(cut, rc_cap):
    """Positive governing shear, independent envelopes and zero link shear."""
    low, total = cut["shear_kN"]
    pmin, pmax = cut["plate_shear_kN"]
    _require(total > abs(low) and pmin <= pmax, "Unexpected sign or envelope")
    _require(cut["link_shear_kN"] == [0, 0], "Cannot assign link force to RC")
    lo, hi = total - pmax, min(total - pmin, rc_cap)
    _require(0 < lo <= hi < total, "Inconsistent transfer bounds")
    # Positive V is bounded at the controlling step. N and M are untimed.
    # The shear term is a lower bound. The upper bound uses independent
    # absolute maxima, never a claimed simultaneous N-M-V tuple.
    n = max(map(abs, cut["plate_vertical_kN"]))
    m = max(map(abs, cut["plate_moment_kNm"]))
    ceiling = _ratios(total, total - lo, n, m)["plate_interaction"]
    return {
        "rc_kN": [lo, hi],
        "plate_kN": [total - hi, total - lo],
        "plate_fraction": [(total - hi) / total, (total - lo) / total],
        "rc_reference": [lo / RC, hi / RC],
        "link_kN": 0,
        "plate_interaction": [(total - hi) / V, ceiling],
        "plate_fraction_needed_for_rc_reference": 1 - RC / total,
        "min_rc_excess_kN": max(0, lo - RC),
    }


def _nodal_upper(d, tags, plate_tags):
    walls = _json(d / "Wall_Coupling_Targets.json")["walls"]
    # Each lower node has six global force entries. Only Fy is in-plane.
    columns = []
    for i, pair in enumerate(itertools.pairwise(BOTTOM)):
        row = 3184 + i
        shell, tag, nodes = walls[row]
        _require(
            shell == 10384 + i
            and tags[str(shell)] == tag
            and plate_tags[row] == 8000000 + shell
            and tuple(nodes[:2]) == pair,
            "Incorrect RC shell order",
        )
        columns.extend([24 * row + 1, 24 * row + 7])
    extrema = []
    with (d / "Wall_Peak_Global_Force.out").open() as src:
        for line in src:
            values = line.split()
            _require(len(values) == 24 * len(walls), "Bad RC envelope width")
            extrema.append([float(values[j]) for j in columns])
    lower, upper, absolute = extrema
    for a, b, c in zip(lower, upper, absolute):
        _require(a <= b and max(abs(a), abs(b)) == c, "Bad RC envelope")
    # Outward allowance for 16 recorder values printed to 7 significant digits.
    return math.fsum(upper) + 0.02


def _samples(d, times, start, cut):
    ix = _json(d / "Member_History_Index.json")
    (group,) = [g for g in ix["groups"] if g["category"] == "PIER"]
    names = group["channels"]
    _require(
        names[:1] == ["V_kN"]
        and names[6:9] == ["V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm"],
        "Unexpected force channels",
    )
    col = 1 + group["first"] + len(names) * group["members"].index(PIER + "@4")
    stride = 4 * ix["columns"]
    path = d / "Member_History.f32"
    _require(
        ix["first_column"] == "time_s"
        and ix["data"] == path.name
        and path.stat().st_size == stride * 376,
        "Wrong member history",
    )
    # Match the recorded float32 time to a unique accepted double-precision time.
    step = {struct.pack("<f", t): i for i, t in enumerate(times)}
    _require(len(step) == len(times), "Ambiguous sample timestamps")
    rows = []
    with path.open("rb") as src:
        for j in range(376):
            src.seek(j * stride)
            i = step[src.read(4)]
            src.seek(j * stride + 4 * col)
            v, _, _, _, _, _, vp, n, m = struct.unpack("<9f", src.read(36))
            for x, field in zip(
                (v, vp, n, m),
                ("shear_kN", "plate_shear_kN", "plate_vertical_kN", "plate_moment_kNm"),
            ):
                a, b = struct.unpack("<2f", struct.pack("<2f", *cut[field]))
                _require(a <= x <= b, "Sample outside all-step envelope")
            _require(not rows or rows[-1]["step"] < i, "Nonmonotonic samples")
            rows.append(
                dict(
                    step=i,
                    record_s=round(start + times[i], 9),
                    total_kN=v,
                    plate_kN=vp,
                    link_kN=0,
                    rc_residual_kN=v - vp,
                    plate_N_kN=n,
                    plate_M_kNm=m,
                    **_ratios(v, vp, n, m),
                )
            )
    return rows


def _audit(root):
    case = root / "Depth650_4000/Cases/M5"
    run = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER" / RUN
    d = run / "NONLINEAR_RC/XY"
    paths = {name: d / name for name in HASHES}
    paths.update({MODEL: case / MODEL, "Inputs.json": run / "Inputs.json"})
    for name, path in paths.items():
        with path.open("rb") as f:
            _require(
                hashlib.file_digest(f, "sha256").hexdigest() == HASHES[name],
                "Source changed: " + name,
            )
    inputs = _json(paths["Inputs.json"])
    start = inputs["plan"]["start_s"]
    _require(inputs["model_sha256"] == HASHES[MODEL], "Mismatched model")
    gate = _json(d / "Accepted_History_Completion_Gate.json")
    raw = _json(d / "Wall_Pier_Section_Forces.json")
    (cut,) = [r for r in raw["cuts"] if r["pier"] == PIER and r["z_m"] == 4]
    (plane,) = [r for r in raw["planes"] if r["piers"] == [PIER] and r["z_m"] == 4]
    total = cut["shear_kN"][1]
    t = cut["peak_shear_time_s"]
    _require(
        plane["shear_kN"] == total and plane["peak_shear_time_s"] == t,
        "Plane disagrees with single pier",
    )
    checks = _json(d / "Wall_Coupling_Checks.json")
    (wall,) = [r for r in checks["piers"] if r["pier"] == PIER]
    _require(
        checks["model_sha256"] == HASHES[MODEL]
        and wall["length_mm"] == 6000
        and wall["thickness_mm"] == 600
        and wall["shear_kN"] == total
        and math.isclose(wall["stress_limit_MPa"], 0.62 * math.sqrt(45)),
        "Unexpected pier or RC stress reference",
    )
    times = [float(r["time_s"]) for r in _rows(d / "BaseShear_RoofDisplacement_XY.csv")]
    rec = _json(d / "Full_Recorder_Index.json")
    _require(
        len(times) == gate["accepted_states"] == raw["samples"] == rec["samples"]
        and gate["status"] == "TRUNCATED_DIAGNOSTIC"
        and times[0] == 0
        and all(x < y for x, y in itertools.pairwise(times)),
        "Wrong accepted clock",
    )
    i = times.index(t)
    (perf,) = [r for j, r in enumerate(_rows(d / "Step_Performance.csv"), 1) if j == i]
    _require(
        math.isclose(float(perf["time_s"]), t)
        and math.isclose(float(perf["dt_s"]), t - times[i - 1]),
        "Wrong solver step",
    )
    _require(
        "at_peak_shear_kN" not in cut
        and not any("pier" in f.lower() for f in rec["histories"]),
        "Check new recorders",
    )
    plate_file = "Wall_Plate_Peak_Force_Per_Metre.out"
    (plate,) = [r for r in rec["native"] if r["file"] == plate_file]
    with (d / plate_file).open() as f:
        width = len(plate["tags"]) * len(plate["channels"])
        _require(
            [len(line.split()) for line in f] == [width] * 3,
            "Recheck plate recorder coverage",
        )
    upper = _nodal_upper(d, rec["wall_shell_tags"], plate["tags"])
    split = _bounds(cut, upper)
    rows = _samples(d, times, start, cut)
    j = bisect.bisect_left([r["step"] for r in rows], i)
    _require(0 < j < len(rows) and rows[j]["step"] != i, "Inspect direct peak sample")
    (check,) = [
        r for r in _rows(d / "Wall_Shear_ACI_Checks.csv") if r["member"] == PIER
    ]
    ratio = 1.3 * total / V
    _require(
        check["decides"] == "plate" and math.isclose(ratio, float(check["use"])),
        "Screen mismatch",
    )
    metrics = ("whole_screen", "rc_reference", "plate_shear", "plate_interaction")
    saved = {
        k: {
            "maximum": max(r[k] for r in rows),
            "record_s": max(rows, key=lambda r: r[k])["record_s"],
            "over_one": sum(r[k] > 1 for r in rows),
        }
        for k in metrics
    }
    joint = [
        r["record_s"]
        for r in rows
        if min(r["whole_screen"], r["rc_reference"], r["plate_interaction"]) > 1
    ]
    return {
        "run": RUN,
        "pier": PIER,
        "storey": 2,
        "z_m": 4,
        "method": "P36 NLTHA ULS window",
        "accepted_states": len(times),
        "signed_samples": len(rows),
        "record_start_s": start,
        "step_zero": "Initial state",
        "governing_step": i,
        "local_s": round(t, 9),
        "record_s": round(start + t, 9),
        "dt_s": float(perf["dt_s"]),
        "iterations": int(perf["iterations"]),
        "total_kN": total,
        "whole_screen": ratio,
        "wall_mm": 600,
        "plate_mm": 36,
        "pier_length_mm": 6000,
        "assumed_plate_fy_MPa": 345,
        "plate_reference_kN": round(V, 6),
        "rc_reference_kN": RC,
        "rc_nodal_upper_kN": upper,
        "basis": "Whole screen uses 1.3 times total shear against the plate reference. "
        "Plate shear and net RC comparisons use unamplified actions. "
        "Plate interaction is in-plane only. Its peak-step upper bound "
        "uses independent axial and bending extrema.",
        "all_step_plate_shear": max(map(abs, cut["plate_shear_kN"])) / V,
        "peak_split_bounds": split,
        "bracketing_samples": rows[j - 1 : j + 1],
        "sampled": saved,
        "simultaneous_whole_rc_interaction_over_one_s": joint,
        "scope": "At peak the archive records only the total and time together. "
        "At signed samples RC equals total minus plate because link shear is "
        "identically zero. Bounds use independent extrema with 0.02 kN outward "
        "RC rounding. Project screens only. The steel fraction needed for "
        "the RC reference is an arithmetic comparison. Transfer, connectors, "
        "anchorage and redistribution remain unverified.",
        "source_sha256": HASHES,
    }, rows


def _main():
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    _require(not args.dest.exists(), "Use a fresh directory")
    report, rows = _audit(args.root)
    payload = json.dumps(report, indent=2, allow_nan=False)
    args.dest.mkdir(parents=True, exist_ok=False)
    with (args.dest / "GorkhaSamples.csv").open(
        "x", encoding="utf-8", newline=""
    ) as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.dest / "GorkhaCut.json").write_text(payload + "\n", encoding="utf-8")
    print(report["sampled"])


if __name__ == "__main__":
    _main()
