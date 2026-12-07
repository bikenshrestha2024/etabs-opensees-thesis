"""Pure-path stage-layout consistency; no ETABS/OpenSees executable required."""
import tempfile
import json
import unittest
from pathlib import Path
from components.inputs.output_contract import create_case_run
from components.inputs.output_layout import (
    canonical_gravity_run_root, export_root_for, result_roots,
    review_snapshots_for, STAGE_FOLDERS, write_stage_index,
)


class OutputLayoutTests(unittest.TestCase):
    def test_all_stages_use_one_selected_export(self):
        with tempfile.TemporaryDirectory() as td:
            selected = Path(td) / "ETABS 11-14-2026" / "2"
            legacy = selected / "OpenSees_Analysis_Results" / "ULS_Third_Floor_Model"
            for stage, folder in STAGE_FOLDERS.items():
                self.assertEqual(
                    review_snapshots_for(legacy, stage),
                    selected / folder / "REVIEW_SNAPSHOTS"
                )

    def test_legacy_or_canonical_input_same_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "export"
            legacy = root / "OpenSees_Analysis_Results" / "ULS" / "case_1"
            existing = root / "03_ESM" / "REVIEW_SNAPSHOTS" / "old_run"
            self.assertEqual(export_root_for(legacy), root)
            self.assertEqual(export_root_for(existing), root)
            self.assertEqual(review_snapshots_for(existing, "ESM"),
                             root / "03_ESM" / "REVIEW_SNAPSHOTS")
            self.assertEqual(review_snapshots_for(root, "ESM"),
                             root / "03_ESM" / "REVIEW_SNAPSHOTS")
            self.assertFalse(root.exists())

    def test_new_gravity_write_uses_one_canonical_case_root(self):
        with tempfile.TemporaryDirectory() as td:
            export = Path(td) / "case 3"
            old = export / "OpenSees_Analysis_Results" / "ULS_Third_Floor"
            new = export / "02_GRAVITY" / "RUNS" / "ULS_Third_Floor"
            self.assertEqual(canonical_gravity_run_root(old), new)
            self.assertEqual(canonical_gravity_run_root(old / "Gravity_Reaction_Diagnostic" / "prior"), new)
            self.assertEqual(canonical_gravity_run_root(new), new)
            external = export / "my_custom_gravity"
            self.assertEqual(canonical_gravity_run_root(external), external)
            self.assertFalse(new.exists())
            self.assertFalse(old.exists())

    def test_contract_case_names_do_not_select_a_different_export_root(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            modal = root / STAGE_FOLDERS["MODAL"]
            for case_id in ("03_ESM", "06_LINEAR_TH", "REVIEW_MAIN",
                            "OpenSees_Analysis_Results"):
                with self.subTest(case_id=case_id):
                    run = create_case_run(root, "MODAL", case_id, state="ULS")
                    results = run / "02_RESULTS"
                    self.assertEqual(export_root_for(results), root)
                    self.assertEqual(result_roots(results, stages=("MODAL",)), (modal,))
                    self.assertEqual(review_snapshots_for(results, "MODAL"),
                                     modal / "REVIEW_SNAPSHOTS")
                    self.assertEqual(canonical_gravity_run_root(results), results)

    def test_compact_run_descendants_keep_the_outer_stage_owner(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            run = create_case_run(root, "LTHA", "trial", state="04_MODAL",
                                  run_layout="STATE_RUN")
            nested = run / "02_RESULTS" / "03_ESM" / "RUNS" / "auxiliary"
            self.assertEqual(export_root_for(nested), root)
            self.assertFalse(nested.exists())

    def test_stage_index_preserves_private_inputs_and_does_not_infer_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "case_2"
            root.mkdir()
            (root / "source.EDB").write_bytes(b"original model")
            (root / "01_ETABS_EXPORT").mkdir()
            (root / "02_GRAVITY" / "REVIEW_SNAPSHOTS" / "run_a").mkdir(parents=True)
            (root / "03_ESM" / "REVIEW_SNAPSHOTS" / "run_b").mkdir(parents=True)
            (root / "OpenSees_Analysis_Results").mkdir()
            index_path = write_stage_index(root)
            idx = json.loads(index_path.read_text(encoding="utf-8"))
            self.assertEqual(idx["schema"], "THESIS_STAGE_INDEX_V1")
            self.assertTrue(idx["legacy_analysis_results_present"])
            self.assertEqual({x["stage"] for x in idx["stages"]}, set(STAGE_FOLDERS))
            self.assertEqual(
                {x["stage"] for x in idx["auxiliary_stages"]},
                {"MODEL", "ETABS_COMPARISONS", "SOFTWARE_DIAGNOSTICS", "UPLOAD_PACKAGES"})
            stages = {x["stage"]: x for x in idx["stages"]}
            self.assertEqual(stages["GRAVITY"]["review_snapshot_count"], 1)
            self.assertEqual(stages["ESM"]["latest_review_folder"],
                             "03_ESM/REVIEW_SNAPSHOTS/run_b")
            self.assertEqual(stages["ESM"]["engineering_status"],
                             "NOT_ASSESSED_BY_FILE_INDEX")
            self.assertFalse(stages["NLTHA"]["present"])
            self.assertEqual((root / "source.EDB").read_bytes(), b"original model")
            self.assertNotIn("original model", index_path.read_text())

    def test_first_stage_index_includes_its_own_export_manifest_directory(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            index = write_stage_index(root)
            rows = json.loads(index.read_text(encoding="utf-8"))["stages"]
            etabs = next(row for row in rows if row["stage"] == "ETABS_EXPORT")
            self.assertTrue(etabs["present"])
            self.assertEqual(etabs["output_folders"], {"00_MANIFEST": "01_ETABS_EXPORT/00_MANIFEST"})
            self.assertFalse((root / "02_GRAVITY").exists())

    def test_stage_index_locates_canonical_outputs_and_review_links(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stage = root / "03_ESM"
            for section in ("RUNS", "STATUS", "REVIEW_SNAPSHOTS", "07_EXPORT_ZIP", "random_old_backup"):
                (stage / section).mkdir(parents=True)
            (stage / "07_EXPORT_ZIP" / "LATEST_ESM_REVIEW.txt").write_text("private path", encoding="utf-8")
            (stage / "REVIEW_SNAPSHOTS" / "LATEST_ESM_COMBINED_EXPORT.txt").write_text("private folder", encoding="utf-8")
            index = write_stage_index(root).read_text(encoding="utf-8")
            esm = next(row for row in json.loads(index)["stages"] if row["stage"] == "ESM")
            self.assertEqual(esm["output_folders"], {
                "RUNS": "03_ESM/RUNS", "STATUS": "03_ESM/STATUS",
                "REVIEW_SNAPSHOTS": "03_ESM/REVIEW_SNAPSHOTS", "07_EXPORT_ZIP": "03_ESM/07_EXPORT_ZIP",
            })
            self.assertEqual(esm["latest_indicators"], [
                "03_ESM/07_EXPORT_ZIP/LATEST_ESM_REVIEW.txt", "03_ESM/REVIEW_SNAPSHOTS/LATEST_ESM_COMBINED_EXPORT.txt",
            ])
            self.assertNotIn("private path", index)

    def test_stage_index_rejects_linked_export_root(self):
        with tempfile.TemporaryDirectory() as td:
            actual=Path(td)/"original"
            actual.mkdir()
            alias=Path(td)/"linked_export"
            try:
                alias.symlink_to(actual,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Host does not allow directory symlinks")
            with self.assertRaisesRegex(ValueError,"linked export root"):
                write_stage_index(alias)
            self.assertFalse((actual/"01_ETABS_EXPORT").exists())

    def test_stage_index_reports_linked_legacy_and_uses_safe_esm_pointer(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"case"
            root.mkdir()
            etabs_manifest=root/"01_ETABS_EXPORT"/"00_MANIFEST"
            etabs_manifest.mkdir(parents=True)
            esm=root/"03_ESM"/"REVIEW_SNAPSHOTS"
            esm.mkdir(parents=True)
            general=esm/"LATEST_ORGANIZED_RESULT.txt"
            general.write_text("local snapshot id",encoding="utf-8")
            outside=Path(td)/"outside"
            outside.mkdir()
            target=outside/"PRIVATE.txt"
            target.write_text("private model",encoding="utf-8")
            try:
                (esm/"LATEST_ESM_COMBINED_EXPORT.txt").symlink_to(target)
                (root/"OpenSees_Analysis_Results").symlink_to(outside,
                                                              target_is_directory=True)
                (etabs_manifest/"FOLDER_AUDITS").symlink_to(outside,
                                                            target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Host does not allow symbolic links")
            path=write_stage_index(root)
            manifest=json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(manifest["legacy_analysis_results_present"])
            self.assertTrue(manifest["legacy_analysis_results_link_refused"])
            etabs_row=next(row for row in manifest["stages"] if row["stage"]=="ETABS_EXPORT")
            self.assertNotIn("FOLDER_AUDITS", etabs_row["output_folders"])
            esm_row=next(row for row in manifest["stages"] if row["stage"]=="ESM")
            self.assertEqual(esm_row["latest_pointer"],
                             "03_ESM/REVIEW_SNAPSHOTS/LATEST_ORGANIZED_RESULT.txt")
            self.assertNotIn("private model",path.read_text(encoding="utf-8"))
            self.assertEqual(target.read_text(encoding="utf-8"),"private model")

    def test_unknown_stage_fails_closed(self):
        with self.assertRaises(ValueError):
            review_snapshots_for("D:/thesis/export", "gravity2")


if __name__ == "__main__":
    unittest.main()


def test_stage_index_refuses_linked_destination_file(tmp_path):
    import pytest
    root = tmp_path / "export"
    folder = root / "01_ETABS_EXPORT" / "00_MANIFEST"
    folder.mkdir(parents=True)
    outside = tmp_path / "external.json"
    outside.write_text("retain")
    output = folder / "analysis_stage_index.json"
    try:
        output.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable")
    with pytest.raises(ValueError, match="linked"):
        write_stage_index(root)
    assert output.is_symlink()
    assert outside.read_text() == "retain"
