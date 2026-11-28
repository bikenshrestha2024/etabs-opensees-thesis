"""In-place PEER research material apply: backup, hash coherence, refusal, restore."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from components.nonlinear_time_history.material_draft import (
    apply_peer_research_material, restore_peer_apply)

CFG = "OpenSees_Complete_Model_Config_V118.json"
DATA = "OpenSees_Complete_Model_Data_V118.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        cfg = {"nonlinear_materials_file": "", "nonlinear_wall_fsam_tags": {},
               "nonlinear_parameters_reviewed": False, "keep": 1}
        (self.dir / CFG).write_text(json.dumps(cfg), encoding="utf-8")
        data = {"shells": [{"category": "SHEAR WALL",
                            "properties": {"property": "Wall 600", "thickness": 0.6}}],
                "config_sha256": sha(self.dir / CFG)}
        (self.dir / DATA).write_text(json.dumps(data), encoding="utf-8")
        (self.dir / "OpenSees_Load_Conversion_Audit.json").write_text("{}", encoding="utf-8")
        (self.dir / "OpenSees_Source_Model_Metadata_V118.json").write_text("{}", encoding="utf-8")
        self.cfg0 = (self.dir / CFG).read_bytes()
        self.data0 = (self.dir / DATA).read_bytes()

    def test_apply_sets_keys_files_backup_and_coherent_hash(self):
        out = apply_peer_research_material(self.dir, declared_by="biken", declare_review=True)
        cfg = json.loads((self.dir / CFG).read_text(encoding="utf-8"))
        self.assertEqual(cfg["nonlinear_materials_file"], "Research_Wall_Materials.py")
        self.assertEqual(cfg["nonlinear_wall_fsam_tags"], {"Wall 600": 962000})
        self.assertIs(cfg["nonlinear_parameters_reviewed"], True)
        self.assertEqual(cfg["keep"], 1)
        basis = cfg["nonlinear_parameters_review_basis"]
        self.assertIn("USER_DECLARED", basis["status"])
        self.assertIn("not calibration", basis["scope"])
        self.assertEqual(basis["declared_by"], "biken")
        data = json.loads((self.dir / DATA).read_text(encoding="utf-8"))
        self.assertEqual(data["config_sha256"], sha(self.dir / CFG))
        self.assertTrue((self.dir / "Research_Wall_Materials.py").is_file())
        self.assertTrue((self.dir / "Research_Wall_Parameters.json").is_file())
        backup = Path(out["backup_dir"])
        self.assertEqual((backup / CFG).read_bytes(), self.cfg0)
        self.assertEqual((backup / DATA).read_bytes(), self.data0)

    def test_declare_review_false_leaves_flag_false(self):
        apply_peer_research_material(self.dir, declared_by="biken", declare_review=False)
        cfg = json.loads((self.dir / CFG).read_text(encoding="utf-8"))
        self.assertIs(cfg["nonlinear_parameters_reviewed"], False)
        self.assertNotIn("nonlinear_parameters_review_basis", cfg)

    def test_refuses_to_overwrite_configured_project_materials(self):
        cfg = json.loads(self.cfg0)
        cfg["nonlinear_materials_file"] = "Project_Materials.py"
        (self.dir / CFG).write_text(json.dumps(cfg), encoding="utf-8")
        before = (self.dir / CFG).read_bytes()
        with self.assertRaises(ValueError):
            apply_peer_research_material(self.dir, declared_by="biken", declare_review=True)
        self.assertEqual((self.dir / CFG).read_bytes(), before)
        self.assertFalse(list(self.dir.glob("PEER_APPLY_BACKUP_*")))

    def test_restore_returns_original_bytes_and_removes_added_files(self):
        out = apply_peer_research_material(self.dir, declared_by="biken", declare_review=True)
        restore_peer_apply(out["backup_dir"])
        self.assertEqual((self.dir / CFG).read_bytes(), self.cfg0)
        self.assertEqual((self.dir / DATA).read_bytes(), self.data0)
        self.assertFalse((self.dir / "Research_Wall_Materials.py").exists())


if __name__ == "__main__":
    unittest.main()
