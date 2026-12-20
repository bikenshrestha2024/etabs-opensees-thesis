"""No solver, live process or private input is needed for these checks."""

import json
import os
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_cold_replay as replay


def test_partial_line_after_last_accepted_end_is_discarded(tmp_path):
    src = tmp_path / "clock.csv"
    clean = b"time_s,v\n0.0,3\n0.005,5\n0.01,1\n"
    src.write_bytes(clean)
    expected = replay.prefix_hash(src, 0.01)
    src.write_bytes(clean + b"0.02,999")
    assert replay.prefix_hash(src, 0.01) == expected
    with pytest.raises(ValueError):
        replay.prefix_hash(src, 0.02)


def test_divergent_intermediate_substep_rejected_even_if_last_line_matches(tmp_path):
    src = tmp_path / "clock.csv"
    src.write_bytes(b"time_s,v\n0.005,2\n0.010,5\n")
    expected = {"prefix_s": 0.01, "hashes": {src.name: replay.prefix_hash(src, 0.01)}}
    replay.verify_prefix(tmp_path, expected, 0.01)
    src.write_bytes(b"time_s,v\n0.005,3\n0.010,5\n")
    with pytest.raises(ValueError, match="clock.csv"):
        replay.verify_prefix(tmp_path, expected, 0.01)
    with pytest.raises(ValueError, match="clock"):
        replay.verify_prefix(tmp_path, expected, 0.02)


@pytest.mark.parametrize(
    "name",
    ["m6_direct_trial.py", "m6_direct_queue.py", "history.py", "m6_reference_hold.py"],
)
def test_not_relying_on_previous_pid(tmp_path, name):
    worker = SimpleNamespace(
        pid=os.getpid() + 99999,
        name=lambda: "python.exe",
        cwd=lambda: str(tmp_path),
        cmdline=lambda: ["python", name],
    )
    with pytest.raises(RuntimeError, match="live"):
        replay.check_idle(tmp_path, [worker])


@pytest.mark.parametrize("ram,commit,space", [(9, 11, 25), (12, 10, 25), (12, 11, 23)])
def test_resource_gates(ram, commit, space):
    with pytest.raises(RuntimeError):
        replay.check_resources(ram, commit, space)


def test_new_attempt_and_failure_discovery(tmp_path):
    assert replay.latest_attempt("YX", tmp_path) is None
    first = replay.reserve(tmp_path, "YX")
    replay.write_state(
        first,
        {"status": "FAILED", "failure": "diverged", "verified": False, "prefix_s": 0.4},
    )
    assert replay.latest_attempt("YX", tmp_path)["failure"] == "diverged"
    second = replay.reserve(tmp_path, "YX")
    assert first != second and (first / "Cold.json").is_file()
    replay.write_state(
        second,
        {
            "status": "REPLAYING",
            "pid": 1,
            "started": 0,
            "prefix_s": 0.4,
            "verified": False,
        },
    )
    state = replay.latest_attempt("YX", tmp_path)
    assert state["status"] == "INTERRUPTED"
    assert state["path"] == str(second / "YX")
    assert replay.latest_attempt("XY", tmp_path) is None
    with pytest.raises(ValueError):
        replay.latest_attempt("..", tmp_path)


@pytest.mark.skipif(os.name != "nt", reason="Windows file sharing semantics")
def test_open_writer_blocks_even_if_process_list_is_empty(tmp_path):
    src = tmp_path / "test.csv"
    with src.open("w") as stream:
        stream.write("sample\n")
        stream.flush()
        with pytest.raises(RuntimeError, match="live writer"):
            replay.check_closed(src)
    replay.check_closed(src)


@pytest.mark.skipif(os.name != "nt", reason="Windows interprocess byte lock")
def test_single_orientation_and_lock_reuse(tmp_path):
    with replay.exclusive(tmp_path), pytest.raises(OSError), replay.exclusive(tmp_path):
        pass
    with replay.exclusive(tmp_path):
        pass


@pytest.mark.parametrize("diverge", [True, False])
def test_cold_gate_checks_before_continuing(tmp_path, monkeypatch, diverge):
    slot = replay.reserve(tmp_path, "YX")
    src = tmp_path / "clock.csv"
    src.write_bytes(b"time_s,value\n0.01,1\n")
    state = {
        "verified": False,
        "trial_sha256": "x",
        "increments": 1,
        "prefix_s": 0.01,
        "hashes": {src.name: replay.prefix_hash(src, 0.01)},
    }
    continued = []

    def save(path, data, **kwargs):
        path.write_text(json.dumps(data))

    def run(folder, axis, **kwargs):
        assert (
            axis == "YX" and kwargs["target"] == 40.94 and kwargs["gauge_start_s"] == 0
        )
        folder.mkdir()
        data = src.read_bytes()
        (folder / src.name).write_bytes(data.replace(b",1", b",2") if diverge else data)
        progress = folder / "Progress.json"
        driver.atomic_json(
            progress, {"status": "DYNAMIC", "accepted_s": 0.01, "accepted_states": 2}
        )
        continued.append(state["verified"])
        driver.atomic_json(
            progress,
            {
                "status": "FULL SOLVER COMPLETE",
                "accepted_s": 40.94,
                "full_record": True,
            },
        )

    driver = SimpleNamespace(run=run, atomic_json=save)
    h = SimpleNamespace(driver=driver, gravity_check=None, GridRecorder=None)
    monkeypatch.setattr(replay.direct, "controls", lambda h, trial: nullcontext())
    monkeypatch.setattr(replay.direct, "load_runtime", lambda here: (h, {}, None))
    with pytest.raises(ValueError, match="Diverged") if diverge else nullcontext():
        replay.rerun(tmp_path, "YX", slot, state)
    assert continued == ([] if diverge else [True])
    assert driver.atomic_json is save
