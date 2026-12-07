"""Gravity comparison bundle: missing evidence and upload artifact regression."""
import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from components.gravity.comparison_bundle import export_bundle

class GravityBundleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.export=self.root/"export"; self.export.mkdir()
        self.gravity=self.root/"gravity";self.gravity.mkdir()
        (self.export/"OpenSees_Complete_Model_Data_V118.json").write_text(
            '{"model":"synthetic"}',encoding="utf8")
        self.sample={"ok":True,"nodes":[{"tag":1,"x_m":0,"y_m":0,"z_m":0,
                    "ux_m":0,"uy_m":0,"uz_m":-0.01,
                    "rx_rad":0,"ry_rad":0,"rz_rad":0}],
                     "reactions":[{"node_tag":1,"rx_kN":0,"ry_kN":0,"rz_kN":100}],
                     "local_forces":[{"tag":200,"N_i_kN":10,"N_j_kN":-10}],
                     "report":{"applied_vertical_load_kN":100}}
        (self.gravity/"Gravity_Result_V110.json").write_text(
            json.dumps(self.sample),encoding="utf8")
    def test_bundle_contains_manifest_and_numeric_exports(self):
        audit,zip_path=export_bundle(self.export,self.gravity,self.root/"out")
        self.assertTrue(zip_path.is_file())
        self.assertEqual(audit["openSees_support_rz_kN"],100)
        self.assertFalse(audit["compare_verified"])
        self.assertTrue(any(x["file"]=="etabs/etabs_gravity.json" for x in audit["missing"]))
        with zipfile.ZipFile(zip_path) as z:
            names=z.namelist()
            self.assertTrue(any(s.endswith("/opensees/nodes.csv") for s in names))
            self.assertTrue(any(s.endswith("/opensees/reactions.csv") for s in names))
            self.assertTrue(any(s.endswith("/opensees/local_forces.csv") for s in names))
            self.assertTrue(any(s.endswith("/EVIDENCE_MANIFEST.json") for s in names))
            for result in ("GRAVITY_VALIDATION_SCORECARD.json",
                           "GRAVITY_VALIDATION_SCORECARD.csv",
                           "GRAVITY_VALIDATION_SCORECARD.txt"):
                self.assertTrue(any(n.endswith("/"+result) for n in names),result)
            score_name=next(n for n in names if n.endswith(
                "/GRAVITY_VALIDATION_SCORECARD.json"))
            score=json.loads(z.read(score_name))
            self.assertEqual(score["conclusion"],"NOT_STRUCTURALLY_VALIDATED")
            self.assertEqual({x["key"] for x in score["rows"]},
                {"beam_weight","joint_volume","solver","global","foundation","evidence"})
    def test_preserves_source_and_versions_without_overwrite(self):
        path=self.gravity/"Gravity_Result_V110.json"
        original=hashlib.sha256(path.read_bytes()).hexdigest()
        _,first=export_bundle(self.export,self.gravity,self.root/"out")
        first_hash=hashlib.sha256(first.read_bytes()).hexdigest()
        (self.gravity/"New_Result.csv").write_text("node,Rz\n1,123\n",encoding="utf8")
        _,second=export_bundle(self.export,self.gravity,self.root/"out")
        self.assertNotEqual(first,second)
        self.assertTrue(second.name.endswith("_V02.zip"))
        self.assertTrue((self.root/"out"/second.stem/"EVIDENCE_MANIFEST.json").is_file())
        self.assertEqual(first_hash,hashlib.sha256(first.read_bytes()).hexdigest())
        self.assertEqual(original,hashlib.sha256(path.read_bytes()).hexdigest())

    def test_repeat_reuses_evidence_despite_appended_gui_log_and_sidecars(self):
        log=self.gravity/"Gravity_GUI_Actions.log"
        log.write_text("solver finished\n",encoding="utf8")
        meta=self.gravity/"00_PROCESSING_METADATA"/"ARTIFACTS"
        meta.mkdir(parents=True)
        sidecar=meta/"Gravity_Storey_Load_Breakdown_V131.csv.processing.json"
        sidecar.write_text('{"duration":1}',encoding="utf8")
        (self.gravity/"Frame_Actions.csv").write_text("frame,N\n1,12\n",encoding="utf8")
        review=self.gravity/"06_REVIEW"
        review.mkdir()
        (review/"old_manifest.json").write_text("{}",encoding="utf8")
        out=review/"Gravity_Evidence"
        _,first=export_bundle(self.export,self.gravity,out)
        log.write_text("solver finished\npackage published\n",encoding="utf8")
        sidecar.write_text('{"duration":2}',encoding="utf8")
        _,second=export_bundle(self.export,self.gravity,out)
        self.assertEqual(first,second)
        with zipfile.ZipFile(first) as archive:
            self.assertFalse(any("00_PROCESSING_METADATA/" in name or "06_REVIEW/" in name
                                 for name in archive.namelist()))
            self.assertTrue(any(name.endswith("/Frame_Actions.csv") for name in archive.namelist()))
        self.assertTrue(sidecar.is_file())

    def test_damaged_prior_package_is_not_reused(self):
        out=self.root/"out"
        _,first=export_bundle(self.export,self.gravity,out)
        first.write_bytes(b"invalid ZIP")
        _,second=export_bundle(self.export,self.gravity,out)
        self.assertNotEqual(first,second)
        self.assertEqual(first.read_bytes(),b"invalid ZIP")
        self.assertTrue(zipfile.is_zipfile(second))

    def test_reuse_requires_the_manifest_inventory_in_both_outputs(self):
        for mutation in ("expanded extra", "ZIP extra", "ZIP duplicate"):
            with self.subTest(mutation=mutation):
                out = self.root / mutation
                original, first = export_bundle(self.export, self.gravity, out)
                folder = Path(original["output_folder"])
                if mutation == "expanded extra":
                    (folder / "unlisted.txt").write_bytes(b"outdated evidence")
                else:
                    with zipfile.ZipFile(first, "a") as archive:
                        if mutation == "ZIP extra":
                            archive.writestr(f"{first.stem}/unlisted.txt", b"outdated evidence")
                        else:
                            name = f"{first.stem}/opensees/reactions.csv"
                            with self.assertWarnsRegex(UserWarning, "Duplicate name"):
                                archive.writestr(name, archive.read(name))
                old_bytes = first.read_bytes()
                report, second = export_bundle(self.export, self.gravity, out)
                self.assertEqual(second.name, f"{first.stem}_V02.zip")
                self.assertEqual(first.read_bytes(), old_bytes)
                if mutation == "expanded extra":
                    self.assertEqual((folder / "unlisted.txt").read_bytes(), b"outdated evidence")

                metadata = {"EVIDENCE_MANIFEST.json", "EVIDENCE_FILE_PATHS.txt",
                            "README_UPLOAD_FIRST.txt", "REVIEW_76_NODES_FIRST.txt"}
                expected = metadata | {item["relative_path"] for item in report["packaged_files"]}
                new_folder = Path(report["output_folder"])
                self.assertEqual(
                    {entry.relative_to(new_folder).as_posix() for entry in new_folder.rglob("*")
                     if entry.is_file()},
                    expected,
                )
                with zipfile.ZipFile(second) as archive:
                    self.assertCountEqual(
                        archive.namelist(), [f"{second.stem}/{name}" for name in expected])
                reused, third = export_bundle(self.export, self.gravity, out)
                self.assertEqual(third, second)
                self.assertTrue(reused["reused_existing_bundle"])

    def test_zip_is_verified_on_its_destination_volume(self):
        checked = []
        testzip = zipfile.ZipFile.testzip

        def record_staging_location(archive):
            checked.append(Path(archive.filename))
            return testzip(archive)

        with patch.object(zipfile.ZipFile, "testzip", record_staging_location):
            report, archive = export_bundle(
                self.export, self.gravity, self.root / "out",
                zip_output_dir=self.root / "uploads")

        staged, = checked
        self.assertEqual(staged.parent.parent, archive.parent)
        self.assertEqual(list(archive.parent.iterdir()), [archive])
        manifest = Path(report["output_folder"]) / "EVIDENCE_MANIFEST.json"
        with zipfile.ZipFile(archive) as bundle:
            self.assertEqual(bundle.read(f"{archive.stem}/{manifest.name}"),
                             manifest.read_bytes())

    def test_competing_zip_is_preserved_and_failed_folder_is_rolled_back(self):
        out = self.root / "out"
        uploads = self.root / "uploads"
        name = "Gravity_ETABS_OpenSees_Evidence"
        contested = uploads / "07_EXPORT_ZIP" / f"{name}.zip"
        testzip = zipfile.ZipFile.testzip

        def publish_competing_zip(archive):
            invalid = testzip(archive)
            with zipfile.ZipFile(contested, "x") as other:
                other.writestr("other.txt", "competing evidence")
            return invalid

        with patch.object(zipfile.ZipFile, "testzip", publish_competing_zip):
            with self.assertRaises(FileExistsError):
                export_bundle(self.export, self.gravity, out, zip_output_dir=uploads)

        self.assertEqual(list(out.iterdir()), [])
        self.assertEqual(list(contested.parent.iterdir()), [contested])
        with zipfile.ZipFile(contested) as other:
            self.assertEqual(other.read("other.txt"), b"competing evidence")
        report, archive = export_bundle(self.export, self.gravity, out, zip_output_dir=uploads)
        self.assertEqual(archive.name, f"{name}_V02.zip")
        self.assertTrue((Path(report["output_folder"]) / "EVIDENCE_MANIFEST.json").is_file())

    def test_archive_stores_identical_case_payload_once_and_records_alias(self):
        direct = self.gravity / "Gravity_ETABS_OpenSees_Direct"
        direct.mkdir()
        native = direct / "etabs_gravity.json"
        payload = b'{"case":"1. DL + LL","reference":"native"}'
        native.write_bytes(payload)

        manifest, archive = export_bundle(
            self.export, self.gravity, self.root / "out", etabs_json=native)

        alias, = [row for row in manifest["archive_aliases"]
                  if row["relative_path"].endswith("/etabs_gravity.json")]
        self.assertEqual(alias["stored_as"], "etabs/etabs_gravity.json")
        self.assertEqual(alias["sha256"], hashlib.sha256(payload).hexdigest())
        with zipfile.ZipFile(archive) as bundle:
            members = [name for name in bundle.namelist()
                       if name.endswith("/etabs_gravity.json")]
            self.assertEqual(len(members), 1)
            self.assertTrue(members[0].endswith("/" + alias["stored_as"]))
            self.assertEqual(bundle.read(members[0]), payload)
        self.assertEqual(native.read_bytes(), payload)

    def test_selected_case_direct_comparison_owns_canonical_archive_path(self):
        direct = self.gravity / "Gravity_ETABS_OpenSees_Direct"
        direct.mkdir()
        (direct / "Gravity_All_Support_Nodes.csv").write_text("point,Rz\n1,123\n")
        comparison_root = self.root / "comparison_root"
        stale = comparison_root / direct.name
        stale.mkdir(parents=True)
        (stale / "Gravity_All_Support_Nodes.csv").write_text("point,Rz\n9,999\n")

        _, archive = export_bundle(self.export, self.gravity, self.root / "out",
                                   comparison_root=comparison_root)

        with zipfile.ZipFile(archive) as bundle:
            member, = [name for name in bundle.namelist()
                       if name.endswith("/Gravity_All_Support_Nodes.csv")]
            self.assertTrue(member.endswith("/direct_comparison/Gravity_All_Support_Nodes.csv"))
            self.assertIn(b"1,123", bundle.read(member))

    def test_bundle_always_exports_opensees_source_nodal_loads(self):
        model={"nodes":{"1":[0,0,0]},
               "unfactored_patterns":{"Dead":{"1":[0,0,-50,0,0,0]},
                                     "Live":{"1":[0,0,-50,0,0,0]}}}
        (self.export/"OpenSees_Complete_Model_Data_V118.json").write_text(
            json.dumps(model),encoding="utf8")
        audit,zip_path=export_bundle(self.export,self.gravity,self.root/"nodal")
        with zipfile.ZipFile(zip_path) as archive:
            keys=archive.namelist()
            self.assertTrue(any(key.endswith(
                "/opensees/OpenSees_Applied_Nodal_Gravity_By_Pattern.csv")
                for key in keys))
            self.assertTrue(any(key.endswith(
                "/opensees/OpenSees_Applied_Nodal_Gravity_Summary.json")
                for key in keys))

    def test_native_quantity_bundle_uses_current_manifest_and_hashes(self):
        native = self.gravity / "Gravity_ETABS_OpenSees_Direct" / "ETABS_Native_Quantity_Tables"
        native.mkdir(parents=True)
        mesh = native / "ETABS_NATIVE_ANALYTICAL_MESH.json"
        mesh.write_text('{"status":"PARTIAL_NATIVE_API_EVIDENCE"}', encoding="utf-8")
        stale = native / ("etabs_table_" + "1" * 16 + ".csv")
        stale.write_text("old response rows", encoding="utf-8")
        tampered = native / ("etabs_table_" + "2" * 16 + ".csv")
        tampered.write_text("changed response rows", encoding="utf-8")
        (native / "ETABS_NATIVE_ALL_TABLE_NAMES.json").write_text("[]", encoding="utf-8")
        manifest = {"schema": "etabs-native-quantity-raw-v1",
                    "analytical_mesh_api": {"file": mesh.name,
                        "sha256": hashlib.sha256(mesh.read_bytes()).hexdigest()},
                    "table_exports": [{"file": tampered.name, "sha256": "0" * 64}]}
        (native / "ETABS_NATIVE_QUANTITY_MANIFEST.json").write_text(
            json.dumps(manifest), encoding="utf-8")

        _, archive = export_bundle(self.export, self.gravity, self.root / "native_bundle")
        with zipfile.ZipFile(archive) as reader:
            names = reader.namelist()
            self.assertTrue(any(name.endswith("/" + mesh.name) for name in names))
            self.assertTrue(any(name.endswith("/ETABS_NATIVE_QUANTITY_MANIFEST.json") for name in names))
            for filename in (stale.name, tampered.name, "ETABS_NATIVE_ALL_TABLE_NAMES.json"):
                self.assertFalse(any(name.endswith("/" + filename) for name in names))
        self.assertEqual(stale.read_text(encoding="utf-8"), "old response rows")

    def test_failed_direct_rerun_does_not_publish_the_previous_manifest(self):
        from components.validation.gravity_etabs_direct import connect_and_compare

        direct = self.gravity / "Gravity_ETABS_OpenSees_Direct"
        native = direct / "ETABS_Native_Quantity_Tables"
        native.mkdir(parents=True)
        prior = native / "ETABS_NATIVE_QUANTITY_MANIFEST.json"
        old_bytes = b'{"schema":"etabs-native-quantity-raw-v1","status":"previous"}'
        prior.write_bytes(old_bytes)
        with self.assertRaisesRegex(ValueError, "source EDB identity"):
            connect_and_compare(self.export, self.gravity / "Gravity_Result_V110.json",
                                output_dir=direct)
        self.assertEqual(json.loads(prior.read_bytes())["table_exports"], [])
        previous, = native.glob("ETABS_NATIVE_QUANTITY_MANIFEST_*.json")
        self.assertEqual(previous.read_bytes(), old_bytes)

    def test_dual_source_76_not_replaced_by_selected_32(self):
        # Regression: evidence selected from primary 32 cannot substitute
        # for source 76; ETABS zero vs OpenSees nonzero stays a mismatch.
        model=self.export/"OpenSees_Element_Connectivity.json"
        points=[{"opensees_node_tag":i,"etabs_point_name":str(i),
                 "coordinates_m":[float(i),0.0,0.0]}
                for i in range(1,77)]
        model.write_text(json.dumps({"node_map":points}),encoding="utf8")
        dual=self.root/"dual";(dual/"ETABS_SOURCE_SUPPORTS").mkdir(parents=True)
        (dual/"CONTINUOUS_WALL_BASE_FIXED").mkdir(parents=True)
        def report(count, strategy):
            result=dict(self.sample,
                model_script=str(self.export/"OpenSees_Complete_Gravity_Model.py"),
                gravity_profile="GRAVITY_1.0D_1.0L",
                wall_support_strategy=strategy,
                nodes=[{"tag":i,"x_m":float(i),"y_m":0.0,"z_m":0.0,
                        "ux_m":0,"uy_m":0,"uz_m":0}
                       for i in range(1,77)],
                reactions=[{"node_tag":i,"rx_kN":0,"ry_kN":0,"rz_kN":76/count}
                           for i in range(1,count+1)],
                report={"applied_vertical_load_kN":76.0})
            return result
        self.gravity.joinpath("Gravity_Result_V110.json").write_text(
            json.dumps(report(32,"ETABS_NONZERO_REACTION_DIAGNOSTIC")))
        for name,count in (("ETABS_SOURCE_SUPPORTS",76),
                           ("CONTINUOUS_WALL_BASE_FIXED",76)):
            (dual/name/"Gravity_Result_V110.json").write_text(
                json.dumps(report(count,name)),encoding="utf8")
        (dual/"ETABS_SOURCE_SUPPORTS"/"Gravity_Response").mkdir()
        (dual/"ETABS_SOURCE_SUPPORTS"/"Gravity_Response"/"Source_76_Load_Path.csv").write_text(
            "source,force_kN\\nmember,76\\n",encoding="utf8")
        # The native table has 32 nonzero source reactions and 44 zeros.
        # They are legitimate recorded zeros, not absent data.
        etabs=self.root/"native_etabs.json"
        etabs.write_text(json.dumps({"joint_reactions":[
            {"point":str(i),"x_m":float(i),"y_m":0.0,"z_m":0.0,
             "rz_global_kN":76/32 if i<=32 else 0.0,
             "global_z_basis":"GLOBAL_Z_VERIFIED_DEFAULT_AXES"}
            for i in range(1,77)]}),encoding="utf8")
        audit,archive=export_bundle(
            self.export,self.gravity,self.root/"out_dual",
            etabs_json=etabs,dual_run_dir=dual)
        with zipfile.ZipFile(archive) as zipped:
            n=next(x for x in zipped.namelist()
                   if x.endswith("node_audit_76/Gravity_76_Source_Support_Reactions.json"))
            result=json.loads(zipped.read(n))
            self.assertEqual(result["matched_count"],76)
            self.assertEqual(result["missing_or_unverified"],0)
            self.assertEqual(result["selected_result_source"],
                             "dual_run/ETABS_SOURCE_SUPPORTS")
            self.assertEqual(result["solver_input_identity"],"LEGACY_UNBOUND_DIAGNOSTIC")
            self.assertTrue(any(item["file"]=="node_audit_76/SOLVER_INPUT_SHA256"
                                for item in audit["missing_required"]))
            self.assertEqual(result["etabs_zero_opensees_nonzero_count"],44)
            self.assertEqual(result["engineering_gate"],
                             "RESTRAINED_NODE_REACTION_MISMATCH")
            self.assertTrue(any(
                item["file"]=="node_audit_76/ETABS_ZERO_VS_OPENSEES_NONZERO"
                for item in audit["missing_required"]))
            self.assertTrue(any(
                "all_case_outputs/source_76_full/" in name
                for name in zipped.namelist()))
        self.assertEqual(audit["missing_required_count"],
                         len(audit["missing_required"]))
        self.assertEqual(audit["not_produced_optional_count"],
                         len(audit["not_produced_optional"]))

    def test_dual_source_identity_rejects_conflicting_or_missing_hashes(self):
        from copy import deepcopy
        from components.gravity.comparison_bundle import _dual_gravity_input_identity
        selected={"model_script":"model.py","gravity_profile":"GRAVITY_1.0D_1.0L",
            "report":{"applied_vertical_load_kN":76},"model_sha256":"a"*64,
            "model_input_sha256":{"model.py":"a"*64,
                "OpenSees_Complete_Model_Data_V118.json":"b"*64,
                "OpenSees_Complete_Model_Config_V118.json":"c"*64,
                "OpenSees_Element_Connectivity.json":"d"*64}}
        self.assertEqual(_dual_gravity_input_identity(selected,deepcopy(selected),"d"*64),
                         "RECORDED_INPUT_SHA_MATCH_TOPOLOGY_VERIFIED")
        different=deepcopy(selected)
        different["model_input_sha256"]["OpenSees_Complete_Model_Config_V118.json"]="e"*64
        with self.assertRaisesRegex(ValueError,"hashes differ"):
            _dual_gravity_input_identity(selected,different,"d"*64)
        with self.assertRaisesRegex(ValueError,"topology hash differs"):
            _dual_gravity_input_identity(selected,deepcopy(selected),"f"*64)
        partial=deepcopy(selected)
        partial.pop("model_input_sha256")
        with self.assertRaisesRegex(ValueError,"hashes differ"):
            _dual_gravity_input_identity(selected,partial,"d"*64)
        wrong_profile=deepcopy(selected)
        wrong_profile["gravity_profile"]="SEISMIC_SOURCE"
        with self.assertRaisesRegex(ValueError,"not full gravity"):
            _dual_gravity_input_identity(wrong_profile,selected,"d"*64)

    def test_failure_not_mislabeled_as_good_evidence(self):
        self.sample["ok"]=False
        (self.gravity/"Gravity_Result_V110.json").write_text(json.dumps(self.sample))
        with self.assertRaisesRegex(ValueError,"successful solver"):
            export_bundle(self.export,self.gravity,self.root/"failed")
    def test_etabs_source_carried_without_claiming_equivalence(self):
        etabs=self.root/"etabs.json"
        etabs.write_text('{"case":"DEAD+LIVE","status":"UNVERIFIED"}')
        audit,z=export_bundle(self.export,self.gravity,self.root/"with_etabs",etabs_json=etabs)
        self.assertFalse(audit["compare_verified"])
        with zipfile.ZipFile(z) as obj:
            self.assertTrue(any(n.endswith("/etabs/etabs_gravity.json") for n in obj.namelist()))
    def test_oversize_essential_model_is_preserved_losslessly_if_compressible(self):
        # Compression is only a transport representation; retain exact bytes
        # and hash to make model mapping and source mass audit reproducible.
        raw=b'{"nodes":'+b' '*20000+b'}'
        model=self.export/"OpenSees_Complete_Model_Data_V118.json"
        model.write_bytes(raw)
        report,archive=export_bundle(
            self.export,self.gravity,self.root/"compressed",max_file_mb=.01)
        nested=[item for item in report["source_files"]
                if item.get("representation")=="LOSSLESS_NESTED_ZIP"]
        self.assertEqual(len(nested),1)
        self.assertEqual(nested[0]["original_sha256"],
                         hashlib.sha256(raw).hexdigest())
        with zipfile.ZipFile(archive) as z:
            item=next(n for n in z.namelist()
                if n.endswith("compressed_originals/OpenSees_Complete_Model_Data_V118.json.zip"))
            import io
            with zipfile.ZipFile(io.BytesIO(z.read(item))) as z2:
                self.assertEqual(z2.read("OpenSees_Complete_Model_Data_V118.json"),raw)
        self.assertFalse(any(
            x["file"]=="source/OpenSees_Complete_Model_Data_V118.json"
            for x in report["oversize_skipped"]))

    def test_oversize_file_is_flagged(self):
        (self.export/"Gravity_Source_Load_Detail_V131.csv").write_text("0123456789"*150)
        audit,_=export_bundle(self.export,self.gravity,self.root/"small",max_file_mb=.0001)
        self.assertTrue(any(x["file"].endswith("Gravity_Source_Load_Detail_V131.csv")
                            for x in audit["oversize_skipped"]))

if __name__=="__main__":
    unittest.main()
