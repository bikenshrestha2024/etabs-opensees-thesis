"""Run from the repository root using python -B path/to/test_checks.py."""
from pathlib import Path
import math, unittest
import numpy as np
from unittest.mock import patch
import check as c
from methods import wall_cases

class Checks(unittest.TestCase):
    def test_reject_unreleased(self):
        with patch.object(c,'ROOT',Path(__file__).parent/'nonexistent'):
            with self.assertRaisesRegex(ValueError,'not released'):
                c.check_case('M0')

    def test_cage_geometry(self):
        for label in ('Original','R96','Reserve'):
            for level in range(1,26):
                bar=c.cage(level,label)
                self.assertGreaterEqual(bar['nominal_face_cover_mm'],40.)
                n,d=bar['diagonal_bars']
                self.assertEqual(n%2,0)
                self.assertAlmostEqual(bar['diagonal_provided_mm2'],math.pi*d**2*n/4)
                self.assertGreaterEqual(bar['diagonal_bar_pitch_mm'],2*d)
                self.assertLessEqual(bar['hoop_screen'],1.)
                t=bar['diagonal_angle_deg'];area=bar['diagonal_provided_mm2']
                v=1.74*.550*area*math.sin(math.radians(t))
                self.assertAlmostEqual(c.rd.rc.diagonal_steel_mm2(v,0.,fy=550.,angle_deg=t),area)

    def test_method_summary(self):
        a=c.rd.Actions.__new__(c.rd.Actions)
        key='Y6_Z0-4_X6-12'
        a.walls=[dict(kind='PIER',member=key,material='M45',thickness_m=.6,z_low_m=0.,length_m=6.)]
        a.plates={key:(36.,dict(N=.803,V=.703))}
        a.names=['ULS_GRAVITY','ESM_ULS_E_X_PM_PARALLEL_XEplus','ESM_SLS_E_X_PM_PARALLEL_XEplus','MRSM_ULS_E_X_PM_PARALLEL_XEplus','MRSM_SLS_E_X_PM_PARALLEL_XEplus']
        a.signed=[True,True,True,False,False]
        a.wall_g=np.zeros((5,1,2,6))
        a.wall_e=np.zeros_like(a.wall_g)
        a.wall_g[...,0]=-1500.
        a.wall_e[1:,0,:,1]=500.
        a.wall_e[1:,0,:,4]=800.
        a.wall_e[1:,0,:,0]=120.
        a.wall_e[3,0,0,1]=-700.
        a.wall_e[3,0,0,4]=-2500.
        walls=c.rd.design_walls(a,practical=True)
        self.assertEqual(walls[0]['net_mm'],564)
        self.assertAlmostEqual(walls[0]['V_kN'],700)
        re=c.recheck(a,walls)[0]
        self.assertAlmostEqual(walls[0]['bending_use'],re['bending_use'])
        self.assertAlmostEqual(walls[0]['shear_use'],re['shear_use'])
        scores=wall_cases('M0','testing',a,walls,[],'NBC_TABLE_3_1_CRACKED')
        self.assertEqual(len(scores),35)
        for key,group in [('bending_use','RC wall axial and in-plane moment'),('shear_use','RC wall shear')]:
            peak=max((r for r in scores if r['group']==group),key=lambda r:r['peak_use'])
            self.assertEqual(peak['method'],'MRSM_ULS')
            self.assertAlmostEqual(peak['peak_use'],re[key])

if __name__=='__main__': unittest.main()
