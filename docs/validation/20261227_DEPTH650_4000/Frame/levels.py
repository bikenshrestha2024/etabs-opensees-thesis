"""Validate physical elevations against the adopted mixed height register."""
LEVELS=tuple(round(4*i-.2*(i>=13)-.2*(i>=25),1)for i in range(26))
def floor_number(z):
    i=round(float(z)/4.)
    assert 0<=i<=25 and abs(LEVELS[i]-float(z))<1e-6, z
    return i

def H(i):
    assert 1<=int(i)<=25
    return 3800 if int(i)in (13,25)else 4000

def HM(i):return H(i)/1000.
