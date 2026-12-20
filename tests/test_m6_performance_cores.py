import json
import struct
import sys

import pytest

from tools.kobe_recovery import m6_performance_cores as cores


def cpu(i, *, core=None, group=0, level=None, flags=0, uid=None):
    return struct.pack(
        "<IIIH6B12x",
        32,
        0,
        256 + i if uid is None else uid,
        group,
        i,
        (i - i % 2 if i < 16 else i) if core is None else core,
        0,
        0,
        int(i < 16) if level is None else level,
        flags,
    )


ALL = (1 << 32) - 1
DATA = b"".join(cpu(i, flags=i % 2) for i in range(32))
POOLS = {"XY": [2, 4, 6], "YX": [10, 12, 14]}


def test_variable_records_and_physical_indices():
    unknown = struct.pack("<II", 8, 99)
    data = unknown + b"".join(cpu(i, flags=1) for i in reversed(range(32)))
    result = cores.select(data, ALL)
    assert result["logical_processors"] == POOLS
    assert result["physical_cores"] == list(range(0, 16, 2))
    assert result["group"] == 0 and result["efficiency_class"] == 1
    assert cores.select(DATA, ALL ^ 4)["logical_processors"]["XY"] == [3, 4, 6]
    replaced = DATA.replace(cpu(2), cpu(2, flags=2))
    assert cores.select(replaced, ALL)["logical_processors"]["XY"] == [3, 4, 6]


@pytest.mark.parametrize(
    "data",
    [
        b"",
        DATA[:-1],
        DATA + b"x",
        bytes(32),
        struct.pack("<II", 8, 0),
        DATA + cpu(32, group=1),
        DATA + cpu(64),
        DATA + cpu(32, core=80),
        DATA + cpu(1, uid=800),
        DATA + cpu(32, uid=260),
        DATA + cpu(32, core=0),
        DATA[: 16 * 32],
        DATA[4 * 32 :],
    ],
)
def test_invalid_or_ambiguous_topology(data):
    with pytest.raises(ValueError):
        cores.select(data, ALL)


def test_no_widening_or_substitution():
    with pytest.raises(ValueError, match="unavailable"):
        cores.select(DATA, ALL ^ (3 << 2))


def test_child_rechecks_own_plan_and_forwards_trial(monkeypatch):
    plan = cores.select(DATA, ALL)
    source = str(cores.Path(cores.__file__).resolve().with_name("m6_direct_trial.py"))
    calls = []
    monkeypatch.setattr(cores, "plan", lambda: plan)
    monkeypatch.setattr(cores, "_bind", lambda pool: calls.append(pool))
    monkeypatch.setattr(sys, "argv", ["unused"])
    monkeypatch.setattr(
        cores.runpy,
        "run_path",
        lambda path, run_name: calls.append((path, run_name, sys.argv)),
    )
    with pytest.raises(ValueError):
        cores.worker(json.dumps(plan), "other.py", "XY")
    with pytest.raises(RuntimeError, match="changed"):
        cores.worker("{}", source, "XY")
    assert not calls
    options = ["--guarded-cutback", "--carry-halves"]
    cores.worker(json.dumps(plan), source, "YX", *options)
    assert calls == [POOLS["YX"], (source, "__main__", [source, "YX", *options])]


def test_set_only_current_handle_and_check_readback(monkeypatch):
    self_handle = object()
    calls = []

    class Kernel:
        def SetProcessAffinityMask(self, handle, value):
            calls.append((handle, value.value))
            return True

    wanted = sum(1 << i for i in POOLS["XY"])
    masks = iter([0, ALL, ALL, ALL, wanted])
    monkeypatch.setattr(cores, "_windows", lambda: (Kernel(), self_handle))
    monkeypatch.setattr(cores, "_mask", lambda *args: next(masks))
    with pytest.raises(RuntimeError, match="narrowed"):
        cores._bind(POOLS["XY"])
    assert not calls
    with pytest.raises(RuntimeError, match="readback"):
        cores._bind(POOLS["XY"])
    cores._bind(POOLS["XY"])
    assert calls == [(self_handle, wanted)] * 2
