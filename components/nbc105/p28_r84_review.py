"""Compare R84 and R90 over matching recorded prefixes. Never starts a solver.
[REF docs/source/components/nbc105/p28_r84_review.py.md]
"""

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np

from components.nbc105 import p28_history as history
from components.nbc105 import p28_leg as leg
from components.nbc105.p28_linear import (
    FRAME_SOLVER_TAG_BASE,
    NAMES,
    require,
    sha256_file,
)
from components.nbc105.p28_run_index import classify, read
from components.nbc105.p28_window_check import steel
from components.nonlinear_time_history import member_histories as mh
from components.nonlinear_time_history.damped_outrigger import analysis_clock


def motion_key(card):
    """Compare the complete requested plan including orientation, scale policy and record start. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    records = sorted(card["records"], key=lambda row: row["component"])
    require([r["component"] for r in records] == ["A", "B"], "bad pair")
    payload = json.dumps([card["plan"], records], sort_keys=True, allow_nan=False)
    return sha256(payload.encode()).hexdigest()


def clock(card, cfg):
    """A requested zero produces a null solver duration for the longer record. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    p = card["plan"]
    dt, _, end, full = analysis_clock(
        *card["records"], p["duration_s"], p["dt_s"], p["start_s"]
    )
    require(
        math.isclose(dt, cfg["dt_s"])
        and (
            cfg["duration_s"] is None
            if end >= full - 1e-9
            else math.isclose(cfg["duration_s"], end)
        ),
        "different solver clock",
    )
    return end


def bar_map(beams):
    """Apex and R84 split several MIDDLE zones, so use actual segment assignments. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    result = {}
    for b in beams:
        for segment in b["segments"]:
            tag = FRAME_SOLVER_TAG_BASE + segment
            require(tag not in result, "repeated segment")
            result[tag] = (
                b["beam"],
                b["top"],
                b["bottom"],
                *(b["hoops"][key] for key in ("hoop_mm", "spacing_mm", "legs")),
            )
    return result


def series(path):
    """Read only fully written rows of a live recorder. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    raw = path.read_bytes()
    require(b"\n" in raw, "missing header")
    lines = raw.rsplit(b"\n", 1)[0].decode("utf-8-sig").splitlines()
    names = next(csv.reader(lines[:1]))
    require(
        len(set(names)) == len(names) and names[0] == "time_s" and len(lines) > 1,
        "unexpected recorder",
    )
    values = np.loadtxt(lines[1:], delimiter=",", ndmin=2)
    require(
        values.shape[1] == len(names)
        and np.isfinite(values).all()
        and values[0, 0] == 0
        and np.all(np.diff(values[:, 0]) > 0),
        "invalid time series",
    )
    return names, values


def common_count(left, right):
    """Find the common prefix of compatible recorded steps. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    count = min(len(left), len(right))
    require(
        count >= 2
        and left[0] == right[0] == 0
        and np.all(np.diff(left[:count]) > 0)
        and np.all(np.diff(right[:count]) > 0)
        and np.allclose(left[:count], right[:count], atol=1e-6, rtol=0),
        "unequal steps",
    )
    return count


def endpoint(values, elapsed):
    """CSV times are doubles and binary member times are single precision. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    # At e.g. 100 s float32 rounding can exceed 1 microsecond. Accept half a
    # float32 spacing to compare the same clock, never round to another step.
    eps = max(1e-6, 0.5 * float(np.spacing(np.float32(elapsed))) + 1e-9)
    n = int(np.searchsorted(values, float(elapsed) + eps, side="right"))
    require(
        n > 0 and abs(float(values[n - 1]) - float(elapsed)) <= eps,
        "unmatched endpoint",
    )
    return n


def peak(signals, channel, members, time):
    """Locate the largest observed channel response and its time. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    i, j = np.unravel_index(np.abs(signals[channel]).argmax(), signals[channel].shape)
    return {
        "member": members[j],
        "t_s": float(time[i]),
        **{k: float(v[i, j]) for k, v in signals.items()},
    }


def completed(folder, card, through, design):
    # p28_history.review also calculates sensitivities from R90 geometry only.
    # Reuse its gate and member readers here with the actual run design for each rib.
    """Check recorded duration against the completion receipt. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    kind, summary = classify(folder, card)
    receipt = read(folder / "Completed.json")
    plan = card["plan"]
    gate = summary["completion_gate"]
    run = history.result_book.load_run(folder)
    require(
        kind in ("FULL", "WINDOW")
        and all(receipt[k] == plan[k] for k in ("event", "orientation", "limit_state"))
        and math.isclose(plan["start_s"], summary["record_start_s"])
        and len(run["time"]) == gate["accepted_states"]
        and math.isclose(run["time"][-1], gate["achieved_time_s"])
        and math.isclose(gate["achieved_time_s"], through, abs_tol=1e-6),
        "inconsistent completion",
    )
    _, flags = history.envelope(history.demands.member_rows(run, design))
    return {
        "status": kind,
        "main_over": sum(not r["side"] for r in flags),
        "side_over": sum(r["side"] for r in flags),
        "receipt": sha256_file(folder / "Completed.json"),
    }


def snapshot(folder, case, study, info):
    """Read a saved run and its model and design identifiers. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    card = read(folder / "Inputs.json")
    p = card["plan"]
    require(
        card["model_sha256"] == case.model_sha256
        and card["config_sha256"] == case.config_sha256
        and card["layout"] == case.root.name
        and p["orientation"] in ("XY", "YX")
        and p["level"] == "NONLINEAR_RC",
        "wrong case",
    )
    info.update(
        event=p["event"],
        orientation=p["orientation"],
        state=p["limit_state"],
        requested_s=p["duration_s"],
        start_s=p["start_s"],
        fingerprint=motion_key(card),
    )
    if (folder / "Failed.json").exists():
        info["status"] = "FAILED"
        return
    cfg = read(folder / "Nonlinear_RC_Config.json")
    loc = folder / "NONLINEAR_RC" / p["orientation"]
    design = read(folder / "Reinforcement_Design.json")
    require(
        cfg["expected_model_sha256"] == case.model_sha256 == design["model_sha256"]
        and sha256_file(folder / "Reinforcement_Design.json")
        == cfg["expected_reinforcement_sha256"]
        and sha256_file(folder / "Wall_Boundary_Zones.json")
        == cfg["expected_boundary_sha256"]
        and cfg["pair_id"] == p["event"]
        and cfg["orientations"] == [p["orientation"]]
        and cfg["limit_state"] == p["limit_state"]
        and math.isclose(cfg["record_start_s"], p["start_s"]),
        "source mismatch",
    )
    pair = {
        v["component"]: v["source_sha256"]
        for v in card["records"]
        if v["event"] == p["event"]
    }
    for component, axis in zip("AB", p["orientation"].lower(), strict=True):
        require(
            sha256_file(Path(cfg[axis + "_path"])) == pair[component],
            "unverified accelerogram",
        )
    data = read(loc / "Transient_Performance.json")
    through = float(data["physical_time_s"])
    require(
        0 <= through <= data["target_time_s"] + 1e-6
        and data["target_time_s"] > 0
        and math.isclose(data["target_time_s"], clock(card, cfg)),
        "unverified duration",
    )
    info.update(
        through_s=through,
        target_s=data["target_time_s"],
        steps=data["intervals"],
        scale=cfg["scale"],
        solver=cfg["transient_system"],
        design_sha256=cfg["expected_reinforcement_sha256"],
        status="NO_COMPLETION",
        performance_utc=datetime.fromtimestamp(
            (loc / "Transient_Performance.json").stat().st_mtime, timezone.utc
        ).isoformat(timespec="seconds"),
    )
    if (folder / "Completed.json").is_file():
        info.update(completed(folder, card, through, design))
    supports = read(loc / "NLTHA_Active_Foundation_Supports.json")
    require(
        supports["selected_case"] == "PHYSICAL_32"
        and supports["active_count"] == len(set(supports["active_tags"])) == 32,
        "wrong supports",
    )
    require(
        len(design["walls"]) == 225
        and all(w["plate_mm"] == 28 for w in design["walls"]),
        "wall section",
    )
    nlegs = sum(
        bool(f["properties"].get("ribs_m"))
        for f in case.payload["frames"]
        if f["category"] == "BRACE"
    )
    if nlegs:
        legs = read(loc / "Buckling_Braces.json")["braces"]
        size = [0.084, 0.015] if study == "R84" else [0.09, 0.014]
        require(
            len(legs) == len({r["source"] for r in legs}) == nlegs
            and all(r["ribs_m"] == size for r in legs),
            "wrong ribs",
        )
    mem = mh.SavedHistories(loc)
    end = np.searchsorted(mem.time, np.float32(through + 1e-6), side="right")
    require(
        end >= 2
        and mem.time[0] == 0
        and np.all(np.diff(mem.time[:end]) > 0)
        and all(
            np.isfinite(mem.data[i : min(i + 128, end)]).all()
            for i in range(0, end, 128)
        ),
        "bad member history",
    )
    bars = bar_map(design["beams"])
    tags = next(g["tags"] for g in mem.index["groups"] if g["category"] == "BEAM")
    require(
        len(tags) == len(set(tags)) == len(bars) == 3300
        and [bars[tag][0] for tag in tags] == mem.group("BEAM")[0],
        "unmatched beam tags",
    )
    info.update(
        sample_s=float(mem.time[end - 1]),
        samples=int(end),
        sample_hash=sha256(mem.data[:end]).hexdigest(),
    )
    return {
        "info": info,
        "mem": mem,
        "bars": bars,
        "loc": loc,
        "nlegs": nlegs,
        "clear": {
            str(r["brace"]): 1000 * r["effective_length_m"] for r in design["braces"]
        },
        "length": {w["pier"]: w["length_mm"] for w in design["walls"]},
        "brace": series(loc / "Brace_History.csv") if nlegs else None,
        "drift": series(loc / "Building_Nonlinear_history.csv"),
        "rc": {k: design[k] for k in ("columns", "coupling_beams", "walls")},
        "cfg": {
            k: v
            for k, v in cfg.items()
            if k
            not in (
                "model_folder",
                "output_dir",
                "reinforcement_design",
                "wall_boundary_manifest",
                "expected_model_sha256",
                "expected_boundary_sha256",
                "expected_reinforcement_sha256",
                "coupling_beam_demand_sha256",
                "x_path",
                "y_path",
            )
        },
        "coupling_input": cfg.get("coupling_beam_demand_sha256"),
    }


def traces(snapshots):
    """Use only a shared prefix, preserving the native time grids and concurrent components. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    first, last = snapshots[0], snapshots[-1]
    grids = [s["mem"].time[: s["info"]["samples"]] for s in snapshots]
    count = common_count(grids[0], grids[-1])
    time = grids[0][:count]
    paired = {}
    for family in ("drift", "brace"):
        if first[family] is None and last[family] is None:
            continue
        a, b = first[family], last[family]
        require(a[0] == b[0], "unmatched recorder headings")
        paired[family] = common_count(a[1][:, 0], b[1][:, 0])
        last_common = min(
            time[-1], a[1][paired[family] - 1, 0], b[1][paired[family] - 1, 0]
        )
        count = int(np.searchsorted(time, np.float32(last_common + 1e-6), side="right"))
        time = time[:count]
    require(count >= 2, "no usable common samples")
    output = []
    for snap in snapshots:
        mem = snap["mem"]
        totals = {}
        for category, prefix, fields, channel in (
            ("BEAM", "beam", ("N", "VY", "VZ", "T"), "shear_kN"),
            ("COLUMN", "column", ("N", "VY", "VZ", "T"), "shear_kN"),
            ("PIER", "pier", ("V_kN", "V_PLATE_kN", "N_kN", "M_kNm"), "V_kN"),
            ("PIER", "plate", ("V_kN", "V_PLATE_kN", "N_kN", "M_kNm"), "V_PLATE_kN"),
            ("COUPLING BEAM", "coupling", ("V_kN", "N_kN", "slip_m"), "V_kN"),
        ):
            members, channels, data = mem.group(category)
            signals = {k: data[:count, :, channels.index(k)] for k in fields}
            if channel == "shear_kN":
                signals[channel] = np.hypot(signals["VY"].astype(float), signals["VZ"])
                tags = next(
                    g["tags"] for g in mem.index["groups"] if g["category"] == category
                )
                members = [f"{m} / tag {t}" for m, t in zip(members, tags, strict=True)]
            require(
                len(set(members))
                == len(members)
                == {"BEAM": 3300, "COLUMN": 450, "PIER": 375, "COUPLING BEAM": 100}[
                    category
                ],
                "missing members",
            )
            totals.update(
                {
                    prefix + "_" + k: v
                    for k, v in peak(signals, channel, members, time).items()
                }
            )
        members, channels, values = mem.group("PIER")
        strength = np.array(
            [
                steel(snap["length"][m.split("@")[0]], 28, 1, 1)["whole_use"]
                for m in members
            ]
        )
        for key, k in (("whole", "V_kN"), ("steel_share", "V_PLATE_kN")):
            use = strength * np.abs(values[:count, :, channels.index(k)])
            i, j = np.unravel_index(use.argmax(), use.shape)
            totals.update(
                {
                    key + "_use": float(use[i, j]),
                    key + "_governing": members[j],
                    key + "_s": float(time[i]),
                }
            )
        for family in paired:
            header, values = snap[family]
            n = endpoint(values[: paired[family], 0], time[-1])
            if family == "drift":
                for axis in "XY":
                    ids = [
                        header.index(f"Storey_{k}_drift_{axis}") for k in range(1, 26)
                    ]
                    totals["drift_" + axis + "_pct"] = (
                        float(np.abs(values[:n, ids]).max()) * 100
                    )
            else:
                ids = [v for v in header if v.endswith("_extension_m")]
                require(len(ids) == snap["nlegs"], "missing extensions")
                v = values[:n, [header.index(k) for k in ids]]
                rib = "R84" if snap["info"]["study"] == "R84" else "R90"
                movements = [
                    leg.deformation(
                        rib,
                        snap["clear"][name[1:].split("_")[0]],
                        -1000 * float(v[:, col].min()),
                        1000 * float(v[:, col].max()),
                    )
                    for col, name in enumerate(ids)
                ]
                for limit in (
                    "shortening_unrestrained",
                    "shortening_restrained",
                    "extension_unrestrained",
                    "extension_restrained",
                ):
                    idx = max(range(len(ids)), key=lambda k: movements[k][limit])
                    totals[limit] = movements[idx][limit]
                    totals[limit + "_member"] = ids[idx][1:].split("_")[0]
                i, j = np.unravel_index(v.argmin(), v.shape)
                totals.update(
                    brace=ids[j][1:].split("_")[0],
                    min_extension_mm=float(v[i, j]) * 1000,
                    brace_force_kN=values[
                        i, header.index(ids[j].replace("_extension_m", "_N_kN"))
                    ],
                    brace_t_s=values[i, 0],
                )
        output.append(totals)
    return float(time[-1]), output


def compare(reference, trial):
    """Compare a trial with its reference through their common time. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    before, after = reference["info"], trial["info"]
    require(
        before["fingerprint"] == after["fingerprint"]
        and before["layout"] == after["layout"]
        and reference["cfg"] == trial["cfg"],
        "incompatible runs",
    )
    require(reference["bars"].keys() == trial["bars"].keys(), "different beam tags")
    changed = [tag for tag, v in reference["bars"].items() if v != trial["bars"][tag]]
    through, result = traces([reference, trial])
    return {
        "layout": after["layout"],
        "event": after["event"],
        "orientation": after["orientation"],
        "start_s": after["start_s"],
        "status_ref": before["status"],
        "status_R84": after["status"],
        "state": after["state"],
        "reference": before["study"],
        "run_ref": before["run"],
        "run_R84": after["run"],
        "through_s": through,
        "beam_segments_changed": len(changed),
        "beam_members_changed": len({trial["bars"][tag][0] for tag in changed}),
        "other_RC_same": reference["rc"] == trial["rc"],
        "coupling_source_same": reference["coupling_input"] == trial["coupling_input"],
        "status": "SAMPLED COMPARISON ONLY",
        **{
            label + "_" + k: v
            for label, part in zip(("ref", "R84"), result, strict=True)
            for k, v in part.items()
        },
    }


def export(out, key, group, fields):
    """Write the captured study rows with a consistent header. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    keys = list(dict.fromkeys([*fields, *(k for row in group for k in row)]))
    dest = out / (key + ".csv")
    tmp = dest.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(group)
    tmp.replace(dest)


LINEAR_FOLDER = "20261226_131729_614288"


def _linear_review(study, inventory, out):
    """Check the independent R84 archive against the selected case identities before summarising it."""
    from collections import Counter

    from components.nbc105.p28_linear import rows, save, sha256_file

    folder = study / "Linear_review" / LINEAR_FOLDER
    if not folder.is_dir():
        return
    cards = {r["layout"]: r for r in inventory if r["study"] == "R84"}
    sources = rows(folder / "Sources.csv")
    direct = rows(folder / "Direct.csv")
    gravity = rows(folder / "Gravity.csv")

    def key(r):
        return r["layout"], r["state"], r["axis"]

    expected = {(n, s, a) for n in NAMES for s in ("ULS", "SLS") for a in "XY"}
    require(
        all(len(t) == 28 and set(map(key, t)) == expected for t in (sources, direct))
        and len(gravity) == 7
        and {r["layout"] for r in gravity} == set(NAMES),
        "incomplete R84 review",
    )
    for r in sources:
        require(
            all(r[k] == cards[r["layout"]][k] for k in ("model", "config")),
            "R84 linear source mismatch",
        )
    exp = {
        "beams": 1750,
        "joints": 900,
        "columns": 450,
        "walls": 225,
        "coupling_beams": 100,
    }
    ledger = []
    for i, n in enumerate(NAMES):
        g = next(v for v in gravity if v["layout"] == n)
        require(
            int(g["supports"]) == 32
            and abs(float(g["reaction_kN"]) - float(g["load_kN"])) < 0.05,
            "R84 gravity",
        )
        for method in ("ESM", "MRSM"):
            p = folder / (n + "_" + method + "_Checks.csv")
            data = rows(p)
            counts = Counter(
                {
                    **exp,
                    "braces": int(cards[n]["legs"]),
                    "beams": exp["beams"] + (0, 0, 0, 18, 18, 36, 36)[i],
                }
            )
            require(
                Counter(r["group"] for r in data) == counts
                and all(r["method"] == method and r["layout"] == n for r in data),
                "R84 force table",
            )
            ledger.append(
                {
                    "layout": n,
                    "method": method,
                    "model": cards[n]["model"],
                    "gravity_kN": g["reaction_kN"],
                    "entries": len(data),
                    "flagged": sum(r["check"] != "NO FLAG" for r in data),
                    "source_sha256": sha256_file(p),
                    "scope": "SAVED R84 MEMBER SCREEN",
                }
            )
    save(out / "Linear.csv", direct)
    save(out / "Linear_members.csv", ledger)


def build(root, out):
    """Read-only queue scan. Re-run to pick up later steps or receipts. [REF docs/source/components/nbc105/p28_r84_review.py.md]"""
    root = Path(root).resolve()
    out = Path(out).resolve()
    require(root.name == "Common480_SHS350x16_R90x14_P28", "R90 P28 study required")
    studies = {
        "R90": root,
        "Apex": root.with_name(root.name + "_Apex"),
        "R84": root.with_name(root.name.replace("R90x14", "R84x15")),
    }
    require(
        all(not out.is_relative_to(study) for study in studies.values()),
        "separate output folder required",
    )
    runs = []
    inventory = []
    matches = []
    responses = []
    for name in NAMES:
        attempts = []
        reference = leg.load_case(root / name)
        require(
            (reference.model_sha256, reference.config_sha256)
            == tuple(leg.PINS[name][:2]),
            "stale layout",
        )
        for label, study in studies.items():
            cards = sorted((study / name / leg.HISTORY).glob("*/Inputs.json"))
            if label == "Apex" and not cards:
                continue
            case = reference if label == "R90" else leg.load_case(study / name)
            identity = leg.inventory(reference, case, label)
            identity.update(rib=label if label != "Apex" else "R90")
            inventory.append(identity)
            for path in cards:
                info = {
                    "study": label,
                    "layout": name,
                    "run": path.parent.name,
                    "recorded_utc": datetime.now(timezone.utc).isoformat(
                        timespec="seconds"
                    ),
                    "status": "PENDING",
                    "acceptance": "OPEN",
                    "issue": "",
                }
                runs.append(info)
                try:
                    snap = snapshot(path.parent, case, label, info)
                    if snap is not None:
                        t, values = traces([snap])
                        responses.append(
                            {
                                "run": info["run"],
                                "study": label,
                                "layout": name,
                                "event": info["event"],
                                "orientation": info["orientation"],
                                "start_s": info["start_s"],
                                "state": info["state"],
                                "status": info["status"],
                                "through_s": t,
                                **values[0],
                            }
                        )
                        attempts.append(snap)
                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    IndexError,
                    OSError,
                    RuntimeError,
                    StopIteration,
                ) as exc:
                    info["status"] = (
                        "UNVERIFIED"
                        if (path.parent / "Completed.json").exists()
                        else "NO_COMPLETION"
                    )
                    info["issue"] = type(exc).__name__
                    if (
                        isinstance(exc, ValueError)
                        and len(str(exc)) < 70
                        and not any(x in str(exc) for x in (":", "/", "\\"))
                    ):
                        info["issue"] += " " + str(exc)
        for trial in attempts:
            if trial["info"]["study"] != "R84":
                continue
            for old in attempts:
                if (
                    old["info"]["study"] == "R84"
                    or old["info"]["fingerprint"] != trial["info"]["fingerprint"]
                ):
                    continue
                try:
                    matches.append(compare(old, trial))
                except ValueError as exc:
                    trial["info"]["issue"] += (
                        " unmatched " + old["info"]["study"] + " " + type(exc).__name__
                    )
    out.mkdir(parents=True, exist_ok=True)
    for key, group, fields in (
        ("Layouts", inventory, ("study", "layout")),
        ("Runs", runs, ("study", "layout", "run", "status")),
        ("Matched", matches, ("layout", "reference", "run_R84")),
        ("Sampled", responses, ("study", "layout", "run")),
    ):
        export(out, key, group, fields)
    _linear_review(studies["R84"], inventory, out)
    return runs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    for run in build(args.root, args.out):
        if run["study"] == "R84":
            print(
                run["layout"],
                run.get("event", ""),
                run["status"],
                run.get("through_s", ""),
                run["issue"],
            )
