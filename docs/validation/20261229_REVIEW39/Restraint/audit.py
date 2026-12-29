"""Arithmetic and geometry audit. Run from the repository root. No solver imports or calls."""
import csv, math, io, argparse, re, hashlib, os
from pathlib import Path
from collections import Counter, defaultdict
if not __debug__:
    raise RuntimeError('Assertions required')
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
elif hasattr(os, 'nice'):
    os.nice(15)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('dest', type=Path, help='Fresh directory for CSV output')
parser.add_argument('--ifc',type=Path,default=Path('../outputs/Depth650_4000/Cases/REPORTS/AssignmentIFC'))
parser.add_argument('--study',type=Path,default=Path('../outputs/Study39'))
args=parser.parse_args()
d=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_38')
u=d.parent/'U55_AUDIT'
q=Path('docs/validation/20261227_BEAM800X1050_STOREY4000/Plate')
manifest=[]
def rows(f):
    data=f.read_bytes().replace(b'\r\n',b'\n')
    manifest.append(dict(path=f.as_posix(),sha256_lf=hashlib.sha256(data).hexdigest()))
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
def write(name,data):
    with (args.dest/(name+'.csv')).open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
panels=rows(d/'PanelAudit.csv')
assert len({r['run'] for r in panels})==len(panels)==42
assert all((r['piers'],r['steel_mm'],r['steel_fy_MPa'],r['pairs'])==('225','36','345','3200') for r in panels)
stability=rows(d/'Stability.csv')
walls={r['pier']:r for r in stability}
assert len(walls)==len(stability)==225
# Part 1. Count explicit connection entities in the archived exchange, not a native Revit audit.
IFC=[]
for r in rows(d/'IFC.csv'):
    buf=(args.ifc/r['file']).read_bytes()
    sha=hashlib.sha256(buf).hexdigest()
    assert sha==r['sha256']
    lines=buf.decode('utf-8').splitlines()
    c=Counter(l.split('=')[1].split('(')[0] for l in lines if l.startswith('#'))
    plates=[l for l in lines if '=IFCPLATE(' in l]
    assert len(plates)==225 and {l.split("'")[-2][2:] for l in plates}==set(walls)
    tt=Counter(int(re.search(r'Steel (\d+) mm',l)[1]) for l in plates)
    IFC.append(dict(profile=r['profile'],layout=r['layout'],file=r['file'],sha256=sha,
            plates=len(plates),steel_mm_x_count=' | '.join(f'{t}x{tt[t]}' for t in sorted(tt)),
            uniform55=tt[55]==225,fastener_entities=c['IFCFASTENER']+c['IFCMECHANICALFASTENER'],
            interfaces=c['IFCRELCONNECTSELEMENTS']+c['IFCRELCONNECTSSTRUCTURALMEMBER'],
            bar_entities=c['IFCREINFORCINGBAR'],style_only=sum("=IFCSURFACESTYLE('STUD'" in l for l in lines),
            named_hardware=sum(bool(re.search(
                r'\b(?:studs?|anchors?|welds?|VBE|HBE|bolts?)\b',l,re.I)) for l in lines if "=IFCSURFACESTYLE" not in l)))
assert len(IFC)==28 and not any(c['uniform55'] for c in IFC)
# Part 2. All force quantities kN. Equations in mm, MPa. kN/mm times 1000 gives kN/m.
fy=345
t=55
ry=1.1
qnom=.6*fy*t/1000
qexp=qnom*ry
Q=.75*.65*450*math.pi*19**2/4000
base=[r for r in rows(d/'Thickness.csv') if r['thickness_mm']=='55']
assert len(base)==6
envelope=[]
for r in base:
    f=float(r['Fy_assumed_MPa'])
    w=float(r['L_m'])*1000
    v=abs(float(r['P36_kN']))*1.3
    cap=.9*.6*f*t*w/1000
    assert math.isclose(v/cap,float(r['old_dc']))
    clear=v*1000/(.9*.42*f*t)
    envelope.append(dict(cut=r['cut'],layout=r['layout'],event=r['event'],direction=r['direction'],
      L_mm=w,Fy_assumed_MPa=f,action_project_kN=v,H6_nominal_kN=cap/.9,H6_ideal_dc=v/cap,
      F5_45deg_full_dc=clear/w,F5_clear_needed_mm=clear,F5_clear_loss_limit_mm=w-clear,
      F5_100mm_loss_dc=clear/(w-100),F5_200mm_loss_dc=clear/(w-200),scope='Old P36 forces. G2 and frame unknown'))
edge=[]
for w,h in sorted({(int(float(x['L_mm'])),int(x['H_mm']))for x in stability}):
    V=w*qexp
    I=.0031*t*h**4/w
    edge.append(dict(web_mm=w,storey_mm=h,edge_nominal_kN_mm=qnom,
            HBE_nominal_kN=qnom*w,VBE_uniform_shear_kN=qnom*h,expected_plate_kN=V,
            expected_plate_couple_kNm=V*h/1000,ideal_chord_kN=V*h/w,
            VBE_I_proxy_mm4=I,VBE_solid600_depth_proxy_mm=(12*I/600)**(1/3),
            HBE_I_termination_proxy_mm4=.0031*t*w**4/h,min19_full_plate_only=math.ceil(V/Q),
            scope='No active RC, gravity or collector demand included. Centreline spans assumed'))
# Part 3. Read both older grid masks and both Review 38 cage families.
web=rows(u/'P36Rebar.csv')
piers={r['object']:r for r in web if r['member']=='Wall pier'}
assert set(piers)==set(walls)
headers={r['object']:r for r in web if r['member']=='Coupling beam'}
assert len(headers)==100
def key(pier,k):
    a,_,c=pier.split('_')
    return (a,int(k),c)
old={key(r['pier'],r['floor']):r for r in rows(q/'GridAudit.csv')}
assert len(old)==225 and sum(int(g['shanks']) for g in old.values())==239320
bands={}
for r in rows(d/'HeaderBands.csv'):
    for k in range(int(r['low']),int(r['high'])+1):
        a=math.radians(float(r['angle_deg']))
        D=float(r['db_mm'])
        # Use Review 38 projected straight lengths for the sensitivity.
        # A 1942 mm prior seat envelope bounds the P36 case.
        reach=1942. if r['cage']=='P36 cage' else float(r['straight_x1p5_mm'])*math.cos(a)+D*math.sin(a)/2
        bands[r['cage'],k]=(a,float(r['height_mm']),reach,float(r['width_mm']))
assert len(bands)==50
for beam,r in headers.items():
    a,h,_,w=bands['P36 cage',int(r['storey'])]
    assert math.isclose(a,math.radians(float(r['diagonal_angle_deg']))) and (h,w)==(float(r['diagonal_cage_h_mm']),float(r['diagonal_cage_b_mm']))
# Snapshot of held configurations. Never imported as solver inputs.
import json
staged=[]
for i in range(7):
    f=args.study/'U55/Inputs'/f'M{i}'/'OpenSees_Complete_Model_Config_V118.json'
    buf=f.read_bytes()
    doc=json.loads(buf)
    sc=doc['member_scope']
    core=doc['core_trial']
    assert sc['layout']==f'M{i}' and sc['study']=='U55R39' and sc['hardware_mass'] is False
    assert doc['storey_heights_mm']==[4000]*12+[3800]+[4000]*11+[3800]
    assert core['plate_schedule_mm']==[55]*25 and set(core['plate_by_object_mm'].values())=={55}
    staged.append(dict(layout=sc['layout'],study=sc['study'],sha256=hashlib.sha256(buf).hexdigest(),
                   hardware_mass=sc['hardware_mass'],uniform_mm=55,objects=len(core['plate_by_object_mm']),interface=sc['interface']))
depth=defaultdict(lambda:1500)
for r in rows(args.study/'Coupling/Geometry.csv')+rows(args.study/'Coupling/Deeper.csv'):
    if r['option'] not in ('D1500','D1700_test','D1800_test'):continue
    for k in range(int(r['low']),int(r['high'])+1):
        lab=r['option'],k
        a=math.radians(float(r['degrees']))
        height=float(r['height'])
        reach=float(r['straight_mm'])*math.cos(a)+height/2*math.sin(a)
        bands[lab]=(a,height,reach,float(r['width']))
        depth[lab]=int(r['depth'])
cages=sorted({a for a,j in bands})
assert len(bands)==125 and len(cages)==5
# Each head is 32 mm in diameter. Work allowance 25 mm based on archived 800 detail.
# One grid replays former sites, the other is a fresh 100-mm option with unchanged end exclusions.
def grid(g,w,h,variant):
    xx=list(map(int,g['x_candidates_mm'].split()))
    zz=list(map(int,g['z_candidates_mm'].split()))
    if variant=='Legacy':
        pts=[]
        for side,tag in ((-1,'minus_face'),(1,'plus_face')):
            mask=g[tag].split()
            assert len(mask)==len(zz) and all(len(s)==len(xx) for s in mask)
            pts.extend((side,x,z) for z,line in zip(zz,mask) for x,v in zip(xx,line) if v=='1')
        assert len(pts)==int(g['shanks'])
        return pts
    z0=250
    left=min(xx)
    right=max(xx)
    # Centred in each reserved strip. Avoid bridging the 400-mm omitted central strip.
    xbands=[(left,right)] if w!=4000 else [(left,1800),(2200,right)]
    X=[x for lo,hi in xbands for x in range(lo+(hi-lo)%100//2,hi+1,100)]
    return [(side,x,z) for side in (-1,1) for x in X for z in range(z0,h-z0+1,100)]
def cuts(k,H,cage,w,pier):
    edges=[] if w==6000 else [0,w] if w==4000 else [w] if pier.endswith('_X6-8') else [0]
    for e in edges:
        for j,origin in [(k-1,-depth[cage,k-1]/2),(k,H-depth[cage,k]/2)]:
            if j>0:
                a,height,reach,width=bands[cage,j]
                yield (e,1 if e==0 else -1,origin,math.sin(a),math.cos(a),height/2,reach)
def metrics(pts,boxes,H,w):
    bins=defaultdict(list)
    bad=clash=0
    best=1e6
    for face,x,z in pts:
        assert 0<z<H and 0<x<w
        gap=1e6
        for e,s,origin,sin,cos,half,reach in boxes:
            dx=abs(x-e)
            normal=abs((z-origin)*cos-face*s*(1000+dx)*sin)
            gap=min(gap,max(dx-reach,normal-half)-16)
        best=min(best,gap)
        if gap<=25:
            bad+=1
            clash+=int(gap<=0)
            continue
        bins[face,'x',z].append(x)
        bins[face,'z',x].append(z)
    inner={'x':0,'z':0}
    small=large=0
    ends=0
    for (_,axis,_),v in bins.items():
        v.sort()
        for i,j in zip(v,v[1:]):
            gap=j-i
            small+=int(gap<100)
            large+=int(gap>32*19)
            inner[axis]=max(inner[axis],gap)
        if axis=='z':
            ends=max(ends,v[0],H-v[-1])
    n=len(pts)-bad
    assert n>0 and sum(map(len,bins.values()))==n*2
    return dict(original=len(pts),box_gap_min_mm=best if boxes else '',overlap=clash,
        removed_incl_allowance=bad,retained=n,inner_x_mm=inner['x'],inner_z_mm=inner['z'],
        pairs_lt100=small,pairs_gt608=large,end_z_max_mm=ends,
        shear_steel_sum_kN=n*Q,shank_upper_dc=qexp*w/(n*Q),
        threshold_MPa_net=n*Q*1000/(545*w),
        first_limit_at_twice_mean_kN=n*Q/2)
result=[]
for pier,r in walls.items():
    k=int(r['storey'])
    g=old[key(pier,k)]
    w=int(float(r['L_mm']))
    H=int(r['H_mm'])
    height=H-(1500 if w<6000 else 0)
    assert int(g['width_mm'])==w and H==(3800 if k in (13,25) else 4000)
    assert abs(float(pier.split('_')[1].split('-')[1])*1000-1000*float(piers[pier]['z_m'])-height)<1e-4
    for variant in ('Legacy','Pitch100'):
        for cage in cages:
            clear=H-(depth[cage,k] if w<6000 else 0)
            pts=grid(g,w,clear,variant)
            boxes=list(cuts(k,H,cage,w,pier))
            a=metrics(pts,boxes,H,w)
            if variant=='Pitch100':
                assert a['pairs_lt100']==0
            result.append(dict(storey=k,pier=pier,legacy_id=g['pier'],width_mm=w,storey_mm=H,
                 projection_mm=clear,grid=variant,cage=cage,**a,decision='HOLD'))
assert len(result)==2250
summary=[]
for variant in ('Legacy','Pitch100'):
    for cage in cages:
        group=[r for r in result if r['grid']==variant and r['cage']==cage]
        assert len(group)==225
        row=max(group,key=lambda r:r['shank_upper_dc'])
        m5,=[r for r in group if r['pier']=='Y12_Z4-8_X6-12']
        totals={k:sum(r[k]for r in group)for k in ('original','overlap','removed_incl_allowance','retained','pairs_lt100','pairs_gt608')}
        assert totals['retained']+totals['removed_incl_allowance']==totals['original']
        summary.append(dict(grid=variant,cage=cage,**totals,overlap_piers=sum(r['overlap']>0 for r in group),
              pitch_flag_piers=sum(r['pairs_gt608']>0 for r in group),
              max_gap_mm=max(max(r['inner_x_mm'],r['inner_z_mm'])for r in group),
              above_upper=sum(r['shank_upper_dc']>1 for r in group),
              worst_upper=row['shank_upper_dc'],pier=row['pier'],M5_6m_n=m5['retained'],M5_6m_upper=m5['shank_upper_dc'],
              M5_6m_net_MPa=m5['threshold_MPa_net'],status='HOLD'))
# Closed form for a hypothetical uniformly distributed shear transfer along one 6 m pier.
# End conditions s'(0) = -V/Kc and s'(H) = V/Ks for interface slip s.
lag=[]
w,H=6000,4000
for grid_id in ('Legacy','Pitch100'):
    n,={r['retained']for r in result if r['grid']==grid_id and r['pier']=='Y12_Z4-8_X6-12'}
    for m in (.5,.7):
        Ks=200/2.6*t*w
        Kc=33.54102*m/2.4*(600-t)*w
        for k in (25,100,400):
            b=math.sqrt(n*k/H*(1/Ks+1/Kc))
            x=b*H
            def slip_per_unit(z):
                return (math.cosh(b*z)/Ks+math.cosh(b*(H-z))/Kc)/(b*math.sinh(x))
            # Check integrated transfer independently with composite Simpson quadrature.
            integ=sum((1 if i in (0,1000) else 4 if i%2 else 2)*slip_per_unit(H*i/1000) for i in range(1001))*n*k/3000
            assert abs(integ-1)<1e-8
            p=k*max(slip_per_unit(0),slip_per_unit(H))
            lag.append(dict(grid=grid_id,Ec_fraction=m,tangent_kN_mm=k,n=n,peak_to_mean=p*n,
                      first_limit_kN=Q/p,transfer_threshold_net_MPa=Q/p*1000/(545*w),
                      peak_shank_if_full_kN=p*w*qexp,full_upper_dc=p*w*qexp/Q,
                      balance_error=abs(integ-1),status='Assumed smeared end exchange only'))
for r in summary:
    print(r['grid'],r['cage'],r['overlap'],r['removed_incl_allowance'],r['above_upper'],r['worst_upper'])
args.dest.mkdir(exist_ok=False,parents=True)
for name,items in [('Inventory',IFC),('Stage',staged),('Exchange',lag),('Fallback',envelope),('Boundary',edge),('Masks',result),('Grid',summary),('Sources',manifest)]:
    write(name,items)
