"""Regression tests for published 32/76/97 gravity evidence navigation."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from components.gravity.reaction_case_registry import publish_gravity_case_index


class OrganizedGravityCaseTests(unittest.TestCase):
    def test_three_cases_are_separate_and_original_outputs_are_untouched(self):
        with tempfile.TemporaryDirectory() as temp:
            selection = Path(temp)
            results = selection / "OpenSees_Analysis_Results" / "ULS_model"
            results.mkdir(parents=True)
            strategies = {
                "ETABS_NONZERO_REACTION_DIAGNOSTIC": 32,
                "ETABS_SOURCE_SUPPORTS": 76,
                "CONTINUOUS_WALL_BASE_FIXED": 97,
            }
            for strategy, count in strategies.items():
                native = results / "legacy" / strategy
                native.mkdir(parents=True)
                native_result = native / "Gravity_Result_V110.json"
                native_result.write_text('{"ok":true}', encoding="utf-8")
                (native / "Gravity_Reactions_V123.png").write_bytes(b"plot-unchanged")
                record = {
                    "result_path": str(native_result),
                    "scenario": strategy,
                    "profile": "GRAVITY_1.0D_1.0L",
                    "support_count": count,
                    "model_sha256": "a" * 64,
                    "applied_load_kN": 100.0,
                    "summed_reaction_kN": 100.0,
                    "equilibrium_error_percent": 0.0,
                }
                published = publish_gravity_case_index(results, record)
                summary = json.loads(published.read_text())
                self.assertEqual(summary["support_count"], count)
                self.assertEqual(summary["support_strategy"], strategy)
                self.assertEqual(Path(summary["result_path"]), native_result)
                self.assertEqual(published.parent.name,strategy)
                self.assertEqual(published.parent.parent.name,"CASES")
                self.assertFalse((published.parent / "Gravity_Reactions_V123.png").exists())
                self.assertEqual((native / "Gravity_Reactions_V123.png").read_bytes(), b"plot-unchanged")
                self.assertEqual(native_result.read_text(), '{"ok":true}')
            for strategy in strategies:
                self.assertTrue((selection / "02_GRAVITY" / "00_INDEXES" / "CASES" / strategy).is_dir())

    def test_canonical_gravity_run_does_not_create_nested_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            selection = Path(temp)
            canonical = selection / "02_GRAVITY" / "RUNS" / "ULS" / "X"
            native = canonical / "20261115T000000Z"
            native.mkdir(parents=True)
            result = native / "Gravity_Result_V110.json"
            result.write_text('{"ok":true}', encoding="utf-8")
            record = {
                "result_path": str(result),
                "scenario": "ETABS_NONZERO_REACTION_DIAGNOSTIC",
                "profile": "AS_CONFIGURED",
                "support_count": 32,
                "model_sha256": "a" * 64,
                "applied_load_kN": 100.0,
                "summed_reaction_kN": 100.0,
                "equilibrium_error_percent": 0.0,
            }
            published = publish_gravity_case_index(canonical, record)
            self.assertEqual(published.parent.parent.parent.parent, selection / "02_GRAVITY")
            self.assertTrue((selection / "02_GRAVITY" / "00_INDEXES" / "LATEST_GRAVITY_CASES.json").exists())
            self.assertFalse((canonical / "02_GRAVITY").exists())
            self.assertEqual(result.read_text(), '{"ok":true}')




class GravityIndexPathTests(unittest.TestCase):
    def setUp(self):
        from components.gravity import output_ownership
        self.owner = output_ownership
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'case'
        self.root.mkdir()
        self.outside = Path(temp.name) / 'private.json'
        self.outside.write_text('private')
        self.name = 'Gravity_Case_Reaction_Index.json'

    def link(self, path, target, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError):
            self.skipTest('Host does not allow symbolic links')

    def test_canonical_link_refused_for_read_and_write(self):
        section = self.root / '00_INDEXES'
        section.mkdir()
        self.link(section / self.name, self.outside)
        for action in (lambda: self.owner.index_path(self.root, self.name, create=True),
                       lambda: self.owner.existing_index(self.root, self.name)):
            with self.subTest(action=action), self.assertRaises(ValueError):
                action()
        self.assertEqual(self.outside.read_text(), 'private')

    def test_legacy_link_refused(self):
        self.link(self.root / self.name, self.outside)
        with self.assertRaises(ValueError):
            self.owner.existing_index(self.root, self.name)

    def test_linked_section_refused_without_creation(self):
        outside = self.outside.parent / 'foreign'
        outside.mkdir()
        self.link(self.root / '00_INDEXES', outside, directory=True)
        with self.assertRaises(ValueError):
            self.owner.index_path(self.root, self.name)

    def test_dot_aliases_refused(self):
        for name in ('.', '..', 'index.json.'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.owner.index_path(self.root, name, create=True)
        self.assertFalse((self.root / '00_INDEXES').exists())

    def test_junction_section_refused_before_resolution(self):
        section = self.root / '00_INDEXES'
        with patch.object(Path, 'is_junction', lambda path: path == section,
                          create=True):
            with self.assertRaisesRegex(ValueError, 'junction'):
                self.owner.index_path(self.root, self.name, create=True)
        self.assertFalse(section.exists())

    def test_canonical_and_flat_regular_files(self):
        flat = self.root / self.name
        flat.write_text('legacy')
        self.assertEqual(self.owner.existing_index(self.root, self.name), flat)
        self.assertFalse((self.root / '00_INDEXES').exists())
        canonical = self.owner.index_path(self.root, self.name, create=True)
        canonical.write_text('new')
        self.assertEqual(self.owner.existing_index(self.root, self.name), canonical)
        self.assertEqual(flat.read_text(), 'legacy')

if __name__ == "__main__":
    unittest.main()
