"""Task 10 (plan 2): checks added after reading IS 456:2000 (L069), IS 1786:2008 (L077), IS 13920:2016 (L078) and the
eurocodeapplied.com EC2 table printout (L079).

Expected values are hand calculations from the codes' own formulas (stress-block integration, strain compatibility, the
printed design-aid formulas, pi d^2/4 bar areas), cross-checks between two codes, or calls of the repo's existing functions
(concrete_grade, definitions, NBC 105:2025 Annex A helpers); never a restatement of the registered number alone.
Each test names the plausible wrong implementation (or transcription) it rejects. NBC 105:2025 governs; nothing here is a model default.
"""
from __future__ import annotations

import math

import pytest

from components.nbc105 import annex_a_rc_detailing as nbc
from components.sections import concrete_grade as cg
from components.sections import definitions as defs
from components.sections import verified_source_values as vsv

_I = "is456_2000."
_S = "is1786_2008."
_D = "is13920_2016."
_E = "ec2_applied."
_GRADES = ("fe415", "fe415d", "fe500", "fe500d", "fe550", "fe550d", "fe600")
_CLASSES = ("C12_15", "C16_20", "C20_25", "C25_30", "C30_37", "C35_45", "C40_50", "C45_55", "C50_60",
            "C55_67", "C60_75", "C70_85", "C80_95", "C90_105")


def _v(k, unit=None):
    return vsv.value(k, unit)


def _stress_block(eps0, epscu):
    """IS 456 Fig. 21 parabola-rectangle (unit peak): area/xu and centroid depth/xu by numerical integration."""
    n = 20000
    area = mom = 0.0
    for i in range(n):
        y = (i + 0.5) / n  # depth from the extreme fibre, as a fraction of xu
        eps = epscu * (1.0 - y)  # linear strain, zero at the neutral axis
        s = 1.0 if eps >= eps0 else (2.0 * eps / eps0 - (eps / eps0) ** 2)
        area += s / n
        mom += s * y / n
    return area, mom / area


# --------------------------------------------------------------------------- provenance and scope
class TestProvenance:
    def test_classes_sources_and_not_nbc(self):
        # Wrong implementation caught: an Indian-standard value filed as plain DIRECT_PUBLISHED / NBC, or the web table filed as a code clause.
        for pre, src in ((_I, "L069"), (_S, "L077"), (_D, "L078")):
            ks = vsv.keys(pre)
            assert len(ks) > 30
            for k in ks:
                v = vsv.get(k)
                assert v.source == src
                assert v.meaning.startswith("SUPPLEMENTARY_NOT_NBC "), k
        for k in vsv.keys(_E):
            v = vsv.get(k)
            assert v.source == "L079"
            assert v.meaning.startswith("SECONDARY_REFERENCE_ONLY"), k
            assert "CODE_SPECIFIED" not in v.meaning.split(":")[0]

    def test_editions_named_and_not_mixed(self):
        # Wrong implementation caught: IS 13920:2016 values relabelled as the index's 1993 edition, or IS 456 without its amendment state.
        for k in vsv.keys(_D):
            assert "IS 13920:2016" in vsv.get(k).locator
        assert "1993" not in "".join(vsv.get(k).locator for k in vsv.keys(_D) if not k.startswith(_D + "identity"))
        assert _v(_D + "identity.index_row_1993") == 1993.0
        assert all("Amd" in vsv.get(k).locator or "reprint" in vsv.get(k).locator for k in vsv.keys(_I))

    def test_production_defaults_unchanged(self):
        # Wrong implementation caught: reading the codes silently switched the ASSUMED cylinder factor, eps_c0 or the IS Ec formula.
        p = cg.grade_properties("M30")
        assert cg.CYLINDER_FACTOR == 0.8 and cg.EPS_C0 == -0.002
        assert p["fc_cylinder_mpa"] == pytest.approx(24.0)
        assert p["fctm_mpa"] == pytest.approx(0.3 * 24.0 ** (2.0 / 3.0))


# --------------------------------------------------------------------------- L069 IS 456:2000
class TestIS456:
    def test_modulus_through_existing_functions(self):
        # Cl. 6.2.3.1 on the CUBE strength. Wrong implementation caught: 5000 sqrt of the 0.8 cylinder (24494.9 at M30) or ACI 4700 sqrt(f'c).
        hand = 5000.0 * math.sqrt(30.0)  # 27386.13
        assert _v(_I + "cl6_2_3_1.Ec_coeff") * math.sqrt(30.0) == pytest.approx(hand)
        assert defs.concrete_elastic_properties(30.0)["Ec_MPa"] == pytest.approx(hand)
        assert cg.grade_properties("M30")["Ec_mpa"] == pytest.approx(hand)
        assert abs(hand - 5000.0 * math.sqrt(24.0)) > 2800.0

    def test_flexural_strength_is_a_different_quantity_from_repo_ft(self):
        # Cl. 6.2.2: fcr = 0.7 sqrt(30) = 3.834 MPa; repo ft = 0.3 x 24^(2/3) = 2.496 MPa. Wrong implementation caught: treating them as one value.
        fcr = _v(_I + "cl6_2_2.fcr_coeff") * math.sqrt(30.0)
        assert fcr == pytest.approx(3.8341, abs=1e-4)
        assert cg.grade_properties("M30")["fctm_mpa"] == pytest.approx(2.4961, abs=1e-4)
        assert vsv.get(_I + "discrepancy.flexural_vs_repo_fctm").meaning.split(":")[0].endswith("DOCUMENTED_DISCREPANCY")

    def test_stress_block_constants_from_fig21(self):
        # Integrate Fig. 21 with 0.67/1.5 peak: area 0.3615 -> printed 0.36; centroid 0.4160 -> printed 0.42 (IS 13920 Annex A carries 0.416).
        # Wrong implementation caught: a rectangular block (0.446, 0.5) or eps_c0 and eps_cu swapped.
        a, c = _stress_block(_v(_I + "cl38_1.eps_c0"), _v(_I + "cl38_1.eps_cu"))
        peak = _v(_I + "cl38_1.strength_factor") / _v(_I + "cl38_1.gamma_m_concrete")
        assert round(peak * a, 2) == _v(_I + "cl38_1.block_area")
        assert round(c, 2) == _v(_I + "cl38_1.block_centroid")
        assert round(c, 3) == _v(_D + "annexA.c_0416")
        assert _stress_block(_v(_I + "cl38_1.eps_cu"), _v(_I + "cl38_1.eps_c0"))[1] != pytest.approx(c, abs=0.01)

    @pytest.mark.parametrize("fy", (250, 415, 500))
    def test_xu_max_by_strain_compatibility(self, fy):
        # xu,max/d = 0.0035 / (0.0035 + fy/(1.15 Es) + 0.002). Wrong implementation caught: dropping the 0.002 (gives 0.76 at fy 250) or Es 2e6.
        es = _v(_I + "cl5_6_3.Es")
        assert es == 200000.0
        eps = _v(_I + "cl38_1.eps_cu")
        x = eps / (eps + fy / (_v(_I + "cl38_1.gamma_m_steel") * es) + _v(_I + "cl38_1.steel_extra_strain"))
        assert round(x, 2) == _v(_I + f"cl38_1.xu_max_d.fy{fy}")

    def test_axial_strain_rule_continuity(self):
        # Cl. 39.1(b): 0.0035 - 0.75 eps_min equals 0.002 when the section is uniformly compressed at eps_min = 0.002.
        # Wrong implementation caught: factor 0.5 or 1.0 (gives 0.0025 / 0.0015).
        e = _v(_I + "cl39_1.eps_axial")
        assert _v(_I + "cl38_1.eps_cu") - _v(_I + "cl39_1.eps_min_factor") * e == pytest.approx(e)

    def test_table2_amendment_supersedes_body(self):
        # Wrong transcription caught: keeping the reprint body's M55 note as current.
        assert _v(_I + "table2_amd4.note2_limit") == 60.0 > _v(_I + "discrepancy.table2_body_vs_amd4") == 55.0
        assert _v(_I + "table2_amd4.max_grade") == 100.0

    def test_column_limits_contrast_nbc_annex(self):
        # IS 456 26.5.3.1 0.8-6 percent; NBC 105:2025 Annex A 4.2.2 (governing, existing helper) 1-4 percent.
        # Wrong implementation caught: the NBC helper silently aligned with IS 456 (a 0.9 percent column would pass it).
        assert (_v(_I + "cl26_5_3_1.col_min"), _v(_I + "cl26_5_3_1.col_max")) == (0.008, 0.06)
        n = 8
        db = math.sqrt(0.009 * 600 * 600 / n / (math.pi / 4.0))  # 0.9 percent of a 600 x 600 column
        r = nbc.rc_column_confinement_requirement(width_mm=600, depth_mm=600, clear_length_mm=3000, cover_mm=40,
                                                  longitudinal_bar_diameter_mm=db, longitudinal_bar_count=n, hoop_diameter_mm=10,
                                                  hoop_spacing_mm=100, leg_spacing_mm=200, fck_mpa=30, fy_hoop_mpa=500)
        assert r["longitudinal_ratio"] == pytest.approx(0.009)
        assert r["checks"]["rho_between_0.01_and_0.04"] is False


# --------------------------------------------------------------------------- L077 IS 1786:2008
class TestIS1786:
    @pytest.mark.parametrize("d", (8, 10, 12, 16, 20, 25, 28, 32, 36, 40))
    def test_table1_areas_and_mass_density(self, d):
        # Printed areas are within 0.1 percent of pi d^2/4 (the last digit follows neither pi nor 22/7 consistently: 16 mm 201.2, 28 mm 615.8).
        # Wrong transcription caught: a transposed or shifted digit (e.g. 419.1 for 491.1, 80.46 for 804.6).
        a = _v(_S + f"t1.d{d}.area", "mm2")
        assert a == pytest.approx(math.pi / 4.0 * d * d, rel=1e-3)
        # nominal mass = area x 0.00785 kg/mm2 per m (printed to 3 significant figures)
        m = a * _v(_S + "cl3_6.density") * 1e-6
        assert _v(_S + f"t1.d{d}.mass") == pytest.approx(m, rel=0.004)

    def test_table3_d_grades_more_ductile_and_floors_not_below_ratio_rule(self):
        # Wrong transcription caught: D and non-D columns swapped, or a 'not less than' floor below fy x (1 + excess).
        # (An inequality only; exact floors are locked in TestTranscriptionLocks.)
        for base in ("fe415", "fe500", "fe550"):
            assert _v(_S + f"t3.{base}d.fy_min") == _v(_S + f"t3.{base}.fy_min")
            assert _v(_S + f"t3.{base}d.elong_min") > _v(_S + f"t3.{base}.elong_min")
            assert _v(_S + f"t3.{base}d.ts_excess") > _v(_S + f"t3.{base}.ts_excess")
            assert f"{_S}t3.{base}d.agt_min" in vsv.keys(_S) and f"{_S}t3.{base}.agt_min" not in vsv.keys(_S)
        for g in _GRADES:
            assert _v(_S + f"t3.{g}.ts_min") >= _v(_S + f"t3.{g}.fy_min") * (1.0 + _v(_S + f"t3.{g}.ts_excess"))

    def test_is13920_amd2_steel_rule_against_is1786_grades(self):
        # IS 13920 Amd 2 5.3.1: elongation >= 14.5 percent and grade 415/500/550. Hand-derived admissible set.
        # Wrong implementation caught: Fe 500 (12 percent) admitted, or Fe 600 admitted on elongation alone.
        lim = _v(_D + "amd2.cl5_3_1.elong_min")
        ok = {g for g in _GRADES if _v(_S + f"t3.{g}.elong_min") >= lim - 1e-12 and _v(_S + f"t3.{g}.fy_min") in (415.0, 500.0, 550.0)}
        assert ok == {"fe415", "fe415d", "fe500d", "fe550d"}
        assert _v(_D + "discrepancy.fe500_elongation") == _v(_S + "t3.fe500.elong_min")
        # IS 1786's own strength-ratio floors are all below IS 13920's 1.15: the seismic rule is stricter for every grade
        assert all(1.0 + _v(_S + f"t3.{g}.ts_excess") < _v(_D + "amd2.cl5_3_1.ts_over_proof_min") for g in _GRADES)
        assert _v(_D + "amd2.cl5_3_1.ts_over_proof_min") < _v(_D + "amd2.cl5_3_1.ts_over_proof_max")


# --------------------------------------------------------------------------- L078 IS 13920:2016 vs NBC 105:2025 Annex A helpers
class TestIS13920:
    def test_rectangular_ash_matches_nbc_annex_helper(self):
        # Hand: 600 x 600, cover 40, sv 100, h 300, fck 30, fy 500: Ag/Ak - 1 = 360000/270400 - 1 = 0.33136;
        # max(0.18 x 100 x 300 x 0.06 x 0.33136 = 107.37, 0.05 x 100 x 300 x 0.06 = 90) = 107.37 mm2.
        # Wrong implementation caught: the 0.09/0.024 circular constants (53.7 / 43.2) or Ak to the bar centre line.
        hand = max(0.18 * 100 * 300 * (30 / 500) * (360000 / 270400 - 1), 0.05 * 100 * 300 * 30 / 500)
        assert hand == pytest.approx(107.37, abs=0.01)
        c1, c2, hmax = _v(_D + "cl8_1.ash_rect_c1"), _v(_D + "cl8_1.ash_rect_c2"), _v(_D + "cl8_1.h_max", "mm")
        mine = max(c1 * 100 * hmax * 0.06 * (360000 / 270400 - 1), c2 * 100 * hmax * 0.06)
        r = nbc.rc_column_confinement_requirement(width_mm=600, depth_mm=600, clear_length_mm=3000, cover_mm=40,
                                                  longitudinal_bar_diameter_mm=20, longitudinal_bar_count=12, hoop_diameter_mm=10,
                                                  hoop_spacing_mm=100, leg_spacing_mm=200, fck_mpa=30, fy_hoop_mpa=500)
        assert mine == pytest.approx(hand) and r["ash_required_mm2"] == pytest.approx(hand)
        assert r["lo_mm"] == max(600, 3000 * _v(_D + "cl8_1.lo_span_fraction"), _v(_D + "cl8_1.lo_min", "mm"))

    def test_confinement_spacing_differs_from_nbc(self):
        # db 12: NBC Annex A min(600/4, 8 x 12, 100) = 96 mm; IS 13920 Amd 1 6 x 12 = 72 mm. Documented, NBC governs.
        # Wrong implementation caught: the NBC helper changed to the IS 6 db rule.
        r = nbc.rc_column_confinement_requirement(width_mm=600, depth_mm=600, clear_length_mm=3000, cover_mm=40,
                                                  longitudinal_bar_diameter_mm=12, longitudinal_bar_count=12, hoop_diameter_mm=10,
                                                  hoop_spacing_mm=100, leg_spacing_mm=200, fck_mpa=30, fy_hoop_mpa=500)
        assert r["special_spacing_limit_mm"] == pytest.approx(96.0)
        assert _v(_D + "amd1.cl7_6_1.spacing_db") * 12 == pytest.approx(72.0)
        assert _v(_D + "discrepancy.nbc_spacing") == 8.0

    def test_boundary_and_wall_minima_agree_with_nbc_helpers(self):
        # Same printed limits in IS 13920 10.1/10.4 and NBC Annex A 5.1/5.3. Wrong implementation caught: 0.15 used as the trigger, or Lw/4 spacing.
        b = nbc.rc_wall_boundary_element_requirement(fck_mpa=40, extreme_compression_mpa=7.9, wall_length_mm=12000, longitudinal_ratio=0.01)
        assert b["stress_trigger_mpa"] == pytest.approx(_v(_D + "cl10_4_1.trigger") * 40)
        assert b["discontinuation_stress_below_mpa"] == pytest.approx(_v(_D + "cl10_4_1.discontinue") * 40)
        assert b["boundary_required"] is False  # 7.9 < 8.0
        assert b["practical_ratio_upper"] == _v(_D + "cl10_4_3.rho_practical")
        w = nbc.rc_wall_detailing_minima(thickness_mm=600, wall_length_mm=12000, coupled=False, fck_mpa=40, shear_stress_mpa=1.0,
                                         horizontal_ratio=0.0025, vertical_ratio=0.0025, bar_diameter_mm=25, bar_spacing_mm=200,
                                         reinforcement_curtains=2)
        assert w["max_bar_spacing_mm"] == min(12000 / 5, 3 * 600, _v(_D + "cl10_1_9.spacing_max", "mm"))
        assert w["min_horizontal_ratio"] == _v(_D + "t1.rho_h_min")
        assert w["two_curtains_required"] is True and 600 >= _v(_D + "cl10_1_7.two_curtain_t", "mm")
        assert w["max_bar_diameter_mm"] == pytest.approx(600 * _v(_D + "cl10_1_8.bar_dia_over_t"))

    def test_table1_squat_row_and_class_limit_continuity(self):
        # Row (i) squat wall (Amd 1 reads Lw): (rho_v)min = 0.0025 + 0.5 (1 - hw/Lw)(rho_h - 0.0025).
        # Hand: hw/Lw = 0.5, rho_h = 0.004 -> 0.0025 + 0.5 x 0.5 x 0.0015 = 0.002875.
        # Wrong implementation caught: squat factor 0.7 (0.003025), or the uncorrected 'tw' print (1 - hw/tw) which, for tw/Lw = 0.05
        # (hw/tw = 10), gives 0.0025 + 0.5 x (-9) x 0.0015 = -0.00425.
        f = _v(_D + "t1.squat_rho_v_factor")
        base = _v(_D + "t1.rho_h_min")
        assert base + f * (1.0 - 0.5) * (0.004 - base) == pytest.approx(0.002875, abs=1e-12)
        hw_over_tw = 0.5 / 0.05
        assert base + f * (1.0 - hw_over_tw) * (0.004 - base) == pytest.approx(-0.00425, abs=1e-12)
        # at hw/Lw = 1 row (i) meets the intermediate-wall web minimum whatever rho_h is (continuity of the classes)
        for rho_h in (0.003, 0.006):
            assert base + f * (1.0 - 1.0) * (rho_h - base) == pytest.approx(_v(_D + "t1.rho_v_web_min"))
        # 600 mm x 12 m wall: (rho_v,net)min = 0.0025 + 0.01375 x 0.05 = 0.0031875 (illustrative arithmetic, not a project check)
        assert base + _v(_D + "t1.rho_v_net_coeff") * 0.6 / 12.0 == pytest.approx(0.0031875)

    def test_coupling_beam_trigger_matches_nbc(self):
        # tau_ve > 0.1 sqrt(fck) Ls/D: fck 36, Ls 1500, D 750 -> 1.2 MPa. Wrong implementation caught: sqrt dropped (7.2 MPa).
        lim = _v(_D + "cl10_5_2.coupling_coeff") * math.sqrt(36) * 1500 / 750
        assert lim == pytest.approx(1.2)
        assert nbc.coupling_beam_diagonal_required(shear_stress_mpa=1.21, fck_mpa=36, clear_span_mm=1500, depth_mm=750) is True
        assert nbc.coupling_beam_diagonal_required(shear_stress_mpa=1.19, fck_mpa=36, clear_span_mm=1500, depth_mm=750) is False

    def test_annex_a_balanced_depth(self):
        # Annex A xu*/Lw = 0.0035 / (0.0035 + 0.002 + 0.87 fy/Es); with IS 456 Es and fy 500 equals the IS 456 limiting 0.46 (same strain basis).
        # Wrong implementation caught: omitting the 0.002 offset (0.617).
        x = _v(_D + "annexA.eps_cu") / (_v(_D + "annexA.eps_cu") + 0.002 + 0.87 * 500 / _v(_I + "cl5_6_3.Es"))
        assert round(x, 2) == _v(_I + "cl38_1.xu_max_d.fy500")


# --------------------------------------------------------------------------- L079 eurocodeapplied.com table (secondary)
class TestEC2AppliedTable:
    @pytest.mark.parametrize("cls", _CLASSES)
    def test_every_cell_follows_the_printed_formulas(self, cls):
        # Hand recomputation with the page's own formulas (EN 1992-1-1:2004 forms).
        # Wrong implementation caught: the 2023 forms (Ecm = 9500 fcm^(1/3), fctm = 1.1 fck^(1/3) above C50) or gamma_c 1.15.
        p = _E + cls + "."
        fck = _v(p + "fck")
        fcm = fck + _v(_E + "fcm_offset")
        assert _v(p + "fcm") == fcm
        fctm = (_v(_E + "fctm_coeff_le_C50") * fck ** (2.0 / 3.0) if fck <= 50 else _v(_E + "fctm_ln_coeff_gt_C50") * math.log(1.0 + fcm / 10.0))
        assert _v(p + "fctm") == pytest.approx(round(fctm, 2), abs=0.0051)
        ecm = _v(_E + "Ecm_coeff") * (fcm / 10.0) ** _v(_E + "Ecm_exponent")
        assert _v(p + "Ecm") == pytest.approx(ecm, abs=1.0)
        if cls == "C30_37":  # the 2023 form (L068, kE 9500) gives 31938 MPa: the page is the 2004 edition
            assert abs(vsv.en2023_ecm(fck) - _v(p + "Ecm")) > 800.0
        g = _v(_E + "gamma_c")
        assert _v(p + "fcd_acc100") == pytest.approx(fck / g, abs=0.0051)
        assert _v(p + "fcd_acc085") == pytest.approx(0.85 * fck / g, abs=0.0051)
        assert _v(p + "fctd") == pytest.approx(_v(_E + "fctk005_factor") * fctm / g, abs=0.0051)
        fyk = _v(_E + "fyk_input")
        rmin = max(_v(_E + "rho_min_coeff") * fctm / fyk, _v(_E + "rho_min_floor"))
        assert _v(p + "rho_min") == pytest.approx(rmin, abs=0.0000051)
        assert _v(p + "rho_w_min") == pytest.approx(_v(_E + "rho_w_min_coeff") * math.sqrt(fck) / fyk, abs=0.0000051)

    def test_repo_secondary_class_table_matches_and_cylinder_factor_in_range(self):
        # concrete_grade.EN1992_CLASSES was typed from secondary tables; it agrees cell by cell with L079.
        # The ASSUMED 0.8 cylinder/cube factor lies inside the C20/25-C50/60 ratio range 0.78-0.83 (cross-check, not a verification).
        for name, (cyl, cube, ft) in cg.EN1992_CLASSES.items():
            p = _E + name.replace("/", "_") + "."
            assert (_v(p + "fck"), _v(p + "fck_cube"), _v(p + "fctm")) == (cyl, cube, ft)
        ratios = [_v(_E + c + ".fck") / _v(_E + c + ".fck_cube") for c in ("C20_25", "C25_30", "C30_37", "C35_45", "C40_50", "C45_55", "C50_60")]
        assert min(ratios) == pytest.approx(0.7778, abs=1e-4) and max(ratios) == pytest.approx(0.8333, abs=1e-4)
        assert min(ratios) < cg.CYLINDER_FACTOR < max(ratios)

    def test_no_peak_strain_from_this_source(self):
        # The printout and page print no eps_c1/eps_cu rows; the repo's 0.7 fcm^0.31 stays unverified by L079.
        # Wrong implementation caught: an eps_c1 key fabricated under L079.
        assert not [k for k in vsv.keys(_E) if "eps" in k]
        assert vsv.get(_E + "identity.not_primary_table").value == 1.0


# --------------------------------------------------------------------------- transcription locks (review minor 1)
class TestTranscriptionLocks:
    """Registry/transcription guard (no code path): an independent re-transcription from the PDFs (IS 456 PDF pp. 17, 48-49;
    IS 13920 printed pp. 8, 11-12, 16 and Amd 2; IS 1786 Table 3 image) compared with printed_value. Catches a mistyped
    registry number (e.g. As_min 0.65, joint 1.2, Fe 550 floor 595); cannot catch a mistake repeated in both transcriptions."""

    LOCKS = {
        _I + "cl26_5_1_1.As_min_coeff": 0.85, _I + "cl6_2_5_1.creep_7d": 2.2, _I + "cl6_2_5_1.creep_28d": 1.6, _I + "cl6_2_5_1.creep_1yr": 1.1,
        _I + "cl26_5_1_6.Asv_coeff": 0.4, _I + "cl6_2_4_1.shrinkage": 0.0003,
        _D + "amd2.cl9_1_1.joint_4faces": 1.5, _D + "amd2.cl9_1_1.joint_3faces": 1.2, _D + "amd2.cl9_1_1.joint_other": 1.0,
        _D + "cl7_2_1.strong_column_ratio": 1.4, _D + "cl8_1.ash_circ_c1": 0.09, _D + "cl8_1.ash_circ_c2": 0.024, _D + "cl10_4_4.ash_coeff": 0.05,
        _D + "cl10_5_2.asd_coeff": 1.74, _D + "cl10_7.cj_coeff": 0.92, _D + "cl6_2_1.rho_min_coeff": 0.24, _D + "cl6_2_2.rho_max": 0.025,
        _S + "t3.fe415.ts_min": 485.0, _S + "t3.fe415d.ts_min": 500.0, _S + "t3.fe500.ts_min": 545.0, _S + "t3.fe500d.ts_min": 565.0,
        _S + "t3.fe550.ts_min": 585.0, _S + "t3.fe550d.ts_min": 600.0, _S + "t3.fe600.ts_min": 660.0,
    }

    def test_printed_values(self):
        for k, printed in self.LOCKS.items():
            assert vsv.get(k).printed_value == printed, k

    def test_ratios_derived_from_locked_values(self):
        # 0.85/fy at fy 415 = 0.2048 percent; joint strengths fall 1.5 > 1.2 > 1.0 with fewer confining faces;
        # circular Ash floor/ratio rule meet at Ag/Ak = 1 + 0.024/0.09 = 1.2667 (wrong constants move the crossover).
        assert _v(_I + "cl26_5_1_1.As_min_coeff") / 415.0 == pytest.approx(0.0020482, abs=1e-7)
        assert 1.0 + _v(_D + "cl8_1.ash_circ_c2") / _v(_D + "cl8_1.ash_circ_c1") == pytest.approx(1.266667, abs=1e-6)
        assert 1.0 + _v(_D + "cl8_1.ash_rect_c2") / _v(_D + "cl8_1.ash_rect_c1") == pytest.approx(1.277778, abs=1e-6)


# --------------------------------------------------------------------------- WebFetch-only cells (review Important 2)
class TestWebFetchOnlyCells:
    _HIGH = ("C55_67", "C60_75", "C70_85", "C80_95", "C90_105")

    def test_webfetch_cells_flagged_in_register(self):
        # Wrong implementation caught: a WebFetch-only cell presented as verbatim page text in VERIFIED_SOURCE_VALUES.
        for cls in _CLASSES:
            for n in ("rho_min", "rho_w_min"):
                assert "MODEL SUMMARY" in vsv.get(f"{_E}{cls}.{n}").locator
        for cls in self._HIGH:
            for n in ("fck", "fck_cube", "fcm", "fctm", "Ecm", "fcd_acc100", "fcd_acc085", "fctd"):
                assert "MODEL SUMMARY" in vsv.get(f"{_E}{cls}.{n}").locator
        for cls in _CLASSES[:9]:
            assert "MODEL SUMMARY" not in vsv.get(f"{_E}{cls}.fck").locator

    @pytest.mark.parametrize("cls", _HIGH)
    def test_high_class_cube_strengths_against_fib_table_513(self, cls):
        # The five C55-C90 cube strengths are not formula-derivable. Cross-check against fib MC2010 Table 5.1-3 (L066, primary, same class names)
        # and assert the register marks them as not verified against EN 1992-1-1:2004. Wrong value caught: e.g. C70 cube 88.
        g = cls.split("_")[0]
        assert _v(f"{_E}{cls}.fck_cube") == _v(f"fib2010.t513.{g}.fck_cube")
        m = vsv.get(f"{_E}{cls}.fck_cube").meaning
        assert "NOT verbatim" in m and "not verified against EN 1992-1-1:2004" in m
