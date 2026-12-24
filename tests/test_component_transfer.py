"""Component demands and load transfer on a two-storey building with a coupled wall, slab, frame and brace."""
import csv
import json
import sys

import numpy as np
import pytest

from components.shared import component_transfer as ct
from tests import coupled_wall_fixture as wall

ops = pytest.importorskip("openseespy.opensees")
FRAME = dict(A=0.16, E=30.0e6, G=12.5e6, J=0.0036, I=0.0021333)


def _building():
    """Coupled wall at y = 0, two columns, edge beam and one brace at y = 4 m, slab strips between them."""
    data, sets, _ = wall.model()
    nodes = data["nodes"]
    for level, z in enumerate((0.0, 3.0, 6.0)):
        for x in (0.0, 6.0) if level == 0 else wall.XS:
            nodes[str(1000 + 100 * level + int(x))] = [x, 4.0, z]
    frames = []

    def frame(category, i, j):
        frames.append(dict(object=str(500 + len(frames)), category=category, nodes=[i, j]))
    for level in (1, 2):
        for x in (0, 6):
            frame("COLUMN", 1000 + 100 * (level - 1) + x, 1000 + 100 * level + x)
        for x in range(6):
            frame("BEAM", 1000 + 100 * level + x, 1001 + 100 * level + x)
        for x in range(6):
            data["shells"].append(dict(
                object=str(700 + level), category="FLOOR", properties=dict(thickness=0.15),
                nodes=[wall._tag(float(x), 3.0 * level), wall._tag(x + 1.0, 3.0 * level),
                       1001 + 100 * level + x, 1000 + 100 * level + x]))
    frame("BRACE", 1100, 1206)
    data.update(frames=frames, base_z_m=0.0, diaphragms=[
        dict(master_tag=9000 + n, master_xyz=[3.0, 2.0, 3.0 * n], storey_number=n) for n in (1, 2)])
    slab = {node: 0.0 for node in nodes}
    for cell in data["shells"]:
        if cell["category"] == "FLOOR":
            for node in cell["nodes"]:
                slab[str(node)] += 5.0
    column = {str(1000 + 100 * level + x): 8.0 for level in (1, 2) for x in (0, 6)}
    data["load_provenance"] = (
        [dict(source="s", component="self_weight_floor", pattern="Self Weight", node=n, downward_kN=v) for n, v in slab.items() if v]
        + [dict(source="c", component="self_weight_column", pattern="Self Weight", node=n, downward_kN=v) for n, v in column.items()]
        + [dict(source="l", component="area_load", pattern="Live", node=n, downward_kN=2 * v) for n, v in slab.items() if v])
    weight = {n: [0.0, 0.0, -slab[n] - column.get(n, 0.0), 0.0, 0.0, 0.0] for n in nodes}
    weight["1101"][3] = 1.5  # a fixed-end moment, which the provenance does not list
    data["unfactored_patterns"] = {"Self Weight": weight, "Live": {n: [0.0, 0.0, -2 * v, 0.0, 0.0, 0.0] for n, v in slab.items() if v}}
    return data, {k: dict(v, objects=v["objects"]) for k, v in sets.items()}


def _solve(data, loads, *, lateral=()):
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, xyz in data["nodes"].items():
        ops.node(int(tag), *xyz)
        if xyz[2] == 0.0:
            ops.fix(int(tag), 1, 1, 1, 1, 1, 1)
    for group in data["diaphragms"]:
        x, y, z = group["master_xyz"]
        ops.node(group["master_tag"], x, y, z)
        ops.fix(group["master_tag"], 0, 0, 1, 1, 1, 0)
        ops.rigidDiaphragm(3, group["master_tag"], *(int(t) for t, p in data["nodes"].items() if p[2] == z))
    ops.section("ElasticMembranePlateSection", 1, wall.E, wall.NU, wall.T, 0.0)
    ops.section("ElasticMembranePlateSection", 2, wall.E, wall.NU, 0.15, 0.0)
    for tag, cell in enumerate(data["shells"], 1):
        ops.element("ShellMITC4", tag, *cell["nodes"], 1 if cell["category"] == "SHEAR WALL" else 2)
    ops.geomTransf("PDelta", 1, 0.0, 1.0, 0.0)
    for tag, member in enumerate(data["frames"], ct.FRAME_SOLVER_TAG_BASE):
        ops.element("elasticBeamColumn", tag, *member["nodes"], FRAME["A"], FRAME["E"], FRAME["G"], FRAME["J"],
                    FRAME["I"], FRAME["I"], 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for node, vector in loads.items():
        ops.load(int(node), *vector)
    for node, fx, fy in lateral:
        ops.load(node, fx, fy, 0.0, 0.0, 0.0, 0.0)
    ops.constraints("Transformation"); ops.numberer("RCM"); ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-12, 30); ops.algorithm("Newton"); ops.integrator("LoadControl", 1.0); ops.analysis("Static")
    assert ops.analyze(1) == 0


def _table(plan, name, values):
    return list(zip(plan.tables[name]["keys"], ct.table_values(plan, name, values)))


@pytest.fixture()
def building(monkeypatch):
    data, sets = _building()
    lintels = {"31": {"bay": "A"}, "32": {"bay": "A"}}
    monkeypatch.setattr(ct, "wall_register", lambda _: (dict(
        sets, **{"P1.1": dict(kind="PIER_WALL_LINE", objects=["11", "12"]),
                 "P2.1": dict(kind="PIER_WALL_LINE", objects=["21", "22"])}), lintels))
    monkeypatch.setattr(ct, "brace_roles", lambda *_: {data["frames"][-1]["object"]: "CONVENTIONAL OUTRIGGER"})
    yield data
    ops.wipe()


def test_every_cut_floor_and_joint_balances(building):
    gravity = {n: list(np.sum([p[n] for p in building["unfactored_patterns"].values() if n in p], axis=0))
               for n in building["nodes"]}
    _solve(building, gravity, lateral=((9001, 40.0, 10.0), (9002, 80.0, 20.0)))
    state = ct.capture_state(ops)
    plan = ct.build_plan(building, state)
    values = ct.evaluate(plan, state["element_force"], state["displacement"], state["applied"])
    checks = ct.balance_checks(plan, state, values)
    assert checks["elements_left_out"] == 0 and checks["largest_cut_force_kN"] > 100
    assert max(v for k, v in checks.items() if k.startswith("max_")) < 1e-7

    # base cut = the support reactions, floor by floor the diaphragm passes the lateral load to the verticals
    storey = {(k["storey"], k["cut"], k["family"]): row for k, row in _table(plan, "storey_family", values)}
    base = -np.array([state["reaction"][i, :3] for i in np.flatnonzero(state["node_fixed"][:, 0])]).sum(axis=0)
    assert np.allclose(storey[1, "BOTTOM", "TOTAL"][:3], base, atol=1e-7)
    assert np.isclose(storey[1, "BOTTOM", "TOTAL"][0], 120.0) and np.isclose(storey[2, "TOP", "TOTAL"][1], 20.0)
    diaphragm = {(k["floor"], k["family"]): row for k, row in _table(plan, "diaphragm", values)}
    assert np.allclose(diaphragm[2, "TOTAL"][:2], [80.0, 20.0]) and np.allclose(diaphragm[1, "TOTAL"][:2], [40.0, 10.0])
    assert np.allclose(sum(v for (f, name), v in diaphragm.items() if f == 2 and name not in ("TOTAL", "APPLIED_AT_FLOOR")),
                       diaphragm[2, "TOTAL"])

    # element-to-element: the rows of a joint and of a group of joints add to zero
    for name, key in (("joint", ("node",)), ("floor_path", ("floor", "joint"))):
        groups = {}
        for k, row in _table(plan, name, values):
            groups.setdefault(tuple(k[c] for c in key), []).append(row)
        assert len(groups) > 5 and max(np.abs(np.sum(rows, axis=0)).max() for rows in groups.values()) < 1e-7

    # brace: N = E A / L x elongation, and the damper displacement is the change of length
    (key, brace), = _table(plan, "brace", values)
    assert key["family"] == "CONVENTIONAL OUTRIGGER" and key["storey"] == 2 and np.isclose(key["length_m"], np.sqrt(45.0))
    assert np.isclose(brace[0], FRAME["E"] * FRAME["A"] / key["length_m"] * brace[1], rtol=1e-6)


def test_piers_and_lintels_follow_statics(building):
    mid_span = {wall._tag(3.0, z) for z in (3.0, 6.0)}  # no slab on the lintels, so they have an exact free body
    building["shells"] = [c for c in building["shells"] if c["category"] != "FLOOR" or not mid_span & set(c["nodes"])]
    _solve(building, {}, lateral=((9002, 100.0, 0.0),))
    state = ct.capture_state(ops)
    plan = ct.build_plan(building, state)
    values = ct.evaluate(plan, state["element_force"], state["displacement"], state["applied"])
    piers = {(k["set"], k["storey"], k["cut"]): (k, row) for k, row in _table(plan, "pier", values)}
    storey = {(k["storey"], k["cut"], k["family"]): row for k, row in _table(plan, "storey_family", values)}
    pair = piers["P1", 1, "BOTTOM"][1] + piers["P2", 1, "BOTTOM"][1]
    assert np.isclose(pair[1], storey[1, "BOTTOM", "SHEAR WALL"][0]) and np.isclose(pair[0], storey[1, "BOTTOM", "SHEAR WALL"][2])
    key, row = piers["P1.1", 1, "BOTTOM"]
    assert key["axis"] == "X" and np.isclose(key["area_m2"], 0.6) and np.isclose(key["inertia_m4"], 0.3 * 2 ** 3 / 12)
    # sway to +X compresses the +X end of a cantilevered pier; end stress = N/A -/+ M c / I
    assert row[7] > 0 and row[9] < row[8]
    assert np.isclose(row[8] - row[9], 2 * 1e-3 * row[7] * 1.0 / key["inertia_m4"])
    beams = {k["object"]: (k, row) for k, row in _table(plan, "coupling_beam", values)}
    key, row = beams["32"]
    assert len(row) == 20 and np.isfinite(row).all()
    assert plan.tables["coupling_beam"]["channels"][12:15] == ("T_left_kNm", "T_mid_kNm", "T_right_kNm")
    assert (key["left_pier"], key["right_pier"], key["representation"], key["storey"]) == ("P1", "P2", "SHELL", 2)
    # Free body of the lintel: the diaphragm joins its top edge, half a depth above the axis, and brings the change of N.
    assert np.allclose(row[0], row[1:3]) and abs(row[0]) > 1.0
    assert np.isclose(row[3] - row[5], row[0] * key["ln_m"] + (row[8] - row[6]) * 0.5 * key["depth_m"], rtol=1e-6)


def test_load_sources_add_to_the_gravity_state(building, tmp_path):
    total = {n: list(np.sum([p[n] for p in building["unfactored_patterns"].values() if n in p], axis=0))
             for n in building["nodes"]}
    _solve(building, total)
    paths = ct.record_gravity(ops, tmp_path, "Gravity", building, {"Self Weight": 1.0, "Live": 1.0}, case="G", state="S",
                              method="GRAVITY", basis="TOTAL")
    index = json.loads(paths[-1].read_text(encoding="utf-8"))
    assert index["notes"] == [] and index["extra_files"] == ["Gravity_Response_State.npz", "Gravity_Load_Path_By_Source.csv",
                                                             "Gravity_Load_Path_Summary.csv"]
    assert all((tmp_path / name).is_file() for topic in index["coverage"] for name in topic["files"]
               if not name.endswith(("Member_Actions.csv", "Shell_Actions.csv")))
    with (tmp_path / "Gravity_Load_Path_Summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = {row.pop("load_source"): row for row in csv.DictReader(stream)}
    assert set(rows) == {"SLAB SELF-WEIGHT", "COLUMN SELF-WEIGHT", "SELF WEIGHT", "LIVE", "SUM OF SOURCES", "SOLVED GRAVITY STATE"}
    slab = rows["SLAB SELF-WEIGHT"]
    assert float(slab["applied_kN"]) == 240.0  # 12 strips x 4 nodes x 5 kN
    assert np.isclose(sum(float(v) for k, v in slab.items() if k.startswith("floor_to")), 240.0)
    base = [float(rows[name][f"base_in_{k}_kN"]) for name in ("SUM OF SOURCES", "SOLVED GRAVITY STATE") for k in ("column", "shear_wall")]
    assert np.isclose(sum(base[:2]), 752.0) and np.allclose(base[:2], base[2:], rtol=1e-4)
    # the domain is back in its gravity state
    again, saved = ct.capture_state(ops), ct.load_state(tmp_path / "Gravity_Response_State.npz")
    assert np.abs(ct.subtract_state(again, saved)["element_force"]).max() < 1e-7


def test_modal_envelope_scales_forces_only(building, tmp_path):
    _solve(building, {}, lateral=((9002, 100.0, 0.0),))
    state = ct.capture_state(ops)
    plan = ct.build_plan(building, state)
    first = ct.evaluate(plan, state["element_force"], state["displacement"], state["applied"])
    paths = ct.record_modal(tmp_path, "ULS_X", plan, [3.0 * first, -4.0 * first], omega=[2.0, 10.0], rho=np.eye(2), force_scale=1.5,
                            case="X", state="ULS", method="MRSM", basis="CQC", displacement_factor=4.0)
    row = next(csv.DictReader(paths[list(ct.TABLES).index("brace")].open(encoding="utf-8-sig", newline="")))
    n, stretch = np.abs(ct.table_values(plan, "brace", first)[0, :2])
    assert np.isclose(float(row["N_kN"]), 5 * 1.5 * n) and np.isclose(float(row["elongation_m"]), 5 * stretch)
    assert np.isclose(float(row["design_elongation_m"]), 20 * stretch)
    assert np.isclose(float(row["pseudo_velocity_m_per_s"]), np.hypot(2 * 3, 10 * 4) * stretch)
    with np.load(tmp_path / "ULS_X_Modal_Component_Values.npz") as archive:
        assert archive["brace"].shape == (2, 1, 5) and "joint" not in archive.files
    assert ct.table_name(paths[0].name) == "storey_family" and ct.table_name("ULS_X_Member_Actions.csv") == ""


def test_height_diagrams_draw_every_table_but_the_joints(building, tmp_path):
    pytest.importorskip("matplotlib")
    _solve(building, {}, lateral=((9002, 100.0, 0.0),))
    state = ct.capture_state(ops)
    plan = ct.build_plan(building, state)
    values = ct.evaluate(plan, state["element_force"], state["displacement"], state["applied"])
    paths = ct.write_tables(tmp_path, "ESM", plan, values, case="X", state="ULS", method="ESM", basis="SIGNED", period_s=1.0)
    panels = dict(storey_family=3, diaphragm=3, pier=6, coupling_beam=3, brace=3, floor_path=3)
    for path in paths[:-1]:
        if ct.table_name(path) in ct.HEIGHT_TABLES:
            axes = ct.component_figure(path).axes
            assert len(axes) == panels[ct.table_name(path)] and all(len(axis.lines) > 1 for axis in axes)
        else:
            with pytest.raises(ValueError, match="no height diagram"):
                ct.component_figure(path)


def test_import_uses_the_repository_next_to_the_recorder(tmp_path, monkeypatch):
    runtime = tmp_path / "components" / "model"
    runtime.mkdir(parents=True)
    (runtime / "old_only.py").write_text("X = 1\n", encoding="utf-8")
    repo = ct.Path(ct.__file__).resolve().parents[2]
    paths = [str(tmp_path)] + [p for p in sys.path if ct.Path(p or ".").resolve() != repo]
    held = {k: sys.modules.pop(k) for k in list(sys.modules) if k.split(".")[0] == "components"}
    monkeypatch.setattr(sys, "path", list(paths))
    try:
        import components.model.old_only as old
        with ct._own_tree():
            from components.model import wall_sets
            assert wall_sets.__file__ == str(repo / "components/model/wall_sets.py")
        assert sys.modules["components.model.old_only"] is old and "components.model.wall_sets" not in sys.modules
        assert sys.path == paths
    finally:
        for k in [k for k in sys.modules if k.split(".")[0] == "components"]:
            del sys.modules[k]
        sys.modules.update(held)
