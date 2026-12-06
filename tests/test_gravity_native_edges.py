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
