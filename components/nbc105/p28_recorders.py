"""Replay only the static solves of a verified R90 P28 export in fresh processes.

[REF docs/source/components/nbc105/p28_recorders.py.md]
"""

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from components.model.linear_domain import verified_script
from components.nbc105.p25 import OBSERVER, require
from components.nbc105.p25_review import audit_arrays
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.r90_plated_ifc import PINS

# The primary batch uses these seven scripts. Never run an unauthenticated replacement.
SCRIPTS = {
    "M0": "1ea6789e243a71e0b0fce4ce7b3503f44f46e7f71f7241f57be367311cc86c27",
    "M1": "c41271a581be03bec1ab95df0afeae2f53401e97faa200b5cf124444cd7f2c8f",
    "M2": "8d80a0f58c7b9a77c6dc8f3f2ff7e4b86e2d27715c89a1578938bdf21f556506",
    "M3": "81301ab9909d57a37624e5fda77e0b38c9ab442b07daf12b6fda0f4c647a7bd9",
    "M4": "d70d9804118abdd77f3ee279f887b3c8b1448863fb5f178754a165162ea67bdf",
    "M5": "a656fb202e0ac7cb81870abd1c9da5abf2c34f81f71bf902c24d4742b3c946d0",
    "M6": "a8fadc1ec07f3222fcef94d167c52bb2765c15aeef0e2493bd966650cfec546b",
}


def instrument(source):
    """Add capture calls only. The primary script stays unmodified. [REF docs/source/components/nbc105/p28_recorders.py.md]"""
    for key, hook in (
        (
            '        np.savetxt(folder/"ULS_gravity_supports.csv"',
            '        _capture(folder/"ULS_gravity_domain.npz")',
        ),
        (
            "        lateral = u-cache[d, l]",
            '        _capture(folder/(name+"_domain.npz"))',
        ),
    ):
        require(source.count(key) == 1, "export recorder hook changed")
        source = source.replace(key, hook + "\n" + key)
    return source + "\n" + OBSERVER


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _source(batch, name):
    script = batch.parent / (name + ".py")
    case = load_case(batch.parents[2] / name)
    latest = verified_script(case)
    # A byte-identical re-export into a second timestamp folder does not
    # invalidate previous captures. The batch's own script is pinned separately.
    require(
        (case.model_sha256, case.config_sha256) == PINS[name][:2]
        and latest is not None
        and sha256_file(latest) == SCRIPTS[name],
        "expected the matching verified P28 export",
    )
    return script


def _ids(batch, name):
    nodes, tags = (
        np.sort([int(r[key]) for r in _rows(batch.parent / f"{name}_{kind}.csv")])
        for key, kind in (("node", "Nodes"), ("element", "Elements"))
    )
    require(
        len(nodes) == len(set(nodes)) and len(tags) == len(set(tags)), "overlapping IDs"
    )
    return nodes, tags


def replay(batch, name):
    """One native process per layout, with no writes to the primary analysis. [REF docs/source/components/nbc105/p28_recorders.py.md]"""
    from threadpoolctl import threadpool_limits

    script = _source(batch, name)
    folder = batch / "recorders" / name
    frozen = script.read_bytes()
    require(
        hashlib.sha256(frozen).hexdigest() == SCRIPTS[name], "unknown script revision"
    )
    source = frozen.decode("utf-8-sig")
    namespace = {"__file__": str(script), "__name__": "_static_replay"}
    # The child process needs globals from the pinned script for the two static callbacks.
    exec(compile(instrument(source), str(script), "exec"), namespace)  # noqa: S102
    folder.mkdir(parents=True, exist_ok=False)
    with threadpool_limits(limits=1):
        for state in ("gravity", "uls", "sls"):
            if state != "gravity":
                if state == "uls":
                    vectors = namespace["_load_vectors"]()
                namespace["_esm"](
                    folder, state, namespace["STRUCTURES"][state], vectors
                )
                namespace["_sparse"] = namespace["_Sparse"]()
            reactions = namespace["_gravity"](state)
            stem = "gravity" if state == "gravity" else state + "_preload"
            namespace["_capture"](folder / (stem + "_domain.npz"))
            np.savetxt(
                folder / (stem + "_supports.csv"),
                np.c_[namespace["MODEL"]["supports"], reactions],
                delimiter=",",
            )
    nodes, tags = _ids(batch, name)
    paths = sorted(folder.glob("*_domain.npz"))
    require(len(paths) == 36, "expected 36 static snapshots")
    for path in paths:
        with np.load(path, allow_pickle=False) as block:
            audit_arrays(block, nodes, tags)
    info = {
        "layout": name,
        "model": PINS[name][0],
        "config": PINS[name][1],
        "script": SCRIPTS[name],
        "solver": namespace["ops"].version(),
        "nodes": len(nodes),
        "elements": len(tags),
        "snapshots": len(paths),
        "files": {
            p.name: sha256_file(p)
            for p in folder.iterdir()
            if p.suffix in (".csv", ".npz")
        },
    }
    (folder / "Capture.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(name, len(paths), "verified", flush=True)


def _child(batch, name):
    dst = batch / "recorders" / name
    if (dst / "Capture.json").exists():
        return
    env = {
        **os.environ,
        "MKL_THREADING_LAYER": "SEQUENTIAL",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
    }
    with (dst.parent / (name + ".log")).open("x", encoding="utf8") as stream:
        subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-u",
                "-m",
                "components.nbc105.p28_recorders",
                str(batch),
                "--layout",
                name,
            ],
            stdin=subprocess.DEVNULL,
            stdout=stream,
            stderr=subprocess.STDOUT,
            env=env,
            check=True,
        )


def build(batch, workers=2):
    """Repeat the static solves of all layouts and write the recorder inventory. [REF docs/source/components/nbc105/p28_recorders.py.md]"""
    batch = Path(batch).resolve()
    require(workers in (1, 2), "use one or two workers")
    (batch / "recorders").mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        list(executor.map(lambda name: _child(batch, name), PINS))
    return audit(batch)


def compare_supports(observed, reference):
    """Compare signed Fx, Fy, Fz [kN] and Mx, My, Mz [kN m] at 32 supports. [REF docs/source/components/nbc105/p28_recorders.py.md]"""

    def ordered(values):
        require(
            values.shape == (32, 7)
            and np.isfinite(values).all()
            and len(np.unique(values[:, 0])) == 32,
            "invalid support vectors",
        )
        return values[values[:, 0].argsort()]

    actual, primary = ordered(observed), ordered(reference)
    require(np.array_equal(actual[:, 0], primary[:, 0]), "support identity")
    diff = np.abs(actual[:, 1:] - primary[:, 1:])
    require(
        np.allclose(actual[:, 1:], primary[:, 1:], rtol=1e-9, atol=1e-6),
        "signed support parity",
    )
    return float(diff[:, :3].max()), float(diff[:, 3:].max())


def _report(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _parity(primary, folder, inputs, name):
    """Compare signed cases against the original solve. Preloads have no primary vector."""
    supports = sorted(
        int(r["node"])
        for r in _rows(primary.parent.parent / f"{name}_Nodes.csv")
        if r["role"] == "support"
    )
    require(len(set(supports)) == len(supports) == 32, "physical supports")
    live = inputs["liveWeight"]
    dead = inputs["fullWeight"] - live
    d, l = inputs["strengthGravity"]
    weights = {"gravity": dead + live, "ULS_gravity": d * dead + l * live}
    for state in ("uls", "sls"):
        filename = state + "_static.csv"
        schedule = inputs["schedule"][state]
        expected = {r[0] for r in schedule}
        require(
            len(expected) == len(schedule)
            and expected == {row["case"] for row in _rows(primary / filename)}
            and sha256_file(primary / filename) == sha256_file(folder / filename),
            "story response changed",
        )
        weights.update({key: d * dead + l * live for key, _, _, _, d, l in schedule})
    preloads = {"uls_preload", "sls_preload"}
    weights.update(dict.fromkeys(preloads, inputs["preloadWeight"]))
    require(
        len(weights) == 36
        and {p.stem.removesuffix("_domain") for p in folder.glob("*_domain.npz")}
        == set(weights),
        "scenario coverage",
    )
    for stage in sorted(weights):
        filename = stage + "_supports.csv"
        a = np.loadtxt(folder / filename, delimiter=",")
        require(
            a.shape == (32, 7)
            and np.isfinite(a).all()
            and np.array_equal(np.sort(a[:, 0]), supports)
            and abs(a[:, 3].sum() - weights[stage]) <= 0.05,
            f"support set or vertical balance differs for {name} {stage}",
        )
        # The primary spectrum solve subtracts its preload vector internally.
        # It writes no standalone preload support CSV. Check vertical balance only.
        compared = stage not in preloads
        if compared:
            force, moment = compare_supports(
                a, np.loadtxt(primary / filename, delimiter=",")
            )
        else:
            force, moment = "", ""
        yield {
            "layout": name,
            "case": stage,
            "comparison": "6DOF" if compared else "PRELOAD_WEIGHT_ONLY",
            "sum_Rz_kN": float(a[:, 3].sum()),
            "expected_Rz_kN": weights[stage],
            "balance_error_kN": float(a[:, 3].sum() - weights[stage]),
            "max_force_difference_kN": force,
            "max_moment_difference_kNm": moment,
            "response_sha256": sha256_file(folder / (stage + "_domain.npz")),
        }


def _family_widths(batch, name, nodes, tags):
    """Check every steel web is paired to the same RC wall nodes exactly once."""
    from collections import Counter

    expected = {}
    groups = Counter()
    walls, plates = {}, {}
    mesh = set(nodes)
    for r in _rows(batch.parent / f"{name}_Elements.csv"):
        ends = tuple(int(r[f"node_{i}"]) for i in range(1, 6) if r[f"node_{i}"])
        require(
            len(ends) == len(set(ends)) and set(ends) <= mesh, "source connectivity"
        )
        expected[int(r["element"])] = len(ends) * 6
        groups[r["family"], r["opensees_type"], len(ends)] += 1
        if r["family"] in ("WALL STEEL PLATE", "SHEAR WALL"):
            index = plates if r["family"] == "WALL STEEL PLATE" else walls
            require(ends not in index, "duplicate wall geometry")
            index[ends] = r["source"]
    require(len(plates) == 3400 and plates == walls, "unpaired wall steel")
    rows = [
        {
            "layout": name,
            "family": f,
            "type": kind,
            "elements": n,
            "ends": size,
            "force_components": n * size * 6,
        }
        for (f, kind, size), n in sorted(groups.items())
    ]
    return np.asarray([expected[tag] for tag in tags]), rows


def check_size(block, widths):
    # The modal engine returns unsorted OpenSees tags. Align by tag, never by row.
    """Check the end vector width of every element. [REF docs/source/components/nbc105/p28_recorders.py.md]"""
    require(
        np.array_equal(block["sizes"][block["tags"].argsort()], widths),
        "different end vector width",
    )


def _modal(primary, tags, widths=None):
    # Saved CQC envelopes are magnitudes. Do not infer concurrent or signed forces.
    cases = {
        state + "_" + axis + "_" + ecc + "_elements.npz"
        for state in ("uls", "sls")
        for axis in ("X", "Y")
        for ecc in ("E0", "Eplus", "Eminus")
    }
    require(
        {file.name for file in primary.glob("*_elements.npz")} == cases, "MRSM coverage"
    )
    for file in cases:
        with np.load(primary / file, allow_pickle=False) as block:
            if widths is not None:
                check_size(block, widths)
            sizes, forces = block["sizes"], block["global_end_forces"]
            require(
                np.array_equal(np.sort(block["tags"]), tags)
                and sizes.shape == tags.shape
                and np.isin(sizes, [12, 24, 30]).all()
                and forces.shape == (int(sizes.sum()),)
                and np.isfinite(forces).all(),
                "invalid MRSM vector",
            )
    return len(cases)


def audit(batch):
    """Verify saved primary products and all static captures before writing results. [REF docs/source/components/nbc105/p28_recorders.py.md]"""
    batch = Path(batch).resolve()
    out = batch / "recorders"
    coverage, parity, families = [], [], []
    for name, pins in PINS.items():
        primary, folder = batch / name, out / name
        info = json.loads((folder / "Capture.json").read_bytes())
        report = json.loads((primary / "complete.json").read_bytes())
        require(
            report["stage"] == "all"
            and report["layout"] == info["layout"] == name
            and report["model_sha256"] == info["model"] == pins[0]
            and info["config"] == pins[1]
            and report["solver"] == info["solver"]
            and sha256_file(_source(batch, name)) == info["script"] == SCRIPTS[name],
            "inconsistent replay sources",
        )
        require(
            {p.name for p in folder.iterdir() if p.suffix in (".npz", ".csv")}
            == set(info["files"])
            and all(
                sha256_file(folder / k) == digest for k, digest in info["files"].items()
            ),
            "changed capture",
        )
        nodes, tags = _ids(batch, name)
        require(
            len(nodes) == info["nodes"]
            and len(tags) == info["elements"]
            and info["snapshots"] == 36,
            "recorder count",
        )
        widths, groups = _family_widths(batch, name, nodes, tags)
        families.extend(groups)
        for path in folder.glob("*_domain.npz"):
            with np.load(path, allow_pickle=False) as block:
                check_size(block, widths)
        modal = _modal(primary, tags, widths)
        checks = list(_parity(primary, folder, report["inputs"], name))
        parity.extend(checks)
        measured = [r for r in checks if r["comparison"] == "6DOF"]
        coverage.append(
            {
                "layout": name,
                "nodes": len(nodes),
                "elements": len(tags),
                "static": len(checks),
                "modal": modal,
                "support_parity": len(measured),
                "preload_weight": len(checks) - len(measured),
                "max_force_difference_kN": max(
                    r["max_force_difference_kN"] for r in measured
                ),
                "max_moment_difference_kNm": max(
                    r["max_moment_difference_kNm"] for r in measured
                ),
                "capture_sha256": sha256_file(folder / "Capture.json"),
                "model": pins[0],
                "config": pins[1],
            }
        )
    _report(out / "Parity.csv", parity)
    _report(out / "Families.csv", families)
    _report(out / "Coverage.csv", coverage)
    return coverage


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--layout", choices=PINS)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if args.audit_only:
        audit(args.batch)
    elif args.layout:
        replay(args.batch.resolve(), args.layout)
    else:
        build(args.batch)
