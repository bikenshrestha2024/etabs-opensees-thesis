"""TDD for exact-case ESM exports and shared 32/76/97 physical support contract.

No solver, native ETABS or private model required. [REF docs/superpowers/plans/2026-11-22-esm-support-and-storey-mass-audit.md]
"""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from components.equivalent_static.organized_exports import build_combined_esm_export
from components.model.support_case_contract import (select_support_case, normalize_support_case, require_runtime_support_case)

PHYSICAL=(1,2,3,4,5,6,7,8,13,14,23,24,25,26,35,36,
          41,42,51,52,53,54,63,64,69,70,71,72,73,74,75,76)


class CaseContractTests(unittest.TestCase):
    def setUp(self):
        self.original={str(i):[1,1,1,1,1,1] for i in range(1,77)}
        self.data={"supports":self.original, "added_wall_mesh_support_tags":[]}
    def test_default_32_preserves_exact_project_supported_tags(self):
        item=select_support_case(self.data,{},None)
        self.assertEqual(item["profile"],"PHYSICAL_32")
        self.assertEqual(set(map(int,item["supports"])),set(PHYSICAL))
        self.assertEqual(len(item["supports"]),32)
        self.assertEqual(len(item["excluded_mesh_point_tags"]),44)
        self.assertEqual(len(self.data["supports"]),76)
        self.assertEqual(item["engineering_acceptance"],"NOT_VERIFIED")
    def test_fails_old_76_runtime_when_gui_selected_physical_32(self):
        old_report={"gravity_base_support_tags":list(range(1,77)),
                    "gravity_support_strategy":"ETABS_SOURCE_SUPPORTS"}
        with self.assertRaisesRegex(ValueError,"refresh|runtime|source"):
            require_runtime_support_case("PHYSICAL_32",old_report)

    def test_selected_case_runtime_must_match_exact_tags_and_profile(self):
        new_report={"gravity_base_support_tags":list(PHYSICAL),
                    "support_case_evidence":{"profile":"PHYSICAL_32"}}
        evidence=require_runtime_support_case("PHYSICAL_32",new_report)
        self.assertEqual(evidence["actual_supports"],32)
        self.assertEqual(evidence["status"],"MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT")

    def test_all_runtime_entrypoints_reject_malformed_support_identity(self):
        from components.model.support_case_contract import solver_reaction_support_tags
        for case, tags in (("PHYSICAL_32", list(PHYSICAL)),
                           ("SOURCE_76", list(range(1,77))),
                           ("WALL_BASE_97", list(range(1,98)))):
            for invalid in (tags+[tags[0]], [True]+tags[1:],
                            [1.25]+tags[1:], [0]+tags[1:],
                            [str(tags[0])]+[tags[0]]+tags[1:]):
                with self.subTest(case=case,invalid=invalid[:3]):
                    report={"gravity_base_support_tags":invalid,
                            "support_case_evidence":{"profile":case}}
                    with self.assertRaises(ValueError):
                        require_runtime_support_case(case,report)
                    with self.assertRaises(ValueError):
                        solver_reaction_support_tags(report,case)

    def test_source_restraint_identity_rejects_normalized_duplicates(self):
        for tag in (1,"01",True,1.25):
            with self.subTest(tag=tag):
                data={"supports":dict(self.original)}
                data["supports"][tag]=[1]*6
                with self.assertRaises(ValueError):
                    select_support_case(data,{},"PHYSICAL_32")
        for flags in (None,"111111",[],[1,1,1,1,1,2]):
            with self.subTest(flags=flags):
                data={"supports":dict(self.original)}
                data["supports"]["1"]=flags
                with self.assertRaises(ValueError):
                    select_support_case(data,{},"PHYSICAL_32")

    def test_97_extension_preserves_original_and_exact_added_identity(self):
        extra=list(range(77,98))
        def valid(data,topology,strategy):
            return dict(self.original,**{str(n):[1]*6 for n in extra}),extra
        result=select_support_case(self.data,{},"WALL_BASE_97",wall_base_extension=valid)
        self.assertEqual(result["added_wall_mesh_support_tags"],extra)
        self.assertEqual(len(result["supports"]),97)
        def changed_source(data,topology,strategy):
            selected,added=valid(data,topology,strategy)
            selected["1"]=[0]*6
            return selected,added
        def wrong_added(data,topology,strategy):
            selected,added=valid(data,topology,strategy)
            return selected,[1]+added[1:]
        def invalid_added_restraint(data,topology,strategy):
            selected,added=valid(data,topology,strategy)
            selected["77"]=[0]*6
            return selected,added
        for extend in (changed_source,wrong_added,invalid_added_restraint):
            with self.subTest(extension=extend.__name__),self.assertRaises(ValueError):
                select_support_case(self.data,{},"WALL_BASE_97",wall_base_extension=extend)

    def test_opt_in_diagnostic_76_source_supports(self):
        item=select_support_case(self.data,{},"SOURCE_76")
        self.assertEqual(item["profile"],"SOURCE_76")
        self.assertEqual(len(item["supports"]),76)
        self.assertIn("DIAGNOSTIC",item["purpose"])
    def test_97_is_explicit_and_requires_native_source_provenance(self):
        with self.assertRaisesRegex(ValueError,"97|extension|topology"):
            select_support_case(self.data,{},"WALL_BASE_97")
    def test_invalid_profile_and_missing_physical_tag_fail_closed(self):
        with self.assertRaises(ValueError):normalize_support_case("default_guess")
        self.data["supports"].pop("76")
        with self.assertRaisesRegex(ValueError,"32|physical|missing"):
            select_support_case(self.data,{},"PHYSICAL_32")


class ESMExportCaseDiscovery(unittest.TestCase):
    def test_exact_project_stage_case_discovered_for_saved_solver(self):
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            output=project/"OpenSees_Analysis_Results"/"ULS_Project_ABC"
            output.mkdir(parents=True)
            (output/"NBC105_ESM_Storey_Forces_ULS_X+_E0_V111.csv").write_text(
                "story_number,force\n1,5\n",encoding="utf8")
            source=project/"03_ESM"/"RUNS"/"ULS"/output.name
            source.mkdir(parents=True)
            doc={"response_case":"ULS_X+_E0","limit_state":"ULS",
                 "period_s":1.5,"total_seismic_weight_kN":100.,
                 "base_shear_kN":20.,"period_exponent_k":1.6,
                 "stories":[{"story_name":"1F","story_number":1,"height_m":3.8,
                             "seismic_weight_kN":100.,"lateral_force_kN":20.,
                             "master_node_tag":14511}]}
            (source/"NBC105_ESM_Calculation_ULS_X+_E0_V111.json").write_text(
                json.dumps(doc),encoding="utf8")
            out=build_combined_esm_export(output)
            self.assertEqual(out["cases"],1)
            self.assertEqual(out["calculation_status"],"CALCULATION_JSON_AVAILABLE")
            self.assertTrue(Path(out["zip"]).exists())
    def test_without_calculation_json_explicit_manifest_only_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            forces = root / "NBC105_ESM_Storey_Forces_ULS_X+_E0_V111.csv"
            forces.write_text("story_number,force\n1,5\n", encoding="utf8")
            with self.assertRaisesRegex(ValueError,"no calculation JSON"):
                build_combined_esm_export(root)
            snapshots = root / "03_ESM" / "REVIEW_SNAPSHOTS"
            self.assertFalse(snapshots.exists())
            with patch("components.equivalent_static.organized_exports.datetime") as clock:
                clock.now.return_value = datetime(2026, 11, 26, tzinfo=timezone.utc)
                out=build_combined_esm_export(root,allow_incomplete=True)
                second=build_combined_esm_export(root,allow_incomplete=True)
                forces.write_text("story_number,force\n1,6\n", encoding="utf8")
                changed=build_combined_esm_export(root,allow_incomplete=True)
            self.assertEqual(out["zip"], second["zip"])
            self.assertTrue(second["reused"])
            self.assertNotEqual(out["zip"], changed["zip"])
            self.assertEqual(out["cases"],0)
            self.assertEqual(out["calculation_status"],"NO_CALCULATION_JSON")
            self.assertTrue(Path(out["zip"]).is_file())
            self.assertTrue(Path(out["workbook"]).is_file())

if __name__=="__main__":
    unittest.main()
