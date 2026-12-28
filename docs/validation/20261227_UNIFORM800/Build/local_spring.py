"""Standalone monotonic slip check. Run in a separate OpenSeesPy process.
Represent the condensed steel–concrete relative displacement chain using
elastic truss intervals and a parallel group of capped springs at each station.
The fixed spring node is the origin of the relative coordinate, not a building
support. No changes to the 3D model or earthquake inputs. Units kN and mm.
"""
from pathlib import Path
import csv,sys,math
import openseespy.opensees as op
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent/'Plate'))
from transfer import P,Q,read

def pilot(g,r,nstep):
    width=int(g['width'])
    z=[0,*map(int,g['z'].split()),int(g['height'])]
    n=2*len(g['x'].split())
    k=float(r['K_kN_mm'])
    Gs=width*36*200/2.6
    Gc=width*564*33.54102*float(r['Ec_ratio'])/2.4
    v=P*width
    rc=float(r['RC_MPa'])*width*.564
    top=(v*Gc-rc*Gs)/(Gc+Gs)
    low=-top if r['path']=='through' else v*Gs/(Gs+Gc)
    op.wipe()
    op.model('basic','-ndm',1,'-ndf',1)
    op.uniaxialMaterial('Elastic',1,Gc*Gs/(Gc+Gs))
    op.uniaxialMaterial('ElasticPP',2,n*k,Q/k)
    for i,coord in enumerate(z,1):
        op.node(i,float(coord))
        if i>1:
            op.element('Truss',i,i-1,i,1.,1)
        if 1<i<len(z):
            op.node(i+1000,float(coord))
            op.fix(i+1000,1)
            op.element('zeroLength',1000+i,1000+i,i,'-mat',2,'-dir',1)
    op.timeSeries('Linear',1)
    op.pattern('Plain',1,1)
    op.load(1,low)
    op.load(len(z),top)
    op.constraints('Plain')
    op.numberer('RCM')
    op.system('BandGeneral')
    op.test('NormUnbalance',1e-7,50)
    op.algorithm('Newton')
    op.integrator('LoadControl',1/nstep)
    op.analysis('Static')
    assert op.analyze(nstep)==0
    op.reactions()
    slip=max(abs(op.nodeDisp(j,1)) for j in range(2,len(z)))
    res=abs(sum(op.nodeReaction(1000+j,1) for j in range(2,len(z)))+top+low)
    err=abs(slip-float(r['required_slip_mm']))
    assert err<1e-7 and res<1e-6 and math.isclose(op.getTime(),1.)
    return dict(pier=g['pier'],path=r['path'],RC_MPa=r['RC_MPa'],Ec_ratio=r['Ec_ratio'],K_kN_mm=k,
                increments=nstep,solver=op.version(),slip_mm=slip,error_mm=err,balance_kN=res,state='HOLD')

if __name__=='__main__':
    assert __debug__
    grid={g['pier']:g for g in read(base.parent/'Plate/Masks.csv')}
    checks=read(base/'Slip.csv')
    assert len(checks)==5400
    results=[]
    for width in (2000,4000,6000):
        for kind,rc in [('exchange',0),('through',0),('through',3),('through',6)]:
            subset=[r for r in checks if int(r['width_mm'])==width and r['path']==kind and float(r['RC_MPa'])==rc]
            for target in ('required_slip_mm','post_cap_mm'):
                r=max(subset,key=lambda r:float(r[target]))
                for nstep in (20,80):
                    results.append(dict(target=target,**pilot(grid[r['pier']],r,nstep)))
    op.wipe()
    with (base/'SlipOpenSees.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(results[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(results)
    print(len(results),max(r['error_mm'] for r in results),max(r['balance_kN'] for r in results))
