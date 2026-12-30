"""Offline tests for audit46.py. Run from the project root with Python -B."""
import copy,csv,gzip,math,unittest
from collections import Counter
import audit46 as a
import numpy as np

def demo():
    return [dict(tag=710000+i,source_frame=str(1000+i),kind="FVD",axis="X" if i%20<8 else "Y",
                 storey=13 if i<20 else 25,cd_factor=1,nominal_cd=5200,parameters=dict(Cd=5200,K=a.K,alpha=.4))
            for i in range(40)]

def sample(tag,t):
    return dict(element_tag=str(tag),time_s=t,source_frame=str(tag),device_kind="FVD",
                signed_force_kN="10",relative_displacement_m=t/10,relative_velocity_m_s=".1",
                force_response_type="basicForce",sign_convention="UNVERIFIED",qualification="DEMAND_ONLY")

class Inputs(unittest.TestCase):
    def setUp(self):
        self.t=np.array([0.,.0025,.00375])
        self.dev={k:dict(source_frame=str(k)) for k in (1,2)}
        self.rows=[sample(k,t) for t in self.t for k in self.dev]
    def read(self,records):
        return a.capture(records,self.t,self.dev)
    def test_counts(self):
        self.assertEqual(a.inventory(demo(),"M6").keys(),set(range(710000,710040)))
        self.assertEqual(self.read(self.rows).shape,(3,3,2))
    def test_duplicate_id_or_host(self):
        for k in ("tag","source_frame"):
            b=demo()
            b[-1][k]=b[0][k]
            self.assertRaises(AssertionError,a.inventory,b,"M6")
    def test_split_or_wrong_location(self):
        for k in ("Cd","alpha","K"):
            b=demo()
            b[-1]["parameters"][k]*=.98
            self.assertRaises(AssertionError,a.inventory,b,"M6")
        b=demo()
        b[-1]["storey"]=13
        self.assertRaises(AssertionError,a.inventory,b,"M6")
    def test_absent_missing_duplicate(self):
        self.assertRaises(AssertionError,a.inventory,[],"M2")
        self.assertRaises(AssertionError,a.inventory,demo(),"M0")
        for data in ([],self.rows[1:],self.rows[:-1],self.rows+[self.rows[-1]],self.rows[::2]):
            self.assertRaises(AssertionError,self.read,data)
    def test_mismatched_response(self):
        for k,v in (("source_frame","4"),("time_s",.004),("signed_force_kN","nan"),("relative_velocity_m_s","inf"),
                    ("relative_displacement_m","nan"),("qualification","APPROVED"),("sign_convention","VERIFIED"),
                    ("force_response_type","localForce"),("element_tag","9")):
            r=copy.deepcopy(self.rows)
            r[-1][k]=v
            self.assertRaises(AssertionError,self.read,r)
    def test_work_and_direction(self):
        # Constant force means no net change in elastic extension.
        f=np.full((3,1),a.CD)
        v=np.ones_like(f)
        u=self.t[:,None]
        w,wv,wd,spring,error,positive,negative=a.mechanics(self.t,f,u,v)
        self.assertAlmostEqual(w[-1,0],a.CD*self.t[-1])
        self.assertAlmostEqual(wv[0],wd[0])
        self.assertAlmostEqual(w[-1,0],wv[0])
        self.assertEqual(spring[0],0.)
        self.assertAlmostEqual(positive[0],0.)
        self.assertGreater(negative[0],0.)
        w,wv,wd,spring,error,positive,negative=a.mechanics(self.t,-f,u,v)
        self.assertGreater(positive[0],negative[0])
        self.assertLess(w[-1,0],0.)
    def test_limits(self):
        self.assertAlmostEqual(a.sizing(-3000/(1.15*1.30**.4),0)[0],3000)
        self.assertAlmostEqual(a.sizing(0,-.115/1.3)[1],125)
        self.assertGreater(a.sizing(3000,.11)[0],3000)
        self.assertGreater(a.sizing(3000,.11)[1],125)

class Tables(unittest.TestCase):
    def test_evidence(self):
        digests=list(a.rows(a.HERE/"Sources.csv"))
        self.assertEqual(len(digests),349)
        self.assertEqual(len(set(r["path"]for r in digests)),len(digests))
        for r in digests:
            self.assertTrue(len(r["sha256"])==64 and int(r["bytes"])>0)
            self.assertTrue(".." not in r["path"].split("/"))
        self.assertEqual(a.sha(a.HERE/"audit46.py"),next(r["sha256"]for r in digests if r["path"].endswith("/audit46.py")))
    def test_scope(self):
        plan=list(a.rows(a.HERE/"Coverage.csv"))
        self.assertEqual(len(plan),len({(r["layout"],r["earthquake"],r["direction"],r["part"])for r in plan}))
        self.assertEqual(Counter(r["p36_review"]for r in plan),{"REVIEWED":20,"ABSENT":76,"NO P36 RESULT":37})
        self.assertTrue(all(r["L5_demand"] in ("OUTSIDE REVIEW","ABSENT")for r in plan))
        self.assertFalse(any(r["p36_run"]for r in plan if r["p36_review"]=="NO P36 RESULT"))
    def test_recalculate(self):
        sub=list(a.rows(a.HERE/"Windows.csv"))
        with gzip.open(a.HERE/"Devices.csv.gz","rt",encoding="utf8") as stream:
            data=list(csv.DictReader(stream))
        self.assertEqual(len(data),520)
        self.assertEqual(len({(r["run"],r["tag"])for r in data}),520)
        self.assertEqual(sum(int(r["states"])for r in data),1282460)
        self.assertEqual(Counter(r["layout"]for r in sub),{"M2":7,"M4":7,"M6":6})
        for r in data:
            raw=abs(float(r["signed_force_kN"]))
            implied_speed=(raw/5200)**2.5
            self.assertAlmostEqual(float(r["force_ratio"]),1.15*5200*(1.3*implied_speed)**.4/3000)
            self.assertAlmostEqual(float(r["terminal_ratio"]),(1.3*abs(float(r["signed_terminal_mm"]))+10)/125)
            self.assertEqual(r["sign"],"UNVERIFIED")
            self.assertEqual(r["piston_stroke"],"NO DATA")
            e=float(r["dashpot_est_kJ"])+float(r["spring_change_kJ"])
            self.assertAlmostEqual(float(r["residual_kJ"]),float(r["Fdu_kJ"])-e)
            self.assertAlmostEqual(float(r["velocity_work_residual_kJ"]),float(r["Fvdt_kJ"])-e)
        for r in sub:
            group=[x for x in data if x["run"]==r["run"]]
            self.assertEqual(len(group),40 if r["layout"]=="M6" else 20)
            self.assertTrue(all(x["states"]==r["states"]for x in group))
            for key in ("force_ratio","terminal_ratio"):
                self.assertEqual(float(r[key]),max(float(x[key])for x in group))
            self.assertAlmostEqual(float(r["signed_terminal_work_kJ"]),math.fsum(float(x["Fdu_kJ"])for x in group))
    def test_summary(self):
        summary=list(a.rows(a.HERE/"Summary.csv"))[-1]
        self.assertEqual(summary["force_tag"],"710005")
        self.assertEqual(summary["terminal_tag"],"710013")
        self.assertNotEqual(summary["force_run"],summary["terminal_run"])
        self.assertAlmostEqual(float(summary["force_ratio"]),.894799311)
        self.assertAlmostEqual(float(summary["terminal_ratio"]),.391121081)
        self.assertEqual(summary["opposite_sign_fits_better"],"0")
        self.assertEqual(summary["sign"],"UNVERIFIED")

if __name__=="__main__":
    unittest.main()

