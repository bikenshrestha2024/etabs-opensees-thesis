"""Regression checks for the common beam proposal."""
import pytest
import numpy as np
from components.nbc105 import size480_beams as b


def test_spectrum_peaks_keep_opposite_signs():
    g, e = np.zeros((2, 6)), np.zeros((2, 6))
    g[:, 4] = 100.
    g[:, 3] = 25.
    e[:, 4] = 100.
    e[:, 3] = -25.
    assert b.moment(g, e, True) == pytest.approx(200.)
    assert b.moment(g, e, False) == pytest.approx(200 + 50 * (1 + 1000/480)/1.7)


def test_hook_and_symmetric_faces():
    assert b.hook(32, 600, 40)["horizontal_ok"]
    assert not b.hook(32, 450, 40)["horizontal_ok"]
    assert b.hook(25, 1100, 40)["tail_mm"] == 300
    face, strength = b.pick(1260, 41)
    assert strength >= 1260
    assert face.area >= .24 * 45**.5 / 500 * 480 * 1000
    with pytest.raises(ValueError):
        b.pick(1e6, 41)


def test_report_command_uses_redesign_engine(tmp_path):
    from components.ui.opensees_studio_run_all import beam480_command
    assert beam480_command(tmp_path)[-3:] == [b.__name__, str(tmp_path), "--open"]


def test_weak_joint_and_insufficient_confinement_are_reported():
    h = dict(ash_provided_mm2=50, ash_needed_mm2=100, link_mm=250, spacing_mm=100,
             middle_spacing_mm=200, legs=4, hoop_mm=10, reason="")
    low = dict(column="1", nodes=[1, 2], size=1100, storey=24, hoops=h, height=3.8, fck=45,
               diameter=25, area=13000, steel_ratio=.011, PMM=.4, Mr=600, V=100)
    high = dict(low, column="2", nodes=[2, 3], storey=25)
    beam = dict(nodes=[2, 4], support=["column", "wall"], axis=0)
    study = dict(layout="M0", columns={"1":low, "2":high},
                 beams={"1":beam, "2":dict(beam, nodes=[3, 5])})
    bars = {k:dict(beam=k, Mr_kNm=1000, bars_each_face=6) for k in study["beams"]}
    joints, _ = b.joint_checks(study, bars)
    assert not joints[0]["strong_column_ok"]  # exactly 1.2
    assert joints[1]["strong_column_ok"] and joints[1]["roof"]
    assert not any(j["joint_ok"] for j in joints)


def test_interleaved_layers_and_do_not_mix_states():
    assert b.pick(1600, 66)[1] < b.pick(1600, 41)[1]
    assert b.family("Frame25_PD_ESM_ULS_E_X_NEG_PARALLEL_XEminus") == "Frame25_PD"
    assert b.family("MRSM_SLS_E_X_PM_PARALLEL_XEminus") == "MRSM_SLS"
    with pytest.raises(ValueError):
        b.tables([])


def test_wall_detail_requires_traceable_pier():
    with pytest.raises(ValueError, match="Missing wall"):
        b.wall_ends({}, [], "M1")


def test_capacity_shear_is_sensitive_to_twist():
    face, _ = b.pick(1500, 41)
    assert b.shear_use(face, 41, 700, 100) > b.shear_use(face, 41, 700, 0)
    assert b.shear_use(face, 41, 2500, 0) > 1


def test_the_selection_reserve_gives_way_to_a_stronger_column():
    # 1,099.5 kNm needs 5 bars at a use of 0.98 and 6 bars with the reserve. The column carries only the 5 bars.
    peaks, beams = {"1": 1099.5, "2": 1099.5}, {k: dict(axis=0) for k in "12"}
    chosen = {k: b.pick(v/.98, 41) for k, v in peaks.items()}
    assert [chosen[k][0].count for k in "12"] == [6, 6]
    column = lambda mr: [dict(columns={"a": dict(nodes=(1, 2), Mr=mr), "b": dict(nodes=(2, 3), Mr=mr)})]
    line = {(2, 0): ["1", "2"]}
    assert b.keep_columns_stronger(dict(chosen), peaks, beams, line, column(1600.)) == chosen
    eased = b.keep_columns_stronger(dict(chosen), peaks, beams, line, column(1400.))
    assert [eased[k][0].count for k in "12"] == [5, 5]
    assert all(eased[k][1] >= peaks[k] for k in "12")
