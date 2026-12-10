import hashlib
import json
import pytest
from components.gravity import native_reference_select as m
from components.gravity.native_edges import PROJECT_INPUTS, REFERENCE_NAME


def extraction(edb, status=m.COPY_STATUS, **over):
    d = dict(schema=m.SCHEMA, case="1. DL + LL", case_definition=[dict(name="Dead", factor=1.0, type=0), dict(name="Live", factor=1.0, type=0)],
             matched_edb_identity=True, model_identity_status=status, source_model_edb=str(edb),
             source_model_edb_sha256=hashlib.sha256(edb.read_bytes()).hexdigest(),
             summary=dict(data_complete=True, additive_check=True, base_reaction_FZ_kN=1.0), joint_reactions=[dict(point="1")])
    d.update(over)
    return d


@pytest.fixture
def project(tmp_path):
    edb = tmp_path / "model.EDB"
    edb.write_bytes(b"edb bytes")
    run = tmp_path / "02_GRAVITY" / "RUNS" / "r1"
    run.mkdir(parents=True)
    return tmp_path, edb, run


def test_derive_maps_existing_fields_only(project):
    _, edb, _ = project
    out = m.derive_reference(extraction(edb), "ab" * 32)
    assert out["original_source_edb_sha256"] == hashlib.sha256(b"edb bytes").hexdigest()
    assert out["solved_in_separate_verified_copy"] is True and out["joint_reactions"] == [dict(point="1")]


@pytest.mark.parametrize("over,match", [
    (dict(schema="x"), "not a"), (dict(case="2. other"), "case is"), (dict(matched_edb_identity=False), "not matched"),
    (dict(model_identity_status="SAME_EDB_PATH"), "identical-bytes"), (dict(summary=dict(data_complete=False, additive_check=True)), "incomplete"),
    (dict(joint_reactions=[]), "no joint"), (dict(source_model_edb_sha256=""), "missing"),
    (dict(case_definition=[dict(name="Dead", factor=1.0), dict(name="Live", factor=0.3)]), "not exactly Dead")])
def test_derive_refuses(project, over, match):
    _, edb, _ = project
    with pytest.raises(ValueError, match=match):
        m.derive_reference(extraction(edb, **over), "00")


def test_select_writes_once_and_never_overwrites(project):
    root, edb, run = project
    (run / "etabs_gravity.json").write_text(json.dumps(extraction(edb)))
    res = m.select_and_write(root)
    target = root / PROJECT_INPUTS / REFERENCE_NAME
    assert target.is_file() and res["written"] == str(target)
    assert json.loads(target.read_text())["derived_from_sha256"]
    with pytest.raises(ValueError, match="never overwritten"):
        m.select_and_write(root)


def test_select_refuses_when_nothing_valid_or_edb_changed(project):
    root, edb, run = project
    with pytest.raises(ValueError, match="no valid"):
        m.select_and_write(root)
    (run / "etabs_gravity.json").write_text(json.dumps(extraction(edb, model_identity_status="SAME_EDB_PATH")))
    with pytest.raises(ValueError, match="identical-bytes"):
        m.select_and_write(root)
    (run / "etabs_gravity.json").write_text(json.dumps(extraction(edb)))
    edb.write_bytes(b"changed after extraction")
    with pytest.raises(ValueError, match="no valid"):
        m.select_and_write(root)
    assert not (root / PROJECT_INPUTS / REFERENCE_NAME).exists()
