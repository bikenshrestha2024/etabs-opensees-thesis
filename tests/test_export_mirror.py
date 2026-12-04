"""Export organization never mutates flat source files or existing evidence."""
import hashlib
import json
import os
import pytest
from components.inputs import export_mirror as mirror_module
from components.inputs.export_mirror import export_mirror

def test_mirror_preserves_source_and_categorizes(tmp_path):
    original=tmp_path/"OpenSees_Element_Connectivity.json"
    original.write_text('{"hello":1}')
    load=tmp_path/"OpenSees_Load_Conversion_Audit.csv"
    load.write_text("a,b\n1,2\n")
    e=tmp_path/"source.edb"
    e.write_bytes(b"never touched")
    before=hashlib.sha256(original.read_bytes()).hexdigest()
    manifest=export_mirror(tmp_path)
    data=json.loads(manifest.read_text())
    assert data["status"]=="MIRRORED_LEGACY_PATHS_PRESERVED"
    assert (tmp_path/"01_ETABS_EXPORT"/"02_MAPPING"/original.name).read_bytes()==original.read_bytes()
    assert (tmp_path/"01_ETABS_EXPORT"/"03_LOADS"/load.name).is_file()
    assert e.read_bytes()==b"never touched"
    assert hashlib.sha256(original.read_bytes()).hexdigest()==before
    assert len(data["files"])==2


def test_worker_mirror_ignores_active_conversion_log(tmp_path):
    live_log = tmp_path / "ETABS_OpenSees_Conversion_Log.txt"
    live_log.write_text("active GUI log", encoding="utf-8")
    report = tmp_path / "OpenSees_Complete_Export_Report_V118.json"
    report.write_text("{}", encoding="utf-8")

    manifest = export_mirror(tmp_path, exclude_live_conversion_log=True)
    data = json.loads(manifest.read_text(encoding="utf-8"))

    assert data["excluded_live_logs"] == [str(live_log)]
    assert [entry["original"] for entry in data["files"]] == [str(report)]
    assert live_log.read_text(encoding="utf-8") == "active GUI log"

def test_mirror_fails_before_clobbering_existing_different_file(tmp_path):
    (tmp_path/"OpenSees_Element_Connectivity.json").write_text("source")
    target=tmp_path/"01_ETABS_EXPORT"/"02_MAPPING"
    target.mkdir(parents=True)
    (target/"OpenSees_Element_Connectivity.json").write_text("different")
    with pytest.raises(ValueError, match="differs"):
        export_mirror(tmp_path)
    assert (target/"OpenSees_Element_Connectivity.json").read_text()=="different"


def test_mirror_preserves_file_published_by_a_concurrent_writer(tmp_path, monkeypatch):
    original = tmp_path / "OpenSees_Element_Connectivity.json"
    original.write_bytes(b"source")
    dest = tmp_path / "01_ETABS_EXPORT" / "02_MAPPING" / original.name
    method = "rename" if os.name == "nt" else "link"
    publish = getattr(os, method)

    def concurrent_publish(temporary, target):
        assert target == dest
        dest.write_bytes(b"concurrent writer")
        return publish(temporary, target)

    monkeypatch.setattr(mirror_module.os, method, concurrent_publish)
    with pytest.raises(ValueError, match="Destination created during copy"):
        export_mirror(tmp_path)
    assert dest.read_bytes() == b"concurrent writer"
    assert not list(dest.parent.glob("*.partial"))
    assert not (tmp_path / "01_ETABS_EXPORT" / "00_MANIFEST").exists()

def test_mirror_refuses_symlinked_destination(tmp_path):
    original=tmp_path/"OpenSees_Element_Connectivity.json"
    original.write_text('{"real":true}')
    outside=tmp_path/"external"
    outside.mkdir()
    target=tmp_path/"01_ETABS_EXPORT"
    target.mkdir()
    try:
        (target/"02_MAPPING").symlink_to(outside,target_is_directory=True)
    except (OSError,NotImplementedError):
        pytest.skip("Creating symlinks is not permitted on this Windows runner")
    with pytest.raises(ValueError,match="symlink"):
        export_mirror(tmp_path)
    assert not (outside/original.name).exists()

def test_late_conflict_preflights_before_copying_anything(tmp_path):
    """A conflicting last file must not leave earlier new mirror copies."""
    (tmp_path / "A_Export.json").write_text("source-a", encoding="utf-8")
    (tmp_path / "Z_Export.json").write_text("source-z", encoding="utf-8")
    target = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE"
    target.mkdir(parents=True)
    (target / "Z_Export.json").write_text("older-z", encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        export_mirror(tmp_path)
    assert not (target / "A_Export.json").exists()
    assert (target / "Z_Export.json").read_text() == "older-z"
    assert not (tmp_path / "01_ETABS_EXPORT" / "00_MANIFEST").exists()


def test_symlinked_export_root_rejected(tmp_path):
    actual = tmp_path / "real"
    actual.mkdir()
    (actual / "OpenSees_Element_Connectivity.json").write_text("source")
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(actual, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable")
    with pytest.raises(ValueError, match="symlinked selected export root"):
        export_mirror(alias)
    assert not (actual / "01_ETABS_EXPORT").exists()


def test_manifest_directory_conflict_preflights_before_copy(tmp_path):
    (tmp_path / "source.json").write_text("source")
    target = tmp_path / "01_ETABS_EXPORT"
    target.mkdir()
    (target / "00_MANIFEST").write_text("retain")
    with pytest.raises(ValueError, match="not a directory"):
        export_mirror(tmp_path)
    assert not (target / "01_SOURCE").exists()
    assert (target / "00_MANIFEST").read_text() == "retain"


def test_manifest_write_failure_cleans_temporary_file(tmp_path, monkeypatch):
    from components.inputs import output_contract
    (tmp_path / "source.json").write_text("source")

    def fail(*args, **kwargs):
        raise OSError("synthetic serialization error")

    monkeypatch.setattr(output_contract.json, "dump", fail)
    with pytest.raises(OSError, match="synthetic serialization error"):
        export_mirror(tmp_path)
    folder = tmp_path / "01_ETABS_EXPORT" / "00_MANIFEST"
    assert not list(folder.iterdir())
    assert (tmp_path / "source.json").read_text() == "source"


def test_size_conflict_stops_before_hashing(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    source.write_bytes(b"source bytes")
    dest = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE" / source.name
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"different size")

    def unexpected_digest(path):
        raise AssertionError("unequal lengths need no SHA read")

    monkeypatch.setattr(mirror_module, "_digest", unexpected_digest)
    with pytest.raises(ValueError, match="differs"):
        export_mirror(tmp_path)
    assert source.read_bytes() == b"source bytes"


def test_existing_copy_rechecks_changed_source_before_manifest(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    source.write_bytes(b"source A")
    manifest = export_mirror(tmp_path)
    old_manifest = manifest.read_bytes()
    dest = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE" / source.name
    digest = mirror_module._digest

    def change_after_preflight(path):
        value = digest(path)
        if path == dest:
            source.write_bytes(b"source B")
        return value

    monkeypatch.setattr(mirror_module, "_digest", change_after_preflight)
    with pytest.raises(OSError, match="Source changed after preflight"):
        export_mirror(tmp_path)
    assert manifest.read_bytes() == old_manifest
    assert dest.read_bytes() == b"source A"


def test_hardlinked_copy_is_not_independent_evidence(tmp_path):
    source = tmp_path / "source.json"
    source.write_bytes(b"source")
    dest = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE" / source.name
    dest.parent.mkdir(parents=True)
    try:
        os.link(source, dest)
    except OSError:
        pytest.skip("Hardlinks unavailable")
    with pytest.raises(ValueError, match="aliases original"):
        export_mirror(tmp_path)
    assert source.samefile(dest)
    from components.inputs.folder_audit import audit_export_structure
    assert audit_export_structure(tmp_path)["conflicting_categorized_copies"]
