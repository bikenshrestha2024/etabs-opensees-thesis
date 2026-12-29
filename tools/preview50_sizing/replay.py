"""Offline comparison with fixed elastic actions only. Run from the project checkout.

[REF tools/preview50_sizing/README.md]
"""

import csv
import gzip
import hashlib
import json
import math
import os
import sys
from pathlib import Path

for key in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
PLATES = [55, 55, 50, 45, 40] + [36] * 20
LOCAL = {
    ("298", "END"): (5, 32),
    ("306", "START"): (5, 32),
    ("795", "END"): (7, 32),
    ("798", "START"): (7, 32),
    ("799", "START"): (7, 32),
    ("802", "END"): (7, 32),
}
# width, depth, bars per face at ends, middle bottom bars
TRIALS = {
    "Cage17": None,
    "A": (1200, 1200, 6, 12),
    "B": (1250, 1250, 6, 13),
    "C": (1300, 1250, 5, 14),
    "D": (1200, 1200, 5, 12),
    "E": (1200, 1200, 5, 12),
    "F": (1250, 1250, 5, 13),
}


def require(condition, what):
    if not condition:
        raise ValueError(what)


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(f):
    with f.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(f, items):
    with f.open("x", encoding="utf-8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(items[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(items)


def guard():
    import psutil

    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    require(
        psutil.virtual_memory().available > 1.65 * 2**30,
        "Defer until available memory exceeds 1.65 GiB",
    )


def inputs(out, layout):
    """Reuse verified Cage17 frame mechanics. No transfer of wall assignments or demands."""
    guard()
    sys.path[:0] = [str(ROOT / "docs/validation/20261228_TAPER17/Cage17"), str(ROOT)]
    import check as ck

    rd = ck.rd
    study = out / "Study28/Preview50"
    case = study / "Cases" / layout
    receipt = ck.read(study / "Build" / ("Built" + layout + ".json"))
    model = sha(ck.data(case))
    cfg = ck.read(ck.config(case))
    require(
        model == receipt["model_sha256"] and receipt["layout"] == layout,
        "Build mismatch",
    )
    require(cfg["core_trial"]["plate_schedule_mm"] == PLATES, "Plate profile")
    require(
        cfg["storey_heights_mm"]
        == [3800 if i in (13, 25) else 4000 for i in range(1, 26)],
        "Heights",
    )
    p = ck.read(ck.data(case))
    require(
        p["config_sha256"] == sha(ck.config(case)) == receipt["config"],
        "Input identity",
    )
    section = out / "Cage17" / layout / "CandidateSections.json.gz"
    (ref,) = read(section.with_name("FrameChecks.csv"))
    require(sha(section) == ref["section_sha256"], "Cage integrity")
    detail = json.loads(gzip.decompress(section.read_bytes()))
    old = ck.data(out / "Taper17/Cases" / layout)
    require(detail["model_sha256"] == ref["model_sha256"] == sha(old), "Parent cage")
    require(
        detail["layout"] == layout and detail["steel_fy_MPa"] == 550, "Cage identity"
    )
    previous = ck.read(old)
    for lhs, rhs in zip(previous["frames"], p["frames"], strict=True):
        require(
            all(
                lhs[k] == rhs[k]
                for k in (
                    "category",
                    "object",
                    "nodes",
                    "length",
                    "physical_width_m",
                    "physical_depth_m",
                )
            ),
            "Frame inventory changed",
        )
    del previous
    folders = rd.design_folders(case, model)
    require(len(folders) == 49, "Require complete ULS and SLS actions")
    hashes = []
    from components.nbc105.linear_foundation_combinations import (
        MEMBER_ACTIONS,
        MEMBER_ENVELOPES,
    )

    for key, folder in sorted(folders.items()):
        f = folder / "Linear_Combination_Source.json"
        data = ck.read(f)
        require(
            data["model_sha256"] == model
            and data["config_sha256"] == receipt["config"]
            and data["wall_concrete"] == "BESIDE_PLATE",
            "Combination provenance",
        )
        if key.startswith("MRSM"):
            modal = data["modal"]
            require(
                min(modal["mass_percent"].values()) >= 90
                and modal["modes_recovered"] == modal["modes"],
                "Insufficient modal basis",
            )
        file = folder / (MEMBER_ENVELOPES if key.startswith("MRSM") else MEMBER_ACTIONS)
        hashes.append(
            {
                "layout": layout,
                "combination": key,
                "model_sha256": model,
                "config_sha256": receipt["config"],
                "source_sha256": sha(f),
                "frame_sha256": sha(file),
                "cage_sha256": sha(section),
            }
        )
    a = rd.Actions(folders)
    loc = rd.member_places(p, a)
    hosts = set(ck.trial_hosts(case, model, p["config_sha256"], cfg))
    require(
        len(hosts) == receipt["FVD"]
        and set(loc)
        == {i for i, r in enumerate(p["frames"]) if str(r["object"]) not in hosts},
        "Frame or device map",
    )
    require(
        len(set(a.names)) == len(a.names) == 25,
        "Expected 25 combinations after signed pairing",
    )
    a.pulls = rd.brace_pulls(p, loc)
    require(len(a.pulls) * 2 == receipt["CHS"], "Inverted V geometry")
    a.adjacent = {}
    return ck, p, a, loc, detail, hashes


def change(rc, r, top, bottom, dia, width, depth):
    """Single-layer candidate at zero axial force, with independent fit checks in mm."""
    edge = 41 + r["inward_mm"]
    for k, n in (("top", top), ("bottom", bottom)):
        face = rc.Face(n, dia, 1)
        require(
            (width - 2 * edge - n * dia) / (n - 1) >= max(25, dia)
            and r[k + "_extra_mm"] == 0,
            "Bar fit",
        )
        d = rc.effective_depth(depth, face, edge)
        require(
            rc.beam_minimum_ratio(45, 550) <= face.area / (width * d) <= 0.025,
            "Steel fraction",
        )
        r[k], r[k + "_outer"], r[k + "_effective_mm"] = [n, dia, 1], n, d
    r["width_mm"], r["depth_mm"] = width, depth
    r["side"] = list(rc.side_bars(width, depth))
    for face, other, key in (
        ("top", "bottom", "Mr_hogging_kNm"),
        ("bottom", "top", "Mr_sagging_kNm"),
    ):
        curve = rc.beam_curve(
            width, depth, rc.Face(*r[face]), rc.Face(*r[other]), edge, 45.0, 550.0
        )
        r[key] = float(rc.moment_capacity(curve, 0.0))


def revise(ck, detail, spec, nodes, trial):
    from copy import deepcopy

    d = deepcopy(detail)
    receivers = {r["beam"] for r in d["beams"] if "apex_node" in r}
    require(
        len(receivers) == 56
        and nodes.issubset({r.get("apex_node") for r in d["beams"]}),
        "Receiving beam count",
    )
    seen = set()
    for r in d["beams"]:
        k = r["beam"], r["zone"]
        h = r["hoops"]
        if k[0] in receivers:
            w, H, n, mid = spec
            if trial in ("E", "F") and k in {
                ("287", "END"),
                ("295", "START"),
                ("321", "END"),
                ("331", "START"),
            }:
                n = 9
            change(ck.rc, r, n, mid if k[1] == "MIDDLE" else n, 40, w, H)
            h.update(legs=8, hoop_mm=16.0, spacing_mm=75.0)
        elif (
            trial in ("E", "F")
            and k[0] in ("317", "327", "536", "541")
            and k[1] == "MIDDLE"
        ):
            h["spacing_mm"] = min(h["spacing_mm"], 200)
        elif k in LOCAL:
            seen.add(k)
            n, dia = LOCAL[k]
            change(ck.rc, r, n, n, dia, r["width_mm"], r["depth_mm"])
            h["spacing_mm"] = min(h["spacing_mm"], 75)
        elif k[1] == "MIDDLE" and k[0] in {v[0] for v in LOCAL}:
            h["spacing_mm"] = min(
                h["spacing_mm"], 250 if k[0] in ("298", "306") else 175
            )
    require(seen == set(LOCAL), "Missing wall ends")
    return d


def label(name):
    return "Gravity" if name == "ULS_GRAVITY" else " ".join(name.split("_")[:2])


def evaluate(out, layout, folder, trials=tuple(TRIALS)):
    """Read a single settled set of member forces, compare a common reinforcement schedule."""
    guard()
    require(
        layout in [f"M{i}" for i in range(7)] and not folder.exists(),
        "Invalid or previously checked job",
    )
    ck, p, a, loc, detail, inputs_used = inputs(out, layout)
    import numpy as np

    rows, peaks, schedule, flags = [], [], [], []
    braces = ck.rd.design_braces(p, a, loc)
    require(len(braces) == len(a.pulls) * 2, "CHS inventory")
    for trial in trials:
        guard()
        if trial in ("G36", "H36"):
            # Isolated detailing alternatives. Preserve the original seven-profile
            # receipt schema and default run set in TRIALS.
            from tools.preview50_sizing.routing import variant

            d = variant(ck, revise(ck, detail, TRIALS["F"], set(a.pulls), "F"), trial)
        else:
            spec = TRIALS[trial]
            d = revise(ck, detail, spec, set(a.pulls), trial) if spec else detail
        b, u = ck.beams(p, a, loc, d)
        c, j, v = ck.columns(p, a, loc, d)
        require(np.isfinite(u).all() and np.isfinite(v).all(), "Non-finite forces")
        for r in b:
            r["governing"] = max(r["strength_use"], r["pitch_use"])
        for r in c:
            r["governing"] = max(r["strength_use"], r["supplemental"])
        joints = [z for z in j if not z["roof"]]
        for group in dict.fromkeys(map(label, a.names)):
            indices = [i for i, name in enumerate(a.names) if label(name) == group]

            def peak(
                item,
                check,
                result,
                locations,
                *,
                indices=indices,
                trial=trial,
                group=group,
            ):
                idx, k = np.unravel_index(
                    result[indices].argmax(), (len(indices), len(locations))
                )
                val = result[indices[idx], k]
                require(math.isfinite(val) and val >= 0, "Invalid use")
                peaks.append(
                    {
                        "layout": layout,
                        "trial": trial,
                        "method": group,
                        "member": item,
                        "check": check,
                        "ratio": val,
                        "location": locations[k],
                        "case": a.names[indices[idx]],
                        "above": int((result[indices].max(axis=0) > 1).sum()),
                        "count": len(locations),
                    }
                )

            peak(
                "Beam",
                "Flexure and torsion",
                u,
                [f"{r['beam']} {r['zone']} at {r['z_m']:g} m" for r in b],
            )
            peak(
                "Column", "P-M-M", v, [f"{r['column']} floor {r['storey']}" for r in c]
            )
            if braces:
                for sign, key, check in (
                    (1, "yield_kN", "Tension"),
                    (-1, "buckling_kN", "Compression"),
                ):
                    at = [loc[r["segment"]] for r in braces]
                    ratios = np.maximum(
                        (
                            sign * a.frame_g[:, at][:, :, :, 0]
                            + abs(a.frame_e[:, at][:, :, :, 0])
                        ).max(axis=2),
                        0,
                    )
                    peak(
                        "Brace",
                        check,
                        ratios / np.array([r[key] for r in braces]),
                        [r["brace"] for r in braces],
                    )

        def emit(member, check, rs, ratio, where, strict=False, *, trial=trial):
            vals = [float(ratio(z)) for z in rs]
            require(all(math.isfinite(x) for x in vals), "Invalid check")
            i = int(np.argmax(vals))
            invalid = [
                k for k, val in enumerate(vals) if val > 1 or (strict and val >= 1)
            ]
            for k in invalid:
                flags.append(
                    {
                        "layout": layout,
                        "trial": trial,
                        "member": member,
                        "check": check,
                        "ratio": vals[k],
                        "location": where(rs[k]),
                    }
                )
            rows.append(
                {
                    "layout": layout,
                    "trial": trial,
                    "member": member,
                    "check": check,
                    "ratio": vals[i],
                    "location": where(rs[i]),
                    "above": len(invalid),
                    "count": len(rs),
                }
            )

        for key, desc, div in [
            ("moment_use", "Flexure and torsion", 1),
            ("mechanism", "Apex mechanism", 1),
            ("tau_MPa", "Shear and torsion stress", 4),
            ("links", "Links", 1),
            ("outer", "Outer legs", 1),
            ("pitch_use", "Link spacing", 1),
        ]:
            members = (
                [r for r in b if r["unbalance_kN"] and r["zone"] == "MIDDLE"]
                if key == "mechanism"
                else b
            )
            if members:
                emit(
                    "Beam",
                    desc,
                    members,
                    lambda r, key=key, div=div: r[key] / div,
                    lambda r: f"{r['beam']} {r['zone']} at {r['z_m']:g} m",
                )
        for key, desc in [
            ("PM", "P-M-M"),
            ("strength_use", "Governing strength"),
            ("supplemental", "Supplementary torsion"),
        ]:
            emit(
                "Column",
                desc,
                c,
                lambda r, key=key: r[key],
                lambda r: f"{r['column']} floor {r['storey']}",
            )
        emit(
            "Joint",
            "SCWB required / available",
            joints,
            lambda r: 1.2 / r["ratio"],
            lambda r: f"{r['node']} {r['axis']} floor {r['storey']}",
            True,
        )
        emit(
            "Joint",
            "Joint links",
            j,
            lambda r: r["link_use"],
            lambda r: f"{r['node']} {r['axis']} floor {r['storey']}",
        )
        if braces:
            emit(
                "Brace",
                "Axial strength",
                braces,
                lambda r: r["use"],
                lambda r: r["brace"],
            )
        rewritten = [
            r for r, old in zip(d["beams"], detail["beams"], strict=True) if old != r
        ]
        for r in rewritten:
            schedule.append(
                dict(
                    layout=layout,
                    trial=trial,
                    beam=r["beam"],
                    zone=r["zone"],
                    level_m=r["z_m"],
                    b_mm=r["width_mm"],
                    h_mm=r["depth_mm"],
                    top_n=r["top"][0],
                    top_mm=r["top"][1],
                    bottom_n=r["bottom"][0],
                    bottom_mm=r["bottom"][1],
                    inward_mm=r["inward_mm"],
                    **r["hoops"],
                )
            )
        print(
            layout,
            trial,
            "beam",
            round(max(r["strength_use"] for r in b), 5),
            "SCWB",
            round(min(r["ratio"] for r in joints), 5),
            "exceedances",
            sum(x["above"] for x in rows if x["trial"] == trial),
            flush=True,
        )
    folder.mkdir(parents=True)
    for name, items in (
        ("Inputs", inputs_used),
        ("Peaks", peaks),
        ("Checks", rows),
        ("Schedule", schedule),
        ("Flags", flags),
    ):
        if items:
            save(folder / (name + ".csv"), items)
    save(
        folder / "Done.csv",
        [
            {"layout": layout, "file": f.name, "sha256": sha(f)}
            for f in sorted(folder.glob("*.csv"))
        ],
    )


if __name__ == "__main__":
    import argparse

    if not __debug__:
        raise RuntimeError("Enable validation assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--outputs", type=Path, default=ROOT.parent / "outputs")
    parser.add_argument("--layouts", nargs="+", required=True)
    parser.add_argument(
        "--trials", nargs="+", choices=tuple(TRIALS), default=list(TRIALS)
    )
    args = parser.parse_args()
    require(len(set(args.trials)) == len(args.trials), "Duplicate trial")
    require(len(set(args.layouts)) == len(args.layouts), "Duplicate job")
    for layout in args.layouts:
        evaluate(args.outputs, layout, args.destination / layout, args.trials)
