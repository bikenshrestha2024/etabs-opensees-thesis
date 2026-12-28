"""Sensitivity of four pad pairs per direction and backup guided release.
All controlled values are conditions for testing, not manufacturer's guarantees.
Signed opposite pads must make contact without lost motion. Both opposed faces
are counted once. Variable stiffness is per independent pad, not global.
"""
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[name]="1"
from bearing import *
@lru_cache(None)
def adverse(fixed,tol,ratio,mu,fail,with_axial=False):
    # The other end is fixed when the local end slides. A jam at the local
    # slide may carry an entire box reaction. A jam at the remote slide
    # may unload the local fixed end. Consider both boxes independently.
    out=[]
    states=(T,-C,-.54*C,-.30*C,0)
    for a,b,off,r in product(states,states,(-tol,0,tol),(1/ratio,1/sqrt(ratio),1.,sqrt(ratio),ratio)):
        R=mech.supports(off,r)[0]@np.array([(b-a)*G,-(a+b)*S])
        term=[]
        for (h,mz,v,mx,my),y in zip(R,(-mech.Y,mech.Y)):
            v0=v/2+my/mech.L;w=mz/mech.L
            h0=[h-s*abs(v-v0) if fixed else s*abs(v0) for s in (-mu,mu)]
            if fail:h0+=[0. if fixed else h]
            term.append([np.array([f,w,v0,(mx/2+y*v0)/1000-SIDE*w,SIDE*f-.8*v0,.8*w-.001*y*f])for f in h0])
        central=np.array([G*a,0.,S*a,0.,0.,0.])
        out.extend(np.r_[central+l+r,a] if with_axial else central+l+r for l,r in product(*term))
    return np.array(out)
def find():
    records=read(ROOT/'Ports.csv')
    groups=defaultdict(list)
    for r in records:
        if r['role']=='Column':groups[r['layout'],r['foot']].append(r)
    branches={key:tuple(sorted((float(r['dx']),float(r['dy']),int(r['fixed'])) for r in g)) for key,g in groups.items()}
    axes=[0,1,3,4,5]
    mat=pads()[0][axes]
    out=[]
    # Opposite contact, each section pad spring loaded in compression.
    for label,tol,sratio,mu,jam in [('normal',50,4,.05,False),('machined',10,2,.05,False),
            ('limited',10,1.50,.05,False),('backup',10,1.50,.10,False),
            ('fault',10,1.50,.10,True),('aligned',5,1.25,.02,False)]:
        ids={a for row in branches.values()for a in row}
        LUT={a:mech.rotate(adverse(a[2],tol,sratio,mu,jam),a[:2])[:,axes] for a in ids}
        for err in [.05,.10,.20]:
            ratio_all=[]
            for kr in [1.,.5,2.]:
                q=np.array(list(product([1.-err,1.+err],repeat=8)))*([1,1,kr,kr]*2)
                K=q[:,:,None]*mat.T
                K=K@np.linalg.inv(mat@K)
                assert np.allclose(mat@K,np.eye(5))
                faces=np.r_[K,-K]
                hist={abc:np.max(faces@z.T,axis=-1)for abc,z in LUT.items()}
                extremes={abc:np.max(sum(hist[a]for a in abc))for abc in set(branches.values())}
                values={i:extremes[q]for i,q in branches.items()}
                for (layout,foot),peak in values.items():
                    out.append(dict(layout=layout,foot=foot,trial=label,offset_limit_mm=tol,max_box_ratio=sratio,
                      friction=mu,jam=jam,upper_over_lower=kr,pad_variation=err,corner_count=len(q),
                      peak_MPa=peak,DCR30=peak/REF,DCR35=peak/(.65*.85*35),required_fc_MPa=peak/(.65*.85)))
                ratio_all.append(round(max(values.values())/REF,4))
            print(label,err,*(float(x)for x in ratio_all),flush=True)
    save('AdverseGuides',out)
if __name__=='__main__':find()
