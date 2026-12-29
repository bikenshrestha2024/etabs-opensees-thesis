"""Independent arithmetic checks and fixed-velocity M6 force balance."""
from pathlib import Path
import csv,math,statistics,sys,os
if not __debug__:raise RuntimeError("Enable assertions")
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
base=Path(sys.argv[1])
def table(name):
    with (base/(name+'.csv')).open(encoding='utf8',newline='')as f:return list(csv.DictReader(f))
def near(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-7),(a,b)
def key(r):return r['layout'],r['motion'],r['direction'],r['part']
legs=table('Devices')
runs=table('Runs')
assert len({(*key(r),r['tag'])for r in legs})==len(legs)==(440 if len(runs)==40 else 480)
assert len({key(r)for r in runs})==len(runs)==len(table('Evidence'))
for r in runs:
    h=[t for t in legs if key(r)==key(t)]
    assert len(h)==int(r['devices'])
    near(sum(float(t['terminal_work_kJ'])for t in h),r['device_work_kJ'])
    if not h:continue
    near(sum(float(t['dash_kJ'])for t in h)/float(r['input_kJ']),r['dash_per_input'])
    for t in h:
        near((float(t['F_kN'])/5200)**2.5,t['dash_speed_m_s'])
        near(float(t['dash_speed_m_s'])*float(t['F_kN']),t['dash_power_kW'])
        near(float(t['terminal_work_kJ'])-float(t['spring_kJ'])-float(t['dash_kJ']),t['work_error_kJ'])
        assert abs(float(t['work_error_kJ'])/float(t['dash_kJ']))<.00015
        assert t['storey']in ('13','25')
    levels={t['storey']for t in h}
    assert levels==({'13','25'}if r['layout']=='M6'else {'13'})
m6=[r for r in legs if r['layout']=='M6']
def maximum(level):
    return max(float(r['F_kN']) for r in m6 if r['storey']==str(level))*1.15*1.3**.4
a,b=maximum(13),maximum(25)
delta=5200*(b-a)/(a+b)
assert 0<=delta<=520
out=[]
for change in (0,delta,round(delta,-1),260,520):
    one=1+change/5200;two=1-change/5200
    factors={'13':one,'25':two}
    shift=[]
    for run in runs:
        if run['layout']!='M6':continue
        items=[r for r in m6 if key(r)==key(run)]
        near(sum(factors[r['storey']] for r in items),40)
        shift.append(100*(sum(float(r['dash_kJ'])*factors[r['storey']]for r in items)/float(run['dash_kJ'])-1))
    out.append(dict(Cd13=5200+change,Cd25=5200-change,level13_factored_kN=a*one,level25_factored_kN=b*two,max_factored_kN=max(a*one,b*two),
        max_single_kJ=max(float(r['dash_kJ'])*factors[r['storey']]for r in m6),windows=len(shift),gain_min_pct=min(shift),gain_median_pct=statistics.median(shift),gain_max_pct=max(shift),basis='Fixed dashpot velocities',status='HELD'))
near(out[1]['level13_factored_kN'],out[1]['level25_factored_kN'])
assert out[2]['max_factored_kN']<out[0]['max_factored_kN'] and out[2]['gain_min_pct']>0
file=base/'ForceBalance.csv'
if not file.exists():
    with file.open('x',encoding='utf8',newline='')as fd:
        w=csv.DictWriter(fd,list(out[0]),lineterminator='\n');w.writeheader();w.writerows(out)
stored=table('ForceBalance')
assert len(stored)==len(out)
for r,s in zip(stored,out):
    for k,v in s.items():
        if isinstance(v,str):assert r[k]==v
        else:near(r[k],v)
print('Verified',len(runs),'windows and',len(legs),'device-window histories')
print(out[2])
