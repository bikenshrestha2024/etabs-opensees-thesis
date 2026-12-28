"""P28 brace end and plated wall interaction. [REF docs/validation/P28_JOINT.md]"""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from components.nbc105.p28_interaction import JOINT_TRIALS
from components.nbc105.p28_linear import STATES, require


def cases():
    """Yield every trial and layout of the joint study in running order. [REF docs/source/components/nbc105/p28_joint.py.md]"""
    for trial in JOINT_TRIALS:
        for name in (
            ("M1", "M6", "M3", "M5", "M4", "M0", "M2")
            if trial in ("B90P90", "B75P75")
            else ("M1", "M6")
        ):
            yield trial, name


def launch(batch, workers=2, stop=None):
    """Run the joint study cases in separate processes, one to four at a time. [REF docs/source/components/nbc105/p28_joint.py.md]"""
    batch = Path(batch).resolve()
    require(
        1 <= workers <= 4 and (batch / "site.json").is_file(),
        "Need signed baseline and site inputs",
    )
    root = batch.parents[2]
    folder = batch / "interaction"
    folder.mkdir(exist_ok=True)
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
        PYTHONUTF8="1",
    )

    def one(job):
        t, n, s = job
        key = f"{t}_{n}_{s}"
        marker = folder / (key + ".done")
        if marker.exists():
            return
        require(
            not (folder / t / f"{n}_{s}").exists(),
            f"Partial trial at {key}. Keep original and choose a new batch.",
        )
        if stop and stop.exists():
            raise RuntimeError("Stopped before " + key)
        print("Start", key, flush=True)
        logfile = folder / (key + ".log")
        with logfile.open("xb") as log:
            subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-u",
                    "-m",
                    "components.nbc105.p28_interaction",
                    str(root),
                    str(folder),
                    t,
                    n,
                    s,
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                check=True,
                env=env,
            )
        marker.write_text("complete", encoding="utf8")
        print("Complete", key, flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, [(t, n, s) for t, n in cases() for s in STATES]))


def replay(batch, trial, name):
    """Rebuild with the same condensed leg and plate model at *every* domain reset. [REF docs/source/components/nbc105/p28_joint.py.md]"""
    import hashlib
    import json

    from components.nbc105 import p28_recorders as rec
    from components.nbc105.p28_interaction import install
    from components.shared.disk_space import compress

    batch = Path(batch).resolve()
    case = rec.load_case(batch.parents[2] / name)
    script = rec._source(batch, name)
    source = script.read_bytes()
    require(
        hashlib.sha256(source).hexdigest() == rec.SCRIPTS[name], "Unverified script"
    )
    ns = {"__name__": "_joint_study", "__file__": str(script)}
    observed = rec.instrument(source.decode("utf-8-sig"))
    exec(compile(observed, str(script), "exec"), ns)  # noqa: S102
    visits = []

    def wrap(build):
        def wrapped(first=False):
            build(first=first)
            visits.append(install(ns["ops"], case, trial))

        return wrapped

    for key in ("_structure_gravity", "_structure_sls"):
        ns[key] = wrap(ns[key])
    ns["STRUCTURES"] = {
        "gravity": ns["_structure_gravity"],
        "uls": ns["_structure_gravity"],
        "sls": ns["_structure_sls"],
    }
    original = ns["_gravity"]
    destination = batch / "joint" / trial / name
    destination.parent.mkdir(exist_ok=True, parents=True)

    def observed_gravity(profile):
        reaction = original(profile)
        ns["_capture"](
            destination
            / (
                "gravity_domain.npz"
                if profile == "gravity"
                else profile + "_preload_domain.npz"
            )
        )
        return reaction

    ns["_gravity"] = observed_gravity
    ns["run_standalone"]("all", output=destination)
    require(
        len(visits) >= 7 and all(study == visits[0] for study in visits),
        "Missing joint model",
    )
    import numpy as np

    ns_ids, es_ids = rec._ids(batch, name)
    static = list(destination.glob("*_domain.npz"))
    require(len(static) == 36, "Expected 36 static vector files")
    for path in static:
        with np.load(path, allow_pickle=False) as arrays:
            rec.audit_arrays(arrays, ns_ids, es_ids)
    rec.require(
        len(list(destination.glob("*_elements.npz"))) == 12,
        "Expected 12 MRSM vector files",
    )
    manifest = {
        "model": case.model_sha256,
        "config": case.config_sha256,
        "trial": visits[0],
        "builds": len(visits),
        "solver_source": rec.SCRIPTS[name],
        "files": {
            p.name: rec.sha256_file(p) for p in destination.iterdir() if p.is_file()
        },
    }
    (destination / "Study.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf8"
    )
    compress(destination)


def global_queue(batch, workers=2, stop=None):
    """Two joint combinations over all layouts with the full direct runner. [REF docs/source/components/nbc105/p28_joint.py.md]"""
    import time

    import psutil

    batch = Path(batch).resolve()
    folder = batch / "joint"
    folder.mkdir(exist_ok=True)

    def one(job):
        trial, name = job
        if (folder / trial / name / "Study.json").is_file():
            return
        env = dict(
            os.environ,
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_THREADING_LAYER="SEQUENTIAL",
            PYTHONUTF8="1",
        )
        while psutil.virtual_memory().available < 2.5e9:
            if stop and stop.exists():
                return
            time.sleep(4)
        if stop and stop.exists():
            return
        print("Drift", trial, name, flush=True)
        with (folder / f"{trial}_{name}.log").open("xb") as log:
            subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-u",
                    "-m",
                    "components.nbc105.p28_joint",
                    str(batch),
                    "--replay",
                    trial,
                    name,
                ],
                env=env,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
            )
        print("Drift complete", trial, name, flush=True)

    require(1 <= workers <= 4, "worker range")
    with ThreadPoolExecutor(workers) as pool:
        list(
            pool.map(
                one,
                [
                    (trial, name)
                    for name in ("M1", "M6", "M2", "M0", "M3", "M4", "M5")
                    for trial in ("B90P90", "B75P75")
                ],
            )
        )


def connection_checks(name, trial, case, design, actions, tables):
    """Condensed end travel and concurrent ESM vertical reactions at shared apex nodes. [REF docs/source/components/nbc105/p28_joint.py.md]"""
    import math

    import numpy as np

    from components.nbc105 import reinforcement_design as rd
    from components.nbc105.p28_interaction import rib_section
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    br = JOINT_TRIALS[trial][0]
    end_multiple = 2 * br / (1 - br)
    points = {}
    tags = {int(r["tag"]): i for i, r in enumerate(actions.frames)}
    legs = design["braces"]
    for leg in legs:
        idx = leg["segment"]
        frame = case.payload["frames"][idx]
        pair = frame["nodes"]
        i, j = (case.payload["nodes"][str(n)] for n in pair)
        apex = pair[1] if j[2] > i[2] else pair[0]
        end = pair.index(apex)
        tag = FRAME_SOLVER_TAG_BASE + idx
        at = tags[tag]
        require(actions.frames[at]["object"] == str(leg["brace"]), "brace ID")
        g, e = actions.frame_g[:, at, :, 0], actions.frame_e[:, at, :, 0]
        push = (abs(e) - g).max(1)
        pull = (abs(e) + g).max(1)
        amplitude = np.maximum(push, pull)
        worst = int(np.argmax(amplitude))
        p = frame["properties"]
        k_end = end_multiple * p["A"] * p["E"] / frame["length"] / 1e3
        item = {
            "layout": name,
            "trial": trial,
            "apex": apex,
            "member": leg["brace"],
            "tag": tag,
            "level_m": max(i[2], j[2]),
            "tension_kN": pull.max(),
            "compression_kN": push.max(),
            "case": actions.names[worst],
            "k_end_kN_mm": k_end,
            "one_end_mm": amplitude[worst] / k_end,
            "axial_mm": amplitude[worst]
            * 1e3
            * frame["length"]
            / (p["A"] * p["E"] * br),
        }
        for width, thick in ((90, 14), (70, 18), (84, 15), (45, 14)):
            area, inertia = rib_section(width, thick)
            for key, length in (
                ("clear", leg["effective_length_m"]),
                ("full", frame["length"]),
            ):
                slender = length * 1000 / math.sqrt(inertia / area)
                y, c = rd.brace_strengths(
                    area, slender, rd.BRACE_FY, leg["buckling_alpha"]
                )
                item[f"R{width}_{key}"] = max(pull.max() / y, push.max() / c)
        tables["End_travel"].append(item)
        # Positive P denotes tension, so the force on the apex points down the leg.
        sine = abs(j[2] - i[2]) / frame["length"]
        points.setdefault(apex, []).append(
            (leg["brace"], -sine * g[:, end], -sine * e[:, end])
        )
    require(
        len(legs) == 2 * len(points) and all(len(v) == 2 for v in points.values()),
        "Expected inverted V pairs",
    )
    for apex, ((first, ga, ea), (second, gb, eb)) in points.items():
        contact = [
            x
            for x in case.payload["frames"]
            if x["category"] == "BEAM" and apex in x["nodes"]
        ]
        require(contact, "orphan brace pair")
        for method in ("ESM", "MRSM"):
            for state in STATES:
                selectable = [
                    i
                    for i, c in enumerate(actions.names)
                    if c.startswith(method + "_" + state + "_")
                ]
                values = abs(ga + gb) + (
                    abs(ea + eb) if method == "ESM" else abs(ea) + abs(eb)
                )
                k = max(selectable, key=lambda x: values[x])
                tables["Apex"].append(
                    {
                        "layout": name,
                        "trial": trial,
                        "node": apex,
                        "beam": " ".join(sorted({str(x["object"]) for x in contact})),
                        "leg_1": first,
                        "leg_2": second,
                        "method": method,
                        "state": state,
                        "case": actions.names[k],
                        "vertical_kN": values[k],
                        "basis": "paired signs"
                        if method == "ESM"
                        else "sum of absolute spectra bound",
                    }
                )


def review(batch, baseline="matched", stop=None):
    """Audit member-force folders only after both state receipts are present. [REF docs/source/components/nbc105/p28_joint.py.md]"""
    from components.nbc105.p28_linear import process
    from components.shared.disk_space import compress

    for trial, n in cases():
        if stop and stop.exists():
            raise RuntimeError("Stopped before review")
        target = batch / "review" / trial / n
        require(
            all(
                (batch / "interaction" / f"{trial}_{n}_{s}.done").is_file()
                for s in STATES
            ),
            "Incomplete trial " + trial + n,
        )
        print("Review", trial, n, flush=True)
        process(batch, n, trial, baseline)
        compress(target)
        (target / "Reviewed").write_text("complete", encoding="utf8")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch", type=Path)
    p.add_argument("--replay", nargs=2, required=True)
    args = p.parse_args()
    if tuple(args.replay) in set(cases()) and args.replay[0] in ("B90P90", "B75P75"):
        replay(args.batch, *args.replay)
    else:
        p.error("Expected a main sensitivity and M0 through M6")
