"""Replay the staged W22 Story 1 connection as a small standalone static trial.

Use in a dedicated Python process only. This command owns and wipes its OpenSees
domain. It never imports the time-history drivers or writes to the staged model.
[REF components/model/lintel_beam_hinge.py]
[REF components/model/assembly.py _add_thin_floor_panel]
"""

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

OID = "474"
TOL = 1.0e-5
ORIGIN = [15.0, 6.0, 3.05]
VARIANTS = ("bare", "shared", "flexible", "links_only", "distributed")
STROKES = {
    "point_100kN": 0.0,
    "guided_0p1mm": 0.0001,
    "guided_1mm": 0.001,
    "guided_5mm": 0.005,
}


def wrench(point, action, origin):
    """Transport global [kN, kN m] forces and moments to origin in m."""
    x, y, z = [a - b for a, b in zip(point, origin, strict=True)]
    fx, fy, fz, mx, my, mz = action
    return [
        fx,
        fy,
        fz,
        mx + y * fz - z * fy,
        my + z * fx - x * fz,
        mz + x * fy - y * fx,
    ]


def check_balance(values):
    if any(not math.isfinite(v) or abs(v) >= TOL for v in values):
        raise ValueError(f"Unbalanced opening trial or nonfinite result: {values}")


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def inventory(ops, data, plans, staged):
    """Check all native replacements and original loads without assembling the building."""
    from components.model.lintel_beam_hinge import build_lintel_beam_hinges

    source = {n for r in plans.values() for col in r["header_stations"] for n in col}
    loaded = {int(n) for n, m in data["nodal_mass"].items() if m}
    for name in ("gravity", "unfactored_patterns"):
        for pattern in data[name].values():
            loaded.update(int(n) for n, v in pattern.items() if any(v))
    loaded.update(r["node"] for r in data["load_provenance"] if r["downward_kN"])
    if (
        len(plans) != 100
        or len(source) != 900
        or loaded.difference(map(int, data["nodes"]))
    ):
        raise ValueError("Unexpected source inventory or dangling load")
    summaries = {}
    without = None
    for mode in ("distributed", "two_halves", "empty"):
        batch = {k: dict(v) for k, v in plans.items()}
        for row in batch.values():
            if mode == "empty":
                row["top_edge"] = []
            elif mode == "two_halves":
                row.pop("top_edge")
        hosts = {
            n
            for r in batch.values()
            for s in r.get("top_edge", [])
            for n in s["host_nodes"]
        }
        original = source | hosts
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for n in sorted(original):
            ops.node(n, *data["nodes"][str(n)])
        area_map, labels = build_lintel_beam_hinges(ops, data, batch)
        fingerprint, connected, tags = [], set(), defaultdict(list)
        hinge_nodes = {}
        for oid, row in batch.items():
            if mode == "distributed" and area_map[oid] != staged["AREA:" + oid]:
                raise ValueError(f"Source element sequence mismatch at {oid}")
            pairs = defaultdict(list)
            for tag in area_map[oid]:
                nodes = tuple(ops.eleNodes(tag))
                connected.update(nodes)
                category = labels[tag]["category"]
                fingerprint.append(
                    (
                        tag,
                        ops.eleType(tag),
                        nodes,
                        tuple(tuple(ops.nodeCoord(n)) for n in nodes),
                    )
                )
                pairs[category].append(nodes)
                if oid == OID:
                    tags[category].append(tag)
            (a, b) = pairs["LINTEL_SHEAR_HINGE"][0]
            if oid in (OID, "463"):
                hinge_nodes[oid] = [a, b]
            left, middle, right = row["header_stations"]
            if a != middle[1] or ops.nodeCoord(a) != ops.nodeCoord(b):
                raise ValueError(f"Invalid hinge at {oid}")
            if mode != "distributed":
                arms = {(c[0], c[1]) for c in (left, right)} | {
                    (c[1], c[2]) for c in (left, right)
                }
                arms.update({(middle[0], b), (a, middle[2])})
                if (
                    pairs["LINTEL_BEAM"] != [(left[1], a), (b, right[1])]
                    or set(pairs["LINTEL_RIGID_LINK"]) != arms
                    or len(area_map[oid]) != 9
                ):
                    raise ValueError(f"Incomplete two-half connection {oid}")
        generated = set(ops.getNodeTags()) - original
        missing = sorted((source & loaded) - connected)
        unattached = sorted(set(ops.getNodeTags()) - connected)
        if (
            missing
            or unattached
            or not source <= connected
            or generated & loaded
            or len(generated) != (900 if mode == "distributed" else 100)
        ):
            raise ValueError(
                "Replacement dropped a node or used a loaded generated tag"
            )
        if mode == "empty":
            if without != fingerprint:
                raise ValueError("An empty top_edge list changed native connectivity")
            summaries["empty_equals_omitted"] = True
        else:
            summaries[mode] = {
                "source_nodes": len(source),
                "generated_nodes": len(generated),
                "loaded_source_nodes": len(source & loaded),
                "missing_mass_or_load_nodes": missing,
                "unattached": unattached,
                "tags_474": dict(tags),
                "hinge_nodes": hinge_nodes,
                "element_counts": dict(Counter(e["category"] for e in labels.values())),
            }
            if mode == "two_halves":
                without = fingerprint
    ops.wipe()
    return summaries


def extract(root, ops):
    """Require the same model, demand and element inventory in both orientations."""
    from components.model import assembly
    from components.model import lintel_beam_hinge as lintel
    from components.sections import coupling_beam_hinge, lintel_diagonal_design

    xy, yx = root / "XY_02", root / "YX"
    model = xy / "model"
    filename = "M6_Coupling_Research_Demand.json"
    map_file = "model/OpenSees_Complete_Element_Map_V118.json"
    hashes = {}
    for key in (
        "model/" + lintel.DATA_FILENAME,
        "model/OpenSees_Complete_Model_Config_V118.json",
        filename,
        map_file,
        "Thin_Floor_Trial.json",
    ):
        hashes[key] = digest(xy / key)
        if hashes[key] != digest(yx / key):
            raise ValueError(f"XY/YX disagree on {key}")
    for folder in (xy, yx):
        scope = read(folder / "Native_Assembly_And_Gravity.json")["scope"]
        if (
            scope["layout"] != "M6"
            or scope["model_sha256"] != hashes["model/" + lintel.DATA_FILENAME]
            or scope["input_sha256"] != hashes[filename]
        ):
            raise ValueError("Mismatch with M6 native assembly receipt")
    demand = read(xy / filename)
    data = read(model / lintel.DATA_FILENAME)
    plans = lintel.lintel_beam_hinge_plan(
        data,
        "TBI",
        model_dir=model,
        demand_path=xy / filename,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    plan = plans[OID]
    stations = plan["header_stations"]
    if [list(s) for s in stations] != [
        [124, 16872, 125],
        [16870, 16871, 9186],
        [128, 16869, 129],
    ]:
        raise ValueError("Unexpected opening node identities")
    for index, wall in ((0, "405"), (2, "476")):
        jamb = {n for e in data["shells"] if e["object"] == wall for n in e["nodes"]}
        if not set(stations[index]) <= jamb:
            raise ValueError(f"Missing wall {wall} contact")
    lintel.plan_lintel_top_edges(data, plans, demand["top_edge_transfer"]["fractions"])
    nodes = data["nodes"]

    def in_patch(n):
        x, y, z = nodes[str(n)]
        return 14 <= x <= 16 and 5 <= y <= 7 and abs(z - 3.8) < 1e-7

    panels = [
        s
        for s in data["shells"]
        if s["category"] == "FLOOR" and all(map(in_patch, s["nodes"]))
    ]
    panel_nodes = {n for s in panels for n in s["nodes"]}
    if len(panels) != 8 or any(
        not set(e["host_nodes"]) <= panel_nodes for e in plan["top_edge"]
    ):
        raise ValueError("Missing patch or top-edge host")
    staged = read(xy / map_file)
    source = staged["AREA:" + OID]
    gauges = read(xy / "Failure_Window_Gauges.json")
    topology = inventory(ops, data, plans, staged)
    if (
        len(source) != 21
        or gauges["spandrel_474_hinge"] not in source
        or topology["distributed"]["hinge_nodes"][OID] != gauges["hinge_nodes"]
    ):
        raise ValueError("Unverified source hinge")
    sy, vy = plan["backbone"]["points"][0]
    return {
        "nodes": {str(n): nodes[str(n)] for n in panel_nodes.union(*stations)},
        "diaphragms": [],
        "panels": panels,
        "plan": plan,
        "floor": read(xy / "Thin_Floor_Trial.json"),
        "audit": {
            "source_sha256": hashes,
            "source_hinge": gauges["spandrel_474_hinge"],
            "inventory": topology,
            "implementation_sha256": {
                mod.__name__: digest(Path(mod.__file__))
                for mod in (
                    lintel,
                    assembly,
                    coupling_beam_hinge,
                    lintel_diagonal_design,
                )
            },
            "geometry_m": {
                "span": plan["ln_m"],
                "depth": plan["depth_m"],
                "thickness": plan["tw_m"],
            },
            "source_edb_sha256": scope.get("source_edb_sha256"),
            "panel_connectivity": [s["nodes"] for s in panels],
            "source_hinge_nodes": gauges["hinge_nodes"],
            "source_tags": source,
            "object": OID,
            "story": plan["story"],
            "bay": plan["bay"],
            "header_stations": stations,
            "embedded_stations": plan["top_edge"],
            "vn_kN": plan["vn_kN"],
            "vu_kN": plan["vu_kN"],
            "yield_slip_mm": sy * 1000,
            "effective_kN_per_m": 1.0 / (1.0 / plan["k_beam_kN_per_m"] + sy / vy),
        },
    }


def solve(ops, data, variant, load, sign, *, empty=False):
    """Clamp jambs and test signed vertical loading or relative jamb movement."""
    from components.model.assembly import _add_thin_floor_panel
    from components.model.lintel_beam_hinge import build_lintel_beam_hinges

    plan = dict(data["plan"])
    if variant in ("bare", "shared"):
        plan.pop("top_edge")
        if empty:
            plan["top_edge"] = []
    panels = [] if variant in ("bare", "links_only") else data["panels"]
    left, middle, right = plan["header_stations"]
    slab = {n for panel in panels for n in panel["nodes"]}
    # Without shell elements, retain just the three top nodes and the zero-weight
    # third vertex of each triangular host. Require those vertices to do no work.
    unused_hosts = set()
    if variant == "links_only":
        for station in plan["top_edge"]:
            if abs(station["weights"][2]) > 1.0e-14:
                raise ValueError("The host triangle has a nonzero third weight")
            slab.update(station["host_nodes"])
            unused_hosts.add(station["host_nodes"][2])
    guided = load != "point_100kN"
    dz = STROKES[load] * sign
    applied = [0.0, 0.0, 0.0 if guided else sign * 100.0, 0.0, 0.0, 0.0]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n in sorted(slab.union(left, middle, right)):
        ops.node(n, *data["nodes"][str(n)])
        if n in left or n in right:
            ops.fix(n, 1, 1, int(not (guided and n in right)), 1, 1, 1)
        elif n in unused_hosts:
            ops.fix(n, 1, 1, 1, 1, 1, 1)
        elif n in slab and variant != "flexible":
            # Both clamped jamb tops prescribe zero rigid-floor in-plane motion.
            ops.fix(n, 1, 1, 0, 0, 0, 1)
    sections = {}
    for t, panel in enumerate(panels, 1):
        _add_thin_floor_panel(ops, t, panel, sections, data["floor"])
    _, labels = build_lintel_beam_hinges(ops, data, {OID: plan})
    if len(labels) != (21 if plan.get("top_edge") else 9):
        raise ValueError("Unexpected replacement inventory")
    (hinge,) = [t for t, e in labels.items() if e["category"] == "LINTEL_SHEAR_HINGE"]
    a, b = ops.eleNodes(hinge)
    if ops.nodeCoord(a) != ops.nodeCoord(b) or a != middle[1]:
        raise ValueError("Expected a single coincident midspan pair")
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    if guided:
        for n in right:
            ops.sp(n, 3, dz)
    else:
        ops.load(middle[2], *applied)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1.0e-12, 30)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.05)
    ops.analysis("Static")
    if ops.analyze(20) != 0:
        raise RuntimeError(f"Static trial failed: {variant}, {load}, {sign}")
    if any(abs(ops.nodeDisp(n, 3) - dz) > 1.0e-11 for n in right):
        raise ValueError("Requested displacement was not imposed")
    ops.reactions()
    diaphragm = (
        slab.difference(left, right, unused_hosts) if variant != "flexible" else set()
    )
    free_residuals = [
        value
        for n in ops.getNodeTags()
        if n not in left and n not in right
        for d, value in enumerate(ops.nodeReaction(n), 1)
        if n not in diaphragm or d not in (1, 2, 6)
    ]
    check_balance(free_residuals)

    def resultant(group):
        terms = [wrench(ops.nodeCoord(n), ops.nodeReaction(n), ORIGIN) for n in group]
        return [math.fsum(row[i] for row in terms) for i in range(6)]

    l, r = resultant(left), resultant(right)
    membrane = resultant(sorted(diaphragm))
    ext = wrench(ops.nodeCoord(middle[2]), applied, ORIGIN)
    residual = [math.fsum(v) for v in zip(l, r, membrane, ext, strict=True)]
    check_balance(residual)
    shear = ops.eleForce(hinge)[8]
    slip = 1000 * (ops.nodeDisp(b, 3) - ops.nodeDisp(a, 3))
    slab_end = math.fsum(
        ops.eleForce(t)[6 * e["nodes"].index(right[2]) + 2]
        for t, e in enumerate(panels, 1)
        if right[2] in e["nodes"]
    )
    attachments = {
        t: e for t, e in labels.items() if e["category"] == "LINTEL_TOP_EDGE_TRANSFER"
    }
    embedded = {e["nodes"][0] for e in attachments.values()}
    transfers = {
        ops.nodeCoord(e["nodes"][1])[0]: ops.eleForce(t)[8]
        for t, e in labels.items()
        if e["category"] == "LINTEL_RIGID_LINK" and e["nodes"][1] in embedded
    }
    # The right free body excludes the upper midpoint, attached to the left spring node.
    r_transfer = math.fsum(v for x, v in transfers.items() if x > ORIGIN[0])
    # At a clamped slab node the embedding element acts directly on its host, too.
    host_end = 0.0
    interpolation_errors = []
    for t, e in attachments.items():
        f = ops.eleForce(t)
        s = e["station"]
        interpolation_errors.append(transfers[s["position_m"]] + f[2])
        for i, (node, weight) in enumerate(
            zip(s["host_nodes"], s["weights"], strict=True), 1
        ):
            interpolation_errors.extend(f[6 * i + j] + weight * f[j] for j in range(3))
            if node == right[2]:
                host_end += f[6 * i + 2]
    check_balance(interpolation_errors)
    cut_error = r[2] - shear - slab_end - host_end + r_transfer
    check_balance([cut_error])
    return {
        "variant": variant,
        "load": load,
        "sign": sign,
        "applied_Fz_kN": applied[2],
        "imposed_right_mm": 1000 * dz,
        "left_Fz_kN": l[2],
        "right_Fz_kN": r[2],
        "hinge_kN": shear,
        "slip_mm": slip,
        "right_minus_hinge_kN": r[2] - shear,
        "right_slab_end_kN": slab_end,
        "right_link_upper_kN": r_transfer,
        "right_host_kN": host_end,
        "max_interpolation_error_kN": max(map(abs, interpolation_errors), default=0.0),
        "transfer_peak_abs_kN": max(map(abs, transfers.values()), default=0.0),
        "right_cut_error_kN": cut_error,
        "max_abs_residual": max(map(abs, residual)),
        "max_free_dof_error": max(map(abs, free_residuals)),
        "applied": ext,
        "left": l,
        "right": r,
        "diaphragm": membrane,
        "residual": residual,
        "upper_link_Fz_kN_by_x": transfers,
        "local_hinge": hinge,
        "local_hinge_nodes": [a, b],
    }


def run_trials(root):
    import openseespy.opensees as ops

    rows = []
    replays = 0
    try:
        data = extract(root, ops)
        for variant in VARIANTS:
            for loading in STROKES:
                pair = [solve(ops, data, variant, loading, sign) for sign in (-1, 1)]
                for name in ("left", "right", "diaphragm"):
                    check_balance(
                        [
                            a + b
                            for a, b in zip(pair[0][name], pair[1][name], strict=True)
                        ]
                    )
                check_balance([pair[0]["hinge_kN"] + pair[1]["hinge_kN"]])
                if variant in ("bare", "shared"):
                    for previous in pair:
                        replay = solve(
                            ops, data, variant, loading, previous["sign"], empty=True
                        )
                        if replay != previous:
                            raise ValueError(
                                "Omitted and empty top_edge plans gave different results"
                            )
                        replays += 1
                rows.extend(pair)
    finally:
        ops.wipe()
    return dict(
        **data["audit"],
        cases=rows,
        empty_list_replays=replays,
        version=ops.version(),
        script_sha256=digest(Path(__file__)),
        origin_m=ORIGIN,
        order=["Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"],
        tolerance_absolute_kN_or_kNm=TOL,
        status="LOCAL_STATIC_TRANSFER_ONLY",
        variants={
            "bare": "Two halves and six original arms without slab",
            "shared": "Two halves and six original arms with slab and fixed in-plane motions",
            "flexible": "Four added stations with slab, no interior in-plane restraints",
            "links_only": "Four added stations, no shell panels, fixed in-plane top motions",
            "distributed": "Four added stations, slab and fixed in-plane motions",
        },
        limits="Fresh signed loads. Clamped jamb cuts. Eight-panel slab patch where present. "
        "No wall flexibility, edge beam, other storeys, dynamic inertia or gravity preload.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Private M6_Edge_Kobe result directory")
    args = parser.parse_args()
    report = run_trials(args.root)
    output = args.root / "Load_Path"
    output.mkdir(exist_ok=True)
    content = json.dumps(report, allow_nan=False, indent=2)
    (output / "Opening_474.json").write_text(content + "\n", encoding="utf-8")
    rows = report["cases"]
    keys = [k for k, v in rows[0].items() if isinstance(v, (str, int, float))]
    with (output / "Opening_474.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} static trials verified. Results in {output}")


if __name__ == "__main__":
    main()
