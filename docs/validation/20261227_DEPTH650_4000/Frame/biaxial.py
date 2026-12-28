"""Supplementary simultaneous axial-tension and biaxial-bending sensitivity.

Unlike the scalar interaction screen, this calculation integrates the compressed
wedge and evaluates every discrete bar on a single strain plane. Numerical
equilibrium does not change the retained acceptance criterion. Units mm, MPa,
kN and kNm. Run from the OpenSees project root.
"""
import argparse,math
from functools import lru_cache
import numpy as np
from scipy.optimize import brentq
from design import CAGES, points, rc
from audit import HERE, read, write

HALF=650.
SIDE=2*HALF
FCK=45.
FY=550.
GAUSS,WEIGHTS=np.polynomial.legendre.leggauss(4)
D=points(CAGES[-1])
X,Y,DB=np.array(D).T
AREA=np.pi*DB**2/4
NMIN=-AREA.sum()*rc.STEEL_FACTOR*FY/1.e3
assert len(X)==56 and sum(DB==36)==12 and sum(DB==40)==44

def concrete(strain):
    return rc.CONCRETE_FACTOR*FCK*(1.-(1.-np.clip(strain/.002,0.,1.))**2)

def state(depth,phi,grid=0):
    """Compression positive. u is distance from the compressed corner.

    For an inclined plane, integrate along rays of constant u. The piecewise
    linear chord width times quadratic concrete stress times linear centroid
    coordinate is at most degree four on each interval. Break at the concrete
    stress plateau and the two projected corner coordinates.
    """
    ca,sa=math.cos(phi),math.sin(phi)
    assert 0.<=phi<=math.pi/4+1.e-10 and 0.<depth<=SIDE*(ca+sa)+1.e-9
    def strain(x,y):
        return .0035*(1.-((HALF-x)*ca+(HALF-y)*sa)/depth)
    if grid:
        # Independent midpoint area sum for convergence checks.
        xy=(np.arange(grid)+.5)*SIDE/grid-HALF
        x=xy[:,None];y=xy[None,:]
        force=concrete(strain(x,y))*(SIDE/grid)**2
    else:
        limits=np.unique(np.minimum(depth,[0.,3.*depth/7.,SIDE*ca,SIDE*sa,depth]))
        mid=(limits[:-1]+limits[1:])/2
        rad=np.diff(limits)/2
        u=mid[:,None]+rad[:,None]*GAUSS
        if sa<1.e-10:
            width=SIDE
            x=HALF-u
            y=0.
        else:
            lo=np.maximum(0.,(u-SIDE*sa)/ca)
            hi=np.minimum(SIDE,u/ca)
            width=(hi-lo)/sa
            x=HALF-(hi+lo)/2
            y=HALF-(u-(HALF-x)*ca)/sa
        force=concrete(.0035*(1.-u/depth))*width*rad[:,None]*WEIGHTS
    strain_bars=strain(X,Y)
    bars=(rc.steel_stress(strain_bars,FY)-concrete(strain_bars))*AREA
    return np.array([(force.sum()+bars.sum())/1000.,
        ((x*force).sum()+X@bars)/1.e6,((y*force).sum()+Y@bars)/1.e6])

def section(n,phi):
    assert NMIN<n<0
    upper=SIDE*(math.cos(phi)+math.sin(phi))
    depth=brentq(lambda u:state(u,phi)[0]-n,1.e-4,upper,xtol=1.e-9)
    return depth,state(depth,phi)

@lru_cache(None)
def compare(n,my,mz):
    """Reflect the square symmetric section into the first octant."""
    a,b=sorted((abs(my),abs(mz)),reverse=True)
    assert a>0 and NMIN<n<0
    angle=math.atan2(b,a)
    ca,sa=math.cos(angle),math.sin(angle)
    def error(phi):
        _,mx,my=section(n,phi)[1]
        return ca*my-sa*mx
    if b<=1.e-8:phi=0.
    elif a-b<=1.e-8:phi=math.pi/4
    else:phi=brentq(error,0.,math.pi/4,xtol=1.e-11)
    depth,q=section(n,phi)
    resistance=math.hypot(*q[1:])
    demand=math.hypot(a,b)
    ratio=demand/resistance
    assert abs(q[0]-n)<1.e-5
    assert np.linalg.norm(q[1:]*ratio-np.array([a,b]))<1.e-5
    uni=section(n,0.)[1][1]
    curve=rc.interaction(SIDE,SIDE,[(HALF+x,rc.bar_area(db))for x,y,db in D],FCK,FY)
    uni_ref=float(rc.moment_capacity(curve,n))
    return dict(axis_angle_deg=math.degrees(phi),moment_angle_deg=math.degrees(angle),
        neutral_axis_mm=depth,resistance_major_kNm=q[1],resistance_minor_kNm=q[2],
        radial_capacity_kNm=resistance,simultaneous_ratio=ratio,
        equilibrium_error_kN=q[0]-n,direction_error_kNm=error(phi),
        uniaxial_capacity_kNm=uni,uniaxial_reference_kNm=uni_ref,
        uniaxial_difference_fraction=uni/uni_ref-1.,
        steel_tension_strain_abs=max(0.,.0035*(((HALF-X)*math.cos(phi)+(HALF-Y)*math.sin(phi)).max()/depth-1.)))
def controls(folder):
    out=[]
    for r in read(folder,'Columns'):
        if r['cage']!='D' or float(r['bending_use'])<=1.:continue
        n,my,mz=(float(r[k])for k in ('N_kN','My_kNm','Mz_kNm'))
        if not NMIN<n<0:continue
        v=compare(n,my,mz)
        phi=math.radians(v['axis_angle_deg'])
        depth=v['neutral_axis_mm']
        q=state(depth,phi)
        errs={}
        for grid in (256,768):
            raw=state(depth,phi,grid)
            errs[f'area_mesh_{grid}_N_error_kN']=float(abs(raw[0]-n))
            errs[f'area_mesh_{grid}_M_error_kNm']=float(np.linalg.norm(raw[1:]-q[1:]))
        assert errs['area_mesh_768_N_error_kN']<2.
        assert errs['area_mesh_768_M_error_kNm']<1.5
        out.append(dict(column=r['column'],storey=r['storey'],case=r['case'],N_kN=n,My_kNm=my,Mz_kNm=mz,
                        retained_ratio=r['bending_use'],**v,**errs,status='SENSITIVITY_ONLY'))
    if out:write(folder/'TensionCompatibility.csv',out)
    print(folder.parent.name,len(out),'tension controls. Highest strain-plane ratio',
          max((r['simultaneous_ratio']for r in out),default=None))
def all_signs(folder):
    """Revisit every over-limit D-cage tension vector, preserving its sign group.

    Skip a layout only if its independent 41-group column replay is below 1.
    """
    import families
    from run import configure,rd
    configure()
    assert folder.name=='AnnexB'
    families_rows=read(folder,'LoadFamilies')
    layouts={r['layout']for r in families_rows if float(r['column_PM'])>1.}
    columns=[r for r in read(folder,'Columns') if r['cage']=='D' and float(r['bending_use'])>1.]
    if not columns:return
    refs=read(folder,'Sources')
    assert len(families_rows)==7*len(refs)
    import itertools
    out=[]
    seen=set()
    curve=rc.interaction(SIDE,SIDE,[(HALF+x,rc.bar_area(db))for x,y,db in D],FCK,FY)
    for source in refs:
        layout=source['layout']
        if layout not in layouts:continue
        p,a,m=families.replay(layout,source,folder)
        assert a.adjacent and len(a.names)==41
        for r in columns:
            k=m[int(r['segment'])]
            for i,case in enumerate(a.names):
                gain=a.adjacent.get(k,1.) if case.startswith(('ESM_ULS_','MRSM_ULS_')) else 1.
                for factor in dict.fromkeys([1.,gain]):
                    for sign in itertools.product((-1,1),repeat=3):
                        if a.signed[i] and len(set(sign))!=1:continue
                        for end in (0,1):
                            n,my,mz=a.frame_g[i,k,end,[0,4,5]]+a.frame_e[i,k,end,[0,4,5]]*sign*factor
                            n=-n
                            if n>=0 or n<=NMIN:continue
                            ratio=(abs(my)+abs(mz))/rc.moment_capacity(curve,n)
                            if ratio<=1.:continue
                            key=(layout,case,r['column'],end,factor,n,my,mz)
                            if key in seen:continue
                            seen.add(key)
                            diag=compare(n,my,mz)
                            out.append(dict(layout=layout,column=r['column'],storey=r['storey'],case=case,
                                end=end,earthquake_factor=factor,N_kN=n,My_kNm=my,Mz_kNm=mz,
                                retained_ratio=ratio,**diag,status='SENSITIVITY_ONLY'))
        print(layout,'over-limit vectors so far',len(out),flush=True)
    for row in columns:
        v=max((r['retained_ratio']for r in out if r['column']==row['column']),default=0)
        assert math.isclose(v,float(row['bending_use']),rel_tol=1.e-8),(row['column'],v,row['bending_use'])
    write(folder/'AllTensionVectors.csv',out)
    print('Highest over all flagged tension vectors',max(r['simultaneous_ratio']for r in out),flush=True)

if __name__=='__main__':
    assert __debug__
    cli=argparse.ArgumentParser()
    cli.add_argument('--all-signs',action='store_true')
    cli.add_argument('branches',nargs='+')
    args=cli.parse_args()
    for b in args.branches:
        controls(HERE/b)
        if args.all_signs:all_signs(HERE/b)
