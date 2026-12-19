"""Isolated 3D elastic gravity sensitivity, beam 776 and columns 139 and 138.

[REF components/model/elastic_conversion_settings.py and m6_offset_trial.py.md]
Use a separate process. Each run creates and clears a local OpenSees domain.
"""

import argparse
import hashlib
import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from components.model.elastic_conversion_settings import (
    compile_settings,
    elastic_offset_force_beam,
)
from tools.kobe_recovery.m6_connectivity import require, resultant

CHAINS = {
    "776": [233, 10730, 10737, 10744, 10751, 10758, 237],
    "139": [137, 237],
    "138": [237, 337],
}
CUTS = (233, 137, 337)


def member_loads(frames, provenance):
    """Recover uniform member gravity and its consistent joint couples on the original spans."""
    groups, weights = defaultdict(list), defaultdict(lambda: defaultdict(float))
    for frame in frames:
        groups[frame["object"]].append(frame)
    for row in provenance:
        family, _, key = row["source"].partition(":")
        if family == "FRAME" and key in groups:
            weights[key, row["pattern"]][row["node"]] += row["downward_kN"]
    loads = defaultdict(lambda: [0.0] * 6)
    totals = {}
    for key, members in groups.items():
        patterns = ["Self Weight", "Wall"] if key == "776" else ["Self Weight"]
        length = math.fsum(f["length"] for f in members)
        totals[key] = {}
        for pattern in patterns:
            source = weights[key, pattern]
            total = math.fsum(source.values())
            require(total > 0, f"Missing load on {key}, {pattern}")
            totals[key][pattern] = total
            check = defaultdict(float)
            for f in members:
                span = f["length"]
                half = total * span / length / 2
                dx, dy, _ = f["basis"][0]
                for n, sign in zip(f["nodes"], [1, -1], strict=True):
                    check[n] += half
                    loads[n][2] -= half
                    # Uniform -Z, equivalent end couple at i equals L²/12 times axis cross load.
                    loads[n][3] -= sign * dy * half * span / 6
                    loads[n][4] += sign * dx * half * span / 6
            require(
                check.keys() == source.keys()
                and all(abs(check[n] - source[n]) < 1e-7 for n in check),
                f"Nonuniform ledger for {key}, {pattern}",
            )
    return dict(loads), totals


def equilibrium(xyz, loads, reactions):
    """Check all three forces and moments (kN, kN m) at the same global origin."""
    terms = [
        resultant(xyz[n], v)
        for records in (loads, reactions)
        for n, v in records.items()
    ]
    error = [math.fsum(values) for values in zip(*terms, strict=True)]
    require(all(abs(e) < 1e-7 for e in error), f"Unbalanced cuts {error}")
    return error


def extract(case):
    hashes = {}

    def read(name):
        raw = (case / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    scope = read("Native_Assembly_And_Gravity.json")["scope"]
    data = read("model/OpenSees_Complete_Model_Data_V118.json")
    cfg = read("model/OpenSees_Complete_Model_Config_V118.json")
    meta_name = "OpenSees_Source_Model_Metadata_V118.json"
    meta = read("model/" + meta_name)
    require(
        scope["layout"] == "M6"
        and hashes["model/OpenSees_Complete_Model_Data_V118.json"]
        == scope["model_sha256"]
        and hashes["model/OpenSees_Complete_Model_Config_V118.json"]
        == data["config_sha256"]
        and hashes["model/" + meta_name]
        == cfg["core_edge_option"]["source_files"][meta_name],
        "M6 model or frame metadata changed",
    )
    frames = [
        dict(e, tag=t)
        for t, e in enumerate(data["frames"], 100001)
        if e["object"] in CHAINS
    ]
    xyz = {n: data["nodes"][str(n)] for chain in CHAINS.values() for n in chain}
    for key, chain in CHAINS.items():
        rows = [e["nodes"] for e in frames if e["object"] == key]
        require(
            rows == [list(pair) for pair in itertools.pairwise(chain)],
            f"Frame {key} changed",
        )
    loads, totals = member_loads(frames, data["load_provenance"])
    for f in frames:
        a, b = [xyz[n] for n in f["nodes"]]
        length = math.dist(a, b)
        require(
            abs(length - f["length"]) < 1e-7
            and not f["hinged_brace"]
            and not f["release_i"]
            and not f["release_j"],
            f"Span or release {f['tag']}",
        )
        f["length"] = length
        p = f["properties"]
        native = meta["frame_section_properties"][p["section"]]
        require(native["api_return"] == 0, "Missing native shear areas")
        p.update(As2=native["As2"], As3=native["As3"])
    return xyz, frames, meta, loads, totals, hashes, scope


def solve(ops, xyz, frames, meta, loads, enabled):
    """Use the same force-based elastic beam section and shear areas in all four trials."""
    sections = sorted({e["properties"]["section"] for e in frames})
    selected = sorted(
        {e["properties"]["section"] for e in frames if e["category"] in enabled}
    )
    settings = {
        "use_native_frame_modifiers": True,
        "shear_flexible_sections": sections,
        "force_based_rigid_zone_sections": selected,
    }
    plan = compile_settings({"ULS": settings}, frames, [], meta)["ULS"][
        "frame_segments"
    ]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n, p in xyz.items():
        ops.node(n, *p)
        if n in CUTS:
            ops.fix(n, 1, 1, 1, 1, 1, 1)
    offsets = {}
    for e, spec in zip(frames, plan, strict=True):
        tag, p, arm = e["tag"], e["properties"], spec["joint_offsets_m"]
        if any(arm):
            offsets[tag] = arm
        ops.geomTransf("Linear", tag, *e["basis"][2], "-jntOffset", *arm)
        elastic_offset_force_beam(
            ops, tag, e["nodes"], p["E"], p["G"], spec["properties"], tag
        )
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n, v in loads.items():
        ops.load(n, *v)
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    require(ops.analyze(1) == 0, "Native static solve failed")
    ops.reactions()
    reactions = {n: ops.nodeReaction(n) for n in CUTS}
    balance = equilibrium(xyz, loads, reactions)
    disp = {n: ops.nodeDisp(n) for n in xyz}
    forces = {e["tag"]: ops.eleForce(e["tag"]) for e in frames}
    # Independent nodal balance, including the shared beam-column joint.
    residual = {n: [-q for q in v] for n, v in loads.items()}
    for e in frames:
        for i, n in enumerate(e["nodes"]):
            for j in range(6):
                residual[n][j] += forces[e["tag"]][6 * i + j]
    errors = [
        abs(v[j] - reactions.get(n, [0] * 6)[j])
        for n, v in residual.items()
        for j in range(6)
    ]
    require(all(err < 1e-7 for err in errors), "Joint equilibrium")
    return {
        "offsets_m": offsets,
        "reactions": reactions,
        "balance": balance,
        "max_joint_error": max(errors),
        "uz_10730_mm": disp[10730][2] * 1000,
        "uz_10744_mm": disp[10744][2] * 1000,
        "ry_237_rad": disp[237][4],
        "displacements": disp,
        "member_end_actions": forces,
    }


def trial(case):
    xyz, frames, meta, loads, totals, hashes, scope = extract(case)
    import openseespy.opensees as ops

    variants = {
        "centerline": [],
        "beam_only": ["BEAM"],
        "columns_only": ["COLUMN"],
        "combined": ["BEAM", "COLUMN"],
    }
    try:
        runs = {
            name: solve(ops, xyz, frames, meta, loads, enabled)
            for name, enabled in variants.items()
        }
    finally:
        ops.wipe()
    for run in runs.values():
        run["change_10730_pct"] = 100 * (
            run["uz_10730_mm"] / runs["centerline"]["uz_10730_mm"] - 1
        )
    return {
        "opensees": ops.version(),
        "model_sha256": scope["model_sha256"],
        "source_edb_sha256": scope["source_edb_sha256"],
        "files": hashes,
        "frame_inputs": frames,
        "source_end_offsets": {
            k: meta["frames"][k]["GetEndLengthOffset"] for k in CHAINS
        },
        "modifiers": [
            r
            for r in meta["etabs_property_modifiers"]["records"]
            if r["kind"] == "frame" and r["object"] in CHAINS
        ],
        "scope": "Isolated first-order elastic frame under its own weight and beam wall load only.",
        "limitations": "Fixed cuts replace adjacent structure. No slab, diaphragm, live load, surrounding walls, nonlinear materials, inertia or Kobe motion. No causal inference about trial rejections.",
        "units": "Global X Y Z. Forces kN, moments kN m, displacements m and rad unless marked mm.",
        "fixed_cuts": CUTS,
        "xyz_m": xyz,
        "chains": CHAINS,
        "member_loads_kN": totals,
        "loads": loads,
        "total_downward_kN": -math.fsum(v[2] for v in loads.values()),
        "runs": runs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    record = trial(args.case)
    report = json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.output.open("x", encoding="utf8", newline="\n") as f:
        f.write(report)
    for name, run in record["runs"].items():
        print(name, run["uz_10730_mm"], run["change_10730_pct"], run["balance"])
