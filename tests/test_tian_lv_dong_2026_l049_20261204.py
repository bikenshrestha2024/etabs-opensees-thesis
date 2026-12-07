"""Tian, Lv and Dong 2026, Buildings 16(18) 3751 (L049): hand-derivable checks of the printed equations, tables and counts.
[REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]
[REF L049 doi:10.3390/buildings16183751 Eqs. 1-6, Tables 1-5, Secs. 2.2-2.9]
Registry values and definitions only; the surrogate is reference material, no model behaviour is changed and no NLTHA or native acceptance is implied."""
import csv
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import steel_brace_models as sbm  # noqa: E402
from components.sections import tian_lv_dong_2026_circular_brace as T  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

S = "tian2026."
CLASSES = ("DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")


def v(key, unit=None):
    return vsv.value(S + key, unit)


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(S)
        self.assertEqual(len(ks), 496)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L049", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)

    def test_discrepancy_keys_carry_the_discrepancy_class(self):
        ks = vsv.keys(S + "discrepancy.")
        self.assertEqual(len(ks), 5)
        for k in ks:
            self.assertTrue(vsv.get(k).meaning.startswith("DOCUMENTED_DISCREPANCY: "), k)

    def test_unit_conversion_and_no_collision_with_other_brace_sources(self):
        self.assertAlmostEqual(v("database.length.2"), 5.0)  # 5000 mm in m
        self.assertAlmostEqual(v("database.length.2", "mm"), 5000.0)
        self.assertAlmostEqual(v("database.E"), 200000.0)  # 200 GPa printed, MPa canonical
        self.assertAlmostEqual(v("validation.length"), 3.07)
        self.assertTrue(all(vsv.get(k).source == "L090" for k in vsv.keys("karamanci2014.")))
        self.assertTrue(all(vsv.get(k).source == "L053" for k in vsv.keys("uriz2008.")))


class PrintedSteel02AndEq1(unittest.TestCase):
    def test_steel02_card_as_printed(self):
        c = T.steel02_fatigue_card()
        self.assertEqual((c["b"], c["R0"], c["cR1"], c["cR2"]), (0.005, 24.0, 0.925, 0.250))
        self.assertEqual((c["a1"], c["a2"], c["a3"], c["a4"]), (0.020, 1.000, 0.020, 1.000))
        self.assertEqual(c["fatigue_m"], -0.300)
        self.assertTrue(c["applicability"].startswith("REFERENCE_ONLY"))

    def test_published_sets_differ_and_are_not_mixed(self):
        # circular-tube set of L049 against the rectangular-HSS set of L090 and the specimen example of L053
        c, k, u = T.steel02_fatigue_card(), sbm.menegotto_pinto_parameters(), sbm.steel02_parameters(345.0, 200000.0)
        self.assertEqual((c["R0"], k["R0"], u["R0"]), (24.0, 22.0, 20.0))
        self.assertEqual((c["b"], k["b"], u["b"]), (0.005, 0.001, 0.003))
        self.assertEqual(c["cR1"], k["cR1"])      # all three print 0.925
        self.assertEqual(c["fatigue_m"], vsv.value("karamanci2014.fatigue.m"))  # -0.300 in both
        self.assertNotEqual(v("eq1.exp_efy"), vsv.value("karamanci2014.fatigue.exp_efy"))  # 0.201 against 0.303
        self.assertEqual(sbm.OPTIONS, (sbm.URIZ, sbm.KARAMANCI))  # no third option was added to the production brace module

    def test_eq1_unit_inputs_return_the_coefficient(self):
        self.assertAlmostEqual(T.fatigue_reference_strain_circular(1.0, 1.0, 1.0, 1.0), 0.748, places=12)

    def test_eq1_power_law_scaling(self):
        base = T.fatigue_reference_strain_circular(50.0, 20.0, 200000.0, 345.0)
        self.assertAlmostEqual(T.fatigue_reference_strain_circular(100.0, 20.0, 200000.0, 345.0) / base, 2.0 ** -0.399, places=12)
        self.assertAlmostEqual(T.fatigue_reference_strain_circular(50.0, 40.0, 200000.0, 345.0) / base, 2.0 ** -0.628, places=12)
        self.assertAlmostEqual(T.fatigue_reference_strain_circular(50.0, 20.0, 400000.0, 345.0) / base, 2.0 ** 0.201, places=12)

    def test_eq1_first_table3_section(self):
        # D = 135, t = 6, l = 3000, Fy = 345, E = 200000: logarithmic hand form
        ln = (math.log(0.748) - 0.399 * math.log(65.71) - 0.628 * math.log(22.5) + 0.201 * math.log(200000.0 / 345.0))
        self.assertAlmostEqual(T.fatigue_reference_strain_circular(65.71, 22.5, 200000.0, 345.0), math.exp(ln), places=12)
        self.assertAlmostEqual(math.exp(ln), 0.0716, places=4)

    def test_eq1_rejects_nonpositive_input(self):
        for bad in ((0.0, 22.5, 2e5, 345.0), (65.0, -1.0, 2e5, 345.0), (65.0, 22.5, 2e5, float("nan"))):
            with self.assertRaises(ValueError):
                T.fatigue_reference_strain_circular(*bad)


class Table3Sections(unittest.TestCase):
    def test_sixty_sections_with_printed_group_counts(self):
        secs = T.table3_sections()
        self.assertEqual(len(secs), 60)
        counts = {}
        for s in secs:
            counts[s["D_mm"]] = counts.get(s["D_mm"], 0) + 1
        self.assertEqual(counts, {135.0: 5, 145.0: 6, 155.0: 7, 165.0: 7, 175.0: 7, 185.0: 7, 195.0: 8, 205.0: 7, 215.0: 6})

    def test_printed_d_over_t_is_the_ratio(self):
        for s in T.table3_sections():
            self.assertAlmostEqual(s["D_mm"] / s["t_mm"], s["D_over_t"], delta=0.0051)
            self.assertAlmostEqual(T.diameter_to_thickness(s["D_mm"], s["t_mm"]), s["D_mm"] / s["t_mm"])

    def test_printed_lambda_is_l_over_r_with_k_one(self):
        for s in T.table3_sections():
            self.assertAlmostEqual(T.tube_slenderness(s["D_mm"], s["t_mm"], s["length_mm"]), s["slenderness"], delta=0.005)

    def test_radius_of_gyration_hand_value(self):
        # D = 135, t = 6: d = 123, r = sqrt(135^2 + 123^2)/4 = sqrt(33354)/4 = 45.6554 mm, 3000/45.6554 = 65.71
        self.assertAlmostEqual(T.radius_of_gyration_mm(135.0, 6.0), math.sqrt(33354.0) / 4.0, places=12)
        self.assertAlmostEqual(T.tube_slenderness(135.0, 6.0, 3000.0), 65.71, places=2)

    def test_screen_limits_and_ranges(self):
        secs = T.table3_sections()
        self.assertEqual(max(s["D_over_t"] for s in secs), 27.5)
        self.assertEqual(min(s["D_over_t"] for s in secs), 12.92)
        self.assertEqual((min(s["slenderness"] for s in secs), max(s["slenderness"] for s in secs)), (41.34, 67.67))
        self.assertLess(max(s["D_over_t"] for s in secs), v("table2.dt_limit.level1"))  # all below the smallest printed limit 38
        self.assertEqual([v(f"table2.dt_limit.level{i}") for i in (1, 2, 3, 4)], [38.0, 40.0, 40.0, 42.0])

    def test_validation_specimen_implied_radius(self):
        self.assertAlmostEqual(v("derived.validation_implied_radius_of_gyration"), v("validation.length", "mm") / v("validation.slenderness"))
        # standard 4.5 in outer diameter and 0.237 in wall (ASSUMED here, not printed in the paper) reproduce slenderness 80 within 0.1 percent
        lam = T.tube_slenderness(4.5 * 25.4, 0.237 * 25.4, 3070.0)
        self.assertAlmostEqual(lam, 80.0, delta=0.08)


class DatabaseAndSplit(unittest.TestCase):
    def test_counts_rebuilt_from_printed_factors(self):
        c = T.database_counts()
        self.assertEqual(c, dict(per_protocol=540, cyclic=1620, random=180, total=1800))
        self.assertEqual(c["per_protocol"], v("database.configurations_per_protocol"))
        self.assertEqual((c["cyclic"], c["random"], c["total"]), (v("database.cyclic_curves"), v("database.random_curves"), v("database.total_curves")))
        self.assertEqual(c["random"] // 3, v("derived.random_curves_per_fy"))

    def test_curve_split_counts_for_the_printed_database(self):
        sp = T.curve_split_counts(1800)
        self.assertEqual(sp, dict(test=360, train_total=1440, validation=144, fit=1296))
        self.assertEqual((sp["test"], sp["train_total"], sp["validation"], sp["fit"]),
                         (v("derived.curves_test"), v("derived.curves_train_total"), v("derived.curves_validation"), v("derived.curves_fit")))
        self.assertEqual(T.curve_split_counts(100), dict(test=20, train_total=80, validation=8, fit=72))

    def test_curve_split_rejects_bad_input(self):
        for bad in ((0,), (10.5,), (100, 1.5), (100, 0.2, 1.0)):
            with self.assertRaises(ValueError):
                T.curve_split_counts(*bad)

    def test_window_count_is_one_per_point(self):
        for n in (1, 5, 2100):
            self.assertEqual(T.n_windows(n), n)  # (n + 39) - 40 + 1
        self.assertEqual(T.n_windows(10, window=3, stride=2, pad_rows=2), 5)  # 12 rows -> (12 - 3) // 2 + 1
        self.assertEqual(T.n_windows(1, window=40, stride=1, pad_rows=0), 0)

    def test_sliding_windows_small_example(self):
        rows = [[1.0, 10.0], [2.0, 20.0], [3.0, 30.0], [4.0, 40.0]]
        w = T.sliding_windows(rows, window=3, stride=1, pad_rows=2)
        self.assertEqual(len(w), 4)
        self.assertEqual(w[0], [[0.0, 0.0], [0.0, 0.0], [1.0, 10.0]])
        self.assertEqual(w[1], [[0.0, 0.0], [1.0, 10.0], [2.0, 20.0]])
        self.assertEqual(w[3], [[2.0, 20.0], [3.0, 30.0], [4.0, 40.0]])  # window ending at t holds rows t-2..t
        self.assertEqual(len(T.sliding_windows([[1.0]] * 7)), 7)  # printed defaults: 40 / 1 / 39
        self.assertEqual(len(T.sliding_windows([[1.0]] * 7)[0]), 40)

    def test_sliding_windows_rejects_ragged_or_empty(self):
        with self.assertRaises(ValueError):
            T.sliding_windows([])
        with self.assertRaises(ValueError):
            T.sliding_windows([[1.0, 2.0], [3.0]])

    def test_minmax_uses_training_bounds_only(self):
        b = T.fit_minmax([[0.0, 5.0], [10.0, 5.0]])
        self.assertEqual(b, [(0.0, 10.0), (5.0, 5.0)])
        self.assertEqual(T.apply_minmax([[5.0, 5.0], [20.0, 7.0]], b), [[0.5, 0.0], [2.0, 0.0]])  # held-out value 20 lands above 1: no clipping
        with self.assertRaises(ValueError):
            T.apply_minmax([[1.0]], b)

    def test_printed_training_settings(self):
        self.assertEqual((v("ml.window_length"), v("ml.window_stride"), v("ml.padding_rows")), (40.0, 1.0, 39.0))
        self.assertEqual(v("ml.window_length") - 1, v("ml.padding_rows"))  # the padding forms exactly the first window
        self.assertEqual((v("ml.max_epochs"), v("ml.early_stopping_patience"), v("ml.batch_size"), v("ml.random_seed")), (200.0, 10.0, 64.0, 42.0))
        self.assertEqual((v("ml.input_features"), v("ml.input_features_time_aware")), (6.0, 7.0))
        self.assertAlmostEqual(v("ml.train_fraction") + v("ml.test_fraction"), 1.0)
        self.assertEqual([v(f"ml.hidden_units.{i}") for i in range(6)], [4.0, 8.0, 16.0, 32.0, 64.0, 128.0])
        self.assertEqual(v("ml.n_configurations"), v("ml.n_model_families") * 6.0)


class MetricFormulas(unittest.TestCase):
    Y = [1.0, 2.0, 3.0, 4.0]
    YH = [1.0, 2.0, 3.0, 6.0]

    def test_hand_values(self):
        # errors 0, 0, 0, -2: MAE 0.5, MSE 1, RMSE 1; SST = 2.25 + 0.25 + 0.25 + 2.25 = 5 so R2 = 1 - 4/5 = 0.2
        self.assertAlmostEqual(T.mean_absolute_error(self.Y, self.YH), 0.5)
        self.assertAlmostEqual(T.mean_squared_error(self.Y, self.YH), 1.0)
        self.assertAlmostEqual(T.root_mean_squared_error(self.Y, self.YH), 1.0)
        self.assertAlmostEqual(T.coefficient_of_determination(self.Y, self.YH), 0.2)
        self.assertAlmostEqual(T.peak_mean_squared_error_ek(self.Y, self.YH), 1.0)

    def test_rk2_hand_value_and_difference_from_r2(self):
        # m = 4: sum y yhat = 38, sum y = 10, sum yhat = 12, numerator (152 - 120)^2 = 1024;
        # sum y^2 = 30, sum yhat^2 = 50, denominator (120 - 100)(200 - 144) = 1120; Rk2 = 1024/1120
        self.assertAlmostEqual(T.peak_squared_correlation_rk2(self.Y, self.YH), 1024.0 / 1120.0)
        self.assertNotAlmostEqual(T.peak_squared_correlation_rk2(self.Y, self.YH), T.coefficient_of_determination(self.Y, self.YH))

    def test_perfect_and_mean_predictions(self):
        self.assertEqual(T.coefficient_of_determination(self.Y, self.Y), 1.0)
        self.assertAlmostEqual(T.coefficient_of_determination(self.Y, [2.5] * 4), 0.0)  # predicting the mean gives zero
        self.assertAlmostEqual(T.peak_squared_correlation_rk2(self.Y, [2 * y + 7 for y in self.Y]), 1.0)  # any affine map: correlation 1

    def test_rmse_is_sqrt_mse_and_mae_not_above_rmse(self):
        y, yh = [0.0, 3.0, -4.0, 10.0, 1.0], [1.0, 1.0, 1.0, 1.0, 1.0]
        self.assertAlmostEqual(T.root_mean_squared_error(y, yh) ** 2, T.mean_squared_error(y, yh))
        self.assertLessEqual(T.mean_absolute_error(y, yh), T.root_mean_squared_error(y, yh))

    def test_degenerate_inputs_raise(self):
        with self.assertRaises(ValueError):
            T.coefficient_of_determination([2.0, 2.0], [1.0, 3.0])
        with self.assertRaises(ValueError):
            T.mean_squared_error([1.0], [1.0, 2.0])
        with self.assertRaises(ValueError):
            T.mean_absolute_error([], [])
        with self.assertRaises(ValueError):
            T.peak_squared_correlation_rk2([1.0, 1.0], [1.0, 2.0])
        with self.assertRaises(ValueError):
            T.mean_squared_error([float("inf")], [1.0])


class PrintedTables(unittest.TestCase):
    def test_thirty_six_configurations_and_best_by_mae_and_r2(self):
        names = T.table4_names()
        self.assertEqual(len(names), 36)
        best = min(names, key=lambda n: T.table4_metrics(n)["mae"])
        self.assertEqual(best, "BiLSTM-128n")
        self.assertEqual(T.table4_metrics(best)["mae"], 128.72)
        self.assertEqual(max(T.table4_metrics(n)["r2"] for n in names), 0.978)
        self.assertEqual([n for n in names if T.table4_metrics(n)["r2"] == 0.978], ["BiLSTM-128n"])

    def test_sec_3_2_named_alternatives(self):
        self.assertEqual((T.table4_metrics("LSTM-64n")["mae"], T.table4_metrics("LSTM-64n")["r2"]), (136.07, 0.976))
        self.assertEqual((T.table4_metrics("GRU-2h32n")["mae"], T.table4_metrics("GRU-2h32n")["r2"]), (137.22, 0.976))
        self.assertEqual((T.table4_metrics("GRU-2h64n")["mae"], T.table4_metrics("GRU-2h64n")["r2"]), (136.03, 0.976))

    def test_time_aware_row_halves_the_error(self):
        a, b = T.table4_metrics("BiLSTM-128n"), T.table4_metrics("tBiLSTM-128n")
        self.assertEqual((b["mae"], b["mse"], b["rmse"], b["r2"]), (64.69, 7898.09, 88.87, 0.995))
        self.assertAlmostEqual(b["mae"] / a["mae"], 0.5026, places=3)
        self.assertAlmostEqual(b["mse"] / a["mse"], 0.2266, places=3)

    def test_rmse_equals_sqrt_mse_in_every_row_but_one(self):
        names = T.table4_names() + ["tBiLSTM-128n"]
        off = [n for n in names if abs(T.rmse_from_mse_deviation(n)) > 1e-4]
        self.assertEqual(off, ["LSTM-2h4n"])
        for n in names:
            m = T.table4_metrics(n)
            self.assertLessEqual(m["mae"], m["rmse"], n)

    def test_discrepancy_lstm2h4n_rmse(self):
        self.assertEqual(v("discrepancy.table4_lstm2h4n_rmse_printed"), 402.93)
        root = math.sqrt(T.table4_metrics("LSTM-2h4n")["mse"])
        self.assertAlmostEqual(root, 402.0281, places=3)
        self.assertAlmostEqual(root, v("discrepancy.table4_lstm2h4n_rmse_from_mse"), places=3)
        self.assertEqual(T.table4_metrics("LSTM-2h4n")["rmse"], 402.93)  # kept as printed

    def test_r2_and_mse_imply_one_test_variance(self):
        # R2 = 1 - MSE / Var(y): every row of the same test subset should imply about the same Var(y) (1.55e6 to 1.61e6 kN^2 from three-decimal R2)
        names = T.table4_names() + ["tBiLSTM-128n"]
        var = [T.table4_metrics(n)["mse"] / (1.0 - T.table4_metrics(n)["r2"]) for n in names]
        self.assertGreater(min(var), 1.53e6)
        self.assertLess(max(var), 1.62e6)
        self.assertAlmostEqual(T.table4_metrics("BiLSTM-128n")["mse"] / (1 - T.table4_metrics("BiLSTM-128n")["r2"]), v("derived.table4.implied_test_variance_kN2_bilstm128"), delta=1.0)

    def test_svr_settings_and_peak_indices(self):
        self.assertEqual([v(f"svr.peak_index.{i}") for i in range(12)], [3.0, 6.0, 7.0, 9.0, 10.0, 12.0, 13.0, 15.0, 16.0, 18.0, 19.0, 21.0])
        self.assertEqual(v("svr.n_peak_outputs"), 12.0)
        self.assertEqual((v("svr.c_min"), v("svr.c_max"), v("svr.gamma_min"), v("svr.gamma_max")), (1.0, 500.0, 0.001, 0.01))
        self.assertEqual((v("svr.pso_swarm_size"), v("svr.pso_max_iterations")), (10.0, 20.0))
        self.assertEqual((v("fusion.savgol_polyorder"), v("fusion.savgol_window")), (2.0, 7.0))
        self.assertLess(v("fusion.savgol_polyorder"), v("fusion.savgol_window"))  # a valid Savitzky-Golay setting

    def test_model_and_loading_values(self):
        self.assertEqual((v("model.n_subelements"), v("model.integration_points_per_subelement")), (8.0, 5.0))
        self.assertAlmostEqual(v("model.imperfection_ratio"), 1.0 / 1000.0)
        self.assertEqual((v("ground_motion.pga_unscaled"), v("ground_motion.frame_scale_pga"), v("loading.random_history_scale")), (0.286, 0.4, 0.5))
        self.assertAlmostEqual(v("database.parallel_elastic_modulus") / v("database.E"), 1e-6)


class ScopeAndIntegration(unittest.TestCase):
    def test_module_is_not_imported_by_production_code(self):
        needle = "tian_lv_dong_2026_circular_brace"
        users = []
        for p in list((ROOT / "components").rglob("*.py")) + list(ROOT.glob("[0-9][0-9]_*.py")):
            if p.name == needle + ".py":
                continue
            try:
                if needle in p.read_text(encoding="utf-8", errors="ignore"):
                    users.append(str(p.relative_to(ROOT)))
            except OSError:
                pass
        self.assertEqual(users, [])

    def test_register_limits_observed_consumption_to_the_reference_module(self):
        csv_path = ROOT / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv"
        with csv_path.open(encoding="utf-8", newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if r["Key"].startswith(S)]
        self.assertEqual(len(rows), 496)
        reference_module = Path(T.__file__).relative_to(ROOT).as_posix()
        for row in rows:
            if row["Check"] == "RUNTIME_CONSUMED":
                self.assertEqual(row["Consumer"].partition(" (")[0], reference_module, row["Key"])
            else:
                self.assertEqual(row["Check"], "NOT_APPLIED_TO_MODEL", row["Key"])

    def test_every_public_function_carries_a_ref_tag(self):
        src = (ROOT / "components" / "sections" / "tian_lv_dong_2026_circular_brace.py").read_text(encoding="utf-8")
        defs = re.findall(r"^def ([a-z]\w*)\(", src, flags=re.M)
        self.assertGreater(len(defs), 15)
        for name in defs:
            doc = getattr(T, name).__doc__ or ""
            self.assertIn("[REF docs/source/", doc, name)

    def test_applicability_statement(self):
        self.assertTrue(T.APPLICABILITY.startswith("REFERENCE_ONLY"))
        self.assertIn("not an NLTHA production input", T.APPLICABILITY)


if __name__ == "__main__":
    unittest.main()
