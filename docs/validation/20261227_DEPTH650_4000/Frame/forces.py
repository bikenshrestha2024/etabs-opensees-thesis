"""Read current signed combinations. Solve only the isolated quarter frame. No publication to the study."""
import argparse, csv, functools, hashlib, json, math, os, sys
from collections import Counter
from levels import LEVELS,H,HM,floor_number
from pathlib import Path
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
_repo=Path.cwd()
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    _repo=Path(__file__).resolve().parents[3]/'kobe-y-drift-nltha-speed'
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    raise RuntimeError('Run from the project repository root')
sys.path.insert(0,str(_repo))
from components.nbc105 import common_design as cm, reinforcement_design as rd, rc_section_design as rc
from components.nbc105 import linear_foundation_combinations as lin
from components.ui.opensees_studio_case import load_case
from components.model.support_case_contract import PROJECT_PRIMARY_32

def save(path,rows):
    if not rows:return
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
from components.model.damper_hosts import trial_hosts

LAYOUTS=tuple(f'M{k}'for k in range(7))
BRACES=dict(zip(LAYOUTS,[0,20,0,56,36,112,72],strict=True))
HOSTS=dict(zip(LAYOUTS,[0,0,20,0,20,0,40],strict=True))

def scope(cfg,layout):
    m=cfg['member_scope']
    assert (m['study'],m['layout'])==('Depth650_4000',layout)
    assert m['hardware_mass'] is False and 'connection_weights' not in cfg
    assert cfg['outrigger_layout']['variant']==layout
    assert cfg['outrigger_layout']['damped']==bool(HOSTS[layout])

def checked_places(p,place,hosts):
    expected={i for i,f in enumerate(p['frames'])if str(f['object'])not in hosts}
    assert set(place)==expected and len(expected)==len(p['frames'])-len(hosts)
    assert set(place.values())==set(range(len(expected)))

def register(study,layout):
    with (study.parent/'Build'/'SourceWeights.csv').open(encoding='utf-8-sig')as stream:
        record,=[r for r in csv.DictReader(stream)if r['layout']==layout]
    assert record['layout']==layout
    assert int(record['plated_piers'])==225
    assert abs(float(record['dead_kN'])+float(record['live_kN'])-float(record['full_D_L_kN']))<1.e-6
    return record

@functools.lru_cache(None)
def width_map():
    project=Path(__file__).resolve().parents[1]
    data=json.loads((project/'ScreenWidths.json').read_bytes())
    if (project/'Widths.json').is_file():assert data==json.loads((project/'Widths.json').read_bytes())
    assert len(data)==750 and set(data.values())<=set(range(650,1101,50))
    return data

@functools.lru_cache(None)
def depth_map():
    project=Path(__file__).resolve().parents[1]
    data=json.loads((project/'Depths.json').read_bytes())
    assert data.keys()==width_map().keys() and set(data.values())=={1050,1150}
    assert all(width_map()[k]<=v for k,v in data.items())
    return data

def receipt(study,layout,p,model_sha256):
    assert (study.parent.name,study.name)==('Depth650_4000','Cases')
    path=study/layout/'OpenSees_Complete_Model_Config_V118.json'
    cfg=json.loads(path.read_bytes())
    scope(cfg,layout)
    assert cfg['height_study']['clear_under_beam_m']==2.95 and cfg['height_study']['clear_under_header_m']==2.30 and cfg['height_study']['clear_under_deep_beam_m']==2.65
    assert cfg['height_study']['storey_heights_mm']==cfg['storey_heights_mm']==[H(i) for i in range(1,26)]
    assert cfg['roof_trial']['reinforcement_trial_MPa']==550
    assert cfg['core_trial']['resize']['beam_m']==[.65,1.05] and cfg['core_trial']['storey_height_m']==4.00
    assert cfg['beam_widths_mm']==width_map() and cfg['beam_depths_mm']==depth_map()
    assert p['config_sha256']==sha(path)
    assert sha(study/layout/'OpenSees_Complete_Model_Data_V118.json')==model_sha256
    assert cfg['height_study']['parent']!=model_sha256
    hosts=set(trial_hosts(study/layout,model_sha256,p['config_sha256'],cfg))
    assert len(hosts)==HOSTS[layout]
    geometry(p,layout,hosts)
    return sha(path)

def quarter_file(dest,name,model_sha256,actions):
    labels=np.array(actions.names[25:])
    shape=(16,len(actions.frames),2,6)
    assert labels.shape==(16,) and len(set(labels))==16
    assert all(label.startswith('FRAME25_ULS_')for label in labels[:8])
    assert all(label.startswith('FRAME25_PD_ULS_')for label in labels[8:])
    assert actions.frame_g[25:].shape==actions.frame_e[25:].shape==shape
    assert np.isfinite(actions.frame_g[25:]).all() and np.isfinite(actions.frame_e[25:]).all()
    path=dest/(name+'_quarter.npz')
    np.savez_compressed(path,model_sha256=model_sha256,case_names=labels,
                        frame_g=actions.frame_g[25:],frame_e=actions.frame_e[25:])
    with np.load(path,allow_pickle=False)as data:
        assert data['model_sha256'].item()==model_sha256 and np.array_equal(data['case_names'],labels)
        assert np.array_equal(data['frame_g'],actions.frame_g[25:])
        assert np.array_equal(data['frame_e'],actions.frame_e[25:])
    return sha(path)

def gather(root,layouts,dest):
    sources=[]; parts={}
    dest.mkdir(parents=True,exist_ok=True)
    for name in layouts:
        case=load_case(root/name)
        p=case.payload
        assert len(p['diaphragms'])==25 and set(p['unfactored_patterns']).issuperset({'Live','Roof Live'})
        dims={(v/1000.,depth_map()[k]/1000.)for k,v in width_map().items()}
        config_hash=receipt(root,name,p,case.model_sha256)
        for kind,count,dims in [('BEAM',3300,dims),('COLUMN',450,{(1.3,1.3)})]:
            rows=[r for r in p['frames'] if r['category']==kind]
            assert len(rows)==count and {(r['physical_width_m'],r['physical_depth_m']) for r in rows}==dims
        folders=rd.design_folders(case.root,case.model_sha256)
        assert Counter(k[:8] for k in folders)=={'ESM_ULS_':16,'MRSM_ULS':16,'ESM_SLS_':8,'MRSM_SLS':8,'ULS_GRAV':1},'Missing combinations'
        assert register(root,name)['model_sha256']==case.model_sha256
        hosts=set(trial_hosts(case.root,case.model_sha256,config_hash,json.loads(case.config_path.read_bytes())))
        actions,place,q=rd.gather(p,case.model_sha256,folders,frame_alone=case.root)
        checked_places(p,place,hosts)
        assert len(actions.names)==41 and q['share']==.25 and q['columns']==450 and q['spans']==500
        # Normalize by the smaller target shear so the check bounds either axis.
        ratio=q['force_error_kN']/min(q['base_shear_kN'].values())
        assert 0<=ratio<=1e-10 and q['force_error_kN']<=1.e-6,q
        quarter_sha256=quarter_file(dest,name,case.model_sha256,actions)
        digest=hashlib.sha256()
        for k,folder in sorted(folders.items()):
            files=[folder/(lin.MEMBER_ENVELOPES if k.startswith('MRSM') else lin.MEMBER_ACTIONS),folder/lin.WALL_ACTIONS]
            if k=='ULS_GRAVITY':files.append(folder/lin.CAPACITY_GRAVITY)
            files.append(next(z/lin.FOUNDATION_RECEIPT for z in (folder,folder.parent) if (z/lin.FOUNDATION_RECEIPT).is_file()))
            card=json.loads(files[-1].read_bytes())
            assert card['model_sha256']==case.model_sha256
            assert set(card['physical_supports'])==set(PROJECT_PRIMARY_32)
            assert set(card['wall_mesh_points'])==set(map(int,p['supports']))-set(PROJECT_PRIMARY_32)
            assert card['coupling_beam_basis']=='TBI' and card['wall_concrete']=='BESIDE_PLATE'
            for path in files:digest.update(f'{k} {path.name} {sha(path)}\n'.encode())
        sources.append(dict(layout=name,model_sha256=case.model_sha256,config_sha256=config_hash,quarter_sha256=quarter_sha256,chs_count=BRACES[name],omitted_damper_hosts=HOSTS[name],files_sha256=digest.hexdigest(),seismic_before_exclusion_kN=p['total_downward_load_kN'],
            folders=len(folders),groups=len(actions.names),quarter_x_kN=q['base_shear_kN']['X'],quarter_y_kN=q['base_shear_kN']['Y'],
            error_kN=q['force_error_kN'],relative_error_bound=ratio,old_absolute_check=q['force_error_kN']<1.e-7))
        print(name,sources[-1],flush=True)
        # Retain only geometry after validating all source receipts.
        pieces={k:p[k]for k in ('nodes','frames','shells','supports')}
        parts[name]=cm.Part(pieces,actions,place)
    save(dest/'Sources.csv',sources)
    return parts

def classify(parts,capped):
    for p in parts.values():
        raw=rd.brace_factors(p.payload,p.actions,p.place) if capped is not None else {}
        p.actions.adjacent=raw if capped else {k:rd.BRACE_NEIGHBOUR for k in raw}
    a,m=cm.combine(parts)
    native=a.bending_sets
    @functools.lru_cache(None)
    def cache(i,c,at,f):return native(i,list(c),at=at,factor=f)
    a.bending_sets=lambda i,c,at=None,factor=None:cache(i,tuple(c),at,factor)
    return a,m

def share(a,v):
    rd.BUCKLED_SHARE=v
    a.pulls={}
    for part in a.parts:
        for k,pull in rd.brace_pulls(part.payload,part.place).items():
            a.pulls[k]=max(pull,a.pulls.get(k,0))


import numpy as np
def demands(p,a,m):
    all_beams=[]
    directions={}
    for panel in p["shells"]:
        if panel["category"]!="SHEAR WALL":continue
        for i in panel["nodes"]:
            for j in panel["nodes"]:
                if i==j:continue
                x,y,z=p["nodes"][str(i)]
                a1,b1,c1=p["nodes"][str(j)]
                if z==c1:
                    assert (abs(x-a1)<1.e-6)!=(abs(y-b1)<1.e-6)
                    directions.setdefault(i,set()).add(int(abs(x-a1)<1.e-6))
    for s in rd.beam_zones(p,a.pulls):
        ix=s['segments']
        n1=p['frames'][ix[0]]['nodes'][0]
        n2=p['frames'][ix[-1]]['nodes'][1]
        coord=[p['nodes'][str(i)] for i in (n1,n2)]
        t=[m[i] for i in ix]
        clear=6.-sum(s['half_width_m'])
        assert s['end_m']-s['start_m']==6.
        wall=next((tuple(xy[:2]) for xy,h in zip(coord,s['half_width_m']) if h==0.),None)
        corner=wall in {(x,y)for x in (6.,18.) for y in (6.,12.)}
        axis=int(np.argmax(np.abs(p['frames'][ix[0]]['basis'][0][:2])))
        if wall is not None:
            wn=n1 if not s["half_width_m"][0]else n2
            assert directions[wn]=={0,1} and abs(clear-5.35)<1.e-8
        simple=[g[:,:,2]-(g[-1,1,4]-g[0,0,4])/6 for g in a.gravity_shear(t)]
        q=dict(beam=s['beam'],depth=depth_map()[s['beam']],axis=axis,nodes=[n1,n2],xy=[v[:2]for v in coord],z=coord[0][2],clear=clear,corner=corner,
               L=5.05 if wall is not None else clear,zone={})
        pull=0
        if 'apex_m' in s:
            l=s['apex_m']-s['start_m']-s['half_width_m'][0]
            r=clear-l
            force=a.pulls[s['apex_node']]
            base=max(float(np.abs(v).max()) for v in simple)
            pull=force*max(l,r)/clear+base
            q.update(apex=s['apex_node'],left=l,right=r,need=force*l*r/clear+base*clear**2/24,force=force)
        for zone in dict.fromkeys(s['zones']):
            rows=[k for k,v in enumerate(s['zones'])if v==zone]
            indices=[t[k] for k in rows]
            actions,cases=rd.zone_actions(p,a,m,s,zone)
            assert np.abs(actions[:,0]).max()<1.e-9
            hog=actions[:,1]*1.05
            width=width_map()[s['beam']]
            twist=rc.torsion_moment(actions[:,2],width,q['depth'])
            demand=np.abs(a.frame_g[:,indices])+np.abs(a.frame_e[:,indices])
            v=float(demand[...,2].max())
            torque=float(demand[...,3].max())
            q['zone'][zone]=dict(width=width,A=float(np.max(hog+twist)),B=float(np.max(twist-hog)),
                  hog_case=a.names[cases[np.argmax(hog+twist)]],sag_case=a.names[cases[np.argmax(twist-hog)]],
                  V=v,T=torque,pull=pull,gravity=max(float(np.abs(g[rows]).max())for g in simple))
        assert 4*q['depth']<=1000*q['L']
        all_beams.append(q)
    assert len(all_beams)==750 and sum(len(q['zone']) for q in all_beams)==sum(len(set(s['zones'])) for s in rd.beam_zones(p,a.pulls))
    assert sum(q['corner'] for q in all_beams)==200
    assert sum(q['L']==5.05 for q in all_beams)==250
    return all_beams

def geometry(p,layout,hosts=()):
    """Reject stale storeys, sections, brace geometry and category mismatches."""
    assert __debug__
    np.testing.assert_allclose(sorted(g['master_xyz'][2] for g in p['diaphragms']),LEVELS[1:],rtol=0,atol=1.e-6)
    assert Counter(f['category']for f in p['frames'])==Counter(BEAM=3300,COLUMN=450,BRACE=BRACES[layout]+HOSTS[layout])
    assert {str(f["object"])for f in p["frames"] if f["category"]=="BRACE" and "round_m" not in f["properties"]}==set(hosts) and len(hosts)==HOSTS[layout]
    lengths=set()
    for member in p['frames']:
        typ=member['category']
        a,b=(np.array(p['nodes'][str(k)],float) for k in member['nodes'])
        dx,dy,dz=b-a
        dh=HM(floor_number(max(a[2],b[2])))
        length=float(np.linalg.norm(b-a))
        assert math.isclose(length,member['length'],abs_tol=1.e-6)
        assert np.allclose(member['basis'][0],(b-a)/length,rtol=0,atol=1.e-6)
        prop=member['properties']
        if typ=='BRACE' and str(member['object'])in hosts:
            # Source handle for an FVD bay. No elastic stiffness is allowed.
            assert math.isclose(abs(dz),dh,abs_tol=1.e-6) and math.isclose(math.hypot(dx,dy),6.,abs_tol=1.e-6)
            continue
        if typ=='BRACE':
            assert math.isclose(abs(dz),dh,abs_tol=1.e-6) and math.isclose(math.hypot(dx,dy),3.,abs_tol=1.e-6)
            lengths.add(round(length,8))
            assert np.allclose(prop['round_m'],[.4064,.020],atol=1.e-8)
            assert math.isclose(prop['A'],math.pi*(.4064-.020)*.020,abs_tol=1.e-8)
            continue
        width,depth=(width_map()[str(member['object'])]/1000.,depth_map()[str(member['object'])]/1000.)if typ=='BEAM' else (1.3,1.3)
        assert (member['physical_width_m'],member['physical_depth_m'])==(width,depth)
        assert rd._grade(prop['E'])==45
        assert math.isclose(prop['A'],width*depth,abs_tol=1.e-8)
        assert math.isclose(prop['Iy'],width*depth**3/12,abs_tol=1.e-8)
        assert math.isclose(prop['Iz'],depth*width**3/12,abs_tol=1.e-8)
        assert math.isclose(dz,0. if typ=='BEAM' else dh,abs_tol=1.e-6)
    assert len(rd.beam_zones(p))==750
    return dict(layout=layout,stories=25,roof_m=LEVELS[-1],height_m='3.8 4.0',ordinary_clear_m=2.95,
                width_mm=' '.join(str(i)for i in sorted(set(width_map().values()))),depth_mm='1050 1150',column_mm=1300,brace_count=BRACES[layout],
                brace_work_point_m=' '.join(map(str,sorted(lengths))),
                hardware_mass=False,omitted_damper_hosts=HOSTS[layout],status='GEOMETRY_ONLY')


def inputs(study,names):
    rows=[]
    for name in names:
        record=register(study,name)
        d=study/name/'OpenSees_Complete_Model_Data_V118.json'
        p=json.loads(d.read_bytes())
        digest=sha(d)
        assert record['model_sha256']==digest
        config=receipt(study,name,p,digest)
        assert abs(float(record['level25_roof_kN'])-720)<1.e-6 and float(record['level25_other_kN'])==0
        assert abs(float(record['live_kN'])-46800)<1.e-6
        assert abs(p['total_downward_load_kN']-float(record['model_D_03L_kN']))<1.e-6
        hosts=set(trial_hosts(study/name,digest,config,json.loads((study/name/'OpenSees_Complete_Model_Config_V118.json').read_bytes())))
        rows.append(dict(**geometry(p,name,hosts),model_sha256=digest,config_sha256=config,
                         gravity_kN=record['full_D_L_kN'],active_seismic_kN=record['active_Table5_kN']))
    return rows
