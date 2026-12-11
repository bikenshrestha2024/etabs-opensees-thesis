"""Characterization tests for components.model.assembly.prepare_complete_export (review recommendation 2).

PURPOSE: pin what the function does TODAY, on the recorded ETABS audit exports that are tracked in
Saved_Project_V156/, so a later split of this ~650-line function cannot change results silently.
These tests record behaviour; they do NOT certify it. They are software-only (no ETABS, no OpenSees)
and are NOT native or engineering acceptance. Specifically:

* total_downward_load_kN is the full gravity case 100% DL + 100% LL (GRAVITY_1.0D_1.0L).
* active_horizontal_seismic_weight_kN is the NBC 105:2025 Table 5-1 seismic weight. It is a different
  case. Neither number is a reaction check and neither proves native acceptance.
* "76 mapped base nodes" means the 32 physical supports plus the 44 shear-wall mesh points in this
  model. It is NOT 76 independent physical foundation supports; the split is not asserted here.

All output goes to a temporary directory; nothing is written into the repository.
Known drift recorded 2026-12-09: the stored Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json
(hash-pinned by test_wall_boundary_mapping) has 97 support entries and active seismic weight
284524.34 kN, while a fresh run gives 76 and 284719.59 kN. The stored file is an archived snapshot.
"""
import contextlib, hashlib, io, json, shutil, tempfile, unittest
from pathlib import Path

from components.model.assembly import prepare_complete_export

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "Saved_Project_V156"
CORE_INPUTS = ("OpenSees_Element_Connectivity.json", "OpenSees_Section_Assignment_Audit.json",
               "OpenSees_Load_Conversion_Audit.json")
METADATA = "OpenSees_Source_Model_Metadata_V118.json"
REL = 1e-9


def _quiet_prepare(folder, runtime_dir):
    with contextlib.redirect_stdout(io.StringIO()):
        return prepare_complete_export(folder, runtime_dir=runtime_dir)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class PrepareCompleteExportCharacterization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for name in CORE_INPUTS + (METADATA,):
            assert (FIXTURES / name).is_file(), f"recorded fixture missing: {FIXTURES / name}"
        cls._tmp = tempfile.TemporaryDirectory()
        root = Path(cls._tmp.name)
        cls.folder, cls.runtime = root / "export", root / "runtime"
        cls.folder.mkdir(); cls.runtime.mkdir()
        for name in CORE_INPUTS + (METADATA,):
            shutil.copy2(FIXTURES / name, cls.folder / name)
        cls.input_hashes = {n: _sha(cls.folder / n) for n in CORE_INPUTS + (METADATA,)}
        cls.manifest, returned_report = _quiet_prepare(cls.folder, cls.runtime)
        cls.returned_report = returned_report
        cls.report = json.loads((cls.folder / "OpenSees_Complete_Export_Report_V118.json").read_text(encoding="utf-8"))
        cls.data = json.loads((cls.folder / "OpenSees_Complete_Model_Data_V118.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_returns_manifest_and_report_pair_matching_the_written_report(self):
        self.assertEqual(self.returned_report["total_downward_load_kN"], self.report["total_downward_load_kN"])
        self.assertEqual(self.returned_report["assembly_errors"], self.report["assembly_errors"])

    def test_assembles_without_errors_but_is_not_declared_ready(self):
        r = self.report
        self.assertEqual(r["assembly_errors"], [])
        self.assertTrue(r["elastic_assembled"])
        self.assertFalse(r["analysis_ready"])      # ETABS response comparison still required
        self.assertFalse(r["nonlinear_ready"])     # nonlinear calibration is never inferred

    def test_geometry_counts(self):
        r = self.report
        self.assertEqual(
            (r["source_nodes"], r["frame_objects"], r["frame_segments"], r["area_objects"],
             r["mesh_nodes"], r["shell_mesh_cells"], len(r["excluded_none_section_frame_objects"])),
            (1101, 1312, 3862, 725, 11072, 10400, 55))
        self.assertEqual((len(self.data["nodes"]), len(self.data["frames"]), len(self.data["shells"]),
                          len(self.data["diaphragms"])), (11072, 3862, 10400, 25))

    def test_full_gravity_total_is_the_sum_of_its_patterns(self):
        by = self.report["gravity_by_pattern_kN"]
        self.assertEqual(sorted(by), ["Floor Finish", "Live", "Partition", "Self Weight", "Wall"])
        self.assertAlmostEqual(by["Live"], 14400.0, delta=1e-6)       # 100% LL in the full-gravity case
        self.assertAlmostEqual(sum(by.values()), self.report["total_downward_load_kN"], delta=1e-6)
        self.assertAlmostEqual(self.report["total_downward_load_kN"], 286447.78893335, delta=286447.79 * REL)
        self.assertAlmostEqual(self.data["total_downward_load_kN"], self.report["total_downward_load_kN"], delta=1e-6)

    def test_seismic_weight_is_a_separate_case_from_full_gravity(self):
        r = self.report
        self.assertAlmostEqual(r["active_horizontal_seismic_weight_kN"], 284719.58688755275,
                               delta=284719.59 * REL)
        self.assertNotAlmostEqual(r["active_horizontal_seismic_weight_kN"], r["total_downward_load_kN"], delta=1.0)
        self.assertAlmostEqual(r["story_ledger_active_weight_kN"], r["active_horizontal_seismic_weight_kN"], delta=1e-6)
        self.assertAlmostEqual(r["story_ledger_mass_error_percent"], 0.0, delta=1e-9)

    def test_storey_ledger_reconciles_to_applied_load(self):
        sg = self.report["storey_gravity"]
        self.assertEqual(len(sg["rows"]), 26)
        self.assertLess(abs(sg["reconciliation_error_kN"]), 1e-6)

    def test_base_support_mapping_is_76_mapped_nodes_all_fully_fixed(self):
        self.assertEqual(self.report["wall_base_support_count"], 76)
        self.assertEqual(self.report["wall_base_restraint_policy"], "SOURCE_ONLY")
        self.assertEqual(self.report["added_wall_mesh_support_tags"], [])   # no supports invented
        self.assertEqual(len(self.data["supports"]), 76)
        self.assertEqual({tuple(v) for v in self.data["supports"].values()}, {(1, 1, 1, 1, 1, 1)})

    def test_source_audits_are_not_modified(self):
        for name, digest in self.input_hashes.items():
            self.assertEqual(_sha(self.folder / name), digest, name)

    def test_stable_entries_and_config_defaults_are_written(self):
        self.assertEqual(self.manifest["version"], 118)
        self.assertEqual(self.manifest["report"], "OpenSees_Complete_Export_Report_V118.json")
        for role in ("gravity_model_script", "modal_model_script", "linear_model_script", "nonlinear_model_script"):
            self.assertTrue((self.folder / self.manifest[role]).is_file(), role)
        cfg = json.loads((self.folder / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8"))
        self.assertEqual((cfg["slab_bending_factor"], cfg["slab_bending_factor_sls"]), (0.25, 0.35))
        self.assertEqual(cfg["joint_volume_weight_policy"], "AUDIT_ONLY")
        self.assertEqual(cfg["etabs_beam_weight_policy"], "GROSS_SECTION_LENGTH")

    def test_gravity_entry_defaults_to_the_full_gravity_profile(self):
        text = (self.folder / self.manifest["gravity_model_script"]).read_text(encoding="utf-8")
        self.assertIn("GRAVITY_1.0D_1.0L", text)


class PrepareCompleteExportRefusals(unittest.TestCase):
    """Each source defect must block assembly with a precise message and write no model data."""
    CASES = {
        "units": ({"present_units": 3}, "kN-m-C units"),
        "links": ({"source_link_count": 2}, "LinkObj"),
        "point_masses": ({"additional_point_masses": [1]}, "additional assigned point masses"),
    }

    def _run(self, patch):
        with tempfile.TemporaryDirectory() as tmp:
            folder, runtime = Path(tmp) / "export", Path(tmp) / "runtime"
            folder.mkdir(); runtime.mkdir()
            for name in CORE_INPUTS:
                shutil.copy2(FIXTURES / name, folder / name)
            meta = json.loads((FIXTURES / METADATA).read_text(encoding="utf-8")); meta.update(patch)
            (folder / METADATA).write_text(json.dumps(meta), encoding="utf-8")
            _quiet_prepare(folder, runtime)
            report = json.loads((folder / "OpenSees_Complete_Export_Report_V118.json").read_text(encoding="utf-8"))
            return report, (folder / "OpenSees_Complete_Model_Data_V118.json").exists()

    def test_each_defect_blocks_assembly(self):
        for label, (patch, needle) in self.CASES.items():
            with self.subTest(label):
                report, wrote_model = self._run(patch)
                self.assertEqual(len(report["assembly_errors"]), 1)
                self.assertIn(needle, report["assembly_errors"][0])
                self.assertFalse(report["analysis_ready"])
                self.assertFalse(report.get("elastic_assembled", False))
                self.assertFalse(wrote_model)


if __name__ == "__main__":
    unittest.main()
