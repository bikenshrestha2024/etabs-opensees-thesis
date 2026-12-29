"""Compare per-shell Nxy magnitude ratios to an elastic membrane stiffness identity.
Independent CQC components must not be summed into a simultaneous state.
Run from the repo with the prior U55 receipts and the local Preview50 archive.
"""
import sys,math,os,json,csv,hashlib,io,gzip,psutil
from pathlib import Path
from collections import defaultdict
if not __debug__: raise RuntimeError('Enable assertions')
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig',newline='')as stream:yield from csv.DictReader(stream)
def sha(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def save(name,t):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(t[0]),lineterminator='\n')
    w.writeheader();w.writerows(t)
    with (dest/(name+'.csv')).open('xb')as f:f.write(s.getvalue().encode('utf8'))

base=Path('../outputs/Study28/Preview50')
d=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/U55_AUDIT')
dest=Path(sys.argv[1])
dest.mkdir(parents=True,exist_ok=True)
identities={r['layout']:r['model_sha256']for r in rows(d/'Weights.csv')}
setting={(r['layout'],r['state']):r for r in rows(d/'Settings.csv')}
ref=[r for r in rows(d/'Receipts.csv') if r['file'].endswith('/MRSM_Results_V132.json')]
assert len(ref)==14,len(ref)
summary=[]; inventory=[]; counts=0
for rec in ref:
    path=base/rec['file']
    assert sha(path)==rec['sha256']
    layout=rec['layout']; model=identities[layout]; state=path.parents[2].name
    assert state in ('ULS','SLS')
    m=base/'Cases'/layout/'OpenSees_Complete_Model_Data_V118.json'
    assert sha(m)==model
    shells=read(m)['shells']
    fac=float(setting[layout,state]['wall_factor'])
    assert fac==(.5 if state=='ULS' else .7)
    for case in ('X_Eminus','X_Eplus','X_E0','Y_Eminus','Y_Eplus','Y_E0'):
        src=path.parent/(state+'_'+case+'_Shell_Actions.csv')
        idx=src.with_name(src.stem+'_Index.json'); a=read(idx)
        assert a['model_sha256']==model and a['files']==[src.name]
        assert a['shells_missing']==[] and 'CQC' in a['basis'] and 'independent' in str(a['notes'])
        xy=defaultdict(dict)
        for row in rows(src):
            if row['type']!='ShellMITC4': continue
            assert row['basis']==a['basis'] and row['response_case']==case and row['limit_state']==state
            tag=int(row['solver_tag']); key=tuple(int(row['node_'+str(i)])for i in range(1,5))
            steel=8000000<=tag<8900000
            assert steel not in xy[key]
            xy[key][steel]=row
        assert len(xy)==3400
        stats=defaultdict(list); excluded=0
        split={}
        for nodes,pair in xy.items():
            rc,pl=pair[False],pair[True]
            for k in ('x_m','y_m','z_m','area_m2','e1_x','e1_y','e1_z','e3_x','e3_y','e3_z'):
                assert pl[k]==rc[k]
            shell=shells[(int(pl['solver_tag'])-8000000)%100000]
            if tuple(shell['nodes'])!=nodes:
                i=int(pl['solver_tag'])%100000
                split.setdefault(i,{})[int(pl['solver_tag'])//100000]=(nodes,float(pl['area_m2']))
            prop=shell['properties']
            if not prop.get('steel_plate_m'):
                excluded+=1
                continue
            tp=prop['steel_plate_m']
            assert prop['thickness']==.6 and prop['material']=='M45'
            ratio=(200e6*tp/(2*1.30))/(fac*prop['E']*(.6-tp)/(2*(1+prop['nu'])))
            plate=float(pl['Nxy_kN_m']); concrete=float(rc['Nxy_kN_m'])
            assert concrete>0 and plate>=0
            x,y,z=[float(rc[k+'_m']) for k in 'xyz']
            test=abs(x-12)<1e-6 and 6<y<12 and 4<z<8
            stats[round(1000*tp),False].append((ratio,plate,concrete))
            if test:
                assert abs(tp-.055)<1e-8
                stats[55,True].append((ratio,plate,concrete))
            counts+=1
        assert len(split)==200 and excluded==0
        for i,items in split.items():
            (bot,ab),(top,at)=items[80],items[81]
            assert bot[2:]==top[:2][::-1] and bot[:2]+top[2:]==tuple(shells[i]['nodes'])
            assert abs(ab+at-shells[i]['area'])<1e-7
        assert len(stats[55,True])==16
        for (mm,focus),t in sorted(stats.items()):
            observed=[pl/rc for _,pl,rc in t]
            rel=max(abs(pl-r*rc)/max(1,pl) for r,pl,rc in t)
            assert rel<1e-6,(layout,state,case,mm,focus,rel,min(observed),max(observed))
            coef=t[0][0]
            summary.append(dict(layout=layout,state=state,case=case,plate_mm=mm,group='P2.1 S2 subset' if focus else 'All piers of thickness',pairs=len(t),RC_factor=fac,elastic_ratio=coef,elastic_fraction=coef/(1+coef),ratio_min=min(observed),ratio_max=max(observed),scaled_error=rel,transfer='NONE TO NLTHA'))
        inventory.append(dict(layout=layout,state=state,case=case,model_sha256=model,file=src.relative_to(base).as_posix(),shell_sha256=sha(src),index_sha256=sha(idx)))
        del xy
        if layout=='M5'and case=='Y_Eminus':print(layout,state,summary[-1],flush=True)
assert len(inventory)==84 and counts==285600
save('ElasticRatio',summary);save('ElasticInputs',inventory)
print(len(summary),counts,max(r['scaled_error'] for r in summary))
