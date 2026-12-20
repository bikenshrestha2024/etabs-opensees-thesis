"""Layout-specific native input and reaction contracts, no OpenSees domain."""

from types import SimpleNamespace

import pytest

from tools.kobe_recovery import layout_native_build as native


@pytest.mark.parametrize(
    ("layout", "steel", "dampers"),
    [
        ("M0", 0, 0),
        ("M1", 20, 0),
        ("M2", 0, 20),
        ("M3", 56, 0),
        ("M4", 36, 20),
        ("M5", 112, 0),
    ],
)
def test_native_inventory(layout, steel, dampers):
    types = native.expected_elements(layout)
    assert types["CorotTruss"] == steel
    assert types["TwoNodeLink"] == dampers
    assert types["ZeroLength"] == 100
    assert types["ShellDKGQ"] == 14800
    assert types["ShellMITC4"] == 4250
    assert sum(types.values()) == 25500 + steel + dampers


def test_no_m6_or_unverified_inputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    h = SimpleNamespace(OUT=tmp_path / "Layouts")
    for layout in ("M6", "M7", "../M0"):
        with pytest.raises(ValueError):
            native.edge_case(h, layout)
    with pytest.raises(ValueError, match="Kobe"):
        native.build(
            h,
            tmp_path,
            "XY",
            target=2.0,
            layout="M0",
            layout_demand=None,
            wall_flags=[],
        )
    assert not list(tmp_path.iterdir())


def test_nominal_plan_verifies_both_axes_and_complete_identity():
    groups = {
        "C": {"K": 362478.4, "Cd": 6283, "alpha": 0.4},
        "D": {"K": 362478.4, "Cd": 5471, "alpha": 0.4},
    }
    links, direct, installed = [], [], []
    for i in range(20):
        axis, group = ("X", "C") if i < 8 else ("Y", "D")
        frame = str(200 + i)
        bay = str(i // 2)
        links.append(
            {
                "tag": i,
                "solver_tag": i,
                "level": 13,
                "axis": axis,
                "group": group,
                "bay": bay,
                "source_frame": frame,
                "nodes": [i, 100 + i],
            }
        )
        direct.append(
            {
                "solver_tag": i,
                "storey": 13,
                "host": "CO",
                "axis": axis,
                "bay": bay,
                "source_frame": frame,
                "node_i": i,
                "node_j": 100 + i,
                **groups[group],
            }
        )
        installed.append(
            {
                "tag": i,
                "node_i": i,
                "node_j": 100 + i,
                "source_frame": frame,
                "kind": "FVD",
                "parameters": groups[group].copy(),
            }
        )
    proof = {"tags": list(range(20)), "links": direct}
    plan = {"links": links, "groups": groups, "bound": "nominal"}
    assert native.check_links("M2", plan, proof, installed)["C"]["Cd"] == 6283
    with pytest.raises(ValueError):
        native.check_links("M1", plan, proof, installed)
    with pytest.raises(ValueError):
        native.check_links("M4", plan, proof, installed[:-1])
    installed[0]["parameters"]["Cd"] = 5471
    with pytest.raises(ValueError):
        native.check_links("M4", plan, proof, installed)
    installed[0]["parameters"]["Cd"] = 6283
    links[-1]["nodes"].reverse()
    with pytest.raises(ValueError):
        native.check_links("M2", plan, proof, installed)


def test_undamped_does_not_require_group_c():
    assert native.check_links("M0", {"links": []}, {"links": [], "tags": []}, []) == {}


def test_virtual_work_preserves_signs_and_distributes_reactions():
    import numpy as np

    vectors = {
        1: [0.0, 0.0, 3.0, 0.0, 0.0, 0.0],
        2: [0.0, 0.0, -3.0, 0.0, 0.0, 0.0],
        55: [0.0, 0.0, 20.0, 0.0, 0.0, 0.0],
    }
    w = np.eye(6) * 0.25
    w[2, 3] = 0.5
    edges = {55: {"supports": [1, 2], "operators": [w, np.eye(6) - w]}}
    reaction = native.reaction_reader(SimpleNamespace(nodeReaction=vectors.get), edges)
    assert reaction(1, 3) == 8
    assert reaction(2, 3) == 12
    assert reaction(1, 4) == 10
    assert reaction(2, 4) == -10
    assert reaction(1)[2] == 8
    assert vectors[1][2] == 3


def test_parent_catalog_and_component_hashes_are_bound(tmp_path):
    files = {native.modal.MODEL_DATA: "parent", native.modal.MODEL_CONFIG: "config"}
    edge = {"layout": "M1", "source_files": files, "parent_sha256": "parent"}
    case = SimpleNamespace(
        config_path=tmp_path / "derived.json", source_edb_sha256=None
    )
    motion = {
        "pair_id": "Kobe",
        "x_path": "a",
        "y_path": "b",
        "x_sha256": "A",
        "y_sha256": "B",
    }
    pair = {
        "event": "Kobe",
        "target_soil": "C",
        "runtime_dt_s": 0.01,
        "runtime_duration_s": 40.94,
        "additional_spectral_scale": 1.0,
        "source_sha256_A": "A",
        "source_sha256_B": "B",
    }

    def catalog(identity):
        assert identity.root == tmp_path / "M1"
        assert (identity.model_sha256, identity.config_sha256) == ("parent", "config")
        return [motion]

    def read_pair(a, b, duration, orientation):
        assert (a.name, b.name, duration, orientation) == ("a", "b", 40.94, "YX")
        return pair, ([0.0] * 4095, [0.0] * 4095), 4094

    h = SimpleNamespace(
        OUT=tmp_path,
        read=lambda p: {"core_edge_option": edge},
        source_file_fingerprints=lambda p: files,
        driver=SimpleNamespace(linked_gui_pairs=catalog),
        _trial_motion=read_pair,
    )
    assert native.kobe_motion(h, case, "M1", "YX")[2] == 4094
    motion["x_sha256"] = "other"
    with pytest.raises(ValueError, match="Kobe"):
        native.kobe_motion(h, case, "M1", "YX")
    edge["layout"] = "M2"
    with pytest.raises(ValueError, match="parent"):
        native.kobe_motion(h, case, "M1", "YX")


def test_shared_controls_reject_changed_frame_or_transfer(tmp_path):
    controls = {
        "geometry": {"fck_mpa": 45.0},
        "wall_research_overrides": {"wall.x": 2},
        "frame_detailing_trial": {"column": "trial"},
    }
    demand = {
        **controls,
        "header_attachment": "SHARED_NODES",
        "geometry_and_detailing_controls_sha256": "proof",
    }
    path = tmp_path / "M3_Coupling_Research_Demand.json"
    h = SimpleNamespace(
        RD=tmp_path,
        read=lambda p: demand if p == path else controls,
        digest=lambda p: "proof",
        _rc_coupling_inputs=lambda c, p: {"hinges": 100},
    )
    assert native._coupling(h, None, path)["hinges"] == 100
    demand["top_edge_transfer"] = {}
    with pytest.raises(ValueError, match="controls"):
        native._coupling(h, None, path)
    del demand["top_edge_transfer"]
    demand["frame_detailing_trial"] = {}
    with pytest.raises(ValueError, match="controls"):
        native._coupling(h, None, path)


def test_layout_driver_contract_without_native_assembly(tmp_path, monkeypatch):
    import hashlib
    import json

    monkeypatch.chdir(tmp_path)
    gravity, modal = native.modal._folders(tmp_path, "M0")
    gravity.mkdir(parents=True)
    modal.mkdir()
    out = tmp_path / "new"
    out.mkdir()
    demand = modal / "Demand.json"
    demand.write_bytes(b'{ "layout": "M0" }\r\n')

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def write(path, data):
        path.write_text(json.dumps(data))

    def read(path):
        return json.loads(path.read_bytes())

    write(modal / "Verified.json", {"demand": digest(demand)})
    write(gravity / "Verified.json", {})
    case = SimpleNamespace(
        payload={"regular_grid_m": [1.0, 1.0, 0.8]},
        model_sha256="m0",
        source_edb_sha256=None,
    )
    h = SimpleNamespace(
        COUNTS={"M0": 0},
        atomic_json=write,
        digest=digest,
        read=read,
        PROJECT_PRIMARY_32=list(range(32)),
        ops=SimpleNamespace(),
        native_advance=write,
        driver=SimpleNamespace(EnergyBalanceRecorder=write, __file__=__file__),
        __file__=__file__,
        _attach_devices=lambda ops, plan, expected_count: [],
    )
    monkeypatch.setattr(native, "edge_case", lambda *args: case)
    monkeypatch.setattr(
        native, "kobe_motion", lambda *args: ({"event": "Kobe"}, [], 4094)
    )
    monkeypatch.setattr(
        native,
        "device_plan",
        lambda *args: (
            {"links": []},
            {"tags": [], "links": [], "workbook_sha256": "book"},
            {},
        ),
    )
    monkeypatch.setattr(native, "_coupling", lambda h, c, path: read(path))
    monkeypatch.setattr(
        native, "_assemble", lambda *args: ({"thin_floor_trial": {}}, range(4250))
    )
    repair = {"edges": {}, "shared_nodes": []}
    monkeypatch.setattr(native, "_contacts", lambda *args: (repair, [1, 2]))

    def invoke(path):
        return native.build(
            h, out, "YX", target=40.94, layout="M0", layout_demand=path, wall_flags=()
        )

    with pytest.raises(ValueError, match="layout demand"):
        invoke(tmp_path / "M6" / "Demand.json")
    result = invoke(demand)
    assert (
        len(result) == 10
        and result[0] == case
        and result[3] == 4094
        and result[4] == []
    )
    assert result[6]["rayleigh_calibration"] == {"active_fvd_tags": []}
    assert result[7]["orientation"] == "YX" and result[7]["wall_405_panel_tags"] == [
        1,
        2,
    ]
    assert result[7]["input_sha256"] == digest(demand)
    assert result[8] is repair and callable(result[9])
    assert (
        out / "M0_Coupling_Research_Demand.json"
    ).read_bytes() == demand.read_bytes()
    assert read(out / "FVD_Sizing.json")["basis"] == "NO_DEVICES"
    assert read(out / "Native_Device_Assignment.json")["active"] == 0
    with pytest.raises(FileExistsError):
        invoke(demand)
