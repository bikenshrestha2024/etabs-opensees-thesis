"""Test XY and YX reversals on selected wall piers, with every accepted substep."""

import os
import multiprocessing as mp
import csv
import sys
import json
import argparse
import math
from pathlib import Path
from hashlib import sha256

ROOF = ((25, True, 19520), (25, "centre", 19133), (25, False, 18985))
TRANSFER = ((2, "centre", 215), (15, True, 4008))
GROSS_FORCE_KN = 1e5


def select_cuts(shared, nodes):
    selected = SHARED if shared else tuple(reversed(CASES))
    if nodes is None:
        return selected
    choices = selected + TRANSFER if shared else selected + ROOF
    if (
        not nodes
        or len(set(nodes)) != len(nodes)
        or not set(nodes) <= {c[2] for c in choices}
    ):
        raise ValueError("Select distinct monitors from the requested building")
    return tuple(c for c in choices if c[2] in nodes)


SHARED = (
    (1, True, 14718),
    (1, "centre", 18663),
    (1, "centre", 18660),
    (4, True, 18937),
)
CASES = (
    (1, True, 14749),
    (1, "centre", 19364),
    (3, "centre", 19352),
    (15, True, 19579),
)


def run_one(
    h,
    pier,
    dyn,
    control,
    study,
    level,
    side,
    node,
    end,
    split,
    fit,
    trbdf2=False,
    repeat=None,
):
    folder = (
        study
        / "Load_Path"
        / ("TRBDF2" if trbdf2 else "Matrix" if fit in {"core", "web"} else "Jambs")
    )
    if repeat is not None:
        folder = folder / f"Independent_{repeat}"
    folder.mkdir(exist_ok=True)
    prefix = folder / f"{node}_{fit}_{split}_{round(end * 10**7)}"
    if prefix.with_suffix(".csv").exists() or prefix.with_suffix(".json").exists():
        raise FileExistsError(prefix)
    shared = node in {x[2] for x in SHARED + TRANSFER}
    component = 1 if node == 4008 else 2 if shared else 0
    axis = "XYZ"[component]
    case = "Load_Path/SharedPair/XY" if shared else "YX"
    data = dyn.inputs(h, pier, study, case, level, side, end, committed=True)
    incident = {data.tags[k] for k in data.tags if node in k}
    if (
        node not in data.xyz
        or node in data.base
        or node in data.top
        or len(incident)
        != (4 if node in {14718, 14749, 18663, 18937, 4008, 18985} else 2)
    ):
        raise ValueError("Expected a free node on a jamb or corner")
    env, changed, files = control.prepare(h, study, fit)
    try:
        rows, failed = dyn.replay(
            env,
            pier,
            data,
            None,
            True,
            node,
            split=split,
            component=component,
            trbdf2=trbdf2,
            gross_force_kN=GROSS_FORCE_KN,
        )
    finally:
        h.ops.wipe()
    if (
        not rows
        or len(changed) != {"original": 0, "both": 41, "web": 1, "core": 40}[fit]
    ):
        raise ValueError("Missing wall actions or law coverage")
    if not all(math.isfinite(x) for r in rows for x in r):
        raise ValueError("Nonfinite cut response")
    reached = rows[-1][0]
    columns = [
        "time_s",
        "dt_s",
        "imposed_error",
        "iterations",
        "rhs",
        "free_kN",
        "free_kNm",
        f"watch_{axis}_kN",
        f"watch_U{axis}_m",
        "base_X_kN",
        "base_Y_kN",
        "base_Z_kN",
    ]
    peaks = {k: max((r[i] for r in rows), key=abs) for i, k in enumerate(columns)}
    path = prefix.with_suffix(".csv")
    with path.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)
    watch = columns[7]
    result = dict(
        case=case,
        integrator="TRBDF2" if trbdf2 else "Newmark",
        watch=watch,
        node=node,
        level=level,
        model=data.model,
        motion=data.input_sha256,
        fit=fit,
        changes=len(changed),
        inputs=files,
        split=split,
        end=end,
        accepted=reached,
        retries=len(failed),
        incident=sorted(incident),
        peak=peaks,
        peak_time=max(rows, key=lambda r: abs(r[7]))[0],
        repeat=repeat,
        gross_force_guard=peaks["free_kN"] > GROSS_FORCE_KN,
        unreliable=peaks["free_kN"] > GROSS_FORCE_KN or abs(end - reached) > 1e-8,
        csv_sha256=sha256(path.read_bytes()).hexdigest(),
    )
    with prefix.with_suffix(".json").open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    if repeat == 2:
        first = folder.parent / "Independent_1" / prefix.with_suffix(".json").name
        if first.exists():
            print(
                "Repeat check",
                prefix.name,
                compare_runs(first, prefix.with_suffix(".json")),
                flush=True,
            )
    print(
        prefix.name,
        reached,
        len(failed),
        peaks["free_kN"],
        peaks[watch],
        result["peak_time"],
        flush=True,
    )


def compare_runs(first, second):
    """Require matching inputs and compare complete native histories, including cutbacks."""
    metadata = []
    histories = []
    for index, path in enumerate((first, second), 1):
        data = json.loads(path.read_bytes())
        payload = path.with_suffix(".csv").read_bytes()
        if data["repeat"] != index or sha256(payload).hexdigest() != data["csv_sha256"]:
            raise ValueError("Wrong repetition or changed cut history")
        rows = list(csv.reader(payload.decode("utf8").splitlines()))
        if len(rows) < 2 or rows[0][0] != "time_s":
            raise ValueError("No cut observations")
        clock = 0.0
        for row in rows[1:]:
            vals = list(map(float, row))
            if (
                len(row) != len(rows[0])
                or not all(map(math.isfinite, vals))
                or vals[0] <= clock
                or abs(vals[0] - clock - vals[1]) > 1e-9
            ):
                raise ValueError("Broken cut history")
            clock = vals[0]
        if not math.isfinite(data["accepted"]) or abs(clock - data["accepted"]) > 1e-9:
            raise ValueError("Endpoint mismatch")
        metadata.append(data)
        histories.append(rows)
    a, b = metadata
    keys = (
        "case",
        "integrator",
        "watch",
        "node",
        "level",
        "incident",
        "motion",
        "model",
        "fit",
        "inputs",
        "changes",
        "split",
        "end",
    )
    if any(a[k] != b[k] for k in keys) or histories[0][0] != histories[1][0]:
        raise ValueError("Cut inputs differ")
    shared = 0.0
    for left, right in zip(histories[0][1:], histories[1][1:]):
        if left != right:
            break
        shared = float(left[0])
    same = histories[0] == histories[1] and a["retries"] == b["retries"]
    complete = all(
        not x["unreliable"]
        and not x["gross_force_guard"]
        and abs(x["accepted"] - x["end"]) < 1e-8
        for x in metadata
    )
    return dict(
        repeatable=same,
        complete=complete,
        last_identical_s=shared,
        retries=[x["retries"] for x in metadata],
        accepted=[x["accepted"] for x in metadata],
    )


def worker(a, level, side, node, split, fit):
    import psutil

    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    sys.path.insert(0, str(Path.cwd()))
    if a.shared_xy:
        sys.path.insert(0, str(Path("RevisionDriver").resolve()))
        import history as h
    else:
        import edge_history as h
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m6_pier as pier
    import m6_pier_dynamic as dyn
    import m6_peak_control as control

    study = Path.cwd() / "M6_Edge_Kobe"

    if (
        psutil.virtual_memory().available < 2**31
        or proc.memory_info().peak_wset > 2**30
    ):
        raise RuntimeError("Wall test memory limit")
    run_one(
        h,
        pier,
        dyn,
        control,
        study,
        level,
        side,
        node,
        a.end,
        split,
        fit,
        a.trbdf2,
        a.repeat,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("end", type=float)
    parser.add_argument(
        "--nodes",
        nargs="+",
        type=int,
        choices=[c[2] for c in CASES + SHARED + ROOF + TRANSFER],
    )
    parser.add_argument("--shared-xy", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--trbdf2", action="store_true")
    group.add_argument(
        "--matrix", action="store_true", help="Change one concrete region at a time"
    )
    parser.add_argument(
        "--repeat",
        type=int,
        choices=(1, 2),
        help="Write an independent comparison without replacing original evidence",
    )
    a = parser.parse_args()
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    selected = select_cuts(a.shared_xy, a.nodes)
    ctx = mp.get_context("spawn")
    variants = (
        ("original",)
        if a.trbdf2
        else ("core", "web")
        if a.matrix
        else ("original", "both")
    )
    for level, side, node in selected:
        for split in (1, 2):
            for fit in variants:
                # A wipe alone did not give repeatable local wall histories in one batch.
                proc = ctx.Process(
                    target=worker, args=(a, level, side, node, split, fit)
                )
                proc.start()
                proc.join()
                if proc.exitcode:
                    raise RuntimeError(
                        f"Wall test {node} {split} {fit} failed with {proc.exitcode}"
                    )
                proc.close()


if __name__ == "__main__":
    main()
