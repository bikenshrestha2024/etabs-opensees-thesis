"""Load paths for the P28 plate under the NET20_406 reactions.
[REF docs/source/tests/test_net20_plate.py.md]
"""

from itertools import product

import numpy as np
import pytest

from components.nbc105 import net20_plate as n


def test_axial_and_bending_are_transferred_exactly_once():
    c = np.array([[-6000.0, 700.0, 20.0, -25.0, 1800.0, 25.0]])
    r = np.zeros_like(c)
    seat, other, bound = n._seat(2000, ["load"], c, r)
    assert seat["compression_kN"] == pytest.approx(4800.0)
    assert seat["tie_kN"] == 0
    assert seat["bearing_stress_MPa"] == pytest.approx(4800e3 / (520 * 920))
    assert other[0].tolist() == [0.0, 700.0, 20.0, -25.0, 0.0, 25.0]
    assert not bound.any()
    assert c[0, 0] == -6000
    reversed_seat, _, _ = n._seat(2000, ["reverse"], -c, r)
    assert reversed_seat["tie_kN"] == pytest.approx(4800.0)
    assert reversed_seat["tie_32_each_face_per_end"] == 9
    assert reversed_seat["compression_kN"] == 0
    assert seat["release"] == "OPEN"


def test_reversed_moment_and_replicable_modal_upper_bound():
    c = np.array([[250.0, 400.0, 14.0, 75.0, -2400.0, 47.0]])
    r = np.array([[30.0, 100.0, 12.0, 4.0, 125.0, 30.0]])
    seat, _, rad = n._seat(4000, ["spectrum"], c, r)
    assert rad[0].tolist() == [0.0, 100.0, 12.0, 4.0, 0.0, 30.0]
    assert seat["tie_kN"] == pytest.approx(140 + 2525 / 2)
    assert seat["compression_kN"] == pytest.approx(-110 + 2525 / 2)
    result = n._footing("X", 4000, 2400, ["spectrum"], c, r)
    for signs in product((-1, 1), repeat=6):
        q = n._footing("X", 4000, 2400, ["exact"], c + signs * r, r * 0)
        for k in ("concrete_index", "peak_pull_kN", "peak_shear_kN", "ACI_steel_index"):
            assert q[k] <= result[k] * (1 + 1e-10)


def test_couple_has_tensile_head_demand_despite_zero_net_pull():
    c = np.array([[0.0, 0.0, 0.0, 150.0, 0.0, 0.0]])
    f = n._footing("Y", 6000, 2400, ["pure torsion"], c, c * 0)
    assert f["face_pull_kN"] > 0 and f["face_shear_kN"] == 0
    assert f["concrete_index"] > 0
    assert not f["pitch_ge_3h"]
    assert f["release"] == "OPEN"


def test_pryout_agrees_for_pure_shear_without_moment_about_group():
    c = np.array([[-8000.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
    f = n._footing("X", 2000, 2400, ["axial"], c, c * 0)
    assert f["face_shear_kN"] == pytest.approx(4000.0)
    assert f["pryout_kN"] == pytest.approx(3456.34, abs=0.01)
    assert f["concrete_index"] == pytest.approx((4000.0 / f["pryout_kN"]) ** (5 / 3))


def test_measured_plate_cut_and_expected_strength_are_distinct():
    checks = n._panel(2000, 2300, 150, 1000.0)
    assert checks["measured_mean_index"] < checks["expected_mean_index"]
    assert checks["expected_mean_index"] == pytest.approx(0.716805, abs=1e-6)
    assert checks["release"] == "OPEN"


def test_steel_combination_does_not_add_different_peer_cases():
    c = np.array([[0.0, 0.0, 0.0, 1000.0, 0.0, 0.0], [4000.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
    q = n._footing("X", 2000, 2400, ["twist", "push"], c, c * 0)
    nominal = np.pi * 19**2 / 4 * 450 / 1000
    assert q["ACI_steel_index"] == pytest.approx(
        max(
            (q["peak_pull_kN"] / (0.65 * nominal)) ** 2,
            (q["peak_shear_kN"] / (0.60 * nominal)) ** 2,
        )
    )


def test_reject_stale_or_partial_study(tmp_path):
    with pytest.raises(ValueError, match="20 mm"):
        n.build(tmp_path)
    d = tmp_path / "NET20_406"
    n.save(d / "Walls/Index.csv", [{"layout": "M0"}])
    with pytest.raises(ValueError, match="layouts"):
        n.build(d)
    assert not (d / "Plate20").exists()


def test_joint_transfer_uses_the_same_case_and_one_physical_interface():
    c = np.zeros((2, 3, 2, 6))
    c[:, 0, 1, 1] = [90, -40]
    c[:, 1, 0, 1] = [80, -20]
    c[:, 1, 1, 1] = [75, -10]
    c[:, 2, 0, 1] = [60, -5]
    r = np.zeros_like(c)
    q = n._interface(["a", "b"], c, r, np.array([0, 1]), 2)
    assert q["joint_case"] == "b" and q["joint_location"] == "coupler"
    assert q["joint_resultant_bound_kN"] == 20
    r[0, 2, 0, 1] = 25
    r[0, 1, 1, 1] = 5
    q = n._interface(["a", "b"], c, r, np.array([0, 1]), 2)
    assert q["joint_case"] == "a" and q["joint_location"] == "slab"
    assert q["joint_resultant_bound_kN"] == 45
    assert q["joint_V_change_kN"] == -15
    roof = n._interface(["a", "b"], c, r, np.array([2]), None)
    assert roof["joint_location"] == "roof"


def test_raft_pressure_transports_signed_actions_once_without_crediting_soil():
    xyz = np.array([[-6.0, 0.0, 0.0], [30.0, 18.0, 0.0]])
    force = np.array([[125.0, 0.0, 5000.0, 0.0, 0.0, 0.0]] * 2)
    q = n._pressure(xyz, force, 0.9)
    assert (q["x_min_m"], q["x_max_m"], q["y_min_m"], q["y_max_m"]) == (-10, 34, -8, 26)
    assert q["unfactored_raft_kN"] == 205700.0
    assert q["plate_tip_to_bottom_steel_mm"] == 220.0
    assert q["q_mean_kPa"] == pytest.approx((10000.0 + 0.9 * 205700.0) / (44 * 34))
    assert q["base_My_kNm"] == 250 * 5.5
    assert q["q_max_kPa"] - q["q_min_kPa"] == pytest.approx(
        12 * 250 * 5.5 / (44 * 44 * 34)
    )
    assert q["field_mm2_m"] == pytest.approx(12867.96, abs=0.01)
    assert q["basic_min_mm2_m"] == pytest.approx(9900)
    assert q["soil_capacity"] == "UNVERIFIED" and q["status"] == "PRELIMINARY"
    assert q["release"] == "OPEN"
    force[0, 3] += 20e6
    assert n._pressure(xyz, force, 0.9)["contact_loss_flag"]


def test_raft_uses_resultant_before_cqc_and_bounds_each_direction():
    xyz = np.array([[-6.0, 0.0, 0.0], [30.0, 18.0, 0.0]])
    force = np.array([[0.0, 0.0, 5000.0, 0.0, 0.0, 0.0]] * 2)
    centre = n._pressure(xyz, force, 1.0)
    radii = np.array([160.0, 240.0, 1000.0, 34000.0, 22000.0, 500.0])
    q = n._modal_pressure(centre, radii)
    assert q["q_radius_kPa"] == pytest.approx((1000 + 6000 + 3000) / (44 * 34))
    assert q["q_min_bound_kPa"] == pytest.approx(
        centre["q_min_kPa"] - q["q_radius_kPa"]
    )
    with pytest.raises(ValueError, match="modal foundation"):
        n._modal_pressure(centre, -radii)


def test_tangent_preference_requires_a_complete_matching_replay():
    raw = [{"layout": "M1", "case": k, "base_review": True} for k in ("uls", "sls")]
    tang = [dict(r, base_review=False) for r in raw]
    assert set(n._pressure_tables(raw, [])) == {"RaftMRSM"}
    with pytest.raises(ValueError, match="incompatible tangent"):
        n._pressure_tables(raw, tang[:1])
    out = n._pressure_tables(raw, tang)
    assert out["RaftMRSM"][0]["comparison"] == "RAW"
    assert out["RaftTangent"][1]["comparison"] == "PREFERRED"
    tang[0]["base_review"] = True
    assert n._pressure_tables(raw, tang)["RaftTangent"][1]["comparison"] == "REVIEW"


def test_reinforcement_identity_follows_study_and_does_not_fall_back(
    tmp_path, monkeypatch
):
    from components.nbc105 import chs457_forces as ff

    source = tmp_path / "geometry"
    study = tmp_path / n.chs406.NET20
    _, folder, snapshot = n.chs406.profile(study)
    name = "M3"
    subdir = name + "/09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN"
    old = source / subdir / "20261226_114843/Reinforcement_Design.json"
    new = tmp_path / folder / subdir / snapshot / "Reinforcement_Design.json"
    for path, label in ((old, "legacy"), (new, "NET20")):
        path.parent.mkdir(parents=True)
        path.write_text(label, encoding="utf-8")
    monkeypatch.setitem(ff.DESIGN, name, ff.sha256_file(old))
    monkeypatch.setitem(ff.NET20_DESIGN, name, ff.sha256_file(new))
    assert ff.schedule(source, tmp_path / "CHS406_NET45", name) == old
    assert ff.schedule(source, study, name) == new
    new.write_bytes(old.read_bytes())
    with pytest.raises(ValueError, match="unexpected schedule"):
        ff.schedule(source, study, name)
    newer = new.parent.parent / "20990101_000000" / new.name
    newer.parent.mkdir()
    newer.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Newer CHS20"):
        ff.schedule(source, study, name)
    assert ff.schedule(source, tmp_path / "CHS406_NET45", name) == old
