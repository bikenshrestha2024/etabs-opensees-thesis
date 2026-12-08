"""Source-bound generation and publication checks for JSON field guides."""
import hashlib
import subprocess
from pathlib import Path

import pytest

from tools.build_json_documentation import generate


def _tracked_source(root):
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    source = root / "input.json"
    source.write_bytes(b'{"initial": 1}\n')
    subprocess.run(["git", "-C", str(root), "add", source.name], check=True)
    return source


def test_json_docs_include_only_tracked_sources(tmp_path):
    _tracked_source(tmp_path)
    (tmp_path / "local.json").write_bytes(b'{"local_only": true}\n')
    result = generate(tmp_path)
    assert result["files"] == 1
    assert "local.json" not in Path(result["index"]).read_text(encoding="utf-8")
    assert not (tmp_path / "docs/json/files/local.json.md").exists()
    assert not generate(tmp_path, check=True)["issues"]


def test_json_doc_hash_and_fields_use_same_snapshot(tmp_path, monkeypatch):
    source = _tracked_source(tmp_path)
    snapshot = b'{"observed": 2}\n'
    original_read = Path.read_bytes

    def source_snapshot(path):
        return snapshot if path == source else original_read(path)

    monkeypatch.setattr(Path, "read_bytes", source_snapshot)
    generate(tmp_path)
    page = (tmp_path / "docs/json/files/input.json.md").read_text(encoding="utf-8")
    assert hashlib.sha256(snapshot).hexdigest() in page
    assert "$.observed" in page
    assert "$.initial" not in page


def test_failed_index_publication_retains_previous_guides(tmp_path, monkeypatch):
    source = _tracked_source(tmp_path)
    report = generate(tmp_path)
    index = Path(report["index"])
    prior_index = index.read_bytes()
    guide = tmp_path / "docs/json/files/input.json.md"
    prior_guide = guide.read_bytes()
    stale = guide.with_name("moved.json.md")
    stale.write_text("previous guide", encoding="utf-8")
    source.write_bytes(b'{"new_fields": 2}\n')
    original_replace = Path.replace

    def refused_replace(path, destination):
        if destination == index:
            raise OSError("index publication failed")
        return original_replace(path, destination)

    with monkeypatch.context() as patches:
        patches.setattr(Path, "replace", refused_replace)
        with pytest.raises(OSError, match="index publication failed"):
            generate(tmp_path)
    assert index.read_bytes() == prior_index
    assert guide.read_bytes() == prior_guide
    assert stale.is_file()
    generate(tmp_path)
    assert "$.new_fields" in guide.read_text(encoding="utf-8")
    assert not stale.exists()
    assert not generate(tmp_path, check=True)["issues"]
