"""ETABS source-role picker + split beam force workbook regressions."""
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from components.inputs.etabs_excel_selection import (
    classify_etabs_excel_selection, validate_full_table_selection,
    discover_beam_force_parts, build_analysis_table_catalog, resolve_analysis_table,
    select_analysis_lots,
)


class EtabsExcelRoleSelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # Production returns canonical paths; Windows TEMP can use an 8.3 alias.
        self.root = Path(self.tmp.name).resolve(strict=True)

    def workbook(self,name,sheets):
        file=self.root/name
        book=Workbook()
        book.active.title=sheets[0]
        for sheet in sheets[1:]:
            book.create_sheet(sheet)
        book.save(file)
        return file

    def test_all_sources_selected_together_and_sorted(self):
        analysis=self.workbook("Analysis Export ULS 3 storey latest_compressed.xlsx",
                               ["Joint Reactions","Story Forces"])
        assign=self.workbook("Assignment Export ULS 3 storey latest.xlsx",
                             ["Frame Assigns - Summary","Material List by Object Type"])
        parts=[self.workbook(f"Beam Forces Element {i} latest.xlsx",
                             ["Element Forces - Beams"]) for i in (3,1,2)]
        selected=classify_etabs_excel_selection([parts[0],analysis,
                                                 parts[1],assign,parts[2]])
        self.assertEqual(selected["analysis"],analysis)
        self.assertEqual(selected["assignment"],assign)
        self.assertEqual([p.name for p in selected["beam"]],
                         [f"Beam Forces Element {i} latest.xlsx" for i in (1,2,3)])

    def test_noncanonical_input_returns_canonical_workbook_owner(self):
        """Preserve exact source identity when the input includes a path alias."""
        source = self.workbook("Analysis Export.xlsx", ["Joint Reactions"])
        alias_directory = self.root / "alias"
        alias_directory.mkdir()
        alias = alias_directory / ".." / source.name
        selected = select_analysis_lots([alias])
        self.assertEqual(selected["analysis"], source)
        self.assertEqual(selected["analysis_files"], [source])
        self.assertTrue(selected["analysis"].samefile(alias))

    def test_three_beam_tables_not_accepted_as_full_table(self):
        wrong=self.workbook("Beam Forces Element 1 latest.xlsx",
                            ["Element Forces - Beams",
                             "Element Forces - Beams 2",
                             "Element Forces - Beams 3"])
        with self.assertRaisesRegex(ValueError,"BEAM-FORCE-ONLY"):
            validate_full_table_selection(wrong)

    def test_partial_analysis_lots_cannot_replace_joint_reactions(self):
        first=self.workbook("Analysis Export FIRST LOT.xlsx",
                            ["Story Forces","Story Drifts"])
        second=self.workbook("Analysis Export SECOND LOT.xlsx",
                             ["Objects and Elements - Joints","Modal Periods And Frequencies"])
        for path in (first,second):
            with self.subTest(path=path.name):
                with self.assertRaisesRegex(ValueError,"requires exactly one Joint Reactions"):
                    validate_full_table_selection(path)
        complete=self.workbook("Analysis Export complete.xlsx",
                               ["Joint Reactions","Story Forces"])
        self.assertEqual(validate_full_table_selection(complete),complete)

    def test_multiple_analysis_candidates_are_not_silently_replaced(self):
        first=self.workbook("Analysis Export ULS 3 storey latest.xlsx",
                            ["Joint Reactions"])
        second=self.workbook("Analysis Export ULS 3 storey latest_compressed.xlsx",
                             ["Joint Reactions"])
        beam=self.workbook("Beam Forces Element 1 latest.xlsx",
                           ["Element Forces - Beams"])
        with self.assertRaisesRegex(ValueError,"Multiple analyzed exports"):
            classify_etabs_excel_selection([first,second,beam])

    def test_split_selection_routes_only_unique_joint_reaction_owner(self):
        first=self.workbook("Analysis Export FIRST LOT.xlsx", ["Story Forces"])
        third=self.workbook("Analysis Export THIRD LOT.xlsx", ["Joint Reactions"])
        beam=self.workbook("Beam Forces Element 1 latest.xlsx", ["Element Forces - Beams"])
        selected=classify_etabs_excel_selection([first, third, beam], split_analysis=True)
        self.assertEqual(selected["analysis"], third)
        self.assertEqual(selected["analysis_files"], [first, third])
        duplicate=self.workbook("Analysis Export duplicate.xlsx", ["Story Forces"])
        with self.assertRaises(ValueError):
            classify_etabs_excel_selection([first, third, duplicate, beam], split_analysis=True)

    def test_folder_autodiscovery_requires_all_numbered_parts(self):
        parts=[self.workbook(f"Beam Forces Element {i} latest.xlsx",
                              ["Element Forces - Beams"]) for i in (2,1,3)]
        result=discover_beam_force_parts(self.root)
        self.assertEqual([p.name for p in result],
                         [f"Beam Forces Element {i} latest.xlsx"
                          for i in (1,2,3)])
        parts[1].unlink()
        with self.assertRaisesRegex(ValueError,"Missing numbered"):
            discover_beam_force_parts(self.root)
        parts[1]=self.workbook("Beam Forces Element 1 latest.xlsx",
                               ["Element Forces - Beams"])
        self.workbook("Beam Forces Element 2 alternate.xlsx",
                      ["Element Forces - Beams"])
        with self.assertRaisesRegex(ValueError,"Multiple beam force"):
            discover_beam_force_parts(self.root)

    def test_split_table_index_unique_owners_and_missing_table(self):
        first=self.workbook("First.xlsx",["Story Forces","Story Drifts"])
        second=self.workbook("Second.xlsx",["Modal Periods And Frequencies"])
        third=self.workbook("Third.xlsx",["Joint Reactions"])
        catalog=build_analysis_table_catalog([first,second,third])
        self.assertEqual(catalog["engineering_acceptance"],"NOT_VERIFIED")
        self.assertEqual(resolve_analysis_table(catalog,"STORY FORCES"),(first,"Story Forces"))
        self.assertEqual(resolve_analysis_table(catalog,"Joint Reactions"),(third,"Joint Reactions"))
        self.assertEqual(resolve_analysis_table(catalog,"Modal Periods And Frequencies")[0],second)
        with self.assertRaisesRegex(ValueError,"found 0"):
            resolve_analysis_table(catalog,"Joint Restraint Assignments")

    def test_split_table_index_ambiguity_and_source_changes(self):
        first=self.workbook("First.xlsx",["Story Forces"])
        second=self.workbook("Second.xlsx",["Story Forces","Joint Reactions"])
        catalog=build_analysis_table_catalog([first,second])
        self.assertEqual(catalog["ambiguous_tables"],["story forces"])
        with self.assertRaisesRegex(ValueError,"found 2"):
            resolve_analysis_table(catalog,"Story Forces")
        self.workbook("Second.xlsx",["Changed"])
        with self.assertRaisesRegex(ValueError,"bytes changed"):
            resolve_analysis_table(catalog,"Joint Reactions")
        second.write_bytes(first.read_bytes())
        with self.assertRaisesRegex(ValueError,"identical bytes"):
            build_analysis_table_catalog([first,second])

    def test_index_command_is_private_and_does_not_register(self):
        import json
        from tools.REGISTER_CURRENT_ETABS_TABLES import main
        first=self.workbook("First.xlsx",["Story Forces"])
        second=self.workbook("Second.xlsx",["Joint Reactions"])
        target=self.root/"catalog.private.json"
        args=["--analysis-files",str(first),str(second),"--table-index-output",str(target)]
        self.assertEqual(main(args),0)
        catalog=json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(resolve_analysis_table(catalog,"Joint Reactions")[0],second)
        self.assertFalse((self.root/"01_ETABS_EXPORT").exists())
        with self.assertRaises(SystemExit):
            main(args)
        with self.assertRaises(SystemExit):
            main(args+["--audit-output",str(self.root/"audit.private.json")])

    def test_lot_wise_analysis_selection_without_beam_files(self):
        first=self.workbook("Analysis Export FIRST LOT.xlsx", ["Story Forces"])
        third=self.workbook("Analysis Export THIRD LOT.xlsx", ["Joint Reactions"])
        chosen=select_analysis_lots([third, first])
        self.assertEqual(chosen["analysis"], third)
        self.assertEqual(sorted(p.name for p in chosen["analysis_files"]),
                         ["Analysis Export FIRST LOT.xlsx", "Analysis Export THIRD LOT.xlsx"])

    def test_lot_by_lot_selection_accepts_supporting_sheets_before_reactions(self):
        first = self.workbook("Analysis Export FIRST LOT.xlsx", ["Story Forces"])
        third = self.workbook("Analysis Export THIRD LOT.xlsx", ["Joint Reactions"])
        partial = select_analysis_lots([first], allow_partial=True)
        self.assertIsNone(partial["analysis"])
        complete = select_analysis_lots([*partial["analysis_files"], third], allow_partial=True)
        self.assertEqual(complete["analysis"], third)
        self.assertEqual(complete["analysis_files"], [first, third])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            select_analysis_lots(
                [first, third, self.workbook("Analysis Export whole.xlsx", ["Story Forces", "Base Reactions"])],
                allow_partial=True,
            )

    def test_lot_wise_selection_single_file_keeps_full_table_rules(self):
        whole=self.workbook("Analysis Export whole.xlsx", ["Joint Reactions", "Story Forces"])
        chosen=select_analysis_lots([whole])
        self.assertEqual((chosen["analysis"], chosen["analysis_files"]), (whole, [whole]))
        beam=self.workbook("Beam Forces Element 1 latest.xlsx", ["Element Forces - Beams"])
        with self.assertRaisesRegex(ValueError, "BEAM-FORCE-ONLY"):
            select_analysis_lots([beam])

    def test_lot_wise_selection_rejects_other_roles_and_missing_owner(self):
        first=self.workbook("Analysis Export FIRST LOT.xlsx", ["Story Forces"])
        second=self.workbook("Analysis Export SECOND LOT.xlsx", ["Modal Participating Mass Ratios"])
        beam=self.workbook("Beam Forces Element 1 latest.xlsx", ["Element Forces - Beams"])
        assign=self.workbook("Assignment Export latest.xlsx",
                             ["Frame Assigns - Summary", "Material List by Object Type"])
        with self.assertRaisesRegex(ValueError, "Joint Reactions"):
            select_analysis_lots([first, second])
        third=self.workbook("Analysis Export THIRD LOT.xlsx", ["Joint Reactions"])
        for extra in (beam, assign):
            with self.assertRaisesRegex(ValueError, "only analysis"):
                select_analysis_lots([first, third, extra])
        with self.assertRaisesRegex(ValueError, "Select"):
            select_analysis_lots([])

    def test_lot_wise_selection_rejects_two_joint_reaction_owners(self):
        a=self.workbook("Analysis Export A.xlsx", ["Joint Reactions"])
        b=self.workbook("Analysis Export B.xlsx", ["Joint Reactions", "Story Forces"])
        with self.assertRaises(ValueError):
            select_analysis_lots([a, b])

    def test_underscore_named_exports_are_classified(self):
        first=self.workbook("Analysis_Export_ULS_3_storey_latest_compressed_FIRST_LOT.xlsx", ["Story Forces"])
        third=self.workbook("Analysis_Export_ULS_3_storey_latest_compressed_THIRD_LOT.xlsx", ["Joint Reactions"])
        chosen=select_analysis_lots([third, first])
        self.assertEqual(chosen["analysis"], third)
        self.assertEqual(len(chosen["analysis_files"]), 2)
        assign=self.workbook("Assignment_Export_latest.xlsx", ["Story Forces"])
        grouped=classify_etabs_excel_selection([first, third, assign], split_analysis=True)
        self.assertEqual(len(grouped["analysis_files"]), 2)
        self.assertEqual(grouped["assignment"], assign)

    def test_full_table_picker_is_lot_wise_in_gui(self):
        code=(Path(__file__).resolve().parents[1]/"components"/"gravity"/
              "gui_and_reports.py").read_text(encoding="utf-8-sig")
        body=code.split("def _choose_etabs_full_table(self):",1)[1].split("\n    def ",1)[0]
        self.assertIn("filedialog.askopenfilenames(", body)
        self.assertIn("select_analysis_lots(", body)
        self.assertNotIn("askopenfilename(", body)
        self.assertEqual(body.count("self.status_var.set("), 2)

    def test_combined_selection_is_wired_into_gravity_gui(self):
        code=(Path(__file__).resolve().parents[1]/"components"/"gravity"/
              "gui_and_reports.py").read_text(encoding="utf-8-sig")
        self.assertIn("def _choose_all_etabs_excel_sources(self):",code)
        self.assertIn("filedialog.askopenfilenames(",code)
        self.assertIn("classify_etabs_excel_selection(selected, split_analysis=True)",code)
        self.assertIn("self.etabs_beam_forces_paths=list(grouped",code)
        self.assertIn("self._choose_etabs_full_table",code)
        self.assertIn("self._discover_etabs_beam_parts_folder",code)


if __name__=="__main__":
    unittest.main()
