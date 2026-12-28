"""Forces, steel area, percentage and clear cover of every designed member in one table."""
import numpy as np
import pytest

from components.nbc105 import member_design_table as table, rc_section_design as rc, reinforcement_design


def _actions(frames, walls):
    a = object.__new__(reinforcement_design.Actions)
    a.names, a.signed = ["ULS_GRAVITY", "ESM_ULS_E_X_PM"], [True, True]
    gravity, quake = np.array([-100., 1., 2., 3., 4., 5.]), np.array([250., 10., 20., 30., 40., 50.])
    a.frame_g, a.frame_e = np.tile(gravity, (2, frames, 2, 1)), np.tile(quake, (2, frames, 2, 1))
    a.wall_g, a.wall_e = np.tile(gravity, (2, walls, 2, 1)), np.tile(quake, (2, walls, 2, 1))
    a.frame_e[0] = a.wall_e[0] = 0
    a.walls = [dict(member="P1", kind="PIER"), dict(member="C1", kind="COUPLING_BEAM")][:walls]
    a.adjacent = {1}
    return a


def _design():
    hoops = dict(hoop_mm=12., legs=4, spacing_mm=100., middle_spacing_mm=150., needed_mm2_per_m=900., provided_mm2_per_m=4524., use=.4)
    beam = dict(beam="7", zone="START", segments=[0], width_mm=480., depth_mm=1000., fck_MPa=45., z_m=3.8, case="ESM_ULS_E_X_PM",
                top=[6, 25., 1], bottom=[4, 25., 1], use_hogging=.9, use_sagging=.5, bending_use=.9, hoops=hoops, use=.9, reason="", beside_brace=False, brace_factor=1., full_rule_use=None,
                V_analysis_kN=22., V_capacity_kN=300.)
    column = dict(column="3", segment=1, size_mm=1250., fck_MPa=45., z_m=0., case="ESM_ULS_E_X_PM", bars=52, bar_mm=32., bundle=1,
                  steel_needed_mm2=30000., steel_ratio=52 * rc.bar_area(32.) / 1250 ** 2, hoops=hoops, bending_use=.8, use=.8, reason="", beside_brace=True, brace_factor=1.83, full_rule_use=1.4,
                  V_analysis_kN=22., V_capacity_kN=500.)
    brace = dict(brace="9", segment=2, section="450*450*20 SHS", z_m=45.6, use=.7, reason="", yield_kN=10788., buckling_kN=9800.)
    wall = dict(pier="P1", z_m=0., length_mm=2000., thickness_mm=500., fck_MPa=45., case="ESM_ULS_E_X_PM", web_bars=[25., 125.], end_bars=[30, 16.], end_ratio=.03,
                end_zone_mm=400., vertical_needed_mm2=15000., vertical_steel_mm2=21488., horizontal_bars=[16., 100.], horizontal_needed_mm2_per_m=3000.,
                bending_use=.9, shear_use=.7, out_of_plane_use=.6, use=.9, reason="", horizontal_steel_shear_kN=66.)
    link = dict(beam="C1", z_m=2.3, span_m=2., depth_m=1.5, thickness_m=.5, fck_MPa=45., case="ESM_ULS_E_X_PM", shear_case="ESM_ULS_E_X_PM", diagonal_bars=[10, 32.],
                diagonal_needed_mm2=7000., diagonal_provided_mm2=8042., hoop_spacing_limit_mm=100., design_shear_kN=3000., use=.87, reason="")
    return dict(cover_mm=reinforcement_design.COVER, beams=[beam], columns=[column], braces=[brace], walls=[wall], coupling_beams=[link])


def test_every_member_has_forces_steel_percentage_and_cover():
    rows = table.member_rows(_design(), _actions(3, 2), {0: 0, 1: 1, 2: 2})
    assert [r["group"] for r in rows] == ["Beam", "Beam", "Column", "Steel brace", "Shear wall", "Shear wall", "Coupling beam"]
    for r in rows:
        assert tuple(r) == table.COLUMNS
        assert (r["P_compression_kN"], r["P_tension_kN"]) == (350., 150.)       # P = -100 +/- 250, tension positive in the solver
        assert (r["T_kNm"], r["result"]) == (33., "PASS")
    top, bottom, column, brace, wall, zone, link = rows
    assert (top["V_major_kN"], top["V_minor_kN"], top["M_major_kNm"], top["M_minor_kNm"]) == (22., 11., 44., 55.)
    assert top["bars"] == "6 T25" and top["steel_provided_mm2"] == pytest.approx(6 * rc.bar_area(25.))
    assert top["steel_needed_mm2"] == pytest.approx(max(.9 * 6 * rc.bar_area(25.), .0032 * 480 * 947), rel=.05)
    assert top["clear_cover_mm"] == 25 and column["clear_cover_mm"] == 40 and wall["clear_cover_mm"] == 40
    assert top["steel_max_pct"] == 2.5 and top["steel_min_pct"] == pytest.approx(24 * 45 ** .5 / 500, abs=1e-6)
    assert (column["steel_min_pct"], column["steel_max_pct"]) == (1., 4.) and column["steel_pct"] == pytest.approx(2.677, abs=.001)
    assert column["earthquake_factor"] == 1.83 and top["earthquake_factor"] == 1.
    assert column["use_at_2_75E"] == 1.4 and column["result"] == "PASS" and top["use_at_2_75E"] is None     # review value, not a failure
    assert column["hoops"] == "4 legs T12 at 100, middle 150" and column["shear_steel_provided_mm2_per_m"] == 4524.
    assert brace["steel_provided_mm2"] is None and brace["bars"] == "SHS 450 x 450 x 20"
    assert (wall["V_major_kN"], wall["V_minor_kN"]) == (11., 22.)               # in-plane first
    assert wall["steel_pct"] == pytest.approx(2.1488) and wall["steel_min_pct"] == .25
    assert zone["part"] == "End zone" and (zone["steel_min_pct"], zone["steel_max_pct"]) == (.8, 6.) and zone["steel_pct"] == pytest.approx(3.)
    assert link["steel_needed_mm2"] == 7000. and link["bars"] == "10 T32 in each diagonal"
    new = dict(diagonal_bars=[15, 32.], diagonal_columns=3, diagonal_angle_deg=27.75, diagonal_hoops_mm=[16., 50., 1])
    assert rc.diagonal_text(new) == "15 T32 in each diagonal, 3 side by side, 27.75° steep"


def test_the_design_shear_of_a_beam_includes_the_pull_of_its_braces():
    design = _design()
    design["beams"][0]["V_brace_pull_kN"] = 1650.
    top, bottom, column, *_ = table.member_rows(design, _actions(3, 2), {0: 0, 1: 1, 2: 2})
    assert (top["V_design_kN"], bottom["V_design_kN"], column["V_design_kN"]) == (1650., 1650., 500.)


def test_a_failed_or_out_of_range_member_is_never_shown_as_passed():
    design = _design()
    design["columns"][0]["reason"] = "SECTION_TOO_SMALL_FOR_BENDING"
    design["beams"][0]["top"] = [30, 32., 2]
    design["walls"][0]["use"] = None
    rows = table.member_rows(design, _actions(3, 2), {0: 0, 1: 1, 2: 2})
    assert [r["result"] for r in rows] == ["FAIL", "PASS", "FAIL", "PASS", "FAIL", "FAIL", "PASS"]
    assert table.failing(rows) == {"Beam": 1, "Column": 1, "Shear wall": 1}


def test_brace_connection_force_and_whole_wall_length_are_in_the_table():
    """The connection must carry 1.1 x 1.25 x the brace yield force, NBC 105:2025 Annex B Eq. 3.1, p. 87. A pier shows its connected wall."""
    design = _design()
    design["braces"][0]["connection_kN"] = 14834.
    design["walls"][0].update(wall_length_mm=12000., wall_length_over_thickness=24.)
    top, bottom, column, brace, wall, zone, link = table.member_rows(design, _actions(3, 2), {0: 0, 1: 1, 2: 2})
    assert brace["connection_kN"] == 14834. and column["connection_kN"] is None
    assert (wall["wall_length_mm"], wall["wall_length_over_thickness"]) == (12000., 24.) and column["wall_length_mm"] is None
    assert link["wall_length_mm"] is None and link["part"] == "Above opening"            # the beam is only the part above the door


def test_slabs_joints_and_dampers_are_in_the_same_table():
    design = _design()
    strip = dict(M_kNm_m=20., d_mm=105., needed_mm2_m=480., bar_mm=10., spacing_mm=150., provided_mm2_m=523.6)
    design["slabs"] = [dict(slab="S1", z_m=3.8, lx_m=6., ly_m=6., thickness_mm=140., fck_MPa=45., case=7, load_kN_m2=14., strips={"short top": strip, "long bottom": strip},
                            shear_kN_m=38., bending_use=.92, shear_use=.4, use=.95, reason="")]
    design["joints"] = [dict(node=55, direction="X", z_m=3.8, joint_shear_kN=3000., joint_strength_kN=6000., joint_steel_needed_mm2=900., joint_steel_provided_mm2=1800.,
                             column_moment_kNm=9000., beam_moment_kNm=5000., ratio=1.8, needed=1.2, strong_column="PASS", joint_shear="PASS"),
                        dict(node=56, direction="Y", z_m=3.8, joint_shear_kN=3000., joint_strength_kN=6000., joint_steel_needed_mm2=2000., joint_steel_provided_mm2=1800.,
                             column_moment_kNm=5000., beam_moment_kNm=5000., ratio=1., needed=1.2, strong_column="FAIL", joint_shear="FAIL")]
    design["dampers"] = [dict(axis="X", storey=13, legs=8, Cd=5200., alpha=.4, design_force_kN=2400., use=.8, reason="", demand_from="Nonlinear run, Kobe XY ULS")]
    rows = [r for r in table.member_rows(design, _actions(3, 2), {0: 0, 1: 1, 2: 2}) if r["group"] in ("Slab", "Beam-column joint", "Viscous damper")]
    top, bottom, good, bad, damper = rows
    assert (top["part"], top["bars"], top["steel_needed_mm2"], top["clear_cover_mm"]) == ("Short span top, per m", "T10 at 150", 480., 20.)
    assert top["steel_pct"] == pytest.approx(.374, abs=1e-3) and top["steel_min_pct"] == .12 and top["use"] == .95 and top["M_major_kNm"] == 20.
    assert good["result"] == "PASS" and good["use"] == pytest.approx(1.2 / 1.8) and good["V_design_kN"] == 3000.
    assert bad["result"] == "FAIL" and bad["reason"] == "STRONG_COLUMN;JOINT_SHEAR"
    assert damper["P_compression_kN"] == damper["P_tension_kN"] == 2400. and damper["result"] == "PASS" and "8 legs" in damper["part"]
    assert all(r["clause"] for r in rows)
