"""Use the actual CSV writer with a synthetic six-DOF material response."""

import json

import pytest

from tools.kobe_recovery import m6_header_records as h
from tools.kobe_recovery.m6_opening_history import OpeningHistory


def save(path, record):
    path.write_text(json.dumps(record), encoding="utf-8")


class Fake:
    state = 0

    def eleType(self, tag):
        return "zeroLength" if tag < 9500000 and (tag - 9000000) % 3 == 0 else "beam"

    def eleNodes(self, tag):
        n = (tag - 9000000) // 3
        return n, n + 1000

    def nodeCoord(self, node):
        return (node % 1000, 0, 0)

    def nodeDisp(self, node, axis):
        return 0.001 if node > 1000 else 0

    def eleForce(self, tag):
        return [0, 0, -10, 0, 0, 0, 0, 0, 10, 0, 0, 0]

    def eleResponse(self, tag, *args):
        return [(10, 0.001, 10000), (15, 0.002, 0), (12, 0.0015, -1000)][self.state]


@pytest.fixture
def case(tmp_path):
    folder = tmp_path / "XY"
    (folder / "model").mkdir(parents=True)
    mapping = {}
    demand = {
        "lintels": [],
        "model_data_sha256": "model",
        "header_attachment": "SHARED_NODES",
    }
    for index in range(1, 101):
        obj = {28: "829", 98: "474"}.get(index, str(index))
        tag = 9000000 + 3 * index
        mapping["AREA:" + obj] = [
            tag - 2,
            tag - 1,
            tag,
            *range(9500000 + 6 * index, 9500006 + 6 * index),
        ]
        demand["lintels"].append({"object": obj, "story": "Story19", "bay": "W42"})
    save(folder / h.MAPPING, mapping)
    source = folder / "M6_Coupling_Research_Demand.json"
    save(source, demand)
    save(
        folder / "Failure_Window_Gauges.json",
        {"hinge_nodes": [98, 1098], "spandrel_474_hinge": 9000294},
    )
    scope = {
        "input_sha256": h.digest(source),
        "model_sha256": "model",
        "layout": "M6",
        "orientation": "XY",
        "motion": {"event": "Kobe"},
        "header_attachment": "SHARED_NODES",
        "shear_hinges": 100,
    }
    trial = {
        "opening_history_file": h.HISTORY_FILE,
        "opening_recorder_sha256": h.digest(h.RECORDER),
        "max_iterations": 24,
        "tolerance": 1e-7,
    }
    save(
        folder / "Native_Assembly_And_Gravity.json",
        {"scope": scope, "step_trial": trial, "gravity": {"gravity_frozen": True}},
    )
    save(
        folder / "Progress.json",
        {
            "scope": scope,
            "step_trial": trial,
            "layout": "M6",
            "orientation": "XY",
            "accepted_s": 0.01,
            "accepted_states": 3,
            "failed_attempts": 1,
        },
    )
    (folder / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,iterations,failed_attempts,tolerance\n0.005,0.005,12,1,1e-7\n0.01,0.005,6,1,1e-7\n"
    )
    fake = Fake()
    recorder = OpeningHistory(fake, folder, mapping, with_tangent=True)
    for state in (1, 2):
        fake.state = state
        recorder.record(0.005 * state)
    return folder


TIMES = [0, 0.005, 0.01]


def test_fitted_declaration_uses_gravity_digest_and_actual_clock(case):
    progress, assembly = [
        case / name for name in ("Progress.json", "Native_Assembly_And_Gravity.json")
    ]
    trial = h._read(progress)["step_trial"]
    source = case / "Trial.json"
    save(source, trial)
    for path in (progress, assembly):
        doc = h._read(path)
        del doc["step_trial"]
        doc["scope"]["fitted_trial_sha256"] = h.digest(source)
        save(path, doc)
    assert len(h.read_headers(case, TIMES)) == 100
    save(source, {**trial, "tolerance": 1e-6})
    with pytest.raises(ValueError, match="fitted trial"):
        h.read_headers(case, TIMES)


def test_native_columns_and_gravity_slip(case):
    all_rows = h.read_headers(case, TIMES)
    assert len(all_rows) == len({d["tag"] for d in all_rows}) == 100
    d = all_rows[27]
    assert d["label"] == "829 · Story19 · W42" and d["level"] == 19
    assert (d["tag"], d["node_i"], d["node_j"]) == (9000084, 28, 1028)
    assert d["shear_kN"] == [10, 15, 12]
    assert d["slip_mm"] == [1, 2, 1.5]
    assert d["tangent_kN_per_m"] == [10000, 0, -1000]
    assert d["slip_reversal"] == [0, 0, 1]
    assert d["work_kJ"] == pytest.approx([0, 0.0125, 0.00575])
    assert h.read_headers(case, TIMES[:2])[27]["shear_kN"] == [10, 15]
    json.dumps(all_rows, allow_nan=False)


def test_absent_and_inconsistent_declarations(case):
    for name in ("Progress.json", "Native_Assembly_And_Gravity.json"):
        path = case / name
        r = json.loads(path.read_bytes())
        del r["step_trial"]
        save(path, r)
        if name == "Progress.json":
            with pytest.raises(ValueError):
                h.read_headers(case, TIMES)
    assert h.read_headers(case, TIMES) == []


@pytest.mark.parametrize(
    "times", [[0, 0.01], [0.005, 0.01], [0, 0.005, 0.015], [0, 0.003], []]
)
def test_subdivision_clock(case, times):
    with pytest.raises(ValueError):
        h.read_headers(case, times)


@pytest.mark.parametrize(
    "index,value",
    [
        (0, "0.1"),
        (1, "474"),
        (2, "Story1"),
        (4, "1"),
        (5, "8"),
        (6, "14"),
        (7, "0"),
        (8, "nan"),
        (9, "0"),
        (10, "0"),
        (11, "inf"),
    ],
)
def test_inconsistent_row(case, index, value):
    path = case / h.HISTORY_FILE
    lines = path.read_text().splitlines()
    row = lines[-1].split(",")
    row[index] = value
    lines[-1] = ",".join(row)
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError):
        h.read_headers(case, TIMES)


def test_partial_or_extra_rows(case):
    path = case / h.HISTORY_FILE
    text = path.read_text()
    path.write_text(text.rstrip())
    assert h.read_headers(case, [0])[0]["work_kJ"] == [0]
    with pytest.raises(h.IncompleteTail):
        h.read_headers(case, TIMES)
    path.write_text(text + text.splitlines()[-1] + "\n")
    with pytest.raises(ValueError, match="Extra"):
        h.read_headers(case, TIMES)
