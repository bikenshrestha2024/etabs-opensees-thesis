"""Task 7 (plan 2): checks added after reading L041, L048, L042 and the TBI chapters 3.6-6 of L046.

Expected values are hand calculations on the papers' own printed inputs (beam theory, unit conversion, the printed
commentary arithmetic), or cross-checks between two papers / two tables, never a re-statement of the registered number alone.
Each test names the plausible wrong implementation (or wrong transcription) it rejects.
The task's three methodology papers register nothing numeric and its two unsupplied papers are NEEDS_CONTEXT (see the 20261205 edit records);
they are deliberately not named here so that the literature code map does not count them as cited in tests.
"""
from __future__ import annotations

import math

import pytest

from components.model import linear_shell_stiffness as lss
from components.sections import verified_source_values as vsv

_B = "bathe1985."
_D = "dvorkin1984."
_A = "alhaddad2020."


def _v(k, unit=None):
    return vsv.value(k, unit)


def _shoelace(pts):
    return 0.5 * sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))


# --------------------------------------------------------------------------- L041 Bathe and Dvorkin 1985
class TestBatheDvorkin1985:
    def test_sources_and_provenance(self):
        # Wrong implementation caught: values filed under L048 or without a provenance class.
        for k in (_B + "eq4.k_shear", _B + "fig3.node3.x", _B + "fig10.M_ratio.meshI", _B + "derived.fig6_root_moment"):
            v = vsv.get(k)
            assert v.source == "L041"
            assert v.meaning.split(":")[0] in ("DIRECT_PUBLISHED", "DERIVED_FROM_PUBLISHED")

    def test_eq4_shear_factor_through_existing_shell_candidate(self):
        # Hand calculation of Eq. (4) with the Fig. 3 patch data: Cb = E h^3 / (12 (1 - nu^2)), Cs = E h k / (2 (1 + nu)).
        # Wrong implementation caught: k = 1 (Cs 20 percent stiff) or a plate rigidity without the (1 - nu^2) factor.
        E, nu, h, k = _v(_B + "fig3.E"), _v(_B + "fig3.nu"), _v(_B + "fig3.t_thick"), _v(_B + "eq4.k_shear")
        assert k == pytest.approx(5.0 / 6.0, rel=1e-12)
        cand = lss.layered_elastic_candidate(E, nu, h, {f: 1.0 for f in lss.FIELDS}, property_name="L041 Fig. 3 patch", shear_correction=k)
        assert cand["D"][0][0] == pytest.approx(2.1e6 / (12.0 * 0.91), rel=1e-9)        # 192307.69
        assert cand["transverse_shear_kN_m"] == pytest.approx(2.1e6 * (5.0 / 6.0) / 2.6, rel=1e-9)  # 673076.92
        k1 = lss.layered_elastic_candidate(E, nu, h, {f: 1.0 for f in lss.FIELDS}, property_name="k = 1", shear_correction=1.0)
        assert k1["transverse_shear_kN_m"] / cand["transverse_shear_kN_m"] == pytest.approx(1.2)

    def test_patch_mesh_is_five_valid_quads_tiling_the_square(self):
        # Wrong transcription caught: swapped interior node coordinates give an inverted (negative-area) or non-convex element.
        n = {i: (_v(_B + f"fig3.node{i}.x"), _v(_B + f"fig3.node{i}.y")) for i in range(1, 9)}
        quads = ((2, 8, 6, 4), (8, 7, 5, 6), (7, 1, 3, 5), (1, 2, 4, 3), (4, 6, 5, 3))
        areas = []
        for q in quads:
            pts = [n[i] for i in q]
            a = _shoelace(pts)
            assert a > 0, q
            # convex: every turn has the same sign
            turns = [(b[0] - a_[0]) * (c[1] - b[1]) - (b[1] - a_[1]) * (c[0] - b[0]) for a_, b, c in zip(pts, pts[1:] + pts[:1], pts[2:] + pts[:2])]
            assert all(t > 0 for t in turns), q
            areas.append(a)
        assert sum(areas) == pytest.approx(100.0)
        assert min(areas) < 20.0 < max(areas)  # genuinely distorted, not a regular 2 x 2 split

    def test_fig6_thickness_matches_h_over_L_columns_and_root_moment(self):
        # Wrong transcription caught: thicknesses swapped between the h/L = 1/10 and 1/100 columns, or P read as 10.
        L = _v(_B + "fig6.L")
        assert _v(_B + "fig6.t_thick") / L == pytest.approx(0.1)
        assert _v(_B + "fig6.t_thin") / L == pytest.approx(0.01)
        assert _v(_B + "fig6.P") * L == pytest.approx(_v(_B + "derived.fig6_root_moment"))
        # errors grow with distortion a/b and stay below 3 percent
        for col in ("hL10", "hL100"):
            e = [_v(_B + f"fig6.err_pct.ab{ab}.{col}") for ab in ("1", "5", "58")]
            assert e == sorted(e) and e[-1] < 3.0

    def test_fig10_refinement_improves_distorted_results(self):
        # Paper's claim p. 380: a finer mesh is needed for stress resultants. Wrong transcription caught: Mesh I and II columns swapped.
        for q in ("w_ratio", "M_ratio"):
            assert abs(1 - _v(_B + f"fig10.{q}.meshII")) < abs(1 - _v(_B + f"fig10.{q}.meshI"))
        assert abs(1 - _v(_B + "fig10.M_ratio.meshI")) > abs(1 - _v(_B + "fig10.w_ratio.meshI"))

    def test_fig4_thickness_is_the_image_reading(self):
        # The OCR layer reads the Fig. 4 thickness as '50'; the image reads 5.0. Independent evidence: p. 380 says Figs. 3-11 consider
        # only thin and very thin plates, so radius/thickness must be well above 1. Wrong transcription caught: 50 gives R/t = 1.
        assert _v(_B + "fig4.radius") / _v(_B + "fig4.thickness") == pytest.approx(10.0)
        assert "image reads 5.0" in vsv.get(_B + "fig4.thickness").locator

    def test_fig12_cylinder_geometry_ratios(self):
        # Consistency guard on the Fig. 12 geometry: L = 2R and R/t = 100 as printed (15200, 7600, 76).
        # Wrong transcription caught: R 760 gives L/R = 20 and R/t = 10. (No printed result depends on R alone; guard only.)
        assert _v(_B + "fig12.L") / _v(_B + "fig12.R") == pytest.approx(2.0)
        assert _v(_B + "fig12.R") / _v(_B + "fig12.thickness") == pytest.approx(100.0)


# --------------------------------------------------------------------------- L048 Dvorkin and Bathe 1984
class TestDvorkinBathe1984:
    def test_same_patch_and_cantilever_data_as_L041(self):
        # Cross-paper check: both papers print the same patch-test and tip-moment data. Wrong transcription in either paper's keys fails.
        for a, b in (("fig4.E", "fig3.E"), ("fig4.nu", "fig3.nu"), ("fig4.t_thick", "fig3.t_thick"), ("fig4.t_thin", "fig3.t_thin"),
                     ("fig5.E", "fig5.E"), ("fig5.thickness", "fig5.thickness")):
            assert _v(_D + a) == _v(_B + b), (a, b)
        assert vsv.get(_D + "fig4.E").source == "L048"

    def test_fig6_root_bending_stress_at_gauss_station(self):
        # Hand calculation: sigma = 6 P L / (b t^2) at the surface, times r3 = 0.57735 at the Gauss station.
        # Wrong implementation caught: surface stress 6000 (r3 = 1) or a section modulus b t^2 / 12.
        P, L, b, t, r3 = (_v(_D + k) for k in ("fig6.P", "fig6.L", "fig6.width", "fig6.thickness", "fig6.r3_station"))
        sigma = 6.0 * P * L / (b * t * t) * r3
        assert sigma == pytest.approx(_v(_D + "fig6.tau22_root"), abs=0.01)
        # average transverse shear P / (b t), not the parabolic peak 1.5 P / (b t) = 15
        assert P / (b * t) == pytest.approx(_v(_D + "fig6.tau23"))

    def test_fig6d_thick_case_load_reads_400(self):
        # The thick distorted panel shows the same 3464.10 axis value, so P/t^2 must equal the thin case.
        # Wrong reading caught: 'P = 400 0' taken as 4000 gives 34641.
        thin = _v(_D + "fig6.P") / _v(_D + "fig6.thickness") ** 2
        thick = _v(_D + "fig6d.P_thick") / _v(_D + "fig6d.t_thick") ** 2
        assert thick == pytest.approx(thin)
        assert 4000.0 / _v(_D + "fig6d.t_thick") ** 2 == pytest.approx(10 * thin)

    @pytest.mark.parametrize("N,key", [(1, "t1.N1"), (4, "t1.N4")])
    def test_table1_is_constant_curvature_per_element(self, N, key):
        # Hand calculation: each element carries the constant curvature of its mid-length moment (the element represents only
        # constant bending exactly, L041 p. 380). Tip deflection sum_i (P/EI) a (L - x_mid,i)^2 over PL^3/3EI + PL/AG.
        # Wrong implementation caught: exact linear curvature (ratio 1.0) or nodal-end moments (ratio > 1).
        E, nu, t, b, L, P = (_v(_D + k) for k in ("fig6.E", "fig6.nu", "fig6.thickness", "fig6.width", "fig6.L", "fig6.P"))
        EI, AG = E * b * t ** 3 / 12.0, b * t * E / (2 * (1 + nu))
        a = L / N
        bend = sum(P / EI * a * (L - (i + 0.5) * a) ** 2 for i in range(N))
        ref = P * L ** 3 / (3 * EI) + P * L / AG
        assert (bend + P * L / AG) / ref == pytest.approx(_v(_D + key), abs=6e-4)

    def test_tables_6_and_7_agree_and_converge(self):
        # Wrong transcription caught: Table 7 4-node row not equal to Table 6 20 x 20 row, or a non-monotone convergence column.
        r = [_v(_D + f"t6.{m}.ratio") for m in ("5x5", "10x10", "20x20")]
        assert r == sorted(r) and r[-1] < 1.0
        assert _v(_D + "t7.4node.dof") == _v(_D + "t6.20x20.dof")
        assert _v(_D + "t7.4node.ratio") == _v(_D + "t6.20x20.ratio")
        assert _v(_D + "t7.16node.dof") > _v(_D + "t7.4node.dof")

    def test_table5_text_discrepancy_recomputed(self):
        # The text claims good agreement of the 4-node element with the experiment; recompute from Table 5.
        # Wrong implementation caught: trusting the text (4-node closer than DKT) fails at every location.
        ratios = []
        for i in range(1, 7):
            exp = _v(_D + f"t5.experimental.loc{i}")
            four, dkt = _v(_D + f"t5.4node.loc{i}"), _v(_D + f"t5.DKT.loc{i}")
            assert four < exp and abs(dkt - exp) < abs(four - exp), i
            ratios.append(four / exp)
        assert 0.78 < min(ratios) < 0.80 and 0.91 < max(ratios) < 0.92
        assert vsv.get(_D + "discrepancy.table5_text_vs_experiment").meaning.startswith("DOCUMENTED_DISCREPANCY")

    def test_table8_analytical_rotations_are_2pi_eta(self):
        # Fig. 11 plots phi/2pi against eta = ML/(2 pi EI); phi_analyt = 360 eta degrees, so steps 2/5/8 sit at eta 0.05/0.125/0.2,
        # inside the plotted 0-0.3 range. Wrong transcription caught: 18/45/72 attached to the wrong steps.
        etas = [_v(_D + f"t8.phi_analyt_deg.step{s}") / 360.0 for s in (2, 5, 8)]
        assert etas == pytest.approx([0.05, 0.125, 0.2])
        for q in ("phi", "u", "w"):  # distorted cubic element (Model I) locks far below the 4-node Model III
            for s in (2, 5, 8):
                assert _v(_D + f"t8.modelI.{q}.step{s}") < 0.2 < _v(_D + f"t8.modelIII.{q}.step{s}")


# --------------------------------------------------------------------------- L042 Alhaddad et al. 2020 (secondary summary)
class TestAlhaddad2020:
    def _rows(self):
        rows = {}
        for k in vsv.keys(_A + "t"):
            parts = k.split(".")
            if len(parts) == 4 and parts[3].startswith("x") and parts[3].endswith("_over_H"):
                rows.setdefault((parts[1], parts[2]), {})[int(parts[3][1:].split("_")[0])] = vsv.value(k)
        return rows

    def test_locations_are_fractions_and_increase_up_the_height(self):
        # Wrong transcription caught: a misplaced column (e.g. Table 8 [21] 'more flexible' 0.366 / 0.558 swapped) breaks the order.
        rows = self._rows()
        assert len(rows) >= 80
        for rid, xs in rows.items():
            seq = [xs[i] for i in sorted(xs)]
            assert all(0.0 < x <= 1.0 for x in seq), rid
            assert seq == sorted(seq) and len(set(seq)) == len(seq), rid
        # number of locations per table matches the table title (Tables 4-11)
        for t, n in ((4, 2), (5, 2), (6, 2), (7, 3), (8, 4), (9, 5), (10, 6), (11, 7)):
            assert all(len(xs) == n for (tt, _), xs in rows.items() if tt == f"t{t}"), t

    def test_table6_storey_dependent_ranges(self):
        # Table 6 ref. [14]: rows 5-8 (drift) and 11-14 (period) are 35, 30, 25, 20 storeys. Both lower and upper ends fall as the building
        # gets shorter, and for each storey count the period range starts no higher than the drift range.
        # Wrong transcription caught: two storey rows swapped, or the drift and period blocks interchanged (0.4 vs 0.34 at 35 storeys).
        lo = lambda r: _v(_A + f"t6.r{r}.x1_over_H.lo")
        hi = lambda r: _v(_A + f"t6.r{r}.x1_over_H.hi")
        for rows in ((5, 6, 7, 8), (11, 12, 13, 14)):
            assert [lo(r) for r in rows] == sorted((lo(r) for r in rows), reverse=True)
            assert [hi(r) for r in rows] == sorted((hi(r) for r in rows), reverse=True)
        for d, p in zip((5, 6, 7, 8), (11, 12, 13, 14)):
            assert lo(p) <= lo(d) and hi(p) <= hi(d), (d, p)

    def test_same_cited_study_has_same_height_across_tables(self):
        # Cross-table check: a study cited in several tables keeps its building height (e.g. [18] 260 m in Tables 1, 5, 7-11, [57] 288 m,
        # [111] 201 m, [17] and [45] 280 m). Refs [15] and [21] study several buildings; [16] and [58] differ in the paper (documented).
        # Wrong transcription caught: a mistyped H in any one row of a multiply cited study.
        heights = {}
        for k in vsv.keys(_A + "t"):
            if k.endswith(".H"):
                ref = vsv.get(k).locator.split("ref. [")[1].split("]")[0]
                heights.setdefault(ref, set()).add(vsv.value(k, "m"))
        differing = {r for r, h in heights.items() if len(h) > 1}
        # [15] and [21]: several buildings by design; [16] (136 / 153 m) and [58] (288 / 577.5 m): documented, unresolved
        assert differing == {"15", "21", "16", "58"}, differing
        assert heights["16"] == {136.0, 153.0} and heights["58"] == {288.0, 577.5}
        assert heights["18"] == {260.0} and heights["57"] == {288.0} and heights["111"] == {201.0}
        assert vsv.get(_A + "discrepancy.same_ref_different_height").meaning.startswith("DOCUMENTED_DISCREPANCY")

    def test_text_top_drift_rule_vs_table1(self):
        # Sec. 8.3(i): outrigger between 0 and 0.5H from the TOP for drift (X/H >= 0.5 from the bottom).
        # Recompute which single-outrigger top-drift rows of Tables 1-3 break the rule: only Table 1 ref. [57] (0.4).
        rows = self._rows()
        breaking = []
        for (t, r), xs in rows.items():
            if t in ("t1", "t2", "t3") and "top drift" in vsv.get(f"{_A}{t}.{r}.x1_over_H").meaning and xs[1] < 0.5:
                breaking.append((t, r, xs[1]))
        assert breaking == [("t1", "r3", 0.4)]
        assert vsv.get(_A + "discrepancy.top_drift_text_vs_table1").meaning.startswith("DOCUMENTED_DISCREPANCY")

    def test_guideline_numbers_and_scope(self):
        # Wrong transcription caught: 3.7 (damping) and 3.0 (drift) core/column ratios swapped.
        assert _v(_A + "s8.3.core_column_ratio") < _v(_A + "s8.3.core_column_ratio_5pct_damping")
        assert _v(_A + "s8.3.single_stiffness_lo") <= _v(_A + "s8.3.single_period") <= _v(_A + "s8.3.single_stiffness_hi")
        assert all(vsv.get(k).source == "L042" for k in vsv.keys(_A))
        # every value is a secondary review summary (not DIRECT_PUBLISHED); discrepancy flags are the only other class
        for k in vsv.keys(_A):
            cls = vsv.get(k).meaning.split(":")[0].split(" (")[0]
            assert cls in ("SECONDARY_REVIEW_SUMMARY", "DOCUMENTED_DISCREPANCY"), k
        assert not [k for k in vsv.keys(_A) if vsv.get(k).meaning.startswith("DIRECT_PUBLISHED")]


# --------------------------------------------------------------------------- L046 TBI 2017 additions (SUPPLEMENTARY_NOT_NBC)
class TestTBI2017Additions:
    def test_eq41_metric_coefficient_is_the_converted_feet_coefficient(self):
        # 0.36 / sqrt(H_ft) with H_ft = H_m / 0.3048 gives 0.36 sqrt(0.3048) / sqrt(H_m) = 0.1988 / sqrt(H_m), printed 0.20.
        # Wrong implementation caught: converting the coefficient linearly (0.36 x 0.3048 = 0.11) instead of by sqrt.
        c_ft, c_m = _v("tbi.damping.coeff_ft"), _v("tbi.damping.coeff_m")
        assert c_ft * math.sqrt(0.3048) == pytest.approx(c_m, rel=0.01)
        # the 5 percent cap binds below 51.84 ft; the MCE floor 0.025 binds above 207.36 ft (63.2 m)
        assert (c_ft / _v("tbi.damping.cap")) ** 2 == pytest.approx(51.84)
        assert (c_ft / _v("tbi.damping.mce_floor")) ** 2 * 0.3048 == pytest.approx(63.2, abs=0.05)

    def test_100_psf_threshold(self):
        # 100 lb/ft2 = 100 x 4.4482216 N / 0.09290304 m2 = 4788 Pa, printed 4.79 kN/m2. Wrong conversion caught: psi-based 689 kN/m2.
        assert 100 * 4.4482216152605 / 0.09290304 / 1000.0 == pytest.approx(_v("tbi.gravity.heavy_threshold", "kN/m2"), abs=0.005)

    def test_commentary_bias_factor_example(self):
        # Sec. 6.8.3 commentary arithmetic: B = 0.9 (1.5)(1.15); 0.75 B; 1.3 / (0.75 B). Wrong implementation caught: B = 1.0 gives 1.73.
        B = 0.9 * _v("tbi.mce.example.Rne_over_Rnexp") * _v("tbi.mce.example.Rnexp_over_Rn")
        assert B == pytest.approx(_v("tbi.mce.example.B"), abs=0.005)
        phiB = _v("tbi.mce.example.phi_wall_shear") * _v("tbi.mce.example.B")
        assert phiB == pytest.approx(_v("tbi.mce.example.phiB"), abs=0.005)
        assert _v("tbi.mce.eq63_QT_factor") / _v("tbi.mce.example.phiB") == pytest.approx(_v("tbi.mce.example.QT_factor"), abs=0.005)
        assert _v("tbi.mce.eq63_QT_factor") / 0.75 > 1.7

    def test_drift_limits_are_nested(self):
        # SLE < MCE mean < MCE single-record unacceptable; residual mean < residual unacceptable.
        assert _v("tbi.sle.drift_limit") < _v("tbi.mce.mean_transient_drift") < _v("tbi.limit.drift.transient")
        assert _v("tbi.mce.mean_residual_drift") < _v("tbi.limit.drift.residual")

    def test_coupling_beam_shear_matches_table_shear_column(self):
        # Table 4-3 prints 0.4 EcAg shear for coupling beams, beams and columns at both levels; 0.4 is G/Ec for nu = 0.25.
        # Wrong transcription caught: 0.04 (or 0.2, the MCER wall value) for the coupling beam.
        cb = _v("tbi.stiff.coupling_beam.shear")
        for k in ("tbi.stiff.beam.service.shear", "tbi.stiff.beam.nonlinear.shear", "tbi.stiff.column.nonlinear.shear"):
            assert cb == _v(k), k
        assert cb == pytest.approx(1.0 / (2.0 * (1.0 + 0.25)))
        assert cb != _v("tbi.stiff.wall.nonlinear.shear")

    def test_coupling_beam_cap_binds_above_span_ratio(self):
        # 0.07 (l/h) EcIg <= 0.3 EcIg: the cap governs for l/h > 0.3/0.07 = 4.29.
        assert _v("tbi.stiff.coupling_beam.flexural_cap") / _v("tbi.stiff.coupling_beam.flexural_coeff") == pytest.approx(4.2857, abs=1e-3)

    def test_strain_limit_locator_corrected_and_reference_only(self):
        # Correction: the wall strain guidance is in the 6.8.2 commentary (p. 6-8), not Section 6.9.
        for k in vsv.keys("tbi.limit."):
            if "eps" in k or "residual_ratio" in k:
                assert "6.8.2" in vsv.get(k).locator and vsv.get(k).locator.count("6.9") <= 1, k
        for k in ("tbi.damping.coeff_m", "tbi.gravity.L_factor", "tbi.records.mce_pairs_min", "tbi.mce.mean_transient_drift"):
            assert vsv.get(k).meaning.startswith("SUPPLEMENTARY_NOT_NBC") and vsv.get(k).source == "L046"
        # the expected-gravity combination is explicitly not the thesis 1.0D+1.0L benchmark
        assert "NOT the thesis 1.0D+1.0L" in vsv.get("tbi.gravity.D_factor").meaning
