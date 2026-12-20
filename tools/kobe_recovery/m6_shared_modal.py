"""Generate and verify isolated shared-header gravity and 96-mode CQC inputs.

[REF components/model/lintel_demand_opensees.py and One_Metre/edge_modal.py]
Run as a dedicated process in the private one-metre workspace, never a solver worker.
"""

import argparse
import csv
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

FITTED_LAYOUTS = ("M0", "M1", "M2", "M3", "M4", "M5")
MODEL_DATA = "OpenSees_Complete_Model_Data_V118.json"
MODEL_CONFIG = "OpenSees_Complete_Model_Config_V118.json"
MODEL_MAP = "OpenSees_Complete_Element_Map_V118.json"
MODEL_REPORT = "OpenSees_Complete_Export_Report_V118.json"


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


def _read(path):
    return json.loads(path.read_bytes())


def _folders(one, layout):
    require(layout in FITTED_LAYOUTS, "Use a fitted layout M0 through M5")
    home = Path(one).resolve() / "Fitted_Kobe" / "Inputs" / layout
    folders = home / "Gravity", home / "Modal_96"
    require(all(p.resolve() == p for p in folders), "Redirected fitted inputs")
    return folders


def _gravity_record(root, layout):
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.shared.file_hashing import sha256_file

    rec = _read(root / "Verified.json")
    devices = {"M2": 20, "M4": 20, "M6": 40}.get(layout, 0)
    require(
        rec.get("header_attachment") == "SHARED_NODES"
        and rec["layout"] == layout
        and (rec["supports"], rec["mapped"], rec["devices"]) == (32, 23, devices)
        and set(rec["states"]) == {"Full", "Self", "Edge", "Slab", "Seismic"}
        and not (root / "Failure.txt").exists(),
        "Require shared-node five-state gravity",
    )
    artifacts = rec["artifacts"]
    required = {
        "Base_Transfer.json",
        "Devices.json",
        f"model/{MODEL_MAP}",
        f"model/{MODEL_REPORT}",
    }
    for state in rec["states"]:
        required.update((f"{state}.json", f"{state}_Supports.csv"))
    require(
        required <= artifacts.keys()
        and artifacts.get(f"model/{MODEL_DATA}") == rec["model_sha256"]
        and artifacts.get(f"model/{MODEL_CONFIG}") == rec["config_sha256"],
        "Incomplete gravity artifacts",
    )
    for name, sha in rec["artifacts"].items():
        path = (root / name).resolve()
        require(
            path.is_relative_to(root.resolve()) and sha256_file(path) == sha,
            f"Changed gravity input {name}",
        )
    anchors = set(PROJECT_PRIMARY_32)
    base = _read(root / "Base_Transfer.json")
    links = _read(root / "Devices.json")
    require(
        base["model"] == rec["model_sha256"] == links["model_sha256"]
        and set(base["anchors"]) == anchors
        and len(base["stations"]) == 23
        and len(links["links"]) == devices,
        "Wrong gravity transfers or devices",
    )
    for state, record in rec["states"].items():
        require(
            record == _read(root / f"{state}.json")
            and len(record["error_kN_kNm"]) == 6
            and all(abs(v) < 1.0e-4 for v in record["error_kN_kNm"]),
            "Gravity residual or receipt mismatch",
        )
        with (root / f"{state}_Supports.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            rows = list(csv.DictReader(f))
        require(
            len(rows) == 32
            and {int(r["tag"]) for r in rows} == anchors
            and abs(math.fsum(float(r["Fz_kN"]) for r in rows) - record["applied_kN"])
            < 1.0e-4,
            "Support reaction check failed",
        )
    return rec


def _fitted_gravity(one, layout, root):
    rec = _gravity_record(root, layout)
    # The older four-station case identifies the input files only. Never reuse
    # its gravity states or shear demand for the shared-node assembly.
    edge = _read(one / "Edge_Beams" / "Gravity" / layout / "Verified.json")
    source = _read(root / "model" / MODEL_CONFIG)["outrigger_layout"]
    require(
        source["variant"] == layout
        and all(rec[k] == edge[k] for k in ("layout", "model_sha256", "config_sha256")),
        "Wrong edge layout or gravity model identity",
    )
    return rec


def gravity(root, m, layout="M6"):
    rec = (
        _gravity_record(root, layout)
        if layout == "M6"
        else _fitted_gravity(root.parents[3], layout, root)
    )
    case = m.load_case(root / "model")
    require(
        case.model_sha256 == rec["model_sha256"]
        and case.config_sha256 == rec["config_sha256"]
        and set(map(int, case.payload["supports"])) == set(m.PROJECT_PRIMARY_32)
        and len(case.payload["diaphragms"]) == 25
        and all(len(g["slave_node_tags"]) == 667 for g in case.payload["diaphragms"]),
        f"Wrong shared {layout} geometry",
    )
    return case


class TracedOps:
    """Pass solver calls through unchanged and count completed static steps."""

    def __init__(self, op):
        self.op = op
        self.steps = 0
        self.shears = {}
        self.case = None

    def pattern(self, kind, tag, series):
        require(
            kind == "Plain" and series == tag and tag == 8100002 + self.steps,
            "Unexpected modal pattern",
        )
        self.case = self.steps // 2 + 1, "XY"[self.steps % 2]
        return self.op.pattern(kind, tag, series)

    def eleResponse(self, tag, *args):
        answer = self.op.eleResponse(tag, *args)
        if args == ("force",):
            require(
                self.case is not None and self.steps > 0 and math.isfinite(answer[2]),
                "Invalid modal force",
            )
            key = (*self.case, tag)
            require(key not in self.shears, "Duplicate modal force")
            self.shears[key] = float(answer[2])
        return answer

    def export(self, tags, path):
        require(
            self.steps == 192
            and len(set(tags.values())) == len(tags) == 100
            and len(self.shears) == 19200,
            "Missing modal shears",
        )
        with path.open("x", encoding="utf-8", newline="") as f:
            out = csv.writer(f)
            out.writerow(("mode", "axis", "object", "spring", "shear_kN"))
            for mode in range(1, 97):
                for axis in "XY":
                    for oid, tag in tags.items():
                        out.writerow(
                            (mode, axis, oid, tag, self.shears[mode, axis, tag])
                        )

    def __getattr__(self, name):
        return getattr(self.op, name)

    def analyze(self, n):
        code = self.op.analyze(n)
        if not code:
            self.steps += n
            if self.steps == 1 or self.steps % 16 == 0:
                print(f"Completed {self.steps}/192 modal force cases", flush=True)
        return code


def verify_signed(path, result, tags):
    """Independently reassemble both directional CQC envelopes from the CSV."""
    import numpy as np

    periods = np.array(result["periods_s"], dtype=float)
    require(
        len(tags) == 100
        and len(set(tags.values())) == 100
        and periods.shape == (96,)
        and np.isfinite(periods).all()
        and np.all(periods > 0),
        "Object count or periods",
    )
    z = result["spectrum_config"]["damping"]
    require(z == 0.05, "Expected 5 percent elastic spectrum")
    ratio = periods[None, :] / periods[:, None]
    rho = (8 * z * z * (1 + ratio) * ratio**1.5) / (
        (1 - ratio**2) ** 2 + 4 * z * z * ratio * (1 + ratio) ** 2
    )
    values = {}
    with path.open(newline="", encoding="utf-8") as fp:
        for row in csv.DictReader(fp):
            oid = row["object"]
            key = oid, row["axis"], int(row["mode"])
            value = float(row["shear_kN"])
            require(
                key not in values
                and tags.get(oid) == int(row["spring"])
                and key[1] in ("X", "Y")
                and 1 <= key[2] <= 96
                and math.isfinite(value),
                "Unexpected signed entry",
            )
            values[key] = value
    require(
        len(values) == 19200
        and len(result["lintels"]) == 100
        and set(tags) == {r["object"] for r in result["lintels"]},
        "Incomplete signed force coverage",
    )
    error = 0.0
    for row in result["lintels"]:
        for a in "XY":
            v = np.array([values[row["object"], a, k] for k in range(1, 97)])
            calculated = math.sqrt(float(v @ rho @ v))
            diff = abs(calculated - row[f"v_{a}_kN"])
            require(
                math.isfinite(diff) and diff < 1.0e-6, "Signed force envelope mismatch"
            )
            error = max(error, diff)
    return error


def _references(rd):
    basis = max(
        (rd / "Storey13_OpenSeesPy_ESM_MRSM").glob(
            "*/MRSM/Linear_Combination_Source.json"
        )
    )
    return basis, rd / "Kobe_Coupling_Wall_Corner_Transfer_Trial.json"


def _verify_demand(one, layout, receipt):
    """Recheck the model and force evidence without importing the solver."""
    from components.model.lintel_beam_hinge import lintel_objects, validate_modal_demand
    from components.model.lintel_demand_opensees import spectrum_inputs
    from components.shared.file_hashing import sha256_file

    root, dest = _folders(one, layout)
    _fitted_gravity(one, layout, root)
    path = dest / "Demand.json"
    require(
        receipt == {"layout": layout, "demand": sha256_file(path)},
        "Wrong layout or demand receipt",
    )
    result = _read(path)
    review = _read(dest / "Shared_Review.json")
    model = root / "model"
    require(
        result["shared_gravity_sha256"]
        == review["gravity_sha256"]
        == sha256_file(root / "Verified.json")
        and result["input_identity"] == _read(model / MODEL_REPORT)["input_identity"]
        and _read(root / "Base_Transfer.json") == _read(dest / "Base_Transfer.json"),
        "Wrong shared gravity link or transfer stations",
    )
    require(
        result["engineering_acceptance"] == "RESEARCH_ONLY"
        and result["nmodes"] == 96
        and review["static_solves"] == 192
        and review["count"] == 100
        and review["demand_sha256"] == receipt["demand"]
        and review["modal_mass_ratio"] == result["effective_modal_mass_ratio"]
        and all(
            result[k] == 0
            for k in ("wall_slab_links", "wall_return_stations", "wall_corner_links")
        ),
        "Inconsistent modal review",
    )
    basis, controls = _references(one.parents[2] / "Export5_RC_Detailing")
    spectrum = _read(basis)
    source = _read(model / MODEL_CONFIG)["outrigger_layout"]
    require(
        result["geometry_and_detailing_controls_sha256"] == sha256_file(controls)
        and result["site_reference_sha256"] == sha256_file(basis)
        and spectrum["model_sha256"] == source["source_sha256"][MODEL_DATA]
        and "OPENING_CORNERS" in spectrum["stiffness_basis"]
        and result["spectrum_config"]
        == spectrum_inputs(dict(spectrum["site"], limit_state="ULS", damping=0.05)),
        "Changed spectrum basis or detailing controls",
    )
    validate_modal_demand(
        result,
        model_dir=model,
        basis="TBI",
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    objects = lintel_objects()
    review_demands(result, objects)
    signed = dest / "Signed_Modal_Shears.csv"
    require(
        sha256_file(signed)
        == review["signed_shears_sha256"]
        == result["signed_shears_sha256"],
        "Changed signed modal shears",
    )
    # The gravity map independently identifies the central spring after the
    # two beam halves. Six rigid arms complete each nine-element opening.
    mapping = _read(model / MODEL_MAP)
    groups = {oid: mapping["AREA:" + oid] for oid in objects}
    require(all(len(tags) == 9 for tags in groups.values()), "Wrong opening topology")
    verify_signed(signed, result, {oid: tags[2] for oid, tags in groups.items()})
    return path


def verify_inputs(one, layout):
    """Return a checked M0–M5 demand path after verifying its published receipt."""
    one = Path(one).resolve()
    _, dest = _folders(one, layout)
    return _verify_demand(one, layout, _read(dest / "Verified.json"))


def _wait_for_ram():
    import time

    import psutil

    waiting = False
    while psutil.virtual_memory().available < 3 * 2**30:
        if not waiting:
            print("Waiting for 3 GiB available memory", flush=True)
            waiting = True
        time.sleep(30)


def prepare(one):
    """Resume at a verified stage boundary. Never enter an OpenSees domain here."""
    import subprocess

    from components.inputs.output_contract import exclusive_output_lock

    one = Path(one).resolve()
    require((one / "edge_modal.py").is_file(), "Run prepare in One_Metre")
    inputs = one / "Fitted_Kobe" / "Inputs"
    require(inputs.resolve() == inputs, "Redirected fitted inputs")
    inputs.mkdir(parents=True, exist_ok=True)
    with exclusive_output_lock(inputs / ".prepare.lock", purpose="fitted input batch"):
        for layout in FITTED_LAYOUTS:
            root, dest = _folders(one, layout)
            require(root.exists() or not dest.exists(), "Modal folder without gravity")
            for stage, target in (("gravity", root), ("modal", dest)):
                if not target.exists():
                    print(f"{layout} starting {stage}", flush=True)
                    subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            "-u",
                            "-m",
                            "tools.kobe_recovery.m6_shared_modal",
                            "--layout",
                            layout,
                            "--stage",
                            stage,
                        ],
                        cwd=one,
                        check=True,
                    )
                if stage == "gravity":
                    _fitted_gravity(one, layout, root)
                else:
                    print(f"{layout} verified {verify_inputs(one, layout)}", flush=True)


def run(*, recheck=False, layout=None, stage=None):
    if stage == "prepare":
        require(layout is None and not recheck, "Use --stage prepare alone")
        return prepare(Path.cwd())
    if layout is not None and stage in ("gravity", "modal") and not recheck:
        from .layout_batch import lock

        one = Path.cwd().resolve()
        require((one / "edge_modal.py").is_file(), "Run generation in One_Metre")
        _folders(one, layout)
        inputs = one / "Fitted_Kobe" / "Inputs"
        inputs.mkdir(parents=True, exist_ok=True)
        with lock(inputs):
            _wait_for_ram()
            return _run_stage(layout=layout, stage=stage)
    return _run_stage(recheck=recheck, layout=layout, stage=stage)


def _run_stage(*, recheck=False, layout=None, stage=None):
    fitted = layout is not None
    require(
        (not fitted and stage is None)
        or (fitted and stage in ("gravity", "modal", "verify") and not recheck),
        "Use both --layout and --stage without --recheck for M0 through M5",
    )
    here = (
        Path.cwd().resolve() if recheck or fitted else Path(__file__).resolve().parent
    )
    if fitted:
        root, dest = _folders(here, layout)
        if stage == "verify":
            print(verify_inputs(here, layout), flush=True)
            return
        require(
            not dest.exists() and (stage != "gravity" or not root.exists()),
            "Use a fresh output folder for each stage",
        )
    else:
        layout = "M6"
        home = here / "M6_Edge_Kobe" / "Load_Path"
        root = home / "SharedGravity" / "M6"
        dest = home / ("OpenSeesModalRecheck_Symmetric" if recheck else "SharedModal")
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
        OPENSEES_GRAVITY_PROFILE="GRAVITY_1.0D_1.0L"
        if stage == "gravity"
        else "SEISMIC_SOURCE",
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
        OPENSEES_LINTEL_BEAM_HINGE="TBI",
        OPENSEES_LINTEL_ELASTIC_FACTOR="",
    )
    import psutil

    if os.name == "nt":
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    print("Available GiB", psutil.virtual_memory().available / 2**30, flush=True)
    sys.path.insert(0, str(here))
    from paths import REPO

    require(REPO == repo and not sys.flags.optimize, "Unexpected implementation")
    if stage == "gravity":
        # Import the checked-in generator only after binding the private paths.
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from . import edge_gravity

        edge_gravity.run(layout, root, shared_header=True)
        _fitted_gravity(here, layout, root)
        print(root / "Verified.json", flush=True)
        return
    import edge_modal as m
    from Check_M6_Constitutive_Reversals import element_cycle, shear_coupon, write_csv

    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan

    case = gravity(root, m, layout)
    basis, controls = _references(m.RD)
    spectrum = m.read(basis)
    source = m.read(case.config_path)["outrigger_layout"]
    require(
        spectrum["model_sha256"] == source["source_sha256"][case.model_path.name]
        and "OPENING_CORNERS" in spectrum["stiffness_basis"],
        "Unverified spectrum basis",
    )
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
        if recheck:
            # Change sparse ordering and pivot strategy, keeping the same assembled matrices,
            # solver tolerances, residual check, seed and modal count.
            from functools import partial
            from unittest.mock import patch

            from components.shared import eigen_solver

            sparse = partial(
                eigen_solver.splu,
                permc_spec="MMD_AT_PLUS_A",
                diag_pivot_thresh=0.001,
                options={"SymmetricMode": True},
            )
            with patch.object(eigen_solver, "splu", sparse):
                result = m.cq._solve(proxy, report, cfg, 96, ("X", "Y"))
        else:
            result = m.cq._solve(proxy, report, cfg, 96, ("X", "Y"))
        require(proxy.steps == 192, "Incomplete CQC")
        proxy.export(report["lintel_hinge_tags"], dest / "Signed_Modal_Shears.csv")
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
        source=f"{layout} shared headers, 96 modes, first-order elastic steel reference before FVD substitution",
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
    if fitted:
        result["signed_shears_sha256"] = m.digest(dest / "Signed_Modal_Shears.csv")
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
    review["max_cqc_reconstruction_error_kN"] = verify_signed(
        dest / "Signed_Modal_Shears.csv", result, report["lintel_hinge_tags"]
    )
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
        ordering="MMD_AT_PLUS_A" if recheck else "default",
        pivot_strategy="SymmetricMode 0.001" if recheck else "default",
        signed_shears_sha256=m.digest(dest / "Signed_Modal_Shears.csv"),
        modal_mass_ratio=result["effective_modal_mass_ratio"],
        demand_sha256=m.digest(path),
    )
    m.atomic_json(dest / "Shared_Review.json", review)
    receipt = {"demand": m.digest(path), "layout": layout}
    if fitted:
        _verify_demand(here, layout, receipt)
    m.atomic_json(dest / "Verified.json", receipt)
    print(json.dumps(review), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--recheck",
        action="store_true",
        help="Use a new output folder under the current private One_Metre workspace",
    )
    cli.add_argument(
        "--layout", choices=FITTED_LAYOUTS, help="Fresh shared-header input variant"
    )
    cli.add_argument(
        "--stage",
        choices=("gravity", "modal", "verify", "prepare"),
        help="Run a single stage or use prepare alone for all six layouts",
    )
    run(**vars(cli.parse_args()))
