"""Offline checks, including a deliberately interrupted pair of real recorder streams."""
import pair47 as p
import tempfile
import unittest
import numpy as np
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch


class FakeColumns:
    def getEleTags(self):
        return range(100001,100451)

    def eleNodes(self,tag):
        return tag,tag+1

    def nodeCoord(self,tag):
        return 0,0,4*(tag-100001)

    def getTime(self):
        return self.time

    def eleResponse(self,tag,channel):
        assert channel=="localForce"
        n=tag-100000+self.time
        return [n,0,0,0,n*2,n*3,-n,0,0,0,n*4,n*5]


def piers():
    ns=SimpleNamespace(ops=FakeColumns(),samples=0,tags=list(range(1125)),
       axis=np.zeros(375,dtype=int),rows=np.arange(1125),start=np.zeros(1125,dtype=int),
       part=np.repeat(np.arange(3),375),arm=np.zeros(1125),cut=np.tile(np.arange(375),3),
       cuts=[dict(pier="X"+str(i%225),z_m=i//225,axis=0)for i in range(375)],
       latest=np.zeros((375,12)),rc_now=np.ones(375))
    ns.latest[:,0]=6
    ns.latest[:,6]=3
    return ns


def native(obj,t,*,shared):
    obj.time_s=obj.ops.time=t
    obj.samples+=1
    shared.update({i:[i//375+1,0,0,0,0,0]for i in obj.tags})


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p.guard()
        cls.cuts,cls.pm=p.recorders("A")
        cls.job=next(iter(p.motion_jobs("A").values()))

    def test_schema(self):
        for variant in "AB":
            cuts,pm=p.recorders(variant)
            for job in p.motion_jobs(variant).values():
                self.assertEqual(cuts._identity(job,"1"*64)["job_sha256"],p.digest(job))
                self.assertEqual(cuts._schema(job),"R46"+variant+"-pier-v1")
            self.assertEqual(cuts._SIZE+pm.WIDTH*8,93616)

    def test_wrong_variant_or_motion(self):
        b=next(iter(p.motion_jobs("B").values()))
        for j in (b,dict(self.job,motion_x_sha256=self.job["motion_y_sha256"]),
                  dict(self.job,enable=True),dict(self.job,plan=dict(self.job["plan"],duration_s=float("nan")))):
            with self.assertRaises(ValueError):
                self.cuts._identity(j,"1"*64)

    def test_malformed_cut(self):
        for x in (1,float("nan"),float("inf")):
            a=np.zeros((375,24))
            a[23,7]=x
            with self.assertRaises(ValueError):
                self.cuts._check_actions(a)

    def test_wrong_clock(self):
        for a in ([.001,.0025],[0.,0.,.0025],[0.,.005],[0.,float("nan")],[0.,.001]):
            with self.assertRaises(ValueError):
                self.pm.valid_times(np.array(a),dict(dt_s=.0025,duration_s=.0025))

    def test_proxy_hold(self):
        for label in "AB":
            with self.assertRaisesRegex(ValueError,"proxy"):
                p.runtime_check(None,label,None,None,None,None)

    def test_pair_capture_truncation(self):
        # Test the real native projection and localForce packing only. No real run or input files.
        job=self.job
        mapping=[(100001+i,str(i+1),"synthetic")for i in range(450)]
        with tempfile.TemporaryDirectory(dir=p.HERE) as tmp:
            root=Path(tmp)
            obj=piers()
            with patch.object(p,"runtime_check"),patch.object(self.pm,"context",return_value=(job["plan"],mapping)):
                with self.assertRaisesRegex(ValueError,"Unfinished PMM"):
                    with p.capture(None,"A",root,job,"1"*64,None,native) as (sample,receipt):
                        sample(obj,0.,shared={})
                        sample(obj,.0025,shared={})
            self.assertEqual(receipt,{})
            self.assertFalse((root/"SignedCuts/Receipt.json").exists())
            self.assertFalse((root/"ColumnPMM/Capture.json").exists())
            cuts=np.fromfile(root/"SignedCuts/Actions.f64",dtype="<f8").reshape(2,9001)
            cols=np.fromfile(root/"ColumnPMM/EndForces.f64",dtype="<f8").reshape(2,2701)
            np.testing.assert_array_equal(cuts[:,0],cols[:,0])
            np.testing.assert_array_equal(cuts[1,1:25:6],[6.,3.,1.,2.])
            np.testing.assert_allclose(cols[1,-6:],450.0025*np.array([1,2,3,-1,4,5]))


if __name__=="__main__":
    unittest.main(verbosity=2)

