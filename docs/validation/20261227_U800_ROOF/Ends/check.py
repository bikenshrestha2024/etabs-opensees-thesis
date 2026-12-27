"""Small deterministic mechanics and identity tests. [REF Ends/README.md]"""
from seat import *
from math import isclose

def run():
    """Independent checks of equilibrium and transfer signs in kN, m. [REF Ends/README.md]"""
    # One brace and no applied eccentric transverse loading
    H=G*T
    V=-S*T
    near=V/2-.890*H/4.4
    u=port(T,0,True,0,1,0)
    b=port(0,T,False,0,1,0)
    assert np.allclose(u, [0,0,T*S+near,0,-2.91*H-.8*near,0], atol=1e-7)
    assert np.allclose(b[:3],[0,0,-u[2]],atol=1.e-7)
    # A balanced axial pair gives a horizontal force and no vertical resultant.
    v=port(T,T,True,0,1,0)
    assert np.allclose(v,[H,0,0,0,.8*T*S,0],atol=1.e-7)
    # Projection to global -Y
    assert np.allclose(rotate(v,(0,-1)), [0,-H,0,.8*T*S,0,0])
    # Pure Hx through the mean height and pure My calibrate the pressure denominator.
    matrix,dual=pad(400)
    h=(2750-400)/2
    a=1300*h
    assert isclose(max(dual@np.array([a*.002,0,0,0,2.8*a*.001,0])),1)
    assert isclose(max(dual@np.array([0,0,0,0,a*.002*.7875,0])),1)
    assert isclose(max(dual@np.array([0,0,0,0,0,.325*4*a*.001])),1)
    # Reproduce rejection of the old single-storey key
    net=3*(T+C)*(S/2-G*890/4400)
    assert abs(net-17618.439)<.01 and net*1000/(4*1250*195*.65*.85*30)>1
    # Perturbations must equilibrate the complete bay, including yaw.
    for a,b,shift,ratio,mu in product([T,-C],[T,-C],[-50,0,50],[.25,1,4],[-.05,0,.05]):
        u=port(a,b,True,shift,ratio,mu)
        v=rotate(port(b,a,False,-shift,1/ratio,-mu),(-1,0))
        f=u+v
        f[3:]+=np.cross([6.,0.,0.],v[:3])
        H=(b-a)*G
        V=-(a+b)*S
        assert np.allclose(f,[0,0,0,shift*.001*V,0,-shift*.001*H],atol=1.e-7),f
    print('Equilibrium, pads, geometry, rejection controls passed.')
if __name__=='__main__':run()
