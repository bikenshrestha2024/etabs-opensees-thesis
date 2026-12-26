"""Isolated CHS and transfer-depth comparison from pinned P28 direct scripts.
[REF docs/source/components/nbc105/p28_move.py.md]
"""

import ast
import json
import math
import os
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from components.model import common_sections as common
from components.model.assembly import _consistent_segment_load
from components.model.p28_transfer_beams import SWEEP_LEVELS, _levels, select
from components.nbc105 import p28_recorders as rec
from components.nbc105.p28_linear import (
    FRAME_SOLVER_TAG_BASE,
    NAMES,
    require,
    rows,
    schedule,
    sha256_file,
)
from components.shared.disk_space import compress

SOURCE = "20261226_105000_396531"
STUBS = "2f3d60a21f0f2c50d88ccd4113ba2b7c133e7cbaad884a9a5a381094dbe30d8b"
DEFAULT = (13, 25)
# The archived scripts are pinned to R90. The project reference now uses R84.
SOURCE_BRACE = "350*350*16 SHS ribs 90*14"
MOVE_CHS = (0.3239, 0.035)
MOVE_BEAM = (0.480, 1.200)


def parse_levels(value):
    """Parse distinct storey numbers or the fixed sweep option. [REF docs/source/components/nbc105/p28_move.py.md]"""
    if value.strip().lower() == "sweep":
        return SWEEP_LEVELS
    return _levels(int(item.strip()) for item in value.split(","))


def receipt(folder):
    """Verify capture checksums and reject paths outside the layout. [REF docs/source/components/nbc105/p28_move.py.md]"""
    data = json.loads((folder / "Verified.json").read_bytes())
    require(
        isinstance(data, dict)
        and {
            "complete.json",
            "Trial.json",
            "gravity_supports.csv",
            "uls_static.csv",
            "sls_static.csv",
        }
        <= data.keys()
        and sum(k.endswith("_domain.npz") for k in data) == 36
        and sum(k.endswith("_elements.npz") for k in data) == 12,
        "incomplete receipt",
    )
    for k, h in data.items():
        path = (folder / k).resolve()
        require(
            path.parent == folder.resolve()
            and path.name == k
            and sha256_file(path) == h,
            "invalid receipt: " + k,
        )
    return data


def geometry(kind):
    """Gross nominal geometry in m, m², m⁴. Retain the pinned brace releases. [REF docs/source/components/nbc105/p28_move.py.md]"""
    if kind == "BRACE":
        d, t = MOVE_CHS
        i = math.pi * (d**4 - (d - 2 * t) ** 4) / 64
        return math.pi * t * (d - t), i, i, 0.0
    require(kind == "BEAM", "unknown member")
    w, h = MOVE_BEAM
    return (
        w * h,
        w * h**3 / 12,
        h * w**3 / 12,
        w**3 * h * (1 / 3 - 0.21 * w / h * (1 - (w / h) ** 4 / 12)),
    )


def stub_vector(row, deep):
    """Downward gross stub load and signed moment about existing joint, kN and m. [REF docs/source/components/nbc105/p28_move.py.md]"""
    dx, dy = {"+X": (1, 0), "-X": (-1, 0), "+Y": (0, 1), "-Y": (0, -1)}[
        row["direction"]
    ]
    length = float(row["stub_mm"])
    arm = (float(row["column_mm"]) + length) / 2000
    w = float(row["gross_kN"])
    require(math.isclose(w, 0.48 * 25 * length / 1000), "stub weight changed")
    w *= MOVE_BEAM[1] if deep else 1.0
    return [0, 0, -w, -w * dy * arm, w * dx * arm, 0]


def plan(root, name, levels=DEFAULT):
    """Select the changed members and assemble their additional weights. [REF docs/source/components/nbc105/p28_move.py.md]"""
    case, _, meta = schedule(root, name)
    p = case.payload
    chosen = select(p, levels)
    require(
        p["etabs_beam_weight_policy"] == "ETABS_BEAM_CLEAR_LENGTH", "gravity policy"
    )
    batch = root / "OpenSees_Python" / SOURCE / "BeamChecks_P28"
    script = batch.parent / (name + ".py")
    require(sha256_file(script) == rec.SCRIPTS[name], "source changed")
    path = root / "REPORTS/ALL_LAYOUTS/P28_detail/Stubs/Locations.csv"
    require(sha256_file(path) == STUBS, "changed stub schedule")
    ends = rows(path)
    require(
        len(ends) == len({(r["beam"], r["zone"]) for r in ends}) == 550, "stub identity"
    )
    offsets = case.root / "ETABS_Frame_End_Offset_Weight_Audit.csv"
    cut = {r["etabs_object"]: r for r in rows(offsets) if r["category"] == "BEAM"}
    require(len(cut) == 750, "missing clear span data")
    active = set(map(int, rec._ids(batch, name)[1]))
    changes = {}
    levels_kN = [0.0] * 25
    added = defaultdict(lambda: [0.0] * 6)
    totals = Counter()
    count = Counter()

    def include(node, v, key):
        z = p["nodes"][str(node)][2]
        k = round(z / 3.8)
        require(
            1 <= k <= 25 and abs(k * 3.8 - z) < 1e-6 and -v[2] >= -1e-8,
            "invalid mass location",
        )
        levels_kN[k - 1] -= v[2]
        totals[key] -= v[2]
        for i, u in enumerate(v):
            added[node][i] += u

    for tag, f in enumerate(p["frames"], FRAME_SOLVER_TAG_BASE):
        kind = f["category"]
        obj = f["object"]
        if tag not in active or (
            kind != "BRACE" and not (kind == "BEAM" and obj in chosen)
        ):
            continue
        prop = f["properties"]
        a, iy, iz, j = geometry(kind)
        q = (a - prop["A"]) * prop["weight"]
        length = f["length"]
        expected = (SOURCE_BRACE,) if kind == "BRACE" else common.FRAMES["BEAM"]
        require(prop["section"] in expected and q > 0, "unexpected section")
        if kind == "BRACE":
            require(
                f["hinged_brace"] and f["release_i"] and f["release_j"], "end restraint"
            )
            forces = [0.0, 0.0, -q * length / 2, 0.0, 0.0, 0.0] * 2
        else:
            r = cut[obj]
            start = float(r["reported_end_i_m"])
            end = float(r["full_length_m"]) - float(r["reported_end_j_m"])
            require(
                math.isclose(end - start, float(r["reported_clear_length_m"]))
                and math.isclose(end - start, 5.375),
                "clear length changed",
            )
            lo = max(f["start"], start) - f["start"]
            hi = min(f["end"], end) - f["start"]
            w = [0.0, 0.0, -q]
            forces = (
                _consistent_segment_load(length, f["basis"], lo, hi, w, w)
                if hi > lo
                else [0.0] * 12
            )
        for n, s in zip(f["nodes"], (0, 6), strict=True):
            include(n, forces[s : s + 6], kind)
        count[kind] += 1
        changes[tag] = {
            "member": obj,
            "kind": kind,
            "nodes": f["nodes"],
            "area": a,
            "iy": iy,
            "iz": iz,
            "j": j,
            "old_A": prop["A"],
            "old_Iy": prop["Iy"],
            "old_Iz": prop["Iz"],
        }
    require(
        count["BRACE"] == meta["steel"]
        and {v["member"] for v in changes.values() if v["kind"] == "BEAM"} == chosen,
        "missing transfer member",
    )
    q = (geometry("BEAM")[0] - 0.48) * 24.992618
    require(math.isclose(totals["BEAM"], q * len(chosen) * 5.375), "beam weight")
    for r in ends:
        include(int(r["node"]), stub_vector(r, r["beam"] in chosen), "STUB")
    require(math.isclose(sum(levels_kN), sum(totals.values())), "floor totals")
    return {
        **meta,
        "base_script": rec.SCRIPTS[name],
        "levels": list(levels),
        "beams": sorted(chosen),
        "changes": changes,
        "delta": dict(added),
        "added_kN": dict(totals),
        "storey_kN": levels_kN,
        "stub_sha256": STUBS,
        "offset_sha256": sha256_file(offsets),
        "basis": "CHS nominal, pin axes, deeper beam tracks and stub gravity. No connection stiffness or weight qualification.",
    }


def rewrite(source, spec):
    """Replace the specified members in both structures without changing tags or assembly order. [REF docs/source/components/nbc105/p28_move.py.md]"""
    seen = Counter()
    output = []
    for line in source.splitlines():
        marker = "    ops.element('elasticBeamColumn', "
        if line.startswith(marker):
            tag = int(line[len(marker) :].split(",", 1)[0])
            item = spec["changes"].get(tag)
            if item:
                args = list(ast.literal_eval(line.strip()[len("ops.element") :]))
                require(
                    args[2:4] == item["nodes"]
                    and math.isclose(args[4], item["old_A"])
                    and args[10] == tag,
                    "changed assembly",
                )
                args[4] = item["area"]
                args[7] = item["j"]
                args[8] *= item["iy"] / item["old_Iy"]
                args[9] *= item["iz"] / item["old_Iz"]
                line = "    ops.element" + repr(tuple(args))
                seen[tag] += 1
        output.append(line)
    require(
        seen == Counter({t: 2 for t in spec["changes"]}), "missing ULS or SLS edits"
    )
    source = "\n".join(output)
    # Upgrade frozen exports in memory. Leave their source receipts intact.
    if "for n in supports])-gravity)*sign" in source:
        from components.nbc105.net20_supports import correct
        source = correct(source)
    if "wall_trial" in spec:
        from components.nbc105.chs457_net import convert

        source = convert(source, spec)
    require(
        source.count("ops.mass(*row)") == 2 and source.count("ops.load(*row)") == 10,
        "wrong load counts",
    )
    source = source.replace(
        "ops.mass(*row)",
        "ops.mass(row[0], *[v-EXTRA.get(row[0],ZERO)[2]/9.81 for v in row[1:4]], *row[4:])",
    )
    # Add to the existing Self Weight pattern once under each gravity profile.
    lines = source.splitlines()
    edits = 0
    for i, line in enumerate(lines):
        if "ops.pattern('Plain', 700005, 700005)" in line:
            lines[i] += "\n    for tag, vector in EXTRA.items(): ops.load(tag, *vector)"
            edits += 1
    require(edits == 2, "missing Self Weight")
    return "ZERO=[0.]*6\nEXTRA=" + repr(spec["delta"]) + "\n" + "\n".join(lines) + "\n"


def compute(root, destination, name, levels):
    """Generate and solve both stiffness profiles and audit the recorded states. [REF docs/source/components/nbc105/p28_move.py.md]"""
    root = Path(root).resolve()
    batch = root / "OpenSees_Python" / SOURCE / "BeamChecks_P28"
    spec = plan(root, name, _levels(levels))
    _solve(batch, destination, name, spec, rec.SCRIPTS[name])


def _solve(batch, destination, name, spec, script_hash):
    import numpy as np

    script = batch.parent / (name + ".py")
    source = script.read_bytes()
    require(rec.hashlib.sha256(source).hexdigest() == script_hash, "script drift")
    text = rewrite(source.decode("utf-8-sig"), spec)
    if destination.parent.parent.name == "NET20_406":
        # Keep raw modal displacement evaluation only for the separate diagnostic replay.
        from components.nbc105.net20_frames import _upgrade
        from components.nbc105.chs457 import LEGS
        text = _upgrade(text, 3750 + LEGS[name]) + text[text.index("def run_standalone"):]
    ns = {"__name__": "_move_study", "__file__": str(script)}
    exec(compile(rec.instrument(text), str(script), "exec"), ns)  # noqa: S102
    data = ns["INPUT"]
    require(len(set(ns["MODEL"]["supports"])) == 32, "foundation identity")
    spec["reference_full_kN"] = data["fullWeight"]
    spec["reference_seismic_kN"] = sum(data["weights"])
    data["preloadWeight"] += sum(spec["storey_kN"])
    data["base_weights_sha256"] = data.pop("weights_sha256")
    data["fullWeight"] += sum(spec["storey_kN"])
    data["weights"] = [
        x + y for x, y in zip(data["weights"], spec["storey_kN"], strict=True)
    ]
    data["weights_sha256"] = rec.hashlib.sha256(
        json.dumps(data["weights"]).encode()
    ).hexdigest()
    spec["reference_model"] = ns["MODEL"]["model_sha256"]
    require(spec["reference_model"] == spec["model"], "source identity")
    ns["MODEL"]["model_sha256"] = rec.hashlib.sha256(
        json.dumps(spec, sort_keys=True).encode()
    ).hexdigest()
    original = ns["_gravity"]

    def observed(profile):
        reactions = original(profile)
        ns["_capture"](
            destination
            / (
                "gravity_domain.npz"
                if profile == "gravity"
                else profile + "_preload_domain.npz"
            )
        )
        return reactions

    ns["_gravity"] = observed
    ns["run_standalone"]("all", output=destination)
    (destination / "Trial.json").write_text(
        json.dumps(spec, allow_nan=False), encoding="utf8"
    )
    nodes, elems = rec._ids(batch, name)
    static = list(destination.glob("*_domain.npz"))
    modal = list(destination.glob("*_elements.npz"))
    require(len(static) == 36 and len(modal) == 12, "capture coverage")
    widths, _ = rec._family_widths(batch, name, nodes, elems)
    for f in static + modal:
        with np.load(f, allow_pickle=False) as x:
            if f in static:
                rec.audit_arrays(x, nodes, elems)
            require(
                np.array_equal(x["tags"][x["tags"].argsort()], elems)
                and np.array_equal(x["sizes"][x["tags"].argsort()], widths)
                and np.isfinite(x["global_end_forces"]).all(),
                "element recorder",
            )
    files = {p.name: sha256_file(p) for p in destination.iterdir() if p.is_file()}
    (destination / "Verified.json").write_text(
        json.dumps(files, indent=2), encoding="utf8"
    )
    compress(destination)


def run(root, batch, levels=DEFAULT, workers=2, stop=None):
    """Queue separate layouts, honouring a stop request between solves. [REF docs/source/components/nbc105/p28_move.py.md]"""
    import shutil
    from concurrent.futures import ThreadPoolExecutor

    root = Path(root).resolve()
    levels = _levels(levels)
    batch = Path(batch).resolve()
    batch.mkdir(parents=True, exist_ok=True)
    require(1 <= workers <= 3, "worker count")
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
        PYTHONUTF8="1",
    )

    def job(name):
        out = batch / name
        if (out / "Verified.json").exists():
            receipt(out)
            require(
                json.loads((out / "Trial.json").read_bytes())["levels"] == list(levels),
                "different results",
            )
            return
        require(not out.exists(), "preserve incomplete run at " + str(out))
        if stop and stop.exists():
            return
        require(shutil.disk_usage(batch).free > 650 * 1024**2, "Low disk space")
        print("Running", name, datetime.now(timezone.utc), flush=True)
        with (batch / (name + ".log")).open("ab") as f:
            subprocess.run(
                [
                    sys.executable,
                    "-u",
                    "-X",
                    "utf8",
                    "-m",
                    __name__
                    if __name__ != "__main__"
                    else "components.nbc105.p28_move",
                    str(root),
                    str(batch),
                    "--only",
                    name,
                    "--levels",
                    *map(str, levels),
                ],
                env=env,
                stdout=f,
                stderr=subprocess.STDOUT,
                check=True,
            )
        print("Verified", name, datetime.now(timezone.utc), flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(job, ("M1", "M6", "M0", "M3", "M5", "M2", "M4")))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--levels", type=int, nargs="+", default=DEFAULT)
    parser.add_argument("--only", choices=NAMES)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--stop", type=Path)
    args = parser.parse_args()
    if args.only:
        compute(args.root, args.batch.resolve() / args.only, args.only, args.levels)
    else:
        run(args.root, args.batch, args.levels, args.workers, args.stop)
