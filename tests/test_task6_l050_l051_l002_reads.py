"""Task 6 (plan 2): checks added after reading L050 and L051 page by page and the L002 electronic supplement (ESM1).

L002's main paper PDF was not supplied (NEEDS_CONTEXT); only the ESM1 pushover-label values are registered, as context.
The other three papers of task 6 were not supplied (NEEDS_CONTEXT records in engineering/agent_edits/); nothing is registered for them.
Expected values are printed numbers from the papers' own tables or hand calculations on them.
Each test names the plausible wrong implementation it rejects.
"""
from __future__ import annotations

import math

import pytest

from components.sections import devices
from components.sections import verified_source_values as vsv

ARCH = ("24_BRB", "48_BRB", "24_SW", "48_SW")
CFG = ("none", "0_33H", "0_66H", "1H", "0_33H_0_66H", "0_33H_1H", "0_66H_1H")
SS = ("SS1", "SS2", "SS3", "SS4", "SS5")


# --------------------------------------------------------------------------- L050 Inam and Dindar 2025
class TestInamDindar2025:
    def test_registered_with_source_and_provenance(self):
        # Wrong implementation caught: values filed under L051 or without a provenance class in the meaning.
        for k in ("inam2025.t2.T1.24_BRB.none", "inam2025.t5.midr.24_SW.0_33H.avg", "inam2025.brb.fy", "inam2025.park_ang.beta"):
            v = vsv.get(k)
            assert v.source == "L050"
            assert v.meaning.split(":")[0] in ("DIRECT_PUBLISHED", "DERIVED_FROM_PUBLISHED", "DOCUMENTED_DISCREPANCY")
        assert vsv.value("inam2025.t2.T1.48_BRB.none") == pytest.approx(8.861)
        assert vsv.value("inam2025.t2.T1.48_SW.0_33H_0_66H") == pytest.approx(7.196)
        assert vsv.value("inam2025.brb.fy", "MPa") == pytest.approx(235.0)

    def test_table6_cells_follow_from_table5(self):
        # Wrong implementation caught: reduction taken as (new - old)/new or with the sign reversed.
        # Documented exception (inam2025.discrepancy.table6_48sw_ss1_column): 48-SW SS-1 for 0.66H ... 0.66H+1H prints 23.9-26.5
        # where Table 5 gives -0.5 to -4.1; the other 115 cells reproduce to 0.01.
        odd = {("48_SW", c, "SS1") for c in CFG[2:]}
        n = 0
        for a in ARCH:
            for c in CFG[1:]:
                for s in SS:
                    base = vsv.value(f"inam2025.t5.midr.{a}.none.{s}")
                    red = 100.0 * (1.0 - vsv.value(f"inam2025.t5.midr.{a}.{c}.{s}") / base)
                    printed = vsv.value(f"inam2025.t6.red_pct.{a}.{c}.{s}")
                    if (a, c, s) in odd:
                        assert printed - red > 20.0, (a, c, s)
                        continue
                    assert red == pytest.approx(printed, abs=0.011), (a, c, s)
                    n += 1
        assert n == 4 * 6 * 5 - 5
        assert vsv.get("inam2025.discrepancy.table6_48sw_ss1_column").meaning.startswith("DOCUMENTED_DISCREPANCY")

    def test_table6_average_is_reduction_of_the_average_midr(self):
        # Wrong implementation caught: averaging the five per-sequence percentages (24-BRB 0.33H gives 2.80, printed 3.16).
        for a in ARCH:
            for c in CFG[1:]:
                red = 100.0 * (1.0 - vsv.value(f"inam2025.t5.midr.{a}.{c}.avg") / vsv.value(f"inam2025.t5.midr.{a}.none.avg"))
                assert red == pytest.approx(vsv.value(f"inam2025.t6.red_pct.{a}.{c}.avg"), abs=0.12), (a, c)
        mean_pct = sum(vsv.value(f"inam2025.t6.red_pct.24_BRB.0_33H.{s}") for s in SS) / 5
        assert abs(mean_pct - vsv.value("inam2025.t6.red_pct.24_BRB.0_33H.avg")) > 0.3

    def test_table5_average_column_is_the_mean_of_the_five_sequences(self):
        # Wrong implementation caught: average column filled with the maximum or the median.
        for a in ARCH:
            for c in CFG:
                m = sum(vsv.value(f"inam2025.t5.midr.{a}.{c}.{s}") for s in SS) / 5
                assert m == pytest.approx(vsv.value(f"inam2025.t5.midr.{a}.{c}.avg"), abs=6e-6), (a, c)

    def test_table8_approximate_period_and_ratio(self):
        # Wrong implementation caught: Ta = Ct h^x with h in feet (ASCE US-unit Ct) or the 0.0488 coefficient for the BRB core.
        for a in ARCH:
            h, ct, x = (vsv.value(f"inam2025.t8.{a}.{q}") for q in ("h", "Ct", "x"))
            assert ct * h ** x == pytest.approx(vsv.value(f"inam2025.t8.{a}.Ta"), abs=6e-4)
            for c in CFG:
                ratio = vsv.value(f"inam2025.t2.T1.{a}.{c}") / vsv.value(f"inam2025.t8.{a}.Ta")
                assert ratio == pytest.approx(vsv.value(f"inam2025.t8.T1_over_Ta.{a}.{c}"), abs=6e-3), (a, c)
        assert vsv.value("inam2025.t8.24_BRB.Ct") == pytest.approx(0.0731)
        assert vsv.value("inam2025.t8.24_SW.Ct") == pytest.approx(0.0488)
        assert vsv.value("inam2025.t8.48_SW.h", "m") == pytest.approx(48 * vsv.value("inam2025.model.story_height", "m"))

    def test_table3_input_forces_are_half_of_area_times_235(self):
        # Wrong implementation caught: Ty = Asc fy with the summed area (twice the printed force) or fy 500 MPa (rebar).
        fy = vsv.value("inam2025.brb.fy", "MPa")
        rows = [k[: -len(".Asc")] for k in vsv.keys("inam2025.t3.") if k.endswith(".Asc")]
        assert len(rows) == 8
        for r in rows:
            asc = vsv.value(r + ".Asc", "mm2")
            assert 0.5 * asc * fy / 1000.0 == pytest.approx(vsv.value(r + ".Ty", "kN"), abs=0.6), r
            assert vsv.value(r + ".KFR", "kN/m") / asc == pytest.approx(vsv.value("inam2025.derived.KFR_over_Asc"), rel=6e-4), r
            assert vsv.value(r + ".Tu", "kN") / vsv.value(r + ".Ty", "kN") == pytest.approx(vsv.value("inam2025.derived.Tu_over_Ty"), abs=0.01), r

    def test_brb_segment_fractions_and_hardening_inputs(self):
        # Wrong implementation caught: transition fraction read as 0.6 or yield displacement in metres without conversion.
        s = sum(vsv.value(f"inam2025.brb.length_fraction.{p}") for p in ("yield", "transition", "elastic"))
        assert s == pytest.approx(1.0)
        assert vsv.value("inam2025.brb.length_fraction.yield") == pytest.approx(0.24)
        assert vsv.value("inam2025.brb.disp_yield", "m") == pytest.approx(0.00479)
        assert vsv.value("inam2025.brb.disp_ultimate", "mm") == pytest.approx(51.45)
        assert vsv.value("inam2025.brb.hardening_factor") == pytest.approx(1.3)
        assert vsv.value("inam2025.validation.3G.hardening_factor") == pytest.approx(1.38)

    def test_park_ang_component_index_matches_eq2_with_paper_beta(self):
        # Wrong implementation caught: beta E/Qy without dividing by delta_U, or delta_M/delta_U omitted.
        beta = vsv.value("inam2025.park_ang.beta")
        assert beta == pytest.approx(0.05)
        di = devices.park_ang_component_index(maximum_deformation=0.02, ultimate_deformation=0.05,
                                              yield_strength=100.0, hysteretic_energy=4.0, beta=beta)
        assert di == pytest.approx(0.02 / 0.05 + 0.05 * 4.0 / (100.0 * 0.05))   # 0.44
        # p. 34: at fixed histories DI is linear in beta; across the paper's range 0.03-0.15 only the energy term scales
        lo, hi = vsv.value("inam2025.park_ang.beta_range_low"), vsv.value("inam2025.park_ang.beta_range_high")
        d_lo = devices.park_ang_component_index(maximum_deformation=0.02, ultimate_deformation=0.05, yield_strength=100.0, hysteretic_energy=4.0, beta=lo)
        d_hi = devices.park_ang_component_index(maximum_deformation=0.02, ultimate_deformation=0.05, yield_strength=100.0, hysteretic_energy=4.0, beta=hi)
        assert (d_hi - 0.4) / (d_lo - 0.4) == pytest.approx(hi / lo)

    def test_table7_damage_thresholds(self):
        # Wrong implementation caught: thresholds shifted by one class (0.25 read as the minor/moderate upper bound of severe).
        t = [vsv.value(f"inam2025.t7.upper.{c}") for c in ("slight", "minor", "moderate", "severe")]
        assert t == pytest.approx([0.10, 0.25, 0.40, 1.00])

    def test_table4_sequences(self):
        # Wrong implementation caught: PGA and magnitude columns swapped (Table 4 prints PGA before magnitude).
        assert vsv.value("inam2025.t4.RSN230.pga", "g") == pytest.approx(0.44)
        assert vsv.value("inam2025.t4.RSN230.magnitude") == pytest.approx(6.1)
        assert vsv.value("inam2025.t4.RSN1752.ds595", "s") == pytest.approx(13.44)
        assert vsv.value("inam2025.t4.RSN716.arias", "m/s") == pytest.approx(0.094)
        assert len([k for k in vsv.keys("inam2025.t4.") if k.endswith(".pga")]) == 10

    def test_documented_discrepancies_present(self):
        # Wrong implementation caught: silently choosing Table A1 (2.683 s) over Table 2 (3.183 s) for the 24-storey wall core.
        assert vsv.value("inam2025.ta1.T1.24_SW.none") == pytest.approx(2.683)
        assert vsv.value("inam2025.t2.T1.24_SW.none") == pytest.approx(3.183)
        for k in ("table_a1_24sw_periods", "table_a1_minor_period_rounding", "text_24brb_ranking_vs_table6",
                  "text_m48sw1_least_drift_vs_table5", "table1_48story_column_rows", "gdi_sum_vs_eq4_weighted_mean"):
            assert vsv.get("inam2025.discrepancy." + k).meaning.startswith("DOCUMENTED_DISCREPANCY")


# --------------------------------------------------------------------------- L051 Hope, Bhandari and Lallotra 2025
class TestHope2025:
    M = ("BF", "CW", "1DO", "2DO", "3DO")

    def test_damper_table3_and_existing_register_citations(self):
        # Wrong implementation caught: Table 3 'initial stiffness' read as the effective stiffness (2204 kN/m) that
        # tools/build_component_parameter_register.py D03 compares against as 98831 kN/m.
        assert vsv.value("hope2025.t3.initial_stiffness", "kN/m") == pytest.approx(98831.0)
        assert vsv.value("hope2025.t3.effective_stiffness", "kN/m") == pytest.approx(2204.0)
        assert vsv.value("hope2025.t3.damping_exponent") == pytest.approx(0.3)
        assert vsv.value("hope2025.t3.damping_force", "kN") == pytest.approx(500.0)
        assert vsv.get("hope2025.t3.damping_coefficient_as_printed").printed_unit == "1"   # unit not converted, see discrepancy
        assert vsv.get("hope2025.discrepancy.damping_coefficient_unit").meaning.startswith("DOCUMENTED_DISCREPANCY")

    @pytest.mark.parametrize("storey", ("10", "15", "20"))
    def test_table6_performance_point_decreases(self, storey):
        # Wrong implementation caught: decrease computed relative to the new value ((BF - x)/x gives 70 percent for 0.499/0.849).
        bf = vsv.value(f"hope2025.t6.perf.{storey}.BF.idr_pct")
        for m in self.M[1:]:
            dec = 100.0 * (1.0 - vsv.value(f"hope2025.t6.perf.{storey}.{m}.idr_pct") / bf)
            assert dec == pytest.approx(vsv.value(f"hope2025.t6.perf.{storey}.{m}.pct"), abs=0.15), (storey, m)

    @pytest.mark.parametrize("storey", ("10", "15"))
    def test_table7_performance_point_decreases(self, storey):
        # Wrong implementation caught: displacement decrease taken from Table 8 (capacity-spectrum) displacements.
        bf = vsv.value(f"hope2025.t7.perf.{storey}.BF.disp", "mm")
        for m in self.M[1:]:
            dec = 100.0 * (1.0 - vsv.value(f"hope2025.t7.perf.{storey}.{m}.disp", "mm") / bf)
            assert dec == pytest.approx(vsv.value(f"hope2025.t7.perf.{storey}.{m}.pct"), abs=0.15), (storey, m)

    def test_table7_20storey_percentages_imply_a_435mm_base(self):
        # Documented: printed BF 432 mm does not give the printed percentages; 435 mm does (to 0.1).
        for base, ok in ((432.0, False), (vsv.value("hope2025.derived.t7_20storey_implied_bf_disp", "mm"), True)):
            errs = [abs(100.0 * (1.0 - vsv.value(f"hope2025.t7.perf.20.{m}.disp", "mm") / base) - vsv.value(f"hope2025.t7.perf.20.{m}.pct"))
                    for m in self.M[1:]]
            assert (max(errs) < 0.1) is ok
        assert vsv.value("hope2025.t7.perf.20.BF.disp", "mm") == pytest.approx(432.0)

    def test_table8_performance_points(self):
        # Wrong implementation caught: percentage computed from Table 7 displacements instead of Table 8's own.
        for storey in ("10", "15", "20"):
            bf = vsv.value(f"hope2025.t8.{storey}.BF.disp", "mm")
            for m in self.M[1:]:
                if (storey, m) == ("20", "2DO"):
                    continue   # documented: 41.05 computed vs 41.4 printed
                dec = 100.0 * (1.0 - vsv.value(f"hope2025.t8.{storey}.{m}.disp", "mm") / bf)
                assert dec == pytest.approx(vsv.value(f"hope2025.t8.{storey}.{m}.pct"), abs=0.15), (storey, m)

    def test_table5_performance_columns_10_and_20_are_swapped(self):
        # Documented: the 10-storey percentages follow from the 20-storey base shears and vice versa (Fig. 13 agrees with the percentages).
        # Wrong implementation caught: trusting the printed column labels (10-storey 3-DO 26101/16964 = 53.9, printed 81.7).
        def pct(col, m):
            return 100.0 * (vsv.value(f"hope2025.t5.perf.{col}.{m}.V", "kN") / vsv.value(f"hope2025.t5.perf.{col}.BF.V", "kN") - 1.0)
        for m in self.M[1:]:
            assert pct("20", m) == pytest.approx(vsv.value(f"hope2025.t5.perf.10.{m}.pct"), abs=0.2), m
            assert pct("10", m) == pytest.approx(vsv.value(f"hope2025.t5.perf.20.{m}.pct"), abs=0.2), m
            assert pct("15", m) == pytest.approx(vsv.value(f"hope2025.t5.perf.15.{m}.pct"), abs=0.2), m
        assert abs(pct("10", "3DO") - vsv.value("hope2025.t5.perf.10.3DO.pct")) > 20.0

    def test_capacity_curve_text_percentages(self):
        # Wrong implementation caught: displacement change written as an increase for the 10-storey case.
        t = lambda k: vsv.value("hope2025.capacity." + k)
        assert 100 * (t("10.1DO.V_kN") / t("10.BF.V_kN") - 1) == pytest.approx(t("10.1DO.V_pct"), abs=0.5)
        assert 100 * (1 - t("10.1DO.disp_mm") / t("10.BF.disp_mm")) == pytest.approx(t("10.1DO.disp_pct"), abs=0.5)
        assert 100 * (t("15.1DO.V_kN") / t("15.BF.V_kN") - 1) == pytest.approx(t("15.1DO.V_pct"), abs=0.5)
        assert 100 * (t("15.1DO.disp_mm") / t("15.BF.disp_mm") - 1) == pytest.approx(t("15.1DO.disp_pct"), abs=0.5)

    def test_table9_hinge_counts_and_model_inputs(self):
        # Wrong implementation caught: IO and CP columns swapped (10BF performance point 48 IO, 8 CP).
        assert vsv.value("hope2025.t9.perf.10.BF.IO") == 48 and vsv.value("hope2025.t9.perf.10.BF.CP") == 8
        assert vsv.value("hope2025.t9.collapse.20.3DO.CP") == 99
        assert vsv.value("hope2025.model.zone_factor") == pytest.approx(0.36)
        assert vsv.value("hope2025.model.response_reduction") == pytest.approx(5.0)
        assert vsv.value("hope2025.model.storey_height", "m") == pytest.approx(3.0)
        for k in ("table5_perf_columns_10_20_swapped", "table5_collapse_pct_not_reproducible", "table6_collapse_pct_not_reproducible",
                  "abstract_91pct_displacement", "beam_size_table_vs_text", "concrete_modulus_table_vs_text", "steel_modulus_units",
                  "iswb450_vs_table2_depth", "outrigger_heights_text", "fig10_caption_storeys"):
            assert vsv.get("hope2025.discrepancy." + k).meaning.startswith("DOCUMENTED_DISCREPANCY")


# --------------------------------------------------------------------------- L002 Akalp et al. 2026, ESM1 only
class TestAkalp2026Supplement:
    IDS = tuple(f"F{i}" for i in range(1, 12)) + tuple(f"D{i}" for i in range(1, 17))

    def test_27_buildings_with_four_labels(self):
        # Wrong implementation caught: building list taken from the EMF drawing order (which lists D-series labels before their curves).
        keys = vsv.keys("akalp2026_esm.")
        bld = {k.split(".")[1] for k in keys if not k.startswith("akalp2026_esm.discrepancy")}
        assert bld == set(self.IDS)
        for b in self.IDS:
            for q in ("dy_H_pct", "vy_W_pct", "dd_H_pct", "vd_W_pct"):
                assert vsv.get(f"akalp2026_esm.{b}.{q}").source == "L002"

    @pytest.mark.parametrize("bld,vals", [
        ("F1", (0.61, 8.1, 2.20, 11.7)),
        ("F5", (0.60, 6.4, 2.42, 11.2)),
        ("F10", (0.65, 18.9, 2.16, 27.3)),
        ("D7", (0.13, 16.8, 0.51, 24.0)),
        ("D10", (0.23, 17.2, 0.8, 22.4)),
        ("D16", (0.34, 11.0, 1.30, 16.1)),
    ])
    def test_panel_values(self, bld, vals):
        # Wrong implementation caught: labels assigned to panels in metafile drawing order (that order gives F10 = 0.49/8.1/1.95/14.1).
        got = tuple(vsv.value(f"akalp2026_esm.{bld}.{q}") for q in ("dy_H_pct", "vy_W_pct", "dd_H_pct", "vd_W_pct"))
        assert got == pytest.approx(vals)

    def test_target_beyond_yield_for_every_building(self):
        # Wrong implementation caught: yield and target labels interchanged (target drift then below yield drift).
        for b in self.IDS:
            assert vsv.value(f"akalp2026_esm.{b}.dd_H_pct") > vsv.value(f"akalp2026_esm.{b}.dy_H_pct")
            assert vsv.value(f"akalp2026_esm.{b}.vd_W_pct") > vsv.value(f"akalp2026_esm.{b}.vy_W_pct")
