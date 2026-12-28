"""Eight opposed contact pairs. Lower and upper stiffness ratios.
These are area averages under rigid patch plates, not local edge pressures.
Symmetric opposed pads are represented by one signed reaction. Each positive
stiffness operates in either direction. Supports are ideal, gap-free.
"""
from bearing import *
def screen():
    data=read(ROOT/'Ports.csv')
    groups=defaultdict(list)
    for r in data:
        if r['role']=='Column':groups[r['layout'],r['foot']].append(r)
    geom={key:tuple(sorted((float(r['dx']),float(r['dy']),r['fixed']) for r in g)) for key,g in groups.items()}
    axes=[0,1,3,4,5]
    M=pads()[0][axes]
    out=[]
    for label,jam in [('guided',False),('jam',True)]:
        LUT={a:parts([dict(dx=a[0],dy=a[1],fixed=a[2])],(50,.25,4,0 if jam else .05),jam)[0][:,axes] for a in {x for u in geom.values()for x in u}}
        for err in [0.,.025,.05,.10,.20]:
            for ratio in [1.,.10,.15,.20]:
                vec=np.array(list(product([1.-err,1.+err],repeat=8)) if err else [[1.]*8])*([1,1,ratio,ratio]*2)
                B=vec[:,:,None]*M.T
                B=B@np.linalg.inv(M@B)
                assert np.allclose(M@B,np.eye(5))
                faces=np.r_[B,-B]
                hist={a:np.max(faces@x.T,axis=-1) for a,x in LUT.items()}
                for key,q in geom.items():
                    envelope=sum(hist[a]for a in q)
                    peak=np.max(envelope)
                    out.append(dict(layout=key[0],foot=key[1],case=label,upper_to_lower=ratio,
                         independent_variation=err,corners=len(vec),peak_MPa=peak,
                         DCR30=peak/REF,DCR35=peak/(.65*.85*35),cylinder_needed_MPa=peak/(.65*.85)))
                print(label,err,ratio,max(np.max(sum(hist[a] for a in q)) for q in geom.values())/REF)
    save('Stiffness',out)
if __name__=='__main__':screen()
