"""In-memory-sized M6 recorder fixtures. No OpenSees or private files."""

import csv
import hashlib
import json

import pytest

from tools.kobe_recovery import m6_building_records as b


def _csv(root, name, labels, rows):
    with (root / f"{name}.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("time_s", *labels))
        writer.writerows(rows)


@pytest.fixture
def case(tmp_path):
    tags = list(range(101, 133))
    masters = [
        {"storey_number": i, "master_tag": 500 + i, "master_xyz": [12, 9, 3.8 * i]}
        for i in range(1, 26)
    ]
    model = {
        "nodes": {t: [14 + i, 12, 0] for i, t in enumerate(tags)},
        "supports": {t: [1] * 6 for t in tags},
        "diaphragms": masters,
    }
    model_path = tmp_path / b.MODEL
    model_path.parent.mkdir()
    model_path.write_text(json.dumps(model))
    digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
    motion = {
        "event": "Kobe",
        "runtime_dt_s": 0.01,
        "acceleration_source_units": "g",
        "opensees_path_unit_factor": 9.81,
        "additional_spectral_scale": 1,
    }
    scope = {
        "layout": "M6",
        "orientation": "XY",
        "model_sha256": digest,
        "physical_supports": tags,
        "motion": motion,
    }
    progress = {
        "layout": "M6",
        "orientation": "XY",
        "scope": scope,
        "accepted_s": 0.01,
        "accepted_states": 3,
    }
    (tmp_path / "Progress.json").write_text(json.dumps(progress))
    assembly = {
        "scope": scope,
        "gravity": {"gravity_frozen": True, "support_vertical_reaction_kN": 10},
    }
    (tmp_path / "Native_Assembly_And_Gravity.json").write_text(json.dumps(assembly))
    (tmp_path / "Base_Transfer.json").write_text(
        json.dumps({"anchors": tags, "model": digest})
    )
    _csv(
        tmp_path,
        "Committed_Iterations",
        b.COMMITTED,
        [(t, 0.005, 4, 1, 1, 0, 1e-7) for t in (0.005, 0.01)],
    )
    ground, building, levels, supports = [], [], [], []
    for s, t in enumerate((0.0, 0.005, 0.01)):
        ground.append([t, 2 * s, -3 * s])
        building.append(
            [t, -0.095 * s, 0.19 * s, 0.001 * s, 0.002 * s, 2 * s, -4 * s, 10]
        )
        for i, m in enumerate(masters, 1):
            levels.append(
                [
                    t,
                    i,
                    m["master_tag"],
                    *m["master_xyz"],
                    -0.0038 * i * s,
                    0.0076 * i * s,
                    0.00003 * i * s,
                    7 * s,
                    -8 * s,
                    -0.5 * s,
                    1.5 * s,
                    1.5 * s,
                    -1.5 * s,
                    -0.001 * s,
                    0.002 * s,
                    0.00003 * s,
                ]
            )
        for tag in reversed(tags):
            actions = [2 * s, -4 * s, 10, 7, 11, 13 * s] if tag == 101 else [0] * 6
            supports.append([t, tag, *actions])
    _csv(tmp_path, "Building_History", b.BUILDING[:-3], building)
    _csv(tmp_path, "Ground_Acceleration", b.GROUND, ground)
    _csv(tmp_path, "Storey_Centre_History", (*b.POSITION, *b.FLOOR), levels)
    _csv(tmp_path, "Physical_32_Reactions", ("support_tag", *b.REACTIONS), supports)
    return tmp_path


def test_signed_floor_histories_and_raw_reactions(case):
    result = b.read_building(case, 0.01)
    assert result["plan_half_widths_m"] is None
    assert result["time_s"] == [0.0, 0.005, 0.01]
    assert len(result["levels"]) == 25 and len(result["supports"]) == 32
    assert result["master_tags"][-1] == 525 and result["z_m"][-1] == 95
    assert result["ground"]["ag_Y_m_s2"] == [0, -3, -6]
    floor = result["levels"][25]
    assert set(floor) == set(b.FLOOR)
    assert floor["absolute_accel_X_m_s2"] == [0, 1.5, 3]
    assert floor["drift_X"] == [0, -0.001, -0.002]
    assert floor["interstorey_RZ_rad"] == [0, 0.00003, 0.00006]
    assert result["support_xyz_m"][101] == [14, 12, 0]
    assert result["supports"][101]["Fx_kN"] == [0, 2, 4]
    total = result["building"]
    assert total["roof_X_m"] == pytest.approx(floor["UX_m"])
    assert total["max_drift_X"] == [0, 0.001, 0.002]
    # Offset (2,3,0) from the plan centre. Gravity and local support couples are retained.
    assert total["base_Mx_kNm"] == [37] * 3
    assert total["base_My_kNm"] == [-9] * 3
    assert total["base_Mz_kNm"] == [0, -1, -2]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    ("name", "row", "field", "value", "error"),
    [
        ("Storey_Centre_History", 26, "absolute_accel_Y_m_s2", 1.5, "acceleration"),
        ("Storey_Centre_History", 29, "drift_X", 0.001, "Drift"),
        ("Storey_Centre_History", 30, "interstorey_RZ_rad", 0, "twist"),
        ("Storey_Centre_History", 50, "master_tag", 501, "identity"),
        ("Building_History", 1, "base_Fz_kN", -10, "initial gravity"),
        ("Building_History", 2, "roof_X_m", 0.095, "roof"),
        ("Building_History", 2, "max_drift_Y", 0, "peak drift"),
        ("Building_History", 2, "base_Fz_kN", -10, "base force"),
        ("Ground_Acceleration", 2, "time_s", 0.004, "Clock"),
        ("Committed_Iterations", 1, "dt_s", 0.01, "committed"),
        ("Physical_32_Reactions", 34, "support_tag", 132, "identity"),
        ("Physical_32_Reactions", 33, "Mx_kNm", "nan", "nonfinite"),
    ],
)
def test_mismatch(case, name, row, field, value, error):
    path = case / f"{name}.csv"
    data = list(csv.reader(path.read_text().splitlines()))
    data[row][data[0].index(field)] = value
    with path.open("w", newline="") as f:
        csv.writer(f).writerows(data)
    with pytest.raises(ValueError, match=error):
        b.read_building(case, 0.01)


def test_active_prefix_and_torn_tail(case):
    path = case / "Physical_32_Reactions.csv"
    path.write_bytes(path.read_bytes()[:-4])
    assert b.read_building(case, 0.005)["time_s"] == [0, 0.005]
    with pytest.raises(ValueError, match="Incomplete"):
        b.read_building(case, 0.01)


@pytest.mark.parametrize("end", [0.0005, 0.02, -0.001, float("nan")])
def test_invalid_endpoint(case, end):
    with pytest.raises(ValueError, match="end"):
        b.read_building(case, end)


def test_geometry_is_bound_to_model_digest(case):
    with (case / b.MODEL).open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(ValueError, match="model hash"):
        b.read_building(case, 0.0)


@pytest.mark.parametrize("bad", [None, "extent", "height", "missing"])
def test_plan_lever_arms_require_all_levels(case, bad):
    path = case / b.MODEL
    model = json.loads(path.read_bytes())
    for i, m in enumerate(model["diaphragms"]):
        first = 1000 + i * 4
        m["slave_node_tags"] = list(range(first, first + 4))
        for j, (x, y) in enumerate([(-6, 9), (30, 9), (12, 0), (12, 18)]):
            model["nodes"][str(first + j)] = [x, y, m["master_xyz"][2]]
    if bad == "height":
        model["nodes"]["1040"][2] = 0
    if bad == "extent":
        model["nodes"]["1040"][0] = -5
    if bad == "missing":
        del model["nodes"]["1040"]
    path.write_text(json.dumps(model))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    for name in ("Progress", "Native_Assembly_And_Gravity", "Base_Transfer"):
        receipt = case / f"{name}.json"
        obj = json.loads(receipt.read_bytes())
        if "scope" in obj:
            obj["scope"]["model_sha256"] = sha
        else:
            obj["model"] = sha
        receipt.write_text(json.dumps(obj))
    assert b.read_building(case, 0.01)["plan_half_widths_m"] == (
        None if bad else [18, 9]
    )
