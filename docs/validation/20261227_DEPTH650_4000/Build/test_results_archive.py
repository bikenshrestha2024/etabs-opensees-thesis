"""ZIP manifests, receipt binding and selective restore. No network or solver access."""
from pathlib import Path
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path.cwd()))
import results_archive as arc
from components.nonlinear_time_history import member_histories as histories


class Storage(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            folder=root/"M2"/"sample"
            folder.mkdir(parents=True)
            (folder/"Completed.json").write_text("{}")
            data=folder/"NONLINEAR_RC"/"XY"
            data.mkdir(parents=True)
            gate=dict(accepted_channels_finite=True,time_monotonic=True,full_record_completed=False,
                      achieved_time_s=5.5,requested_duration_s=5.5)
            (data/"Case_Summary.json").write_bytes(arc.dump(dict(pair_id="Loma Prieta",orientation="XY",
                  model_sha256="x"*64,completion_gate=gate,local="C:/Users/Private/result.csv")))
            index=data/"Member_History_Index.json"
            index.write_text('{"columns":2,"groups":[]}')
            (data/"Full_Recorder_Index.json").write_text("{}")
            (data/"Direct_OpenSeesPy_Model.py").write_text("private")
            source=data/"Member_History.f32"
            payload=bytes(16)
            source.write_bytes(payload)
            label="window_01_M2"
            path=root/(label+".zip")
            arc.package(folder,path,label,"window","XY")
            inv=arc.verify_zip(path)
            self.assertEqual(len(inv["files"]),4)
            with arc.zipfile.ZipFile(path) as z:
                self.assertNotIn(b"Private",z.read("NONLINEAR_RC/XY/Case_Summary.json"))
            url=f"https://github.com/{arc.REPO}/releases/download/{arc.TAG}/{path.name}"
            info=dict(name=path.name,bytes=path.stat().st_size,axis="XY",url=url,
                      sha256=arc.digest(path),member_sha256=arc.digest(source))
            pub=root/"Published"
            pub.mkdir()
            (pub/(label+".json")).write_bytes(arc.dump(dict(archive=info,layout="M2",screen={},member_sha256=info["member_sha256"])))
            disk=shutil.disk_usage(root)
            with patch.object(arc,"BASE",root),patch.object(arc,"CASES",root),patch.object(
                    shutil,"disk_usage",return_value=disk._replace(free=3*2**30)):
                source.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    arc.offload(folder,info,label)
                self.assertTrue(source.exists())
                source.write_bytes(payload)
                with patch.object(arc,"readback",return_value="mismatch"):
                    with self.assertRaises(ValueError):
                        arc.offload(folder,info,label)
                self.assertTrue(source.exists())
                with patch.object(arc,"readback",return_value=info["sha256"]):
                    arc.offload(folder,info,label)
                self.assertFalse(source.exists())
                with patch("urllib.request.urlopen",return_value=io.BytesIO(b"wrong")):
                    with self.assertRaises(ValueError):
                        histories.SavedHistories(data)
                self.assertFalse(source.exists())
                with patch("urllib.request.urlopen",return_value=io.BytesIO(path.read_bytes())):
                    saved=histories.SavedHistories(data)
                    self.assertEqual(len(saved.time),2)
                    del saved
                self.assertEqual(source.read_bytes(),payload)


if __name__=="__main__":unittest.main()
