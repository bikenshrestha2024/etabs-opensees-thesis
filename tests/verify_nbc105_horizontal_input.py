"""Horizontal three-dimensional OpenSees input mapping / NBC vertical scope."""
import hashlib
import json
import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from components.nonlinear_time_history.nbc105_horizontal_input import (
 TRIGGERS,vertical_acceleration_review,component_direction_mapping,unit_and_scale,
 applied_motion_manifest,write_manifest)
class EarthquakeInputTests(unittest.TestCase):
 def test_vertical_not_automatically_waived(self):
    r=vertical_acceleration_review({"horizontal_cantilever_gt_5m":False})
    self.assertEqual(r["status"],"INCOMPLETE_REVIEW_NO_VERTICAL_EXCLUSION")
    self.assertEqual(len(r["unknown"]),4)
 def test_all_negative_review_is_not_blanket_approval(self):
    features={k:False for k in (
      "unsupported_horizontal_span_ge_20m","horizontal_cantilever_gt_5m",
      "prestressed_horizontal_component","beam_supporting_column",
      "base_isolation")}
    r=vertical_acceleration_review(features)
    self.assertEqual(r["status"],"NO_CLAUSE_4_3_TRIGGER_DECLARED_REVIEW_REQUIRED")
 def test_transfer_beam_triggers(self):
    r=vertical_acceleration_review({"horizontal_cantilever_gt_5m":False,
                                   "beam_supporting_column":True})
    self.assertEqual(r["status"],"VERTICAL_ACTION_CONSIDERATION_TRIGGERED")
 def test_all_243_feature_states(self):
    from itertools import product
    from components.nbc105.clause_04_seismic_hazard import VERTICAL_LOADING_CASES
    self.assertEqual(tuple(note for _,note in TRIGGERS), VERTICAL_LOADING_CASES)
    for values in product((True,False,None), repeat=5):
        with self.subTest(values=values):
            features=dict(zip((key for key,_ in TRIGGERS),values))
            r=vertical_acceleration_review(features)
            self.assertEqual(r["declared_features"],features)
            self.assertEqual(len(r["triggers"]),sum(v is True for v in values))
            self.assertEqual(len(r["unknown"]),sum(v is None for v in values))
            expected=True if True in values else None if None in values else False
            self.assertIs(r["vertical_action_consideration_required"],expected)
            self.assertFalse(r["horizontal_only_design_approved"])
            self.assertFalse(r["vertical_action_exclusion_approved"])
            self.assertFalse(r["source_feature_evidence_verified"])
            self.assertTrue(r["engineering_review_required"])

 def test_invalid_declarations_and_coefficient(self):
    key=TRIGGERS[0][0]
    for features in ({key:0},{key:1},{key:"false"},{key:[]},{"typo":False},{"_note":False},[]):
        with self.subTest(features=features),self.assertRaises(ValueError):
            vertical_acceleration_review(features)
    for z in (True,0,-.1,.41,float("nan"),float("inf")):
        with self.subTest(z=z),self.assertRaises(ValueError):
            vertical_acceleration_review({},zoning_z=z)
    from components.nbc105.clause_04_seismic_hazard import vertical_spectrum_coefficient
    r=vertical_acceleration_review({},zoning_z=.35)
    self.assertEqual(r["vertical_elastic_spectrum_coefficient_g"],vertical_spectrum_coefficient(.35))
    self.assertFalse(r["vertical_spectrum_applied"])
    self.assertFalse(r["site_zoning_verified"])
    self.assertIsNone(vertical_acceleration_review({})["vertical_elastic_spectrum_coefficient_g"])

 def test_cli_snapshot_and_exit_contract(self):
    launcher=Path(__file__).resolve().parents[1]/"21_NBC105_VERTICAL_APPLICABILITY_REVIEW.py"
    main=runpy.run_path(str(launcher))["main"]
    with TemporaryDirectory() as folder:
        source=Path(folder)/"features.json"
        dest=Path(folder)/"report.json"
        for features,exit_code in (({},2),({TRIGGERS[0][0]:True},2),
                                    ({key:False for key,_ in TRIGGERS},0)):
            raw=bytes((239,187,191))+json.dumps(features).encode("utf-8")
            source.write_bytes(raw)
            self.assertEqual(main([str(source),"--output",str(dest),"--Z",".35"]),exit_code)
            report=json.loads(dest.read_text(encoding="utf-8"))
            self.assertEqual(report["feature_input_sha256"],hashlib.sha256(raw).hexdigest())
            self.assertFalse(report["vertical_action_exclusion_approved"])
            self.assertEqual(source.read_bytes(),raw)
        old=dest.read_bytes()
        key=TRIGGERS[0][0]
        for raw in (('{"'+key+'":true,"'+key+'":false}').encode(),
                    ('{"'+key+'":NaN}').encode()):
            source.write_bytes(raw)
            with self.assertRaises(ValueError):
                main([str(source),"--output",str(dest)])
            self.assertEqual(dest.read_bytes(),old)
            self.assertEqual(source.read_bytes(),raw)

 def test_xy_yx_swaps_not_simultaneous_x_only(self):
    self.assertEqual(component_direction_mapping("XY"),(("A",1),("B",2)))
    self.assertEqual(component_direction_mapping("YX"),(("B",1),("A",2)))
    with self.assertRaises(ValueError):component_direction_mapping("XZ")
 def test_conversion_exactly_once(self):
    self.assertAlmostEqual(unit_and_scale("g",1.45),9.81*1.45)
    self.assertAlmostEqual(unit_and_scale("m/s2",1.45),1.45)
    with self.assertRaisesRegex(ValueError,"must be 1.0"):unit_and_scale("g",1.45,already_scaled=True)
    self.assertAlmostEqual(unit_and_scale("g",1.0,already_scaled=True),9.81)
    with self.assertRaisesRegex(ValueError, "factor must be finite"):
        unit_and_scale("g", 1e308)
 def test_two_horizontal_and_same_scale(self):
    base=dict(record_a="a.at2",record_b="b.at2",dt_s=.005,
              units_a="g",units_b="m/s2",pair_scale=1.45)
    x=applied_motion_manifest(orientation="XY",**base)
    y=applied_motion_manifest(orientation="YX",**base)
    self.assertEqual(x["directions"],[1,2])
    self.assertFalse(x["vertical_dof_3_used"])
    self.assertEqual([r["source_component"] for r in x["commands"]],["A","B"])
    self.assertEqual([r["source_component"] for r in y["commands"]],["B","A"])
    self.assertAlmostEqual(y["commands"][0]["path_factor_m_s2"],1.45)
 def test_command_manifest_cannot_overwrite_input_records(self):
    import os
    with TemporaryDirectory() as folder:
        root=Path(folder)
        a,b=root/"a.at2",root/"b.at2"
        a.write_bytes(b"A original")
        b.write_bytes(b"B original")
        before=(a.read_bytes(),b.read_bytes())
        alias=root/"alias.json"
        destinations=[a,b]
        try:
            os.link(b,alias)
        except OSError:
            pass  # Direct source protection remains exercised.
        else:
            destinations.append(alias)
        for destination in destinations:
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(ValueError,"overwrite input"):
                    write_manifest(destination,orientation="XY",record_a=a,
                        record_b=b,dt_s=.005,units_a="g",units_b="m/s2",
                        pair_scale=1.45)
                self.assertEqual((a.read_bytes(),b.read_bytes()),before)

 def test_command_manifest_preserves_mapping_and_source_bytes(self):
    with TemporaryDirectory() as folder:
        root=Path(folder)
        a,b=root/"a.at2",root/"b.at2"
        a.write_bytes(b"A original")
        b.write_bytes(b"B original")
        destination=root/"results"/"manifest.json"
        result=write_manifest(destination,orientation="YX",record_a=a,
            record_b=b,dt_s=.005,units_a="g",units_b="m/s2",
            pair_scale=1.45)
        self.assertEqual(json.loads(destination.read_text(encoding="utf-8")),result)
        self.assertEqual([c["source_component"] for c in result["commands"]],["B","A"])
        self.assertEqual([c["dof"] for c in result["commands"]],[1,2])
        self.assertAlmostEqual(result["commands"][0]["path_factor_m_s2"],1.45)
        self.assertAlmostEqual(result["commands"][1]["path_factor_m_s2"],14.2245)
        self.assertEqual((a.read_bytes(),b.read_bytes()),(b"A original",b"B original"))

 def test_vertical_report_cannot_overwrite_features(self):
    launcher=Path(__file__).resolve().parents[1]/"21_NBC105_VERTICAL_APPLICABILITY_REVIEW.py"
    with TemporaryDirectory() as folder:
        features=Path(folder)/"features.json"
        features.write_bytes(b"{}")
        main=runpy.run_path(str(launcher))["main"]
        argv=[str(launcher),str(features),"--output",str(features)]
        with patch("sys.argv",argv),self.assertRaisesRegex(ValueError,"overwrite input"):
            main()
        self.assertEqual(features.read_bytes(),b"{}")

 def test_vertical_report_rejects_hardlink_to_input(self):
    import os
    launcher=Path(__file__).resolve().parents[1]/"21_NBC105_VERTICAL_APPLICABILITY_REVIEW.py"
    main=runpy.run_path(str(launcher))["main"]
    with TemporaryDirectory() as folder:
        source=Path(folder)/"features.json"
        alias=Path(folder)/"alias.json"
        source.write_bytes(b"{}")
        try:
            os.link(source,alias)
        except OSError as exc:
            self.skipTest("Hard links unavailable: "+str(exc))
        with self.assertRaisesRegex(ValueError,"overwrite input"):
            main([str(source),"--output",str(alias)])
        self.assertEqual(source.read_bytes(),b"{}")
        self.assertEqual(alias.read_bytes(),b"{}")

if __name__=="__main__":unittest.main()
