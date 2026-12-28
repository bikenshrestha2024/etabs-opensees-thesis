"""Gross shell resultants under paired contact strips and collar forces. [REF Ends/README.md]"""
from capacity import *

def internal(r,mu=.05,ratios=(.25,.5,1,2,4),tol=50):
    """Cut the upper or lower part, with the central diaphragm excluded. [REF Ends/README.md]"""
    dx,dy=r['dx'],r['dy']
    orig=component(r['mode'],int(r['fixed']),1.,mu,ratios,tol)
    u=rotate(orig[:,:6],(dx,dy))
    toe=np.outer(orig[:,6],[G*dx,G*dy,S,0.,0.,0.])
    # Centred opposing pressure patches, normalized by full area.
    z1=.025
    z2=1.2
    z3=1.6
    z4=2.775
    zlo=(z1+z2)/2
    zhi=(z3+z4)/2
    lower=np.column_stack([(zhi*u[:,0]-u[:,4])/(zhi-zlo),(zhi*u[:,1]+u[:,3])/(zhi-zlo)])
    upper=u[:,:2]-lower
    result={}
    for half in ['toe','head']:
        for z in (np.r_[np.linspace(z1,z2,41),.91199999,.91200001] if half=='toe' else np.r_[np.linspace(z3,z4,41),1.69999999,1.70000001]):
            if half=='toe':
                a=toe.copy() if z>.912 else 0.*toe
                f=(z-z1)/(z2-z1)
                h=f*lower
                loc=.5*(z+z1)
            else:
                a=u-toe
                f=(z4-z)/(z4-z3)
                h=f*upper
                loc=.5*(z+z4)
            a[:,0:2]-=h
            a[:,3]+=loc*h[:,1]+z*a[:,1]
            a[:,4]-=loc*h[:,0]+z*a[:,0]
            a[:,5]-=.5*f*u[:,5]
            t=70 if z<1.7 else 150
            b=1300+2*t
            area=b**2-1300**2
            modulus=(b**4-1300**4)/(6*b)
            axial=a[:,2]*1.e3/area
            m=a[:,3:5]*1.e6/modulus
            el=np.array([axial+x*m[:,0]+y*m[:,1] for x,y in product([-1,1],repeat=2)])
            tau=1.5*a[:,:2]*1000/(2*t*1300)
            torsion=a[:,5]*1e6/(2*(1300+t)**2*t)
            sh=np.array([tau[:,axis]+s*torsion for axis,s in product((0,1),(-1,1))])
            result[half,float(z)]=(el.min(axis=1),el.max(axis=1),sh.min(axis=1),sh.max(axis=1),area)
    return result

def sweep():
    """Envelope every station with the shared-device 1 m/s sensitivity. [REF Ends/README.md]"""
    rows=read(OUT/'Ports.csv')
    out=[]
    seen={}
    for (m,node),g in group(rows).items():
        if g[0]['role']!='Column':continue
        values=[]
        for row in g:
            row['dx'],row['dy']=float(row['dx']),float(row['dy'])
            key=tuple(row[q] for q in ['mode','fixed','dx','dy'])
            if key not in seen:seen[key]=internal(row)
            values.append(seen[key])
        case=[]
        for k in values[0]:
            block=np.array([np.array(q[k][:4]) for q in values]).sum(axis=0)
            w=1.5*(weight()+extras(len(g)))
            sn=np.max(abs(block[:2]))+w*1000/values[0][k][-1]
            tau=np.max(abs(block[2:]))
            ratio=hypot(sn,sqrt(3)*tau)/WEBFS
            case.append(dict(layout=m,foot=node,zone=k[0],z_m=k[1],normal_MPa=sn,shear_MPa=tau,
                            steel_ratio=ratio,weld_shear_ratio=tau/(.75*.6*550),status='HOLD'))
        out.append(max(case,key=lambda row:row['steel_ratio']))
    save('Sleeves',out)
    print('Sleeve peak',max(out,key=lambda row:row['steel_ratio']),len([r for r in out if r['steel_ratio']>1]))
if __name__=='__main__':sweep()
