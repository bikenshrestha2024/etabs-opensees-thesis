"""Fresh layout-specific elastic modal reference for coupling demand and mass audits."""

import os, sys

os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"
from paths import OUT
from Build_Regular import (
    HERE,
    load_case,
    read,
    digest,
    atomic_json,
    PROJECT_PRIMARY_32,
)

RD = HERE.parents[1] / "Export5_RC_Detailing"
sys.path.insert(0, str(RD))
import numpy as np
import openseespy.opensees as ops
import Run_M6_Graded_Kobe_Diagnostic as driver
import Run_Storey13_Coupling_Demand_OpenSeesPy as cq
from components.model.lintel_beam_hinge import (
    lintel_objects,
    model_identity,
    validate_modal_demand,
)
from components.nonlinear_time_history.source_model_handoff import (
    source_file_fingerprints,
    stage_existing_model_sources,
)
from components.model.assembly import build_complete_model
from components.shared.response_recorders import write_rows
from datetime import datetime

FRACTIONS = [0.2, 0.4, 0.6, 0.8]
COUNTS = dict(M0=0, M1=0, M2=20, M3=0, M4=20, M5=0, M6=40)
BOOK = RD.parent / "FVD_Taylor_Export5/Taylor_FVD_Export5_Sized_ETABS_Grid.xlsx"


def checked(layout):
    assert layout in COUNTS
    case = load_case(OUT / layout)
    evidence = read(OUT / f"{layout}_Direct_Verified.json")
    assert evidence["model_sha256"] == case.model_sha256 == digest(case.model_path)
    cfg = read(case.config_path)["outrigger_layout"]
    assert cfg["variant"] == layout and cfg["damped"] == bool(COUNTS[layout])
    assert len(evidence["tags"]) == len(evidence["links"]) == COUNTS[layout]
    assert evidence["workbook_sha256"] == digest(BOOK)
    assert (
        sorted(map(int, case.payload["supports"])) == sorted(PROJECT_PRIMARY_32)
        and len(case.payload["diaphragms"]) == 25
    )
    assert case.payload["regular_grid_m"] == [1.0, 1.0, 0.8]
    assert all(all(flags) for flags in case.payload["supports"].values())
    assert all(len(g["slave_node_tags"]) == 549 for g in case.payload["diaphragms"])
    return case


def directory(layout):
    return OUT / layout / "07_NONLINEAR_TIME_HISTORY" / "Kobe_1m"


def base(case, out):
    # Derive fresh stations from physical lines. Never match old generated IDs.
    archive = driver.map_edges("compatible")
    segments = {tuple(r["supports"]): r for r in archive.values()}
    anchors = set(PROJECT_PRIMARY_32)
    assert {
        n for n in ops.getFixedNodes() if abs(ops.nodeCoord(n)[2]) < 1.0e-7
    } == anchors
    edges = {}
    for n in ops.getNodeTags():
        pt = np.array(ops.nodeCoord(n))
        if n in anchors or abs(pt[2]) > 1e-7:
            continue
        matches = []
        for (a, b), r in segments.items():
            start, end = np.array(r["support_coordinates_m"])
            delta = end - start
            u = float((pt - start) @ delta / (delta @ delta))
            if not (0.0 < u < 1.0 and np.linalg.norm(start + u * delta - pt) < 1e-7):
                continue
            assert (
                a in anchors
                and b in anchors
                and np.linalg.norm(start - ops.nodeCoord(a)) < 1.0e-7
                and np.linalg.norm(end - ops.nodeCoord(b)) < 1.0e-7
            )
            weights = driver.layered.base.edge_operator(start, end, pt)
            matches.append(
                dict(
                    wall=r["wall"],
                    supports=[a, b],
                    support_coordinates_m=r["support_coordinates_m"],
                    xyz=pt.tolist(),
                    operators=[w.tolist() for w in weights],
                )
            )
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous verified line at node {n} {pt}")
        edges[n] = matches[0]
    assert not set(edges).intersection(ops.getConstrainedNodes())
    driver.verify_virtual_work(edges)
    for n, r in edges.items():
        ops.equalDOF(r["supports"][0], n, 1, 2, 3, 4, 5, 6)
    assert set(edges) <= set(ops.getConstrainedNodes())
    atomic_json(
        out / "Base_Transfer.json",
        dict(
            model=case.model_sha256,
            anchors=sorted(anchors),
            stations=edges,
            source="Reconstructed on checked restrained wall segments. Shared anchor zero motion, reactions distributed by virtual work.",
        ),
    )
    print("base", len(anchors), len(edges), flush=True)
    return edges


def edge_case(layout):
    """Load the separate derived case only after its complete five-state gravity audit."""
    from edge_report import checked as verify

    if layout != "M6":
        raise ValueError("This workflow is specific to the requested M6 pair")
    home = OUT.parent
    evidence = verify(home / "Edge_Beams" / "Gravity", layout, COUNTS[layout])
    case = load_case(home / "M6_Edge_Kobe" / "Layouts" / layout)
    if (
        case.model_sha256 != evidence["model_sha256"]
        or case.config_sha256 != evidence["config_sha256"]
        or sorted(map(int, case.payload["supports"])) != sorted(PROJECT_PRIMARY_32)
        or len(case.payload["diaphragms"]) != 25
        or any(len(g["slave_node_tags"]) != 667 for g in case.payload["diaphragms"])
        or sum(bool(e.get("edge_beam")) for e in case.payload["frames"]) != 600
    ):
        raise ValueError("M6 geometry or gravity identity mismatch")
    return case


def derive(dest, layout, nmodes, *, audit_only=False, edge=False):
    case = edge_case(layout) if edge else checked(layout)
    source = read(OUT / layout / "OpenSees_Complete_Model_Config_V118.json")[
        "outrigger_layout"
    ]
    basis = max(
        (RD / "Storey13_OpenSeesPy_ESM_MRSM").glob(
            "*/MRSM/Linear_Combination_Source.json"
        )
    )
    spectrum = read(basis)
    assert (
        spectrum["model_sha256"] == source["source_sha256"][case.model_path.name]
        and "OPENING_CORNERS" in spectrum["stiffness_basis"]
    )
    controls = RD / "Kobe_Coupling_Wall_Corner_Transfer_Trial.json"
    old = read(controls)
    os.environ.update(
        OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
        OPENSEES_LINTEL_BEAM_HINGE="TBI",
        OPENSEES_LINTEL_ELASTIC_FACTOR="",
    )
    assert old["top_edge_transfer"]["fractions"] == FRACTIONS
    model = dest / "model"
    stage_existing_model_sources(
        case.root, model, expected_fingerprints=source_file_fingerprints(case.root)
    )
    report = build_complete_model(
        model,
        mode="elastic",
        preload=False,
        first_order=True,
        limit_state="ULS",
        lintel_top_edge_fractions=FRACTIONS,
    )
    base(case, dest)
    objects = set(lintel_objects())
    assert (
        set(report["lintel_hinge_tags"]) == objects
        and len(objects) == 100
        and len(report["lintel_top_edge_tags"]) == 400
    )
    assert sum(ops.eleType(t) == "ShellMITC4" for t in ops.getEleTags()) == (
        19050 if edge else 16250
    )
    assert all(
        e["properties"]["material"] == "M45"
        for e in case.payload["shells"]
        if e["object"] in objects
    )
    for tag in ops.getPatterns():
        ops.remove("loadPattern", tag)
    assert not ops.getPatterns()
    cfg = cq.spectrum_inputs(dict(spectrum["site"], limit_state="ULS", damping=0.05))
    print("CQC started", datetime.now(), flush=True)
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if audit_only:
        from participation import check_mass

        return check_mass(ops, case, dest, layout, nmodes)
    result = cq._solve(ops, report, cfg, nmodes, ("X", "Y"))
    result.update(
        model_identity(model),
        basis="TBI",
        spectrum_config=cfg,
        support_case="PHYSICAL_32",
        seismic_mass_policy="SOURCE_DISTRIBUTED",
        source_edb_sha256=case.source_edb_sha256,
        engineering_acceptance="RESEARCH_ONLY",
        geometry=dict(old["geometry"], fck_mpa=45.0),
        source=layout
        + " one-metre OpenSeesPy native CQC coupling shear, original steel diagonals before device substitution",
        input_identity=report["input_identity"],
        geometry_and_detailing_controls_sha256=digest(controls),
        frame_detailing_trial=old["frame_detailing_trial"],
        top_edge_transfer=old["top_edge_transfer"],
        wall_research_overrides=old["wall_research_overrides"],
        wall_slab_links=0,
        wall_return_stations=0,
        wall_corner_links=0,
        connection_basis="Shared nodes, no legacy edge or corner penalties",
        site_reference_sha256=digest(basis),
    )
    atomic_json(dest / "Modal_Check.json", result)
    validate_modal_demand(
        result,
        model_dir=model,
        basis="TBI",
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    write_rows(dest / "CQC_Shear.csv", result["lintels"])
    atomic_json(dest / "Demand.json", result)
    print("CQC complete", datetime.now(), result["modal_mass_gate"], flush=True)
    ops.wipe()


if __name__ == "__main__":
    import psutil

    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    layout = sys.argv[1]
    nmodes = int(sys.argv[2]) if len(sys.argv) > 2 else 96
    edge = "--edge" in sys.argv
    target = OUT.parent / "M6_Edge_Kobe" if edge else directory(layout)
    dest = target / f"Modal_{nmodes}"
    dest.mkdir(exist_ok=False, parents=True)
    derive(dest, layout, nmodes, edge=edge)
    import Watch_Kobe_Layout_Comparison as watch

    watch.M6 = target / "Layouts/M6" if edge else OUT / "M6"
    watch.qualify_layout_hinge(layout, dest / "Demand.json")
    atomic_json(
        dest / "Verified.json", dict(demand=digest(dest / "Demand.json"), layout=layout)
    )
