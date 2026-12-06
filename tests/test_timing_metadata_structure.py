"""V130 timing evidence must be organized, not root-level JSON clutter."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from components.shared.timing import timed_outputs, StageTimer


class OperationTimingTests(unittest.TestCase):
    def test_operation_records_actual_outcomes_without_artifact_sidecars(self):
        from components.shared import timing

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch.object(timing.time, "perf_counter", side_effect=[10, 13, 20, 25, 28, 32]):
                with timing.operation_timing(root, "Evaluate"):
                    (root / "unchanged-evidence.txt").write_text("source")
                with self.assertRaisesRegex(RuntimeError, "solver failure"):
                    with timing.operation_timing(root, "Solve"):
                        raise RuntimeError("solver failure")
                with timing.operation_timing(root, "Export") as operation:
                    operation.finish("cancelled")
            metadata = root / "00_PROCESSING_METADATA"
            rows = [json.loads(line) for line in
                    (metadata / "Processing_Timings_V130.jsonl").read_text().splitlines()]
            self.assertEqual(
                [(row["stage"], row["status"], row["elapsed_seconds"]) for row in rows],
                [("Evaluate", "completed", 3), ("Solve", "failed", 5), ("Export", "cancelled", 4)],
            )
            self.assertEqual(rows[1]["error"], "RuntimeError: solver failure")
            self.assertTrue(all(row["artifact_count"] == 0 for row in rows))
            self.assertFalse((metadata / "ARTIFACTS").exists())
            self.assertFalse((metadata / "OUTPUT_TIMING_INDEX_V130.json").exists())

    def test_decorated_operation_resolves_the_existing_output_root(self):
        from components.shared import timing

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            @timing.timed_operation("Publish", "selection")
            def publish(label, *, selection):
                return label + " result"

            self.assertEqual(publish("OK", selection={"output_dir": root}), "OK result")
            log = root / "00_PROCESSING_METADATA" / "Processing_Timings_V130.jsonl"
            row = json.loads(log.read_text())
            self.assertEqual(row["stage"], "Publish")
            self.assertEqual(row["status"], "completed")

    def test_workbook_ranks_workers_and_reads_legacy_logs_without_review_copies(self):
        from openpyxl import load_workbook
        from components.shared import timing

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            modal = root / "04_MODAL" / "RUNS" / "ULS" / "run-01"
            modal.mkdir(parents=True)
            mrsm = root / "05_MRSM" / "previous"
            mrsm.mkdir(parents=True)
            legacy = mrsm / "Processing_Timings_V130.jsonl"
            legacy.write_text(
                '{"stage":"Response recovery","status":"completed","elapsed_seconds":5}\n'
                'a no longer readable line\n', encoding="utf-8",
            )
            duplicate = root / "05_MRSM" / "REVIEW_SNAPSHOTS" / "older"
            duplicate.mkdir(parents=True)
            (duplicate / legacy.name).write_bytes(legacy.read_bytes())
            with patch.object(timing.time, "perf_counter", side_effect=[0, 2, 10, 19, 30, 50]):
                with timing.operation_timing(modal, "=Modal solve"):
                    pass
                with timing.operation_timing(modal, "=Modal solve") as operation:
                    operation.finish("failed", error="Example")
                with timing.operation_timing(root, "Open modal", kind="ui_dispatch"):
                    pass

            report, count = timing.write_operation_timing_report(root)
            self.assertEqual(report.parent, root / "09_SOFTWARE_DIAGNOSTICS")
            self.assertEqual(count, 4)
            workbook = load_workbook(report)
            try:
                ranking = list(workbook["Ranking"].values)
                self.assertEqual(ranking[1][:8], ("MODAL", "=Modal solve", 2, 1, 1, 0, 11, 9))
                self.assertEqual(ranking[2][:8], ("MRSM", "Response recovery", 1, 1, 0, 0, 5, 5))
                self.assertEqual(len(ranking), 3)
                self.assertEqual(workbook["Ranking"]["B2"].data_type, "s")
                self.assertTrue(workbook["Operations"].auto_filter.ref)
            finally:
                workbook.close()


class TimingMetadataLayoutTests(unittest.TestCase):
    def test_stage_directory_has_no_new_root_sidecar(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            @timed_outputs("elastic export","output")
            def export(output):
                child=Path(output)/"nested"/"run.csv"
                child.parent.mkdir(exist_ok=True)
                child.write_text("n,kN\\n1,2\\n",encoding="utf-8")
            export(root)
            self.assertFalse((root/"nested"/"run.csv.processing.json").exists())
            sidecar=root/"00_PROCESSING_METADATA"/"ARTIFACTS"/"nested"/"run.csv.processing.json"
            self.assertTrue(sidecar.is_file())
            meta=json.loads(sidecar.read_text(encoding="utf-8"))
            self.assertEqual(meta["stage"],"elastic export")
            self.assertEqual(meta["artifact"],"nested/run.csv")
            self.assertEqual(meta["status"],"completed")
            self.assertTrue((root/"00_PROCESSING_METADATA"/"OUTPUT_TIMING_INDEX_V130.json").is_file())
            self.assertEqual(len(list(root.rglob("*.processing.json"))),1)
            export(root)
            self.assertEqual(len(list(root.rglob("*.processing.json"))),1)

    def test_failure_retains_original_file_and_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            @timed_outputs("gravity failed","output")
            def fail(output):
                (Path(output)/"partial.json").write_text("{}")
                raise RuntimeError("synthetic")
            with self.assertRaises(RuntimeError):
                fail(root)
            status=json.loads((root/"00_PROCESSING_METADATA"/"ARTIFACTS"/
                               "partial.json.processing.json").read_text())
            self.assertEqual(status["status"],"failed")
            self.assertEqual((root/"partial.json").read_text(),"{}")

    def test_new_fast_output_detected_despite_clock_filesystem_skew(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"original.json").write_text('{"old":true}',encoding="utf-8")
            @timed_outputs("very short failed export","output")
            def fail(output):
                (Path(output)/"new_failure.json").write_text('{"partial":true}')
                raise RuntimeError("original solver exception retained")
            # Filesystem timestamps need not match the wall clock's
            # nanosecond resolution or be strictly later than invocation.
            with patch("components.shared.timing.time.time_ns",
                       return_value=10**20):
                with self.assertRaisesRegex(RuntimeError,"original solver"):
                    fail(root)
            expected=root/"00_PROCESSING_METADATA"/"ARTIFACTS"
            marker=expected/"new_failure.json.processing.json"
            self.assertTrue(marker.is_file(),
                            "Newly written failure evidence must not be lost")
            self.assertEqual(json.loads(marker.read_text())["status"],"failed")
            self.assertFalse((expected/"original.json.processing.json").exists())

    def test_explicit_stage_timer_uses_same_metadata_subfolder(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"untouched.csv").write_text("previous")
            timer=StageTimer(root,"modal")
            (root/"frequencies.csv").write_text("frequency\\n3.6\\n")
            with patch("components.shared.timing.time.time", return_value=10**10):
                timer.finish("solver-only")
            self.assertFalse((root/"00_PROCESSING_METADATA"/"ARTIFACTS"/
                              "untouched.csv.processing.json").exists())
            self.assertTrue((root/"00_PROCESSING_METADATA"/"ARTIFACTS"/
                             "frequencies.csv.processing.json").is_file())
            self.assertFalse((root/"frequencies.csv.processing.json").exists())


    def test_snapshot_prunes_only_already_excluded_artifacts(self):
        from components.shared.timing import _snapshot_derived_files

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name in ("story/force.csv", "story/nested/drift.json",
                         "story/00_PROCESSING_METADATA/ARTIFACTS/old.json",
                         "story/__pycache__/nested/old.pyc",
                         "story/old.processing.json",
                         "story/Processing_Timings_V130.jsonl",
                         "story/OUTPUT_TIMING_INDEX_V130.json"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name, encoding="utf-8")
            expected = {}
            for name in ("story/force.csv", "story/nested/drift.json"):
                path = root / name
                info = path.stat()
                expected[path] = (info.st_mtime_ns, info.st_size)

            inspected = []
            original = Path.lstat

            def monitor(path, *args, **kwargs):
                inspected.append(path)
                return original(path, *args, **kwargs)

            with patch.object(Path, "lstat", monitor):
                self.assertEqual(_snapshot_derived_files(root), expected)
            self.assertFalse(any(
                {"00_PROCESSING_METADATA", "__pycache__"} & set(p.relative_to(root).parts[:-1])
                for p in inspected))
            self.assertEqual(_snapshot_derived_files(root / "missing"), {})

    def test_snapshot_excludes_symlink_files_and_directories(self):
        from components.shared.timing import _snapshot_derived_files

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            folder = root / "real"
            folder.mkdir()
            source = folder / "file.csv"
            source.write_text("data")
            try:
                (root / "link.csv").symlink_to(source)
                (root / "link_dir").symlink_to(folder, target_is_directory=True)
                (root / "broken.csv").symlink_to(root / "missing")
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic links unavailable on this platform")
            self.assertEqual(set(_snapshot_derived_files(root)), {source})


class SidecarDurabilityTests(unittest.TestCase):
    """Per-artifact sidecars skip fsync; the cumulative index and defaults keep it."""

    def test_sidecars_skip_fsync_but_index_and_default_calls_use_it(self):
        from components.inputs import output_contract
        from components.inputs.output_contract import atomic_json
        from components.shared.timing import _write_metadata
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            files=[]
            for i in range(3):
                path=root/f"d{i}"/f"f{i}.csv"
                path.parent.mkdir()
                path.write_text("x",encoding="utf-8")
                files.append(path)
            with patch.object(output_contract.os,"fsync",wraps=os.fsync) as spy:
                self.assertEqual(_write_metadata(root,files,{"stage":"s"}),3)
                self.assertEqual(spy.call_count,1)
                atomic_json(root/"default.json",{"a":1})
                self.assertEqual(spy.call_count,2)
                atomic_json(root/"quiet.json",{"a":1},durable=False)
                self.assertEqual(spy.call_count,2)
            self.assertEqual(len(list(root.rglob("*.processing.json"))),3)
            self.assertEqual(list(root.rglob(".writing_*")),[])

    def test_durable_flag_does_not_change_written_bytes(self):
        from components.inputs.output_contract import atomic_json
        data={"z":[1,2.5,"é"],"a":{"k":None}}
        with tempfile.TemporaryDirectory() as td:
            first=atomic_json(Path(td)/"a.json",data,durable=True)
            second=atomic_json(Path(td)/"b.json",data,durable=False)
            self.assertEqual(first.read_bytes(),second.read_bytes())


if __name__=="__main__":
    unittest.main()
