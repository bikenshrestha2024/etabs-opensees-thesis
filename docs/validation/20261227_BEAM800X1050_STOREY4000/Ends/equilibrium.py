"""Close the complete paired-receiver wrench, including any imposed
head eccentricity. Mirroring turns the friction sign at the second end.
A unilateral jam is a separate local sensitivity, not a global solution.
"""
from bearing import *
def run():
    out=[]
    for tol,beta,mu in [(0,1,0),(50,4,.05),(10,1.5,.05),(10,1.5,.10)]:
        stateset=[T,-C,-.54*C,-.3*C,0.]
        results=[]
        for a,b,o,k,s in product(stateset,stateset,sorted({-tol,0,tol}),sorted({1./beta,1./sqrt(beta),1.,sqrt(beta),beta}),sorted({-mu,mu})):
            left=port(a,b,True,o,k,s)
            right=mech.rotate(port(b,a,False,-o,1/k,-s),(-1,0))
            right[3:]+=np.cross([6.,0.,0.],right[:3])
            eccentric=np.cross([0.,o*.001,0.],[(b-a)*G,0.,-(a+b)*S])
            residual=left+right-np.r_[[0.,0.,0.],eccentric]
            results.append(np.r_[np.abs(residual[:3]).max(),np.abs(residual[3:]).max(),abs(eccentric[0]),abs(eccentric[2])])
        F,M,roll,yaw=np.max(results,axis=0)
        assert F<1.e-7 and M<1.e-7
        out.append(dict(offset_limit_mm=tol,max_box_ratio=beta,friction=mu,pairs=len(results),
                   force_residual_kN=F,moment_residual_kNm=M,applied_roll_kNm=roll,applied_yaw_kNm=yaw))
    save('PairedEquilibrium',out)
if __name__=='__main__':run()
