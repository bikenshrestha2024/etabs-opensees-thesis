import hashlib
import json
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pytest

from components.gravity.native_edges import (
    MANIFEST, MODEL, PROFILE, REQUIRED_FILES, _stage, read_edges, solve_edges,
)


def test_stage_rejects_other_source_and_modified_member(tmp_path):
    data = b"{}"
    data_sha = hashlib.sha256(data).hexdigest()
    source_sha = "a" * 64
    archive = tmp_path / "inputs.zip"
    with ZipFile(archive, "w") as bundle:
        for name in REQUIRED_FILES:
            bundle.writestr(name, data if name != MODEL else b'{"changed":true}')
        bundle.writestr(MANIFEST, json.dumps(dict(
            source_edb_sha256=source_sha, derived_model_sha256=data_sha,
            mesh_subdivisions=4, gravity_profile=PROFILE,
            files=dict.fromkeys(REQUIRED_FILES, data_sha),
        )))
    with pytest.raises(ValueError, match="different source EDB"):
        _stage(archive, tmp_path / "wrong_source", "b" * 64)
    assert not (tmp_path / "wrong_source").exists()
    with pytest.raises(ValueError, match="Staged input differs"):
        _stage(archive, tmp_path / "changed_member", source_sha)


def test_source_edge_equation_rejects_a_restrained_dependent():
    identity = np.eye(6).tolist()
    row = dict(dependent=2, end_i=1, end_j=3, H_i=identity, H_j=identity, owner="W")
    with pytest.raises(ValueError, match="dependent"):
        read_edges([row], {1, 2, 3}, {2})


def test_edge_solver_uses_penalty_support_recovery_and_checks_equations(monkeypatch):
    identity = np.eye(6)
    edge = (2, 1, 3, identity * 0.5, identity * 0.5)
    equations = []
    ops = SimpleNamespace(
        getFixedNodes=lambda: [1, 3, 4],
        getFixedDOFs=lambda node: [1, 2, 3, 4, 5, 6],
        nodeCoord=lambda node, dof: 3.8 if node == 4 else 0.0,
        equationConstraint=lambda *args: equations.append(args),
        getTime=lambda: 1.0,
        nodeDisp=lambda node, dof=None: [0, 0, -1e-12, 0, 0, 0] if dof is None else -1e-12,
        loadConst=lambda *args: None,
    )

    def run(used_ops, supports, applied, **kwargs):
        assert used_ops is ops
        assert supports == (1, 3)
        assert kwargs["constraints"] == "Penalty"
        assert kwargs["constraint_options"] == (1e12, 1e12)
        assert kwargs["support_reaction"](1, 3) == 1.0
        assert kwargs["freeze"] is False
        return {"gravity_frozen": False}

    monkeypatch.setattr("components.gravity.solver_stack.run_gravity_stage", run)
    report, reactions = solve_edges(ops, [edge], (1, 3), 2, 1)
    assert equations[0] == (2, 1, 1.0, 1, 1, -0.5, 3, 1, -0.5)
    assert len(equations) == 6
    assert report["gravity_frozen"]
    assert reactions[3][2] == 1.0
    equations.clear()
    ops.getFixedDOFs = lambda node: [1, 2, 3]
    with pytest.raises(ValueError, match="fully fixed foundations"):
        solve_edges(ops, [edge], (1, 3), 2, 1)
    assert not equations

def _comparison_fixture():
    from components.model.support_case_contract import PROJECT_PRIMARY_32

    result = {"reactions": [], "nodes": []}
    reference = {"joint_reactions": [], "summary": {"base_reaction_FZ_kN": 320.0}}
    topology = {"node_map": []}
    for tag in PROJECT_PRIMARY_32:
        xyz = dict(x_m=float(tag), y_m=0.0, z_m=0.0)
        result["reactions"].append(dict(node_tag=tag, rx_kN=1., ry_kN=2.,
                                        rz_kN=11., mx_kNm=4., my_kNm=5., mz_kNm=6.))
        result["nodes"].append(dict(tag=tag, **xyz))
        reference["joint_reactions"].append(dict(
            point=str(tag), global_z_basis="GLOBAL_Z_VERIFIED_DEFAULT_AXES",
            local_axis_angles_deg=[0., 0., 0.], F1=1., F2=2., F3=10.,
            M1=4., M2=5., M3=6., **xyz))
        topology["node_map"].append(dict(opensees_node_tag=tag, etabs_point_name=str(tag)))
    return result, reference, topology


@pytest.mark.parametrize("mutate", [
    lambda r, e, t: t["node_map"].append(dict(t["node_map"][0])),
    lambda r, e, t: r["nodes"].append(dict(r["nodes"][0])),
    lambda r, e, t: e["joint_reactions"][0].update(x_m=float("nan")),
    lambda r, e, t: r["nodes"][0].update(z_m=float("nan")),
    lambda r, e, t: e["joint_reactions"][0].update(local_axis_angles_deg=[0., float("nan"), 0.]),
    lambda r, e, t: e["joint_reactions"][0].update(local_axis_angles_deg=[]),
    lambda r, e, t: e["summary"].update(base_reaction_FZ_kN=float("nan")),
    lambda r, e, t: e["summary"].update(base_reaction_FZ_kN=float("inf")),
])
def test_comparison_rejects_ambiguous_or_nonfinite_identity(mutate):
    from components.gravity.native_edges import _compare

    args = _comparison_fixture()
    mutate(*args)
    with pytest.raises(ValueError):
        _compare(*args)


def test_comparison_preserves_valid_signed_six_component_rows():
    from components.gravity.native_edges import _compare

    rows = _compare(*_comparison_fixture())
    assert len(rows) == 32
    for row in rows:
        assert row["delta_Fz_kN"] == 1.0
        for key in ("delta_Fx_kN", "delta_Fy_kN", "delta_Mx_kNm",
                    "delta_My_kNm", "delta_Mz_kNm"):
            assert row[key] == 0.0


def test_project_discovery_binds_all_three_meshes_to_the_selected_export(tmp_path):
    from components.gravity.native_edges import TOPOLOGY, discover_project_inputs

    source = tmp_path / "original.edb"
    source.write_bytes(b"native source")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    context = tmp_path / "00_SOURCE_MANIFEST"
    context.mkdir()
    (context / "PROJECT_CONTEXT.json").write_text(json.dumps(
        {"source_edb_sha256": digest, "source_edb": str(source)}))
    topology = tmp_path / TOPOLOGY
    topology.write_bytes(b"model topology")
    assert discover_project_inputs(tmp_path) is None

    folder = tmp_path / "02_MODEL/SLAB_LOAD_PATH/VERIFIED_NATIVE_WALL_EDGE/01_INPUTS"
    folder.mkdir(parents=True)
    reference = folder / "ETABS_NATIVE_FULL_GRAVITY.json"
    reference.write_text(json.dumps({
        "case": "1. DL + LL",
        "case_definition": [{"name": "Dead", "factor": 1.0}, {"name": "Live", "factor": 1.0}],
        "matched_edb_identity": True,
        "solved_in_separate_verified_copy": True,
        "original_source_edb": str(source),
        "original_source_edb_sha256": digest,
        "summary": {"data_complete": True, "additive_check": True},
    }))
    archives = []
    file_sha = hashlib.sha256(b"{}").hexdigest()
    for size in (4, 8, 16):
        path = folder / f"MESH_{size:02}_Verified_Edge_Input.zip"
        archives.append(path)
        with ZipFile(path, "w") as archive:
            files = dict.fromkeys(REQUIRED_FILES, file_sha)
            files[TOPOLOGY] = hashlib.sha256(topology.read_bytes()).hexdigest()
            for name in files:
                archive.writestr(name, topology.read_bytes() if name == TOPOLOGY else b"{}")
            archive.writestr(MANIFEST, json.dumps(dict(
                source_edb_sha256=digest, mesh_subdivisions=size, gravity_profile=PROFILE,
                derived_model_sha256=file_sha, files=files)))
    assert discover_project_inputs(tmp_path) == (tuple(archives), reference)
    topology.write_bytes(b"different topology")
    with pytest.raises(ValueError, match="selected project"):
        discover_project_inputs(tmp_path)


def _recovery_fixture(tmp_path):
    from components.gravity.native_edges import TOPOLOGY, REFERENCE_NAME

    project = tmp_path / "project"
    project.mkdir()
    source = tmp_path / "original.edb"
    source.write_bytes(b"native source")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    context = project / "00_SOURCE_MANIFEST"
    context.mkdir()
    (context / "PROJECT_CONTEXT.json").write_text(json.dumps(
        {"source_edb_sha256": digest, "source_edb": str(source)}))
    topology = project / TOPOLOGY
    topology.write_bytes(b"model topology")
    reference = tmp_path / REFERENCE_NAME
    reference.write_text(json.dumps({
        "case": "1. DL + LL",
        "case_definition": [{"name": "Dead", "factor": 1.0}, {"name": "Live", "factor": 1.0}],
        "matched_edb_identity": True, "solved_in_separate_verified_copy": True,
        "original_source_edb": str(source), "original_source_edb_sha256": digest,
        "summary": {"data_complete": True, "additive_check": True},
    }))
    archives = []
    for size in (4, 8, 16):
        directory = tmp_path / f"historical_{size}"
        directory.mkdir()
        archive_path = directory / "VERIFIED_STATIC_MODEL_INPUTS.zip"
        archives.append(archive_path)
        members = {name: b"{}" for name in REQUIRED_FILES}
        members[TOPOLOGY] = topology.read_bytes()
        files = {name: hashlib.sha256(data).hexdigest() for name, data in members.items()}
        with ZipFile(archive_path, "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data)
            archive.writestr(MANIFEST, json.dumps(dict(
                source_edb_sha256=digest, mesh_subdivisions=size, gravity_profile=PROFILE,
                derived_model_sha256=files[MODEL], files=files)))
    return project, archives, reference


def test_recover_existing_archives_and_staged_directory(tmp_path):
    from components.gravity.native_edges import (
        recover_project_inputs, missing_project_inputs, discover_project_inputs,
    )

    project, archives, reference = _recovery_fixture(tmp_path)
    assert len(missing_project_inputs(project)) == 4
    staged = tmp_path / "staged"
    with ZipFile(archives[1]) as archive:
        archive.extractall(staged)
    bound = recover_project_inputs(project, [archives[2], staged, archives[0]], reference)
    assert bound == discover_project_inputs(project)
    assert not missing_project_inputs(project)
    assert bound[0][0].read_bytes() == archives[0].read_bytes()
    assert bound[1].read_bytes() == reference.read_bytes()
    with ZipFile(bound[0][1]) as archive:
        assert archive.read(MANIFEST) == (staged / MANIFEST).read_bytes()
    assert recover_project_inputs(project, bound[0], bound[1]) == bound


@pytest.mark.parametrize("failure", ["missing", "duplicate", "tampered", "topology", "reference", "conflict"])
def test_recovery_rejects_invalid_inputs_without_publishing(tmp_path, failure):
    from components.gravity.native_edges import (
        PROJECT_INPUTS, TOPOLOGY, recover_project_inputs, missing_project_inputs,
    )

    project, archives, reference = _recovery_fixture(tmp_path)
    existing = None
    if failure == "missing":
        archives.pop()
    elif failure == "duplicate":
        archives[1] = archives[0]
    elif failure == "tampered":
        with ZipFile(archives[1]) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}
        members[MODEL] = b'{"changed":true}'
        with ZipFile(archives[1], "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data)
    elif failure == "topology":
        (project / TOPOLOGY).write_bytes(b"different topology")
    elif failure == "reference":
        payload = json.loads(reference.read_bytes())
        payload["summary"]["data_complete"] = False
        reference.write_text(json.dumps(payload))
    else:
        folder = project / PROJECT_INPUTS
        folder.mkdir(parents=True)
        existing = folder / "MESH_08_Verified_Edge_Input.zip"
        existing.write_bytes(b"do not overwrite")
    with pytest.raises(ValueError):
        recover_project_inputs(project, archives, reference)
    assert len(missing_project_inputs(project)) == (3 if existing else 4)
    if existing:
        assert existing.read_bytes() == b"do not overwrite"
