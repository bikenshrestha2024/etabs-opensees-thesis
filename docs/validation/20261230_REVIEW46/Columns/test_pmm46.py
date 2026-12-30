"""Regression and independent checks for the M5 diagnostic."""
import csv
import gzip
import unittest

import numpy as np
import pmm46 as p


class PMMTests(unittest.TestCase):
    def test_generated_cages(self):
        for count in (32,48,56):
            bars=p.ring(count)
            c=p.section(1700,bars)
            self.assertEqual(c.bars,count)
            self.assertTrue(.01<=c.area/1700**2<=.04)
            for i,(x,y,a) in enumerate(bars):
                for u,v,b in bars[:i]:
                    dia=max(a,b)**.5*2/np.pi**.5
                    self.assertGreaterEqual(np.hypot(x-u,y-v),dia+max(40,1.5*dia))

    def test_outside(self):
        c=p.section(1700,p.ring(32))
        n=np.array([c.curve[0][0]-1,0,c.curve[0][-1]+1])
        u,out=p.evaluate(c,n,np.full(3,200.),np.full(3,300.),4000)
        self.assertEqual(list(out),[True,False,True])
        self.assertTrue(np.all(np.isinf(u[out])))
        self.assertAlmostEqual(u[1],500/np.interp(0,*c.curve))

    def test_results(self):
        a,b=p.rows(p.here/"Summary.csv")
        flags=p.rows(p.here/"Flags.csv")
        self.assertEqual(len(flags),67)
        self.assertEqual(len(set(r["tag"] for r in flags)),7)
        self.assertEqual(int(a["samples"]),376*450*2)
        self.assertEqual(int(a["missing_states"]),3161-376)
        self.assertEqual(int(b["retained_below_1pct"]),154)
        self.assertEqual(int(b["used_outside_1_4pct"]),0)
        self.assertAlmostEqual(float(a["peak_PMM"]),1.28143259284)
        self.assertAlmostEqual(float(b["peak_PMM"]),.94067091243)
        with gzip.open(p.here/"Ends.csv.gz","rt")as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),1800)
        self.assertEqual(len({(r["variant"],r["tag"],r["end"])for r in rows}),1800)
        self.assertEqual(sum(int(r["over_one"]) for r in rows),67)
        self.assertEqual(sum(int(r["unresolved"]) for r in rows),0)
        self.assertEqual(sum(r["size_mm"]=="1700" for r in rows),2*216)
        for r in p.rows(p.here/"Sources.csv"):
            f=p.repo.parent/r["path"]
            self.assertEqual(f.stat().st_size,int(r["bytes"]))
            self.assertEqual(p.sha(f),r["sha256"])


if __name__=="__main__":
    unittest.main()

