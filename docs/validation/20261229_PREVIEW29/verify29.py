"""Verify the archived elastic receipts and fixed-force audit without a solver."""
from pathlib import Path
import csv, io, json, gzip, math, hashlib, zipfile, sys
import xml.etree.ElementTree as ET
from collections import Counter
assert __debug__
home=Path(__file__).resolve().parent
repo=home.parents[2]
book=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/PREVIEW50_REVIEW_29'
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def js(name):return json.loads((home/name).read_bytes())
def load(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def rows(x):return load(book/(x+'.csv'))
def close(x,y):
    assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-8),(x,y)
def main():
    for f,h in js('Hashes.json').items():assert sha(home/f)==h,f
    entries=[k for k in load(repo/'REPORTS/INDEX.csv')if (repo/'REPORTS'/k['file']).parent==book]
    assert len(entries)==len({k['file']for k in entries})==len(list(book.iterdir()))
    assert all(sha(repo/'REPORTS'/k['file'])==k['sha256']for k in entries)
    receipt=js('M0Receipt.json')
    assert receipt['status']=='FINISHED' and receipt['acceptance']=='NOT_VERIFIED'
    assert len(receipt['updated'])==13 and all(t['status']=='DONE'for t in receipt['updated'])
    assert '89.99268072' in str(receipt['original_issue'])
    runs=rows('LayoutQueue')
    assert [r['layout'] for r in runs]==list(map(lambda n:'M'+n,'0156234'))
    assert len({r['model'] for r in runs})==7 and runs[0]['model']==receipt['model']
    assert runs[0]['stages']=='13' and runs[1]['status']=='RUNNING'
    spec=rows('M0Spectra');stories=rows('M0Stories')
    assert len(spec)==12 and len(stories)==300
    for s in spec:
        group=[i for i in stories if (i['state'],i['case'])==(s['state'],s['case'])]
        assert {int(r['story_number'])for r in group}==set(range(1,26)) and len(group)==25
        close(s['max_drift'],max(float(z['design_drift_ratio'])for z in group))
        close(s['scaled_kN'],max(float(s['raw_kN']),float(s['ESM_kN'])))
        close(s['displacement_scale'],1)
        assert float(s['max_drift'])<float(s['limit']) and int(s['modes'])==96 and float(s['mass_percent'])>=90
    supports=rows('M0Supports');comb=rows('M0Combinations')
    assert len(supports)==792 and len(set(c['combination']for c in comb))==24
    assert Counter(k['state']for k in comb)=={'ULS':16,'SLS':8}
    with zipfile.ZipFile(home/'M0_Forces.zip')as z:
        assert len(z.namelist())==len(set(z.namelist()))==50 and z.testzip()is None
        for r in comb:
            state=r['state'];name=r['combination']
            payload=z.read(state+'/Source.json');src=json.loads(payload)
            assert hashlib.sha256(payload).hexdigest()==r['source_sha256']
            assert src['model_sha256']==receipt['model'] and src['config_sha256']==receipt['config']
            m=src['modal']
            assert m['modes']==int(r['modes'])==(96 if state=='ULS'else 48)
            assert m['highest_frequency_hz']<33 and min(m['mass_percent'].values())>=90
            close(m['mass_percent']['X'],r['UX_percent']);close(m['mass_percent']['Y'],r['UY_percent'])
            tags=[i['support_tag']for i in supports if i['combination']==name]
            assert len(tags)==33 and set(tags)==set(map(str,src['physical_supports']))|{'GLOBAL_RESULTANT'}
            for scope,file,count in [('wall','Native_Wall_Section_Actions.csv',950),('frame','Native_Member_Component_Envelopes.csv',7500)]:
                buf=z.read(state+'/'+name+'/'+file)
                assert hashlib.sha256(buf).hexdigest()==r[scope+'_sha256']
                assert len(buf.splitlines())-1==int(r[scope+'_rows'])==count
    with zipfile.ZipFile(home/'M1_ULS_Forces.zip')as z:
        m1=rows('M1Combinations')
        assert len(m1)==len({r['combination']for r in m1})==16 and len(z.namelist())==49
        s=json.loads(z.read('Source.json'))
        assert s['model_sha256']==runs[1]['model'] and s['config_sha256']==runs[1]['config']
        assert s['modal']['modes']==96 and min(s['modal']['mass_percent'].values())>=90
        for r in m1:
            for k,f,n in [('support','Supports.csv',33),('frames','Native_Member_Component_Envelopes.csv',7540),('walls','Native_Wall_Section_Actions.csv',950)]:
                raw=z.read(r['combination']+'/'+f)
                assert len(raw.splitlines())==n+1 and hashlib.sha256(raw).hexdigest()==r[k+'_sha256']
            for a in 'XY':close(s['modal']['mass_percent'][a],r['U'+a])
    peak=js('M5Peak.json');cut=peak['cut'];v=max(cut['shear_kN'])
    close(peak['peak_s'],47.4575)
    assert cut['link_shear_kN']==[0,0]
    nodes=load(home/'M5_RC_nodes.csv')
    assert len(nodes)==16 and len({r['tag'] for r in nodes})==8
    close(sum(float(k['Fy_max_kN'])for k in nodes)+.02,peak['upper_RC_kN'])
    close(v-max(cut['plate_shear_kN']),peak['lower_RC_kN'])
    for k in ['upper','lower']:
        close(peak[k+'_RC_kN']+peak['steel_'+('min' if k=='upper' else 'max')+'_kN'],v)
    close(peak['min_ratio'],1000*peak['lower_RC_kN']/(564*4800*.62*math.sqrt(45)))
    def check(N,M,V,t,L,fy):
        reduced=math.sqrt((.9*fy*L*t/1000)**2-3*V**2)
        return max((N/reduced)**2+4000*abs(M)/(L*reduced),1000*abs(V)/(.54*fy*L*t))
    samples=load(book.parent/'TAPER17_REVIEW_28/M5Samples.csv')
    for r in rows('M5GaugeChecks'):
        t,fy=float(r['t_mm']),float(r['plate_fy_MPa'])
        close(r['whole'],1.3*v*1000/(.54*fy*t*6000))
        close(r['interaction_sample'],max(check(float(k['N_PLATE_kN']),float(k['M_PLATE_kNm']),float(k['V_PLATE_kN']),t,6000,fy)for k in samples))
        close(r['interaction_upper'],check(*[max(map(abs,cut[k]))for k in ['plate_vertical_kN','plate_moment_kNm','plate_shear_kN']],t,6000,fy))
        assert float(r['interaction_upper'])>=float(r['interaction_sample'])
    data=json.loads(gzip.decompress((home/'AllStepBounds.json.gz').read_bytes()))
    assert len(data)==len({(r['run'],r['pier'],r['z_m'])for r in data})==11625
    assert {r['run'] for r in data}=={r['run']for r in load(home/'CutSources.csv')}
    usable=[r for r in data if r['N_abs_kN']is not None]
    assert len(usable)==9375
    for r in usable:
        for fy,key in ((345,'Preview_bound'),(335,'lower_fy_bound')):
            close(r[key],check(r['N_abs_kN'],r['M_abs_kNm'],r['V_abs_kN'],r['t_mm'],r['L_mm'],fy))
    assert Counter(r['storey']for r in usable if r['Preview_bound']>1)=={1:51}
    assert sum(r['lower_fy_bound']>1 for r in usable)==67
    for f in rows('FloorBounds'):
        items=[r for r in usable if r['storey']==int(f['storey'])]
        for fy,k in ((345,'Preview_bound'),(335,'lower_fy_bound')):
            close(f['upper_'+str(fy)],max(r[k]for r in items))
            assert int(f['over_'+str(fy)])==sum(r[k]>1 for r in items)
    for ext in ('xlsx','docx'):
        with zipfile.ZipFile(book/('Preview50_M0_M5_Review_29.'+ext))as z:
            assert z.testzip()is None
            if ext=='docx':
                assert all(s in z.read('word/document.xml') for s in (b'1.051821',b'1.129374',b'95.291%',b'93.130%',b'0.6886',b'1.0114'))
            else:
                tabs=[k.attrib['name']for k in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
                assert len(tabs)==12
                for idx,n in enumerate(tabs,1):
                    t=ET.fromstring(z.read(f'xl/worksheets/sheet{idx}.xml'))
                    assert not t.findall(".//{*}c[@t='e']")
                    if n=='Recalculate':
                        for addr,x in [('E15',1.051820637),('E18',.688464417),('E24',1.387743689)]:
                            c=t.find(".//{*}c[@r='"+addr+"']")
                            assert c.find('{*}f')is not None
                            close(c.find('{*}v').text,x)
    print('Verified 13 M0 stages, 24 M0 and 16 M1 combinations, 1,320 support/global rows, 12 spectra, 300 storeys, 11,625 cuts, 9,375 interaction bounds, Excel, Word and',len(entries),'report hashes.')
if __name__=='__main__':main()
