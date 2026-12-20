"""No power settings, real processes or power transitions in these tests."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_power as power


def session():
    return dict(
        slept=2.0,
        workers={
            name: dict(
                pid=i,
                created=12.0,
                accepted_s=0.6,
                status="DYNAMIC",
                paused=name.startswith("ref"),
            )
            for i, name in enumerate(
                ("trial XY", "trial YX", "reference XY", "reference YX"), start=1
            )
        },
    )


def test_verify_requires_observed_wake_and_advancement_of_each_trial():
    before = session()
    after = deepcopy(before)
    assert "Windows" in power.check_resume(before, after)
    after["slept"] += 1800
    after["workers"]["trial XY"]["accepted_s"] += 0.01
    assert "trial YX" in power.check_resume(before, after)
    after["workers"]["trial YX"]["accepted_s"] += 0.01
    assert power.check_resume(before, after).startswith("Verified")
    assert power.check_resume(after, after, require_wake=False).startswith("Waiting")


@pytest.mark.parametrize(
    "change",
    [
        dict(pid=88),
        dict(created=13),
        dict(accepted_s=0.4),
        dict(status="FAILED"),
        dict(paused=True),
        dict(status="FULL SOLVER COMPLETE"),
    ],
)
def test_bad_wake(change):
    before = session()
    after = deepcopy(before)
    after["slept"] += 3600
    after["workers"]["trial XY"].update(change)
    with pytest.raises(ValueError):
        power.check_resume(before, after)


def test_hold_cannot_advance_while_still_marked_paused():
    before = session()
    after = deepcopy(before)
    after["slept"] += 50
    after["workers"]["reference XY"]["accepted_s"] += 0.01
    with pytest.raises(ValueError):
        power.check_resume(before, after)


@pytest.fixture
def simulated(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    monkeypatch.setattr(power, "ARCHIVE", tmp_path / "receipt")
    monkeypatch.setattr(power, "hibernate_allowed", lambda: True)
    monkeypatch.setattr(power, "observe", session)
    monkeypatch.setattr(
        power,
        "subprocess",
        SimpleNamespace(
            CREATE_NO_WINDOW=1, run=lambda args, **kwargs: calls.append(args)
        ),
    )
    return calls


def test_cancel_does_nothing(simulated):
    assert power.request_hibernate(lambda: False) is None
    assert not power.ARCHIVE.exists() and not simulated


def test_no_sleep_unsupported_or_session_changed(simulated, monkeypatch):
    monkeypatch.setattr(power, "hibernate_allowed", lambda: False)
    with pytest.raises(ValueError):
        power.request_hibernate(lambda: True)
    monkeypatch.setattr(power, "hibernate_allowed", lambda: True)

    def confirm():
        def missing():
            raise ValueError("gone")

        monkeypatch.setattr(power, "observe", missing)
        return True

    with pytest.raises(ValueError, match="gone"):
        power.request_hibernate(confirm)
    assert not simulated


def test_mocked_hibernate_only_no_force_or_restart(simulated):
    assert power.request_hibernate(lambda: True) == session()
    assert len(simulated) == 1 and simulated[0][1:] == ["/h"]
    assert simulated[0][0].endswith("shutdown.exe")
    assert power.read(next(power.ARCHIVE.glob("*before.json"))) == session()


def test_failed_archive_blocks_power_action(simulated, monkeypatch):
    def missing(*args):
        raise OSError("disk")

    monkeypatch.setattr(power, "store_snapshot", missing)
    with pytest.raises(OSError, match="disk"):
        power.request_hibernate(lambda: True)
    assert not simulated
