"""Read current signed combinations. Solve only the isolated quarter frame. Writes verified independent actions only under the isolated candidate study."""
import argparse, csv, hashlib, json, os, sys
from collections import Counter

from pathlib import Path
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
_repo=Path.cwd()
if len(sys.argv)>1 and Path(sys.argv[1]).resolve().name=='Taper17':
    _repo=Path(sys.argv[1]).resolve()/'Engine'
elif not (_repo/'components/nbc105/rc_section_design.py').is_file():
    _repo=Path(__file__).resolve().parents[2]/'kobe-y-drift-nltha-speed'
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    raise RuntimeError('Run from the project repository root')
sys.path.insert(0,str(_repo))
from components.nbc105 import reinforcement_design as rd
from components.nbc105 import linear_foundation_combinations as lin
from components.ui.opensees_studio_case import load_case
from components.model.support_case_contract import PROJECT_PRIMARY_32

def save(path,rows):
    if not rows:return
    with path.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
from components.nbc105 import frame_quarter as fq
import numpy as np

LAYOUTS=tuple(f'M{k}'for k in range(7))
BRACES=dict(zip(LAYOUTS,[0,20,0,56,36,112,72],strict=True))
HOSTS=dict(zip(LAYOUTS,[0,0,20,0,20,0,40],strict=True))

def quarter_file(dest,name,model_sha256,actions):
    labels=np.array(actions.names[25:])
    shape=(16,len(actions.frames),2,6)
    assert labels.shape==(16,) and len(set(labels))==16
    assert all(label.startswith('FRAME25_ULS_')for label in labels[:8])
    assert all(label.startswith('FRAME25_PD_ULS_')for label in labels[8:])
    assert actions.frame_g[25:].shape==actions.frame_e[25:].shape==shape
    assert np.isfinite(actions.frame_g[25:]).all() and np.isfinite(actions.frame_e[25:]).all()
    path=dest/(name+'_quarter.npz')
    tmp=path.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,model_sha256=model_sha256,case_names=labels,
                        frame_g=actions.frame_g[25:],frame_e=actions.frame_e[25:])
    with np.load(tmp,allow_pickle=False)as data:
        assert data['model_sha256'].item()==model_sha256 and np.array_equal(data['case_names'],labels)
        assert np.array_equal(data['frame_g'],actions.frame_g[25:])
        assert np.array_equal(data['frame_e'],actions.frame_e[25:])
    os.replace(tmp,path)
    return sha(path)

def verify_geometry(p,study,name):
    plates=[s for s in p['shells'] if s['properties'].get('steel_plate_m')]
    assert len(plates)==3200 and len(p['diaphragms'])==25
    for s in plates:
        z=min(p['nodes'][str(n)][2] for n in s['nodes'])
        target=.036 if study=='Depth650_4000' or z>=16 else (.055 if z<8 else .045)
        assert abs(s['properties']['steel_plate_m']-target)<1e-9
    assert Counter(f['category']for f in p['frames'])==Counter(BEAM=3300,COLUMN=450,BRACE=BRACES[name]+HOSTS[name])
    assert sum(f['category']=='BRACE' and 'round_m' not in f['properties'] for f in p['frames'])==HOSTS[name]
    assert all(f['physical_width_m']<=f['physical_depth_m']for f in p['frames'] if f['category']=='BEAM')

def gather(study,name,verify):
    dest=study/'Frame/Common/Inputs'
    path=dest/'Sources.csv'
    case=load_case(study/'Cases'/name)
    p=case.payload
    config_hash=sha(case.config_path)
    scope=json.loads(case.config_path.read_bytes())['member_scope']
    assert scope['layout']==name and scope['study']==study.name
    if study.name=='Taper17':
        assert _repo.resolve()==study/'Engine'
        built=json.loads((study/'Build'/('Built'+name+'.json')).read_bytes())
        assert built['model_sha256']==case.model_sha256 and built['config']==config_hash
    verify_geometry(p,study.name,name)
    folders=rd.design_folders(case.root,case.model_sha256)
    assert Counter(k[:8] for k in folders)=={'ESM_ULS_':16,'MRSM_ULS':16,'ESM_SLS_':8,'MRSM_SLS':8,'ULS_GRAV':1},'Missing combinations'
    expected=fq.saved_demands(folders,case.model_sha256)[1]
    digest=hashlib.sha256()
    for k,folder in sorted(folders.items()):
        files=[folder/(lin.MEMBER_ENVELOPES if k.startswith('MRSM') else lin.MEMBER_ACTIONS),folder/lin.WALL_ACTIONS]
        if k=='ULS_GRAVITY':files.append(folder/lin.CAPACITY_GRAVITY)
        files.append(next(z/lin.FOUNDATION_RECEIPT for z in (folder,folder.parent) if (z/lin.FOUNDATION_RECEIPT).is_file()))
        card=json.loads(files[-1].read_bytes())
        assert card['model_sha256']==case.model_sha256 and card['config_sha256']==config_hash
        assert set(card['physical_supports'])==set(PROJECT_PRIMARY_32)
        assert set(card['wall_mesh_points'])==set(map(int,p['supports']))-set(PROJECT_PRIMARY_32)
        assert card['coupling_beam_basis']=='TBI' and card['wall_concrete']=='BESIDE_PLATE'
        for file in files:digest.update(f'{k} {file.name} {sha(file)}\n'.encode())

    prior={}
    if path.exists():
        with path.open(encoding='utf-8-sig',newline='') as f:
            prior={x['layout']:x for x in csv.DictReader(f)}
    if verify:
        if name in prior:
            old=prior[name]
            assert old['model_sha256']==case.model_sha256 and old['config_sha256']==config_hash
            assert old['files_sha256']==digest.hexdigest()
            assert old['quarter_sha256']==sha(dest/(name+'_quarter.npz'))
            assert all(abs(float(old['quarter_'+a.lower()+'_kN'])-expected[a])<1e-6 for a in 'XY')
            with np.load(dest/(name+'_quarter.npz'),allow_pickle=False) as archive:
                assert archive['model_sha256'].item()==case.model_sha256
                assert archive['frame_e'].shape[0]==16 and np.isfinite(archive['frame_e']).all()
            print(name,'Source and quarter hashes verified',expected,flush=True)
        else:
            print(name,'Source verified only, quarter archive absent',expected,flush=True)
        return
    actions=rd.Actions(folders)
    place=rd.member_places(p,actions)
    q=fq.design_cases(case.root,p,case.model_sha256,folders,actions,place)
    assert q['base_shear_kN']==expected
    dest.mkdir(parents=True,exist_ok=True)
    assert len(actions.names)==41 and q['share']==.25 and q['columns']==450 and q['spans']==500
    # Normalize by the smaller target shear so the check bounds either axis.
    ratio=q['force_error_kN']/min(q['base_shear_kN'].values())
    assert 0<=ratio<=1e-10 and q['force_error_kN']<=1.e-6,q
    quarter_sha256=quarter_file(dest,name,case.model_sha256,actions)
    prior[name]=dict(layout=name,model_sha256=case.model_sha256,config_sha256=config_hash,quarter_sha256=quarter_sha256,chs_count=BRACES[name],omitted_damper_hosts=HOSTS[name],files_sha256=digest.hexdigest(),seismic_before_exclusion_kN=p['total_downward_load_kN'],
        folders=len(folders),groups=len(actions.names),quarter_x_kN=q['base_shear_kN']['X'],quarter_y_kN=q['base_shear_kN']['Y'],
        error_kN=q['force_error_kN'],relative_error_bound=ratio,old_absolute_check=q['force_error_kN']<1.e-7)

    temp=path.with_suffix('.tmp.csv')
    save(temp,[prior[x] for x in sorted(prior)])
    os.replace(temp,path)
    print(name,prior[name],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study',type=Path)
    parser.add_argument('layouts',nargs='+',choices=LAYOUTS)
    parser.add_argument('--verify',action='store_true',help='Only verify inputs and any existing archive without solving')
    args=parser.parse_args()
    study=args.study.resolve()
    if not __debug__ or (study.name!='Taper17' and not (args.verify and study.name=='Depth650_4000')):
        raise ValueError('Use normal Python without -O. Writes restricted to Taper17.')
    for name in args.layouts:
        gather(study,name,args.verify)
