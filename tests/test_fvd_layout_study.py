"""FVD layout study: layout enumeration, device set, SAME_DEVICE and EQUAL_TOTAL sizing, override files."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fvd_layout_fixture as fx  # noqa: E402

from components.sections import fvd_layout_study as fl  # noqa: E402
from components.sections import fvd_study  # noqa: E402
from components.sections.mapping_audit import validate_device  # noqa: E402

COS = 6 / math.sqrt(36 + 9)  # every fixture diagonal spans 6 m in plan and 3 m in height


def _devices(tmp_path, x=(300000.0, 20000.0, 0.5), y=(300000.0, 40000.0, 0.5)):
    return fl.device_set(fx.write_device_set(tmp_path / "set", {"CO_X1": x, "CO_X2": x, "CO_Y1": y}))


def test_geometry_axis_and_projection():
    g = fl.diagonal_geometry((0, 0, 0), (6, 0, 3))
    assert g["axis"] == "X" and g["cos_horizontal"] == pytest.approx(COS)
    assert fl.diagonal_geometry((0, 0, 0), (0, 6, 3))["axis"] == "Y"
    assert fl.diagonal_geometry((0, 0, 0), (6, 6, 3))["axis"] is None
    assert fl.horizontal_coefficient(100.0, 0.5, COS) == pytest.approx(100 * COS ** 1.5)
    with pytest.raises(ValueError):
        fl.diagonal_geometry((1, 1, 1), (1, 1, 1))


def test_every_role_set_and_direction_is_enumerated_once():
    result = fl.enumerate_layouts(fx.model())
    names = [lay["layout"] for lay in result["layouts"]]
    assert len(names) == len(set(names)) == 12 and not result["skipped"]
    co_bt_ct = next(lay for lay in result["layouts"] if lay["layout"] == "S02_CO_BT_CT_XY")
    assert {d["object"] for d in co_bt_ct["devices"]} == set(fx.BRACES)
    assert {d["object"] for d in result["layouts"][0]["devices"]} == {"CO_X1", "CO_X2"}


def test_missing_role_is_skipped_with_reason():
    model = fx.model()
    model["frames"] = [f for f in model["frames"] if not f["object"].startswith("BT")]
    result = fl.enumerate_layouts(model)
    assert not any("_BT_" in lay["layout"] for lay in result["layouts"])
    assert {s["layout"] for s in result["skipped"]} == {f"S02_{r}_{d}" for r in ("CO_BT", "CO_BT_CT")
                                                       for d in fl.DIRECTIONS}
    assert all("no BT diagonal" in s["reason"] for s in result["skipped"])


def test_device_set_per_direction(tmp_path):
    devices = _devices(tmp_path)
    assert devices["axes"]["X"]["n"] == 2 and devices["axes"]["Y"]["n"] == 1
    assert devices["axes"]["X"]["horizontal_total"] == pytest.approx(2 * 20000 * COS ** 1.5)
    assert devices["citation"] == "TEST device set" and len(devices["model_sha256"]) == 64


def test_device_set_rejects_mixed_values_and_alpha(tmp_path):
    with pytest.raises(ValueError, match="more than one"):
        fl.device_set(fx.write_device_set(tmp_path / "a", {"CO_X1": (1.0, 2.0, 0.5), "CO_X2": (1.0, 3.0, 0.5)}))
    with pytest.raises(ValueError, match="different alpha"):
        fl.device_set(fx.write_device_set(tmp_path / "b", {"CO_X1": (1.0, 2.0, 0.5), "CO_Y1": (1.0, 2.0, 1.0)}))


def test_same_device_and_equal_total_sizing(tmp_path):
    devices = _devices(tmp_path)
    layouts = {lay["layout"]: lay for lay in fl.enumerate_layouts(fx.model())["layouts"]}
    full = layouts["S02_CO_BT_CT_XY"]
    same = fl.size(full, devices, "SAME_DEVICE")
    assert all(d["Cd"] == (20000 if d["axis"] == "X" else 40000) and d["K"] == 300000 for d in same)
    equal = fl.size(full, devices, "EQUAL_TOTAL")
    for axis in "XY":
        total = sum(d["horizontal_coefficient"] for d in equal if d["axis"] == axis)
        assert total == pytest.approx(devices["axes"][axis]["horizontal_total"])
    x = [d for d in equal if d["axis"] == "X"]  # 4 X diagonals share the total of 2 devices
    assert x[0]["Cd"] == pytest.approx(10000) and x[0]["K"] == pytest.approx(150000)
    # The device set's own layout is unchanged on both bases.
    own = fl.size(layouts["S02_CO_XY"], devices, "EQUAL_TOTAL")
    assert all(d["Cd"] == pytest.approx(20000 if d["axis"] == "X" else 40000) for d in own)
    with pytest.raises(ValueError):
        fl.size(full, devices, "OTHER")


def test_layout_direction_missing_from_device_set(tmp_path):
    devices = fl.device_set(fx.write_device_set(tmp_path / "x", {"CO_X1": (1.0, 2.0, 0.5)}))
    layout = next(lay for lay in fl.enumerate_layouts(fx.model())["layouts"] if lay["layout"] == "S02_CO_Y")
    with pytest.raises(ValueError, match="no device in"):
        fl.size(layout, devices, "SAME_DEVICE")


def test_override_is_inactive_refused_by_gate_and_fits_the_study_ledger(tmp_path):
    devices = _devices(tmp_path)
    layout = next(lay for lay in fl.enumerate_layouts(fx.model())["layouts"] if lay["layout"] == "S02_CO_BT_X")
    override = fl.overrides(layout, fl.size(layout, devices, "EQUAL_TOTAL"), devices, "EQUAL_TOTAL", "0" * 64)
    assert override["active"] is False and set(override["assignments"]) == {"FRAME:CO_X1", "FRAME:CO_X2", "FRAME:BT_X1"}
    for selection in override["assignments"].values():
        assert selection["parameters"]["weight_reviewed"] is False
        with pytest.raises(ValueError, match="physical-weight review"):
            validate_device(selection)
    entry = fl.study_entry(override)
    assert entry["id"] == "S02_CO_BT_X_EQUAL_TOTAL" and entry["expected_device_count"] == 3
    assert fvd_study.check_single_lot(entry, override)["devices"] == 3
    other = dict(override, assignments={k: dict(v, citation="another lot") for k, v in override["assignments"].items()})
    with pytest.raises(ValueError, match="not from its lot"):
        fvd_study.check_single_lot(entry, other)


# --- elastic modal screen -------------------------------------------------------------------------------------
from components.sections import fvd_layout_screen as fs  # noqa: E402


def test_beta_table_matches_linear_maxwell_closed_form():
    pytest.importorskip("scipy")
    table = fs.MaxwellTable(1.0, grid=(-1.0, 0.0, 1.0))
    for (lb, heat, force, _), beta in zip(table.rows, (0.1, 1.0, 10.0)):
        # Linear Maxwell: loss stiffness k^2 c w / (k^2 + c^2 w^2), so heat ratio 1 / (1 + beta^2).
        assert heat == pytest.approx(1 / (1 + beta ** 2), rel=1e-4)
        assert force == pytest.approx(1 / math.sqrt(1 + beta ** 2), rel=1e-3)
    assert table.ratios(1e-5)[0] == table.rows[0][1] and table.ratios(1e5)[3].startswith("SPRING-DOMINATED")


def test_beta_interpolation_is_log_log():
    table = fs.MaxwellTable.__new__(fs.MaxwellTable)
    table.rows = [(0.0, 1.0, 1.0, 1.0), (1.0, 0.01, 0.1, 0.5)]  # a power law: ratio = beta^-2
    assert table.ratios(10 ** 0.5)[0] == pytest.approx(0.1)
    with pytest.raises(ValueError):
        fs.MaxwellTable(0.5, grid=(1.0,))


def test_rank_orders_within_direction_and_basis():
    rows = [dict(direction="X", basis="EQUAL_TOTAL", layout=n, xi_maxwell=x) for n, x in (("a", 0.1), ("b", 0.3))]
    rows.append(dict(direction="Y", basis="EQUAL_TOTAL", layout="c", xi_maxwell=0.2))
    ranked = {(r["direction"], r["layout"]): r["rank"] for r in fs.rank(rows)}
    assert ranked == {("X", "b"): 1, ("X", "a"): 2, ("Y", "c"): 1}


def test_one_storey_dashpot_matches_hand_formula():
    ops = pytest.importorskip("openseespy.opensees")
    pytest.importorskip("scipy")
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for i, (x, y) in enumerate(((0, 0), (6, 0), (0, 6), (6, 6))):
        ops.node(1 + i, x, y, 0.0)
        ops.fix(1 + i, 1, 1, 1, 1, 1, 1)
        ops.node(11 + i, x, y, 3.0)
    ops.geomTransf("Linear", 1, 1, 0, 0)
    for i in range(4):
        ops.element("elasticBeamColumn", 100 + i, 1 + i, 11 + i, 0.25, 3e7, 1.25e7, 0.009, 0.0052, 0.0052, 1)
    ops.node(99, 3, 3, 3.0)
    ops.fix(99, 0, 0, 1, 1, 1, 0)
    m, c = 100.0, 500.0
    ops.mass(99, m, m, 0, 0, 0, m * 10)
    ops.rigidDiaphragm(3, 99, 11, 12, 13, 14)
    mode = fs.dominant(fs.modal_basis(ops, 3, "-fullGenLapack"), "X")
    coords = {n: ops.nodeCoord(n) for n in ops.getNodeTags()}
    device = [dict(object="D", role="CO", axis="X", nodes=[1, 12], K=1e7, Cd=c, alpha=1.0)]
    result = fs.added_damping(mode, device, coords, 99, "X", 0.02, {1.0: fs.MaxwellTable(1.0, grid=(-6.0, -5.0, -4.0))})
    hand = c * COS ** 2 / (2 * m * mode["omega"])  # xi = c cos^2(theta) / (2 m omega) for a linear dashpot
    assert result["xi_dashpot"] == pytest.approx(hand, rel=1e-9)
    assert result["xi_maxwell"] == pytest.approx(hand, rel=1e-4)
    ops.wipe()


def test_screen_on_fixture_softens_damper_braces_and_restores(tmp_path):
    ops = pytest.importorskip("openseespy.opensees")
    pytest.importorskip("scipy")
    model = fx.build_ops(ops)
    devices = _devices(tmp_path, x=(3e5, 200.0, 1.0), y=(3e5, 400.0, 1.0))
    enumeration = fl.enumerate_layouts(model, role_sets=("CO", "CO_BT_CT"), directions=("X",))
    before = fs.modal_basis(ops, 4, "-fullGenLapack")[0]["period"]
    result = fs.screen(ops, enumeration, devices, roof_amplitude={"X": 0.02, "Y": 0.02}, modes=4,
                       solver="-fullGenLapack", beta_grid=(-4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0))
    assert fs.modal_basis(ops, 4, "-fullGenLapack")[0]["period"] == pytest.approx(before, rel=1e-9)
    assert not result["unsupported"] and len(result["rows"]) == 4
    by = {(r["layout"], r["basis"]): r for r in result["rows"]}
    full, co = by["S02_CO_BT_CT_X", "SAME_DEVICE"], by["S02_CO_X", "SAME_DEVICE"]
    assert full["period"] > co["period"] >= co["bare_period"] * (1 - 1e-9)  # fewer braces, softer structure
    assert full["devices"] == 4 and co["devices"] == 2
    assert all(0 < r["xi_maxwell"] <= r["xi_dashpot"] for r in result["rows"])
    # Equal total: the CO layout is the device set itself, so both bases agree there.
    assert by["S02_CO_X", "EQUAL_TOTAL"]["xi_maxwell"] == pytest.approx(co["xi_maxwell"], rel=1e-9)
    ops.wipe()


def test_launcher_without_screen_writes_every_override_and_a_valid_study(tmp_path):
    import json
    import subprocess
    root = Path(__file__).resolve().parents[1]
    devices = fx.write_device_set(tmp_path / "set", {"CO_X1": (3e5, 2e4, 0.5), "CO_X2": (3e5, 2e4, 0.5),
                                                     "CO_Y1": (3e5, 4e4, 0.5)})
    out = tmp_path / "out"
    done = subprocess.run([sys.executable, str(root / "43_FVD_LAYOUT_STUDY.py"), "--device-set", str(devices),
                           "--exports", str(devices), "--no-screen", "--roles", "CO", "CO_BT", "--out", str(out)],
                          cwd=root, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    assert "[43] 6 layouts, not screened, 12 inactive override files" in done.stdout
    files = sorted(p.name for p in (out / "overrides").glob("*.json"))
    assert len(files) == 12 and "S02_CO_BT_XY_EQUAL_TOTAL.json" in files
    study = fvd_study.load_study(out / "FVD_LAYOUT_STUDY.json")
    assert {r["id"] for r in study["runs"]} == {f[:-5] for f in files}
    override = json.loads((out / "overrides" / "S02_CO_X_SAME_DEVICE.json").read_text(encoding="utf-8"))
    assert override["active"] is False and len(override["assignments"]) == 2
    bad = subprocess.run([sys.executable, str(root / "43_FVD_LAYOUT_STUDY.py"), "--device-set", str(devices),
                          "--exports", str(devices), "--out", str(devices / "inside")],
                         cwd=root, capture_output=True, text=True, timeout=300)
    assert bad.returncode != 0 and "--roof-amplitude" in bad.stderr
