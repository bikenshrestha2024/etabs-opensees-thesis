"""Source-bound wall and floor edge transfer for the physical-32 gravity case."""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import tempfile
from datetime import datetime
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from components.gravity.output_ownership import case_directory, section
from components.gravity.reaction_case_registry import NATIVE_EDGE_MODEL_NAME
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.shared.file_hashing import sha256_file

PROFILE = "GRAVITY_1.0D_1.0L"
SCENARIO = "ETABS_NONZERO_REACTION_DIAGNOSTIC"
MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
TOPOLOGY = "OpenSees_Element_Connectivity.json"
MANIFEST = "INPUT_MANIFEST.json"
EDGES = "Gravity_Edge_Equations.json"
MESH_SIZES = (4, 8, 16)
PROJECT_INPUTS = Path("02_MODEL/SLAB_LOAD_PATH/VERIFIED_NATIVE_WALL_EDGE/01_INPUTS")
PROJECT_RUNS = Path("02_GRAVITY/RUNS/VERIFIED_NATIVE_WALL_EDGE")
REFERENCE_NAME = "ETABS_NATIVE_FULL_GRAVITY.json"
PENALTY = 1e12
DOFS = ("Ux", "Uy", "Uz", "Rx", "Ry", "Rz")
REQUIRED_FILES = {
    MODEL, CONFIG, TOPOLOGY, EDGES, "OpenSees_Source_Model_Metadata_V118.json",
    "OpenSees_Complete_Export_Report_V118.json", "OpenSees_Load_Conversion_Audit.json",
}


def _read(path):
    return json.loads(Path(path).read_bytes())


def _manifest(archive):
    names = archive.namelist()
    if len(names) != len(set(names)) or any(
        not re.fullmatch(r"[A-Za-z0-9_.-]+\.(json|csv)", name) for name in names
    ):
        raise ValueError("Native gravity input archive must contain unique JSON/CSV files at its root")
    manifest = json.loads(archive.read(MANIFEST))
    files = manifest["files"]
    if set(names) != set(files) | {MANIFEST} or not REQUIRED_FILES <= set(files):
        raise ValueError("Native edge inputs differ from the package manifest")
    if (manifest["gravity_profile"] != PROFILE
            or type(manifest["mesh_subdivisions"]) is not int
            or manifest["mesh_subdivisions"] not in MESH_SIZES
            or files[MODEL] != manifest["derived_model_sha256"]
            or any(not re.fullmatch(r"[a-f0-9]{64}", checksum) for checksum in files.values())):
        raise ValueError("Native edge package has an invalid profile, mesh or model identity")
    return manifest


def _project_identity(project):
    root = Path(project)
    context = _read(root / "00_SOURCE_MANIFEST/PROJECT_CONTEXT.json")
    return context["source_edb_sha256"], sha256_file(root / TOPOLOGY)


def validate_project_inputs(project, archives, reference_path):
    """Check the selected archives and reference against the owning export.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    source_sha, topology_sha = _project_identity(project)
    if _native_reference(reference_path)["original_source_edb_sha256"] != source_sha:
        raise ValueError("ETABS reference belongs to a different selected project")
    sizes = []
    for path in archives:
        with ZipFile(path) as archive:
            manifest = _manifest(archive)
        if (manifest["source_edb_sha256"], manifest["files"][TOPOLOGY]) != (source_sha, topology_sha):
            raise ValueError(f"{Path(path).name} does not match the selected project EDB and topology")
        sizes.append(manifest["mesh_subdivisions"])
    if len(sizes) != len(set(sizes)):
        raise ValueError("Select one verified archive per wall-edge mesh")
    return tuple(sizes)


def discover_project_inputs(project):
    """Resolve the three previously verified archives and their native reference.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    folder = Path(project) / PROJECT_INPUTS
    archives = tuple(folder / f"MESH_{size:02}_Verified_Edge_Input.zip" for size in MESH_SIZES)
    reference = folder / REFERENCE_NAME
    if not all(path.is_file() for path in (*archives, reference)):
        return None
    if validate_project_inputs(project, archives, reference) != MESH_SIZES:
        raise ValueError("Verified mesh archive names do not match their subdivision metadata")
    return archives, reference


def missing_project_inputs(project):
    """List missing canonical inputs without reading or creating project data.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    folder = Path(project) / PROJECT_INPUTS
    names = [f"MESH_{size:02}_Verified_Edge_Input.zip" for size in MESH_SIZES]
    return tuple(folder / name for name in (*names, REFERENCE_NAME)
                 if not (folder / name).is_file())


def _check_archive_bytes(path):
    """Check the existing manifest against every archived byte; no new approval."""
    with ZipFile(path) as archive:
        manifest = _manifest(archive)
        for name, expected in manifest["files"].items():
            digest = hashlib.sha256()
            with archive.open(name) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != expected:
                raise ValueError(f"Native edge input SHA differs: {name}")
    return manifest


def _copy_reviewed_input(source, target):
    """Copy a sealed archive or repack an intact reviewed staged input directory."""
    if source.is_dir():
        manifest = _read(source / MANIFEST)
        names = manifest["files"]
        if (not REQUIRED_FILES <= set(names) or MANIFEST in names
                or any(not re.fullmatch(r"[A-Za-z0-9_.-]+\.(json|csv)", name)
                       for name in names)):
            raise ValueError("Reviewed staged input has invalid manifest members")
        with ZipFile(target, "x", compression=ZIP_DEFLATED) as archive:
            for name in sorted(names):
                member = source / name
                if not member.is_file() or member.is_symlink():
                    raise ValueError(f"Missing or linked reviewed staged input: {name}")
                archive.write(member, name)
            archive.write(source / MANIFEST, MANIFEST)
    else:
        shutil.copyfile(source, target)
    return _check_archive_bytes(target)


def recover_project_inputs(project, sources, reference_path):
    """Install previously reviewed inputs without modifying physics or manifests.

    Accept sealed archives (including historical VERIFIED_STATIC_MODEL_INPUTS.zip)
    or extracted directories with their original INPUT_MANIFEST.json. Require the
    complete 4/8/16 set, all byte hashes and one native reference belonging to
    the selected export. Never generate missing equations, overwrite differing
    inputs, or imply engineering equivalence. Publish only after all checks.
    [REF docs/source/components/gravity/native_edges.py.md]
    """
    project = Path(project).resolve()
    sources = tuple(Path(path) for path in sources)
    if len(sources) != len(MESH_SIZES):
        raise ValueError("Recovery requires exactly one reviewed input per MESH_04/08/16")
    folder = project / PROJECT_INPUTS
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".edge-recovery-", dir=folder.parent) as temporary:
        temporary = Path(temporary)
        candidates = {}
        for index, source in enumerate(sources):
            staged = temporary / f"candidate_{index}.zip"
            manifest = _copy_reviewed_input(source, staged)
            size = manifest["mesh_subdivisions"]
            if size in candidates:
                raise ValueError(f"Duplicate MESH_{size:02} reviewed input")
            candidates[size] = staged
        if set(candidates) != set(MESH_SIZES):
            raise ValueError("Recovery requires the complete MESH_04/08/16 set")
        reference = temporary / REFERENCE_NAME
        shutil.copyfile(reference_path, reference)
        ordered = tuple(candidates[size] for size in MESH_SIZES)
        if validate_project_inputs(project, ordered, reference) != MESH_SIZES:
            raise ValueError("Recovered input mesh identities do not match")
        destinations = tuple(folder / f"MESH_{size:02}_Verified_Edge_Input.zip"
                             for size in MESH_SIZES)
        pairs = tuple(zip((*ordered, reference), (*destinations, folder / REFERENCE_NAME)))
        # Existing files are immutable: only identical bytes may be reused.
        for staged, destination in pairs:
            if destination.exists() and (not destination.is_file()
                    or destination.is_symlink()
                    or sha256_file(destination) != sha256_file(staged)):
                raise ValueError(f"Refusing to overwrite different input: {destination}")
        folder.mkdir(exist_ok=True)
        created = []
        try:
            for staged, destination in pairs:
                if not destination.exists():
                    # Same filesystem, exclusive publication; no overwrite.
                    os.link(staged, destination)
                    created.append(destination)
                elif (destination.is_symlink()
                      or sha256_file(destination) != sha256_file(staged)):
                    raise ValueError(f"Input changed during recovery: {destination}")
            return discover_project_inputs(project)
        except BaseException:
            for path in reversed(created):
                path.unlink()
            raise


def project_saved_model(project, workspace, size):
    """Find the candidate model for the mesh's existing solver registry.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    from components.gravity.output_ownership import existing_index, workspace_for_solver_case_run
    from components.gravity.reaction_case_registry import INDEX_NAME

    index = existing_index(workspace, INDEX_NAME)
    if not index.is_file():
        return None
    entry = _read(index).get(f"{SCENARIO}|{PROFILE}")
    if entry is None:
        return None
    run = Path(entry["result_path"]).resolve().parent
    if workspace_for_solver_case_run(run) != Path(workspace).resolve():
        raise ValueError("Saved wall-edge result is outside its selected mesh workspace")
    model = run / "01_INPUTS" / NATIVE_EDGE_MODEL_NAME
    manifest = _read(model.parent / MANIFEST)
    if (manifest["mesh_subdivisions"] != size
            or manifest["gravity_profile"] != PROFILE
            or (manifest["source_edb_sha256"], manifest["files"][TOPOLOGY]) != _project_identity(project)):
        raise ValueError("Saved wall-edge result uses a different mesh or selected project source")
    return model


def _stage(archive_path, folder, expected_source_sha):
    archive_sha = sha256_file(archive_path)
    with ZipFile(archive_path) as archive:
        manifest = _manifest(archive)
        if manifest["source_edb_sha256"] != expected_source_sha:
            raise ValueError("Native edge package and ETABS reference have different source EDB hashes")
        folder.mkdir()
        for name, check in manifest["files"].items():
            target = folder / name
            with archive.open(name) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
            if sha256_file(target) != check:
                raise ValueError(f"Staged input differs from the verified edge package: {name}")
        (folder / MANIFEST).write_bytes(archive.read(MANIFEST))
    if sha256_file(archive_path) != archive_sha:
        raise ValueError("Native edge input archive changed while staging")
    return manifest, archive_sha


def read_edges(rows, node_tags, supports):
    """Validate equation tags and coefficients before modifying OpenSees.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    edges = []
    seen = set()
    for row in rows:
        n, i, j = (row[key] for key in ("dependent", "end_i", "end_j"))
        if any(type(tag) is not int for tag in (n, i, j)) or len({n, i, j}) != 3:
            raise ValueError("Invalid tags in a wall-edge relation")
        if n in supports or not {n, i, j} <= node_tags:
            raise ValueError(f"Invalid dependent or retained edge node {n}")
        if (n, *sorted((i, j))) in seen:
            raise ValueError(f"Duplicate edge equation at node {n}")
        seen.add((n, *sorted((i, j))))
        hi, hj = (np.asarray(row[key], dtype=float) for key in ("H_i", "H_j"))
        if any(value.shape != (6, 6) or not np.isfinite(value).all() for value in (hi, hj)):
            raise ValueError(f"Invalid six-DOF edge operator at node {n}")
        edges.append((n, i, j, hi, hj))
    if not edges:
        raise ValueError("No verified edge equations were supplied")
    return edges


def build_staged_model(folder):
    """Build the verified static model using the common OpenSees assembler.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.validation.etabs_assignment_gravity_audit import thin_shell_edge_operators

    folder = Path(folder)
    manifest = _read(folder / MANIFEST)
    for name, expected in manifest["files"].items():
        if sha256_file(folder / name) != expected:
            raise ValueError(f"Native gravity input SHA changed: {name}")
    model = _read(folder / MODEL)
    cfg = _read(folder / CONFIG)
    plan = _read(folder / EDGES)
    supports = set(PROJECT_PRIMARY_32)
    if (cfg.get("etabs_beam_weight_policy") != "ETABS_BEAM_CLEAR_LENGTH"
            or model.get("config_sha256") != manifest["files"][CONFIG]
            or plan.get("physical_support_tags") != sorted(supports)
            or plan.get("dof_order") != list(DOFS)
            or (plan["coordinate_system"], plan["units"], plan["thin_floor_element"],
                plan["mpc_handler"], plan["penalty"]) != ("global", "kN,m", "ShellDKGQ", "Penalty", PENALTY)):
        raise ValueError("Native edge plan does not match the verified static gravity basis")
    coordinates = {int(tag): np.asarray(xyz, dtype=float) for tag, xyz in model["nodes"].items()}
    edges = read_edges(plan["edges"], coordinates.keys(), supports)
    for n, i, j, hi, hj in edges:
        start, end = coordinates[i], coordinates[j]
        vector = end - start
        length_squared = float(vector @ vector)
        if not length_squared > 0.0:
            raise ValueError(f"Retained edge {i}, {j} is degenerate")
        fraction = float((coordinates[n] - start) @ vector / length_squared)
        if not (0 < fraction < 1) or np.linalg.norm(coordinates[n] - start - fraction * vector) > 1e-7:
            raise ValueError(f"Dependent node {n} does not lie on its retained structural edge")
        expected_i, expected_j = thin_shell_edge_operators(start, end, fraction)
        if not (np.allclose(hi, expected_i, atol=1e-9, rtol=0)
                and np.allclose(hj, expected_j, atol=1e-9, rtol=0)):
            raise ValueError(f"Edge operator differs from the source geometry for node {n}")
    base = {n for n, i, j, *_ in edges if i in supports and j in supports}
    # The archived mesh establishes the required transfer points by ID.
    if base != {int(tag) for tag in model["supports"]} - supports:
        raise ValueError("Wall-base transfers differ from the source restraints outside the physical supports")
    floors = sum(shell["category"] == "FLOOR" for shell in model["shells"])
    if not floors:
        raise ValueError("Native edge gravity model does not contain the refined floor mesh")
    del model, plan, coordinates
    if not callable(getattr(ops, "equationConstraint", None)):
        raise RuntimeError("This OpenSeesPy build does not provide equationConstraint")
    report = build_complete_model(folder, native_edge_gravity=True)
    if set(report["gravity_base_support_tags"]) != supports:
        raise ValueError("Assembled gravity supports differ from the verified physical 32")
    report.update(
        gravity_support_strategy=SCENARIO,
        gravity_added_support_nodes=[],
        native_edge_gravity={
            "input_manifest_sha256": sha256_file(folder / MANIFEST),
            "derived_model_sha256": manifest["derived_model_sha256"],
            "edge_plan_sha256": manifest["files"][EDGES],
            "source_edb_sha256": manifest["source_edb_sha256"],
            "mesh_subdivisions": manifest["mesh_subdivisions"],
            "wall_base_mesh_points": len(base),
            "thin_floor_cells": floors,
            "scope": "ELASTIC_STATIC_COMPARISON",
            "etabs_opensees_matched": "NOT_VERIFIED",
        },
    )
    return report, edges


def solve_edges(ops, edges, supports, applied, steps, *, model_nodes=None,
                response_output_dir=None):
    """Solve gravity and recover six fixed-support penalty actions in kN and kN·m.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    from components.gravity.solver_stack import freeze_gravity_loads, run_gravity_stage

    base_z = min(float(ops.nodeCoord(node, 3)) for node in supports)
    base_fixities = {node for node in ops.getFixedNodes()
                     if abs(float(ops.nodeCoord(node, 3)) - base_z) <= 1e-8}
    if base_fixities != set(supports):
        raise ValueError("Native edge gravity requires only its physical foundation fixities")
    if any(set(ops.getFixedDOFs(node)) != {1, 2, 3, 4, 5, 6} for node in supports):
        raise ValueError("Six-component native edge reaction recovery requires fully fixed foundations")
    for node, i, j, hi, hj in edges:
        for dof in range(6):
            terms = []
            for tag, operator in ((i, hi), (j, hj)):
                for index, coefficient in enumerate(operator[dof], 1):
                    if abs(coefficient) > 1e-12:
                        terms.extend((tag, index, -float(coefficient)))
            ops.equationConstraint(node, dof + 1, 1.0, *terms)

    def support_reaction(node, dof):
        return -PENALTY * float(ops.nodeDisp(node, dof))

    report = run_gravity_stage(
        ops, supports, applied, model_nodes=model_nodes, nsteps=steps,
        equilibrium_tolerance_percent=100 * 0.01 / applied, freeze=False,
        system="UmfPack", max_iterations=30, constraints="Penalty",
        constraint_options=(PENALTY, PENALTY), support_reaction=support_reaction,
        response_output_dir=response_output_dir,
    )
    if not math.isclose(ops.getTime(), 1.0, rel_tol=0.0, abs_tol=1e-8):
        raise RuntimeError("Edge gravity did not reach the full load factor")
    displacements = {node: np.asarray(ops.nodeDisp(node), dtype=float)
                     for node in {tag for edge in edges for tag in edge[:3]}}
    residuals = [float(np.max(np.abs(displacements[n] - hi @ displacements[i] - hj @ displacements[j])))
                 for n, i, j, hi, hj in edges]
    if not all(math.isfinite(value) and value <= 1e-6 for value in residuals):
        raise RuntimeError("Native edge displacement compatibility failed before gravity freeze")
    reactions = {tag: [-PENALTY * float(value) for value in ops.nodeDisp(tag)] for tag in supports}
    if not all(len(vector) == 6 and all(map(math.isfinite, vector)) for vector in reactions.values()):
        raise RuntimeError("Nonfinite or incomplete six-component fixed-support reaction")
    freeze_gravity_loads(ops)
    report.update(gravity_frozen=True, edge_equation_rows=len(edges),
                  max_edge_equation_residual=max(residuals),
                  reaction_recovery="NEGATIVE_SP_PENALTY_TIMES_SOLVED_DISPLACEMENT")
    return report, reactions


def _native_reference(path):
    reference = _read(path)
    if (reference.get("case") != "1. DL + LL"
            or len(reference["case_definition"]) != 2
            or {row["name"]: row["factor"] for row in reference["case_definition"]}
            != {"Dead": 1.0, "Live": 1.0}
            or not reference.get("matched_edb_identity")
            or not reference["summary"].get("data_complete")
            or not reference["summary"].get("additive_check")
            or not reference.get("solved_in_separate_verified_copy")):
        raise ValueError("Select the verified native ETABS 1. DL + LL reference JSON")
    edb_sha = reference["original_source_edb_sha256"]
    if sha256_file(Path(reference["original_source_edb"])) != edb_sha:
        raise ValueError("Original source EDB no longer matches the saved ETABS gravity reference")
    return reference


def _compare(result, reference, topology):
    reactions = {r["node_tag"]: r for r in result["reactions"]}
    if len(reactions) != len(result["reactions"]) or set(reactions) != set(PROJECT_PRIMARY_32):
        raise ValueError("Gravity result does not contain exactly the 32 physical supports")
    source_rows = [row for row in topology["node_map"]
                   if int(row["opensees_node_tag"]) in reactions]
    identity = {int(row["opensees_node_tag"]): str(row["etabs_point_name"])
                for row in source_rows}
    etabs = {str(row["point"]): row for row in reference["joint_reactions"]}
    if (len(source_rows) != 32 or len(identity) != 32 or len(set(identity.values())) != 32
            or len(etabs) != len(reference["joint_reactions"]) or not set(identity.values()) <= set(etabs)):
        raise ValueError("ETABS joint identities are missing or ambiguous")
    support_rows = [row for row in result["nodes"] if row["tag"] in reactions]
    nodes = {row["tag"]: row for row in support_rows}
    if len(support_rows) != 32 or set(nodes) != set(reactions):
        raise ValueError("Solved support coordinates are missing or ambiguous")
    rows = []
    for tag in sorted(reactions):
        point = identity[tag]
        native = etabs[point]
        axes = tuple(float(a) for a in native["local_axis_angles_deg"])
        xyz_native = tuple(float(native[k]) for k in ("x_m", "y_m", "z_m"))
        xyz_solver = tuple(float(nodes[tag][k]) for k in ("x_m", "y_m", "z_m"))
        if (native.get("global_z_basis") != "GLOBAL_Z_VERIFIED_DEFAULT_AXES"
                or len(axes) != 3 or not all(map(math.isfinite, axes + xyz_native + xyz_solver))
                or any(abs(a) > 1e-9 for a in axes)
                or any(abs(a - b) > 1e-7 for a, b in zip(xyz_native, xyz_solver, strict=True))):
            raise ValueError(f"ETABS joint {point} does not have the verified location and default axes")
        row = dict(etabs_joint=point, opensees_node=tag)
        row.update({k: native[k] for k in ("x_m", "y_m", "z_m")})
        for dof, source, units in zip(("Fx", "Fy", "Fz", "Mx", "My", "Mz"),
                                      ("F1", "F2", "F3", "M1", "M2", "M3"),
                                      ("kN", "kN", "kN", "kNm", "kNm", "kNm"), strict=True):
            os_key = ("r" + dof[1].lower() if dof.startswith("F") else dof.lower()) + "_" + units
            e_value, o_value = float(native[source]), float(reactions[tag][os_key])
            if not math.isfinite(e_value) or not math.isfinite(o_value):
                raise ValueError(f"Nonfinite reaction component {dof} at ETABS joint {point}")
            row.update({f"ETABS_{dof}_{units}": e_value, f"OpenSees_{dof}_{units}": o_value,
                        f"delta_{dof}_{units}": o_value - e_value})
        rows.append(row)
    native_total = float(reference["summary"]["base_reaction_FZ_kN"])
    if not math.isfinite(native_total) or abs(math.fsum(r["ETABS_Fz_kN"] for r in rows) - native_total) > 0.01:
        raise ValueError("Selected ETABS joints do not recover the reference vertical total")
    return rows


def compare_saved_project_case(project, result_path, result):
    """Recompute the displayed support comparison for the selected solved mesh.

    [REF docs/source/components/gravity/native_edges.py.md]
    """
    run = Path(result_path).parent
    report = _read(run / "ETABS_OpenSees_32_Comparison.json")
    reference_path = Path(report.get("etabs_reference_path")
                          or Path(project) / PROJECT_INPUTS / REFERENCE_NAME)
    if (sha256_file(reference_path) != report["etabs_reference_sha256"]
            or sha256_file(result_path) != report["result_sha256"]):
        raise ValueError("Saved wall-edge result or ETABS reference differs from the recorded comparison")
    reference = _native_reference(reference_path)
    source_sha = _project_identity(project)[0]
    if reference["original_source_edb_sha256"] != source_sha or report["source_edb_sha256"] != source_sha:
        raise ValueError("Saved wall-edge comparison and ETABS reference belong to a different project")
    rows = _compare(result, reference, _read(run / "01_INPUTS" / TOPOLOGY))
    peak = max(rows, key=lambda row: abs(row["delta_Fz_kN"]))
    return {"mesh": result["report"]["native_edge_gravity"]["mesh_subdivisions"],
            "case": reference["case"], "support_count": len(rows),
            "peak_difference_kN": abs(peak["delta_Fz_kN"]), "etabs_joint": peak["etabs_joint"],
            "comparison_path": run / "ETABS_OpenSees_32_Support_Reactions.csv",
            "reference_path": reference_path}


def launch(argv=None):
    """Run a verified edge package from Module 17 in immutable gravity case directories.

    [REF docs/programs/10_GRAVITY.md]
    """
    import os
    from components.gravity.runner_source import runner_source as _runner_source
    from components.gravity.reaction_case_registry import register_case

    parser = argparse.ArgumentParser(description=launch.__doc__.splitlines()[0])
    parser.add_argument("--verified-edge-input", type=Path, action="append", required=True)
    parser.add_argument("--etabs-reference", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--recover-inputs", action="store_true",
                        help="Install existing reviewed inputs before solving")
    parser.add_argument("--recover-inputs-only", action="store_true",
                        help="Install existing reviewed inputs without a solver run")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--steps", type=int, default=1)
    args = parser.parse_args(argv)
    if args.steps < 1:
        parser.error("--steps must be positive")
    if not args.recover_inputs_only and args.output_root is None:
        parser.error("--output-root is required for a solver run")
    if args.recover_inputs or args.recover_inputs_only:
        if args.project_root is None:
            parser.error("--project-root is required for recovery")
        args.verified_edge_input, args.etabs_reference = recover_project_inputs(
            args.project_root, args.verified_edge_input, args.etabs_reference)
        if args.recover_inputs_only:
            print(Path(args.project_root) / PROJECT_INPUTS, flush=True)
            return 0
    if args.project_root is not None:
        validate_project_inputs(args.project_root, args.verified_edge_input, args.etabs_reference)
    ref_digest = sha256_file(args.etabs_reference)
    reference = _native_reference(args.etabs_reference)
    source_sha = reference["original_source_edb_sha256"]
    packages = {}
    for path in args.verified_edge_input:
        with ZipFile(path) as archive:
            manifest = _manifest(archive)
        if manifest["source_edb_sha256"] != source_sha:
            raise ValueError("Native edge package references a different ETABS source EDB")
        size = manifest["mesh_subdivisions"]
        if size in packages:
            raise ValueError(f"Duplicate MESH_{size:02} input")
        packages[size] = path
    env = os.environ.copy()
    for key in ("OPENSEES_GRAVITY_GUI_MODE", "OPENSEES_GRAVITY_WALL_SUPPORT_STRATEGY",
                "OPENSEES_SEISMIC_MASS_POLICY"):
        env.pop(key, None)
    env.update(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_GRAVITY_PROFILE=PROFILE)
    root = Path(__file__).resolve().parents[2]
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    summaries = []
    prior_reactions = None
    for size, archive in sorted(packages.items()):
        out = case_directory(args.output_root / f"MESH_{size:02}", SCENARIO, PROFILE, stamp, create=True)
        staged = out / "01_INPUTS"
        manifest, archive_sha = _stage(archive, staged, source_sha)
        model = staged / NATIVE_EDGE_MODEL_NAME
        model.write_text(
            "from pathlib import Path\nfrom components.gravity.native_edges import build_staged_model\n"
            "MODEL_REPORT, GRAVITY_EDGES = build_staged_model(Path(__file__).resolve().parent)\n",
            encoding="utf-8")
        case = out / "Gravity_Result_V110.json"
        runner = out / "Gravity_Run_V110.py"
        applied = float(reference["summary"]["base_reaction_FZ_kN"])
        runner.write_text(_runner_source(model, case, PROJECT_PRIMARY_32, applied, args.steps,
                                         PROFILE, native_edges=True), encoding="utf-8")
        print(f"MESH_{size:02} | running Module 17 gravity in {out}", flush=True)
        log_path = out / "Gravity_Run_V110.log"
        with log_path.open("xb") as log:
            subprocess.run([sys.executable, str(runner)], env=env, cwd=root,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        if sha256_file(args.etabs_reference) != ref_digest:
            raise ValueError("ETABS reference changed during the gravity comparison")
        result = _read(case)
        rows = _compare(result, reference, _read(staged / TOPOLOGY))
        with (out / "ETABS_OpenSees_32_Support_Reactions.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        dz = [row["delta_Fz_kN"] for row in rows]
        peak = max(rows, key=lambda row: abs(row["delta_Fz_kN"]))
        summary = dict(
            mesh_subdivisions=size, source_edb_sha256=source_sha, etabs_reference_sha256=ref_digest,
            etabs_reference_path=str(args.etabs_reference.resolve()),
            etabs_case=reference["case"], gravity_profile=PROFILE, support_count=len(rows),
            input_archive_sha256=archive_sha, model_sha256=manifest["derived_model_sha256"],
            settings_sha256=manifest["files"][CONFIG], result_sha256=sha256_file(case),
            support_total_kN=math.fsum(r["OpenSees_Fz_kN"] for r in rows),
            etabs_total_kN=applied, max_joint_difference_kN=max(map(abs, dz)),
            worst_etabs_joint=peak["etabs_joint"], worst_opensees_node=peak["opensees_node"],
            signed_total_difference_kN=math.fsum(dz),
            sum_absolute_difference_kN=math.fsum(map(abs, dz)),
            rms_joint_difference_kN=math.sqrt(math.fsum(x*x for x in dz) / len(dz)),
            edge_report=result["report"]["native_edge_gravity"],
            max_edge_equation_residual=result["report"]["max_edge_equation_residual"],
            case_directory=str(out), etabs_opensees_matched="NOT_VERIFIED",
        )
        current_reactions = {r["etabs_joint"]: r["OpenSees_Fz_kN"] for r in rows}
        if prior_reactions is not None:
            if prior_reactions.keys() != current_reactions.keys():
                raise ValueError("ETABS support identities differ between mesh runs")
            summary["max_support_change_from_previous_mesh_kN"] = max(
                abs(value - prior_reactions[joint]) for joint, value in current_reactions.items())
        prior_reactions = current_reactions
        (out / "ETABS_OpenSees_32_Comparison.json").write_text(
            json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
        del result
        register_case(args.output_root / f"MESH_{size:02}", case, model,
                      scenario=SCENARIO, profile=PROFILE, expected_support_tags=PROJECT_PRIMARY_32)
        summaries.append(summary)
        print(f"MESH_{size:02} | 32 matched supports | peak {summary['max_joint_difference_kN']:.3f} kN", flush=True)
    comparison = section(args.output_root, "COMPARISONS", create=True) / f"Native_Edge_Gravity_{stamp}.json"
    with comparison.open("x", encoding="utf-8") as stream:
        json.dump(summaries, stream, indent=2, allow_nan=False)
    print(comparison, flush=True)
    return 0
