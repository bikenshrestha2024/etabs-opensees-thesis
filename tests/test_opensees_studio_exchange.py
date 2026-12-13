"""Private model-lineage exchange tests with synthetic Studio cases."""

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

from components.ui import opensees_studio_exchange as exchange


@dataclass
class ModalResult:
    eigenvalues: list
    h5_path: Path | None = None


def _case(root, source="a" * 64):
    return SimpleNamespace(root=root, model_sha256="b" * 64, config_sha256="c" * 64,
                           source_edb_sha256=source)


def test_studio_exchange_keeps_runs_bound_to_their_exact_edition_revision(tmp_path):
    case = _case(tmp_path)
    one = exchange.publish_revision(case, "openseespy", {"nodes": [{"id": 1, "x": 0}]})
    two = exchange.publish_revision(case, "tcl", {"nodes": [{"tag": 1, "x": 5}]})
    assert one != two
    assert one == exchange.publish_revision(case, "openseespy", {"nodes": [{"id": 1, "x": 0}]})
    path = exchange.publish_run(case, "tcl", two, "Modal", "mode 1", "kN-m-s",
                                ModalResult([1.23]), {"nmodes": 1})

    record = exchange.read_exchange_run(case, path)
    assert record["revision"] == two
    assert record["producer"] == "tcl"
    assert len(exchange.exchange_revisions(case)) == 2
    assert [r["run"] for r in exchange.exchange_runs(case)] == [str(path)]
    assert exchange.exchange_runs(_case(tmp_path, source="d" * 64)) == []
    with pytest.raises(ValueError, match="edition"):
        exchange.publish_run(case, "openseespy", two, "Modal", "mode 1", "kN-m-s",
                             ModalResult([1.23]), {})
    result = path / "Results.json"
    assert result in exchange.exchange_artifacts(case, record)
    result.write_text("bad", encoding="utf-8")
    assert result not in exchange.exchange_artifacts(case, record)
    copied = exchange.write_revision_review(case, exchange.exchange_revisions(case)[0])
    assert copied.is_file() and copied.with_suffix(".materials.json").is_file()
    copied.write_text("edited", encoding="utf-8")
    for revision in exchange.exchange_revisions(case):
        assert all(p.is_file() for p in exchange.revision_artifacts(case, revision))


def test_studio_exchange_rejects_an_incomplete_interrupted_run(tmp_path):
    case = _case(tmp_path)
    revision = exchange.publish_revision(case, "openseespy", {"nodes": []})
    with pytest.raises(OSError):
        exchange.publish_run(case, "openseespy", revision, "Time history", "test", "kN-m-s",
                             ModalResult([], tmp_path / "missing.h5"), {})
    assert exchange.exchange_runs(case) == []
