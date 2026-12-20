"""No solver, live process or private input is needed for these checks."""

import json
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_cold_replay as replay


def opening_fixture(folder):
    rows = [
        "time_s,object,story,bay,tag,node_i,node_j,slip_m,shear_kN,signed_work_kJ,slip_reversal,tangent_kN_per_m\n"
    ]
    for t in (0.0, 0.005, 0.01):
        rows.extend(
            f"{t},{i},S,B,{i + 100},{2 * i},{2 * i + 1},0,0,0,0,-1000\n"
            for i in range(1, 101)
        )
    path = folder / "Opening_Shears.csv"
    path.write_text("".join(rows))
    (folder / "Committed_Iterations.csv").write_text(
        "time_s,dt_s\n0.005,0.005\n0.01,0.005\n"
    )
    signature = replay.digest(
        Path(replay.direct.__file__).with_name("m6_opening_history.py")
    )
    return path, {
        "opening_history_file": path.name,
        "opening_recorder_sha256": signature,
    }


def test_opening_archive_gate(tmp_path):
    assert replay.opening_evidence(tmp_path, {}, 0.01, 2) == {}
    path, meta = opening_fixture(tmp_path)
    original = path.read_bytes()
    path.write_bytes(original + b"0.02,partial")
    assert replay.opening_evidence(tmp_path, meta, 0.01, 2) == meta
    for bad in (
        {},
        {"opening_history_file": path.name},
        dict(meta, opening_recorder_sha256="wrong"),
        dict(meta, opening_history_file="../Opening_Shears.csv"),
    ):
        with pytest.raises(ValueError):
            replay.opening_evidence(tmp_path, bad, 0.01, 2)
    for malformed in (
        original[: original.rfind(b"0.01,100,")],
        original.replace(b"0.005,1,", b"0.006,1,", 1),
        original.replace(b"0.005,2,", b"0.005,1,", 1),
        original.replace(b"-1000", b"nan", 1),
    ):
        path.write_bytes(malformed)
        with pytest.raises(ValueError):
            replay.opening_evidence(tmp_path, meta, 0.01, 2)


def member_meta():
    trial = {"trial_sha256": replay.digest(Path(replay.direct.__file__))}
    replay.direct.direct_recorder(SimpleNamespace(GridRecorder=object), trial)
    return trial


def test_member_archive_is_optional_but_must_be_identified(tmp_path):
    assert replay.member_evidence(tmp_path, {}, 0.01, 2) == {}
    trial = member_meta()
    for bad in (
        {"member_index_file": "../Member_Index.json"},
        dict(trial, member_recorder_sha256="wrong"),
        dict(trial, trial_sha256="old"),
        dict(trial, member_index_file="elsewhere"),
    ):
        with pytest.raises(ValueError, match="recorder"):
            replay.member_evidence(tmp_path, bad, 0.01, 2)
    for filename in (replay.MEMBERS, replay.MEMBER_INDEX):
        (tmp_path / filename).write_bytes(b"missing trial receipt")
        with pytest.raises(ValueError, match="Unidentified"):
            replay.member_evidence(tmp_path, {}, 0.01, 2)


@pytest.mark.parametrize(
    "changed", ["member_recorder_sha256", "trial_sha256", "member_index_file"]
)
def test_member_identity_checked_before_driver(tmp_path, monkeypatch, changed):
    state = member_meta()
    state["hashes"] = {
        replay.OPENINGS: "x",
        replay.MEMBERS: "y",
        replay.MEMBER_INDEX: "z",
    }
    state[changed] = "changed"
    h = SimpleNamespace(GridRecorder=object)
    monkeypatch.setattr(replay.direct, "load_runtime", lambda here: (h, {}, None))
    with pytest.raises(ValueError, match="changed after preflight"):
        replay.rerun(tmp_path, "XY", tmp_path, state)


def test_replay_requires_index_and_all_substep_bytes(tmp_path):
    index = tmp_path / replay.MEMBER_INDEX
    history = tmp_path / replay.MEMBERS
    index.write_bytes(b'{"members":[1,2]}')
    valid = b"time_s,tag\n0,1\n0.005,1\n0.01,1\n"
    history.write_bytes(valid)
    state = {
        "prefix_s": 0.01,
        "hashes": {
            index.name: replay.digest(index),
            history.name: replay.prefix_hash(history, 0.01),
        },
    }
    replay.verify_prefix(tmp_path, state, 0.01)
    history.write_bytes(valid.replace(b"0.005,1", b"0.005,2"))
    with pytest.raises(ValueError, match="Member_History"):
        replay.verify_prefix(tmp_path, state, 0.01)
    history.write_bytes(valid + b"0.02,2\n")
    index.write_bytes(b'{"members":[2,1]}')
    with pytest.raises(ValueError, match="Member_Index"):
        replay.verify_prefix(tmp_path, state, 0.01)


def test_recorder_identity_checked_again_before_driver(tmp_path, monkeypatch):
    path, meta = opening_fixture(tmp_path)
    state = {
        **meta,
        "trial_sha256": "x",
        "opening_recorder_sha256": "changed",
        "hashes": {path.name: replay.prefix_hash(path, 0.01)},
    }
    h = SimpleNamespace(GridRecorder=object)
    monkeypatch.setattr(replay.direct, "load_runtime", lambda here: (h, {}, None))
    with pytest.raises(ValueError, match="changed after preflight"):
        replay.rerun(tmp_path, "XY", tmp_path, state)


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
@pytest.mark.parametrize("openings", [True, False])
def test_cold_gate_checks_before_continuing(tmp_path, monkeypatch, diverge, openings):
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
    if openings:
        hinges, meta = opening_fixture(tmp_path)
        state.update(meta, increments=2)
        state["hashes"][hinges.name] = replay.prefix_hash(hinges, 0.01)
    continued = []

    def save(path, data, **kwargs):
        path.write_text(json.dumps(data))

    def run(folder, axis, **kwargs):
        assert (
            axis == "YX" and kwargs["target"] == 40.94 and kwargs["gauge_start_s"] == 0
        )
        folder.mkdir()
        data = src.read_bytes()
        if openings:
            assert issubclass(kwargs["recorder_type"], h.GridRecorder)
            assert kwargs["recorder_type"] is not h.GridRecorder
            raw = hinges.read_bytes()
            if diverge:
                raw = raw.replace(b"-1000", b"-999", 1)
            (folder / hinges.name).write_bytes(raw)
        else:
            assert kwargs["recorder_type"] is h.GridRecorder
            if diverge:
                data = data.replace(b",1", b",2")
        (folder / src.name).write_bytes(data)
        progress = folder / "Progress.json"
        driver.atomic_json(
            progress,
            {
                "status": "DYNAMIC",
                "accepted_s": 0.01,
                "accepted_states": state["increments"] + 1,
            },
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
    h = SimpleNamespace(driver=driver, gravity_check=None, GridRecorder=object)
    monkeypatch.setattr(replay.direct, "controls", lambda h, trial: nullcontext())
    monkeypatch.setattr(replay.direct, "load_runtime", lambda here: (h, {}, None))
    with pytest.raises(ValueError, match="Diverged") if diverge else nullcontext():
        replay.rerun(tmp_path, "YX", slot, state)
    assert continued == ([] if diverge else [True])
    assert driver.atomic_json is save
