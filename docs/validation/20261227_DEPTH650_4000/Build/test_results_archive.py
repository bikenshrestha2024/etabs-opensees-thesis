"""ZIP manifests, receipt binding and selective restore. No network or solver access."""
from pathlib import Path
import hashlib
import io
import json
import shutil
import subprocess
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
            with patch.object(shutil,"disk_usage",return_value=disk._replace(free=18*2**30)):     # enough space keeps the history here
                arc.offload(folder,info,label)
            self.assertTrue(source.exists())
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


class Following(unittest.TestCase):
    """The user can stop a queue and start a new one. Finished intervals stay finished and the new queue goes on."""
    def test_finished_runs_of_a_stopped_queue_count_with_the_one_that_works(self):
        import queue_pace
        row=lambda layout,status:dict(layout=layout,pair="Kobe",direction="XY",part=1,status=status,model_sha256="m",log="")
        with tempfile.TemporaryDirectory() as tmp:
            queue=Path(tmp)
            for name,status,jobs in (("20261227_100000","STOPPED",[row("M0","DONE"),row("M1","FAILED"),row("M2","WAITING")]),
                                     ("20261227_110000","RUNNING",[row("M1","RUNNING"),row("M2","WAITING")]),
                                     ("20261227_120000","RUNNING",[dict(row("M0","RUNNING"),part=0)])):
                (queue/name).mkdir()
                (queue/name/"Status.json").write_text(json.dumps(dict(status=status,updated=1.,workers=4,jobs=jobs)))
            manifest={(m,"Kobe","XY",1):dict(model_sha256="m") for m in ("M0","M1","M2")}
            folder,state,jobs=queue_pace.merged(queue,manifest)
            self.assertEqual((folder.name,state["status"]),("20261227_110000","RUNNING"))   # a full-record queue is not a quick check
            self.assertEqual({j["layout"]:j["status"] for j in jobs},dict(M0="DONE",M1="RUNNING",M2="WAITING"))
            manifest["M0","Kobe","XY",1]["model_sha256"]="new"                              # another building does not count
            with self.assertRaises(ValueError):
                queue_pace.merged(queue,manifest)

    def test_a_web_link_is_no_private_path(self):
        self.assertIsNone(arc.PRIVATE.search(arc.LINK))
        for text in ("C:"+"/Users/x","d:\\Thesis\\a.edb",'"e:/x"',"/home/x/","name@example.com"):
            self.assertIsNotNone(arc.PRIVATE.search(text),text)

    def test_full_records_of_any_queue_are_found_in_both_directions(self):
        row=lambda layout,pair,direction,status,part=0:dict(layout=layout,pair=pair,direction=direction,part=part,status=status,model_sha256="m",log="")
        with tempfile.TemporaryDirectory() as tmp:
            for name,jobs in (("20261230_100000",[row("M0","Northridge","XY","DONE"),row("M1","Northridge","YX","RUNNING")]),
                              ("20261231_100000",[row("M1","Northridge","YX","DONE"),row("M2","Kobe","XY","DONE",1),dict(row("M3","Northridge","XY","DONE"),model_sha256="old")])):
                (Path(tmp)/name).mkdir()
                (Path(tmp)/name/"Status.json").write_text(json.dumps(dict(status="FINISHED",updated=1.,workers=4,jobs=jobs)))
            found=[(label,kind) for _,label,kind in arc.full_records(Path(tmp),{"M0":"m","M1":"m","M2":"m","M3":"m"})]
        self.assertEqual(found,[("full_Northridge_XY_M0","full"),("full_Northridge_YX_M1","full")])

    def test_the_full_pair_is_released_once_after_all_intervals_are_on_github(self):
        import after_windows,csv
        with (arc.BASE/"QuickChecks.csv").open(encoding="utf-8-sig") as f:
            jobs=[dict(layout=r["layout"],pair=r["event"],direction=r["orientation"],part=int(r["part"]),status="DONE",model_sha256=r["model_sha256"],log="") for r in csv.DictReader(f)]
        with tempfile.TemporaryDirectory() as tmp:
            base,folder=Path(tmp)/"Build",Path(tmp)/"Nonlinear_Queue"/"20261230_100000"
            folder.mkdir(parents=True)
            (base/"Published").mkdir(parents=True)
            shutil.copyfile(arc.BASE/"QuickChecks.csv",base/"QuickChecks.csv")
            save=lambda status:(folder/"Status.json").write_text(json.dumps(dict(status=status,updated=1.,workers=4,jobs=jobs)))
            judge=lambda batch:(folder/"NorthridgeGate.json").write_text(json.dumps(dict(status="DISPATCHED")))
            with patch.object(arc,"BASE",base),patch.object(arc,"CASES",Path(tmp)),patch.object(after_windows,"evaluate",side_effect=judge) as evaluate:
                save("FINISHED")
                self.assertEqual(arc.release_full(),"WAITING")                    # not on GitHub yet
                for k in range(133):
                    (base/"Published"/f"window_{k}.json").write_text("{}")
                save("RUNNING")
                self.assertEqual(arc.release_full(),"WAITING")
                evaluate.assert_not_called()
                save("FINISHED")
                self.assertEqual([arc.release_full(),arc.release_full()],["DISPATCHED"]*2)
                evaluate.assert_called_once_with(folder.name)

    def test_a_yielded_coupling_beam_sits_at_its_strength(self):
        import queue_audit
        self.assertEqual([queue_audit.plateau(x) for x in (.4,1.,1.0000098,1.002)],[.4,1.,1.,1.002])


class Sweep(unittest.TestCase):
    def test_an_unexpected_error_in_one_run_does_not_stop_the_others(self):
        seen=[]
        def save(job,label,kind):
            seen.append(label)
            if label=="first":
                raise IndexError("report")
        with patch.object(arc,"candidates",return_value=[({},"first","window"),({},"second","window")]),patch.object(arc,"_save_one",side_effect=save):
            arc.sweep()
        self.assertEqual(seen,["first","second"])


class Sets(unittest.TestCase):
    """One earthquake with all layouts is a set. Its Excel and Word files are written when a direction is complete."""
    def test_linear_uses_come_from_the_checked_tables(self):
        rows=arc.linear_uses(arc.BASE.parent)
        self.assertEqual({r["member"] for r in rows},{"Beams","Columns","Walls","Steel plates","Coupling beams","Braces"})
        self.assertEqual({r["method"] for r in rows},{"Gravity","ESM_SLS","ESM_ULS","MRSM_SLS","MRSM_ULS"})
        top=lambda member,check:max(r["use"] for r in rows if r["member"]==member and r["check"].startswith(check))
        self.assertAlmostEqual(top("Columns","Axial force"),.817,3)
        self.assertAlmostEqual(top("Braces","Compression"),.819,3)
        self.assertLessEqual(max(r["use"] for r in rows),1.)
        self.assertFalse([r for r in rows if r["layout"]=="M0" and r["member"]=="Braces"])

    def test_an_older_page_is_written_again_and_a_present_one_is_left(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(arc,"BASE",Path(tmp)):
            (Path(tmp)/"Published").mkdir()
            self.assertFalse(arc.published("window_01_M1"))
            (Path(tmp)/"Published"/"window_01_M1.json").write_text("{}")
            self.assertFalse(arc.published("window_01_M1"))
            (Path(tmp)/"Published"/"window_01_M1.json").write_text(json.dumps(dict(edition=arc.EDITION)))
            self.assertTrue(arc.published("window_01_M1"))

    def test_the_set_files_reach_the_reports_folder_with_their_line_in_the_index(self):
        from components.validation import report_folder
        from tests.test_set_report import PLAN,LINEAR,_page
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            reports=root/"REPORTS"
            reports.mkdir()
            (reports/"INDEX.csv").write_bytes(b"\xef\xbb\xbf"+",".join(report_folder.COLUMNS).encode()+b"\r\n")
            results=root/arc.RESULTS
            for layout,use in (("M0",.8),("M1",.9)):
                _page(results/"Runs",layout,"XY",use)
            with patch.object(arc,"quick_plan",return_value=PLAN),patch.object(arc,"linear_uses",return_value=LINEAR):
                self.assertEqual(arc.write_set(root,"Kobe","YX"),[])               # this direction is not complete
                made=arc.write_set(root,"Kobe","XY")
            self.assertTrue((results/"Sets"/"Kobe"/"README.md").is_file())
            self.assertIn("Kobe",(results/"Sets"/"README.md").read_text(encoding="utf-8"))
            self.assertEqual([p.name for p in made],["Kobe_M0-M6.xlsx","Kobe_M0-M6.docx"])
            for path in made:
                self.assertEqual(report_folder.index_rows(reports)[path.relative_to(reports).as_posix()]["sha256"],arc.digest(path))
                arc.review_office(path)

    def test_a_private_text_in_an_office_file_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"a.xlsx"
            with arc.zipfile.ZipFile(path,"w") as z:
                z.writestr("xl/sharedStrings.xml","<t>C:"+"\\Users\\x</t>")
            with self.assertRaises(ValueError):
                arc.review_office(path)


class Pages(unittest.TestCase):
    """Each finished run goes to main as one commit, also when somebody else pushed in between. A local repository stands for GitHub."""
    def test_a_page_is_pushed_after_another_commit_and_only_once(self):
        git=lambda at,*words:subprocess.run(["git","-C",str(at),"-c","user.name=t","-c","user.email=other@localhost",*words],check=True,capture_output=True,text=True).stdout.strip()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root=Path(tmp).resolve()
            remote,other=root/"remote.git",root/"other"
            subprocess.run(["git","init","--bare","-b","main",str(remote)],check=True,capture_output=True)
            subprocess.run(["git","clone",str(remote),str(other)],check=True,capture_output=True)
            (other/arc.RESULTS).mkdir(parents=True)
            (other/arc.RESULTS/"README.md").write_text("results")
            (other/"big.txt").write_text("not needed here")
            git(other,"add","-A"); git(other,"commit","-m","first"); git(other,"push","origin","HEAD:main")
            calls=[]

            def files(results):
                """Write one page. The first time, another commit reaches main just before the push."""
                calls.append(1)
                page=results/"Runs"/"01_M0_Kobe_XY"
                page.mkdir(parents=True)
                (page/"README.md").write_text("page")
                if len(calls)==1:
                    (other/"new.txt").write_text("new")
                    git(other,"add","-A"); git(other,"commit","-m","in between"); git(other,"push","origin","HEAD:main")
            with patch.object(arc,"SITE",root/"site"),patch.object(arc,"REMOTE",remote.as_uri()),patch.object(arc,"_publisher_identity",return_value=("publisher","123+publisher@users.noreply.github.com")):
                self.assertTrue(arc.push_files("Add the finished run M0 Kobe XY",files))
                self.assertFalse((root/"site"/"big.txt").exists())                 # only the results folder is on disk
                self.assertFalse(arc.push_files("Again",lambda results:None))      # nothing new, no commit
            self.assertEqual(len(calls),2)
            self.assertEqual(git(remote,"log","--format=%s","main").splitlines(),["Add the finished run M0 Kobe XY","in between","first"])
            self.assertIn(arc.RESULTS+"/Runs/01_M0_Kobe_XY/README.md",git(remote,"ls-tree","-r","--name-only","main"))
            self.assertEqual(git(remote,"log","-1","--format=%ae","main"),"123+publisher@users.noreply.github.com")

    def test_the_list_of_uploaded_files_is_read_with_the_account(self):
        """Without the account GitHub allows 60 requests an hour for the whole PC. On 2 January 2027 that held back M5 Northridge YX."""
        from contextlib import nullcontext
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"run.zip"
            path.write_bytes(b"run")
            sha=arc.digest(path)
            asset=dict(name="run.zip",state="uploaded",size=3,digest="sha256:"+sha)
            pages=[]
            def get(url,params=None,timeout=None):
                pages.append((url,params["page"]))
                return SimpleNamespace(raise_for_status=lambda:None,json=lambda:[asset])
            with patch.object(arc,"github",lambda:nullcontext(SimpleNamespace(get=get))),patch.object(arc,"release",return_value=7),\
                 patch.object(arc,"readback",return_value=sha),patch.object(arc.requests,"get",side_effect=AssertionError("request without the account")):
                self.assertEqual(arc.upload(path),(asset,sha))
            self.assertEqual(pages,[(arc.API+"/releases/7/assets",1)])

    def test_a_private_text_is_never_pushed(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"a.md").write_text("see C:"+"/Users/x/run")
            with self.assertRaises(ValueError):
                arc.review([Path(tmp)/"a.md"])
            (Path(tmp)/"a.md").write_text("see "+arc.LINK)
            arc.review([Path(tmp)/"a.md"])


if __name__=="__main__":unittest.main()
