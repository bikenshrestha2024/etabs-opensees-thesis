"""Exercise the offline controller with fake work units and no analysis."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.kobe_recovery import layout_batch as batch


@pytest.fixture
def study(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "Study"
    suite = {
        (name, axis): SimpleNamespace(event=name, orientation=axis)
        for name in ("A", "Kobe", "B", "C", "D", "E", "F", "G")
        for axis in ("XY", "YX")
    }
    calls = []

    def key(layout, m):
        return layout + "_" + m.event + "_" + m.orientation

    def nominal(folder, layout, m, *args):
        dest = folder / "Runs" / key(layout, m)
        calls.append(("run", layout, m.event, m.orientation, dest.exists()))
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "Complete.json").touch()

    def alternate(folder, layout, m, *args):
        dest = folder / "Sensitivity" / key(layout, m)
        calls.append(("alt", layout, m.event, m.orientation, dest.exists()))
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "Check.json").touch()

    screen = SimpleNamespace(
        LAYOUTS=tuple("M" + str(i) for i in range(7)),
        LINKS={"M2": 20, "M4": 20, "M6": 40},
        case_id=key,
        load_suite=lambda _: suite,
        run=nominal,
    )
    sizing = SimpleNamespace(evaluate=alternate)
    published = Mock()
    monkeypatch.setattr(batch, "publish", published)
    monkeypatch.setattr(batch, "prepare", lambda *args: ("basis", "links"))

    def run(**kwargs):
        return batch.execute(root, tmp_path, screen, sizing, **kwargs)

    return SimpleNamespace(
        root=root,
        run=run,
        calls=calls,
        screen=screen,
        sizing=sizing,
        published=published,
    )


def test_kobe_first_limit_resume_and_publish(study):
    assert study.run(limit=2) == 2
    assert study.calls == [("run", "M0", "Kobe", axis, False) for axis in ("XY", "YX")]
    assert study.run(kobe_only=True) == 12
    study.published.assert_not_called()
    assert all(c[2] == "Kobe" for c in study.calls)
    assert study.run() == 98
    study.published.assert_called_once_with(study.root, Path.cwd())
    assert len([1 for c in study.calls if not c[-1] and c[0] == "run"]) == 112
    assert len([1 for c in study.calls if not c[-1] and c[0] == "alt"]) == 48
    study.calls.clear()
    assert study.run() == 0
    assert len(study.calls) == 160 and all(c[-1] for c in study.calls)


def test_time_stop_between_nominal_and_alternate(study, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(batch.time, "monotonic", lambda: clock[0])
    nominal = study.screen.run

    def work(folder, layout, m, *args):
        nominal(folder, layout, m, *args)
        if layout == "M2":
            clock[0] = 4000.0

    study.screen.run = work
    study.run(hours=1)
    assert study.calls[-1] == ("run", "M2", "Kobe", "XY", False)
    study.published.assert_not_called()
    assert study.run(limit=1) == 1
    assert study.calls[-1] == ("alt", "M2", "Kobe", "XY", False)


def test_failed_validation_stops_publication(study):
    study.screen.run = Mock(side_effect=ValueError("Changed input digest"))
    with pytest.raises(ValueError, match="digest"):
        study.run()
    study.published.assert_not_called()


def test_exclusive_lock_released_on_error(tmp_path):
    with pytest.raises(KeyboardInterrupt), batch.lock(tmp_path):
        with pytest.raises(RuntimeError, match="active"), batch.lock(tmp_path):
            pytest.fail("double entry")
        raise KeyboardInterrupt
    with batch.lock(tmp_path):
        pass


def test_pending_basis_not_published_until_checked(tmp_path, monkeypatch):
    def generate(dest, layout):
        assert dest.name == layout
        dest.mkdir(parents=True)
        (dest / "Basis.json").write_text("{}")

    monkeypatch.setattr(batch.layout_basis, "run", generate)
    verifier = Mock(side_effect=ValueError("fingerprint"))
    monkeypatch.setattr(batch, "verified", verifier)
    with pytest.raises(ValueError, match="fingerprint"):
        batch.prepare(tmp_path, "M2", None)
    assert not (tmp_path / "Bases/M2").exists()
    verifier.side_effect = None
    verifier.return_value = "valid"
    assert batch.prepare(tmp_path, "M2", None) == "valid"
    assert (tmp_path / "Bases/M2/Basis.json").is_file()
    assert len(list((tmp_path / "Bases").glob("pending_*"))) == 1
    monkeypatch.setattr(
        batch.layout_basis, "run", lambda *args: pytest.fail("overwrote existing basis")
    )
    assert batch.prepare(tmp_path, "M2", None) == "valid"


@pytest.mark.parametrize(
    "kwargs",
    [{"limit": 0}, {"hours": -1}, {"hours": float("nan")}, {"hours": float("inf")}],
)
def test_invalid_budgets_fail_before_work(study, kwargs):
    with pytest.raises(ValueError, match="positive"):
        study.run(**kwargs)
    assert not study.calls


def test_stale_gravity_or_staged_copy_cannot_be_resumed(tmp_path, monkeypatch):
    import json
    import sys

    monkeypatch.chdir(tmp_path)
    src = tmp_path / batch.GRAVITY / "M0"
    dest = tmp_path / "Bases/M0"
    for folder in (src, dest):
        (folder / "model").mkdir(parents=True)
        for name in (batch.MODEL, batch.CONFIG, "Base_Transfer.json"):
            (folder / name).write_text(name)
    sha = batch.layout_basis.digest
    record = {
        "model_sha256": sha(src / batch.MODEL),
        "config_sha256": sha(src / batch.CONFIG),
        "seismic_preload_kN": 31,
    }
    (src / "Verified.json").write_text(json.dumps(record))
    (src / "Devices.json").write_text('{"links":[]}')
    (dest / "Plan.json").write_text('{"links":[]}')
    (dest / "Gravity.json").write_text(
        '{"gravity_frozen":true,"support_vertical_reaction_kN":31}'
    )
    manifest = {
        "extractor": batch.PILOT,
        "source": sha(src / "Verified.json"),
        "model": record["model_sha256"],
    }
    (dest / "Basis.json").write_text(json.dumps(manifest))
    fake = SimpleNamespace(
        __file__=str(tmp_path / "edge_report.py"), checked=Mock(return_value=record)
    )
    monkeypatch.setitem(sys.modules, "edge_report", fake)

    def require(p, msg):
        if not p:
            raise ValueError(msg)

    screen = SimpleNamespace(
        sha=sha,
        LINKS={},
        read=lambda p: json.loads(p.read_bytes()),
        require=require,
        basis=Mock(return_value=42),
    )
    assert batch.verified(tmp_path, "M0", screen) == 42
    fake.checked.assert_called_once_with(src.parent, "M0", 0)
    for path in (
        src / "Verified.json",
        src / batch.MODEL,
        src / batch.CONFIG,
        dest / batch.CONFIG,
        dest / batch.MODEL,
        dest / "Base_Transfer.json",
    ):
        old = path.read_bytes()
        path.write_bytes(old + b" ")
        with pytest.raises(ValueError, match="fingerprint"):
            batch.verified(tmp_path, "M0", screen)
        path.write_bytes(old)
    manifest["extractor"] = "0" * 64
    (dest / "Basis.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="fingerprint"):
        batch.verified(tmp_path, "M0", screen)
    screen.basis.assert_called_once()


def test_publication_requires_all_alternate_receipts(study):
    study.sizing.evaluate = Mock()
    with pytest.raises(ValueError, match="Incomplete"):
        study.run()
    study.published.assert_not_called()
