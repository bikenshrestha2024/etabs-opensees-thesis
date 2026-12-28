"""Read current signed combinations. Solve only the isolated quarter frame. No publication to the study."""
import argparse, copy, csv, functools, hashlib, json, math, os, sys
from collections import Counter
from pathlib import Path
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
sys.path.insert(0,str(Path.cwd()))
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
def gather(root,layouts,prior,dest):
    sources=[]; parts={}
    for name in layouts:
        case=load_case(root/name)
        p=case.payload
        assert len(p['supports'])==76 and len(p['diaphragms'])==25
        for kind,count,dims in [('BEAM',3300,{(.55,1.)} if prior else {(.7,1.)}),('COLUMN',450,{(1.1,1.1),(1.25,1.25)} if prior else {(1.2,1.2)})]:
            rows=[r for r in p['frames'] if r['category']==kind]
            assert len(rows)==count and {(r['physical_width_m'],r['physical_depth_m']) for r in rows}==dims
        folders=rd.design_folders(case.root,case.model_sha256)
        assert Counter(k[:8] for k in folders)=={'ESM_ULS_':16,'MRSM_ULS':16,'ESM_SLS_':8,'MRSM_SLS':8,'ULS_GRAV':1},'Missing combinations'
        if prior:
            with Path('docs/validation/20261227_JOINTS_AND_PILOT/Reserve/Source.csv').open(encoding='utf-8-sig') as f:
                assert next(r['sha_model'] for r in csv.DictReader(f) if r['layout']==name)==case.model_sha256
        else:
            with Path(__file__).with_name('U700Gravity.csv').open(encoding='utf-8-sig') as f:
                assert next(r['model_sha256'] for r in csv.DictReader(f) if r['layout']==name)==case.model_sha256,'Wrong U700 model'
        actions,place,q=rd.gather(p,case.model_sha256,folders,frame_alone=case.root)
        assert len(actions.names)==41 and q['share']==.25 and q['columns']==450 and q['force_error_kN']<1e-7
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
        sources.append(dict(layout=name,model_sha256=case.model_sha256,files_sha256=digest.hexdigest(),gravity_kN=p['total_downward_load_kN'],
            folders=len(folders),groups=len(actions.names),quarter_x_kN=q['base_shear_kN']['X'],quarter_y_kN=q['base_shear_kN']['Y'],error_kN=q['force_error_kN']))
        print(name,sources[-1],flush=True)
        parts[name]=cm.Part(p,actions,place)
    save(dest/'Sources.csv',sources)
    return parts

def classify(parts,capped):
    for p in parts.values():
        raw=rd.brace_factors(p.payload,p.actions,p.place)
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
def resized(payload,width=700,size=1200,affected=(),cols=()):
    p=copy.deepcopy(payload)
    for r in p['frames']:
        if r['category']=='BEAM':
            r['physical_width_m']=width/1000 if str(r['object']) in affected else .7
        elif r['category']=='COLUMN':
            xy=tuple(p['nodes'][str(r['nodes'][0])][:2])
            r['physical_width_m']=r['physical_depth_m']=size/1000 if xy in cols else 1.2
    return p

def store(raw,name,b,c,j):
    assert len(b)>0 and (len(c),len(j))==(450,900) and len({r['beam']for r in b})==750
    assert len({i for r in b for i in r['segments']})==sum(len(r['segments']) for r in b)==3300
    assert all(.01<=r['steel_ratio']<=.04 for r in c)
    print(name,sum(bool(r['reason']) for r in b),sum(bool(r['reason']) for r in c),max(r['hoops']['stress_MPa'] for r in b),max(r['use'] for r in c),flush=True)
    (raw/(name+'.json')).write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')

def refine(p,a,m,b):
    """Avoid deep stacks where the pull imposes a minimum effective depth."""
    from unittest.mock import patch
    from collections import defaultdict
    groups=defaultdict(list)
    for row in b:groups[row['beam']].append(row)
    spans={s['beam']:s for s in rd.beam_zones(p,a.pulls)}
    assert len(spans)==len(groups)==750
    faces=rc.beam_faces
    for key,group in groups.items():
        if not any(r['reason']=='SECTION_TOO_SMALL_FOR_SHEAR' for r in group):continue
        w,D=group[0]['width_mm'],group[0]['depth_mm']
        def lower(r):
            return (1.05*max(r['V_analysis_kN'],r.get('V_brace_pull_kN',0))+1600*r['T_kNm']/w)*1000/(4*w)
        dmin=max(map(lower,group))
        if D-dmin<rd.COVER['BEAM']+rd.HOOP_ALLOWANCE+8:continue
        def limited(threshold):
            def menu(width,edge):
                return tuple(f for f in faces(width,edge) if rc.effective_depth(D,f,edge)>=threshold)
            return menu
        ends=max((lower(r) for r in group if r['zone']!='MIDDLE'),default=dmin)
        middle=max((lower(r) for r in group if r['zone']=='MIDDLE'),default=dmin)
        select=rc.select_beam_faces
        for low,mid in [(dmin,dmin),(ends,middle)]:
            def choose(*args,**kw):
                with patch.object(rc,'beam_faces',limited(low if kw['column_face'] else mid)):
                    return select(*args,**kw)
            try:
                with patch.object(rd,'beam_zones',lambda p,pulls:[spans[key]]),patch.object(rc,'beam_faces',limited(mid)),patch.object(rc,'select_beam_faces',choose):
                    revised=rd.design_beams(p,a,m)
            except (ValueError,StopIteration,IndexError):
                continue
            if not any(r['reason'] or r['use']>1 for r in revised):
                assert len(revised)==len(group) and [r['segments'] for r in revised]==[r['segments'] for r in group]
                groups[key]=revised
                break
    return [r for group in groups.values() for r in group]

def run(parts,dest,prior=False,extra=False):
    raw=dest/'Raw';raw.mkdir(exist_ok=True)
    assert rc.COLUMN_RATIOS==(.01,.04) and rc.BEAM_MAX_RATIO==.025 and rd.BRACE_NEIGHBOUR==2.75
    rd.MESH_MOMENT=rd.MESH_SHEAR=1.05
    p=next(iter(parts.values())).payload
    if prior:p=resized(p)
    for capped in ([False,True] if extra else [False]):
        a,m=classify(parts,capped)
        for v in [.517,.30]:
            share(a,v)
            b=rd.design_beams(p,a,m)
            c,j=rd.design_columns(p,a,m,b)
            store(raw,('Cap' if capped else 'Full')+str(round(v*1000)),b,c,j)
            if not capped and v==.517:
                store(raw,'Fe550',b,*rd.design_columns(p,a,m,b,column_fy=550.))
        if not capped:
            tuned=refine(p,a,m,b)
            store(raw,'Bars300',tuned,*rd.design_columns(p,a,m,tuned))
        if prior and not capped and extra:
            cols={(r['x_m'],r['y_m']) for r in c if r['reason']}
            affected={r['beam']for r in b if r['reason']}
            impossible={r['beam']for r in b if r['reason'] and (1.05*r['V_brace_pull_kN']+1.6*r['T_kNm']/.7)>2800}
            for w,size,keys in [(800,1350,affected),(850,1400,affected),(850,1400,impossible)]:
                q=resized(p,w,size,keys,cols)
                b=rd.design_beams(q,a,m)
                store(raw,f'Local{len(keys)}_{w}_{size}',b,*rd.design_columns(q,a,m,b))
            tuned=refine(q,a,m,b)
            store(raw,'BarsLocal20',tuned,*rd.design_columns(q,a,m,tuned))
    if len(parts)==7:assert len(b)==1786
    from report import report
    report(dest)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('study',type=Path)
    ap.add_argument('dest',type=Path)
    ap.add_argument('--prior',action='store_true',help='Reproduce frozen 235303 study with geometry-only substitutions')
    ap.add_argument('--extra',action='store_true',help='Also run capped comparison and prior-only local changes')
    ap.add_argument('--layouts',nargs='+',default=[f'M{i}' for i in range(7)])
    opt=ap.parse_args()
    assert len(set(opt.layouts))==len(opt.layouts) and all(k in [f'M{i}' for i in range(7)] for k in opt.layouts)
    opt.dest.mkdir(exist_ok=False,parents=True)
    run(gather(opt.study,opt.layouts,opt.prior,opt.dest),opt.dest,opt.prior,opt.extra)
