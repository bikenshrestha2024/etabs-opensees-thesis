"""Rebuild tool: new folder only, source untouched, wall settings applied, old results left behind."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import rebuild_saved_project as RB  # noqa: E402


def _source(tmp_path):
    src = tmp_path / "Saved"
    (src / "OpenSees_Runtime_V118").mkdir(parents=True)
    (src / "OpenSees_Runtime_V118" / "old.py").write_text("old", encoding="utf-8")
    (src / "OpenSees_Analysis_Results").mkdir()
    (src / "OpenSees_Analysis_Results" / "old.csv").write_text("old", encoding="utf-8")
    (src / RB.CONFIG).write_text(json.dumps({"keep": 7}), encoding="utf-8")
    (src / RB.DATA).write_text("{}", encoding="utf-8")
    return src


def _hashes(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file()}


def _fake_export(errors=()):
    def export(folder, *, runtime_dir):
        assert Path(runtime_dir) == ROOT
        (Path(folder) / RB.DATA).write_text('{"new": 1}', encoding="utf-8")
        (Path(folder) / RB.REPORT).write_text(
            json.dumps({"assembly_errors": list(errors), "mesh_nodes": 5}), encoding="utf-8")
    return export


def test_new_folder_gets_settings_and_source_is_unchanged(tmp_path, monkeypatch):
    src = _source(tmp_path)
    before = _hashes(src)
    monkeypatch.setattr("components.model.assembly.prepare_complete_export", _fake_export())
    record = RB.rebuild_saved_project(src, tmp_path / "New")
    config = json.loads((tmp_path / "New" / RB.CONFIG).read_text(encoding="utf-8"))
    assert config == {"keep": 7, "wall_max_cell_size_m": 1.0,
                      "wall_flexural_stiffness_basis": "NBC_TABLE_3_1_CRACKED"}
    assert record["wall_stiffness_factors"] == {"ULS": 0.5, "SLS": 0.7}
    assert record["source_model_data_sha256"] == before[RB.DATA] != record["model_data_sha256"]
    assert not (tmp_path / "New" / "OpenSees_Analysis_Results").exists()
    assert not (tmp_path / "New" / "OpenSees_Runtime_V118" / "old.py").exists()
    assert _hashes(src) == before


def test_refuses_existing_nested_or_invalid_folders(tmp_path):
    src = _source(tmp_path)
    (tmp_path / "Exists").mkdir()
    for source, target in ((src, tmp_path / "Exists"), (src, src), (src, src / "inside"),
                           (tmp_path / "Exists", tmp_path / "New")):
        with pytest.raises(ValueError):
            RB.rebuild_saved_project(source, target)
    with pytest.raises(ValueError):
        RB.rebuild_saved_project(src, tmp_path / "New", wall_basis="OTHER")
    with pytest.raises(ValueError):
        RB.rebuild_saved_project(src, tmp_path / "New", wall_mesh_m=-1.0)
    assert not (tmp_path / "New").exists()


def test_assembly_errors_are_reported(tmp_path, monkeypatch):
    monkeypatch.setattr("components.model.assembly.prepare_complete_export", _fake_export(["bad load"]))
    with pytest.raises(RuntimeError, match="bad load"):
        RB.rebuild_saved_project(_source(tmp_path), tmp_path / "New")
