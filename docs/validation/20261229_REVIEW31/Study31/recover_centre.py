"""Isolated Preview50 check of the Y12 bottom cut at +4 m. No OpenSees import."""
import os, sys, hashlib, csv, json, math, io
from pathlib import Path
if not __debug__: raise RuntimeError('Assertions required')
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
import numpy as np
here=Path(__file__).resolve().parent
study=here.parent/'Study28/Preview50'
def sha(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig',newline='')as s:yield from csv.DictReader(s)
def write(name,items):
    with (here/'Reports'/name).open('x',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(items)
def match(a,b):assert math.isclose(a,b,rel_tol=1.e-7,abs_tol=1.e-6),(a,b)

def mesh(root):
    g,=(root/'02_GRAVITY').rglob('Gravity_GRAVITY_1.0D_1.0L_Response_State.npz')
    with np.load(g,allow_pickle=False)as z:
        tags,types,ptr,ns,forces=[z[k] for k in ('element_tags','element_types','element_pointer','element_nodes','element_force')]
        coords=dict(zip(z['node_tags'].tolist(),z['node_xyz']))
    data=read(root/'OpenSees_Complete_Model_Data_V118.json')
    mapping=read(root/'OpenSees_Complete_Element_Map_V118.json')
    original={tuple(map(int,cell['nodes'])) for cell in data['shells']}
    selected={}
    for i,(tag,kind) in enumerate(zip(tags.tolist(),types.tolist())):
        if kind.upper() not in ('SHELLMITC4','ASDEMBEDDEDNODEELEMENT'):continue
        ends=tuple(ns[ptr[i]:ptr[i+1]].tolist())
        pts=np.array([coords[n] for n in ends])
        mask=np.abs(pts[:,2]-4.)<1.e-6
        if not (min(pts[:,2])<=4.000001 and max(pts[:,2])>4.000001):continue
        if kind.upper()=='ASDEMBEDDEDNODEELEMENT':
            assert not np.any(np.abs(pts[:,0]-12.)<1.e-6)
            continue
        if ends in original:
            assert not np.allclose(pts[:,0],12)
            continue
        assert mask.sum()==2 and np.allclose(pts[:,0],12) and pts[:,1].min()>=5.999999 and pts[:,1].max()<=12.000001
        zforce=forces.reshape(-1,6)[ptr[i]:ptr[i+1]][mask,2].sum()
        selected[tag]=(ends,pts[:,1].min(),pts[:,1].max(),float(zforce))
    assert len(selected)==16
    rc=set(selected).intersection(mapping['AREA:625'])
    steel=set(selected)-rc
    assert len(rc)==8 and steel==set(range(8010384,8010392))
    pairs=[]
    for t in sorted(rc,key=lambda t:selected[t][1]):
        nodes,yl,yh,rforce=selected[t]
        s,=[i for i in steel if selected[i][0]==nodes]
        if pairs:match(yl,pairs[-1]['y_end_m'])
        pairs.append(dict(layout=root.name,rc_tag=t,plate_tag=s,y_start_m=yl,y_end_m=yh,
                     nodes=' '.join(map(str,nodes)),RC_Fz_kN=rforce,plate_Fz_kN=selected[s][3]))
    match(pairs[0]['y_start_m'],6.)
    match(pairs[-1]['y_end_m'],12.)
    return selected,pairs,sha(g)

def check(root,state,case,meta,tags,pairs,model):
    folder,=(root/'05_MRSM/RUNS'/state).glob('*/02_RESULTS')
    def file(t):return folder/(state+'_'+case+'_'+t)
    idx=file('Component_Transfer_Index.json')
    tab=file('Storey_Family_Actions.csv')
    shell=file('Shell_Actions.csv')
    pier=file('Wall_Pier_Actions.csv')
    modes=file('Modal_Component_Values.npz')
    for k in (idx,file('Shell_Actions_Index.json')):
        m=read(k)
        assert m['model_sha256']==model and m['response_case']==case and m['limit_state']==state
    def cut(r):return r['storey']=='2' and r['cut']=='BOTTOM'
    pr={r['set']:r for r in rows(pier) if cut(r)}
    assert 'P2.1' not in pr and all(float(pr[k]['area_m2'])==7.2 for k in ['P1.1','P3.1'])
    table=list(rows(tab))
    ix={r['family']:i for i,r in enumerate(table)if cut(r)}
    j=ix['SHELLMITC4']
    assert int(table[j]['elements'])==len(tags)==16 and float(table[j]['z_m'])==4
    with np.load(modes,allow_pickle=False)as d:
        corr=d['cqc_correlation']
        scale=d['force_scale'].item()
        v=d['storey_family']
        match(scale,meta['force_scale'])
        assert v.shape==(96,len(table),6) and corr.shape==(96,96)
        assert np.isfinite(v).all() and np.isfinite(corr).all()
        assert np.allclose(corr,corr.T) and np.allclose(np.diag(corr),1.)
        fy=v[:,j,1]
        parts=[i for k,i in ix.items() if k not in ('TOTAL','APPLIED_ABOVE')]
        residual=np.max(np.abs(v[:,parts,1].sum(axis=1)-v[:,ix['TOTAL'],1]))
        assert residual<1e-7
        shear=math.sqrt(float(fy@corr@fy))*scale
        match(shear,float(table[j]['Fy_kN']))
    signals={}
    for r in rows(shell):
        tag=int(r['solver_tag'])
        if tag not in tags:continue
        assert tuple(int(r['node_'+str(k)]) for k in range(1,5))==tags[tag][0]
        assert tag not in signals and r['response_case']==case and r['limit_state']==state
        signals[tag]=float(r['Nxy_kN_m'])
    assert len(signals)==16
    key=dict(layout=root.name,state=state,case=case)
    for pair in pairs:
        rc,st=signals[pair['rc_tag']],signals[pair['plate_tag']]
        assert rc>0 and st>0
        membrane.append(dict(**key,rc_tag=pair['rc_tag'],plate_tag=pair['plate_tag'],rc_kN_m=rc,plate_kN_m=st,
                             membrane_fraction=st/(rc+st)))
    trace.append(dict(**key,mode_Fy_kN=fy.tolist(),rho_id=root.name+'_'+state))
    rid=root.name+'_'+state
    if rid in correlations:assert np.allclose(correlations[rid],corr,rtol=1.e-12,atol=1e-13)
    else:correlations[rid]=corr.tolist()
    entries.append(dict(**key,cut_z_m=4,paired_cells=8,modes=96,raw_Fy_kN=shear/scale,scale=scale,
                        recovered_Fy_kN=shear,reported_family_Fy_kN=float(table[j]['Fy_kN']),
                        modal_balance_kN=float(residual),model_sha256=model,
                        modes_sha256=sha(modes),family_sha256=sha(tab),piers_sha256=sha(pier),
                        shells_sha256=sha(shell),index_sha256=sha(idx)))

entries=[];membrane=[];geometry=[];trace=[];correlations={}
for name in ('M0','M1','M5'):
    root=study/'Cases'/name
    built=read(study/'Build'/('Built'+name+'.json'))
    model=sha(root/'OpenSees_Complete_Model_Data_V118.json')
    assert model==built['model_sha256'] and sha(root/'OpenSees_Complete_Model_Config_V118.json')==built['config']
    tags,pairs,ghash=mesh(root)
    geometry.extend(dict(**r,gravity_sha256=ghash) for r in pairs)
    for state in ('ULS','SLS'):
        source,=(root/'05_MRSM/RUNS'/state).rglob('MRSM_Results_V132.json')
        result=read(source)
        for case in ('Y_E0','Y_Eminus','Y_Eplus'):
            assert result[case]['model_sha256']==model and result[case]['limit_state']==state
            check(root,state,case,result[case],tags,pairs,model)
        print(name,state,entries[-2]['recovered_Fy_kN'],membrane[-1]['membrane_fraction'],flush=True)
assert len(entries)==18 and len(membrane)==144 and len(geometry)==24
write('CentrePier.csv',entries)
write('Membrane.csv',membrane)
write('Geometry.csv',geometry)
import gzip
with gzip.open(here/'Proof/Y12Modes.json.gz','xt',encoding='utf8')as f:
    json.dump(dict(modes=trace,correlations=correlations),f,allow_nan=False,separators=(',',':'))
