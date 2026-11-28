"""User-entered project site file reused by the NBC clause calculator and ESM."""
import json
import tempfile
import unittest
from pathlib import Path

from components.nbc105.project_prefill import build_project_context, prefill_template
from components.nbc105.project_site import (
    SITE_FILE_NAME, save_project_site, read_project_site, site_context)


class ProjectSiteFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def save(self, **overrides):
        values = dict(district="Kathmandu", municipality="Kirtipur", ward="",
                      z=0.35, soil="C", importance_factor_i=1.0,
                      z_source="Annex C municipality table")
        values.update(overrides)
        return save_project_site(self.root, **values)

    def test_roundtrip_and_file_location(self):
        path = self.save()
        self.assertEqual(path, self.root / SITE_FILE_NAME)
        site = read_project_site(self.root)
        self.assertEqual((site["district"], site["municipality"], site["z"],
                          site["soil"], site["importance_factor_i"]),
                         ("Kathmandu", "Kirtipur", 0.35, "C", 1.0))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema"],
                         "NBC105_PROJECT_SITE_V1")

    def test_missing_file_reads_as_none(self):
        self.assertIsNone(read_project_site(self.root))

    def test_values_are_validated_before_saving(self):
        for bad in (dict(z=0.5), dict(z=0.0), dict(z="x"), dict(soil="F"),
                    dict(municipality="  "), dict(importance_factor_i=0),
                    dict(importance_factor_i=float("nan"))):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.save(**bad)
                self.assertFalse((self.root / SITE_FILE_NAME).exists())

    def test_overwrite_replaces_values_and_leaves_no_temp_file(self):
        self.save()
        self.save(municipality="Lalitpur", z=0.4)
        self.assertEqual(read_project_site(self.root)["municipality"], "Lalitpur")
        self.assertEqual([p.name for p in self.root.iterdir()], [SITE_FILE_NAME])

    def test_malformed_file_raises_on_read_but_context_ignores_it(self):
        (self.root / SITE_FILE_NAME).write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_project_site(self.root)
        self.assertEqual(build_project_context(self.root), {})

    def test_wrong_schema_or_out_of_range_file_is_rejected(self):
        (self.root / SITE_FILE_NAME).write_text(
            json.dumps({"schema": "OTHER", "municipality": "X", "z": 0.3, "soil": "C",
                        "importance_factor_i": 1.0}), encoding="utf-8")
        with self.assertRaises(ValueError):
            read_project_site(self.root)

    def test_context_fills_site_names_and_marks_soil_unverified(self):
        self.save(ward="3")
        ctx = build_project_context(self.root)  # no story ledger present
        self.assertEqual(ctx["z"]["value"], 0.35)
        self.assertEqual(ctx["soil"]["value"], "C")
        self.assertEqual(ctx["district"]["value"], "Kathmandu")
        self.assertEqual(ctx["municipality"]["value"], "Kirtipur")
        self.assertEqual(ctx["ward"]["value"], "3")
        self.assertEqual(ctx["importance_factor_i"]["value"], 1.0)
        self.assertIn("Vs,30", ctx["soil"]["note"])
        for entry in ctx.values():
            self.assertIn(SITE_FILE_NAME, entry["source"])

    def test_blank_ward_and_district_are_not_invented(self):
        self.save(district="", ward="")
        ctx = build_project_context(self.root)
        self.assertNotIn("district", ctx)
        self.assertNotIn("ward", ctx)
        self.assertIn("municipality", ctx)

    def test_prefill_uses_site_values_for_clause_four_template(self):
        self.save()
        template = {"district": None, "municipality": None, "ward": None}
        filled, _prov, unresolved = prefill_template(template, build_project_context(self.root))
        self.assertEqual((filled["district"], filled["municipality"]), ("Kathmandu", "Kirtipur"))
        self.assertEqual(unresolved, ["ward"])

    def test_site_context_helper_matches_file(self):
        self.save()
        self.assertEqual(site_context(read_project_site(self.root), self.root)["z"]["value"], 0.35)


class SiteWiringTests(unittest.TestCase):
    """tkinter and the ESM GUI cannot run headless, so check the wiring from source."""

    @classmethod
    def setUpClass(cls):
        base = Path(__file__).resolve().parents[1] / "components"
        cls.panel = (base / "ui" / "nbc105_settings_panel.py").read_text(encoding="utf-8-sig")
        cls.esm = (base / "equivalent_static" / "calculation_and_gui.py").read_text(encoding="utf-8-sig")

    def test_dialog_has_project_site_form_that_saves_the_file(self):
        self.assertIn("Project site", self.panel)
        self.assertIn("save_project_site(", self.panel)

    def test_esm_reads_site_values_at_start_and_saves_them_after_a_run(self):
        self.assertIn("read_project_site(", self.esm)
        self.assertIn("save_project_site(", self.esm)


if __name__ == "__main__":
    unittest.main()
