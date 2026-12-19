"""Numerical unit checks and safe admission for the M6 wall sensitivity study."""

import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_peak_queue as queue
from tools.kobe_recovery.m6_peak_control import checked_card, limits, record
from tools.kobe_recovery.m6_peak_basis import basis


def test_principal_stress_and_layer_count():
    assert limits(-2, -2, 3) == (-5, 1)

    class Mock:
        def eleResponse(self, e, which, gp, what, fiber, result):
            assert (e, which, what) == (106138, "material", "fiber")
            return [0.0, 0.0, 6.0, 0.0, 0.0]

    data = record(Mock())
    assert len(data) == 12
    assert all(r["min_strain"] == -3 and r["min_kPa"] == -6 for r in data)


def test_card_rejects_stiffness_change():
    base = [33541020.0, 0.2, 2315.0]
    card = base + [30000.0, 0.6, 0.5, 2, 0.71]
    assert checked_card(card, base) == tuple(card)
    with pytest.raises(ValueError):
        checked_card([30000000, *card[1:]], base)
    with pytest.raises(ValueError):
        checked_card([*card[:-1], float("nan")], base)


def dump(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x))


@pytest.fixture
def queued(tmp_path):
    d = tmp_path.resolve() / "Load_Path"
    home = d / "PeakPair"
    pair = {"XY": "XY", "YX": "YX"}
    for folder in (d.parent, d / "SharedPair", home):
        dump(folder / "Pair.json", pair)
        if folder != home:
            for axis in pair:
                dump(
                    folder / axis / "Progress.json",
                    dict(
                        orientation=axis,
                        status="FAILED",
                        target_s=40.94,
                        worker_pid=5,
                        layout="M6",
                    ),
                )
    dump(home / "Queued.json", pair)
    return home


def test_admission_waits_for_worker_and_ram(queued, monkeypatch):
    monkeypatch.setattr(queue, "worker_matches", lambda *a: None)
    assert queue.ready(queued, "XY", 14) != "READY"
    monkeypatch.setattr(queue, "worker_matches", lambda *a: False)
    assert queue.ready(queued, "XY", 9.99) != "READY"
    assert queue.ready(queued, "XY", 10) == "READY"
    p = queued.parent / "SharedPair/XY/Progress.json"
    dump(p, dict(json.loads(p.read_bytes()), status="DYNAMIC", accepted_s=1.5))
    assert queue.ready(queued, "XY", 15) != "READY"
    assert queue.ready(queued, "YX", 15) == "READY"
    (queued / "XY").mkdir()
    with pytest.raises(FileExistsError):
        queue.ready(queued, "XY", 15)


def test_predecessor_wait_and_mismatch(queued, monkeypatch):
    monkeypatch.setattr(queue, "worker_matches", lambda *a: False)
    p = queued.parent / "SharedPair/YX/Progress.json"
    p.rename(p.with_suffix(".bak"))
    assert queue.ready(queued, "XY", 18) != "READY"
    dump(p, dict(orientation="XY", status="FAILED", target_s=40.94, layout="M6"))
    with pytest.raises(ValueError):
        queue.ready(queued, "XY", 18)


def test_optional_local_evidence():
    data = os.environ.get("M6_OPENING_ROOT")
    if not data or not (Path(data) / "Load_Path/PeakPair/Wall_Fit.json").exists():
        pytest.skip("Private peak fit and roof cut data unavailable")
    study = Path(data)
    q = basis(study)
    assert q == json.loads((study / "Load_Path/PeakPair/Wall_Fit.json").read_bytes())
    assert q["max_cut_step_change"] < 0.01
