"""Only fabricated solver responses, plus an optional read-only map check on completed L5."""
import csv
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[k] = "1"
if os.name == "nt":
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)

import numpy as np
import pmm_steps as s

HERE = Path(__file__).resolve().parent
TAGS = list(range(100001, 100451))
NAMES = [str(k+1) for k in range(450)]
CLOCK = [0., .00125, .0025, .005, .0075, .01, .0125, .015, .0175, .02]


class FakeOps:
    def getEleTags(self):
        return TAGS

    def eleNodes(self, tag):
        return tag, tag+1

    def nodeCoord(self, tag):
        return 0, 0, (tag-100001)*4

    def getTime(self):
        return self.t

    def eleResponse(self, tag, channel):
        if channel != "localForce":
            raise AssertionError()
        n = tag-100000+self.t
        return [n,0,0,0,n*2,n*3,-n,0,0,0,n*4,-n*5]


def write(f, data):
    f.write_bytes(s.encode(data))


def table(f, header, rows):
    with f.open("w",newline="") as fd:
        w = csv.writer(fd)
        w.writerow(header)
        w.writerows(rows)


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.dest = root/"ColumnPMM"
        self.case = case = root/"NONLINEAR_RC/YX"
        case.mkdir(parents=True)
        common = dict(layout="M5", model_sha256="m"*64, config_sha256="c"*64)
        plan = dict(orientation="YX", event="Kocaeli", peak_window=True,
                    duration_s=.02, start_s=2.125, dt_s=.0025, tolerance=1e-7, limit_state="ULS")
        self.job = dict(**common, plan=plan, id="synthetic", frame_sha256="f"*64,
                        design_table_sha256="d"*64, plate_schedule_mm=[55]*5+[36]*20)
        write(root/"Inputs.json", dict(**common, plan=plan))
        self.inputs = s.sha(root/"Inputs.json")
        frame_map = [dict(kind="COLUMN", member=m, matched_id="a", indices=[j]) for j,m in enumerate(NAMES)]
        pts = [(x,y,math.pi*18**2) for x in (-576,-345.6,-115.2,115.2,345.6,576)
               for y in (-576,-345.6,-115.2,115.2,345.6,576) if max(abs(x),abs(y)) == 576]
        section = dict(kind="COLUMN", width_mm=1300, depth_mm=1300, fck_MPa=45, fy_MPa=550,
                       bars=len(pts), As_mm2=sum(p[2] for p in pts), fibres_y_z_mm_area_mm2=json.dumps(pts))
        write(root/"Reinforcement_Design.json",dict(**common, frame_map=frame_map,
              mechanical_frame_sha256="f"*64, table_digest_sha256="d"*64,
              plate_schedule_mm=self.job["plate_schedule_mm"], sections={"a":section}))
        write(root/"Nonlinear_RC_Config.json",dict(expected_reinforcement_sha256=s.sha(root/"Reinforcement_Design.json")))
        group = dict(category="COLUMN", channels=["N","MY_I","MZ_I","MY_J","MZ_J"],
                     first=0, members=NAMES, tags=TAGS)
        write(case/"Member_History_Index.json",dict(groups=[group], data="Member_History.f32",
              sign="Frame N is positive in tension", columns=2251))
        n = np.add.outer(CLOCK,np.arange(1,451))
        b = np.stack([-n,2*n,3*n,4*n,-5*n],axis=2)
        np.column_stack([CLOCK,b.reshape(len(CLOCK),-1)])[[0,-1]].astype("<f4").tofile(case/"Member_History.f32")
        floors = {str(t):i//18 for i,t in enumerate(TAGS)}
        write(case/"Full_Recorder_Index.json",dict(storey_of=floors, samples=len(CLOCK), frame_tag_base=100001,
              status="COMPLETE", unread_elements=[], unavailable_responses=[]))
        table(case/"Column_Axial_History.csv",["time_s"]+[f"C{i+1}_S{i//18+1}_N_kN" for i in range(450)],
              np.column_stack([CLOCK,n]))
        table(case/"Concurrent_Final_Frame_Actions.csv",
              ["time_s","element_tag","end","N_kN","My_kNm","Mz_kNm"],
              [(CLOCK[-1],tag,e,*([v,2*v,3*v] if e=="I" else [-v,4*v,-5*v]))
               for e in "IJ" for tag,v in zip(TAGS,n[-1])])
        gate = dict(accepted_states=len(CLOCK),status="TRUNCATED_DIAGNOSTIC", time_monotonic=True,
                    accepted_channels_finite=True,full_record_completed=False)
        write(case/"Case_Summary.json", dict(completion_gate=gate, orientation="YX", pair_id="Kocaeli",
              model_sha256=common["model_sha256"], diagnostics=dict(accepted_test_tolerance=1e-7,
              final_relaxed_tolerance=None)))
        self.p = SimpleNamespace(ops=FakeOps())
        self.sig = SimpleNamespace(p=self.p)
        self.r = s.Recorder(self.dest, self.job, self.inputs, self.p)

    def sample(self,i):
        self.p.samples = self.sig.states = i+1
        self.p.ops.t = self.p.time_s = self.sig.time = CLOCK[i]
        self.r.capture(CLOCK[i], self.sig)

    def full(self):
        with self.r:
            for i in range(len(CLOCK)):
                self.sample(i)
        return self.dest,self.job,self.inputs,CLOCK,self.r.receipt_sha256

    def test_round_trip(self):
        proof = s.verify(*self.full())
        self.assertEqual(proof["bytes"], 21608*len(CLOCK))
        self.assertEqual(proof["terminal_ends"], 900)
        self.assertEqual(proof["sparse_clocks"], 2)

    def test_pmm(self):
        sys.path.insert(0,str(HERE.parent/"Columns"))
        import pmm46
        rows = list(s.screen(*self.full(),pmm46))
        self.assertEqual(len(rows),900)
        self.assertEqual(sum(r["states"] for r in rows),len(CLOCK)*900)
        self.assertEqual(sum(r["unresolved"] for r in rows),0)
        self.assertEqual(rows[-1]["compression_kN"],450.02)
        self.assertAlmostEqual(rows[-1]["Mz_kNm"],-450.02*5)

    def test_omitted_baseline(self):
        with self.assertRaises(ValueError), self.r:
            self.sample(1)
        self.assertFalse((self.dest/"Capture.json").exists())

    def test_missing_terminal(self):
        with self.assertRaises(ValueError), self.r:
            self.sample(0)
        self.assertIsNone(self.r.receipt_sha256)

    def test_repeated(self):
        with self.assertRaises(ValueError), self.r:
            self.sample(0)
            self.sample(0)

    def test_nonfinite(self):
        self.p.ops.eleResponse = lambda *args:[float("nan")]*12
        with self.assertRaises(ValueError), self.r:
            self.sample(0)

    def test_truncation(self):
        args = self.full()
        with (self.dest/"EndForces.f64").open("r+b") as f:
            f.truncate(21608*(len(CLOCK)-1))
        with self.assertRaises(ValueError):
            s.verify(*args)

    def test_clock_gap(self):
        path, job, inputs, clock, receipt = self.full()
        with self.assertRaises(ValueError):
            s.verify(path,job,inputs,[0.,.001]+clock[2:],receipt)

    def test_wrong_orientation(self):
        args = self.full()
        self.job["plan"]["orientation"] = "XY"
        with self.assertRaises(ValueError):
            s.verify(*args)

    def test_existing_completed_roster(self):
        target = HERE.parents[1]/"Study42/Trials/Runs/L5R40_M5_Kocaeli_XY_ULS_1"
        if not (target/"Finished.json").is_file():
            self.skipTest("Original completed trial unavailable")
        finished = s.read(target/"Finished.json")
        run = target/finished["run"]
        self.assertEqual(s.sha(run/"Completed.json"),finished["completed_sha256"])
        self.assertEqual(s.sha(target/"Identity.json"),finished["identity_sha256"])
        job = s.read(target/"Identity.json")["job"]
        identity, mapping = s.context(run,job,s.sha(run/"Inputs.json"))
        self.assertEqual(identity["orientation"],"XY")
        self.assertEqual(len(mapping),450)
        self.assertEqual(mapping[239][:2],(100240,"240"))


if __name__=="__main__":
    unittest.main()

