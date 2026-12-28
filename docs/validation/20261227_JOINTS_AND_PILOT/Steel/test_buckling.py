"""Independent benchmarks for Ritz scaling, Schur and geometry accounting."""
import unittest
import csv
import numpy as np
import buckling as b


class Bounds(unittest.TestCase):
    def test_square(self):
        # Standard thin simply supported square shear coefficient about 9.34.
        k=b.free(3000,3000,16)*3000**2/(np.pi**2*b.D)
        self.assertTrue(9.30 < k < 9.40,k)
        self.assertAlmostEqual(b.free(6000,3800,10),b.free(3800,6000,10),6)

    def test_direct_modal(self):
        # Independent finite matrix for the isotropic penalty on the gradient.
        w,h=2000,2300
        pts={(x,y) for x in range(400,1601,200) for y in range(300,2100,200)}
        req=b.springs(w,h,pts,128,2)['sufficient_K_N_mm']
        self.assertGreater(req,0)
        x,y=np.array(sorted(pts)).T
        m,n=np.indices((14,14)).reshape(2,-1)+1
        q=(m*np.pi/w)**2+(n*np.pi/h)**2
        S=2/np.sqrt(w*h)*np.sin(np.outer(x,m)*np.pi/w)*np.sin(np.outer(y,n)*np.pi/h)
        D=np.diag(b.D*q**2-b.N*q)
        self.assertLess(np.linalg.eigvalsh(D)[0],0)
        self.assertGreater(np.linalg.eigvalsh(D+req*S.T@S)[0],0)

    def test_register(self):
        with (b.Path(__file__).parent/'Layouts.csv').open(encoding='utf8') as f:
            r=list(csv.DictReader(f))
        self.assertEqual([int(i['braces']) for i in r],[0,20,0,56,36,112,72])
        self.assertEqual(sum(int(i['new_overlap']) for i in r),0)
        self.assertEqual(sum(int(i['old_overlap']) for i in r),256)
        self.assertEqual(sum(int(i['quarter_conflicts']) for i in r),296)


if __name__=='__main__':
    unittest.main()
