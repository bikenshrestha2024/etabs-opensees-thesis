"""Check one or multiple completed Kocaeli P36 windows offline, without a solver."""
import csv
import gzip
import hashlib
import math
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Enable assertions")
sys.dont_write_bytecode=True
if os.name=="nt":
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)


def rows(f):
    opener=gzip.open if f.suffix=='.gz' else open
    with opener(f,'rt',encoding='utf-8-sig',newline='')as fp:
        return list(csv.DictReader(fp))


def sha(f):
    with f.open('rb')as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def near(a,b,rel=1e-7):
    assert math.isclose(float(a),float(b),rel_tol=rel,abs_tol=1e-7),(a,b)


def verify(root):
    root=Path(root).resolve()
    def data(name):
        return rows(root/(name+'.csv'))
    proof=data('Evidence')
    assert len({r['file']for r in proof})==len(proof)
    assert {'Solver.csv','Motion.csv','NewChecks.csv','Coverage.csv','CaseStoreys.csv','Crosscheck.csv',
            'PeakLedger.csv','Governing.csv','SignedPeaks.csv.gz','BeamPeaks.csv','BeamWindows.csv',
            'BeamSources.csv','BeamStrains.csv.gz','Sources.csv','Windows.csv','ReviewChecks.csv','Preserved.csv'}<=set(r['file']for r in proof)
    for r in proof:
        f=root/r['file']
        assert f.resolve().parent==root and f.stat().st_size==int(r['bytes']) and sha(f)==r['sha256'],f
    prefix=data('Preserved')
    assert {r['file']for r in prefix}=={'Sources.csv','Windows.csv','ReviewChecks.csv'} and len(prefix)==3
    added={}
    for r in prefix:
        f=root/r['file']
        assert hashlib.sha256(f.read_bytes()[:int(r['preserved_bytes'])]).hexdigest()==r['preserved_sha256']
        table=rows(f)
        n=int(r['previous_rows'])
        assert len(table)==int(r['total'])==n+int(r['added'])
        added[f.stem]=table[n:]
        if f.stem!='ReviewChecks':
            assert len(set(t['run']for t in table))==len({(t['layout'],t['earthquake'],t['direction'],t['part'])for t in table})==len(table)
    assert added['ReviewChecks']==data('NewChecks')
    windows=added['Windows']
    n=len(windows)
    assert n>0 and n==len(added['Sources'])
    assert set(r['run']for r in data('Sources'))==set(r['run']for r in data('Windows'))==set(r['run']for r in data('ReviewChecks') if r['method']=='NLTHA')
    singles=['Coverage','BeamWindows','BeamSources','Crosscheck','Motion','Solver','Governing']
    tables={j:data(j)for j in singles+['CaseStoreys','PeakLedger','BeamPeaks']}
    assert all(len(tables[j])==n for j in singles)
    signed=rows(root/'SignedPeaks.csv.gz')
    beams=rows(root/'BeamStrains.csv.gz')
    assert len(signed)==len(tables['PeakLedger'])==375*n
    assert len(tables['CaseStoreys'])==25*n and len(beams)==3300*n and len(tables['BeamPeaks'])==750*n
    for w in windows:
        layout,axis,run=w['layout'],w['direction'],w['run']
        assert w['earthquake']=='Kocaeli' and w['part']=='1' and axis in ('XY','YX')
        def match(r):
            if 'run'in r:return r['run']==run
            if 'layout'in r:return (r['layout'],r['axis'],r['event'])==(layout,axis,'Kocaeli')
            return n==1 and r['pair_id']=='Kocaeli' and r['orientation']==axis
        def get(name):
            r,=filter(match,tables[name])
            return r
        src,=filter(match,added['Sources'])
        assert all(src[k]==w[k]for k in src.keys()&w.keys())
        assert src['plate_channels']=='6' and int(src['signed_states'])==(376 if axis=='XY' else 276)
        t0,t1=float(src['start_s']),float(src['end_s'])
        assert t0==2.125 and t1==(9.625 if axis=='XY' else 7.625)
        solver=get('Solver')
        near(solver['accepted_s'],t1-t0)
        assert int(solver['state_count'])==int(src['accepted_states'])==int(solver['attempts'])-int(solver['bisections'])+1
        assert float(solver['tol'])==1e-7 and solver['relaxed']=='False' and solver['full']=='False'
        assert solver['inputs_sha256']==src['inputs_sha256'] and get('Coverage')['direct']=='375'
        assert get('Motion')['orientation']==axis
        checks=[z for z in added['ReviewChecks']if match(z)]
        by={z['key']:z for z in checks}
        assert len(checks)==len(by)
        assert set(r['member']for r in checks)=={'Steel plate','Shear wall','Beam','Column','Coupling beam','Brace','FVD'}
        assert ('brace_absent'in by)==(layout in ('M0','M2'))
        assert ('damper_absent'in by)==(layout not in ('M2','M4','M6'))
        for r in checks:
            assert all(r[k]==w[k]for k in ('layout','earthquake','direction','part','model_sha256'))
            assert r['method']=='NLTHA' and r['state']=='ULS'
            if r['time_s']:assert t0<=float(r['time_s'])<=t1+.000001
            if not r['ratio']:
                assert r['status'] in ('NO DATA','N/A') and r['role']=='Coverage'
                continue
            near(abs(float(r['demand']))/float(r['capacity']),r['ratio'],2e-5)
            assert r['status']==('WITHIN' if float(r['ratio'])<=1 else 'OVER' if r['role']=='Screen' else 'REVIEW')
        assert by['wall_bars_concrete']['status']=='NO DATA'
        ledger=list(filter(match,tables['PeakLedger']))
        cuts={r['cut']:r for r in signed if match(r)}
        assert len(ledger)==len(cuts)==len(set(r['cut']for r in ledger))==375
        for r in ledger:
            assert r['basis']=='Simultaneous recorder'
            total=float(r['total_kN'])
            near(total,sum(float(r[x+'_kN'])for x in ['plate','rc','link']))
            near(float(r['plate_kN'])/total,r['plate_fraction'])
            width=float(r['width_m'])*1000
            near(abs(total)*1300/(.9*.6*345*36*width),r['dc36'])
            x=cuts[r['cut']]
            near(x['whole36'],r['dc36'])
            near(x['whole55'],r['old_dc55'])
            near(width,x['width_mm'])
            near(x['whole_peak_s'],r['peak_record_s'])
            near(x['total_kN'],total)
            for t in ('36','55'):
                assert t0<=float(x['s'+t])<=t1+.000001
                area=int(t)*width
                v,p,m=(float(x[k+t]) for k in 'VNM')
                fy=math.sqrt((.9*345)**2-3*(1000*v/area)**2)
                near(4e6*abs(m)/(area*fy*width)+(p*1000/(area*fy))**2,x['ref'+t])
                near(abs(float(x['steel_peak_kN']))*1e3/(.9*.6*345*area),x['web'+t])
        govern=max(ledger,key=lambda q:float(q['dc36']))
        assert govern==get('Governing')
        near(govern['dc36'],by['wall_shear_pier']['ratio'],1e-5)
        near(max(float(u['web36'])for u in cuts.values()),by['plate_shear']['ratio'],1e-5)
        near(max(float(u['ref36'])for u in cuts.values()),by['plate_use']['ratio'],1e-5)
        near(get('Crosscheck')['native'],get('Crosscheck')['recovered'],1e-5)
        floors=list(filter(match,tables['CaseStoreys']))
        assert {int(r['storey'])for r in floors}==set(range(1,26))
        for floor in floors:
            selected=[x for x in cuts.values()if x['storey']==floor['storey']]
            assert len(selected)==15
            for tag in ('ref36','ref55','whole36','web36'):
                near(max(float(x[tag])for x in selected),floor[tag])
                near(cuts[floor[tag+'_cut']][tag],floor[tag])
        segments=list(filter(match,beams))
        assert len({x['element']for x in segments})==len(segments)==3300
        maxima={}
        for z in segments:
            near(abs(float(z['signed_peak_strain']))/float(z['yield_strain']),z['yield_ratio'])
            maxima[z['member']]=max(maxima.get(z['member'],0.),float(z['yield_ratio']))
        assert len(maxima)==750
        for z in filter(match,tables['BeamPeaks']):
            near(maxima[z['member']],z['yield_ratio'])
        assert int(get('BeamWindows')['beams_at_yield_or_above'])==sum(v>=1 for v in maxima.values())
        near(max(maxima.values()),by['beam_yield']['ratio'])
        print(layout,axis,'accepted',src['accepted_states'],'direct cuts',len(ledger),'segments',len(segments),
              'checks',len(checks),'over',sum(x['status']=='OVER'for x in checks),'release hash',src['archive_sha256'][:12]or'pending')
    return added


if __name__=='__main__':
    verify(sys.argv[1])
