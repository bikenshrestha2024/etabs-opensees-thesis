"""Recheck archived zone and joint arithmetic without original force files.
[REF tools/preview50_sizing/README.md]
"""
from pathlib import Path
import math,os,csv
if not __debug__: raise RuntimeError("Assertions required")
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
dr=Path(__file__).resolve().parent
def read(k):
    import gzip
    if k in ('Summary','../Routing/Routes'):
        parent=dr.parents[3]/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37'
        name=dr.name+'_Summary.csv' if k=='Summary' else 'Routing_Routes.csv'
        stream=(parent/name).open(encoding='utf8',newline='')
    else:
        stream=gzip.open(dr/(k+'.csv.gz'),'rt',encoding='utf8',newline='')
    with stream:
        return list(csv.DictReader(stream))
rows,zones,joints=map(read,['Summary','Zones','Joints'])
projections=read('../Routing/Routes')
def match(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-9),(a,b)
assert len(zones)==len({(r['size_mm'],r['layout'],r['beam'],r['zone'])for r in zones})==756
assert len(joints)==len({(r['size_mm'],r['layout'],r['node'],r['axis'])for r in joints})==420
assert len(rows)==len({(r['size_mm'],r['layout'])for r in rows})==7
for x in rows:
    size=int(x['size_mm'])
    assert size in (1150,1175) and int(x['depth_reserve_mm'])==4700//4-size
    def group(table):
        return [r for r in table if r['layout']==x['layout'] and int(r['size_mm'])==size]
    zz=group(zones)
    per={(r['beam'],r['zone']):r for r in zz}
    jj=group(joints)
    assert len(zz)==108 and len(jj)==60
    assert len({r['beam']for r in zz})==36 and not {'287','295','321','331'}.intersection(r['beam']for r in zz)
    for r in zz:
        assert float(r['clear_bar_mm'])>=40 and r['side_bars']=='[3, 20.0]'
        V=1.05*max(float(r[k])for k in ['capacity_kN','pull_shear_kN','V_direct_kN'])
        match(V,r['V_kN'])
        tau=(V+1600*float(r['T_kNm'])/size)*1000/(size*min(float(r['effective_mm']),float(r['d_bottom_mm'])))
        match(tau,r['tau_MPa'])
        match(max(float(v) for k,v in r.items()if k.startswith('flex_')),r['moment_use'])
        match(max([tau/4]+[float(r[k])for k in ('moment_use','mechanism','links','outer','pitch_use')]),r['max_use'])
        if float(r['unbalance_kN'])>0:
            pull=1.25*345000*math.pi*.02*.3864*3.8/math.hypot(3,3.8)
            match(pull,r['unbalance_kN'])
            if r['zone']=='MIDDLE':
                mr=sum(float(per[r['beam'],z]['hog_kNm'])for z in ['START','END'])/2+float(r['sag_kNm'])
                mg=(float(r['pull_shear_kN'])-pull/2)*4.7**2/24
                match((pull*4.7/4+mg)/mr,r['mechanism'])
        else:
            match(0,r['mechanism'])
    for r in jj:
        match(float(r['column_Mr'])/float(r['beam_Mr']),r['ratio'])
    match(min(float(r['ratio'])for r in jj if r['roof']=='False'),x['changed_SCWB'])
    match(max(float(r['max_use'])for r in zz),x['max_use'])
    match(sum(float(r['max_use'])>1 for r in zz),x['over'])
    assert sum(float(r['lift_mm'])>0 for r in zz)==8
print('Verified',len(rows),'profiles,',len(zones),'zones,',len(joints),'joint axes')
# Independent section check with continuous compression block and zero axial force.
routes={(r['beam'],r['end']):r for r in projections}
def moment(q,sag):
    E=200000.;fy=.87*550.;fc=.67*45/1.5;D=1175.
    layers=[(float(q[k]),5*math.pi*400) for k in ['top_mm','bottom_mm']]
    layers.extend((float(q[f'row{i}_mm']),2*math.pi*100) for i in (1,2,3))
    if not sag: layers=[(D-x,v) for x,v in layers]
    table=[(v*fy/E+w,v*fy) for v,w in ((0.,0.),(.8,0.),(.85,.0001),(.90,.0003),(.95,.0007),(.975,.001),(1.,.002))]
    def steel(e):
        for (e0,a),(e1,b) in zip(table,table[1:]):
            if abs(e)<=e1:return math.copysign(a+(b-a)*(abs(e)-e0)/(e1-e0),e)
        return math.copysign(fy,e)
    low=0.;high=D
    for _ in range(55):
        neutral=(low+high)/2
        # The plateau occupies 3/7 of the compression depth.
        F=fc*D*neutral*(17/21)
        M=F*D/2-fc*D*neutral*neutral*(33/98)
        for y,area in layers:
            e=.0035*(1-y/neutral)
            c=fc*(1-(1-min(1,max(0,e/.002)))**2)
            df=area*(steel(e)-c)
            F+=df
            M+=df*(D/2-y)
        if F>0:high=neutral
        else:low=neutral
    assert abs(F)<.01
    return M/1e6
comparisons=[]
for x in zones:
    if x['layout']!='M5' or x['zone']=='MIDDLE': continue
    q=routes[x['beam'],x['zone']]
    match(float(q['bottom_mm']),x['d_bottom_mm'])
    match(1175-float(q['top_mm']),x['effective_mm'])
    for sense in ('sag','hog'):
        m=moment(q,sense=='sag')
        mr=float(x[sense+'_kNm'])
        comparisons.append(abs(m/mr-1))
assert len(comparisons)==144 and max(comparisons)<.005
print('Verified',len(comparisons),'section capacities; maximum relative difference',max(comparisons))
