"""Attribute wall 405 membrane-force changes to individual saved section histories."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

from . import m6_layer_replay as layer
from .m6_concretecm_trial import parameters

PAIRS = {"XY": "XY_02", "YX": "YX", "revised": "Load_Path/SharedPair/XY"}


def read_history(d, end, tags):
    """Read a closed prefix only. A growing gzip file need not have a footer yet."""
    with (d / "Committed_Iterations.csv").open(encoding="utf-8-sig") as f:
        times = [
            float(r["time_s"]) for r in csv.DictReader(f) if float(r["time_s"]) <= end
        ]
    if (
        not times
        or times[-1] != end
        or any(a >= b for a, b in zip([0.0] + times, times))
    ):
        raise ValueError("End is not a committed step")
    paths = {p: [] for p in tags}
    prefix = hashlib.sha256()
    with gzip.open(d / "Native_Panel_405.csv.gz", "rt") as f:
        rows = csv.DictReader(f)
        for t in times:
            for tag in tags:
                vector = []
                for i in range(56):
                    r = next(rows, None)
                    if (
                        not r
                        or float(r["time_s"]) != t
                        or r["group"] != "WALL_405_PANEL"
                        or int(r["tag"]) != tag
                        or not math.isfinite(float(r["value"]))
                    ):
                        raise ValueError("Missing or reordered native panel sample")
                    if i >= 24:
                        if r["response"] != f"native_section_deformation_{i - 24}":
                            raise ValueError("Strain channels are out of order")
                        vector.append(float(r["value"]))
                paths[tag].append(vector)
                prefix.update(json.dumps([t, tag, vector], allow_nan=False).encode())
    return times, paths, prefix.hexdigest()


def replay_panel(op, model, piece, card, times, history, ramp):
    nodes = piece["nodes"]
    coords = [model["nodes"][str(n)] for n in nodes]
    # Wall 405 runs from east to west. Its second local axis points up.
    panel = layer.geometry(
        nodes, [(y, -x, z) for x, y, z in coords], card["effective_core_depth_m"]
    )
    if not math.isclose(panel["width"] * panel["height"], piece["area"]):
        raise ValueError("Unexpected area")
    props = piece["properties"]
    data = dict(cm=parameters(card, wall="405"), fitted=[props["E"], props["nu"]])
    states = []
    for gp in range(4):
        path = [
            [t, *v[8 * gp : 8 * gp + 3]] for t, v in zip(times, history, strict=True)
        ]
        init = [
            [-0.01 * (ramp - j), *[v * j / ramp for v in path[0][1:]]]
            for j in range(1, ramp + 1)
        ]
        states.append(layer.run_gp(op, data, "original", init + path)[ramp:])
    events = []
    for i, t in enumerate(times):
        jump = [layer.delta(s[i]) for s in states]
        if not all(math.isfinite(x) for v in jump for x in v):
            raise ValueError("Nonfinite membrane stress")
        # A positive stress change increases resisting force. B = external - internal.
        forces = layer.integrate(panel, jump)
        if max(abs(x) for v in forces for x in v) < 1e-6:
            continue
        points = []
        for j, s in enumerate(states):
            if max(map(abs, jump[j])) > 1e-5:
                points.append(
                    dict(
                        gp=j + 1,
                        stress_change_kPa=jump[j],
                        angles_before=s[i - 1]["angles"] if i else None,
                        angles_after=s[i]["angles"],
                    )
                )
        events.append(
            dict(
                time=t,
                points=points,
                force_change_XZ_kN={
                    str(n): [-x, z] for n, (x, z) in zip(nodes, forces, strict=True)
                },
            )
        )
    return events


def cross_check(d, events, end):
    """Match peak owners only, never assume other equations are zero."""
    observations = {}
    with (d / "Failure_Window_405_474.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            t = float(row["time_s"])
            if t > end:
                break
            if row["group"] == "ASSEMBLED_EQUILIBRIUM":
                observations.setdefault(t, {})[row["response"]] = float(row["value"])
    return compare(observations, events)


def compare(observations, events):
    rows = []
    for t, obs in observations.items():
        if obs.get("force_kN_dof") != 3:
            continue
        node = str(int(obs["force_kN_owner"]))
        pieces = [
            (p, r)
            for p, history in events.items()
            for r in history
            if r["time"] == t and node in r["force_change_XZ_kN"]
        ]
        if not pieces:
            continue
        z = math.fsum(r["force_change_XZ_kN"][node][1] for _, r in pieces)
        if abs(z) < 1e-4:
            continue
        rhs = obs["force_kN_signed"]
        if not math.isfinite(rhs) or abs(abs(rhs) - obs["max_force_kN"]) > 1e-7:
            raise ValueError("RHS mismatch")
        rows.append(
            dict(
                time=t,
                node=int(node),
                resisting_Z_kN=z,
                RHS_Z_kN=rhs,
                difference_kN=rhs + z,
                panels=[p for p, _ in pieces],
            )
        )
    return rows


def study(root, case, end, ramps):
    import openseespy.opensees as op

    d = root / PAIRS[case]
    hashes = {}

    def read(f):
        b = (d / f).read_bytes()
        hashes[f] = hashlib.sha256(b).hexdigest()
        return json.loads(b)

    model = read("model/OpenSees_Complete_Model_Data_V118.json")
    tags = read("model/OpenSees_Complete_Element_Map_V118.json")["AREA:405"]
    cards = read("Confined_Wall_Panels.json")["panel_assignments"]
    panels = dict(
        zip(
            tags,
            [
                q
                for q in model["shells"]
                if q["object"] == "405" and q["category"] == "SHEAR WALL"
            ],
            strict=True,
        )
    )
    times, paths, prefix = read_history(d, end, tags)
    selected = [p for p in panels if str(p) in cards]
    if len(selected) != 5 or len(panels) != 10:
        raise ValueError("Expected five boundary panels and five web panels")
    result = dict(
        case=case,
        solver=op.version(),
        accepted_s=end,
        steps=len(times),
        strain_history_sha256=prefix,
        files=hashes,
        controls=[],
    )
    for ramp in ramps:
        events = {}
        try:
            for p in selected:
                events[p] = replay_panel(
                    op, model, panels[p], cards[str(p)], times, paths[p], ramp
                )
        finally:
            op.wipe()
        rows = cross_check(d, events, end)
        result["controls"].append(dict(ramp=ramp, events=events, comparisons=rows))
        print(
            case,
            ramp,
            "matches",
            [(r["time"], r["node"], round(r["difference_kN"], 8)) for r in rows],
            "last jumps",
            [(p, h[-1]["time"]) for p, h in events.items() if h],
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("case", choices=PAIRS)
    parser.add_argument("end", type=float)
    parser.add_argument(
        "--ramps", nargs="+", type=int, choices=(0, 1, 5, 10), default=[5]
    )
    args = parser.parse_args()
    out = (
        args.root
        / "Load_Path/Law"
        / f"Wall405_{args.case}_{round(1e7 * args.end)}.json"
    )
    if out.exists():
        raise FileExistsError(out)
    r = study(args.root, args.case, args.end, args.ramps)
    payload = json.dumps(r, allow_nan=False, indent=2)
    with out.open("x") as f:
        f.write(payload)
