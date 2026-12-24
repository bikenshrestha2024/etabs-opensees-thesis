"""Independent OpenSeesPy readback of a converted linear model, in a dedicated worker.

[REF docs/source/components/model/linear_domain.py.md]
"""
import argparse
from collections import Counter
import csv
from datetime import datetime
from html import escape
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from components.model.support_case_contract import PROJECT_PRIMARY_32, require_runtime_support_case
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def read_domain(ops, model, plan, hosts, supports):
    """Compare the source plus the replay plan with the actual OpenSees domain.

    [REF https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html]
    [REF docs/source/components/model/linear_domain.py.md]
    """
    expected = {int(k): xyz for k, xyz in model["nodes"].items()}
    masters = {g["master_tag"]: g["master_xyz"] for g in model["diaphragms"]}
    slaves = {n: g["master_tag"] for g in model["diaphragms"] for n in g["slave_node_tags"]}
    _require(len(slaves) == sum(len(g["slave_node_tags"]) for g in model["diaphragms"]),
             "Repeated diaphragm assignment")
    extra = {int(k): xyz for k, xyz in plan.get("new_nodes", {}).items()}
    fixed = {n: [1, 2, 3, 4, 5, 6] for n in supports}
    fixed.update({n: [3, 4, 5] for n in masters})
    _require(len(expected | masters | extra) == len(expected) + len(masters) + len(extra), "Duplicate node")
    expected.update(masters)
    expected.update(extra)
    tags = sorted(ops.getNodeTags())
    _require(set(tags) == expected.keys(), "OpenSees node inventory changed")
    _require(set(ops.getFixedNodes()) == fixed.keys(), "Unexpected support or master fixity")
    _require(set(ops.getRetainedNodes()) == masters.keys() and set(ops.getConstrainedNodes()) == slaves.keys(),
             "Unexpected diaphragm nodes")
    nodes = []
    for tag in tags:
        xyz = ops.nodeCoord(tag)
        _require(len(xyz) == 3 and math.dist(xyz, expected[tag]) < 1.e-9, f"Node coordinates differ at {tag}")
        if tag in fixed:
            _require(sorted(ops.getFixedDOFs(tag)) == fixed[tag], f"Check fixed DOFs at {tag}")
        if tag in slaves:
            _require(list(ops.getRetainedNodes(tag)) == [slaves[tag]], f"Wrong diaphragm master at {tag}")
            _require(sorted(ops.getConstrainedDOFs(tag)) == [1, 2, 6], f"Check diaphragm DOFs at {tag}")
        role = ("master" if tag in masters else "support" if tag in fixed else
                "wall return" if tag in extra else "diaphragm" if tag in slaves else "structural")
        nodes.append(dict(node=tag, x_m=xyz[0], y_m=xyz[1], z_m=xyz[2], role=role,
                          source_master=slaves.get(tag, ""), fixed=" ".join(map(str, fixed.get(tag, [])))))

    inventory = {}
    for i, frame in enumerate(model["frames"], FRAME_SOLVER_TAG_BASE):
        if str(frame["object"]) not in hosts:
            inventory[i] = (frame["category"], frame["object"], frame["nodes"])
    for i, shell in enumerate(model["shells"], FRAME_SOLVER_TAG_BASE + len(model["frames"])):
        inventory[i] = (shell["category"], shell["object"], shell["nodes"])
    for split in plan.get("splits", []):
        group, source, parent = inventory.pop(split["parent"])
        _require(parent == split["parent_nodes"], "Incorrect shell parent")
        for tag, child in split["children"]:
            _require(tag not in inventory, f"Duplicate split {tag}")
            inventory[tag] = (group, source, child)
    for link in plan.get("connectors", []):
        _require(link["tag"] not in inventory, "Duplicate wall connector")
        inventory[link["tag"]] = (link["kind"], "", link["nodes"])
    actual = sorted(ops.getEleTags())
    _require(set(actual) == inventory.keys(), "OpenSees element inventory changed")
    rows, adjacent = [], {n: set() for n in expected}
    for tag in actual:
        group, source, original = inventory[tag]
        conn, kind = list(ops.eleNodes(tag)), ops.eleType(tag)
        _require(conn == original and len(set(conn)) == len(conn) and set(conn) <= expected.keys(),
                 f"OpenSees connectivity differs at {tag}")
        if group in ("wall-slab", "wall-corner"):
            _require(kind == "ASDEmbeddedNodeElement", f"Unexpected connector type at {tag}")
        elif len(conn) == 4:
            _require(kind == "ShellMITC4", f"Unexpected shell type at {tag}")
        else:
            _require(len(conn) == 2 and kind in ("ElasticBeam3d", "ElasticTimoshenkoBeam3d", "ForceBeamColumn3d"),
                     f"Unexpected frame type at {tag}")
        for n in conn:
            adjacent[n].update(conn)
        rows.append(dict(element=tag, opensees_type=kind, family=group, source=source,
                         **{f"node_{k+1}": conn[k] if k < len(conn) else "" for k in range(5)}))
    # Count paths through actual structural elements, excluding the rigid-floor ties.
    reached, stack = set(supports), list(supports)
    while stack:
        more = adjacent[stack.pop()] - reached
        reached.update(more)
        stack.extend(more)
    missing = expected.keys() - masters.keys() - reached
    _require(not missing, f"Nodes without a path to a support: {sorted(missing)[:10]}")
    return nodes, rows


def _write(path, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def inspect_layout(folder, out):
    """Rebuild three unloaded domains. No response or acceptance is inferred.

    [REF docs/source/components/model/linear_domain.py.md]
    """
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.model.damper_hosts import require_hosts
    from components.model.elastic_wall_edges import plan_for_model
    from components.nonlinear_time_history.source_model_handoff import source_file_fingerprints, stage_existing_model_sources
    from components.ui.opensees_studio_case import load_case

    case = load_case(folder)
    settings = json.loads(case.config_path.read_bytes())
    layout = settings["outrigger_layout"]
    _require(layout["variant"] == folder.name, f"Wrong layout in {folder}")
    hosts = require_hosts(folder, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                          layout=layout)["frames"]
    _require(len(hosts) == {"M2": 20, "M4": 20, "M6": 40}.get(folder.name, 0), "Unexpected FVD hosts")
    plan = settings.get("elastic_wall_edge_plan")
    if plan:
        plan = plan_for_model(plan, case.payload, layout)
    profiles = (("GRAVITY_1.0D_1.0L", "ULS"), ("SEISMIC_SOURCE", "ULS"), ("SEISMIC_SOURCE", "SLS"))
    variables = dict(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                     OPENSEES_GRAVITY_GUI_MODE="", OPENSEES_GRAVITY_PROFILE="")
    before = {k: os.environ.get(k) for k in variables}
    snapshots = None
    try:
        with TemporaryDirectory(prefix="mesh-") as tmp:
            local = Path(tmp) / "model"
            stage_existing_model_sources(folder, local, expected_fingerprints=source_file_fingerprints(folder))
            os.environ.update(variables)
            for profile, state in profiles:
                os.environ["OPENSEES_GRAVITY_PROFILE"] = profile
                built = build_complete_model(local, mode="elastic", preload=False, limit_state=state, damper_hosts=hosts)
                require_runtime_support_case("PHYSICAL_32", built)
                current = read_domain(ops, case.payload, plan or {}, hosts, PROJECT_PRIMARY_32)
                _require(snapshots is None or snapshots == current, f"Mesh differs for {profile} {state}")
                snapshots = current
    finally:
        ops.wipe()
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    nodes, elements = snapshots
    _write(out / f"{folder.name}_Nodes.csv", nodes)
    _write(out / f"{folder.name}_Elements.csv", elements)
    counts = Counter(e["opensees_type"] for e in elements)
    return dict(layout=folder.name, opensees=ops.version(), nodes=len(nodes), elements=len(elements),
                frames=sum(e["node_3"] == "" for e in elements), shells=counts["ShellMITC4"],
                connectors=counts["ASDEmbeddedNodeElement"], omitted_hosts=len(hosts), supports=len(PROJECT_PRIMARY_32),
                model=case.model_sha256, config=case.config_sha256)


def main(argv=None):
    """[REF docs/source/components/model/linear_domain.py.md]"""
    from components.model.outrigger_layout import PRESETS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layouts", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args(argv)
    root = args.layouts.resolve()
    out = root / "OpenSees_mesh" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    results = [inspect_layout(root / name, out) for name in PRESETS]
    _write(out / "Domains.csv", results)
    page = out / "Mesh.html"
    cols = list(results[0])[:-2]
    rows = []
    for r in results:
        name = r["layout"]
        cells = "".join(f"<td>{escape(str(r[k]))}</td>" for k in cols)
        links = "".join(f'<td><a href="{name}_{k}.csv">{k}</a></td>' for k in ("Nodes", "Elements"))
        rows.append(f"<tr>{cells}{links}</tr>")
    heading = "".join(f"<th>{k.replace('_', ' ')}</th>" for k in cols)
    page.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>OpenSees mesh</title>
<style>body{{font:16px/1.6 system-ui;color:#19354b;max-width:1100px;margin:4% auto}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.55em;text-align:right}}
th{{background:#19354b;color:white}}tr:nth-child(even){{background:#eaf3f3}}a{{color:#076859}}</style>
<h1>OpenSees mesh by layout</h1><p>Gravity, ULS and SLS builds matched the converted data and reviewed wall-edge plan.
Every structural node has a path to a physical support through elements. Diaphragm masters are counted separately from supports.</p>
<table><thead><tr>{heading}<th colspan="2">Solver tags</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p><a href="Domains.csv">Model and configuration hashes</a>. The node coordinates are in metres.
Element nodes appear in OpenSees order. These are unloaded builds. Check stiffness, forces, stability and design separately.</p></html>""",
                    encoding="utf-8")
    print(page, flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
