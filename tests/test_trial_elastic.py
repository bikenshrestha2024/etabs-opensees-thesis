"""Independent elastic dispatch guards. No actual launches."""

import sys

import pytest

from tools.preview50_queue import elastic_trial as elastic


@pytest.mark.parametrize(
    ("args", "holds", "expected", "calls"),
    [
        ([], [], 0, 0),
        (["--one"], ["P36 queue active or pending"], 2, 0),
        (["--one"], ["existing attempt"], 2, 0),
        (["--one"], [], 0, 1),
    ],
)
def test_elastic_intent(monkeypatch, args, holds, expected, calls):
    job = {"layout": "M5"}
    ran = []
    monkeypatch.setattr(sys, "argv", ["trial", *args])
    monkeypatch.setattr(elastic, "_ready", lambda: (job, holds))
    monkeypatch.setattr(elastic, "_run", ran.append)
    monkeypatch.setattr(
        elastic.psutil,
        "Process",
        lambda: type("Fake", (), {"nice": lambda self, x: None})(),
    )
    assert elastic._main() == expected
    assert ran == [job] * calls


def test_wrong_plan_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(elastic.binding, "DEST", tmp_path)
    (tmp_path / "HeldManifest.json").write_text("{}")
    with pytest.raises(ValueError, match="Unknown held manifest"):
        elastic._ready()


def test_busy_reservation_stays_intact(monkeypatch, tmp_path):
    monkeypatch.setattr(elastic, "BUILD", tmp_path)
    reservation = tmp_path / "Elastic.lock"
    reservation.write_text("existing")
    monkeypatch.setattr(elastic.os, "environ", {})
    with pytest.raises(FileExistsError):
        elastic._run({"layout": "M5"})
    assert reservation.read_text() == "existing"
