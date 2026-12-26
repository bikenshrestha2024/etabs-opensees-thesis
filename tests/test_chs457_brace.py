"""Read-only CHS457 building evidence and separate brace trials.

[REF docs/validation/CHS457_BRACE.md]
"""

from pathlib import Path

import pytest

from components.nbc105 import chs457_brace as b


def test_product_controls_wall_slenderness_and_deformation_reference():
    a = b.section("A1085_A")
    c = b.section("A500_C")
    assert a["D_t"] == pytest.approx(24)
    assert c["design_t_mm"] == pytest.approx(0.93 * 19.05)
    assert a["hd_index"] < 1 < c["hd_index"]
    assert a["hd_limit"] == pytest.approx(0.053 * 200000 / (1.25 * 345))
    assert c["nominal_t_required_hd_mm"] == pytest.approx(20.80079)
    assert a["IS_curve_b_kN"] == pytest.approx(7574.202)
    assert a["LRFD_E3_kN"] == pytest.approx(7581.495)
    assert a["paper_lambda_c_nominal"] == pytest.approx(0.412796)
    assert a["paper_lambda_s_nominal"] == pytest.approx(33.12)
    assert a["delta_C_mm"] == pytest.approx(9.549044)
    assert a["plastic_LS_C_before_C7_mm"] == pytest.approx(36.776942)
    assert a["plastic_LS_T_before_C7_mm"] == pytest.approx(23.952663)
    assert a["F2_post_max_kN"] == pytest.approx(0.3 * a["F2_C_kN"])


def test_receiving_shoulder_does_not_reinforce_tube():
    rows = list(b.transition(12439.1144))
    tube, shoulder = [r for r in rows if r["share"] == 0.6]
    assert tube["offset_mm"] == pytest.approx(22.2)
    assert tube["edge_index"] > 1 > shoulder["edge_index"]
    assert shoulder["lug_index"] < 1 < rows[-1]["lug_index"]
    assert all(r["old_fillet_index"] > 4 and r["release"] == "OPEN" for r in rows)
    with pytest.raises(ValueError):
        list(b.transition(float("nan")))


def test_closed_saddle_reversal_and_opposed_force():
    cases = {r["pattern"]: r for r in b.collector(12439.1144) if r["share"] == 0.6}
    leg = cases["single"]
    assert cases["balanced"]["V_kN"] == 0
    assert cases["balanced"]["H_kN"] == pytest.approx(2 * leg["H_kN"])
    assert cases["post_30"]["V_kN"] == pytest.approx(0.7 * leg["V_kN"])
    assert leg["pressure_MPa"] == pytest.approx(8.66149)
    assert cases["same_sign"]["pressure_MPa"] == pytest.approx(2 * leg["pressure_MPa"])
    assert leg["bearing_25_index"] < 1 < cases["same_sign"]["bearing_35_index"]
    assert cases["same_sign"]["web_index"] > 1
    large = list(b.collector(12439.1144, enlarged=True))
    assert all(
        max(r["web_index"], r["strip_index"], r["bearing_35_index"]) < 1 for r in large
    )
    assert max(r["bearing_25_index"] for r in large) > 1
    assert large[0]["unmodelled_steel_t"] == pytest.approx(13.2, abs=0.001)
    assert all(r["release"] == "OPEN" for r in large)


def test_signed_envelopes_and_identity():
    r = b.rows(DATA / "Forces/Braces.csv")[0]
    products = [b.section(k) for k in b.PRODUCTS]
    for key, wrong in (
        ("full_m", 0),
        ("gravity_C_kN", -1),
        ("ESM_SLS_T_kN", float("inf")),
        ("MRSM_ULS_full", 0),
    ):
        with pytest.raises(ValueError):
            b._check_leg(r | {key: wrong}, *products)


DATA = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457"


def test_published_replay_and_changed_digest(tmp_path):
    out = tmp_path / "Brace"
    rows = b.build(DATA, out)
    assert [r["steel"] for r in rows] == [0, 20, 0, 56, 36, 112, 72]
    assert rows[0]["MRSM_ULS"] == rows[2]["MRSM_ULS"] == ""
    assert rows[1]["MRSM_ULS"] == pytest.approx(0.747258865)
    assert rows[1]["A500_C_ESM_ULS"] == pytest.approx(0.999926479)
    assert sum(r["IS_INITIAL_over"] for r in rows) == 60
    assert len(b.rows(out / "Legs.csv")) == 296
    for name in ("Forces/Braces.csv", "Connections/Summary.csv"):
        dest = tmp_path / name
        dest.parent.mkdir()
        dest.write_bytes((DATA / name).read_bytes())
    with (tmp_path / "Forces/Braces.csv").open("ab") as f:
        f.write(b"\n")
    with pytest.raises(ValueError, match="receipt"):
        b.build(tmp_path, tmp_path / "changed")
