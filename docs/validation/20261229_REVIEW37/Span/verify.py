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
rows, zones, joints, projections=map(read,['Summary','Zones','Joints','Projections'])
def match(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-9),(a,b)
assert len(zones)==len({(r['size_mm'],r['layout'],r['beam'],r['zone'])for r in zones})==1512
assert len(joints)==len({(r['size_mm'],r['layout'],r['node'],r['axis'])for r in joints})==840
assert len(rows)==len({(r['size_mm'],r['layout'])for r in rows})==14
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
        tau=(V+1600*float(r['T_kNm'])/size)*1000/(size*float(r['effective_mm']))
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
    assert len([r for r in projections if int(r['size_mm'])==size])==136
print('Verified',len(rows),'profiles,',len(zones),'zones,',len(joints),'joint axes')
