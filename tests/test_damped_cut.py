"""Damping transfer, nodal balance and chord projection. [REF damped_cut.py.md]"""

import hashlib
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import damped_cut as dc
from tools.kobe_recovery import diagonal_screen as ds

MEMBERS = (
    "ElasticTimoshenkoBeam3d",
    "ForceBeamColumn3d",
    "ShellDKGQ",
    "ShellMITC4",
    "TwoNodeLink",
    "ZeroLength",
    "CorotTruss",
    "ElasticBeam3d",
)


@pytest.fixture
def receipt(tmp_path):
    path = tmp_path / "XY" / "Native_Assembly_And_Gravity.json"
    path.parent.mkdir()
    periods = [3.0, 0.5]
    w1, w2 = (math.tau / t for t in periods)
    beta = 2 * 0.025 / (w1 + w2)
    doc = {
        "scope": {
            "layout": "M6",
            "orientation": "XY",
            "model_sha256": "model",
            "wall_control": "FITTED_WALL_RESEARCH",
            "fitted_trial_sha256": "verified",
        },
        "damping": {
            "method": "INITIAL_STIFFNESS_STRUCTURAL_REGIONS",
            "excluded_element_types": dict.fromkeys(MEMBERS[4:], 1),
            "element_types": dict.fromkeys(MEMBERS, 1),
            "target_damping_ratio": 0.025,
            "anchor_periods_s": periods,
            "alpha_mass_per_s": w1 * w2 * beta,
            "beta_initial_stiffness_s": beta,
            "fundamental_period_s": 2.0,
            "gravity_loaded_eigenvalues_rad2_s2": [math.pi**2, 16, 25],
        },
    }
    path.write_text(json.dumps(doc))
    return path, doc


def test_damping_transfer_reproduces_both_anchors_and_records_digest(receipt):
    path, _ = receipt
    actual = dc.controls(path, "model")
    assert actual["periods"] == [3.0, 0.5]
    assert actual["receipt"] == hashlib.sha256(path.read_bytes()).hexdigest()
    for t in actual["periods"]:
        w = math.tau / t
        assert actual["alpha"] + w**2 * actual["beta"] == pytest.approx(0.05 * w)


@pytest.mark.parametrize(
    "field,value",
    [
        ("layout", "M4"),
        ("wall_control", None),
        ("fitted_trial_sha256", ""),
        ("anchor_periods_s", [3, 0.5, 3]),
        ("gravity_loaded_eigenvalues_rad2_s2", [8]),
        ("orientation", "YX"),
        ("model_sha256", "other"),
        ("method", "CURRENT_STIFFNESS"),
        ("target_damping_ratio", 0.05),
        ("anchor_periods_s", [3, 3]),
        ("anchor_periods_s", [3, 0.6]),
        ("alpha_mass_per_s", 0.081),
        ("beta_initial_stiffness_s", 0),
        ("excluded_element_types", MEMBERS[5:]),
        ("element_types", MEMBERS[1:]),
    ],
)
def test_rejects_changed_receipt(receipt, field, value):
    path, doc = receipt
    section = "scope" if field in doc["scope"] else "damping"
    doc[section][field] = value
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="Damping"):
        dc.controls(path, "model")


@pytest.mark.parametrize("mass", [0.0, 1.0])
def test_regions_only_add_mass_at_uncovered_massive_nodes(mass):
    # Nodes 1 and 2 are incident on structural members. All others touch
    # excluded elements only. Node 4 is always massless.
    cut = SimpleNamespace(
        xyz=dict.fromkeys(range(1, 6)),
        members={
            **dict.fromkeys(range(1, 5), (1, 2)),
            5: [1, 3],
            6: [4, 3],
            7: [2, 5],
            8: [5, 4],
        },
    )
    kinds = dict(enumerate(MEMBERS, 1))
    calls = []
    op = SimpleNamespace(
        eleType=kinds.__getitem__,
        nodeMass=lambda n: (0, 0, {1: 1, 2: 1, 3: mass, 4: 0, 5: mass}[n], 0, 0, 0),
        region=lambda *args: calls.append(args),
    )
    info = {"alpha": 0.08, "beta": 0.003}
    dc.assign(op, cut, info)
    assert info["structural"] == sorted(MEMBERS[:4])
    assert info["counts"] == dict.fromkeys(MEMBERS, 1)
    assert info["mass_only"] == ([3, 5] if mass else [])
    assert calls.pop() == (9401, "-ele", 1, 2, 3, 4, "-rayleigh", 0.08, 0, 0.003, 0)
    assert calls == (
        [(9402, "-nodeOnly", 3, 5, "-rayleigh", 0.08, 0, 0, 0)] if mass else []
    )
    kinds[2] = "UnexpectedMember"
    calls.clear()
    with pytest.raises(ValueError):
        dc.assign(op, cut, info)
    assert not calls


def sample(*, extension_mm=4.0, rotation=0.5):
    xyz = {1304: (0, 0, 0), 1308: (3, 0, 4)}
    cut = SimpleNamespace(
        xyz=xyz, members={1: [16823, 25038], 2: [17030, 25039], 105009: [1304, 1308]}
    )
    gravity = dict.fromkeys(
        [*dc.i.joint.JOINTS, 16822, 25038, 17029, 25039], (0, 0, -10, 0, 0, 0)
    )
    fz = {1304: 2, 1308: -5, 16822: 3, 25038: -0.5, 17029: -1, 25039: -1}
    force = {
        n: ({1304: 1, 1308: 4}.get(n, 0), 0, fz.get(n, 0), 0, 0, 3 if n == 1304 else 0)
        for n in gravity
    }
    rate = dict.fromkeys(gravity, (0,) * 6)
    rate[1304] = (0.05, 0, 0.01, 0, 0, rotation)
    rate[1308] = (0.02, 0, 0.05, 0, 0, 0)
    reads = []
    op = SimpleNamespace(
        reactions=reads.append,
        nodeReaction=force.__getitem__,
        nodeVel=rate.__getitem__,
        nodeDisp={1304: (0.001, 0, 0.003), 1308: (0.005, 0, 0.005)}.__getitem__,
    )

    def original(args, _, loads, masses):
        assert reads == ["-rayleigh"]
        assert loads[1304] == (-1, 0, -12, 0, 0, -3)
        assert loads[1308] == (-4, 0, -5, 0, 0, 0)
        assert gravity[1304] == (0, 0, -10, 0, 0, 0)
        args[0].reactions("-dynamic")
        return {
            **{f"n{n}_error_kN": -fz.get(n, 0) for n in dc.i.joint.JOINTS},
            "balance_x_kN": 5,
            "balance_z_kN": -2.5,
            "link105009_mm": extension_mm,
        }

    return dc.observe(original, (op, None, None, [1, 2]), cut, gravity, {})


def test_signed_damping_at_duplicate_nodes_work_and_axial_velocity():
    row = sample()
    assert row["balance_x_kN"] == row["balance_z_kN"] == 0
    assert all(row[f"n{n}_error_kN"] == 0 for n in dc.i.joint.JOINTS)
    assert (row["n16822_damping_kN"], row["n17029_damping_kN"]) == (2.5, -2)
    # Translational power at each end plus a 3 kN m moment at 0.5 rad/s.
    assert row["damping_kW"] == pytest.approx(0.07 - 0.17 + 1.5)
    assert row["link105009_mps"] == pytest.approx((-0.03 * 3 + 0.04 * 4) / 5)


def test_rejects_wrong_basic_extension_negative_power_and_zero_chord():
    with pytest.raises(ValueError, match="projection mismatch"):
        sample(extension_mm=-4)
    with pytest.raises(ValueError, match="negative damping power"):
        sample(rotation=0)
    with pytest.raises(ValueError, match="Invalid link"):
        dc.project((0, 0, 0), (1, 2, 3))


def test_install_only_the_selected_chord_and_keep_steel(monkeypatch):
    props = {"K": ds.s.K, "Cd": 5471, "alpha": 0.4}
    selected = [
        {
            "tag": t,
            "nodes": [1204, 1308],
            "bay": "3-BC",
            "storey": 13,
            "parameters": props,
        }
        for t in (105009, 905009)
    ]
    selected.append(dict(selected[0], tag=105011, bay="3-FG"))
    doc = {
        "selected": "TwinIn",
        "links": selected,
        "model_sha256": "verified",
        "units_per_bay": 2,
    }
    monkeypatch.setattr(
        ds, "inputs", lambda _: (None, [], {}, {"model_sha256": "verified"})
    )
    monkeypatch.setattr(ds, "schedule", lambda *args: ([], selected))
    steel = {"nodes": [99, 100]}
    frames = {
        105009: {"nodes": [1204, 1308]},
        105010: {"nodes": [1208, 1304]},
        105007: steel,
    }
    data = {"frames": frames, "links": {105009: {}, 105010: {}}}
    with pytest.raises(ValueError, match="Incorrect selection"):
        dc.install(data, dict(doc, links=selected[:-1]))
    with pytest.raises(ValueError, match="Crossed or missing"):
        dc.install(data, dict(doc, units_per_bay=1))
    dc.install(data, doc)
    assert data["frames"] == {
        105007: steel,
        105009: {"nodes": [1204, 1308]},
        905009: {"nodes": [1204, 1308]},
    }
    assert set(data["links"]) == {105009, 905009}
    assert all(r["group"] == "C" for r in data["links"].values())
    assert data["device"] == props


@pytest.mark.skipif(not os.getenv("M6_NODAL_ROOT"), reason="Private M6 damping records")
@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_private_runs_match_fitted_tower_eigenvalues_and_receipts(axis):
    study = Path(os.environ["M6_NODAL_ROOT"])
    one = study.parent.parent
    model = (
        one
        / "M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY/model/OpenSees_Complete_Model_Data_V118.json"
    )
    root = study / "KobeReversal"
    report = json.loads((root / "TowerRegions" / f"{axis}_4/Report.json").read_bytes())
    build = report["research_runtime"]["pyd_sha256"]
    source = (
        one
        / "Fitted_Kobe/Verification"
        / build
        / "Adaptive_3/Cube"
        / axis
        / "Native_Assembly_And_Gravity.json"
    )
    reference = dc.controls(source, dc.digest(model))
    damping = json.loads(source.read_bytes())["damping"]
    t1 = math.tau / math.sqrt(min(damping["gravity_loaded_eigenvalues_rad2_s2"]))
    assert reference["periods"] == pytest.approx([1.5 * t1, 0.25 * t1])
    for group in ("TowerRegions", "TowerSeries", "TowerSelected"):
        for q in (4, 8) if group == "TowerSeries" else (2, 4, 8, 16):
            record = json.loads(
                (root / group / f"{axis}_{q}/Damping.json").read_bytes()
            )
            assert {k: record[k] for k in reference} == reference
            assert record["mass_only"] == [16822, 17029]
            assert record["structural"] == sorted(MEMBERS[:4])
            assert record["counts"]["TwoNodeLink"] == 2
            if group == "TowerSelected":
                assert record["active_fvd_tags"] == [105009, 905009]
                assert record["selection"] == dc.digest(
                    one / "Layouts_Study/Diagonal/Selected/M6.json"
                )


def inverted_fixture():
    nodes = {
        "1204": [0, 6, 45.6],
        "1208": [6, 6, 45.6],
        "1304": [0, 6, 49.4],
        "1308": [6, 6, 49.4],
        "4860": [3, 6, 49.4],
        "4905": [3, 6, 45.6],
    }
    model = {
        "nodes": nodes,
        "frames": [
            {"category": "BEAM", "nodes": pair}
            for pair in ([1204, 4905], [4905, 1208], [1304, 4860], [4860, 1308])
        ],
    }
    frames = {
        105009: {"nodes": [1204, 1308], "object": "858", "category": "BRACE"},
        105010: {"nodes": [1208, 1304], "object": "929", "category": "BRACE"},
    }
    old = {
        tag: {"axis": "X", "nodes": f["nodes"], "source_frame": f["object"]}
        for tag, f in frames.items()
    }
    data = {"m": model, "links": old, "frames": {105007: {}, 105008: {}, **frames}}
    data["device"] = {"K": ds.s.K}
    doc = {
        "links": [
            {
                "tag": tag,
                "source_frame": f["object"],
                "axis": "X",
                "bay": "3-BC",
                "node_i": f["nodes"][0],
                "node_j": 4860,
                "storey": 13,
                "nodes": [f["nodes"][0], 4860],
                "length_m": math.hypot(3, 3.8),
                "parameters": {"K": ds.s.K, "Cd": 6200, "alpha": 0.4},
            }
            for tag, f in frames.items()
        ],
        "selected": "Inverted",
        "nominal": 6200,
    }
    return data, doc


def test_inverted_replaces_both_legs_at_real_beam_keeps_steel():
    data, doc = inverted_fixture()
    old = data["frames"].copy()
    dc.install_inverted(data, doc)
    assert [data["frames"][t]["nodes"] for t in (105009, 105010)] == [
        [1204, 4860],
        [1208, 4860],
    ]
    assert set(data["frames"]) == set(old)
    assert all(old[t] is data["frames"][t] for t in (105007, 105008))
    assert data["device"]["Cd"] == 6200
    assert old[105009]["nodes"] == [1204, 1308]


def test_inverted_shared_coefficient_must_match_both_legs():
    from tools.kobe_recovery.inverted_design import COMMON

    data, doc = inverted_fixture()
    doc["nominal"] = COMMON
    doc["links"][0]["parameters"]["Cd"] = COMMON
    with pytest.raises(ValueError, match="Maxwell card"):
        dc.install_inverted(data, doc, nominal=COMMON)
    doc["links"][1]["parameters"]["Cd"] = COMMON
    dc.install_inverted(data, doc, nominal=COMMON)
    assert data["device"]["Cd"] == COMMON


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tag", 105010),
        ("nodes", [1204, 1308]),
        ("node_j", 1308),
        ("source_frame", "929"),
        ("axis", "Y"),
        ("bay", "3-FG"),
        ("length_m", 7.1),
        ("parameters", {"K": ds.s.K, "Cd": 5471, "alpha": 0.4}),
    ],
)
def test_inverted_rejects_changed_legs_and_cards(field, value):
    data, doc = inverted_fixture()
    doc["links"][0][field] = value
    with pytest.raises(ValueError):
        dc.install_inverted(data, doc)


def test_inverted_apex_and_support_terms_are_simultaneous():
    x = 3.8 / math.hypot(3, 3.8)
    row = {"link105009_kN": 40, "link105010_kN": -20}
    nodes = (1204, 1208, 4860)
    inertia = {1204: 0, 1208: 0, 4860: 6}
    damping = {n: (0, 0, -3) for n in nodes}
    for n, f in zip(nodes, (-40 * x, 20 * x, 20 * x), strict=True):
        row[f"n{n}_error_kN"] = 3 - inertia[n]
        row[f"n{n}_link_kN"] = f
    dc.inverted_balance(row, damping, inertia)
    assert all(row[f"n{n}_error_kN"] == 0 for n in nodes)
    assert row["apex_Fz_kN"] == pytest.approx(-20 * x)
    row["n1204_link_kN"] += 1
    with pytest.raises(ValueError, match="leg force"):
        dc.inverted_balance(row, damping, inertia)


def test_inverted_exact_incidence_and_support_reaction(monkeypatch):
    data, doc = inverted_fixture()
    dc.install_inverted(data, doc)
    data["frames"].update(
        {
            105007: {"nodes": [1201, 1304]},
            105008: {"nodes": [1204, 1301]},
            100009: {"category": "COLUMN", "nodes": [1204, 1304]},
            101021: {"category": "BEAM", "nodes": [4853, 4860]},
            101022: {"category": "BEAM", "nodes": [4860, 4867]},
        }
    )
    data["shells"] = {301: {"nodes": [1208, 3, 4, 5]}}
    data["slab"] = [{"nodes": [4860, 4, 5, 6]}]
    data["m"]["gravity"] = {
        "Wall": {str(n): [0, 0, -10, 0, 0, 0] for n in (1204, 1208, 4860)}
    }
    tags = {**data["frames"], **data["shells"], 200001: data["slab"][0]}
    groups = {
        105007: "CorotTruss",
        105008: "CorotTruss",
        105009: "TwoNodeLink",
        105010: "TwoNodeLink",
        301: "ShellMITC4",
        200001: "ShellDKGQ",
    }
    nodes = (1204, 1208, 4860)

    def vector(z):
        return [0, 0, z, 0, 0, 0]

    f = {105009: vector(8) + vector(-8), 105010: vector(2) + vector(-2)}
    op = SimpleNamespace(
        getEleTags=lambda: list(tags),
        eleNodes=lambda t: tags[t]["nodes"],
        eleType=lambda t: groups.get(t, "ForceBeamColumn3d"),
        getNodeTags=lambda: nodes,
        nodeReaction=lambda n: vector({1204: 8, 1208: 2, 4860: 0}[n]),
        reactions=lambda *a: None,
        getTime=lambda: 0.0,
        nodeDisp=lambda *a: 0.0,
        eleResponse=lambda *a: [0],
        eleForce=lambda t: f.get(t, [0] * 24),
    )
    joint = dc.i.joint
    monkeypatch.setattr(joint, "JOINTS", {})
    monkeypatch.setattr(joint, "OPENINGS", ())
    ends = joint.interfaces(op, data)
    assert [ends[n][1] for n in nodes] == [0, 0, -10]
    row = joint.sample(op, {1204, 1208}, {4860}, (), -10, ends)
    assert row["n1204_reaction_kN"] == 8 and row["n1208_reaction_kN"] == 2
    assert all(row[f"n{n}_error_kN"] == 0 for n in nodes)
    del tags[101022]
    with pytest.raises(ValueError, match="inverted joint membership"):
        joint.interfaces(op, data)


@pytest.mark.skipif(
    not os.getenv("M6_INVERTED_HOME"), reason="Private M6 inverted schedules"
)
@pytest.mark.parametrize("common", [False, True])
def test_private_inverted_device_and_kobe_sources(common):
    from tools.kobe_recovery.inverted_design import COMMON

    home = Path(os.environ["M6_INVERTED_HOME"])
    root = home / "M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY"
    path = root / "model/OpenSees_Complete_Model_Data_V118.json"
    model = json.loads(path.read_bytes())
    devices = json.loads((root / "Native_Device_Assignment.json").read_bytes())
    links = {
        r["solver_tag"]: r
        for r in devices["links"]
        if r["level"] == 13 and r["bay"] == "3-BC"
    }
    frames = {tag: f for tag, f in enumerate(model["frames"], 100001) if tag in links}
    data = {
        "m": model,
        "frames": frames,
        "links": links,
        "device": devices["selected"]["C"],
    }
    _, doc, folder = dc.inverted_case(data, home, dc.digest(path), common=common)
    assert data["device"]["Cd"] == (COMMON if common else 6200)
    assert folder.parent.name == ("Common" if common else "Inverted")
    assert data["frames"][105009]["nodes"] == [1204, 4860]
    assert data["frames"][105010]["nodes"] == [1208, 4860]
    for axis in ("XY", "YX"):
        x, y, stamp = dc.study.motion.source(home, axis, selected=folder)
        assert len(x) == len(y) == 4095 and stamp["identity"]["basis"] == doc["basis"]
        assert stamp["response_sha256"] == dc.digest(
            home / "Layouts_Study/Diagonal" / doc["folder"] / axis / "Response.csv"
        )
