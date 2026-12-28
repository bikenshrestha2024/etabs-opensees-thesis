"""Choose feasible diagonal link closure corners relative to jamb ties and longitudinal bars. [REF Plate/README.md]"""
from continuous import *
def study(n,m,sign):
    win=(np.arange(n-1)-(n-2)/2)*p
    sch=48.125
    phase=(x0/c+sign*.5*win+sch/2-sign*2.875*(np.arange(n-1)-(n-2)/2))%sch
    shape=course(sign)[::2]
    clouds=[]
    for j in range(m):
        left=x0+j*span
        base=sign*.5*left+win[0]/c
        for k in range(-3,n+3):
            clouds.append(shape+[left+inset,0,base+k*pitch])
    tree=cKDTree(np.vstack(clouds))
    a=np.linspace(0,3*np.pi/4,170)
    bend=np.c_[36-30*np.sin(a),36-30*np.cos(a)]
    path=np.vstack([bend,bend[-1]+np.linspace(0,72/sqrt(2),151)[:,None]])
    x,y=np.vstack([path,path[:,::-1]]).T-71.5
    cases=[]
    for j,v0 in enumerate(win):
        numbers=np.arange(-5,35)
        U=phase[j]+numbers*sch
        center=U*c-sign*v0*s
        keep=(center>=0)&(center<=span*m+100)
        U=U[keep];numbers=numbers[keep]
        scores=[]
        for flip in (-1,1):
            for hand in (-1,1):
                v=v0+flip*x
                Y=120.5+hand*y
                X=U[:,None]*c-sign*v*s
                Z=sign*U[:,None]*s+v*c
                xyz=np.stack([X,np.broadcast_to(Y,X.shape),Z],axis=2)
                dist=tree.query(xyz,distance_upper_bound=100)[0]
                scores.append(np.minimum(dist,100).min(axis=1)-14)
        idx=np.argmax(scores,axis=0)
        for i,turn in enumerate(numbers):
            cases.append(dict(rows=n,bays=m,slope_sign=sign,cell=j,turn=turn,axis_mm=U[i],corner=int(idx[i]),
                              nearest_tie_gap_mm=scores[idx[i]][i],status='SAMPLED'))
    return cases
def run():
    rows=[]
    for n,m in [(5,3),(5,5),(4,3),(4,5)]:
        group=study(n,m,-1)+study(n,m,1)
        print(n,m,len(group),min(r['nearest_tie_gap_mm'] for r in group),sum(r['nearest_tie_gap_mm']<0 for r in group))
        rows+=group
    save('Hooks',rows)


if __name__=='__main__':run()
