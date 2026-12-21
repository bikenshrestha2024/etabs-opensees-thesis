"""Stiffness modifier sensitivity: variant set, selection, comparison, report and a real-domain check."""
import subprocess
import sys
from pathlib import Path

import pytest

from components.model.analysis_basis import IS16700_SLAB_MODIFIERS
from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL as T31
from components.validation import stiffness_sensitivity as ss

ROOT = Path(__file__).resolve().parents[1]


def test_default_variants_use_code_targets_and_skip_as_built():
    vs = {v["name"]: v for v in ss.default_variants({"wall": 1.0, "column": 0.70, "beam": 0.35, "slab": 0.25})}
    assert "COLUMN_ULS" not in vs and "BEAM_ULS" not in vs and "SLAB_STRENGTH" not in vs
    (c,) = vs["WALL_CRACKED_ULS"]["changes"]
    assert c["property"] == "E" and c["factor"] == pytest.approx(T31["wall_cracked"][0])
    assert vs["COLUMN_SLS"]["changes"][0]["factor"] == pytest.approx(T31["column"][1] / T31["column"][0])
    slab = IS16700_SLAB_MODIFIERS["inertia_Ig"]
    assert vs["SLAB_SERVICEABILITY"]["changes"][0]["factor"] == pytest.approx(slab["serviceability"] / slab["strength"])
    assert vs["SLAB_SERVICEABILITY"]["changes"][0]["property"] == "Ep_mod"
    assert {c["property"] for c in vs["ALL_SLS"]["changes"]} == {"E", "I", "Ep_mod"}
    assert "Table 3-1" in vs["WALL_CRACKED_ULS"]["basis"] and "Table 5" in vs["SLAB_SERVICEABILITY"]["basis"]


def test_unknown_groups_are_left_out():
    names = {v["name"] for v in ss.default_variants({"column": 0.70, "beam": 0.35})}
    assert not any(n.startswith(("WALL", "SLAB")) for n in names)
    assert ss.default_variants({}) == []


def test_as_built_from_config():
    cfg = {"slab_bending_factor": 0.25, "slab_bending_factor_sls": 0.35}
    assert ss.as_built_from_config(cfg) == {"column": 0.70, "beam": 0.35, "slab": 0.25, "wall": 1.0}
    assert ss.as_built_from_config(cfg, "SLS")["slab"] == 0.35
    assert ss.as_built_from_config(cfg, research_profile="LITERATURE_FRAME_NL_ELASTIC_WALL_V138")["wall"] == 0.5
    tab = ss.as_built_from_config(dict(cfg, linear_shell_stiffness_policy="TABULATED_REVIEWED_THIN_SHELL"))
    assert "wall" not in tab and "slab" not in tab
    assert ss.as_built_from_config(cfg, mode="nonlinear") == {}


def test_select_by_family_and_tag():
    geometry = dict(nodes={1: [0, 0, 0], 2: [0, 0, 3], 3: [4, 0, 3]}, families={9: "coupling beam"},
                    elements={7: dict(type="ElasticBeam3d", nodes=[1, 2], force=[]),
                              8: dict(type="ElasticBeam3d", nodes=[2, 3], force=[]),
                              9: dict(type="ElasticBeam3d", nodes=[2, 3], force=[])})
    assert ss.select(geometry, dict(families=["ElasticBeam3d:vertical"])) == [7]
    assert ss.select(geometry, dict(families=["coupling beam"], tags=[7])) == [7, 9]
    assert ss._parameter_names("ElasticBeam3d", "I") == ("Iz", "Iy")
    assert ss._parameter_names("ShellMITC4", "I") == ()
    with pytest.raises(ValueError):
        ss._parameter_names("ShellMITC4", "Q")


def _case(name, t1, drift, share):
    storeys = [dict(storey=1, node=1, height=3.0, force=1.0, displacement=drift * 3, drift_ratio=drift,
                    shear=1.0, stiffness=1 / (drift * 3))]
    lat = dict(storeys=storeys, base_shear_share=share, total_shear=1.0)
    return dict(name=name, updated_values=0, periods=[t1, t1 / 3], lateral={"X": lat})


def test_compare_percent_changes():
    rows = ss.compare([_case("BASE", 1.0, 0.002, {"wall": 0.8, "frame": 0.2}),
                       _case("V", 1.1, 0.003, {"wall": 0.7, "frame": 0.3})])
    assert rows[1]["T1_change_pct"] == pytest.approx(10.0)
    assert rows[1]["X_max_drift_change_pct"] == pytest.approx(50.0)
    assert rows[1]["X_share_pct:wall"] == pytest.approx(70.0)


def test_publish_writes_every_output(tmp_path):
    from components.validation.stiffness_sensitivity_report import publish
    cases = [_case("BASE", 1.0, 0.002, {"wall": 0.8}), _case("V", 1.1, 0.003, {"wall": 0.7})]
    cases[1]["lateral"]["X"]["storeys"][0]["stiffness"] = float("inf")
    variants = [dict(name="V", basis="test", changes=[dict(families=["wall"], property="E", factor=0.5)])]
    result = dict(variants=variants, cases=cases, unsupported=[], removed_patterns=[1], storeys={},
                  comparison=ss.compare(cases))
    paths = {p.name for p in publish(result, dict(label="unit", state="test"), tmp_path)}
    assert {"Stiffness_Sensitivity.json", "Sensitivity_Summary.csv", "Variants.csv", "Storey_Response.csv",
            "Unsupported_Elements.csv", "Stiffness_Sensitivity.png"} <= paths


def test_launcher_requires_export():
    done = subprocess.run([sys.executable, str(ROOT / "40_STIFFNESS_SENSITIVITY.py")], cwd=ROOT,
                          capture_output=True, text=True, check=False)
    assert done.returncode == 2 and "--export" in done.stderr


def _two_storey(ops, wall_factor=1.0, column_factor=1.0):
    """Two storeys, four columns, one wall panel and one slab shell per storey, rigid diaphragms."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    nid, tag, e = {}, 1, 2.5e7
    for k, z in enumerate((0, 3, 6)):
        for j, (x, y) in enumerate(((0, 0), (4, 0), (4, 4), (0, 4))):
            nid[k, j] = 100 * k + j + 1
            ops.node(nid[k, j], x, y, z)
            if k == 0:
                ops.fix(nid[k, j], *[1] * 6)
    ops.geomTransf("Linear", 1, 1, 0, 0)
    ops.geomTransf("Linear", 2, 0, 0, 1)
    ops.section("ElasticMembranePlateSection", 1, e * wall_factor, 0.2, 0.2, 0.0)
    ops.section("ElasticMembranePlateSection", 2, e, 0.2, 0.15, 0.0)
    for k in (1, 2):
        m = 1000 + k
        ops.node(m, 2, 2, 3 * k)
        ops.fix(m, 0, 0, 1, 1, 1, 0)
        ops.mass(m, 50, 50, 0, 0, 0, 50 * 32 / 12)
        ops.rigidDiaphragm(3, m, *[nid[k, j] for j in range(4)])
        for j in range(4):
            ops.element("elasticBeamColumn", tag, nid[k - 1, j], nid[k, j], 0.16, e, 1e7, 0.004, 0.0014 * column_factor,
                        0.0014 * column_factor, 1)
            tag += 1
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            ops.element("elasticBeamColumn", tag, nid[k, a], nid[k, b], 0.12, e, 1e7, 0.002, 0.00056, 0.00056, 2)
            tag += 1
        ops.element("ShellMITC4", tag, nid[k - 1, 0], nid[k - 1, 1], nid[k, 1], nid[k, 0], 1)
        ops.element("ShellMITC4", tag + 1, *[nid[k, j] for j in range(4)], 2)
        tag += 2
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(nid[1, 0], 0, 0, -50, 0, 0, 0)


def _rebuilt(ops, **factors):
    _two_storey(ops, **factors)
    return ss.run(ops, [], modes=3, solver="-genBandArpack")["cases"][0]


def _disp(case, d):
    return [s["displacement"] for s in case["lateral"][d]["storeys"]]


def test_parameter_change_matches_rebuilt_model():
    ops = pytest.importorskip("openseespy.opensees")
    pytest.importorskip("scipy")
    variants = [dict(name="COLUMN_X1_3", changes=[dict(families=["ElasticBeam3d:vertical"], property="I",
                                                       factor=1.3)]),
                dict(name="WALL_HALF", changes=[dict(families=["ShellMITC4:vertical_plate"], property="E",
                                                     factor=0.5)])]
    _two_storey(ops)
    r = ss.run(ops, variants, modes=3, solver="-genBandArpack")
    base_again = ss.run(ops, [], modes=3, solver="-genBandArpack")["cases"][0]
    columns = _rebuilt(ops, column_factor=1.3)
    walls = _rebuilt(ops, wall_factor=0.5)
    ops.wipe()
    base, column_case, wall_case = r["cases"]
    assert r["removed_patterns"] == [1] and r["unsupported"] == []
    assert (column_case["updated_values"], wall_case["updated_values"]) == (16, 2)
    # Frames: the parameter route equals a rebuilt model.
    assert column_case["periods"] == pytest.approx(columns["periods"], rel=1e-9)
    for d in ("X", "Y"):
        assert _disp(column_case, d) == pytest.approx(_disp(columns, d), rel=1e-9)
    # Shells: ShellMITC4 keeps the drilling stiffness Ktt it set in setDomain (ShellMITC4.cpp:401),
    # so the parameter route differs slightly from a rebuild (measured: periods 0.3%, first-storey X
    # displacement 1.2%; the matrices differ only in UX, UZ and the drilling RY of the wall). Bounded
    # here at 2% and stated in the report.
    assert wall_case["periods"] == pytest.approx(walls["periods"], rel=0.02)
    for d in ("X", "Y"):
        assert _disp(wall_case, d) == pytest.approx(_disp(walls, d), rel=0.02)
    assert wall_case["periods"] != pytest.approx(walls["periods"], rel=1e-9)
    # Restored: the base case does not change after the variants ran.
    assert base_again["periods"] == pytest.approx(base["periods"], rel=1e-12)
    # Load totals: 1% of the master-node weight (2 x 50 t x g).
    assert base["lateral"]["X"]["total_shear"] == pytest.approx(0.01 * 100 * 9.81)
    shares = base["lateral"]["X"]["base_shear_share"]
    assert sum(shares.values()) == pytest.approx(base["lateral"]["X"]["total_shear"], rel=1e-6)
    assert wall_case["lateral"]["X"]["storeys"][0]["drift_ratio"] > base["lateral"]["X"]["storeys"][0]["drift_ratio"]
