# Independent plate resultants and virtual work

Use an isolated process in a new scratch directory with Python, NumPy and OpenSeesPy 3.8.0. Copy [the two target histories](M6_edges.csv) there. Save the first block as `strip.py` and run it from that directory. Save the second as `virtual.py` beside it and run it next. Each example creates a separate OpenSees domain. Never execute either script inside a worker. The small auxiliary spring provides a free equation and has no connection to the strip. The boundary is clamped at the base, rigid at the top and free in plane at interior nodes. No RC, gravity redistribution, slip or building dynamics are represented.

The script maps the lower edge actions to three prescribed motion coordinates using an elastic inverse. The one-row nonlinear test ramps the resulting displacement at the controlling P36 sample. A nonlinear force-controlled pilot was excluded because its recovered reaction did not consistently reproduce the target. See the [OpenSees assembly](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ASDShellQ4.cpp#L1655-L1694). The section virtual work uses the conjugate engineering strains and stresses. The residual is calculated by subtraction, so it is not an independent measurement of the drilling degree of freedom.

```python
"""Isolated strip under prescribed rigid-edge motions, with three independent elastic basis solutions.
Run in a new process beside M6_edges.csv. OpenSeesPy 3.8.0. No building replay.
"""
from pathlib import Path
import csv, math
import numpy as np
import openseespy.opensees as op

def basis(a,t,nz,nh,motion,plastic=False):
    # The ordering follows the actual six panels. Nodes run from east to west.
    xc=7 if a=='XY' else 17
    orig=(8.,7.6,7.5,7.2,6.8,6.4,6.) if xc==7 else (18.,17.6,17.2,16.8,16.5,16.4,16.)
    x=np.interp(np.arange(6*nh+1)/nh,np.arange(7),orig)
    op.wipe()
    op.model('basic','-ndm',3,'-ndf',6)
    if plastic:op.nDMaterial('J2Plasticity',1,2e8/1.2,2e8/2.6,345000.,345000.,0.,0.)
    else:op.nDMaterial('ElasticIsotropic',1,2.e8,.3)
    op.nDMaterial('PlateFiber',2,1)
    op.section('LayeredShell',3,3,2,t/1000.)
    for h in range(nz+1):
        for j,X in enumerate(x):
            tag=1+j+100*h
            op.node(tag,X,6.,2.5*h/nz)
            if h==0:op.fix(tag,1,1,1,1,1,1)
            else:op.fix(tag,0,1,0,1,0,1)
        if h:
            for j in range(len(x)-1):
                g=1+j+100*(h-1)
                op.element('ASDShellQ4',g,g,g+1,g+101,g+100,3,'-noeas','-drillingNL')
    op.node(8001,0.,0.,0.)
    op.node(8002,0.,0.,0.)
    op.fix(8001,*[1]*6)
    op.fix(8002,0,1,1,1,1,1)
    op.uniaxialMaterial('Elastic',4,1.)
    op.element('zeroLength',8001,8001,8002,'-mat',4,'-dir',1)
    op.timeSeries('Linear',1)
    op.pattern('Plain',1,1)
    ux,uz,ry=motion
    for j,X in enumerate(x):
        tag=1+j+100*nz
        op.sp(tag,1,ux)
        op.sp(tag,3,uz-(X-xc)*ry)
        op.sp(tag,5,ry)
    op.constraints('Transformation')
    op.numberer('Plain')
    op.system('BandGeneral')
    op.test('NormUnbalance',1.e-6,20,0)
    op.algorithm('Newton')
    steps=20 if plastic else 1
    op.integrator('LoadControl',1./steps)
    op.analysis('Static')
    assert op.analyze(steps)==0
    vals=np.zeros(7)
    S=[];E=[]
    for h in range(nz):
        for j in range(len(x)-1):
            tag=1+j+100*h
            s=np.array(op.eleResponse(tag,'stresses')).reshape(4,8)[:,:3]
            e=np.array(op.eleResponse(tag,'strains')).reshape(4,8)[:,:3]
            S.extend(s/t)
            E.extend(e)
            P=np.array(op.eleResponse(tag,'globalForce')or op.eleResponse(tag,'globalForces')).reshape(4,6)
            arms=x[j:j+2]-xc
            if h==0:
                b=x[j]-x[j+1]
                vals[:4]+=[sum(P[:2,0]),sum(P[:2,2]),arms@P[:2,2]-sum(P[:2,4]),b*s[:,1].mean()]
            if h==nz-1:vals[4:]+=[sum(P[2:,0]),sum(P[2:,2]),arms[::-1]@P[2:,2]-sum(P[2:,4])-2.5*sum(P[2:,0])]
    assert max(abs(vals[:3]+vals[4:]))<.0001 and abs(vals[1]+vals[3])<.0001,(vals,a,t)
    return vals[:3],np.array(S),np.array(E)
def vm(S):
    sx,sz,tau=np.moveaxis(S,-1,0)
    return np.sqrt(sx*sx+sz*sz-sx*sz+3*tau*tau)
def solve(a,obs,nz,nh,mm):
    ans=[basis(a,mm,nz,nh,g*1e-4) for g in np.eye(3)]
    K,S,E=[np.stack(x) for x in zip(*ans)]
    coeff=np.linalg.solve(K.T,obs[:,2:].T).T
    stress=vm(np.einsum('ik,kjl->ijl',coeff,S))
    ezz=abs(coeff@E[:,:,1])
    it,jp=np.unravel_index(stress.argmax(),stress.shape)
    # Independent direct prescribed-displacement solution at peak.
    react,sig,eps=basis(a,mm,nz,nh,coeff[it]*1e-4)
    close=abs(react-obs[it,2:]).max()
    assert close<1e-5 and abs(vm(sig).max()-stress.max())<1e-5
    return [a,mm,nz,nh,len(obs),obs[it,1],stress.max(),stress.max()/345.,ezz.max(),close],coeff
if __name__=='__main__':
    rows=list(csv.DictReader(Path('M6_edges.csv').open(encoding='utf-8-sig')))
    print('OpenSees',op.version())
    with Path('Elastic_strip.csv').open('w',newline='',encoding='utf-8')as fh,Path('J2_strip.csv').open('w',newline='',encoding='utf-8')as direct:
        out=csv.writer(fh,lineterminator='\n')
        out.writerow('axis plate_mm vertical_rows horizontal_pieces_per_original states peak_record_s peak_VM_MPa VM_over_Fy peak_abs_e22 max_force_error'.split())
        test=csv.writer(direct,lineterminator='\n')
        test.writerow('axis plate_mm record_s top_x_mm top_z_mm rotation_rad target_V target_N target_M V N M max_VM_MPa max_abs_e22'.split())
        for a in ('YX','XY'):
            obs=np.array([[float(z[k])for k in ('local_s','record_s','V_kN','N_kN','M_kNm')]for z in rows if z['axis']==a])
            idx=np.argmin(abs(obs[:,1]-(9.155 if a=='YX' else 8.435)))
            for nz,nh in ((1,1),(2,1),(4,1),(8,1),(8,2)):
                for mm in [36,45,50,55,60,65]:
                    line,coeff=solve(a,obs,nz,nh,mm)
                    out.writerow(line)
                    if (nz,nh)==(1,1):
                        state=coeff[idx]*1e-4
                        react,sig,eps=basis(a,mm,nz,nh,state,True)
                        test.writerow([a,mm,obs[idx,1],state[0]*1000,state[1]*1000,state[2],*obs[idx,2:],*react,vm(sig).max(),abs(eps[:,1]).max()])
                print(line[:4],line[5:8],flush=True)
    op.wipe()
```

## Separate work contributions

The unit motions below check the signs and integration weights on the six original rectangles. For the midpoint moment the virtual n22 lever arm is the distance from the integration point to the centre, and the n12 lever arm is ±2.5/(2√3) m. Both are tested against the strains OpenSees returns.

```python
from strip import basis, Path, csv, np, op

if __name__=='__main__':
    tests=list(csv.DictReader(Path('J2_strip.csv').open(encoding='utf-8-sig')))
    rows=[]
    for a in ['YX','XY']:
        r=next(u for u in tests if u['axis']==a and int(u['plate_mm'])==36)
        D=np.array([float(r['top_x_mm'])/1000,float(r['top_z_mm'])/1000,float(r['rotation_rad'])])
        x=np.array((8.,7.6,7.5,7.2,6.8,6.4,6.) if a=='XY' else (18.,17.6,17.2,16.8,16.5,16.4,16.))
        w=np.repeat(-np.diff(x),4)/4
        xp=np.repeat((x[:-1]+x[1:])*.5,4)+2*w*np.tile([1,-1,-1,1],6)/np.sqrt(3)
        arm=(7 if a=='XY' else 17)-xp
        for mode,g0 in [('V',[-1.,0,0]),('N',[0,-1.,0]),('Mmid',[1.25,0,1.])]:
            _,_,virt=basis(a,36,1,1,np.array(g0)*1e-5)
            W=virt*(2.5/1e-5)
            if mode=='Mmid':assert np.allclose(W[:,1],arm) and np.allclose(W[:,2],np.tile([-1,-1,1,1],6)*2.5/(2*np.sqrt(3)))
            for plast in [False,True]:
                F,S,E=basis(a,36,1,1,D,plast)
                target=dict(V=F[0],N=F[1],Mmid=F[2]+1.25*F[0])[mode]
                B=(W*S*w[:,None]*36).sum(0)
                direct=np.dot(arm*w,S[:,1])*36 if mode=='Mmid' else 0.
                rows.append([a,mode,'J2' if plast else 'elastic',target,*B,target-sum(B),direct])
                print(a,mode,plast,np.round(rows[-1][3:],5))
    with Path('Virtual_work.csv').open('w',newline='')as fh:
        wri=csv.writer(fh,lineterminator='\n')
        wri.writerow('axis quantity material resultant n11 n22 n12 non_section_residual direct_n22_moment'.split())
        wri.writerows(rows)
    op.wipe()
```
