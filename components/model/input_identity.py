"""Input identity of an exported model: which outrigger storey is really in the data a run reads.

Purpose: keep the input -> process -> output cycle honest. A run must state, from the geometry it actually loaded, which storey
carries the outrigger (conventional-outrigger CO and belt BT braces) and which carries the cap truss (CT), and must refuse to run
when the analyst declared a different storey. The storey is never fixed in code: it is derived from node elevations and brace roles.
Units: metres. No solver call, no file written here.
[REF docs/source/components/model/input_identity.py.md; roles per components/sections/brace_lot_plan.py]
"""
from bisect import bisect_right
import hashlib
import json


def storey_elevations(model_data: dict) -> list:
    """Storey elevations from the column ends, excluding intermediate wall mesh.

    [REF docs/source/components/model/input_identity.py.md]
    """
    nodes = model_data["nodes"]
    zs = {round(float(nodes[str(t)][2]), 3) for f in model_data["frames"] if f.get("category") == "COLUMN" for t in f["nodes"]}
    return sorted(zs or {round(float(xyz[2]), 3) for xyz in nodes.values()})


def input_identity(model_data: dict, *, source_edb: str | None = None) -> dict:
    """Derive outrigger storeys from the saved model nodes and brace roles.

    [REF components/sections/brace_lot_plan.py classify_model_brace_roles]
    """
    from components.sections.brace_lot_plan import classify_model_brace_roles
    if not isinstance(model_data.get("nodes"), dict) or not model_data.get("frames"):
        return dict(label="OUTRIGGER_STOREY_UNKNOWN_MODEL_DATA_HAS_NO_GEOMETRY", n_storeys=None, height_m=None, braced_levels=[],
                    outrigger_storeys=[], cap_truss_storeys=[], source_edb=source_edb)
    levels = storey_elevations(model_data)
    height = levels[-1] - levels[0]
    roles = classify_model_brace_roles(model_data) if height > 0 else {}
    by_storey = {}
    for obj, r in roles.items():
        storey = max(1, bisect_right(levels, r["z_mid_m"]) )
        lv = by_storey.setdefault(storey, dict(storey=storey, z_mid_m=r["z_mid_m"], eta=(r["z_mid_m"] - levels[0]) / height,
                                               roles={"CO": 0, "BT": 0, "CT": 0}))
        lv["roles"][r["role"]] += 1
    braced = [by_storey[k] for k in sorted(by_storey)]
    outrigger = [lv["storey"] for lv in braced if lv["roles"]["CO"]]
    cap = [lv["storey"] for lv in braced if lv["roles"]["CT"]]
    label = ("OUTRIGGER_STOREY_" + "_".join(map(str, outrigger)) if outrigger else "NO_OUTRIGGER_DETECTED") + f"_OF_{len(levels) - 1}"
    return dict(label=label, n_storeys=len(levels) - 1, height_m=height, braced_levels=braced, outrigger_storeys=outrigger,
                cap_truss_storeys=cap, source_edb=source_edb)


def verify_expected_outrigger_storeys(identity: dict, expected) -> dict:
    """Reject a mismatch with the analyst’s declared outrigger storeys.

    [REF docs/source/components/model/input_identity.py.md]
    """
    if expected is None:
        return identity
    want = sorted({int(expected)} if isinstance(expected, (int, str)) else {int(x) for x in expected})
    have = sorted(identity["outrigger_storeys"])
    if want != have:
        raise ValueError(f"Input mismatch: declared outrigger storey(s) {want} but the selected model data carry {have} "
                         f"({identity['label']}; source EDB: {identity.get('source_edb') or 'not recorded'}). "
                         "Select the export of the intended ETABS file instead of running a stale one.")
    return identity

def geometry_sha256(data):
    """Hash coordinates and member connectivity, independently of material drafts.

    [REF docs/source/components/model/input_identity.py.md]
    """
    geometry = {"nodes": {str(tag): xyz for tag, xyz in data["nodes"].items()}}
    for key in ("frames", "shells"):
        geometry[key] = [[row.get("object"), row.get("category"), row["nodes"]] for row in data.get(key, ())]
    raw = json.dumps(geometry, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def verify_assembly_identity(data, report, *, expected=None, expected_cap=None):
    """Check the geometry actually loaded against its report and declared storeys.

    [REF docs/source/components/model/input_identity.py.md]
    Historical reports can lack a model binding. A declared storey is still
    checked against geometry for those exports. The binding is all-or-nothing.
    """
    recorded = report.get("input_identity")
    if "model_geometry_sha256" in report or "input_identity" in report:
        if report.get("model_geometry_sha256") != geometry_sha256(data):
            raise ValueError("Assembly report and model geometry SHA-256 disagree. Select the matching ETABS export.")
        if not isinstance(recorded, dict):
            raise ValueError("Assembly report lacks its bound geometry identity.")
    identity = input_identity(data)
    if recorded is not None:
        for key in ("n_storeys", "outrigger_storeys", "cap_truss_storeys"):
            if recorded.get(key) != identity[key]:
                raise ValueError(f"Assembly report differs from model geometry for {key}.")
    verify_expected_outrigger_storeys(identity, expected)
    if expected_cap is not None:
        wanted = sorted(set(expected_cap))
        if wanted != identity["cap_truss_storeys"]:
            raise ValueError(f"Input mismatch: expected cap truss storey(s) {wanted}, "
                             f"assembly has {identity['cap_truss_storeys']}.")
    return identity


def parse_storeys(text):
    """Parse comma- or space-separated GUI storey numbers.

    [REF docs/source/components/model/input_identity.py.md]
    """
    tokens = text.replace(",", " ").split()
    if not tokens:
        return None
    if any(not token.isdecimal() or int(token) < 1 for token in tokens):
        raise ValueError("Enter positive storey numbers separated by spaces or commas.")
    return sorted(set(map(int, tokens)))
