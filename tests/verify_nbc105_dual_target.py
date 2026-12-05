"""Exact NBC 105:2025 soil C/D dual-system regression, no recorded-motion claims."""
import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
from components.response_spectrum.nbc105_dual_target import (
    ch_modal_nltha,target_nltha_g,write_target_spectra,verify_target_csv,
    RC_DUAL_SHEAR_WALL)

class Targets(unittest.TestCase):
 def test_code_dual(self):
    self.assertEqual(RC_DUAL_SHEAR_WALL["R_mu_ULS"],3.5)
    self.assertEqual(RC_DUAL_SHEAR_WALL["omega_u_ULS"],1.4)
 def test_piecewise_soil_c(self):
    for T,y in [(0.,1.),(.1,2.5),(1.,2.5),(2.,1.25),(4.,.625),(6.,2.5*1*4/36)]:
        self.assertAlmostEqual(ch_modal_nltha(T,"C"),y)
 def test_piecewise_soil_d(self):
    for T,y in [(0.,1.),(.5,2.25),(2.,2.25),(4.,1.125),(5.,.9),(6.,2.25*2*5/36)]:
        self.assertAlmostEqual(ch_modal_nltha(T,"D"),y)
 def test_c_d_different_target(self):
    self.assertNotEqual(target_nltha_g(3,"C",zoning_Z=.35,importance_I=1),
                        target_nltha_g(3,"D",zoning_Z=.35,importance_I=1))
    self.assertAlmostEqual(target_nltha_g(1.5,"C",zoning_Z=.35,importance_I=1),2.5/1.5*.25)
    self.assertAlmostEqual(target_nltha_g(1.5,"D",zoning_Z=.35,importance_I=1),2.25*.25)
 def test_no_unreviewed_extrapolation(self):
    with self.assertRaises(ValueError):ch_modal_nltha(6.5,"D")
    with self.assertRaises(ValueError):ch_modal_nltha(1.,"B")
 def test_invalid_input_has_no_output_side_effect(self):
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)/"unused"
        with self.assertRaisesRegex(ValueError,"zoning_Z"):
            write_target_spectra(root,zoning_Z=-1,importance_I=1)
        self.assertFalse(root.exists())
 def test_prior_output_detected_before_creating_any_target(self):
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        previous=root/"NBC105_2025_RC_DUAL_Soil_D_ULS_Target_g.csv"
        previous.write_bytes(b"prior target spectrum")
        with self.assertRaises(FileExistsError):
            write_target_spectra(root,zoning_Z=.35,importance_I=1)
        self.assertEqual(previous.read_bytes(),b"prior target spectrum")
        self.assertEqual(list(root.iterdir()),[previous])
 def test_invalid_grid_and_factors_have_no_output(self):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "unused"
        for opts in ({"step_s": .0000000001}, {"step_s": .007},
                     {"step_s": .000001}, {"step_s": float("inf")},
                     {"start_s": True}, {"end_s": float("nan")},
                     {"zoning_Z": .41}, {"importance_I": True},
                     {"importance_I": 5e-324}):
            with self.subTest(opts=opts):
                args = dict(zoning_Z=.35, importance_I=1)
                args.update(opts)
                with self.assertRaises(ValueError):
                    write_target_spectra(root, **args)
                self.assertFalse(root.exists())

 def test_grid_endpoint_and_manifest_hashes(self):
    with tempfile.TemporaryDirectory() as folder:
        result = write_target_spectra(folder, zoning_Z=.35, importance_I=1,
                                      start_s=.05, end_s=6., step_s=.005)
        self.assertEqual(result["period_count"],1191)
        for soil, path in result["target_files"].items():
            self.assertEqual(result["target_files_sha256"][soil],
                             hashlib.sha256(Path(path).read_bytes()).hexdigest())
            with Path(path).open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(rows[0]["T_s"],"0.050000000")
            self.assertEqual(rows[-1]["T_s"],"6.000000000")
            self.assertEqual(len(rows),1191)
            for row in rows:
                self.assertAlmostEqual(float(row["Sa_g"]),
                    target_nltha_g(float(row["T_s"]),soil,zoning_Z=.35,importance_I=1),
                    places=11)
            checked=verify_target_csv(path,soil,zoning_Z=.35,importance_I=1)
            self.assertFalse(checked["full_code_period_domain_spanned"])
            self.assertFalse(checked["site_and_system_qualification_verified"])

 def test_malformed_csv_rejected(self):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"target.csv"
        for content in ("T_s,Sa_g,Sa_g\n0,.25,.25\n1,.625,.625\n2,.3125,.3125\n",
                        "T_s,period_s,Sa_g\n0,0,.25\n1,1,.625\n2,2,.3125\n",
                        "T_s,Sa_g\n0,.25\n1\n2,.3125\n",
                        'T_s,Sa_g\n0,"0.2"5\n1,.625\n2,.3125\n',
                        "T_s,Sa_g\n0,.25\n1,.625,extra\n2,.3125\n"):
            path.write_text(content,encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_target_csv(path,"C",zoning_Z=.35,importance_I=1)

 def test_zero_ordinates_cannot_pass_absolute_tolerance(self):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "target.csv"
        path.write_text("T_s,Sa_g\n0,0\n1,0\n2,0\n", encoding="utf-8")
        checked = verify_target_csv(path, "C", zoning_Z=.35, importance_I=1e-5)
        self.assertEqual(checked["mismatch_count"], 3)
        self.assertEqual(checked["status"], "TARGET_ORDINATES_DIFFER_FROM_NBC_FORMULA")

 def test_mismatch_count_and_first_twenty_preserve_order(self):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "target.csv"
        rows = ["T_s,Sa_g"] + [f"{i / 10},1" for i in range(31)]
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        checked = verify_target_csv(path, "C", zoning_Z=.35, importance_I=1)
        self.assertEqual(checked["mismatch_count"], 31)
        self.assertEqual([row["period_s"] for row in checked["first_mismatches"]],
                         [i / 10 for i in range(20)])

 def test_separate_csv_roundtrip(self):
    with tempfile.TemporaryDirectory() as root:
        data=write_target_spectra(root,zoning_Z=.35,importance_I=1,step_s=.05)
        self.assertEqual(len(data["target_files"]),2)
        for soil in ("C","D"):
            checked=verify_target_csv(data["target_files"][soil],soil,
                                      zoning_Z=.35,importance_I=1)
            self.assertEqual(checked["mismatch_count"],0)
            self.assertFalse(checked["matched_accelerogram_spectra_verified"])
        wrong=verify_target_csv(data["target_files"]["D"],"C",
                                 zoning_Z=.35,importance_I=1)
        self.assertGreater(wrong["mismatch_count"],0)

if __name__=="__main__":unittest.main()
