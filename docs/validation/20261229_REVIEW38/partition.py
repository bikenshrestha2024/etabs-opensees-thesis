"""Review 38. Offline inspection only. Run in the repository, with sibling outputs."""
import os, sys, json, math, csv, gzip, hashlib, io, collections
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
for name in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
out=Path('../outputs')
p=out/'Depth650_4000'
h=out/'Study38'
rev=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050')
pub=rev/'U55_AUDIT'
def sha(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig', newline='')as s:return list(csv.DictReader(s))
def save(f,items):
    f.parent.mkdir(exist_ok=True,parents=True)
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows(items)
    b=o.getvalue().encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:f.write_bytes(b)
def folder(r):return p/'Cases'/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']
import struct,numpy as np
records=rows
def history(s,d):
    filenames=['Member_History_Index.json','Wall_Pier_Section_Forces.json','BaseShear_RoofDisplacement_'+s['direction']+'.csv']
    for filename,field in zip(filenames,['index','envelope','clock']):
        assert sha(d/filename)==s[field+'_sha256']
    ix=json.loads((d/filenames[0]).read_bytes())
    env=json.loads((d/filenames[1]).read_bytes())
    times=[float(z['time_s']) for z in records(d/filenames[2])]
    assert len(times)==env['samples']==int(s['accepted_states'])
    stamps={struct.pack('<f',t):i for i,t in enumerate(times)}
    assert len(times)==len(stamps)
    g,=[g for g in ix['groups'] if g['category']=='PIER']
    a=len(g['channels'])
    assert g['channels'][:9]==('V_kN N_kN M_kNm V_OUT_kN M_OUT_kNm T_kNm V_PLATE_kN N_PLATE_kN M_PLATE_kNm'.split()[:a])
    assert len(set(g['members']))==375 and a-6==int(s['plate_channels'])
    ids=[]
    mat=np.empty((int(s['signed_states']),375,a),dtype='<f4')
    digest=hashlib.sha256()
    with (d/'Member_History.f32').open('rb') as f:
        for i in range(len(mat)):
            row=f.read(ix['columns']*4)
            digest.update(row)
            ids.append(stamps[row[:4]])
            mat[i]=np.frombuffer(row,'<f4',count=375*a,offset=4*(g['first']+1)).reshape(375,a)
        assert not f.read(1)
    assert digest.hexdigest()==s['member_sha256'] and all(x<y for x,y in zip(ids,ids[1:])) and np.isfinite(mat).all()
    return env['cuts'],[times[i] for i in ids],dict(zip(g['members'],mat.transpose(1,0,2)))
def partition(c,t,vals):
    # Keep the signed components aligned to the same accepted state and horizontal cut.
    total=max(c['shear_kN'],key=abs)
    assert total and math.isfinite(total)
    tp=c['peak_shear_time_s']
    plate=rc=link=None
    signed=vals[:,0].astype(float)
    j=int(np.argmax(abs(signed)))
    assert abs(signed[j])<=abs(total)+.005
    exact=c.get('at_peak_shear_kN')
    basis='Envelope only'
    if exact:
        basis='Simultaneous recorder'
        plate,rc,link=[exact[k] for k in ('plate','rc','link')]
        assert math.isclose(exact['total'],total,abs_tol=.0001)
        assert math.isclose(total,plate+rc+link,abs_tol=.0001)
        for v,k in zip([plate,rc,link],['plate','rc','link']):
            a,b=c[k+'_shear_kN']
            assert a-.0001<=v<=b+.0001
    match=np.flatnonzero(np.abs(np.array(t)-tp)<1e-7)
    if len(match):
        i,=match
        assert abs(signed[i]-total)<.005
        v=float(vals[i,6])
        if exact:assert abs(v-plate)<.005
        else:
            plate=v
            lo,hi=c['link_shear_kN']
            if lo==hi:
                link=lo
                rc=total-v-link
                basis='Matched saved state'
            else:basis='RC and link inseparable'
    return dict(basis=basis,total_kN=total,plate_kN=plate,rc_kN=rc,link_kN=link,
        plate_fraction=None if plate is None else plate/total,
        plate_fraction_max=max(v/total for v in c['plate_shear_kN']),
        sampled_total_kN=signed[j],sampled_plate_kN=float(vals[j,6]),sample_time=t[j],
        peak_rc_abs_kN=max(map(abs,c['rc_shear_kN']))if 'rc_shear_kN'in c else None)

def main():
    ledger=[];focus=[];band=[];summary=[]
    sources=rows(pub/'Sources40.csv')+rows(h/'Extra.csv')
    assert len({r['run'] for r in sources})==len(sources)==42
    for s in sources:
        d=folder(s)
        cuts,t,arr=history(s,d)
        start=float(s['start_s'])
        assert len(cuts)==375
        group=[]
        root={k:s[k]for k in ('layout','earthquake','direction','run')}
        for c in cuts:
            key=f"{c['pier']}@{c['z_m']:g}"
            v=arr[key]
            r=partition(c,t,v)
            record=start+c['peak_shear_time_s']
            row={**root,'cut':key,'peak_record_s':record,**r}
            ledger.append(row);group.append(row)
            if key=='Y12_Z4-8_X6-12@4':
                assert c['link_shear_kN']==[0.,0.]
                a=v[:,0].astype(float);b=v[:,6].astype(float)
                sel=np.flatnonzero(abs(a)>=.9*abs(r['total_kN']))
                shares=b[sel]/a[sel]
                f=dict(**row,above90=len(sel),min90=min(shares),max90=max(shares),dc36=1.3*abs(r['total_kN'])/(.9*.6*345*36*6),old_dc55=1.3*abs(r['total_kN'])/(.9*.6*345*55*6))
                focus.append(f)
                for j in sel:
                    band.append(dict(**root,record_s=start+t[j],total_kN=a[j],plate_kN=b[j],rc_kN=a[j]-b[j],plate_fraction=b[j]/a[j]))
        n=collections.Counter(r['basis'] for r in group)
        summary.append(dict(**root,direct=n['Simultaneous recorder'],saved=n['Matched saved state'],incomplete_link=n['RC and link inseparable'],unsaved=n['Envelope only'],accepted=s['accepted_states'],signed=s['signed_states']))
    assert len(focus)==42 and len({(r['run'],r['cut'])for r in ledger})==15750
    for name,data in [('PeakLedger',ledger),('CriticalPier',focus),('HighDemand',band),('Coverage',summary)]:save(h/'Wall'/(name+'.csv'),data)
    print(collections.Counter(r['basis'] for r in ledger))
    print(next(r for r in focus if r['run'].startswith('M5_Gorkha_XY_')))
if __name__=='__main__':main()
