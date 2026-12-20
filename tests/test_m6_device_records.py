"""Synthetic signed Maxwell histories with two accepted halves and a live tail."""

import json
import math

import pytest

from tools.kobe_recovery import m6_device_records as m


def save(path, data):
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


@pytest.fixture
def case(tmp_path, monkeypatch):
    root = tmp_path / "M6_Edge_Kobe"
    folder = root / "Load_Path/Step_Trials/Direct/XY"
    (folder / "model").mkdir(parents=True)
    sizing = root / "Load_Path/SharedSizing"
    sizing.mkdir()
    nodes, frames, links, mapping = {}, [], [], {}
    for level in (13, 25):
        for axis, locations in (
            ("X", [(x, y) for x in (0, 18) for y in (6, 12)]),
            ("Y", [(x, y) for x in (6, 12, 18) for y in (0, 12)]),
        ):
            for x, y in locations:
                for pair in "AB":
                    tag = len(links) + 1
                    frame = str(tag + 100)
                    i, j = 2 * tag, 2 * tag + 1
                    pts = [[x, y], [x + 6 * (axis == "X"), y + 6 * (axis == "Y")]]
                    if pair == "B":
                        pts.reverse()
                    a, b = (*pts[0], (level - 1) * 3.8), (*pts[1], level * 3.8)
                    nodes[i], nodes[j] = a, b
                    mapping["FRAME:" + frame] = [tag]
                    frames.append(
                        {"object": frame, "nodes": [i, j], "category": "BRACE"}
                    )
                    links.append(
                        {
                            "tag": tag,
                            "solver_tag": tag,
                            "source_frame": frame,
                            "group": ("CD" if level == 13 else "EF")["XY".index(axis)],
                            "axis": axis,
                            "level": level,
                            "pair": pair,
                            "nodes": [i, j],
                            "bay": m._bay(a, b, "XY".index(axis)),
                            "plan_chord": pts,
                            "chord_mm": 1000 * math.dist(a, b),
                        }
                    )
    save(folder / m.MODEL, {"nodes": nodes, "frames": frames, "shells": []})
    save(folder / m.MAPPING, mapping)
    hash0 = m.digest(folder / m.MODEL)
    cards = {
        g: {
            "K": 362478.46104403114,
            "Cd": 5471,
            "alpha": 0.4,
            "force_limit_kN": 3000,
            "travel_limit_mm": 125,
        }
        for g in "CDEF"
    }
    save(sizing / "Plan.json", {"links": links})

    def screen(path, plan, digest):
        assert path == sizing
        return {"model": hash0, "source": "fixture", "groups": cards}

    monkeypatch.setattr(m, "selected", screen)
    save(
        folder / "Native_Device_Assignment.json",
        {
            "layout": "M6",
            "links": links,
            "model_sha256": hash0,
            "workbook_sha256": "fixture",
            "selected": cards,
            "active": 40,
        },
    )
    scope = {
        "layout": "M6",
        "orientation": "XY",
        "model_sha256": hash0,
        "motion": {"event": "Kobe", "runtime_dt_s": 0.01},
        "header_attachment": "SHARED_NODES",
        "active_fvd_tags": list(range(1, 41)),
    }
    settings = {"tolerance": 1e-7, "max_iterations": 24, "full_step_max_iterations": 10}
    save(
        folder / "Native_Assembly_And_Gravity.json",
        {
            "scope": scope,
            "step_trial": settings,
            "gravity": {"gravity_frozen": True},
            "damping": {"active_fvd_tags": scope["active_fvd_tags"]},
        },
    )
    save(
        folder / "Progress.json",
        {
            "scope": scope,
            "step_trial": settings,
            "layout": "M6",
            "orientation": "XY",
            "accepted_s": 0.01,
            "target_s": 40.94,
            "accepted_states": 3,
            "failed_attempts": 1,
        },
    )
    (folder / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,iterations,failed_attempts,tolerance\n0.005,0.005,15,1,1e-7\n0.01,0.005,7,1,1e-7\n0.02,"
    )
    energy = [",".join(("time_s", *m.ENERGY))]
    history = [
        "time_s,element_tag,source_frame,device_kind,relative_displacement_m,relative_velocity_m_s,signed_force_kN,force_response_type,sign_convention,qualification"
    ]
    for t, u, v, f, w in [
        (0, 0, 0, 0, 0),
        (0.005, 0.001, 0.2, 60, 0.03),
        (0.01, -0.0005, -0.25, -30, 0.0075),
    ]:
        energy.append(f"{t},{2 * w},0,{w},0,0,{w},{2 * w},0,0")
        for tag in reversed(range(1, 41)):
            data = f"{u},{v},{f}" if tag == 1 else "0,0,0"
            history.append(
                f"{t},{tag},{tag + 100},FVD,{data},basicForce,UNVERIFIED,DEMAND_ONLY"
            )
    for name, lines in (
        ("Native_Device_History", history),
        ("Accepted_Energy", energy),
    ):
        (folder / (name + ".csv")).write_text("\n".join(lines) + "\n0.02,")
    return folder


def test_every_accepted_sample_signed_force_and_work(case):
    result = m.read_devices(case, 0.01)
    assert result["time_s"] == [0, 0.005, 0.01] and result["orientation"] == "XY"
    assert len(result["devices"]) == 40
    d = result["devices"][0]
    assert d["nodes"] == [2, 3] and d["bay"] == "3-BC" and d["tag"] == 1
    assert all(len(s[k]) == 3 for s in result["devices"] for k in m.SERIES)
    assert d["force_kN"] == [0, 60, -30] and d["link_mm"] == [0, 1, -0.5]
    assert d["velocity_m_s"] == [0, 0.2, -0.25]
    assert d["piston_mm"][-1] == pytest.approx(-0.5 + 30000 / d["K"])
    assert d["piston_velocity_m_s"][-1] == pytest.approx(-((30 / 5471) ** 2.5))
    assert d["work_kJ"] == pytest.approx([0, 0.03, 0.0075])
    assert d["stored_kJ"][-1] == pytest.approx(450 / d["K"])
    assert d["dissipated_kJ"][-1] == pytest.approx(0.0075 - 450 / d["K"])
    assert result["max_work_difference_kJ"] < 1e-14
    assert set(result["energy"]) == set(m.ENERGY + m.DERIVED)
    assert result["energy"]["stored_kJ"] == d["stored_kJ"]
    assert result["sign_convention"] == "UNVERIFIED"
    json.dumps(result, allow_nan=False)
    assert m.read_devices(case, 0.005)["time_s"] == [0, 0.005]
    assert m.read_devices(case, 0)["time_s"] == [0]


@pytest.mark.parametrize("end", [-1, 0.0025, 0.02, math.nan, math.inf])
def test_unaccepted_endpoints(case, end):
    with pytest.raises(ValueError):
        m.read_devices(case, end)


@pytest.mark.parametrize(
    "name,old,new",
    [
        ("Native_Device_History.csv", "0.01,40,140", "0.01,39,139"),
        ("Native_Device_History.csv", "0.01,40,140", "0.01,40,141"),
        ("Native_Device_History.csv", "0.01,40,140", "0.0125,40,140"),
        ("Native_Device_History.csv", "-0.25,-30", "nan,-30"),
        ("Native_Device_History.csv", "-0.25,-30", "-0.25,30"),
        ("Native_Device_History.csv", "basicForce", "localForce"),
        ("Accepted_Energy.csv", "0.01,0.015", "0.01,0.016"),
        ("Committed_Iterations.csv", "0.005,15", "0.005,25"),
        ("Native_Device_Assignment.json", '"Cd":5471', '"Cd":5472'),
        ("Native_Device_Assignment.json", '"bay":"3-BC"', '"bay":"3-AB"'),
        ("Progress.json", '"accepted_states":3', '"accepted_states":4'),
        (m.MAPPING, '"FRAME:101":[1]', '"FRAME:101":[2]'),
        (m.MODEL, '"BRACE"', '"BEAM"'),
    ],
)
def test_mismatch_stops_read(case, name, old, new):
    path = case / name
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1))
    with pytest.raises(ValueError):
        m.read_devices(case, 0.01)


@pytest.mark.parametrize(
    "name", ["Native_Device_History", "Committed_Iterations", "Accepted_Energy"]
)
def test_partial_sample_never_published(case, name):
    path = case / (name + ".csv")
    path.write_text(path.read_text().rsplit("\n", 1)[0])
    assert m.read_devices(case, 0.005)["end_s"] == 0.005
    with pytest.raises(ValueError, match="complete rows"):
        m.read_devices(case, 0.01)
