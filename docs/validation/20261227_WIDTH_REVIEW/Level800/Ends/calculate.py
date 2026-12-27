"""Re-evaluate actual port and host envelopes. Units kN, m for actions and mm, MPa for stress."""
import csv,json,sys,math
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import numpy as np
import mass
OUT=Path(__file__).resolve().parent
BASE=OUT.parent
ROOF=Path('docs/validation/20261227_U800_ROOF/Ends').resolve()
if not (ROOF/'actions.py').is_file():raise RuntimeError('Run from repository root.')
sys.path.insert(0,str(ROOF))
import actions as mech
import details
from components.model import damper_hosts
from mass import read,save,STUDY,WIDTH,SIDE,HEAD

REF=0.65*0.85*30
A=1300**2
I=A**2/12
FG=1.50
T=400.
GE=7.85*9.81
MOD=200/33.54102
SPECS=(('guided',.05,(.25,.5,1,2,4),50,False),
       ('controlled',.02,(.8,1,1.25),5,False),
       ('lock',0.,(.25,.5,1,2,4),50,True))
def metadata():
    """Check a committed parent geometry, then match all direct models and their actual receiver masses."""
    ids=read(ROOF/'Layouts.csv')
    legs=read(ROOF/'Ports.csv')
    mass_rows=read(OUT/'Mass.csv')
    assert len(legs)==376 and len(ids)==7
    for leg in legs:
        for k in ['dx','dy','x_m','y_m','z_m']:leg[k]=float(leg[k])
        for k in ['foot','upper','apex','fixed']:leg[k]=int(leg[k])
    rows=[]
    for j,ident in enumerate(ids):
        m=ident['layout']
        path=STUDY/m
        assert m=='M'+str(j)
        cfg=path/'OpenSees_Complete_Model_Config_V118.json'
        data=path/'OpenSees_Complete_Model_Data_V118.json'
        c=json.loads(cfg.read_bytes())
        d=json.loads(data.read_bytes())
        s=c['connection_weights']
        assert c['core_trial']['resize']['beam_m']==[WIDTH/1000,1.]
        assert math.isclose(s['side_elevation_m'],SIDE) and math.isclose(s['head_elevation_m'],HEAD)
        beams={f['object'] for f in d['frames'] if f['category']=='BEAM'}
        assert len(beams)==750
        assert all(f['physical_width_m']==WIDTH/1000 and f['physical_depth_m']==1.
                   for f in d['frames'] if f['category']=='BEAM')
        assert all(f['physical_width_m']==1.30 and f['physical_depth_m']==1.30
                   for f in d['frames'] if f['category']=='COLUMN')
        assert s['layout']==m and s['parent']==ident['trial_identity']
        assert c['roof_trial']['roof_live_kPa']==1.5 and c['roof_trial']['reinforcement_trial_MPa']==550
        assert s['receiver']==[[r['node'],int(r['node']),float(r['added_kN'])] for r in mass_rows if r['layout']==m]
        assert math.isclose(sum(r[-1] for r in s['receiver']),s['receiver_kN'])
        assert d['config_sha256']==mech.trace(cfg)
        md=mech.trace(data)
        assert md!=s['parent']
        active=[r for r in legs if r['layout']==m]
        bars={r['object']:r for r in d['frames'] if r['category']=='BRACE'}
        assert set(bars)=={a['brace'] for a in active}
        proposed={}
        if int(ident['FVD_reserved']):
            review=json.loads(damper_hosts.review_path(path,md).read_bytes())
            assert not review['active'] and review['identity']['model_sha256']==md
            assert review['identity']['config_sha256']==d['config_sha256']
            proposed={str(r['source_frame']):r for r in review['proposed']}
            assert len(proposed)==int(ident['FVD_reserved'])
        for a in active:
            b=bars[a['brace']]
            assert np.allclose(d['nodes'][str(a['foot'])][:3],[a['x_m'],a['y_m'],a['z_m']])
            if a['mode']=='CHS':
                assert b['properties']['round_m']==[.4064,.02]
                assert b['nodes']==[a['foot'],a['apex']]
                assert a['brace'] not in proposed
            else:
                host=proposed[a['brace']]
                assert [host['node_i'],host['node_j']]==[a['foot'],a['apex']]
                assert host['parameters']['Cd']==5200 and host['parameters']['alpha']==.4
        assert sum(a['mode']=='CHS' for a in active)==int(ident['CHS'])
        rows.append(dict(layout=m,trial_identity=md,config_sha256=d['config_sha256'],parent=s['parent'],
                         width_mm=WIDTH,side_m=SIDE,head_m=HEAD,hardware_kN=s['receiver_kN']))
    return rows,legs

def cuts(path):
    """Use each actual cage at the 400 deep transfer plate, no splices and no pump port."""
    sets=defaultdict(list)
    for r in read(path/'ColumnCoordinates.csv'):
        sets[r['cage']].append(tuple(float(r[k]) for k in ['x_mm','y_mm','diameter_mm']))
    shapes=[]
    for k,coords in sets.items():
        xyz=np.array(coords)
        x,y,d=xyz.T
        bore=d+12
        Ab=math.pi*d**2/4
        Ah=math.pi*bore**2/4
        gap=min(np.linalg.norm(r[:2]-s[:2])-(r[2]+s[2])/2-12 for i,r in enumerate(xyz) for s in xyz[i+1:])
        edge=650-np.max(np.maximum(abs(x),abs(y))+bore/2)
        assert gap>0 and edge>0 and np.allclose(x@Ah,0) and np.allclose(y@Ah,0)
        assert np.isclose(x@(y*Ah),0,atol=1e-4)
        def section(shift):
            # Net plane with no bar credit, or an elastic longitudinal load bypass.
            return min(I-sum(Ah*(a*a+bore**2/16))+shift*sum(Ab*(a*a+d**2/16)) for a in [x,y])/650
        # Upper bound on removed width for an axis-aligned section through a hole array.
        width=1300-max(sum(bore[abs(a-z)<=bore/2]) for a in [x,y] for z in np.r_[a-bore/2,a+bore/2])
        assert width>0
        shapes.append(dict(cage=k,bars=len(coords),bar_mm2=sum(Ab),hole_mm2=sum(Ah),ligament_mm=gap,
            edge_mm=edge,strip_mm=width,net_mm2=A-sum(Ah),net_Z_mm3=section(0),elastic_mm2=A-sum(Ah)+MOD*sum(Ab),
            elastic_Z_mm3=section(MOD),stock_reserve_kN=sum(Ah)*T*1e-9*(GE-24.992618)))
    ci={r['cage']:r for r in shapes}
    assigned={}
    for r in read(path/'Columns.csv'):
        key=r['column']
        assert key not in assigned
        h=ci[r['cage']]
        assert int(r['bars'])==h['bars'] and math.isclose(float(r['steel_mm2']),h['bar_mm2'],rel_tol=.0001)
        assert float(r['longitudinal_fy_MPa'])==550 and float(r['size_mm'])==1300
        assigned[key]=h
    assert len(assigned)==450
    return shapes,assigned

def demand(host,col,name,factor=1.):
    """Bound axial force and absolute sum of biaxial moments at 1200 and 1600 mm."""
    q=host[name][col]
    spectrum=name.startswith('MRSM')
    if spectrum or factor!=1:
        alt=name.replace('_POS_','_NEG_') if '_POS_' in name else name.replace('_NEG_','_POS_')
        assert alt!=name
        base=host[alt][col]
        if factor!=1:
            q={end:(a+base[end])/2+factor*(a-base[end])/2 for end,a in q.items()}
            base={end:(a+base[end])/2-factor*(a-base[end])/2 for end,a in host[name][col].items()}
    result=[]
    for z in (1.2,1.6):
        if spectrum:
            v=[np.maximum(abs(q[end]),abs(base[end])) for end in ['I+','J-']]
            b=v[0]*(1-z/3.8)+v[1]*(z/3.8)
        else:b=q['I+']*(1-z/3.8)+q['J-']*z/3.8
        # Absolute force bounds both pressure and potential contact reversal.
        result.append((abs(b[0])*1000.,sum(abs(b[4:]))*1e6))
    return result
def stress(v,h,elastic=False):
    key='elastic' if elastic else 'net'
    return max(n/h[key+'_mm2']+m/h[key+'_Z_mm3'] for n,m in v)
def gravity_check(host,col,h,local):
    """Threshold on the continuous-bar bypass fraction, using the ULS gravity host only."""
    actions=demand(host,col,'ULS_GRAVITY')
    # Net steel plate through-holes and transformed steel bar credit are separate terms.
    # A linear-through-depth contact idealization must not credit tensile concrete.
    def bounds(f):
        a=h['net_mm2']+f*(h['elastic_mm2']-h['net_mm2'])
        z=h['net_Z_mm3']+f*(h['elastic_Z_mm3']-h['net_Z_mm3'])
        return (min(n/a-m/z for n,m in actions),max(n/a+m/z for n,m in actions))
    threshold=0.
    if bounds(0)[1]+local>REF:
        lo,hi=0.,1.
        for _ in range(42):
            f=.5*(lo+hi)
            if bounds(f)[1]+local>REF:lo=f
            else:hi=f
        threshold=hi if bounds(hi)[1]+local<=REF else None
    # An unattainable ceiling on bearing area if no bar had to cross this plane.
    full=max(n/A+m*650/I for n,m in actions)+local*h['net_mm2']/A
    return dict(gravity_solid_30=full/REF,gravity_min_elastic_MPa=bounds(1.)[0],gravity_bar_bound_MPa=MOD*bounds(1.)[1],
           min_bypass_fraction=threshold,gravity_half_30=(bounds(.5)[1]+local)/REF,
           gravity_three_quarter_30=(bounds(.75)[1]+local)/REF,
           minimum_cylinder_MPa=(bounds(0)[1]+local)/(.65*.85),
           direct_diversion_required_kN=max(0,bounds(0)[1]+local-REF)*h['net_mm2']/1e3)
def selfweight(n):
    """Bounding local transfer, including the stock allowance even when holes are cut."""
    side=(.3*1.5-.17*1.32)*4.4*GE
    head=(1.3*.59-1.*.39)*.85*GE
    col=((1.44**2-1.3**2)*1.675+(1.6**2-1.3**2)*1.075)*GE+1.3**2*.4*(GE-24.992618)
    return col+n*(side+.5*head+85)
def _peak(parts,faces):
    return mech.largest(parts,np.array(faces))[0]
@lru_cache(None)
def localscreen(legs):
    """Return absolute capacity actions of all ports, including devices at the 1 m/s sensitivity."""
    rows=[dict(mode=a,dx=b,dy=c,fixed=d) for a,b,c,d in legs]
    values={}
    for label,mu,rr,tol,lock in SPECS:
        parts=mech.choices(rows,1.,mu,rr,tol,lock)
        values[label+'_V_kN']=_peak(parts,[[0,0,1,0,0,0],[0,0,-1,0,0,0]])
        values[label+'_optimum']=_peak(parts,mech.pad(400)[1])/REF
        values[label+'_graded']=_peak(parts,details.elastic(230 if label=='controlled' else 360))/REF
        equipad=np.linalg.pinv(mech.pad(400)[0])
        values[label+'_even']=_peak(parts,np.vstack([equipad,-equipad]))/REF
    return values
def column(m,ports,host,forces,h):
    r=ports[0]
    col=r['column']
    parts=[a for a in ports if a['mode']=='CHS']
    cap=localscreen(tuple((a['mode'],a['dx'],a['dy'],a['fixed']) for a in ports))
    local=(cap['guided_V_kN']+FG*selfweight(len(ports)))*1e3/h['net_mm2']
    fractions=h['strip_mm']/1300
    sig=3*local*650**2/T**2/fractions
    tau=1.5*local*650/T/fractions
    vm=math.hypot(sig,math.sqrt(3)*tau)/mech.WEBFS
    out=dict(layout=m,column=col,node=r['foot'],cage=h['cage'],CHS=len(parts),FVD=len(ports)-len(parts),
             **cap,local_MPa=local,plate_strip=vm,
             **gravity_check(host,col,h,local),
             edge_weld_shear=1.5*local*650/70/min(.6*345,.75*.6*450))
    v={}
    for n in host:
        if n.startswith('MRSM') and '_NEG_' in n:continue
        v[n]=demand(host,col,n)
    for axis in ['gravity','host','adverse']:
        trial={k:a for k,a in v.items() if k=='ULS_GRAVITY'} if axis=='gravity' else dict(v)
        if axis=='adverse' and parts:
            for n in trial:
                if n.startswith(('ESM_ULS','MRSM_ULS')):trial[n]=demand(host,col,n,2.75)
        for bypass in [False,True]:
            a,name=max((stress(w,h,bypass),n) for n,w in trial.items())
            tag=axis+('_elastic' if bypass else '_net')
            out[tag+'_case']=name
            out[tag+'_30']=(a+local)/REF
            out[tag+'_35']=(a+local)/(.65*.85*35)
    # Same-case envelope treated as a bound, with no dynamic force on reserved devices.
    prescribed=[name for p in parts for name in (p['brace'],p['opposite'])]
    assert len(prescribed)==len(set(prescribed))
    uses=[]
    if parts:
        vertical=np.array([mech.port(a,b,leg['fixed'])[2] for leg in parts for a,b in [(1.,0.),(0.,1.)]])
        for n,corner,ax in mech.fresh.series(forces,prescribed):
            hst=stress(v[n],h)
            V=vertical@ax
            uses.append(((hst+(abs(V)+FG*selfweight(len(ports)))*1e3/h['net_mm2'])/REF,n,corner))
    out['paired_30'],out['paired_case'],out['paired_corner']=max(uses,default=(None,None,None))
    out['status']='HOLD'
    return out
