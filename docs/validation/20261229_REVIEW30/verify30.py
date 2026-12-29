"""Verify the immutable 33-window review offline using the Python standard library."""
import csv, gzip, hashlib, json, math, struct, zipfile
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
here=Path(__file__).resolve().parent
repo=here.parents[2]
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_30'
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def rows(file):
    with file.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def tab(name):return rows(book/(name+'.csv'))
def same(a,b):assert math.isclose(float(a),float(b),abs_tol=1.e-8,rel_tol=1.e-8),(a,b)
def key(r):return r['run'],r['pier'],float(r['z_m'])
def interaction(values,w,t,fy):
    v,n,m=values
    strength=.9*fy*t*w/1000
    reduced=math.sqrt(strength**2-3*v*v)
    return max(abs(v)/(.6*strength),(n/reduced)**2+4000*abs(m)/(w*reduced))
def verify():
    if not __debug__:raise RuntimeError('Assertions required')
    for path,h in read(here/'Hashes.json').items():assert sha(here/path)==h,path
    ix=[r for r in rows(repo/'REPORTS/INDEX.csv')if (repo/'REPORTS'/r['file']).parent==book]
    assert len(ix)==len(set(r['file'] for r in ix))==len(list(book.iterdir()))
    assert all(sha(repo/'REPORTS'/r['file'])==r['sha256'] for r in ix)
    for ext in ('xlsx','docx'):
        with zipfile.ZipFile(book/('Depth650_Review_30.'+ext)) as z:
            assert z.testzip()is None
            if ext=='xlsx':
                assert len(ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet'))==16
                assert not any(b't="e"' in z.read(n)for n in z.namelist()if n.startswith('xl/worksheets/'))
            else:assert len(ET.fromstring(z.read('word/document.xml')).findall('.//{*}tbl'))==5
    wins=tab('Windows');checks=tab('ReviewChecks')
    assert len(wins)==len({w['run']for w in wins})==33
    assert len(checks)==len(tab('MethodChecks'))==1609
    assert Counter(r['method']for r in checks)==dict(NLTHA=1118,ESM=174,MRSM=174,Gravity=87,**{'Frame 25%':56})
    assert len({tuple(r.values())for r in checks})==len(checks)
    assert len(tab('Methods'))==403 and len(tab('Frame'))==7
    assert len([r for r in tab('Methods') if float(r['peak_use'] or 0)>1])==5
    assert sum(bool(r['note'])for r in tab('Response'))==8
    for w in wins:
        n=w['archive_url'].split('/')[-1][:-4]
        card=read(here.parent/'20261227_DEPTH650_4000/Build/Published'/(n+'.json'))
        a=card['archive']
        assert a['model']==w['model_sha256'] and a['sha256']==w['archive_sha256']
        assert (card['layout'],a['event'],a['axis'])==(w['layout'],w['earthquake'],w['direction'])
        members=[r for r in checks if r['run']==w['run']]
        assert len(set(r['member']for r in members))==7 and all(r['model_sha256']==a['model']for r in members)
        if n in ('window_07_M3','window_07_M4'):
            tag=n[7:]+'_Chi-Chi_XY'
            assets=read(here/'Published'/(tag+'_reports.json'))
            assert len(assets)==2 and {v['kind']for v in assets}=={'Excel workbook','Word report'}
            for target in [a,*assets]:
                got=read(here/'Readback'/(target['url'].split('/')[-1]+'.verified.json'))
                assert all(got[k]==target[k] for k in ('url','bytes','sha256'))
    assert len(list((here/'Readback').glob('*.json')))==6
    bad,=[r for r in checks if r['status']=='OVER']
    assert bad['layout']=='M5' and bad['key']=='wall_shear_pier' and bad['object'].startswith('Y12_Z4-8_X6-12')
    same(bad['ratio'],1.0518206367956968)
    assert not any('2.69147' in r['ratio'] for r in checks)
    nl=[r for r in checks if r['method']=='NLTHA']
    assert Counter(r['status']for r in nl)=={'OVER':1,'WITHIN':742,'NO DATA':40,'N/A':29,'REVIEW':306}
    assert sum(r['role']=='Screen' and r['status']=='WITHIN'for r in nl)==633
    for c in tab('ChiChi'):
        dev=[a for a in tab('DeviceWork') if a['run']==c['run']]
        assert len(dev)==int(c['devices']) and all(d['samples']==c['states']for d in dev)
        if dev:
            same(c['work_kJ'],sum(float(d['signed_force_displacement_work_kNm'])for d in dev))
            same(c['travel_mm'],1000*max(float(d['peak_displacement_m'])for d in dev))
            same(c['force_kN'],max(float(d['peak_force_kN'])for d in dev))
            for label,demand in [('damper_force',float(c['force_kN'])*1.15*1.3**.4),('damper_stroke',10+float(c['travel_mm'])*1.3)]:
                r,=[r for r in nl if r['key']==label and r['run']==c['run']]
                same(demand,r['demand'])
    cuts=tab('CompositeCuts')
    assert len(cuts)==len(set(map(key,cuts)))==12375
    assert Counter(r['status']for r in cuts)=={'RC_RESOLVED':7425,'RC_PLUS_LINK':4950}
    for c in cuts:
        same(float(c['total_kN'])-float(c['plate_kN']),c['residual_kN'])
        if c['status']=='RC_RESOLVED':same(float(c['rc_kN'])+float(c['link_kN']),c['residual_kN'])
    bounds=json.loads(gzip.decompress((here/'AllStepBounds.json.gz').read_bytes()))
    current={key(c):c for c in bounds}
    assert len(current)==len(cuts) and set(current)==set(map(key,cuts))
    assert sum(c['Preview_bound']is not None for c in bounds)==10125
    old=json.loads(gzip.decompress((here.parent/'20261229_PREVIEW29/AllStepBounds.json.gz').read_bytes()))
    assert all(current[key(c)]==c for c in old)
    traces=json.loads(gzip.decompress((here/'PlateSamples.json.gz').read_bytes()))
    summary={key(r):r for r in tab('PlateCoincidence')}
    assert len(summary)==len(traces)==71 and set(summary)=={key(c)for c in bounds if (c['lower_fy_bound']or 0)>1}
    assert sum(float(r['upper_345'])>1 for r in summary.values())==51
    for t in traces:
        s=t['series'];r=summary[key(t)]
        assert len(s)==int(r['sample_count'])<int(r['every_state_count'])
        assert all(a[0]<b[0] for a,b in zip(s,s[1:]))
        assert hashlib.sha256(b''.join(struct.pack('<4f',*a) for a in s)).hexdigest()==r['trace_sha256']==t['sha256']
        for fy,b in [(345,'Preview_bound'),(335,'lower_fy_bound')]:
            values=[interaction(a[1:],float(r['L_mm']),float(r['trial_mm']),fy)for a in s]
            peak=max(values)
            same(peak,r['sample_'+str(fy)])
            same(r['upper_'+str(fy)],current[key(t)][b])
            assert peak<=float(r['upper_'+str(fy)])+1e-6
            same(round(s[values.index(peak)][0]+t['start_s'],6),r['record_'+str(fy)+'_s'])
    q={r['layout']:r for r in tab('LayoutQueue')}
    assert len(q)==7
    for r in read(here/'PreviewStatus.json'):
        assert r['complete']==13 and set(r['stages'].values())=={'DONE'}
        assert r['model_sha256']==q[r['layout']]['model'] and r['config_sha256']==q[r['layout']]['config']
    for r in tab('PreviewGravity'):
        assert r['model_sha256']==q[r['layout']]['model'] and r['config_sha256']==q[r['layout']]['config']
        def subset(name):return [v for v in tab(name)if v['layout']==r['layout']]
        assert len(subset('PreviewSupports'))==32 and len(subset('PreviewLoadPath'))==6
        same(sum(float(v['rz_kN']) for v in subset('PreviewSupports')),r['gravity_kN'])
        assert abs(sum(float(v['Fz_kN']) for v in subset('PreviewSupportTerms')))<.02
        assert all(v['status']=='PASS' for v in subset('PreviewLoadPath'))
    m5=read(here/'M5Initial.json')
    assert m5['model_sha256']==q['M5']['model'] and m5['config_sha256']==q['M5']['config'] and len(tab('M5Initial'))==200
    assert len(tab('PreviewMRSM'))==24 and len(tab('M1Stories'))==300
    partial=read(here/'M5Status.json')
    assert partial['complete']==7 and partial['stages']['MRSM_ULS']=='RUNNING'
    assert partial['model_sha256']==q['M5']['model'] and partial['config_sha256']==q['M5']['config']
    assert partial['hashes']['Drift_rows_ULS']==sha(book/'M5Drift.csv') and len(tab('M5Drift'))==400
    assert partial['hashes']['Drift_ULS']==sha(here/'M5Drift.json')
    assert len(tab('M5Modal'))==2 and all(int(r['modes'])==96 and float(r['mass_percent'])>=90 for r in tab('M5Modal'))
    for r in tab('M5ESM'):
        same(r['drift'],max(float(v['design_drift'])for v in tab('M5Drift')if v['axis']==r['axis']))
    actions=tab('M5PierActions')
    assert Counter(r['method'] for r in actions)=={'ESM':16,'MRSM':16,'Gravity':1}
    for r in actions:
        assert r['model']==q['M5']['model'] and r['config']==q['M5']['config']
        assert r['member']=='Y12_Z4-8_X6-12' and r['cut']=='BOTTOM'
        assert (r['method']=='MRSM')==(r['scope']=='CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT')
    for k,d in [('ESM',4115.33323851),('MRSM',4166.82185214)]:
        same(max(abs(float(r['V_in_kN'])) for r in actions if r['method']==k),d)
    for r in tab('PreviewESM')+tab('PreviewMRSM'):same(r['use'],float(r['drift'])/float(r['limit']))
    for r in tab('PreviewModal'):assert float(r['mass_percent'])>=90 and int(r['modes'])==96
    for r in tab('PreviewCombinationScale')+tab('PreviewMRSM'):
        same(max(1,float(r['ESM_kN'])/float(r['raw_kN'])),r['force_scale'])
        same(float(r['raw_kN'])*float(r['force_scale']),r['scaled_kN'])
        if 'mass_percent'in r:assert float(r['mass_percent'])>=90
        else:
            same(r['displacement_scale'],1)
            if r['layout']=='M1':
                a=[v for v in tab('M1Stories') if (v['state'],v['case'])==(r['state'],r['case'])]
                assert len(a)==25
                same(max(float(i['design_drift_ratio'])for i in a),r['drift'])
    with zipfile.ZipFile(here/'M1_SLS_Forces.zip')as z:
        assert len(z.namelist())==25 and z.testzip()is None
        for r in tab('M1SLS'):
            assert hashlib.sha256(z.read('Source.json')).hexdigest()==r['source_sha256']
            for f,k,n in [('Supports','support',33),('Native_Wall_Section_Actions','walls',950),('Native_Member_Component_Envelopes','frames',7540)]:
                a=z.read(r['combination']+'/'+f+'.csv')
                assert hashlib.sha256(a).hexdigest()==r[k+'_sha256']and len(a.splitlines())==n+1
    for fn,table,idkey,hk,count in [('RevitIFC','IFC','file','sha256',21),('StudioProjects','StudioViews','filename','project_sha256',14)]:
        with zipfile.ZipFile(here.parent/'20261229_TAPER28'/(fn+'.zip'))as z:
            assert len(tab(table))==count
            for i in tab(table):assert hashlib.sha256(z.read(i[idkey])).hexdigest()==i[hk]
    print('Verified 33 windows, 1609 checks, 12375 cuts, 71 synchronized traces, 26 stages, 96 supports across three layouts, 14 Studio projects, 21 IFC files and',len(ix),'indexed reports.')
if __name__=='__main__':verify()
