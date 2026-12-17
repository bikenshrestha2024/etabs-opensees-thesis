"""Stage 36: seven model variants x eight events x two states configuration test."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from components.nonlinear_time_history.soil_c_run_matrix import (
    create_configs, resolve_sources, VARIANTS, STATES
)
from components.nonlinear_time_history.soil_c_nltha_suite import EVENT_ORDER

class RunMatrixTests(unittest.TestCase):
 def test_unexecuted_matrix_and_case_order(self):
    with tempfile.TemporaryDirectory() as d:
      root=Path(d)
      models={}
      for name in VARIANTS:
        p=root/"models"/name
        p.mkdir(parents=True)
        models[name]=str(p)
      meta=root/"model_dirs.json"
      meta.write_text(json.dumps(models),encoding="utf-8")
      sources={(evt,c):str(root/(evt.replace(" ","_")+"_"+c+".txt"))
                for evt in EVENT_ORDER for c in ("A","B")}
      dest=root/"generated"
      rows = {}
      for key, name in sources.items():
          data = repr(key).encode()
          Path(name).write_bytes(data)
          rows[key] = {"matched_sha256": hashlib.sha256(data).hexdigest()}
      with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                 return_value=rows):
          r=create_configs(models_json=meta,matched_dir=root,
                           output_dir=dest,source_map=sources)
      self.assertEqual(r["configs_generated"],112)
      self.assertEqual(r["intended_total_analyses"],224)
      self.assertFalse(r["all_materials_and_wall_geometry_approved"])
      p=dest/"configs"/"M0"/"ULS"/"Kobe.json"
      conf=json.loads(p.read_text())
      self.assertEqual(conf["orientations"],["XY","YX"])
      # Source-to-result traceability: the native runner defaults to
      # UNASSIGNED/UNSPECIFIED if the generator omits these case keys.
      self.assertEqual(conf["variant_id"],"M0")
      self.assertEqual(r["variant_descriptions"]["M0"], "Baseline without outriggers")
      self.assertIn("Baseline without outriggers", Path(r["manifest"]).read_text(encoding="utf-8-sig"))
      self.assertEqual(conf["pair_id"],"Kobe")
      self.assertEqual(conf["earthquake_event"],"Kobe")
      self.assertEqual(conf["scale"],1.)
      self.assertEqual(conf["analysis_intent"],"RESEARCH_DIAGNOSTIC")
      self.assertTrue(conf["source_records_already_scaled"])
      self.assertFalse(conf["gorkha_processing_reviewed"])
      with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                 return_value=rows):
          with self.assertRaises(FileExistsError):
              create_configs(models_json=meta,matched_dir=root,output_dir=dest,source_map=sources)
 def test_duplicate_m0_m6_model_export_is_rejected_without_outputs(self):
    with tempfile.TemporaryDirectory() as d:
      root=Path(d)
      paths={}
      for name in VARIANTS:
        folder=root/"models"/name
        folder.mkdir(parents=True)
        paths[name]=str(folder)
      # M2 could accidentally point to M1 when a converted model
      # directory is reused; without validation, all 224 planned
      # orientations are still generated under misleading labels.
      paths["M2"]=paths["M1"]
      meta=root/"model_dirs.json"
      meta.write_text(json.dumps(paths),encoding="utf-8")
      sources={(evt,c):str(root/(evt.replace(" ","_")+"_"+c+".txt"))
                for evt in EVENT_ORDER for c in ("A","B")}
      out=root/"outputs"
      with self.assertRaisesRegex(ValueError,"distinct model export"):
        create_configs(models_json=meta,matched_dir=root,
                       output_dir=out,source_map=sources)
      self.assertFalse(out.exists())

 def test_explicit_waveform_map_requires_exact_16_distinct_sources(self):
    with tempfile.TemporaryDirectory() as d:
      root=Path(d)
      models={}
      for name in VARIANTS:
        p=root/"models"/name
        p.mkdir(parents=True)
        models[name]=str(p)
      meta=root/"models.json"
      meta.write_text(json.dumps(models),encoding="utf-8")
      sources={(evt,c):str(root/(evt.replace(" ","_")+"_"+c+".txt"))
               for evt in EVENT_ORDER for c in ("A","B")}
      output=root/"out"
      # Reused component would silently give identical excitation data
      # under two different source labels.
      duplicate=dict(sources)
      duplicate[EVENT_ORDER[1],"A"]=duplicate[EVENT_ORDER[0],"A"]
      with self.assertRaisesRegex(ValueError,"distinct waveform"):
        create_configs(models_json=meta,matched_dir=root,
                       output_dir=output,source_map=duplicate)
      self.assertFalse(output.exists())
      # All sixteen event-component assignments must be explicit and exact.
      missing=dict(sources)
      missing.pop((EVENT_ORDER[0],"B"))
      with self.assertRaisesRegex(ValueError,"16.*event/component"):
        create_configs(models_json=meta,matched_dir=root,
                       output_dir=output,source_map=missing)
      extra=dict(sources)
      extra["UNKNOWN","A"]=str(root/"extra.txt")
      with self.assertRaisesRegex(ValueError,"16.*event/component"):
        create_configs(models_json=meta,matched_dir=root,
                       output_dir=output,source_map=extra)
      self.assertFalse(output.exists())

 def test_unknown_model_variant_rejected(self):
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/"models.json"
      p.write_text(json.dumps({"M0":d}))
      with self.assertRaisesRegex(ValueError,"M0..M6"):
        create_configs(models_json=p,matched_dir=d,output_dir=Path(d)/"out",
          source_map={})
 def test_explicit_empty_source_map_fails_closed_without_scanning_private_files(self):
    with tempfile.TemporaryDirectory() as d:
      root=Path(d)
      models={}
      for name in VARIANTS:
        folder=root/"models"/name
        folder.mkdir(parents=True)
        models[name]=str(folder)
      model_file=root/"model_dirs.json"
      model_file.write_text(json.dumps(models),encoding="utf-8")
      output=root/"generated"
      with patch("components.nonlinear_time_history.soil_c_run_matrix.resolve_sources",
                 side_effect=AssertionError("explicit source_map must not trigger a private directory scan")):
        with self.assertRaisesRegex(ValueError,"source_map must contain"):
          create_configs(models_json=model_file,matched_dir=root,
                         output_dir=output,source_map={})
      self.assertFalse(output.exists())


class SourceIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.models = {}
        for variant in VARIANTS:
            folder = self.root / "models" / variant
            folder.mkdir(parents=True)
            self.models[variant] = str(folder)
        self.meta = self.root / "models.json"
        self.meta.write_text(json.dumps(self.models), encoding="utf-8")
        self.sources, self.rows = {}, {}
        for event in EVENT_ORDER:
            for comp in ("A", "B"):
                key = (event, comp)
                path = self.root / f"{event}_{comp}.txt"
                data = repr(key).encode()
                path.write_bytes(data)
                self.sources[key] = str(path)
                self.rows[key] = {"matched_sha256": hashlib.sha256(data).hexdigest()}
        self.out = self.root / "out"

    def generate(self, **kwargs):
        with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                   return_value=self.rows):
            return create_configs(models_json=self.meta, matched_dir=self.root,
                                  output_dir=self.out, source_map=self.sources, **kwargs)

    def test_explicit_missing_and_wrong_bytes_fail_before_output(self):
        key = (EVENT_ORDER[0], "A")
        path = Path(self.sources[key])
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.generate()
        self.assertFalse(self.out.exists())
        path.write_bytes(b"wrong waveform")
        with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
            self.generate()
        self.assertFalse(self.out.exists())

    def test_swapped_pair_is_rejected(self):
        a, b = (EVENT_ORDER[0], "A"), (EVENT_ORDER[0], "B")
        self.sources[a], self.sources[b] = self.sources[b], self.sources[a]
        with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
            self.generate()
        self.assertFalse(self.out.exists())

    def test_duplicate_model_json_keys_rejected(self):
        content = json.dumps(self.models)
        self.meta.write_text(content[:-1] + ', "M0": "duplicate"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate model JSON key"):
            self.generate()
        self.assertFalse(self.out.exists())

    def test_output_in_model_export_rejected(self):
        self.out = Path(self.models["M0"]) / "matrix"
        with self.assertRaisesRegex(ValueError, "inside a model export"):
            self.generate()
        self.assertFalse(self.out.exists())

    def test_overwrite_opt_in_cannot_destroy_model_map(self):
        self.out.mkdir()
        target = self.out / "00_SOIL_C_RESEARCH_RUN_MATRIX.json"
        target.write_bytes(self.meta.read_bytes())
        self.meta = target
        original = target.read_bytes()
        with self.assertRaisesRegex(ValueError, "overwrite input"):
            self.generate(allow_existing=True)
        self.assertEqual(target.read_bytes(), original)
        self.assertFalse((self.out / "configs").exists())

    def test_existing_configuration_aliases_rejected_without_publication(self):
        self.generate()
        a = self.out / "configs" / "M0" / "ULS" / "Kobe.json"
        b = self.out / "configs" / "M0" / "SLS" / "Kobe.json"
        b.unlink()
        try:
            os.link(a, b)
        except OSError as exc:
            self.skipTest("Hard-link creation unavailable: " + str(exc))
        original = {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        with self.assertRaisesRegex(ValueError, "Aliased run-matrix outputs"):
            self.generate(allow_existing=True)
        self.assertEqual({p: p.read_bytes() for p in original}, original)

    def test_linked_output_root_and_result_directory_rejected(self):
        target = self.root / "target"
        target.mkdir()
        try:
            self.out.symlink_to(target, target_is_directory=True)
        except OSError as exc:
            self.skipTest("Symbolic links unavailable: " + str(exc))
        with self.assertRaisesRegex(ValueError, "linked run-matrix output"):
            self.generate()
        self.assertEqual(list(target.iterdir()), [])
        self.out.unlink()
        parent = self.out / "results" / "M0" / "ULS"
        parent.mkdir(parents=True)
        (parent / "Kobe").symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked run result directory"):
            self.generate()
        self.assertFalse((self.out / "configs").exists())
        self.assertEqual(list(target.iterdir()), [])

    def test_file_in_required_directory_chain_blocks_publication(self):
        for subtree in ("configs", "results"):
            with self.subTest(subtree=subtree):
                self.out = self.root / f"{subtree}_blocked"
                blocker = self.out / subtree / "M6" / "SLS"
                blocker.parent.mkdir(parents=True)
                blocker.write_bytes(b"existing file")
                initial_paths = set(self.out.rglob("*"))

                with self.assertRaisesRegex(NotADirectoryError, "Run-matrix destination"):
                    self.generate()

                self.assertEqual(set(self.out.rglob("*")), initial_paths)
                self.assertEqual(blocker.read_bytes(), b"existing file")

    def test_nonempty_result_directory_blocks_matrix_publication(self):
        for allow_existing in (False, True):
            with self.subTest(allow_existing=allow_existing):
                self.out = self.root / f"existing_results_{allow_existing}"
                result = self.out / "results" / "M6" / "SLS" / "Loma_Prieta"
                result.mkdir(parents=True)
                evidence = result / ".partial"
                evidence.write_bytes(b"prior evidence")
                (result / "XY").mkdir()
                initial_paths = set(self.out.rglob("*"))

                with self.assertRaisesRegex(FileExistsError, "existing result evidence"):
                    self.generate(allow_existing=allow_existing)

                self.assertEqual(set(self.out.rglob("*")), initial_paths)
                self.assertEqual(evidence.read_bytes(), b"prior evidence")
                self.assertFalse((self.out / "configs").exists())

    def test_config_overwrite_cannot_reassociate_existing_results(self):
        self.generate()
        result = self.out / "results" / "M0" / "ULS" / "Kobe"
        result.mkdir(parents=True)
        evidence = result / "Case_Summary.json"
        evidence.write_bytes(b'{"status":"COMPLETED"}')
        files = {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        initial_paths = set(self.out.rglob("*"))
        with self.assertRaisesRegex(FileExistsError, "existing result evidence"):
            self.generate(allow_existing=True)
        self.assertEqual(set(self.out.rglob("*")), initial_paths)
        self.assertEqual({p: p.read_bytes() for p in files}, files)

    def test_empty_result_directory_allows_config_generation(self):
        result = self.out / "results" / "M0" / "ULS" / "Kobe"
        result.mkdir(parents=True)
        report = self.generate()
        self.assertEqual(report["configs_generated"], 112)
        self.assertEqual(report["intended_total_analyses"], 224)
        self.assertEqual(list(result.iterdir()), [])

    def test_valid_overwrite_preserves_matrix_semantics(self):
        before = self.generate()
        files = {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        after = self.generate(allow_existing=True)
        self.assertEqual(before, after)
        self.assertEqual(len(files), 114)
        self.assertEqual({p: p.read_bytes() for p in files}, files)
        self.assertEqual(after["intended_total_analyses"], 224)


class ResolveSourcesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rows = {}
        self.expected = {}
        for event in EVENT_ORDER:
            for comp in ("A", "B"):
                path = self.root / f"{event}_{comp}.txt"
                data = f"{event}/{comp}".encode()
                path.write_bytes(data)
                self.rows[event, comp] = {
                    "matched_sha256": hashlib.sha256(data).hexdigest()
                }
                self.expected[event, comp] = str(path.resolve())

    def test_unrelated_duplicate_text_files_do_not_block_registered_waveforms(self):
        (self.root / "notes1.txt").write_bytes(b"not a registered waveform")
        (self.root / "notes2.txt").write_bytes(b"not a registered waveform")
        with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                   return_value=self.rows):
            self.assertEqual(resolve_sources(self.root), self.expected)

    def test_duplicate_registered_waveform_is_rejected(self):
        path = Path(self.expected[EVENT_ORDER[0], "A"])
        (self.root / "copy.txt").write_bytes(path.read_bytes())
        with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                   return_value=self.rows):
            with self.assertRaisesRegex(ValueError, "Duplicate source bytes"):
                resolve_sources(self.root)

    def test_missing_registered_waveform_is_rejected(self):
        Path(self.expected[EVENT_ORDER[0], "A"]).unlink()
        with patch("components.nonlinear_time_history.soil_c_run_matrix.register_rows",
                   return_value=self.rows):
            with self.assertRaisesRegex(ValueError, "Missing original registered"):
                resolve_sources(self.root)

if __name__=="__main__": unittest.main()
