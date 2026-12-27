"""Independent threshold tests for the frame-width screen. No model actions."""
import math
from spans import width_needed, stress_use, governing
for b in (650.,750.,800.,900.,950.):
    d=956.
    for torsion in (0.,58.,270.):
        shear=.004*d*b-1600*torsion/b
        assert math.isclose(width_needed(shear,torsion,d),b)
        assert math.isclose(stress_use(shear,torsion,d,b),1.)
        assert stress_use(shear,torsion,d,b-1.)>1.
        assert stress_use(shear,torsion,d,b+1.)<1.
assert governing(10,15,0)=='capacity'
assert governing(20,15,0)=='analysis'
assert governing(20,15,25)=='imbalance'
print('PASS independent width, torsion and governing mechanism checks')
