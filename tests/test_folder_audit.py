"""Local filesystem tests: do not access any ETABS installation or external network."""
import json
import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from components.inputs.export_mirror import export_mirror
from components.inputs.folder_audit import audit_export_structure, write_folder_audit


def test_existing_nonfile_mirror_destination_is_a_conflict(tmp_path):
    source = tmp_path / "model.json"
    source.write_text("{}", encoding="utf-8")
    destination = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE" / source.name
    destination.mkdir(parents=True)

    report = audit_export_structure(tmp_path)

    assert report["missing_categorized_copies"] == []
    assert report["conflicting_categorized_copies"][0]["source"] == source.name
    assert report["mirror_pairs_metadata_conflict"] == 1
    assert report["mirror_pairs_hash_checked"] == 0
    assert destination.is_dir()


class FolderAuditTests(unittest.TestCase):
    def test_numbered_mirror_uses_the_same_export_owner_as_the_audit(self):
        launcher = Path(__file__).resolve().parents[1] / "04_AUDIT_EXPORT_FOLDERS.py"
        main = runpy.run_path(str(launcher))["main"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            nested = root / "04_MODAL" / "RUNS" / "ULS"
            nested.mkdir(parents=True)
            name = "OpenSees_Element_Connectivity.json"
            (root / name).write_text('{"nodes": [1]}', encoding="utf-8")

            report, _ = main([str(nested), "--mirror"])
            self.assertFalse((nested / "01_ETABS_EXPORT").exists())
            self.assertTrue((root / "01_ETABS_EXPORT" / "02_MAPPING" / name).is_file())
            self.assertTrue(report.is_file())

    def test_audit_missing_mirror_and_legacy_without_mutation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "ETABS" / "Case_3"
            root.mkdir(parents=True)
            source = root / "OpenSees_Element_Connectivity.json"
            source.write_text('{"nodes":[1]}', encoding="utf-8")
            edb = root / "source.EDB"
            edb.write_bytes(b"DO NOT TOUCH")
            sidecar = root / "Model_Data.json.processing.json"
            sidecar.write_text('{"stage":"working"}', encoding="utf-8")
            (root / "OpenSees_Analysis_Results" / "ULS_3").mkdir(parents=True)
            before = source.read_bytes()
            result = audit_export_structure(root)
            self.assertEqual(result["schema"], "THESIS_FOLDER_AUDIT_V1")
            self.assertEqual(result["missing_categorized_copies"],
                             ["OpenSees_Element_Connectivity.json"])
            self.assertEqual(result["legacy_analysis_case_folders"], ["ULS_3"])
            self.assertIn(sidecar.name, result["excluded_processing_sidecars"])
            self.assertFalse((root / "01_ETABS_EXPORT").exists())
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(edb.read_bytes(), b"DO NOT TOUCH")

    def test_copy_mirror_then_audit_detects_zero_conflicts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "OpenSees_Element_Connectivity.json"
            source.write_text('{"verified":true}', encoding="utf-8")
            sidecar = root / "OpenSees_Element_Connectivity.json.processing.json"
            sidecar.write_text('{"working":true}', encoding="utf-8")
            (root / "secret.EDB").write_bytes(b"PRIVATE")
            export_mirror(root)
            self.assertFalse(any((root / "01_ETABS_EXPORT").rglob(sidecar.name)))
            result = audit_export_structure(root, verify_copies=True)
            self.assertFalse(result["missing_categorized_copies"])
            self.assertFalse(result["conflicting_categorized_copies"])
            self.assertEqual(source.read_text(), '{"verified":true}')
            self.assertTrue((root / "secret.EDB").is_file())

    def test_conflict_is_reported_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "OpenSees_Element_Connectivity.json").write_text("authoritative")
            dest = root / "01_ETABS_EXPORT" / "02_MAPPING" / "OpenSees_Element_Connectivity.json"
            dest.parent.mkdir(parents=True)
            dest.write_text("DIFFERENT")
            report = audit_export_structure(root)
            self.assertEqual(len(report["conflicting_categorized_copies"]), 1)
            self.assertEqual(dest.read_text(), "DIFFERENT")

    def test_registered_auxiliary_folders_are_not_falsely_unexpected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("01_ETABS_EXPORT", "02_MODEL", "02_GRAVITY",
                         "08_ETABS_COMPARISONS", "09_SOFTWARE_DIAGNOSTICS",
                         "90_UPLOAD_PACKAGES", "REVIEW_MAIN",
                         "00_SOURCE_MANIFEST"):
                (root / name).mkdir()
            (root / "02_GRAVITY" / "Gravity_Response.json").write_text("{}")
            (root / "09_SOFTWARE_DIAGNOSTICS" / "old_report.xlsx").write_bytes(b"legacy")
            (root / "UNMAPPED_OUTPUT").mkdir()
            audit = audit_export_structure(root, verify_copies=False)
            self.assertEqual(audit["unexpected_top_level_folders"],
                             ["UNMAPPED_OUTPUT"])
            self.assertIn("MODEL", audit["stages"])
            self.assertIn("SOFTWARE_DIAGNOSTICS", audit["stages"])
            self.assertEqual(
                {item["stage"] for item in audit["loose_stage_outputs"]},
                {"GRAVITY", "SOFTWARE_DIAGNOSTICS"})
            self.assertEqual(
                {item["id"] for item in audit["findings"]
                 if item["id"] in ("LOOSE_STAGE_OUTPUTS",
                                   "UNREGISTERED_ROOT_DIRECTORIES")},
                {"LOOSE_STAGE_OUTPUTS", "UNREGISTERED_ROOT_DIRECTORIES"})
            self.assertTrue((root / "02_GRAVITY" / "Gravity_Response.json").exists())

    def test_symlinked_stage_is_blocked_without_scanning_outside(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"selected"
            outside=Path(tmp)/"outside"
            root.mkdir()
            outside.mkdir()
            (outside/"PRIVATE.json").write_text('{"sensitive":true}')
            try:
                (root/"02_GRAVITY").symlink_to(outside,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Stage symlinks not available on this runner")
            report=audit_export_structure(root)
            self.assertIn("02_GRAVITY",report["symlinked_stage_directories"])
            self.assertFalse(report["stages"]["GRAVITY"]["exists"])
            self.assertTrue(report["stages"]["GRAVITY"]["symlink_refused"])
            self.assertEqual(report["stages"]["GRAVITY"]["loose_files"],[])
            self.assertIn("SYMLINKED_CANONICAL_STAGE_BLOCKED",
                          {item["id"] for item in report["findings"]})

    def test_symlinked_legacy_analysis_root_is_reported_without_scanning(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"selected"
            outside=Path(tmp)/"private_elsewhere"
            root.mkdir()
            (outside/"CONFIDENTIAL_PROJECT").mkdir(parents=True)
            link=root/"OpenSees_Analysis_Results"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Legacy symlinks not available on this runner")
            result=audit_export_structure(root)
            self.assertTrue(result["symlinked_legacy_analysis_root"])
            self.assertEqual(result["legacy_analysis_case_folders"], [])
            self.assertNotIn("CONFIDENTIAL_PROJECT", str(result))
            self.assertIn("SYMLINKED_LEGACY_ANALYSIS_ROOT_BLOCKED",
                          {item["id"] for item in result["findings"]})
            self.assertFalse((root/"01_ETABS_EXPORT").exists())

    def test_reports_long_case_folders_all_stages_without_scanning_private_files(self):
        from components.inputs.output_layout import ALL_STAGE_FOLDERS
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"source_export"
            root.mkdir()
            long_name="ULS_Floor_3_"+"MODEL_LONG_"*8
            short_name="ESM_ULS_a1b2c3"
            for stage,folder in ALL_STAGE_FOLDERS.items():
                (root/folder/"RUNS"/"ULS"/long_name).mkdir(parents=True)
                (root/folder/"RUNS"/"ULS"/short_name).mkdir(parents=True)
            (root/"OpenSees_Analysis_Results"/long_name).mkdir(parents=True)
            report=audit_export_structure(root,verify_copies=False)
            risks=report["long_case_directories"]
            self.assertEqual(len(risks),len(ALL_STAGE_FOLDERS)+1)
            self.assertEqual({r["case_name"] for r in risks},{long_name})
            self.assertEqual(
                {r["stage"] for r in risks},
                set(ALL_STAGE_FOLDERS)|{"LEGACY"})
            self.assertTrue(all(r["case_component_length"]>48 for r in risks))
            self.assertTrue(all(r["status"]=="REVIEW_ONLY_NO_FILES_CHANGED"
                                for r in risks))
            self.assertIn("LONG_CASE_DIRECTORY_NAMES",
                          {v["id"] for v in report["findings"]})
            self.assertFalse((root/"01_ETABS_EXPORT"/"00_MANIFEST").exists())

    def test_linked_case_folder_is_not_followed_by_length_audit(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"selected"
            outside=Path(tmp)/"private"
            root.mkdir()
            outside.mkdir()
            (outside/"PRIVATE.EDB").write_bytes(b"not for inspection")
            state=root/"03_ESM"/"RUNS"/"ULS"
            state.mkdir(parents=True)
            try:
                (state/"UNTRUSTED").symlink_to(outside,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Directory symlinks unavailable")
            report=audit_export_structure(root,verify_copies=False)
            self.assertEqual(report["long_case_directories"],[])
            self.assertNotIn("PRIVATE.EDB",str(report))
            self.assertEqual((outside/"PRIVATE.EDB").read_bytes(),b"not for inspection")

    def test_symlinked_stage_parent_does_not_leak_external_case_names(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"export"
            outside=Path(tmp)/"outside"
            root.mkdir()
            hidden=outside/"RUNS"/"ULS"/("PRIVATE_LONG_CASE_"*8)
            hidden.mkdir(parents=True)
            try:
                (root/"03_ESM").symlink_to(outside,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Directory symlinks unavailable")
            report=audit_export_structure(root,verify_copies=False)
            self.assertEqual(report["long_case_directories"],[])
            self.assertNotIn("PRIVATE_LONG_CASE_",str(report))
            self.assertIn("03_ESM",report["symlinked_stage_directories"])

    def test_skip_hash_is_explicit_not_verified(self):
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.json").write_text("source")
            export_mirror(root)
            with patch("components.inputs.folder_audit._digest", side_effect=AssertionError):
                report = audit_export_structure(root, verify_copies=False)
            self.assertFalse(report["mirror_hash_verification_requested"])
            self.assertEqual(report["mirror_pairs_hash_checked"], 0)
            self.assertIn("EXPORT_MIRROR_HASH_CHECK_SKIPPED",
                          {item["id"] for item in report["findings"]})
            self.assertEqual(audit_export_structure(root)["mirror_pairs_hash_checked"], 1)

    def test_audit_and_launcher_reject_linked_ancestor_before_resolution(self):
        launcher = Path(__file__).resolve().parents[1] / "04_AUDIT_EXPORT_FOLDERS.py"
        main = runpy.run_path(str(launcher))["main"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            actual = root / "outside"
            selected = actual / "case"
            selected.mkdir(parents=True)
            alias = root / "alias"
            try:
                alias.symlink_to(actual, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks unavailable")
            for call in (lambda: audit_export_structure(alias / "case"),
                         lambda: write_folder_audit(alias / "case"),
                         lambda: main([str(alias / "case")]),
                         lambda: main([str(alias / "case"), "--mirror"])):
                with self.assertRaisesRegex(ValueError, "linked"):
                    call()
            self.assertEqual(list(selected.iterdir()), [])

    def test_same_timestamp_does_not_overwrite_either_report(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("components.inputs.folder_audit.datetime") as clock:
                clock.now.return_value = datetime(2026, 12, 4, tzinfo=timezone.utc)
                paths = write_folder_audit(root)
                previous = [p.read_bytes() for p in paths]
                with self.assertRaises(FileExistsError):
                    write_folder_audit(root)
                self.assertEqual([p.read_bytes() for p in paths], previous)
                paths[0].unlink()
                with self.assertRaises(FileExistsError):
                    write_folder_audit(root)
                self.assertFalse(paths[0].exists())
                self.assertEqual(paths[1].read_bytes(), previous[1])

    def test_saved_audit_is_local_and_contains_no_compliance_claim(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "01_ETABS_EXPORT").mkdir()
            json_path, md_path = write_folder_audit(root)
            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())
            self.assertIn("NOT_ENGINEERING_VALIDATION",
                          json.loads(json_path.read_text())["status"])
            self.assertIn("not structural validation", md_path.read_text().lower())


if __name__ == "__main__":
    unittest.main()


def test_organizer_uses_same_root_for_all_outputs(tmp_path):
    launcher = Path(__file__).resolve().parents[1] / "03_ORGANIZE_ETABS_EXPORT.py"
    main = runpy.run_path(str(launcher))["main"]
    root = tmp_path.resolve()
    nested = root / "04_MODAL" / "RUNS" / "ULS"
    nested.mkdir(parents=True)
    source = root / "OpenSees_Element_Connectivity.json"
    source.write_text('{"nodes":[1]}')
    manifest = main([str(nested)])
    directory = root / "01_ETABS_EXPORT" / "00_MANIFEST"
    assert manifest == directory / "export_mirror_manifest.json"
    index = json.loads((directory / "analysis_stage_index.json").read_text(encoding="utf-8"))
    etabs = next(row for row in index["stages"] if row["stage"] == "ETABS_EXPORT")
    assert etabs["output_folders"] == {
        "00_MANIFEST": "01_ETABS_EXPORT/00_MANIFEST",
        "02_MAPPING": "01_ETABS_EXPORT/02_MAPPING",
        "FOLDER_AUDITS": "01_ETABS_EXPORT/00_MANIFEST/FOLDER_AUDITS",
    }
    report = json.loads(next((directory / "FOLDER_AUDITS").glob("*.json")).read_text())
    assert report["selected_export"] == str(root)
    assert report["mirror_pairs_hash_checked"] == 1
    assert not report["conflicting_categorized_copies"]
    assert not (nested / "01_ETABS_EXPORT").exists()
    assert source.read_text() == '{"nodes":[1]}'


def test_auditor_indexes_mirrored_workbook_and_local_report(tmp_path):
    from openpyxl import Workbook, load_workbook

    root = tmp_path.resolve()
    launcher = Path(__file__).resolve().parents[1] / "04_AUDIT_EXPORT_FOLDERS.py"
    main = runpy.run_path(str(launcher))["main"]
    source = root / "assignment.xlsx"
    workbook = Workbook()
    workbook.active["A1"] = "=1+2"
    workbook.save(source)
    workbook.close()
    original = source.read_bytes()

    report, _ = main([str(root), "--mirror"])

    index = json.loads((report.parent.parent / "analysis_stage_index.json").read_text(encoding="utf-8"))
    etabs = next(row for row in index["stages"] if row["stage"] == "ETABS_EXPORT")
    copy = root / etabs["output_folders"]["01_SOURCE"] / source.name
    assert root / etabs["output_folders"]["FOLDER_AUDITS"] == report.parent
    assert source.read_bytes() == copy.read_bytes() == original
    reopened = load_workbook(copy, read_only=True, data_only=False)
    try:
        assert reopened.active["A1"].value == "=1+2"
    finally:
        reopened.close()


def test_organizer_refuses_missing_selection(tmp_path):
    import pytest
    launcher = Path(__file__).resolve().parents[1] / "03_ORGANIZE_ETABS_EXPORT.py"
    main = runpy.run_path(str(launcher))["main"]
    with pytest.raises(NotADirectoryError):
        main([str(tmp_path / "04_MODAL" / "missing")])
    assert not (tmp_path / "01_ETABS_EXPORT").exists()


def test_auditor_refuses_missing_nested_selection(tmp_path):
    import pytest
    missing = tmp_path / "04_MODAL" / "missing"
    launcher = Path(__file__).resolve().parents[1] / "04_AUDIT_EXPORT_FOLDERS.py"
    main = runpy.run_path(str(launcher))["main"]
    for call in (lambda: main([str(missing)]),
                 lambda: audit_export_structure(missing),
                 lambda: write_folder_audit(missing)):
        with pytest.raises(NotADirectoryError):
            call()
    assert not (tmp_path / "01_ETABS_EXPORT").exists()


def test_audit_counts_only_completed_hash_pairs(tmp_path, monkeypatch):
    from components.inputs import folder_audit as owner
    for name in ("a.json", "b.json", "c.json", "d.json"):
        (tmp_path / name).write_bytes(b"abcd")
    export_mirror(tmp_path)
    copies = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE"
    (copies / "a.json").write_bytes(b"longer")
    (copies / "b.json").write_bytes(b"wxyz")
    real = owner._digest
    calls = []

    def digest(path):
        calls.append(path.name)
        if path == copies / "c.json":
            raise PermissionError("synthetic unreadable copy")
        return real(path)

    monkeypatch.setattr(owner, "_digest", digest)
    report = audit_export_structure(tmp_path)
    assert "a.json" not in calls
    assert report["mirror_pairs_hash_checked"] == 2
    assert report["mirror_pairs_sha256_matched"] == 1
    assert report["mirror_pairs_metadata_conflict"] == 1
    assert {p["source"] for p in report["conflicting_categorized_copies"]} == {"a.json", "b.json"}
    assert [p["source"] for p in report["unreadable_mirror_pairs"]] == ["c.json"]
    assert "EXPORT_MIRROR_PAIR_UNREADABLE" in {p["id"] for p in report["findings"]}
    assert all((tmp_path / name).read_bytes() == b"abcd" for name in ("a.json", "b.json", "c.json", "d.json"))


def test_nested_link_is_explicitly_reported_without_traversal(tmp_path):
    import pytest
    root = tmp_path / "export"
    state = root / "04_MODAL" / "RUNS" / "ULS"
    state.mkdir(parents=True)
    outside = tmp_path / "outside"
    (outside / ("PRIVATE_CASE_" * 6)).mkdir(parents=True)
    try:
        (state / "linked_case").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks unavailable")
    report = audit_export_structure(root)
    assert "04_MODAL/RUNS/ULS/linked_case" in report["linked_inventory_paths_refused"]
    assert "PRIVATE_CASE_" not in str(report)
    assert "LINKED_INVENTORY_PATHS_REFUSED" in {p["id"] for p in report["findings"]}


def test_synthetic_folder_audit_benchmark(tmp_path):
    """Opt-in full audit benchmark using the exact preceding candidate source.

    [REF docs/source/components/inputs/folder_audit.py.md]
    """
    import os
    import platform
    import statistics
    import subprocess
    import time
    import tracemalloc
    import pytest

    if os.environ.get("RUN_FOLDER_AUDIT_BENCHMARK") != "1":
        pytest.skip("Opt-in benchmark; enabled by the separate CI step")
    import components.inputs.folder_audit as current

    baseline = "a1c08aa4fbae4ad75454bc86bc08bf17b4576f7e"
    repo = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(
        ["git", "show", baseline + ":components/inputs/folder_audit.py"], cwd=repo)
    namespace = {"__name__": "_folder_audit_baseline"}
    exec(compile(source, "baseline/folder_audit.py", "exec"), namespace)
    before = namespace["audit_export_structure"]
    after = current.audit_export_structure

    for i in range(12):
        (tmp_path / f"source_{i:02}.json").write_bytes(bytes([i]) * (1024 * 1024))
    export_mirror(tmp_path)
    categorized = tmp_path / "01_ETABS_EXPORT" / "01_SOURCE"
    for i in range(4):
        (categorized / f"source_{i:02}.json").write_bytes(b"unequal length")
    for stage in ("02_GRAVITY", "03_ESM", "04_MODAL", "05_MRSM",
                  "06_LINEAR_TIME_HISTORY", "07_NONLINEAR_TIME_HISTORY"):
        for state in ("ULS", "SLS"):
            for i in range(100):
                (tmp_path / stage / "RUNS" / state / f"case_{i:03}").mkdir(parents=True)

    def comparable(report):
        result = dict(report)
        result.pop("created_utc")
        # The former count included metadata-proven conflicts; the new count
        # includes completed two-digest comparisons only.
        result["mirror_pairs_hash_checked"] += result.pop("mirror_pairs_metadata_conflict", 0)
        for key in ("mirror_pairs_sha256_matched", "unreadable_mirror_pairs",
                    "linked_inventory_paths_refused"):
            result.pop(key, None)
        return result

    expected = comparable(before(tmp_path))
    observed = after(tmp_path)
    assert comparable(observed) == expected
    assert observed["mirror_pairs_hash_checked"] == 8
    assert observed["mirror_pairs_metadata_conflict"] == 4
    assert observed["mirror_pairs_sha256_matched"] == 8
    elapsed = {"before": [], "after": []}
    methods = {"before": before, "after": after}
    for i in range(5):
        for label in (("before", "after") if i % 2 == 0 else ("after", "before")):
            start = time.perf_counter()
            result = methods[label](tmp_path)
            elapsed[label].append(time.perf_counter() - start)
            assert comparable(result) == expected
    peaks = {}
    for label, method in methods.items():
        tracemalloc.start()
        try:
            result = method(tmp_path)
            peaks[label] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert comparable(result) == expected
    medians = {k: statistics.median(v) for k, v in elapsed.items()}
    print("FOLDER_AUDIT_BENCHMARK=" + json.dumps({
        "baseline": baseline,
        "candidate": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        "python": platform.python_version(), "platform": platform.platform(),
        "files": 12, "source_bytes": 12 * 1024 * 1024,
        "metadata_conflicts": 4, "case_directories": 1200, "paired_repeats": 5,
        "median_seconds": medians, "python_allocation_peak_bytes": peaks,
        "speedup_ratio": medians["before"] / medians["after"],
        "comparable_report_equal": True,
    }, sort_keys=True))
