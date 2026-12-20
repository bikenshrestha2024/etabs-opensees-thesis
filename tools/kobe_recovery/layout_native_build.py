"""Build a fitted M0–M5 research domain using its own gravity, CQC and device evidence.

[REF layout_native_build.py.md, One_Metre/RevisionDriver/history.py::build]
The caller owns the isolated pinned runtime, fitted material context and transient loop.
"""

import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from . import m6_shared_modal as modal
from .m6_shared_modal import require
from .m6_wall_law_trial import LAW

# All braced positions start as steel. Only the scheduled core diagonals change.
DIAGONALS = {"M0": 0, "M1": 20, "M2": 20, "M3": 56, "M4": 56, "M5": 112}


def expected_elements(layout):
    require(layout in modal.FITTED_LAYOUTS, "Use M0 through M5")
    links = 20 if layout in ("M2", "M4") else 0
    return Counter(
        ShellMITC4=4250,
        ShellDKGQ=14800,
        ForceBeamColumn3d=5550,
        ElasticBeam3d=600,
        ElasticTimoshenkoBeam3d=200,
        ZeroLength=100,
        CorotTruss=DIAGONALS[layout] - links,
        TwoNodeLink=links,
    )


def edge_case(h, layout):
    """Read the fitted gravity assembly, never the original coarse slab or M6 model."""
    one = Path.cwd().resolve()
    require(h.OUT.resolve() == one / "Layouts", "Wrong One_Metre workspace")
    demand = modal.verify_inputs(one, layout)
    root = demand.parents[1] / "Gravity"
    m = sys.modules[h.edge_case.__module__]
    case = modal.gravity(root, m, layout)
    model = case.payload
    require(
        case.root.resolve() == root / "model"
        and h.COUNTS[layout] == expected_elements(layout)["TwoNodeLink"]
        and model["regular_grid_m"] == [1.0, 1.0, 0.8]
        and all(all(flags) for flags in model["supports"].values())
        and sum(bool(e.get("edge_beam")) for e in model["frames"]) == 600
        and sum(e["category"] == "BRACE" for e in model["frames"]) == DIAGONALS[layout]
        and len(model["shells"]) == 19450
        and sum(e["category"] == "SHEAR WALL" for e in model["shells"]) == 4650,
        "Wrong fitted layout, edge beams or source mesh",
    )
    return case


def kobe_motion(h, case, layout, orientation):
    """Use the checked parent Studio catalog without copying it into derived inputs."""
    import numpy as np

    require(layout in modal.FITTED_LAYOUTS, "Use M0 through M5")
    edge = h.read(case.config_path)["core_edge_option"]
    parent = h.OUT / layout
    files = h.source_file_fingerprints(parent)
    require(
        edge["layout"] == layout
        and files == edge["source_files"]
        and files[modal.MODEL_DATA] == edge["parent_sha256"],
        "Changed Studio motion parent",
    )
    identity = SimpleNamespace(
        root=parent,
        model_sha256=files[modal.MODEL_DATA],
        config_sha256=files[modal.MODEL_CONFIG],
        source_edb_sha256=case.source_edb_sha256,
    )
    (motion,) = [
        r for r in h.driver.linked_gui_pairs(identity) if r["pair_id"] == "Kobe"
    ]
    pair, values, steps = h._trial_motion(
        Path(motion["x_path"]), Path(motion["y_path"]), 40.94, orientation
    )
    require(
        orientation in ("XY", "YX")
        and pair["event"] == "Kobe"
        and pair["target_soil"] == "C"
        and pair["runtime_dt_s"] == 0.01
        and pair["runtime_duration_s"] == 40.94
        and pair["additional_spectral_scale"] == 1.0
        and pair["source_sha256_A"] == motion["x_sha256"]
        and pair["source_sha256_B"] == motion["y_sha256"]
        and steps == 4094
        and len(values) == 2
        and all(len(v) == 4095 and np.isfinite(v).all() for v in values),
        "Wrong Kobe pair or duration",
    )
    return pair, values, steps


def check_links(layout, plan, proof, inventory):
    """Check ordered endpoints and the per-axis nominal properties for every device."""
    count = expected_elements(layout)["TwoNodeLink"]
    direct = {r["solver_tag"]: r for r in proof["links"]}
    actual = {r["tag"]: r for r in inventory}
    require(
        len(direct)
        == len(proof["links"])
        == len(actual)
        == len(inventory)
        == len(plan["links"])
        == count
        and sorted(direct)
        == sorted(actual)
        == sorted(r["tag"] for r in plan["links"])
        == proof["tags"],
        "Wrong device count or position",
    )
    if not count:
        return {}
    require(
        plan["bound"] == "nominal"
        and Counter(r["axis"] for r in plan["links"]) == {"X": 8, "Y": 12},
        "Expected nominal storey 13 X/Y groups",
    )
    selected = {}
    for link in plan["links"]:
        tag = link["tag"]
        ref, device = direct[tag], actual[tag]
        group = "C" if link["axis"] == "X" else "D"
        card = {k: ref[k] for k in ("K", "Cd", "alpha")}
        require(
            link["solver_tag"] == tag
            and link["level"] == ref["storey"] == 13
            and ref["host"] == "CO"
            and link["group"] == group
            and link["nodes"]
            == [ref["node_i"], ref["node_j"]]
            == [device["node_i"], device["node_j"]]
            and link["source_frame"] == ref["source_frame"] == device["source_frame"]
            and link["bay"] == ref["bay"]
            and link["axis"] == ref["axis"]
            and device["kind"] == "FVD"
            and device["parameters"] == card
            and all(plan["groups"][group][k] == v for k, v in card.items()),
            f"{layout} nominal assignment changed at device {tag}",
        )
        selected[group] = plan["groups"][group]
    return selected


def device_plan(h, case, layout):
    """Bind the nominal workbook to the same layout used for its five gravity states."""
    from components.nonlinear_time_history.taylor_case import (
        BOOK,
        OVERRIDES,
        REVIEW,
        _resolve,
    )

    count = expected_elements(layout)["TwoNodeLink"]
    fingerprints = h.source_file_fingerprints(case.root)
    proof = h.read(h.OUT / f"{layout}_Direct_Verified.json")
    gravity = h.read(case.root.parent / "Verified.json")
    assigned = h.read(case.root.parent / "Devices.json")
    require(
        not {BOOK, REVIEW, OVERRIDES}.intersection(fingerprints)
        and proof["layout"] == gravity["layout"] == layout
        and gravity["parent_sha256"] == proof["model_sha256"]
        and gravity["model_sha256"]
        == assigned["model_sha256"]
        == fingerprints[modal.MODEL_DATA]
        == case.model_sha256
        and fingerprints[modal.MODEL_CONFIG] == case.config_sha256
        and proof["workbook_sha256"] == assigned["workbook_sha256"] == h.digest(h.BOOK)
        and sum(proof["truss_diagonals"].values()) == DIAGONALS[layout],
        "Fitted case differs from the registered layout",
    )
    plan = {
        "links": [],
        "groups": {},
        "model_sha256": case.model_sha256,
        "connectivity_sha256": fingerprints["OpenSees_Element_Connectivity.json"],
    }
    if count:
        plan = _resolve(case.root, h.BOOK, "nominal", layout_trial=True)
        require(
            plan["model_sha256"] == case.model_sha256
            and plan["workbook_sha256"] == proof["workbook_sha256"]
            and all(fingerprints.get(k) == v for k, v in plan["source_sha256"].items()),
            "Source changed during nominal device binding",
        )
    plan["source_sha256"] = fingerprints
    groups = check_links(layout, plan, proof, assigned["links"])
    return plan, proof, groups


def reaction_reader(ops, base_edges):
    """Transfer all six reaction components with the transpose of each kinematic map."""
    import numpy as np

    reactions = defaultdict(list)
    for node, station in base_edges.items():
        for anchor, matrix in zip(
            station["supports"], station["operators"], strict=True
        ):
            reactions[anchor].append((node, np.asarray(matrix).T))

    def recovered(tag, dof=None):
        vector = np.array(ops.nodeReaction(tag), dtype=float, copy=True)
        for node, transform in reactions.get(tag, ()):
            vector += transform @ np.asarray(ops.nodeReaction(node))
        return vector.tolist() if dof is None else float(vector[dof - 1])

    return recovered


def _coupling(h, case, staged):
    """Bind the actual frame and wall options to the same controls as the CQC run."""
    source = h.RD / "Kobe_Coupling_Wall_Corner_Transfer_Trial.json"
    request = h.read(staged)
    controls = h.read(source)
    require(
        request["geometry_and_detailing_controls_sha256"] == h.digest(source)
        and request["geometry"] == dict(controls["geometry"], fck_mpa=45.0)
        and request["frame_detailing_trial"] == controls["frame_detailing_trial"]
        and request["wall_research_overrides"] == controls["wall_research_overrides"]
        and request["header_attachment"] == "SHARED_NODES"
        and "top_edge_transfer" not in request
        and "wall_corner_transfer" not in request,
        "Unexpected frame, wall or coupling controls",
    )
    return h._rc_coupling_inputs(case, staged)


def _assemble(h, case, plan, out, rc):
    """Use the same local wall factory interception as RevisionDriver/history.py."""
    cages, zones = h.remap(case)
    peer = h.layered.core.peer_single_source()
    props = {
        tuple(row["nodes"]): row["properties"]
        for row in case.payload["shells"]
        if row["category"] == "SHEAR WALL"
    }
    require(
        len(props) == 4650 and len(zones) == 3000,
        "Changed wall or confinement coverage",
    )
    sections, walls = {}, []
    add = h.ops.element

    def wall_element(kind, tag, *args):
        if kind != "E_SFI_MVLEM_3D":
            return add(kind, tag, *args)
        nodes = tuple(args[:4])
        if not walls:
            h.layered.core._define_layered_wall(
                h.layered.LayeredSectionTags(), props[nodes], peer
            )
        section = h.layered.WALL_SECTION
        if zone := zones.get(nodes):
            section = h.confined.OFFSET + 2 * len(sections)
            row = h.confined.section(
                h.ops, section, props[nodes], cages[zone["source_object"]], zone, peer
            )
            require(
                row.get("matrix") == LAW and row.get("parameters_kPa"),
                "Missing fitted boundary matrix",
            )
            sections[str(tag)] = row
        walls.append(tag)
        return add("ShellMITC4", tag, *nodes, section)

    slab = (
        h.RD
        / "Storey13_Desktop_Source_Export/01_ETABS_EXPORT/05_AUDITS/OpenSees_Area_Section_Assignment_Audit.csv"
    )
    with patch.object(h.ops, "element", wall_element):
        report, _ = h._build_trial_domain(
            case,
            plan,
            out / "model",
            rc_coupling=rc,
            thin_floor_audit=slab.read_bytes(),
        )
    require(len(sections) == len(zones), "Incomplete confined wall panel coverage")
    floor = report["thin_floor_trial"]
    require(
        floor["element"] == "ShellDKGQ"
        and floor["section"] == "ElasticMembranePlateSection"
        and floor["panels"] == 14800
        and floor["objects"] == 350
        and floor["bending_factor"] == 0.25
        and floor["source_sha256"] == h.digest(slab),
        "Unexpected thin-floor evidence",
    )
    h.atomic_json(out / "Confined_Wall_Panels.json", {"panel_assignments": sections})
    h.atomic_json(
        out / "Layered_Core_Transfer.json",
        {
            "wall_section": {"section_tag": h.layered.WALL_SECTION},
            "wall_tags": walls,
            "model_sha256": case.model_sha256,
            "confined_boundary_panel_count": len(sections),
        },
    )
    return report, walls


def _contacts(h, case, layout, out, walls, report, devices):
    ops = h.ops
    mapping = h.read(out / "model" / h.MAP_FILE)
    gravity_map = h.read(case.root / h.MAP_FILE)
    native = {tag: ops.eleType(tag) for tag in ops.getEleTags()}
    require(
        Counter(native.values()) == expected_elements(layout)
        and len(walls) == 4250
        and set(walls) == {t for t, k in native.items() if k == "ShellMITC4"}
        and sorted(t for t, k in native.items() if k == "TwoNodeLink") == devices
        and len(report["lintel_hinge_tags"]) == 100
        and not report["lintel_top_edge_tags"]
        and {t for t, k in native.items() if k == "ZeroLength"}
        == set(report["lintel_hinge_tags"].values())
        and all(
            len(mapping["AREA:" + oid]) == 9
            and mapping["AREA:" + oid][2] == t
            and mapping["AREA:" + oid] == gravity_map["AREA:" + oid]
            for oid, t in report["lintel_hinge_tags"].items()
        )
        and mapping["AREA:405"] == gravity_map["AREA:405"]
        and all(ops.eleNodes(t) for t in native),
        "Changed nonlinear elements, hinge topology or node membership",
    )
    edges = h.base(case, out)
    require(
        len(edges) == 23
        and h.read(out / "Base_Transfer.json")
        == h.read(case.root.parent / "Base_Transfer.json"),
        "Gravity and transient base transfers differ",
    )
    slaves = {int(n) for d in case.payload["diaphragms"] for n in d["slave_node_tags"]}
    slabs = {
        int(n)
        for p in case.payload["shells"]
        if p["category"] != "SHEAR WALL"
        for n in p["nodes"]
    }
    shared = {n for t in walls for n in ops.eleNodes(t)} & slaves
    require(
        len(slaves) == 25 * 667
        and slaves <= set(ops.getConstrainedNodes())
        and slaves == slabs
        and len(shared) == 925,
        "Unexpected diaphragm or slab attachment",
    )
    h.atomic_json(
        out / "Native_Contact_Check.json",
        {
            "shared_wall_joints": len(shared),
            "slab_joints": len(slabs),
            "join": "common tag",
        },
    )
    return {"edges": edges, "shared_nodes": sorted(shared)}, mapping["AREA:405"]


def build(h, out, orientation, *, target, layout, layout_demand, wall_flags):
    """Return the ten fields consumed by the pinned Kobe transient driver."""
    require(
        target == 40.94
        and orientation in ("XY", "YX")
        and not wall_flags
        and not sys.flags.optimize,
        "Expected full Kobe with fitted controls",
    )
    root, dest = modal._folders(Path.cwd(), layout)
    path = dest / "Demand.json"
    require(
        Path(layout_demand).absolute() == path and path.resolve() == path,
        "Wrong layout demand path",
    )
    case = edge_case(h, layout)
    pair, values, steps = kobe_motion(h, case, layout, orientation)
    plan, proof, groups = device_plan(h, case, layout)
    staged = out / f"{layout}_Coupling_Research_Demand.json"
    with staged.open("xb") as stream:
        stream.write(path.read_bytes())
    require(
        h.digest(staged) == h.read(dest / "Verified.json")["demand"],
        "Staged coupling demand changed",
    )
    rc = _coupling(h, case, staged)
    h.atomic_json(
        out / "FVD_Sizing.json",
        {
            "layout": layout,
            "basis": "NOMINAL_WORKBOOK" if groups else "NO_DEVICES",
            "groups": groups,
            "workbook_sha256": proof["workbook_sha256"],
            "engineering_acceptance": "RESEARCH_ONLY",
        },
    )
    h.atomic_json(
        out / "Native_Device_Assignment.json",
        {
            "layout": layout,
            "active": len(plan["links"]),
            "selected": groups,
            "links": plan["links"],
            "model_sha256": case.model_sha256,
            "workbook_sha256": proof["workbook_sha256"],
        },
    )
    report, walls = _assemble(h, case, plan, out, rc)
    inventory = h._attach_devices(h.ops, plan, expected_count=h.COUNTS[layout])
    check_links(layout, plan, proof, inventory)
    devices = sorted(r["tag"] for r in inventory)
    repair, wall_405 = _contacts(h, case, layout, out, walls, report, devices)
    supports = sorted(h.PROJECT_PRIMARY_32)
    expected = {
        "physical_supports": supports,
        "wall_mesh_points": sorted(repair["edges"]),
        "rayleigh_calibration": {"active_fvd_tags": devices},
        "model_sha256": case.model_sha256,
    }
    scope = {
        "layout": layout,
        "model_sha256": case.model_sha256,
        "physical_supports": supports,
        "active_fvd_tags": devices,
        "motion": pair,
        "orientation": orientation,
        "grid_m": case.payload["regular_grid_m"],
        "wall_panels": len(walls),
        "boundary_panels": 3000,
        "slab_panels": 14800,
        "edge_members": 50,
        "shear_hinges": 100,
        "header_attachment": "SHARED_NODES",
        "wall_405_panel_tags": wall_405,
        "recovery_sha256": h.digest(
            Path(sys.modules[h.native_advance.__module__].__file__)
        ),
        "energy_sha256": h.digest(
            Path(sys.modules[h.driver.EnergyBalanceRecorder.__module__].__file__)
        ),
        "driver_sha256": h.digest(Path(h.driver.__file__)),
        "builder_sha256": h.digest(Path(h.__file__)),
        "layout_builder_sha256": h.digest(Path(__file__)),
        "input_sha256": h.digest(staged),
        "gravity_sha256": h.digest(root / "Verified.json"),
        "source_edb_sha256": case.source_edb_sha256,
        "formulation": "Nonlinear layered ShellMITC4 walls, elastic ShellDKGQ slabs, rigid floor, confined RC frames",
        "hinge_reference": f"{layout} 1 m elastic first-order CQC, steel reference, ShellMITC4 floor with 0.25 bending factor",
        "slab_audit": report["thin_floor_trial"],
    }
    return (
        case,
        pair,
        values,
        steps,
        inventory,
        report,
        expected,
        scope,
        repair,
        reaction_reader(h.ops, repair["edges"]),
    )
