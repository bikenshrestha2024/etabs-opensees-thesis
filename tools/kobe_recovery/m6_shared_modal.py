"""One isolated 96-mode M6 CQC calculation for the shared-header alternative.

[REF components/model/lintel_demand_opensees.py and One_Metre/edge_modal.py]
Run as a dedicated process in the private one-metre workspace, never a solver worker.
"""

import csv
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def review_demands(result, objects):
    rows = result["lintels"]
    require(
        result.get("header_attachment") == "SHARED_NODES"
        and "top_edge_transfer" not in result,
        "Wrong connection basis",
    )
    require(
        len(rows) == len(objects) == 100
        and {r["object"] for r in rows} == set(objects),
        "Incomplete or repeated coupling IDs",
    )
    require(
        result["modal_mass_gate"] == "PASS_90_PERCENT"
        and all(
            0.9 <= result["effective_modal_mass_ratio"][a] <= 1.000001 for a in "XY"
        )
        and len(result["periods_s"]) == 96
        and all(math.isfinite(t) and t > 0 for t in result["periods_s"]),
        "Incomplete modal basis",
    )
    for row in rows:
        obj = objects[row["object"]]
        v = {a: row[f"v_{a}_kN"] for a in "XY"}
        require(
            all(row[k] == obj[k] for k in ("story", "bay"))
            and all(math.isfinite(x) and x >= 0 for x in v.values())
            and 0 < row["vu_kN"] == max(v.values()) == v.get(row["governing_axis"]),
            "Demand envelope mismatch",
        )
    return {
        "count": len(rows),
        "by_axis": dict(Counter(r["governing_axis"] for r in rows)),
        "minimum": min(rows, key=lambda r: r["vu_kN"]),
        "maximum": max(rows, key=lambda r: r["vu_kN"]),
    }


def gravity(root, m):
    rec = m.read(root / "Verified.json")
    require(
        rec.get("header_attachment") == "SHARED_NODES"
        and rec["layout"] == "M6"
        and (rec["supports"], rec["mapped"], rec["devices"]) == (32, 23, 40)
        and set(rec["states"]) == {"Full", "Self", "Edge", "Slab", "Seismic"}
        and not (root / "Failure.txt").exists(),
        "Require shared-node five-state gravity",
    )
    for name, sha in rec["artifacts"].items():
        path = (root / name).resolve()
        require(
            path.is_relative_to(root.resolve()) and m.digest(path) == sha,
            f"Changed gravity input {name}",
        )
    for state, record in rec["states"].items():
        require(
            record == m.read(root / f"{state}.json")
            and all(abs(v) < 1.0e-4 for v in record["error_kN_kNm"]),
            "Gravity residual or receipt mismatch",
        )
        with (root / f"{state}_Supports.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            rows = list(csv.DictReader(f))
        require(
            len(rows) == 32
            and abs(math.fsum(float(r["Fz_kN"]) for r in rows) - record["applied_kN"])
            < 1.0e-4,
            "Support reaction check failed",
        )
    case = m.load_case(root / "model")
    require(
        case.model_sha256 == rec["model_sha256"]
        and case.config_sha256 == rec["config_sha256"]
        and set(map(int, case.payload["supports"])) == set(m.PROJECT_PRIMARY_32)
        and len(case.payload["diaphragms"]) == 25
        and all(len(g["slave_node_tags"]) == 667 for g in case.payload["diaphragms"]),
        "Wrong shared M6 geometry",
    )
    return case


class TracedOps:
    """Pass solver calls through unchanged and count completed static steps."""

    def __init__(self, op):
        self.op = op
        self.steps = 0

    def __getattr__(self, name):
        return getattr(self.op, name)

    def analyze(self, n):
        code = self.op.analyze(n)
        if not code:
            self.steps += n
            if self.steps == 1 or self.steps % 16 == 0:
                print(f"Completed {self.steps}/192 modal force cases", flush=True)
        return code


def run():
    here = Path(__file__).resolve().parent
    repo = here.parents[3] / "edge-gravity-main"
    require(
        (here / "edge_modal.py").is_file() and (repo / "components").is_dir(),
        "Stage this script in the private One_Metre folder",
    )
    os.environ.update(
        KOBE_REVIEW_WORKER="1",
        KOBE_WORKER_REPO=str(repo),
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
        NUMEXPR_NUM_THREADS="1",
        OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE",
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
        OPENSEES_LINTEL_BEAM_HINGE="TBI",
        OPENSEES_LINTEL_ELASTIC_FACTOR="",
    )
    import edge_modal as m
    import psutil
    from Check_M6_Constitutive_Reversals import element_cycle, shear_coupon, write_csv
    from paths import REPO

    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan

    require(REPO == repo and not sys.flags.optimize, "Unexpected implementation")
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    print("Available GiB", psutil.virtual_memory().available / 2**30, flush=True)
    home = here / "M6_Edge_Kobe" / "Load_Path"
    root = home / "SharedGravity" / "M6"
    dest = home / "SharedModal"
    case = gravity(root, m)
    basis = max(
        (m.RD / "Storey13_OpenSeesPy_ESM_MRSM").glob(
            "*/MRSM/Linear_Combination_Source.json"
        )
    )
    spectrum = m.read(basis)
    source = m.read(case.config_path)["outrigger_layout"]
    require(
        spectrum["model_sha256"] == source["source_sha256"][case.model_path.name]
        and "OPENING_CORNERS" in spectrum["stiffness_basis"],
        "Unverified spectrum basis",
    )
    controls = m.RD / "Kobe_Coupling_Wall_Corner_Transfer_Trial.json"
    old = m.read(controls)
    cfg = m.cq.spectrum_inputs(dict(spectrum["site"], limit_state="ULS", damping=0.05))
    objects = m.lintel_objects()
    model = dest / "model"
    dest.mkdir(exist_ok=False)
    m.stage_existing_model_sources(
        case.root, model, expected_fingerprints=m.source_file_fingerprints(case.root)
    )
    op = m.ops
    try:
        report = m.build_complete_model(
            model,
            mode="elastic",
            preload=False,
            first_order=True,
            limit_state="ULS",
            lintel_top_edge_fractions=None,
        )
        edges = m.base(case, dest)
        counts = Counter(op.eleType(t) for t in op.getEleTags())
        print("Reference inventory", counts, flush=True)
        require(
            len(edges) == 23
            and set(report["lintel_hinge_tags"]) == set(objects)
            and len(objects) == 100
            and not report["lintel_top_edge_tags"]
            and not counts["ASDEmbeddedNodeElement"]
            and not counts["TwoNodeLink"]
            and counts["ZeroLength"] == 100
            and counts["ShellMITC4"] == 19050
            and all(
                e["properties"]["material"] == "M45"
                for e in case.payload["shells"]
                if e["object"] in objects
            ),
            "Wrong reference topology",
        )
        components = m.read(model / "OpenSees_Complete_Element_Map_V118.json")
        require(
            all(
                len(components["AREA:" + k]) == 9
                and sum(
                    op.eleType(t) == "ElasticTimoshenkoBeam3d"
                    for t in components["AREA:" + k]
                )
                == 2
                for k in objects
            ),
            "Expected two halves per opening",
        )
        for tag in op.getPatterns():
            op.remove("loadPattern", tag)
        require(not op.getPatterns(), "Unexpected gravity")
        op.wipeAnalysis()
        op.constraints("Transformation")
        op.numberer("RCM")
        op.system("UmfPack")
        op.algorithm("Linear")
        op.integrator("LoadControl", 1.0)
        op.analysis("Static")
        proxy = TracedOps(op)
        print("Starting 96-mode steel CQC", flush=True)
        result = m.cq._solve(proxy, report, cfg, 96, ("X", "Y"))
        require(proxy.steps == 192, "Incomplete CQC")
    finally:
        op.wipe()
    result.update(
        m.model_identity(model),
        basis="TBI",
        spectrum_config=cfg,
        support_case="PHYSICAL_32",
        seismic_mass_policy="SOURCE_DISTRIBUTED",
        source_edb_sha256=case.source_edb_sha256,
        engineering_acceptance="RESEARCH_ONLY",
        geometry=dict(old["geometry"], fck_mpa=45.0),
        source="M6 shared headers, 96 modes, first-order elastic steel reference before FVD substitution",
        input_identity=report["input_identity"],
        geometry_and_detailing_controls_sha256=m.digest(controls),
        frame_detailing_trial=old["frame_detailing_trial"],
        wall_research_overrides=old["wall_research_overrides"],
        wall_slab_links=0,
        wall_return_stations=0,
        wall_corner_links=0,
        header_attachment="SHARED_NODES",
        connection_basis="Two beam halves, six original arms, no interpolated header stations",
        site_reference_sha256=m.digest(basis),
        shared_gravity_sha256=m.digest(root / "Verified.json"),
    )
    m.atomic_json(dest / "Modal_Check.json", result)
    m.validate_modal_demand(
        result,
        model_dir=model,
        basis="TBI",
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    review = review_demands(result, objects)
    m.write_rows(dest / "CQC_Shear.csv", result["lintels"])
    path = dest / "Demand.json"
    m.atomic_json(path, result)
    plan = lintel_beam_hinge_plan(
        case.payload,
        "TBI",
        model_dir=case.root,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
        demand_path=path,
    )
    require(
        len(plan) == 100
        and all(
            "top_edge" not in r
            and math.isclose(r["vu_kN"] / 0.87, r["vn_kN"], rel_tol=1e-10)
            for r in plan.values()
        ),
        "Backbone check",
    )
    try:
        rows = element_cycle("Coupling beam 474 shear", shear_coupon(case, path), 1.0)
    finally:
        op.wipe()
    peak = max(abs(r["action"]) for r in rows)
    require(
        len(rows) == 250
        and math.isclose(peak, plan["474"]["vn_kN"], rel_tol=1e-8)
        and min(r["action"] for r in rows) < 0 < max(r["action"] for r in rows),
        "Hinge cycle mismatch",
    )
    write_csv(dest / "Hinge_474_Cyclic_History.csv", rows)
    m.atomic_json(
        dest / "Hinge_474_Cyclic_Summary.json",
        {
            "model_sha256": case.model_sha256,
            "demand_sha256": m.digest(path),
            "scope": "ISOLATED_NATIVE_HINGE_RESEARCH_CHECK",
            "sample_count": len(rows),
            "maximum_absolute_force_kN": peak,
            "maximum_absolute_slip_m": max(abs(r["deformation"]) for r in rows),
        },
    )
    review.update(
        script_sha256=m.digest(Path(__file__)),
        opensees=op.version(),
        elements=dict(counts),
        gravity_sha256=result["shared_gravity_sha256"],
        static_solves=proxy.steps,
        modal_mass_ratio=result["effective_modal_mass_ratio"],
        demand_sha256=m.digest(path),
    )
    m.atomic_json(dest / "Shared_Review.json", review)
    m.atomic_json(dest / "Verified.json", {"demand": m.digest(path), "layout": "M6"})
    print(json.dumps(review), flush=True)


if __name__ == "__main__":
    run()
