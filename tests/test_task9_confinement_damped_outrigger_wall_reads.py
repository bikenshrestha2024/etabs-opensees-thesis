"""Task 9 (plan 2): checks added after reading L062, L063, L064, L024, L025, L011, L015, L016 and further pages of L006.

Expected values are hand calculations on the papers' own printed inputs (ratios, unit conversions, means of printed tables,
closed forms checked by numerical integration) or cross-checks between two papers. A few assertions are plain transcription locks
(marked 'transcription lock' inline, cleanup 2026-12-06); they catch a mistyped registry number but are not independent checks.
Each test names the plausible wrong implementation (or wrong transcription) it rejects. All registry entries are reference only.
The task's software-framework paper registers nothing and is deliberately not named here.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import pytest

from components.sections import mander_confinement as mc
from components.sections import verified_source_values as vsv

KSI = vsv.KSI_TO_MPA
KIP = 4.4482216152605
IN = 0.0254
_PREFIX_SOURCE = {"heo2008.": "L062", "bilgin2024.": "L063", "pham2026.": "L064", "zhou2013.": "L024", "lin2023.": "L025",
                  "ozkaya2026.": "L011", "rezapour2026.": "L015", "tura2025ii.": "L016",
                  "peer2015_12.table3_": "L006", "peer2015_12.appC1.": "L006", "peer2015_12.sec3_2_2.": "L006"}
_CLASSES = ("DIRECT_PUBLISHED", "DERIVED_FROM_PUBLISHED", "DOCUMENTED_DISCREPANCY")


def _v(k, unit=None):
    return vsv.value(k, unit)


def test_every_new_key_has_its_source_and_one_provenance_class():
    # Wrong implementation caught: a value filed under the wrong L-number or registered without a provenance class.
    n = 0
    for pre, src in _PREFIX_SOURCE.items():
        ks = vsv.keys(pre)
        assert ks, pre
        for k in ks:
            g = vsv.get(k)
            assert g.source == src, k
            assert g.meaning.split(":")[0].split(" (")[0] in _CLASSES, k
            n += 1
    assert n > 1000


# --------------------------------------------------------------------------- L062 Heo and Kunnath 2008
class TestHeoKunnath2008:
    def test_eq2_1_is_the_mander_closed_form_already_used_by_the_repo(self):
        # Hand value at fL/f'co = 0.1: 2.254 sqrt(1.794) - 0.2 - 1.254 = 1.56501.
        # Wrong implementation caught: '+ 2 fL/f'co' (gives 1.965) or a reprint that disagrees with Mander eq. 29.
        c = [_v("heo2008.eq2_1." + n) for n in ("c_root", "c_inner", "c_linear", "c_const")]
        assert c[0] == _v("mander1988.fcc_c2") and c[1] == _v("mander1988.fcc_c3") and c[3] == _v("mander1988.fcc_c1")
        r = 0.1
        hand = c[0] * math.sqrt(1 + c[1] * r) - c[2] * r - c[3]
        assert hand == pytest.approx(1.56501, abs=1e-5)
        assert mc.confined_peak_strength(30.0, 3.0) / 30.0 == pytest.approx(hand, rel=1e-12)

    def test_hoshikuma_coefficients_agree_between_two_papers(self):
        # Wrong transcription caught: circular and square coefficients swapped (L063 Table 1 prints 0.73 for the tied model).
        assert _v("heo2008.eq2_2.hoshikuma_square") == _v("bilgin2024.table1.hoshikuma.square") == 0.73  # cross-paper equality + transcription lock
        assert _v("heo2008.eq2_2.hoshikuma_circular") > _v("heo2008.eq2_2.hoshikuma_square")

    def test_feet_converted_once_and_scaled_pga(self):
        # Wrong implementation caught: 1 ft taken as 0.3 m, or scaled PGA read as the printed (unscaled) PGA.
        assert _v("heo2008.frame.bay_width") == pytest.approx(24 * 0.3048)
        assert _v("heo2008.frame.storeys") * _v("heo2008.frame.storey_height") == pytest.approx(43.8912)
        assert _v("heo2008.table3_2.EQ1.pga") * _v("heo2008.table3_2.EQ1.scale") == pytest.approx(1.32)
        assert _v("heo2008.table3_2.EQ5.pga") * _v("heo2008.table3_2.EQ5.scale") == pytest.approx(0.585)
        assert len(vsv.keys("heo2008.table3_2.")) == 16


# --------------------------------------------------------------------------- L063 Bilgin and Plaku 2024
class TestBilginPlaku2024:
    def test_target_displacement_is_four_percent_of_frame_height(self):
        # 0.04 x 4 x 2.80 m = 448 mm; 0.04 x 7 x 2.80 m = 784 mm. Wrong implementation caught: a 3.0 m storey (480 mm).
        for c in ("case4", "case7"):
            h = _v(f"bilgin2024.{c}.floors") * _v("bilgin2024.case.floor_height")
            assert _v("bilgin2024.case.target_drift") * h == pytest.approx(_v(f"bilgin2024.{c}.target_disp"), rel=1e-12)

    def test_saatcioglu_reprint_matches_primary_and_existing_function(self):
        # The text layer drops the minus sign of -0.17; the image shows it. Hand: 30 + 6.7 * 2^-0.17 * 2 = 41.9105 MPa.
        # Wrong transcription caught: exponent +0.17 (gives 45.07 MPa).
        assert _v("bilgin2024.sr.eq21.k1_exponent") == _v("saatcioglu1992.k1_exponent") == -0.17
        assert _v("bilgin2024.sr.eq27.coeff") == _v("saatcioglu1992.eps85_rho_coeff")
        assert vsv.saatcioglu1992_fcc(30.0, 2.0) == pytest.approx(30 + 6.7 * 2 ** -0.17 * 2, rel=1e-12)
        assert vsv.saatcioglu1992_fcc(30.0, 2.0) == pytest.approx(41.9105, abs=1e-3)

    def test_kent_park_eps50u_metric_form_equals_psi_form(self):
        # (3 + 0.29 f'c)/(145 f'c - 1000) with f'c in MPa is the psi form (3 + 0.002 f)/(f - 1000) with f = 145 f'c.
        # Wrong implementation caught: f'c in MPa inserted in the psi form (negative denominator).
        a, b, c, d = (_v("bilgin2024.kp.eq9." + n) for n in ("num_const", "num_coeff", "den_coeff", "den_const"))
        for fc in (10.0, 16.0, 30.0):
            f = 145.0 * fc
            assert (a + b * fc) / (c * fc - d) == pytest.approx((3 + 0.002 * f) / (f - 1000), rel=1e-12)
        assert (3 + 0.002 * 16) / (16 - 1000) < 0

    def test_table4_moment_curvature_ordering(self):
        # Wrong transcription caught: the 'present' and 'not present' columns swapped (compression bars raise the ultimate
        # moment 205.01 -> 219.28 kN m and lower the yield curvature 0.008434 -> 0.006).
        assert _v("bilgin2024.table4.comp.ultimate.M") > _v("bilgin2024.table4.no_comp.ultimate.M")
        assert _v("bilgin2024.table4.comp.yield.phi") < _v("bilgin2024.table4.no_comp.yield.phi")
        for col in ("no_comp", "comp"):
            phis = [_v(f"bilgin2024.table4.{col}.{p}.phi") for p in ("cracking", "yield", "ultimate")]
            assert phis == sorted(phis)

    def test_cusson_paultre_printed_differently_by_two_secondary_sources(self):
        # At fl/f'c = 0.1: L063 Table 1 form (read as f'c [1 + 2.1 x^0.7]) gives 1.4190; L064 Eq. (4) gives 1.5.
        # Wrong implementation caught: treating either secondary reprint as the primary Cusson-Paultre law.
        x = 0.1
        l063 = 1 + _v("bilgin2024.table1.cusson.coeff") * x ** _v("bilgin2024.table1.cusson.exponent")
        l064 = 1 + _v("pham2026.eq4.cusson_fcc_coeff") * x
        assert l063 == pytest.approx(1.4190, abs=1e-4) and l064 == pytest.approx(1.5)
        assert abs(l064 - l063) / l063 > 0.05
        assert vsv.get("bilgin2024.discrepancy.table1_cusson_missing_fuc").meaning.startswith("DOCUMENTED_DISCREPANCY")


# --------------------------------------------------------------------------- L064 Pham 2026
class TestPham2026:
    def test_printed_forces_and_stresses_are_consistent_with_the_section_area(self):
        # 32 MPa x 0.3^2 m2 = 2880 kN ~ 3000 kN; 45-55 MPa x 0.09 = 4050-4950 kN ~ 4200-5000 kN.
        # Wrong implementation caught: the section side stored in m as 300 (area off by 1e6).
        a = _v("pham2026.model.section") ** 2
        assert a == pytest.approx(0.09)
        assert _v("pham2026.result.unconfined_stress", "kN/m2") * a == pytest.approx(_v("pham2026.result.peak_force_unconfined"), rel=0.05)
        assert _v("pham2026.result.core_stress_high", "kN/m2") * a == pytest.approx(_v("pham2026.result.peak_force_confined_high"), rel=0.02)

    def test_printed_gain_range_disagrees_with_printed_forces(self):
        # 4200/3000 - 1 = 0.40 and 5000/3000 - 1 = 0.667 against the printed 0.55-0.70.
        lo = _v("pham2026.result.peak_force_confined_low") / _v("pham2026.result.peak_force_unconfined") - 1
        hi = _v("pham2026.result.peak_force_confined_high") / _v("pham2026.result.peak_force_unconfined") - 1
        assert lo == pytest.approx(0.40) and hi == pytest.approx(2 / 3)
        assert lo < _v("pham2026.result.peak_gain_low") and _v("pham2026.discrepancy.peak_gain_from_forces") == pytest.approx(lo)

    def test_printed_mander_ultimate_strain_is_not_the_energy_balance(self):
        # Pham Eq. (3): eps_cu/eps_cc = 1 + 0.2 fl/f'c < 1.2 for any fl < f'c; the repo's energy-balance closed form for a
        # typical hoop set (rho_s 0.01, fyh 420, eps_su 0.09, f'cc 40, coefficient 1.4) gives 0.01723, i.e. > 3 eps_cc (0.005).
        # Wrong implementation caught: adopting the Pham rule as 'Mander'.
        assert 1 + _v("pham2026.eq3.mander_ecu_coeff") * 0.99 < 1.2
        ecu = mc.ultimate_strain_energy_balance(0.01, 420.0, 0.09, 40.0, coefficient=1.4)
        assert ecu == pytest.approx(0.004 + 1.4 * 0.01 * 420 * 0.09 / 40, rel=1e-12)
        assert ecu / 0.005 > 3
        assert vsv.get("pham2026.eq3.mander_ecu_coeff").meaning.startswith("DOCUMENTED_DISCREPANCY")

    def test_axial_load_ratio_set_and_threshold_wording(self):
        ns = [_v(f"pham2026.model.n_{i}") for i in range(4)]
        assert ns == [0.0, 0.1, 0.4, 0.7]  # transcription lock (printed n set)
        assert _v("pham2026.threshold.crushing_n_intro") < _v("pham2026.threshold.compression_n_concl")


# --------------------------------------------------------------------------- L024 Zhou and Li 2013
class TestZhouLi2013:
    def test_damper_coefficient_unit_conversion(self):
        # F = 10000 v^0.2 N with v in m/s -> 10 kN/(m/s)^0.2 -> 10/1000^0.2 = 2.5119 kN/(mm/s)^0.2.
        # Wrong implementation caught: a linear 1/1000 velocity conversion (0.01) or N left unconverted (2511.9).
        c = _v("zhou2013.damper.C")
        assert c == pytest.approx(2.51189, rel=1e-5)
        # merge 2026-12-06: the printed coefficient is held in the SI basis kN/(m/s)^a (10), printed 10000 N/(m/s)^a
        printed = vsv.get("zhou2013.damper.C_printed_N_per_mps_alpha")
        assert (printed.printed_value, printed.printed_unit) == (10000.0, "N/(m/s)^a")
        assert vsv.damping_coefficient(c, "kN/(mm/s)^a", "kN/(m/s)^a", _v("zhou2013.damper.alpha")) * 1000 == pytest.approx(
            printed.printed_value)
        assert vsv.damping_coefficient(c, "kN/(mm/s)^a", "kN/(m/s)^a", _v("zhou2013.damper.alpha")) == pytest.approx(printed.value)

    def test_geometry_and_periods(self):
        assert _v("zhou2013.model.storeys") * _v("zhou2013.model.storey_height") == pytest.approx(_v("zhou2013.model.height"))
        for m in (1, 2, 3):  # hinges removed in the damped model: never stiffer. Wrong transcription caught: columns swapped.
            assert _v(f"zhou2013.table1.mode{m}.T_damped") >= _v(f"zhou2013.table1.mode{m}.T_fixed")

    def test_table7_effect_is_reduction_over_undamped(self):
        # (3460.29 - 3439.58)/3460.29 = 0.598 percent etc. Wrong implementation caught: dividing by the damped value
        # (0.602, 16.88, 38.65, 62.69 percent).
        for t in ("0p035", "0p1", "0p22", "0p4"):
            a, b = _v(f"zhou2013.table7.pga{t}.V_fixed"), _v(f"zhou2013.table7.pga{t}.V_damped")
            assert (a - b) / a == pytest.approx(_v(f"zhou2013.table7.pga{t}.effect"), abs=5e-5)
            assert abs((a - b) / b - _v(f"zhou2013.table7.pga{t}.effect")) > 1e-5 if t != "0p035" else True

    def test_tables_5_and_6_effects_recomputed(self):
        # Table 5: |with - without|/without from 3-decimal accelerations (tolerance 0.15 points);
        # Table 6: |x_without/x_with - 1| from rounded 1/x drifts (tolerance from the rounding of x, at most 0.9 points).
        # Wrong implementation caught: drift effect computed as x_with/x_without - 1 (e.g. -11.4 instead of 12.8 percent).
        for t in ("0p035", "0p1", "0p22", "0p4"):
            for s in range(1, 9):
                a, b = _v(f"zhou2013.table5.pga{t}.s{s}.acc_fixed"), _v(f"zhou2013.table5.pga{t}.s{s}.acc_damped")
                assert abs(b - a) / a == pytest.approx(_v(f"zhou2013.table5.pga{t}.s{s}.effect"), abs=1.5e-3)
                x0, x1 = _v(f"zhou2013.table6.pga{t}.s{s}.drift_fixed_den"), _v(f"zhou2013.table6.pga{t}.s{s}.drift_damped_den")
                # the printed effects were computed from unrounded drifts: allow the rounding of both printed denominators
                tol = (0.5 / x0 + 0.5 / x1) * (x0 / x1) + 1e-4
                assert abs(x0 / x1 - 1) == pytest.approx(_v(f"zhou2013.table6.pga{t}.s{s}.effect"), abs=tol)

    def test_table4_ratios_against_response_spectrum(self):
        # Wrong implementation caught: ratio taken against the 7-record average instead of the RS base shear 3484.08 N.
        for r in ("ElCentro", "Borrego", "ChiChi", "HectorMine", "Alaska", "No8", "No9", "Average"):
            assert _v(f"zhou2013.table4.{r}.base_shear") / _v("zhou2013.rs.base_shear") == pytest.approx(_v(f"zhou2013.table4.{r}.ratio"), abs=0.006)
        avg = sum(_v(f"zhou2013.table4.{r}.base_shear") for r in ("ElCentro", "Borrego", "ChiChi", "HectorMine", "Alaska", "No8", "No9")) / 7
        assert avg == pytest.approx(_v("zhou2013.table4.Average.base_shear"), abs=0.01)


# --------------------------------------------------------------------------- L025 Lin, Chen and Chung 2023
class TestLin2023:
    def test_similitude_scale_factors(self):
        # Sl = 8650/72000 = 0.1201; Sm = 1.5/2/1280 = 5.86e-4; ST = sqrt(Sl/Sa) = 0.1733; T ratio 0.395/2.630 = 0.1502.
        # Wrong implementation caught: ST = sqrt(Sl Sa) (0.693).
        sl = _v("lin2023.spec.height") / _v("lin2023.bench.height")
        assert sl == pytest.approx(_v("lin2023.scale.Sl"), abs=5e-4)
        assert _v("lin2023.spec.floor_mass") / 2 / _v("lin2023.bench.floor_mass") == pytest.approx(_v("lin2023.scale.Sm"), abs=1e-5)
        st = math.sqrt(_v("lin2023.scale.Sl") / _v("lin2023.scale.Sa"))
        assert st == pytest.approx(_v("lin2023.scale.ST"), abs=5e-4)
        sm, sa, slv = _v("lin2023.scale.Sm"), _v("lin2023.scale.Sa"), _v("lin2023.scale.Sl")
        assert math.sqrt(sm / (sm * sa / slv)) == pytest.approx(st, rel=1e-12)
        assert _v("lin2023.spec.T1") / _v("lin2023.bench.T1") == pytest.approx(_v("lin2023.scale.T_ratio"), abs=5e-4)

    def test_white_noise_means_and_stiffness_gains(self):
        # Means of Table 3: RF 0.330, 8F 0.2887, 6F 0.2742, core 0.3635, core+PB 0.334.
        mean = {c: sum(vsv.value(k) for k in vsv.keys(f"lin2023.table3.{c}.")) / len(vsv.keys(f"lin2023.table3.{c}."))
                for c in ("RF", "8F", "6F", "6F0", "core")}
        for c, k in (("RF", "T_RF"), ("8F", "T_8F"), ("6F", "T_6F"), ("core", "T_core"), ("6F0", "T_core_PB")):
            assert mean[c] == pytest.approx(_v("lin2023.test." + k), abs=6e-4)
        tc = _v("lin2023.test.T_core")
        # (Tcore/T)^2 - 1. Wrong implementation caught: period ratio not squared (10.3, 25.9, 32.8 percent).
        assert (tc / _v("lin2023.test.T_RF")) ** 2 - 1 == pytest.approx(_v("lin2023.test.stiff_gain_RF"), abs=1e-3)
        assert (tc / _v("lin2023.test.T_8F")) ** 2 - 1 == pytest.approx(_v("lin2023.test.stiff_gain_8F"), abs=1e-3)
        assert (tc / _v("lin2023.test.T_core_PB")) ** 2 - 1 == pytest.approx(_v("lin2023.test.stiff_gain_PB"), abs=1e-3)
        # 6F: the printed 81.8 percent needs 0.270 s; the text's own mean 0.274 s gives 76.5 percent (documented discrepancy)
        assert (tc / _v("lin2023.discrepancy.stiff_gain_6F_period")) ** 2 - 1 == pytest.approx(_v("lin2023.test.stiff_gain_6F"), abs=1e-3)
        assert (tc / _v("lin2023.test.T_6F")) ** 2 - 1 == pytest.approx(0.765, abs=1e-3)
        # numerical model: 0.368 -> 0.253 s is +112 percent
        assert (_v("lin2023.table6.core.T_model") / _v("lin2023.table6.6F.T_model")) ** 2 - 1 == pytest.approx(_v("lin2023.rsa.stiffness_gain_6F"), abs=5e-3)

    def test_table6_difference_and_conclusion_period_reductions(self):
        # Difference = (model - test)/test; reduction = 1 - T/T_core. Wrong implementation caught: dividing by the model period.
        for loc in ("RF", "8F", "6F", "core"):
            m, t = _v(f"lin2023.table6.{loc}.T_model"), _v(f"lin2023.table6.{loc}.T_test")
            assert (m - t) / t == pytest.approx(_v(f"lin2023.table6.{loc}.diff"), abs=6e-4)
        for loc in ("RF", "8F", "6F"):
            assert 1 - _v(f"lin2023.table6.{loc}.T_test") / _v("lin2023.table6.core.T_test") == pytest.approx(_v(f"lin2023.concl.period_red_test_{loc}"), abs=6e-3)
            assert 1 - _v(f"lin2023.table6.{loc}.T_model") / _v("lin2023.table6.core.T_model") == pytest.approx(_v(f"lin2023.concl.period_red_num_{loc}"), abs=6e-3)

    def test_table4_average_drift_reductions_and_friction_mean(self):
        # Printed averages ~9, 28, 39 percent (Sec. 4.1); Table 1 mean friction coefficient 0.4856 ~ 0.49.
        for loc, avg in (("RF", -0.09), ("8F", -0.28), ("6F", -0.39)):
            vals = [vsv.value(f"lin2023.table4.{g}.{loc}{n}") for g in ("ElCentro", "Tabas", "ChiChi") for n in (5, 10, 20)]
            assert sum(vals) / 9 == pytest.approx(avg, abs=0.005)
        cf = [vsv.value(f"lin2023.table1.test{i}.Cf") for i in range(1, 15)]
        assert sum(cf) / 14 == pytest.approx(_v("lin2023.model.Cf"), abs=0.005)
        for i in range(1, 15):  # normal force never rises during a test (load-cell readings)
            assert _v(f"lin2023.table1.test{i}.N_after") <= _v(f"lin2023.table1.test{i}.N_before")

    def test_eq4_closed_form_equals_bilinear_energy_integral(self):
        # For a bilinear SDOF: Ed/(4 pi Es) = 2 (u - 1)(1 - p) / (pi u (1 - p + p u)); its mean over 1..mu equals
        # (2/(pi p mu)) ln((1 - p + mu p)/mu^p). Wrong implementation caught: ln((1 - p + mu p) mu^p) (sign of the mu^p term).
        h0, p, mu = _v("lin2023.rsa.h0"), 0.1, 3.0
        n = 20000
        du = (mu - 1) / n
        integ = sum(2 * (u - 1) * (1 - p) / (math.pi * u * (1 - p + p * u)) * du for u in (1 + (i + 0.5) * du for i in range(n)))
        closed = h0 + 2 / (math.pi * p * mu) * math.log((1 - p + mu * p) / mu ** p)
        assert h0 + integ / mu == pytest.approx(closed, rel=1e-6)
        dh = math.sqrt((1 + _v("lin2023.rsa.Dh_coeff") * h0) / (1 + _v("lin2023.rsa.Dh_coeff") * closed))
        assert 0 < dh < 1 and math.sqrt((1 + 75 * h0) / (1 + 75 * h0)) == 1.0


# --------------------------------------------------------------------------- L011 Ozkaya and Gurbuz 2026
class TestOzkayaGurbuz2026:
    def test_table9_reductions_recomputed(self):
        # Reduction = (CSS - ESS)/CSS. Tolerances: displacement and shear 0.1 point, drift 0.6 point (drifts printed to 0.01 percent).
        # Wrong implementation caught: reduction over the ESS value (ESS 7 displacement would be 124 percent).
        d0, r0, v0 = (_v(f"ozkaya2026.table9.CSS.{k}") for k in ("roof_disp", "drift", "base_shear"))
        for c in ("ESS1", "ESS2", "ESS3", "ESS4", "ESS5", "ESS6", "ESS7"):
            # 1.5e-3: ESS 5 and ESS 6 recompute to 15.93 and 26.41 percent against the printed 15.8 and 26.3 (noted in the ledger)
            assert (d0 - _v(f"ozkaya2026.table9.{c}.roof_disp")) / d0 == pytest.approx(_v(f"ozkaya2026.table9.{c}.red_disp"), abs=1.5e-3)
            assert (v0 - _v(f"ozkaya2026.table9.{c}.base_shear")) / v0 == pytest.approx(_v(f"ozkaya2026.table9.{c}.red_shear"), abs=1e-3)
            assert (r0 - _v(f"ozkaya2026.table9.{c}.drift")) / r0 == pytest.approx(_v(f"ozkaya2026.table9.{c}.red_drift"), abs=6e-3)
        assert _v("ozkaya2026.table9.ESS4.drift") == _v("ozkaya2026.table9.ESS7.drift")
        assert _v("ozkaya2026.table9.ESS4.red_drift") != _v("ozkaya2026.table9.ESS7.red_drift")

    def test_ritz_vectors_device_counts_and_height(self):
        # Ritz = dampers + 60 in every row but ESS 2 (303 for 240 dampers): documented discrepancy.
        for c in ("CSS", "ESS1", "ESS3", "ESS4", "ESS5", "ESS6", "ESS7"):
            assert _v(f"ozkaya2026.table5.{c}.ritz") == _v(f"ozkaya2026.table5.{c}.dampers") + 60
        assert _v("ozkaya2026.table5.ESS2.ritz") == _v("ozkaya2026.discrepancy.table5_ess2_ritz") == _v("ozkaya2026.table5.ESS2.dampers") + 63
        assert 1 - _v("ozkaya2026.table5.ESS6.dampers") / _v("ozkaya2026.table5.ESS7.dampers") == pytest.approx(_v("ozkaya2026.result.ess6_fewer_devices"), abs=5e-3)
        # 2 x 4 + 3 x 5 + 15 x 4 + 1 x 7 = 90 m. Wrong transcription caught: podium storey height 4 m (87 m).
        h = sum(_v(f"ozkaya2026.table1.{z}.storeys") * _v(f"ozkaya2026.table1.{z}.h") for z in ("garage", "podium", "typical", "heliport"))
        assert h == pytest.approx(_v("ozkaya2026.bldg.height"))

    def test_damper_units_and_energy_shares(self):
        # 2639 kN/(m/s)^0.4 -> 166.51 kN/(mm/s)^0.4; 440 kip = 1957 kN ~ 2000 kN; hysteresis share 0.027 percent (printed 0.02).
        c = _v("ozkaya2026.fvd.C")
        assert vsv.damping_coefficient(c, "kN/(mm/s)^a", "kN/(m/s)^a", _v("ozkaya2026.fvd.alpha")) == pytest.approx(_v("ozkaya2026.fvd.C_printed_kN_per_mps_alpha"))
        assert _v("ozkaya2026.fvd.Fmax_kips", "kN") == pytest.approx(_v("ozkaya2026.fvd.Fmax"), rel=0.03)
        share = _v("ozkaya2026.table8.link_hysteresis") / _v("ozkaya2026.table8.input")
        assert share == pytest.approx(2.72e-4, rel=0.01) and share > _v("ozkaya2026.discrepancy.hysteresis_share")
        assert _v("ozkaya2026.table8.link_damper") / _v("ozkaya2026.table8.link_hysteresis") == pytest.approx(313.4, abs=0.5)
        assert _v("ozkaya2026.steel.Es_sec21") != _v("ozkaya2026.steel.Es_sec211")


# --------------------------------------------------------------------------- L015 Rezapour, Ghassemieh and Hajian 2026
class TestRezapour2026:
    def test_table5_differences_and_speedups(self):
        # |K - K_micro|/K_micro; Table 8 speed-ups 443 min/14 s = 1899, 485 min/16 s = 1819 ('nearly 1800'),
        # 2362 min/84 s = 1687, 2612 min/102 s = 1536 ('1600'). Wrong implementation caught: minutes not converted (x 60).
        for w in ("SSW", "ASW"):
            k0 = _v(f"rezapour2026.table5.{w}.K")
            for i in (1, 2, 3):
                k = _v(f"rezapour2026.table5.{w}{i}.K")
                assert abs(k - k0) / k0 == pytest.approx(_v(f"rezapour2026.table5.{w}{i}.diff"), abs=1e-3)
        for lt, target in (("monotonic", "speedup.monotonic"), ("cyclic", "speedup.cyclic")):
            ratios = [_v(f"rezapour2026.table8.{lt}.SSW_micro") / _v(f"rezapour2026.table8.{lt}.SSW3_macro"),
                      _v(f"rezapour2026.table8.{lt}.ASW_micro") / _v(f"rezapour2026.table8.{lt}.ASW3_macro")]
            assert sum(ratios) / 2 == pytest.approx(_v("rezapour2026." + target), rel=0.06)

    def test_centre_of_rotation_agrees_with_peer_report(self):
        # Wrong implementation caught: the elastic-range 0.5 taken as the adopted value.
        assert _v("rezapour2026.mvlem.c_inelastic") == _v("peer2015_12.mvlem.c") == _v("peer_b3.element.c")
        assert _v("rezapour2026.mvlem.c_elastic") == 0.5

    def test_protocol_count_and_macro_frequencies(self):
        amps = [_v(f"rezapour2026.protocol.d{i}") for i in range(1, 8)]
        assert amps == sorted(amps) and len(amps) == 7 != int(_v("rezapour2026.protocol.count_printed"))
        for w in ("SSW", "ASW"):  # macro model softer in every mode; frequencies increase with mode number
            f0 = [_v(f"rezapour2026.table6.{w}.f{j}") for j in range(1, 6)]
            f3 = [_v(f"rezapour2026.table6.{w}3.f{j}") for j in range(1, 6)]
            assert f0 == sorted(f0) and all(a > b for a, b in zip(f0, f3))


# --------------------------------------------------------------------------- L016 Tura et al. 2026 (Part II)
class TestTura2025ii:
    def test_table1_aspect_ratios(self):
        # 2000/1050 = 1.905, 2000/1300 = 1.538, 2720/1050 = 2.590, 2720/1300 = 2.092, 1200/880 = 1.364, 1200/800 = 1.5.
        # Wrong transcription caught: lw values of the two directions swapped.
        for sp in ("UW1", "UW2", "TUB", "TUC", "HW25"):
            hw = _v(f"tura2025ii.table1.{sp}.hw")
            for d in ("1", "2"):
                assert hw / _v(f"tura2025ii.table1.{sp}.lw_{d}") == pytest.approx(_v(f"tura2025ii.table1.{sp}.hw_over_lw_{d}"), abs=6e-3)

    def test_tensile_strength_rule_matches_peer_listing_coefficient(self):
        # 0.31 sqrt(f'c MPa) in ksi = 0.31/sqrt(6.894757) sqrt(f'c ksi) = 0.31/sqrt(6.894757)/sqrt(1000) sqrt(f'c psi) = 3.7334e-3 sqrt(psi).
        # Wrong implementation caught: converting the coefficient by 6.894757 instead of its square root (gives 1.42e-3).
        c = _v("tura2025ii.calib.ft_coeff") / math.sqrt(KSI) / math.sqrt(1000.0)
        assert c == pytest.approx(_v("peer2015_12.appC1.concrete.ft_coeff_psi"), rel=2e-4)
        assert _v("tura2025ii.calib.et") == _v("peer2015_12.appC1.concrete.et") == _v("peer_b3.concrete.et")

    def test_steel_cyclic_parameters_and_friction_difference(self):
        assert (_v("tura2025ii.calib.steel.R0"), _v("tura2025ii.calib.steel.a1"), _v("tura2025ii.calib.steel.a2")) == (
            _v("peer2015_12.steel02.R0"), _v("peer2015_12.steel02.a1"), _v("peer2015_12.steel02.a2_menegotto"))
        assert _v("tura2025ii.calib.steel.a1") / _v("tura2025ii.calib.steel.R0") == pytest.approx(_v("peer2015_12.appC1.steel.cR1"))
        # FSAM shear-friction coefficient: LFSAFE 0.40 against the PEER B.3 card 0.8 (DIFFERS_DOCUMENTED in the register builder).
        assert _v("tura2025ii.fsam.interlock_friction") == 0.40 and _v("peer_b3.fsam.nu") == 0.8  # transcription lock of the two printed values
        assert _v("tura2025ii.fsam.interlock_friction") < _v("tura2025ii.fsam.interlock_friction_tassios")

    def test_moment_to_torque_ratios(self):
        # 75/25 = 3, 50/50 = 1, 25/75 = 0.33. Wrong implementation caught: torque-to-moment ratio (0.33 for x25).
        assert _v("tura2025ii.H.MT_ratio_25") == pytest.approx(0.75 / 0.25)
        assert _v("tura2025ii.H.MT_ratio_75") == pytest.approx(0.25 / 0.75, abs=4e-3)
        for s in ("HW25", "HW50", "HW75"):
            assert abs(_v(f"tura2025ii.H.moment_red_model_{s}") - _v(f"tura2025ii.H.moment_red_test_{s}")) <= 0.07


# --------------------------------------------------------------------------- L006 PEER 2015/12 additions
class TestPeer2015_12Additions:
    def test_table3_1_columns_match_the_2018_paper_specimens(self):
        # Spec. 2 = kolozvari2018 col1, spec. 4 = col2 after ksi/kip/in conversion. Wrong implementation caught: the specimens swapped.
        for spec, col in ((2, "col1"), (4, "col2")):
            assert _v(f"peer2015_12.table3_1.spec{spec}.fy") == pytest.approx(_v(f"kolozvari2018.{col}.fy"), abs=0.5)
            assert _v(f"peer2015_12.table3_1.spec{spec}.fc") == pytest.approx(_v(f"kolozvari2018.{col}.fc"), abs=0.05)
            assert _v(f"peer2015_12.table3_1.spec{spec}.P") == pytest.approx(_v(f"kolozvari2018.{col}.N"), abs=1.0)
            assert _v(f"peer2015_12.table3_1.spec{spec}.height") == pytest.approx(_v(f"kolozvari2018.{col}.H"), abs=0.002)
        # The report prints phi 24 in = 609.6 mm for spec. 2, supporting the documented 635 mm discrepancy of the 2018 paper.
        assert _v("peer2015_12.table3_1.spec2.size") == pytest.approx(0.6096)
        assert _v("kolozvari2018.col1.L") != pytest.approx(_v("peer2015_12.table3_1.spec2.size"), abs=0.01)

    def test_table3_1_axial_ratios_recomputed(self):
        # P/(Ag f'c): spec1 4.23/(pi 12^2 x 4.32) = 0.00216, spec3 0.0573, spec4 113/(324 x 4.80) = 0.0727 all match;
        # spec2 133/(452.39 x 3.74) = 0.0786 against the printed 0.070 (same discrepancy as the 2018 paper).
        def ratio(i, square=False):
            d = _v(f"peer2015_12.table3_1.spec{i}.size") / IN
            ag = d * d if square else math.pi * d * d / 4
            return (_v(f"peer2015_12.table3_1.spec{i}.P") / KIP) / (ag * _v(f"peer2015_12.table3_1.spec{i}.fc") / KSI)
        assert ratio(1) == pytest.approx(_v("peer2015_12.table3_1.spec1.axial_ratio"), abs=5e-4)
        assert ratio(3) == pytest.approx(_v("peer2015_12.table3_1.spec3.axial_ratio"), abs=5e-4)
        assert ratio(4, square=True) == pytest.approx(_v("peer2015_12.table3_1.spec4.axial_ratio"), abs=5e-4)
        assert ratio(2) == pytest.approx(0.0786, abs=5e-4) and abs(ratio(2) - _v("peer2015_12.table3_1.spec2.axial_ratio")) > 0.008

    def test_table3_2_against_appendix_c1_listing(self):
        # Listing: Ec = 57 sqrt(psi) -> 4030.5 ksi (web), 5003.4 ksi (boundary); ft = 3.7334e-3 sqrt(5000) = 0.2640 ksi.
        # Table 3.2 prints 34963, 38810 and 2.13 'ksi', and the r / xcr- columns swapped against the listing.
        k = _v("peer2015_12.appC1.concrete.Ec_coeff_psi")
        ec_web = k * math.sqrt(_v("peer2015_12.appC1.concrete.unconfined.fc", "ksi") * 1000)
        ec_bnd = k * math.sqrt(_v("peer2015_12.appC1.concrete.confined.fc", "ksi") * 1000)
        assert ec_web == pytest.approx(4030.5, abs=0.1) and ec_bnd == pytest.approx(5003.4, abs=0.1)
        assert abs(ec_web - _v("peer2015_12.table3_2.web.Ec_printed")) > 1000 and abs(ec_bnd - _v("peer2015_12.table3_2.boundary.Ec_printed")) > 1000
        ft = _v("peer2015_12.appC1.concrete.ft_coeff_psi") * math.sqrt(5000.0)
        assert ft == pytest.approx(0.2640, abs=1e-4) and ft == pytest.approx(0.31 * math.sqrt(5.0 * KSI) / KSI, rel=2e-4)
        assert _v("peer2015_12.table3_2.boundary.r_printed") == _v("peer2015_12.appC1.concrete.unconfined.r")
        assert _v("peer2015_12.table3_2.boundary.xcr_printed") == _v("peer2015_12.appC1.concrete.unconfined.xcrn")
        assert _v("peer2015_12.appC1.concrete.confined.fc", "ksi") == _v("peer2015_12.table3_2.boundary.fc", "ksi")

    def test_listing_ranges_differ_from_appendix_a3_and_steel_consistency(self):
        assert _v("peer2015_12.appC1.fsam.nu_range_max_listing") < _v("peer2015_12.fsam.nu_range_max")
        assert _v("peer2015_12.appC1.fsam.alfadow_range_max_listing") > _v("peer2015_12.fsam.alfadow_range_max")
        assert _v("peer2015_12.appC1.steel.cR1") == pytest.approx(_v("peer2015_12.steel02.a1") / _v("peer2015_12.steel02.R0"))
        assert _v("peer2015_12.appC1.steel.cR2") == _v("peer2015_12.steel02.a2_menegotto")

    def test_sec3_2_2_specimen_geometry(self):
        # 72/48 = 1.5; two 12 in plastic-hinge elements leave 48 in for the other three elements.
        assert _v("peer2015_12.sec3_2_2.height") / _v("peer2015_12.sec3_2_2.length") == pytest.approx(_v("peer2015_12.sec3_2_2.aspect"))
        assert _v("peer2015_12.sec3_2_2.height") - 2 * _v("peer2015_12.sec3_2_2.hinge_element_h") == pytest.approx(48 * IN)
        assert _v("peer2015_12.sec3_2_2.thickness") == pytest.approx(_v("kolozvari2018.RW_A15_P10_S78.t") , abs=0.001)


_UP = Path("/mnt/user-data/uploads")


@pytest.mark.skipif(not _UP.exists(), reason="private uploads not present")
def test_peer_report_uploads_named_l006_and_l043_are_one_file():
    # Identity record of the task: the report uploads carrying either ID suffix have one sha256.
    files = [p for p in _UP.glob("*webpeer-2015-12*.pdf")]
    if not files:
        pytest.skip("report uploads not present")
    shas = {hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    assert shas == {"c330b74010537c15dbf0d2feea667049f257315927a8e441924b246d31c2a152"}
