"""L066 fib Model Code 2010 (final text): Sec. 5.1 tables and equations, Sec. 7.2.3.1 design relations and confinement,
Sec. 7.4.3.4 cyclic strain and plastic hinge relations. Also guards that L101/L102/L103/L067/L084 register nothing.

Each test names the plausible wrong implementation it catches. Expected values are hand-computed from the printed equations
or transcribed from the printed tables (PDF pages viewed as images; see engineering/agent_edits/20261205_L066_fib_model_code_2010.md).
[REF docs/source/components/sections/fib_mc2010_concrete.py.md]"""
import math

import pytest

from components.sections import fib_mc2010_concrete as fib
from components.sections import verified_source_values as vsv

GRADES = fib.GRADES

# Table 5.1-8 transcribed independently from the page image of L066 p. 83 (PDF p. 117): Eci, Ec1 [GPa], eps_c1, eps_c,lim [per mille], k
T518_PRINTED = {
    "Eci": [27.1, 28.8, 30.3, 32.0, 33.6, 35.0, 36.3, 37.5, 38.6, 39.7, 40.7, 42.6, 44.4, 46.0, 47.5, 48.9, 50.3],
    "Ec1": [11.1, 12.2, 13.3, 14.9, 16.5, 18.2, 20.0, 21.6, 23.2, 24.7, 26.2, 28.9, 31.4, 33.8, 36.0, 39.3, 42.7],
    "eps_c1": [1.9, 2.0, 2.1, 2.2, 2.3, 2.3, 2.4, 2.5, 2.6, 2.6, 2.7, 2.7, 2.8, 2.9, 3.0, 3.0, 3.0],
    "eps_c_lim": [3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 3.4, 3.4, 3.3, 3.2, 3.1, 3.0, 3.0, 3.0, 3.0],
    "k": [2.44, 2.36, 2.28, 2.15, 2.04, 1.92, 1.82, 1.74, 1.66, 1.61, 1.55, 1.47, 1.41, 1.36, 1.32, 1.24, 1.18],
}


class TestExistingKeysAgainstPrintedTable:
    def test_all_102_table_5_1_8_entries_equal_the_page_image(self):
        """Catches a transcription slip in the existing fib2010.t518.* keys (e.g. C50 eps_c1 entered as the Table 7.2-1 value 2.5)."""
        for i, g in enumerate(GRADES):
            for fld, vals in T518_PRINTED.items():
                assert vsv.get(f"fib2010.t518.{g}.{fld}").printed_value == pytest.approx(vals[i]), (g, fld)

    def test_scalar_keys_equal_printed_text(self):
        """Ec0 21.5e3 MPa, df 8 MPa, Table 5.1-6 aE factors, Eq. 5.1-3 coefficients (p. 77, 81)."""
        printed = {"Ec0": 21500.0, "delta_f": 8.0, "aE.basalt_dense_limestone": 1.2, "aE.quartzite": 1.0, "aE.limestone": 0.9,
                   "aE.sandstone": 0.7, "fctm.coeff_le_C50": 0.3, "fctm.coeff_gt_C50": 2.12, "fctm.log_factor": 0.1,
                   "fctm.class_limit": 50.0, "lightweight.rho_ref": 2200.0}
        for k, v in printed.items():
            assert vsv.get("fib2010." + k).printed_value == v, k


class TestTable513CubeRatios:
    def test_cube_ratios_for_m30_and_m45(self):
        """Wrong implementation caught: a constant 0.8 cube-to-cylinder ratio. Table 5.1-3 pairs C25 with cube 30 (0.833) and
        C35 with cube 45 (0.778); the C20 to C50 range is 0.778 to 0.833."""
        r = fib.implied_cylinder_ratios()
        assert r["C25"] == pytest.approx(25 / 30) and r["C35"] == pytest.approx(35 / 45)
        assert fib.grade_for_cube(30.0) == "C25" and fib.grade_for_cube(45.0) == "C35"
        band = [r[g] for g in ("C20", "C25", "C30", "C35", "C40", "C45", "C50")]
        assert min(band) == pytest.approx(0.7778, abs=1e-4) and max(band) == pytest.approx(0.8333, abs=1e-4)
        with pytest.raises(ValueError):
            fib.grade_for_cube(33.0)


class TestTensileStrength:
    def test_table_5_1_5_reproduced_by_eqs_5_1_3_to_5_1_5(self):
        """Wrong implementation caught: Eq. 5.1-3a used above C50 (C60 would give 4.6, printed 4.4) or EN 1992-1-1:2023
        1.1 fck^(1/3) above C50 (C60: 4.33, C120: 5.43 against printed 5.6). Tolerance: printed rounding of a rounded fctm (0.06)."""
        for g in GRADES:
            fck = vsv.value(f"fib2010.t518.{g}.fck")
            p = fib.table_5_1_5()[g]
            assert fib.fctm(fck) == pytest.approx(p["fctm"], abs=0.051), g
            assert fib.fctk_min(fck) == pytest.approx(p["fctk_min"], abs=0.06), g
            if g != "C45":
                assert fib.fctk_max(fck) == pytest.approx(p["fctk_max"], abs=0.06), g
        # documented discrepancy: printed 4.8 at C45, Eq. 5.1-5 gives 4.93
        assert fib.fctk_max(45.0) == pytest.approx(1.3 * 0.3 * 45 ** (2 / 3))
        assert vsv.value("fib2010.discrepancy.t515_C45_fctk_max") == 4.8


class TestFractureEnergyAndTension:
    def test_eq_5_1_9_uses_fcm(self):
        """Wrong implementation caught: GF = 73 fck^0.18 (C30: 134.4 N/m instead of 140.5)."""
        assert fib.fracture_energy(38.0) == pytest.approx(73.0 * 38.0 ** 0.18)
        assert fib.fracture_energy(38.0) == pytest.approx(140.50, abs=0.01)
        assert fib.grade_fracture_energy("C30") == pytest.approx(140.50, abs=0.01)

    def test_uncracked_bilinear_eqs_5_1_29_30(self):
        """Wrong implementation caught: a single linear branch to fctm (no change of slope at 0.9 fctm)."""
        fctm, eci = 2.9, 33600.0
        e09 = 0.9 * fctm / eci
        assert fib.tension_stress(e09, fctm, eci) == pytest.approx(0.9 * fctm)
        assert fib.tension_stress(0.5 * e09, fctm, eci) == pytest.approx(0.45 * fctm)
        assert fib.tension_stress(0.00015, fctm, eci) == pytest.approx(fctm)
        mid = 0.5 * (e09 + 0.00015)
        assert fib.tension_stress(mid, fctm, eci) == pytest.approx(0.95 * fctm)
        assert fib.tension_stress(mid, fctm, eci) < eci * mid   # secant drop beyond 0.9 fctm
        with pytest.raises(ValueError):
            fib.tension_stress(0.00016, fctm, eci)

    def test_crack_opening_law_dissipates_gf(self):
        """Wrong implementation caught: GF in N/m used directly as N/mm in w1 = GF/fctm (w1 1000 times too large).
        Area under Eqs. 5.1-31/32 = 0.6 fctm w1 + 0.5 (0.2 fctm)(4 w1) = fctm w1 = GF."""
        fctm, gf = 2.9, 140.50
        w1 = fib.crack_opening_w1(gf, fctm)
        assert w1 == pytest.approx(gf / 1000.0 / fctm)          # mm
        assert fib.crack_opening_wc(gf, fctm) == pytest.approx(5 * w1)
        assert fib.crack_stress(0.0, fctm, gf) == pytest.approx(fctm)
        assert fib.crack_stress(w1, fctm, gf) == pytest.approx(0.2 * fctm)
        assert fib.crack_stress(w1 * (1 + 1e-12), fctm, gf) == pytest.approx(0.2 * fctm)
        assert fib.crack_stress(5 * w1, fctm, gf) == pytest.approx(0.0, abs=1e-12)
        n = 20000
        wc = 5 * w1
        area = sum(fib.crack_stress((i + 0.5) * wc / n, fctm, gf) for i in range(n)) * wc / n   # MPa * mm = N/mm
        assert area * 1000.0 == pytest.approx(gf, rel=1e-6)                                     # N/m
        with pytest.raises(ValueError):
            fib.crack_stress(wc * 1.01, fctm, gf)


class TestReducedModulus:
    def test_alpha_i_and_ec_reproduce_table_5_1_7(self):
        """Wrong implementation caught: alpha_i with fck in place of fcm (C30: 0.868 instead of the printed 0.886),
        or no 1.0 cap (C120 would give 1.29)."""
        for g in GRADES:
            fck = vsv.value(f"fib2010.t518.{g}.fck")
            row = fib.table_5_1_7()[g]
            assert fib.alpha_i(fib.fcm_from_fck(fck)) == pytest.approx(row["alpha_i"], abs=6e-4), g
            assert fib.reduced_modulus(fck) == pytest.approx(row["Ec"], abs=60.0), g    # MPa; printed to 0.1 GPa
        assert fib.alpha_i(128.0) == 1.0
        assert fib.alpha_i(88.0) == pytest.approx(1.0)
        assert vsv.value("fib2010.poisson") == 0.2 and vsv.value("fib2010.poisson_cracked") == 0.0


class TestDesignChapterTable721:
    def test_eps_c1_row_differs_from_table_5_1_8_exactly_at_six_grades(self):
        """Guards the documented L066 internal discrepancy: a 'fix' that copies Table 5.1-8 into Table 7.2-1 (or the reverse)
        fails here. Bulletin 65 (L101) Table 5.1-8 prints the same values as L066 Table 5.1-8."""
        differ = [g for g in fib.T721_GRADES
                  if vsv.value(f"fib2010.t721.{g}.eps_c1") != pytest.approx(vsv.value(f"fib2010.t518.{g}.eps_c1"))]
        assert differ == ["C12", "C16", "C45", "C50", "C55", "C60"]
        for g in differ:
            assert vsv.value(f"fib2010.t518.{g}.eps_c1") - vsv.value(f"fib2010.t721.{g}.eps_c1") == pytest.approx(0.0001)

    def test_parabola_rectangle_relations_reproduce_printed_rows_c55_to_c90(self):
        """Wrong implementation caught: EN 1992-1-1:2004 exponent 0.53 dropped, or the (90 - fck)^4 term applied below C50."""
        assert fib.design_eps_c2(30.0) == pytest.approx(0.002) and fib.design_eps_cu2(30.0) == pytest.approx(0.0035)
        assert fib.design_n(30.0) == 2.0 and fib.design_eps_c3(30.0) == pytest.approx(0.00175)
        for g in ("C55", "C60", "C70", "C80", "C90"):
            fck = vsv.value(f"fib2010.t518.{g}.fck")
            assert fib.design_eps_c2(fck) * 1000 == pytest.approx(vsv.value(f"fib2010.t721.{g}.eps_c2") * 1000, abs=0.05), g
            assert fib.design_eps_cu2(fck) * 1000 == pytest.approx(vsv.value(f"fib2010.t721.{g}.eps_cu2") * 1000, abs=0.05), g
            assert fib.design_n(fck) == pytest.approx(vsv.value(f"fib2010.t721.{g}.n"), abs=0.05), g
            assert fib.design_eps_c3(fck) * 1000 == pytest.approx(vsv.value(f"fib2010.t721.{g}.eps_c3") * 1000, abs=0.05), g
        # C100 printed row does not follow the relations (documented)
        assert fib.design_n(100.0) == pytest.approx(1.40234)
        assert vsv.value("fib2010.t721.C100.n") == 1.3
        with pytest.raises(ValueError):
            fib.design_eps_cu2(110.0)


class TestConfinedDesignConcrete:
    def test_eqs_7_2_19_to_21(self):
        """Wrong implementation caught: EN 1992-1-1:2004 Eq. 3.24 (1.125 + 2.5 sigma2/fck = 1.375 at 0.1) instead of
        1 + 3.5 (0.1)^0.75 = 1.6224. The 0.2 sigma2/fck term of Eq. 7.2-21 is taken as an absolute strain (the EN 1992-1-1 Eq. 3.27
        reading); the Table 7.2-1 note says its own formulas are in per mille, so the per-mille reading (0.0002 here) is an INTERPRETATION
        choice documented in the guide, not a verified error."""
        r = fib.confined_design_concrete(30.0, 3.0)
        assert r["fck_c"] / 30.0 == pytest.approx(1 + 3.5 * 0.1 ** 0.75)
        assert r["fck_c"] == pytest.approx(48.672, abs=1e-3)
        assert r["eps_c2_c"] == pytest.approx(0.002 * (1 + 5 * 3.5 * 0.1 ** 0.75))
        assert r["eps_cu2_c"] == pytest.approx(0.0035 + 0.02)
        z = fib.confined_design_concrete(30.0, 0.0)
        assert z["fck_c"] == 30.0 and z["eps_c2_c"] == pytest.approx(0.002) and z["eps_cu2_c"] == pytest.approx(0.0035)

    def test_confining_pressure_rectangular_and_circular(self):
        """Wrong implementation caught: the seismic Eq. 7.4-34 (1 - s/2b) terms used in the Sec. 7.2.3.1.6 design pressure."""
        s2 = fib.design_confining_pressure_rect(omega_c=0.2, fcd=20.0, sc=100.0, ac=400.0, bc=500.0, sum_bi2=6 * 20000.0)
        assert s2 == pytest.approx(0.2 * 20.0 * 0.75 * 0.8 * (1 - 20000.0 / 200000.0))
        assert fib.design_confining_pressure_circular(0.2, 20.0, 50.0, 400.0, spiral=True) == pytest.approx(4.0 * 0.875)
        assert fib.design_confining_pressure_circular(0.2, 20.0, 50.0, 400.0, spiral=False) == pytest.approx(4.0 * 0.875 ** 2)


class TestSeismicChapter74:
    def test_cyclic_bar_rupture_strain(self):
        """Wrong implementation caught: monotonic eps_u,k used (factor 1 instead of 3/8)."""
        assert fib.eps_su_cyclic(0.075) == pytest.approx(0.028125)

    def test_confined_core_ultimate_strain_eqs_7_4_31_to_33(self):
        """Wrong implementation caught: the size term dropped, or the Eq. 7.4-32 exponent 3/2 used in Eq. 7.4-33."""
        conf = 0.4 * 0.8 * 0.01 * 500.0 / 40.0
        assert fib.eps_cu2c_cyclic(0.8, 0.01, 500.0, 40.0) == pytest.approx(0.0035 + conf)
        assert fib.eps_cu2c_cyclic(0.8, 0.01, 500.0, 40.0, xo_mm=100.0) == pytest.approx(0.0035 + 0.001 + conf)
        assert fib.eps_cu2c_cyclic(0.8, 0.01, 500.0, 40.0, ho_mm=500.0) == pytest.approx(0.0035 + 0.0004 + conf)
        with pytest.raises(ValueError):
            fib.eps_cu2c_cyclic(0.8, 0.01, 500.0, 40.0, xo_mm=100.0, ho_mm=500.0)

    def test_confinement_effectiveness_eqs_7_4_34_to_36(self):
        """Wrong implementation caught: Mander's clear spacing with the (1 - rho_cc) denominator, or the design-chapter form
        without the factor 2."""
        a = fib.confinement_effectiveness_rect(sh=100.0, bo=400.0, ho=500.0, sum_bi2=6 * 20000.0)
        assert a == pytest.approx((1 - 100 / 800) * (1 - 100 / 1000) * (1 - 20000.0 / 200000.0))
        assert fib.confinement_effectiveness_circular(100.0, 500.0, spiral=False) == pytest.approx(0.9 ** 2)
        assert fib.confinement_effectiveness_circular(100.0, 500.0, spiral=True) == pytest.approx(0.9)

    def test_plastic_hinge_length_eqs_7_4_38_39(self):
        """Wrong implementation caught: the min(9, Ls/h) cap omitted (Ls/h = 20 would give 1.533 h instead of 0.8 h)."""
        assert fib.plastic_hinge_length(0.6, 3.0) == pytest.approx(0.2 * 0.6 * (1 + 5.0 / 3.0))
        assert fib.plastic_hinge_length(0.6, 12.0) == pytest.approx(0.2 * 0.6 * 4.0)
        assert fib.plastic_hinge_length(0.8, 4.0, circular=True) == pytest.approx(0.6 * 0.8 * (1 + 5.0 / 6.0))
        assert vsv.value("fib2010.seismic.gamma_Rd_mechanics") == 2.0


class TestFamilyRegistryScope:
    def test_only_l066_carries_fib_values(self):
        """L101 (Bulletin 65) corroborates L066 and adds no key; L102/L103/L067 (MC2020 contents and slides) print no clause
        equation; L084 (March 2010 draft) is not in the uploads. Catches a value registered against a source that does not print it."""
        srcs = {vsv.get(k).source for k in vsv.keys("")}
        for sid in ("L101", "L102", "L103", "L067", "L084"):
            assert sid not in srcs, sid
        assert all(vsv.get(k).source == "L066" for k in vsv.keys("fib2010."))


class TestTranscriptionLocksTables513And721:
    """Registry/transcription guard (no code path), task 4 review minor 1: an independent transcription of Table 5.1-3 (cube strengths,
    L066 p. 77 / PDF p. 111) and of the Table 7.2-1 eps_cu3 row and C100 column (p. 200 / PDF p. 234, read 2026-12-06 from the text layer,
    which agrees with the reviewer's image check) compared with printed_value. Catches e.g. C30 cube 38, C100 cube 120, C60 eps_cu3 3.9."""

    CUBE = {"C12": 15, "C16": 20, "C20": 25, "C25": 30, "C30": 37, "C35": 45, "C40": 50, "C45": 55, "C50": 60,
            "C55": 67, "C60": 75, "C70": 85, "C80": 95, "C90": 105, "C100": 115, "C110": 130, "C120": 140}
    EPS_CU3 = {"C55": 3.1, "C60": 2.9, "C70": 2.7, "C80": 2.6, "C90": 2.6, "C100": 2.4}
    C100 = {"eps_c1": 3.0, "eps_c2": 2.7, "eps_cu2": 2.7, "n": 1.3, "eps_c3": 2.4}

    def test_table_513_cubes(self):
        for g, c in self.CUBE.items():
            assert vsv.get(f"fib2010.t513.{g}.fck_cube").printed_value == c, g

    def test_table_721_eps_cu3_and_c100(self):
        for g, e in self.EPS_CU3.items():
            assert vsv.get(f"fib2010.t721.{g}.eps_cu3").printed_value == e, g
        for f, e in self.C100.items():
            assert vsv.get(f"fib2010.t721.C100.{f}").printed_value == e, f
