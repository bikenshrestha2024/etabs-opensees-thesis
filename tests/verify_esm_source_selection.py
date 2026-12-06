"""ESM assembled ledger input selection must preserve source/model identity."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from components.equivalent_static.calculation_and_gui import recommended_story_weight_input, read_story_csv

class ESMSourceSelection(unittest.TestCase):
    def test_model_matched_assembled_values_preferred(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            template=root/"NBC105_ESM_Story_Weights_Input_V108.csv"
            template.write_text("story_number,height_m\n1,3.8\n",encoding="utf8")
            source=root/"NBC105_ESM_Story_Weights_Assembled_V118.csv"
            source.write_text(
                "story_number,master_node_tag,height_m,dead_load_kN,storage_live_load_kN,other_live_load_kN\n"
                "1,1234,3.8,100,0,30\n",encoding="utf8")
            model=root/"OpenSees_Complete_Model_Data_V118.json"
            model.write_text(json.dumps({"diaphragms":[
                {"storey_number":1,"master_tag":1234,"master_xyz":[0.,0.,3.8]}],"base_z_m":0.0}),encoding="utf8")
            chosen,note=recommended_story_weight_input(root)
            self.assertEqual(chosen,source)
            self.assertIn("independently review",note)
            source.write_text(source.read_text().replace("1,1234,","1,9999,"))
            chosen,note=recommended_story_weight_input(root)
            self.assertEqual(chosen,template)
            self.assertIn("rejected",note)
    def test_same_diaphragm_ids_with_stale_heights_are_not_auto_selected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            manual = root/"NBC105_ESM_Story_Weights_Input_V108.csv"
            manual.write_text("story_number,height_m\n1,3.8\n",encoding="utf8")
            assembled = root/"NBC105_ESM_Story_Weights_Assembled_V118.csv"
            assembled.write_text(
                "story_number,master_node_tag,height_m,dead_load_kN,storage_live_load_kN,other_live_load_kN\n"
                "1,1234,4.3,100,0,30\n",encoding="utf8")
            (root/"OpenSees_Complete_Model_Data_V118.json").write_text(
                json.dumps({"base_z_m":0.0,"diaphragms":[{
                    "storey_number":1,"master_tag":1234,"master_xyz":[0.,0.,3.8]}]}),
                encoding="utf8")
            chosen,note=recommended_story_weight_input(root)
            self.assertEqual(chosen,manual)
            self.assertIn("height",note.lower())

    def test_missing_diaphragm_xyz_cannot_auto_claim_matching_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            manual=root/"NBC105_ESM_Story_Weights_Input_V108.csv"
            manual.write_text("story_number,height_m\n1,3.8\n",encoding="utf8")
            (root/"NBC105_ESM_Story_Weights_Assembled_V118.csv").write_text(
                "story_number,master_node_tag,height_m,dead_load_kN,storage_live_load_kN,other_live_load_kN\n"
                "1,1234,3.8,100,0,30\n",encoding="utf8")
            (root/"OpenSees_Complete_Model_Data_V118.json").write_text(
                json.dumps({"diaphragms":[{"storey_number":1,"master_tag":1234}]}),
                encoding="utf8")
            chosen,note=recommended_story_weight_input(root)
            self.assertEqual(chosen,manual)
            self.assertIn("rejected",note.lower())

    def test_ambiguous_storey_csv_rejected_by_direct_and_automatic_reader(self):
        header="story_number,master_node_tag,height_m,dead_load_kN,storage_live_load_kN,other_live_load_kN"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            manual=root/"NBC105_ESM_Story_Weights_Input_V108.csv"
            manual.write_text("story_number,height_m\n1,3.8\n",encoding="utf8")
            assembled=root/"NBC105_ESM_Story_Weights_Assembled_V118.csv"
            (root/"OpenSees_Complete_Model_Data_V118.json").write_text(
                json.dumps({"base_z_m":0.0,"diaphragms":[{
                    "storey_number":1,"master_tag":1234,"master_xyz":[0.,0.,3.8]}]}),
                encoding="utf8")
            for raw,message in (
                (header+",dead_load_kN\n1,1234,3.8,100,0,30,900\n","Duplicate"),
                (header+"\n1,1234,3.8,100,0,30,900\n","Malformed"),
                (header+"\n1,1234,3.8,100,0\n","Malformed"),
            ):
                with self.subTest(raw=raw):
                    assembled.write_text(raw,encoding="utf8")
                    before=assembled.read_bytes()
                    with self.assertRaisesRegex(ValueError,message):
                        read_story_csv(assembled)
                    chosen,note=recommended_story_weight_input(root)
                    self.assertEqual(chosen,manual)
                    self.assertIn(message,note)
                    self.assertEqual(assembled.read_bytes(),before)
            assembled.write_text(header+"\n1,1234,3.8,100,0,30\n",encoding="utf8")
            self.assertEqual(read_story_csv(assembled)[0]["dead_load_kN"],100.)
            self.assertEqual(recommended_story_weight_input(root)[0],assembled)

    def test_missing_structural_model_never_auto_promotes_old_weights(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"NBC105_ESM_Story_Weights_Assembled_V118.csv").write_text("old")
            chosen,_=recommended_story_weight_input(root)
            self.assertIsNone(chosen)

if __name__=="__main__":unittest.main()
