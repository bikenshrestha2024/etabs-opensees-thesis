"""Fast deterministic checks on the local equations and the U700 action receipt guard."""
import unittest
from trial import OUT,G,S,geometry,read
from fresh import expected, series
from head import solve

class TransferTests(unittest.TestCase):
    def test_projection(self):
        for half,toe,head in ((600,70,150),(300,120,450)):
            g=geometry(half,toe,head)
            self.assertGreater(min(g['middle_margin_mm'],g['upper_return_mm'],
                g['low_pin_to_floor_mm'],g['upper_pin_to_opposite_mm']),0)
        self.assertLess(geometry(600,70,175)['upper_return_mm'],0)

    def test_signed_and_modal(self):
        self.assertEqual(len(expected()),49)
        x={'MRSM_ULS_E_X_POS_PARALLEL_XEminus':{'i':8,'j':5},
           'MRSM_ULS_E_X_NEG_PARALLEL_XEminus':{'i':-2,'j':-7},
           'ULS_GRAVITY':{'i':3,'j':-1}}
        vals=list(series(x,['i','j']))
        self.assertEqual({tuple(z) for _,k,z in vals if k!='static'},{(8,5),(-2,5),(-2,-7),(8,-7)})
        self.assertEqual([z for _,k,z in vals if k=='static'],[[3,-1]])

    def test_symmetric_and_eccentric(self):
        for l in (4500,6000):
            for a,r in ((0,1),(-50,.25),(50,4)):
                states=solve(a,r,l)
                self.assertEqual(len(states),50)
                for i,j in zip(states[::2],states[1::2]):
                    h=G*(i['right_kN']-i['left_kN'])
                    v=-S*(i['right_kN']+i['left_kN'])
                    for key,value in [('axial_x_kN',h),('shear_z_kN',v),
                                      ('y_crosshead_torque_kNm',1.345*h),('y_bending_kNm',.89*h)]:
                        self.assertAlmostEqual(i[key]+j[key],value,places=6)
                    if a==0:
                        for field in ('H_share','V_share'):
                            if i[field] is not None:self.assertAlmostEqual(i[field],.5)
                    self.assertGreater(i['gap_mm'],0)
                    self.assertLess(i['residual_kN'],1e-6)

    def test_audit_exports(self):
        status=read(OUT/'FreshStatus.csv')
        proof=read(OUT/'FreshSources.csv')
        legs=read(OUT/'FreshLegs.csv')
        self.assertEqual((len(status),len(proof),len(legs)),(7,343,1480))
        for i,row in enumerate(status):
            src=[s for s in proof if s['layout']==row['layout']]
            self.assertEqual(row['layout'],'M'+str(i))
            self.assertEqual({r['case'] for r in src},expected())
            self.assertTrue(all(r['model_sha256']==row['model'] for r in src))
            self.assertEqual(int(row['CHS']),[0,20,0,56,36,112,72][i])
            self.assertEqual(row['decision'],'No CHS' if i in (0,2) else 'HOLD')

if __name__=='__main__':unittest.main()
