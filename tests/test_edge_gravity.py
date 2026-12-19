"""Numerical regressions for independent gross-weight and edge-path checks."""

import pytest

from tools.kobe_recovery.edge_model import audit_weights, edge_paths, integrate


def test_uniform_load_resultant_includes_joint_moments():
    xyz = {"1": [8, 6, 3.8], "2": [8, 12, 3.8]}
    v = {"1": [0, 0, -36, -36, 0, 0], "2": [0, 0, -36, 36, 0, 0]}
    assert integrate(xyz, v) == pytest.approx([0, 0, -72, -648, 576, 0])


def test_detect_duplicate_weight_even_if_total_conserved():
    d = {
        "nodes": {"1": [0, 0, 0], "2": [0, 1, 0]},
        "frames": [
            {
                "category": "BEAM",
                "object": "11",
                "nodes": [1, 2],
                "length": 1.0,
                "properties": {"A": 0.48, "weight": 25.0},
            }
        ],
        "shells": [],
        "load_provenance": [
            {
                "pattern": "Self Weight",
                "source": "FRAME:11",
                "node": n,
                "downward_kN": 6.0,
            }
            for n in [1, 2]
        ],
        "unfactored_patterns": {
            "Self Weight": {str(n): [0, 0, -6, 0, 0, 0] for n in [1, 2]}
        },
    }
    assert audit_weights(d)["BEAM"] == pytest.approx(12)
    d["load_provenance"][1]["node"] = 1
    with pytest.raises(ValueError):
        audit_weights(d)
    d["load_provenance"][1]["node"] = 2
    d["frames"] *= 2
    with pytest.raises(ValueError):
        audit_weights(d)


def test_edge_chain_rejects_existing_span_and_detached_slab():
    chain = list(range(1, 14))
    panels = [
        {"category": "FLOOR", "nodes": [a, a + 1, a + 21, a + 20]} for a in chain[:-1]
    ]
    edge_paths([chain], panels, [])
    with pytest.raises(ValueError):
        edge_paths([chain], panels, [{"nodes": [13, 1]}])
    with pytest.raises(ValueError):
        edge_paths([chain], panels[1:], [])
    with pytest.raises(ValueError):
        edge_paths([chain], panels + panels[:1], [])


def test_corrupt_saved_artifact_never_becomes_a_report(tmp_path):
    import json

    from tools.kobe_recovery.edge_report import STATES, checked, digest

    root = tmp_path / "Edge_Beams" / "Gravity" / "M0"
    parent = tmp_path / "Layouts" / "M0"
    parent.mkdir(parents=True)
    (root / "model").mkdir(parents=True)
    model = "OpenSees_Complete_Model_Data_V118.json"
    for path in (parent / model, root / "model" / model):
        path.write_text("{}")
    file = root / "Full_Supports.csv"
    file.write_text("Fz_kN\n1\n")
    record = {
        "layout": "M0",
        "supports": 32,
        "mapped": 23,
        "devices": 0,
        "states": dict.fromkeys(STATES),
        "model_sha256": digest(root / "model" / model),
        "parent_sha256": digest(parent / model),
        "artifacts": {file.name: digest(file)},
    }
    (root / "Verified.json").write_text(json.dumps(record))
    file.write_text("Fz_kN\n2\n")
    with pytest.raises(ValueError, match="changed artifact"):
        checked(root.parent, "M0", 0)


def test_storey_cut_includes_wall_nodes_but_excludes_loads_at_the_cut(
    monkeypatch, tmp_path
):
    import importlib.util
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    pytest.importorskip("numpy")
    pytest.importorskip("psutil")
    path = Path(__file__).parents[1] / "tools" / "kobe_recovery"
    monkeypatch.syspath_prepend(str(path))
    op = SimpleNamespace(
        eleForce=lambda _: [0.0, 0.0, 7.0, 0.0, 0.0, 0.0, 0.0, 0.0, 5.0, 0.0, 0.0, 0.0]
    )
    monkeypatch.setitem(
        sys.modules, "modal", SimpleNamespace(ops=op, OUT=tmp_path / "Layouts")
    )
    for name in (
        "KOBE_REVIEW_WORKER",
        "OPENSEES_GRAVITY_PROFILE",
        "OPENSEES_SUPPORT_CASE",
        "OPENSEES_SEISMIC_MASS_POLICY",
        "OPENSEES_LINTEL_BEAM_HINGE",
        "OPENSEES_LINTEL_ELASTIC_FACTOR",
    ):
        monkeypatch.setenv(name, "")
    spec = importlib.util.spec_from_file_location(
        "edge_gravity", path / "edge_gravity.py"
    )
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    d = {"nodes": {"10": [0, 0, 0], "11": [0, 0, 1]}}
    cuts = ([1e-5], [[(101, "wall_X", [0, 1])]])
    v = {"10": [0, 0, -2], "11": [0, 0, -12]}
    assert worker.storey_balance(d, cuts, v, tmp_path, "Full") == 0
    assert (
        worker.storey_balance(d, ([1e-5], [[(101, "wall_X", [1])]]), v, tmp_path, "Bad")
        == 7
    )
