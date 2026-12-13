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
