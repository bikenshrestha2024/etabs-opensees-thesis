"""One fixed-instant acceleration change in the local roof cut. See m6_jump_trial.py.md."""

import argparse
import csv
import json
import math
import os
import sys
from itertools import pairwise
from pathlib import Path

if __package__:
    from . import m6_corner_trial as corner
    from . import m6_peak_control as source
else:
    import m6_corner_trial as corner
    import m6_peak_control as source

EVENT = 2.59
END = 2.65


def channels(nodes, predicted, free, mass):
    """Calculate the jump from the independent layer forces only, in m/s²."""
    result = {}
    for n, force in zip(nodes, predicted, strict=True):
        for j, f in zip((2, 3), force, strict=True):
            if (n, j) not in free:
                continue
            m = mass(n, j)
            if not (math.isfinite(f) and math.isfinite(m) and m > 0):
                raise ValueError("Expected a positive nodal mass and finite force")
            result[n, j] = -f / m
    if set(result) != {
        (4074, 3),
        (2434, 3),
        (4080, 2),
        (4080, 3),
        (4075, 2),
        (4075, 3),
    }:
        raise ValueError("Unexpected free channels")
    return result


def newmark(previous, current, dt):
    """Absolute kinematic errors for average acceleration on one free coordinate."""
    u0, v0, a0 = previous
    u, v, a = current
    return abs(u - u0 - dt * (v + v0) / 2), abs(v - v0 - dt * (a + a0) / 2)


def states(api, keys):
    return {k: (api.nodeDisp(*k), api.nodeVel(*k), api.nodeAccel(*k)) for k in keys}


def reactions(api, free):
    api.reactions("-dynamic")
    values = {key: api.nodeReaction(*key) for key in free}
    if not all(map(math.isfinite, values.values())):
        raise ValueError("Nonfinite reaction")
    return values


def adjust(api, model, data, evidence, expected, apply):
    """One event only. No constraint force, reaction or observed acceleration sets the jump."""
    panel = evidence["geometry"]
    tags = panel["nodes"]
    if list(api.eleNodes(106138)) != tags or any(
        math.dist(api.nodeCoord(n), p) > 1e-9
        for n, p in zip(tags, panel["coords"], strict=True)
    ):
        raise ValueError("Different wall panel")
    free = {
        (n, j)
        for n, mask in zip(model.nodes, model.mask, strict=True)
        for j, x in enumerate(mask, 1)
        if x
    }
    target = evidence["at_259"]["all_delta_forces_YZ_kN"]
    changes = channels(tags, target, free, api.nodeMass)
    for key in changes:
        n, j = key
        assigned = (
            data.top.masses.get(n, 0)
            + data.lower.masses.get(n, 0)
            + data.patch.masses.get(n, 0)
        )
        if not math.isclose(api.nodeMass(n, j), assigned) or api.nodeDOFs(n)[j - 1] < 0:
            raise ValueError("Unverified lumped mass or constrained channel")
    time = api.getTime()
    before = reactions(api, free)
    panel_before = source.record(api)
    fields = ("ex", "ey", "gamma", "sx_kPa", "sy_kPa", "tau_kPa")
    mismatch = {
        k: max(
            abs(s[k] - float(r[k])) for s, r in zip(panel_before, expected, strict=True)
        )
        for k in fields
    }
    moment = max(abs(v) for (_, j), v in before.items() if j > 3)
    if (
        abs(time - 1 - EVENT) > 1e-10
        or max(mismatch[k] for k in fields[:3]) > 2e-9
        or max(mismatch.values()) > 0.02
        or moment > 1e-6
    ):
        raise ValueError(f"Unexpected pre-event state {mismatch}, moment {moment}")
    keys = [(n, j) for n in model.nodes for j in range(1, 7)]
    initial = states(api, keys)
    for key, da in changes.items():
        api.setNodeAccel(*key, initial[key][2] + (da if apply else 0.0), "-commit")
    final = states(api, keys)
    for key, (u, v, a) in initial.items():
        if final[key] != (u, v, a + (changes.get(key, 0.0) if apply else 0.0)):
            raise ValueError("Unexpected node change")
    after = reactions(api, free)
    again = reactions(api, free)
    if (
        api.getTime() != time
        or panel_before != source.record(api)
        or max(abs(v - again[k]) for k, v in after.items()) > 1e-7
    ):
        raise ValueError("Changed clock, material response or repeated reaction")
    records = []
    for key, da in changes.items():
        mass = api.nodeMass(*key)
        change = final[key][2] - initial[key][2]
        if abs(after[key] - before[key] - mass * change) > 1e-7:
            raise ValueError("Reaction change differs from nodal inertia")
        records.append(
            {
                "node": key[0],
                "dof": key[1],
                "mass_t": mass,
                "prediction_kN": -mass * da,
                "a_before_m_s2": initial[key][2],
                "a_after_m_s2": final[key][2],
                "R_before_kN": before[key],
                "R_after_kN": after[key],
            }
        )
    other = max(
        (k for k in free if k[1] <= 3 and k not in changes), key=lambda k: abs(after[k])
    )
    event = {
        "time_s": time - 1,
        "channels": records,
        "source_mismatch": mismatch,
        "max_free_before_kN": max(abs(v) for (_, j), v in before.items() if j <= 3),
        "max_free_after_kN": max(abs(v) for (_, j), v in after.items() if j <= 3),
        "max_six_after_kN": max(abs(after[k]) for k in changes),
        "max_other_channel": list(other),
        "other_kN": after[other],
        "max_free_after_kNm": max(abs(v) for (_, j), v in after.items() if j > 3),
    }
    if event["max_six_after_kN"] > 1e-3 and apply:
        raise ValueError(f"Unresolved local event {records}")
    api.domainChange()
    return event, {k: final[k] for k in changes}


def replay(h, pier, data, evidence, expected, apply, guard):
    """Use the tight original cut protocol and stop at the short comparison window."""
    api = h.ops
    model = corner.build(h, pier, data, "slab")
    rows, rejects = [], []
    event = previous = None
    for k in range(1, len(data.times)):
        guard()
        stop = 1 + data.times[k - 1] + (data.times[k] - data.times[k - 1])
        if stop > 1 + END + 1e-9:
            break
        while stop - api.getTime() > 1e-10:
            start = api.getTime()
            dt = stop - start
            for retry in range(8):
                api.algorithm("NewtonLineSearch" if retry else "Newton")
                api.test("NormDispIncr", 1e-10, 48, 0)
                if api.analyze(1, dt) == 0:
                    break
                if abs(api.getTime() - start) > 1e-9:
                    raise ValueError("Failed rollback")
                rejects.append([start - 1, dt, retry])
                if len(rejects) >= 64:
                    return rows, event, rejects, "retry_budget"
                if retry:
                    dt /= 2
            else:
                return rows, event, rejects, "cutback_exhausted"
            row = corner.sample(api, data, model, k, dt)
            values = source.record(api)
            if previous is not None:
                now = states(api, previous)
                err = [newmark(previous[key], v, dt) for key, v in now.items()]
                event["restart_displacement_error_m"] = max(x for x, _ in err)
                event["restart_velocity_error_m_s"] = max(y for _, y in err)
                if max(map(max, err)) > 1e-8:
                    raise ValueError("Newmark did not use the requested state")
                previous = None
            row["r4074_z_kN"] = api.nodeReaction(4074, 3)
            row["a4080_y_m_s2"] = api.nodeAccel(4080, 2)
            row["gp4_tau_kPa"] = next(
                p["tau_kPa"] for p in values if p["gp"] == 4 and p["layer"] == 4
            )
            rows.append(row)
            if abs(row["time_s"] - EVENT) < 1e-9:
                event, previous = adjust(api, model, data, evidence, expected, apply)
    return rows, event, rejects, "window_end"


def compare_rows(jump, noop):
    """Require identical pre-adjustment outputs and compare only matching accepted clocks."""
    times = [float(x["time_s"]) for x in jump]
    if (
        times != [float(x["time_s"]) for x in noop]
        or EVENT not in times
        or times[-1] != END
        or any(b <= a for a, b in pairwise(times))
    ):
        raise ValueError("Unmatched or incomplete clock")
    prefix = times.index(EVENT) + 1
    if jump[:prefix] != noop[:prefix]:
        raise ValueError("Different history through event")
    result = {"matching_prefix_steps": prefix, "subsequent_s": times[prefix:]}
    for variant, data in (("jump", jump), ("noop", noop)):
        rest = data[prefix:]
        acc = [float(x["a4080_y_m_s2"]) for x in rest]
        peak = max(rest, key=lambda x: float(x["max_free_kN"]))
        result[variant] = {
            "a4080_y_m_s2": acc,
            "max_abs_a4080_y_m_s2": max(map(abs, acc)),
            "max_free_kN": float(peak["max_free_kN"]),
            "peak_time_s": float(peak["time_s"]),
        }
    return result


def compare(dest, attempt):
    """Read only the two receipts and CSV files. No model construction or solve."""
    rows, receipts, hashes = [], [], {}
    for variant in ("jump", "noop"):
        path = dest / f"{variant}_{attempt}.json"
        receipt = json.loads(path.read_bytes())
        history = path.with_suffix(".csv")
        if (
            receipt["variant"] != variant
            or receipt["status"] != "window_end"
            or source.digest(history) != receipt["csv_sha256"]
        ):
            raise ValueError("Invalid trial evidence")
        hashes[path.name] = source.digest(path)
        receipts.append(receipt)
        with history.open(newline="") as f:
            rows.append(list(csv.DictReader(f)))
    if any(
        receipts[0][k] != receipts[1][k]
        for k in ("version", "model", "replay_sha256", "rejections")
    ) or any(
        a[k] != b[k]
        for a, b in zip(
            receipts[0]["event"]["channels"],
            receipts[1]["event"]["channels"],
            strict=True,
        )
        for k in (
            "node",
            "dof",
            "prediction_kN",
            "mass_t",
            "a_before_m_s2",
            "R_before_kN",
        )
    ):
        raise ValueError("Different sources or event state")
    result = dict(inputs_sha256=hashes, **compare_rows(*rows))
    with (dest / f"compare_{attempt}.json").open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print(result)


def main(variant, attempt):
    study = Path.cwd() / "M6_Edge_Kobe"
    law = study / "Load_Path/Law"
    dest = law / "Jump"
    if variant == "compare":
        return compare(dest, attempt)
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    import psutil

    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    proc.cpu_affinity([proc.cpu_affinity()[-1]])

    def guard():
        if (
            psutil.virtual_memory().available < 1.5 * 2**30
            or proc.memory_info().peak_wset > 2**30
        ):
            raise RuntimeError("Memory guard")

    guard()
    sys.path.insert(0, str(Path.cwd()))
    import edge_history as h
    import m6_pier as pier
    import m6_pier_dynamic as dyn

    dest.mkdir(exist_ok=True)
    out = dest / f"{variant}_{attempt}"
    if any(dest.glob(out.name + ".*")):
        raise FileExistsError(out)
    witness = law / "Cyclic/Replay.json"
    evidence = h.read(witness)
    original = law / "Cuts/original_XY_1_1.layers.csv"
    if (
        not evidence["two_processes_equal"]
        or h.ops.version() != evidence["version"]
        or source.digest(original) != evidence["inputs_sha256"][original.name]
    ):
        raise ValueError("Changed replay evidence")
    with original.open(newline="") as f:
        expected = [r for r in csv.DictReader(f) if float(r["time_s"]) == EVENT]
    data = corner.load_case(h, pier, dyn, study)
    data.patch = corner.floor_patch(h, study / "XY_02")
    guard()
    if (
        data.top.model
        != evidence["inputs_sha256"]["OpenSees_Complete_Model_Data_V118.json"]
    ):
        raise ValueError("Changed model")
    try:
        rows, event, rejects, status = replay(
            h, pier, data, evidence, expected, variant == "jump", guard
        )
    finally:
        h.ops.wipe()
    if not rows or not event:
        raise ValueError(f"Event not reached: {status}")
    with out.with_suffix(".csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    receipt = {
        "variant": variant,
        "version": h.ops.version(),
        "model": data.top.model,
        "replay_sha256": source.digest(witness),
        "csv_sha256": source.digest(out.with_suffix(".csv")),
        "steps": len(rows),
        "accepted_s": rows[-1]["time_s"],
        "status": status,
        "rejections": rejects,
        "event": event,
        "peak_RSS_MiB": proc.memory_info().peak_wset / 2**20,
        "scope": "Single local acceleration discontinuity. No subsequent event corrections.",
    }
    with out.with_suffix(".json").open("x") as f:
        json.dump(receipt, f, indent=2, allow_nan=False)
    print(variant, status, rows[-1]["time_s"], event)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=("jump", "noop", "compare"))
    parser.add_argument("--attempt", type=int, default=1)
    options = parser.parse_args()
    main(options.variant, options.attempt)
