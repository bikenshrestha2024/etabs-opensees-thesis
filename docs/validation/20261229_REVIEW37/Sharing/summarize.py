"""Aggregate current P36 probes without opening history files. Run after share.py."""
import os,sys,csv,gzip,math,hashlib,json
from pathlib import Path
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
root,d=map(Path,sys.argv[1:3])
u=root/'U55/Wall'
def read(p):
    with p.open(encoding='utf8',newline='') as f: yield from csv.DictReader(f)
def save(name,rows):
    with (d/(name+'.csv')).open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def key(r): return r['run'],r['cut']
def hashcheck(file,digest):
    with file.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==digest
for name,h in [('Cuts','92ee1fe969741a7ad6d64b9ab8a5b838816a1ac4ade780f3c92c1215ed58f2d7'),('M4_YX','86427ccf9d31b0984092d0fce0b4aa6d6f6d1f1d7f585c0ffeb32441816bec06'),('Direct','5374908d419477e5e0a6a31aea06a99f3155b9e9d7255211126f08d59a4e1982')]:
    hashcheck(u/(name+'.csv'),h)
direct={key(r):float(r['rc_abs_envelope_kN']) for r in read(u/'Direct.csv')}
with gzip.open(d/'Cuts.csv.gz','rt') as f:
    cuts={key(r):r for r in csv.DictReader(f)}
assert len(cuts)==15000
for name in ['Cuts','M4_YX']:
    for r in read(u/(name+'.csv')):
        row=cuts[key(r)]
        row['storey']=int(r['storey'])
        assert abs(float(row['total_kN']))==float(r['total_abs_kN'])
        L=float(row['L_mm'])
        scale=.8*L*.62*math.sqrt(45)/1000
        row['scale']=scale
        row['net_peak_min']=float(row['rc_min_peak_abs'])/scale
        row['net_measured']=direct.get(key(r), float(row['rc_sample_abs'] or 'nan'))/scale
        row['net_sample']=float(row['rc_sample_abs'] or 'nan')/scale
        if r['rc_sample']:
            assert abs(row['net_sample']/545-float(r['rc_sample']))<1e-6
        if row['u55_plate_sample']:
            assert abs(float(r['sample_335'])-float(row['u55_plate_sample']))<1e-6
def summary(rows,case,t,g,group):
    ok=[r for r in rows if r[case+'_bound_fits']]
    known=[r for r in rows if r[case+'_sample_min_gap_kN']]
    need=[r for r in rows if math.isfinite(r['net_measured'])]
    no_link=[r for r in rows if r['zero_link']=='True']
    ref=g-t
    worst=max(need,key=lambda z:z['net_measured'])
    return dict(group=group,case=case,plate_mm=t,gross_mm=g,net_mm=ref,cut_windows=len(rows),
        nm_available=len(ok),nm_missing=len(rows)-len(ok),upper_split_unresolved=sum(r[case+'_bound_fits']=='False' for r in ok),
        signed_zero_link_NM=len(known),signed_split_impossible=sum(float(r[case+'_sample_min_gap_kN'])<0 for r in known),
        min_signed_shear_margin_kN=min(float(r[case+'_sample_min_gap_kN'])for r in known),
        confirmed_zero_link_windows=len(no_link),zero_link_sample_over=sum(r['net_sample']>ref for r in no_link),
        rc_direct_or_sample=len(need),rc_direct_or_sample_over=sum(r['net_measured']>ref for r in need),
        rc_peak_floor_over=sum(r['net_peak_min']>ref for r in rows),
        max_rc_observed_ratio=worst['net_measured']/ref,min_gross_measured_mm=t+worst['net_measured'],governing_cut=worst['cut'],governing_run=worst['run'],
        native_check_exceptions=sum(float(r['sample_outside_kN'])>.01 for r in rows),
        native_direct_exceptions=sum(float(r['direct_outside_kN']or 0)>.01 for r in rows))
results=[];rows=list(cuts.values())
for case,t,g in [('u55',55,600),('nom',55,600),('alt',70,600),('wide',70,1200)]:
    results.append(summary(rows,case,t,g,'ALL'))
    for m in sorted({r['layout']for r in rows}):
        results.append(summary([r for r in rows if r['layout']==m],case,t,g,m))
    for n in range(1,26):
        results.append(summary([r for r in rows if r['storey']==n],case,t,g,'S'+str(n)))
assert len(results)==132
if not (d/'Summary.csv').exists(): save('Summary',results)
# Symmetric local change. Strengthen the affected X piers only.
def variant(r):
    return 'alt' if r['cut'][0]=='X' and (r['storey']==1 or r['storey']==2 and float(r['L_mm'])==2000) else 'u55'
def tplate(r): return 70 if variant(r)=='alt' else 55
def alternate(rows,group):
    touched={r['cut'].split('@')[0] for r in rows if variant(r)=='alt'}
    need=[r for r in rows if math.isfinite(r['net_measured'])]
    def flag(r,gross): return r['net_measured']>gross-tplate(r)
    worst=max(need,key=lambda r:r['net_measured']/(600-tplate(r)))
    return dict(group=group,changed_piers=len(touched),cut_windows=len(rows),
        interval_missing=sum(r['signed_NM']=='False' for r in rows),
        interval_unconfirmed=sum(r[variant(r)+'_bound_fits']=='False' for r in rows),
        measured_windows=len(need),measured_exceed=sum(flag(r,600) for r in need),
        peak_exceed_lower_bound=sum(r['net_peak_min']>600-tplate(r) for r in rows),
        max_measured_ratio=worst['net_measured']/(600-tplate(worst)),governing_cut=worst['cut'],run=worst['run'])
local=[alternate(rows,'ALL')]+[alternate([r for r in rows if r['layout']==m],m) for m in sorted({r['layout']for r in rows})]
save('Local',local)
print(local[0])
