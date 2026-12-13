import numpy as np
import pytest
from scipy.linalg import expm
from components.nonlinear_time_history.reduced_fvd_reference import ritz_basis, solve_reduced_fvd

# Independent test law; production callers must use the existing repository law.
def rate(f,v,c,a,k):
    return k*(v-np.sign(f)*(abs(f)/c)**(1/a))


def test_linear_maxwell_against_matrix_exponential():
    t=np.linspace(0,2,101)
    result=solve_reduced_fvd([[2.]],[[8.]],[[.3]],[[1.]],np.ones((len(t),1)),t,[[1.]],[4.],[1.],[10.],rate)
    A=np.array([[0,1,0,0],[-4,-.15,-.5,.5],[0,10,-2.5,0],[0,0,0,0.]])
    exact=np.array([expm(A*s)@np.array([0,0,0,1.]) for s in t])
    np.testing.assert_allclose(result['displacement'][:,0],exact[:,0],atol=2e-8)
    np.testing.assert_allclose(result['force'][:,0],exact[:,2],atol=2e-8)
    assert np.max(abs(result['energy_residual'])) < 2e-8


def test_full_rank_ritz_preserves_coupling_and_energy():
    M=np.diag([2.,3.,4.]); K=np.array([[20.,-2.,3.],[-2.,18.,-1.],[3.,-1.,25.]])
    B=np.array([[1.,-1.,.2],[0.,1.,-.4]]); C=np.eye(3)*.2
    V=ritz_basis(M,K,np.column_stack((np.array([1.,1.,0.]),B.T)),3)
    np.testing.assert_allclose(V.T@M@V,np.eye(3),atol=1e-12)
    t=np.linspace(0,1,101); P=np.column_stack((np.sin(8*t),np.cos(6*t),.1*np.sin(t)))
    args=(M,K,C,B,P,t); params=([3.,4.],[.3,.6],[40.,80.],rate)
    full=solve_reduced_fvd(*args,np.eye(3),*params)
    red=solve_reduced_fvd(*args,V,*params)
    for key in ('displacement','force','stroke','dashpot_dissipation'):
        np.testing.assert_allclose(full[key],red[key],atol=2e-7,rtol=2e-6)
    assert np.min(np.diff(red['dashpot_dissipation'],axis=0)) >= -1e-10
    assert np.max(abs(red['energy_residual'])) < 1e-7


def test_invalid_mass_and_rank_rejected():
    with pytest.raises((ValueError,np.linalg.LinAlgError)):
        ritz_basis([[1.,0.],[0.,0.]],np.eye(2),[[1.],[0.]],2)
    with pytest.raises(ValueError,match='exhausted'):
        ritz_basis(np.eye(2),np.eye(2),[[1.],[0.]],2)


def test_truncated_basis_coupled_device_demands():
    # Synthetic stiff higher modes; all six coordinates have positive mass.
    M=np.diag([1.,1.5,2.,1.,1.,1.]); K=np.diag([12.,25.,90.,500.,900.,1400.]); C=.05*M
    B=np.array([[1.,-.3,.2,.015,0.,0.],[-.2,1.,.1,0.,.01,.01]])
    r=np.array([1.,.8,.5,.02,.01,.01]); t=np.linspace(0,2,201)
    P=np.sin(4*t)[:,None]*r[None,:]; seeds=np.column_stack((r,B.T))
    V=ritz_basis(M,K,seeds,4)
    args=(M,K,C,B,P,t); params=([3.,4.],[.3,.6],[40.,80.],rate)
    full=solve_reduced_fvd(*args,np.eye(6),*params)
    reduced=solve_reduced_fvd(*args,V,*params)
    for key in ('displacement','force','stroke','dashpot_dissipation'):
        error=np.max(np.abs(full[key]-reduced[key]))/np.max(np.abs(full[key]))
        print(key,error)
        assert error < .01
    assert np.max(np.abs(reduced['energy_residual'])) < 1e-7


@pytest.mark.parametrize("alpha", [1., .3])
def test_native_sdof_maxwell_reference(alpha):
    """Synthetic gap-free device with elastic host; no project calibration claim."""
    ops = pytest.importorskip("openseespy.opensees")
    from components.sections.devices import define_fvd_material, add_fvd_link
    from components.sections.fvd_maxwell_chalarca2022 import maxwell_force_rate
    dt = .001
    t = np.arange(1001)*dt
    p = np.sin(2*np.pi*t)
    reference = solve_reduced_fvd([[2.]], [[8.]], [[0.]], [[1.]], p[:,None],
                                  t, [[1.]], [4.], [alpha], [10.], maxwell_force_rate)
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        ops.node(1, 0., 0., 0.)
        ops.node(2, 1., 0., 0.)
        ops.fix(1, 1,1,1,1,1,1)
        ops.fix(2, 0,1,1,1,1,1)
        ops.mass(2, 2.,0.,0.,0.,0.,0.)
        define_fvd_material(ops, material_tag=1, K=10., Cd=4., alpha=alpha)
        add_fvd_link(ops, element_tag=1, i_node=1, j_node=2, material_tag=1)
        ops.uniaxialMaterial("Elastic", 2, 8.)
        ops.element("twoNodeLink", 2, 1, 2, "-mat", 2, "-dir", 1)
        ops.timeSeries("Path", 1, "-dt", dt, "-values", *p.tolist())
        ops.pattern("Plain", 1, 1)
        ops.load(2, 1.,0.,0.,0.,0.,0.)
        ops.constraints("Plain")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.test("NormDispIncr", 1e-11, 100)
        ops.algorithm("Newton")
        ops.integrator("Newmark", .5, .25)
        ops.analysis("Transient")
        u, f = [0.], [0.]
        for _ in t[1:]:
            assert ops.analyze(1, dt) == 0
            u.append(ops.nodeDisp(2, 1))
            f.append(ops.eleResponse(1, "basicForce")[0])
        for key, native in (("displacement",u),("force",f)):
            expected=reference[key][:,0]
            error=np.max(np.abs(expected-native))/np.max(np.abs(expected))
            print(alpha,key,error)
            assert error < .01
    finally:
        ops.wipe()
