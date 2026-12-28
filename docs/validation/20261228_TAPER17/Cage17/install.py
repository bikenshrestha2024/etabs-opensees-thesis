"""Offline fibre-input check for Taper17. No OpenSees, no writes to case folders.
From repository root: python -B ../outputs/Cage17/install.py <study> [M0 ... M6].
The four input schedules are geometry only. New force checks are separate.
"""
import csv, gzip, hashlib, json, math, os, sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var]='1'
out=Path(__file__).resolve().parent
roots=[Path(os.environ.get('CAGE17_REPO','.')).resolve(), *out.parents,out.parents[1]/'kobe-y-drift-nltha-speed']
repo=next((p for p in roots if (p/'docs/validation/20261227_DEPTH650_4000/ResearchBasis.json').is_file() and (p/'REPORTS/INDEX.csv').is_file()),None)
if repo is None:
    raise RuntimeError('Run from the project repository root or set CAGE17_REPO')
# The staging engine has no Material_Catalog. Use the project readers and
# material laws, never its builder nor its nominal model adoption routines.
sys.path.insert(0,str(repo))
from components.nonlinear_time_history import depth650_sections as dp, designed_reinforcement as dr, wall_steel_plates as wp
from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
from components.nbc105 import reinforcement_design as rd, rc_section_design as rc
nom=repo/'docs/validation/20261227_DEPTH650_4000'
rep=repo/'REPORTS'
report=rep/'STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'
def need(cond,msg):
    if not cond:
        raise ValueError(msg)
def sha(p):
    with p.open('rb') as s:
        return hashlib.file_digest(s,'sha256').hexdigest()
def read(p):
    return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig') as s:
        return list(csv.DictReader(s))
def write(p,r):
    p.parent.mkdir(exist_ok=True,parents=True)
    r=list(r)
    with p.open('w',encoding='utf-8',newline='') as s:
        w=csv.DictWriter(s,list(dict.fromkeys(k for x in r for k in x)))
        w.writeheader()
        w.writerows(r)
def keep(r,fields):
    return {k:r[k] for k in fields.split()}
def data(case):
    return case/'OpenSees_Complete_Model_Data_V118.json'
def config(case):
    return case/'OpenSees_Complete_Model_Config_V118.json'
def original():
    basis=read(nom/'ResearchBasis.json')
    frame=nom/'Frame/Nominal/DirectPull'
    wall=nom/'MemberChecks/Common.json'
    need(basis['selection']=='Nominal/DirectPull' and basis['adjacent_RC_factor']==1.,'Frame schedule basis')
    need(sha(frame/'Recheck.json')==basis['section_schedule_sha256'] and sha(frame/'EnvelopeLinks.csv')==basis['links_sha256']
         and sha(wall)==basis['member_schedule_sha256'],'Schedule source mismatch')
    b,c,_=read(frame/'Recheck.json')
    dp._assign_links(b,rows(frame/'EnvelopeLinks.csv'))
    w=read(wall)
    need(w['steel_fy_MPa']==550 and not w['approved'],'Reinforcement basis')
    return dict(beams=b,columns=c,cover_mm=rd.COVER,walls=w['walls'],coupling_beams=w['coupling_beams'])

def gettables():
    index={r['file']:r['sha256'] for r in rows(rep/'INDEX.csv')}
    def table(key):
        path=report/key
        need(sha(path)==index[path.relative_to(rep).as_posix()],key+' digest')
        return rows(path)
    beam={(v['beam'],v['zone']):v for v in table('LOMA_YX_REVIEW/Beam_bars.csv')}
    col={v['column']:v for v in table('SECTION_RECHECK/Static_columns.csv')}
    cages=defaultdict(list)
    coords=nom/'Frame/Nominal/DirectPull/ColumnCoordinates.csv'
    need(sha(coords)=='f2556f0d4aae77b8e44c373fdc714b004b0ed00a702d3123987468d36438882f','Cage coordinates')
    for row in rows(coords):
        cages[row['cage']].append(tuple(float(row[k]) for k in ('x_mm','y_mm','diameter_mm')))
    need((len(beam),len(col),list(map(lambda k:len(cages[k]),'ABCD')))==(48,450,[20,28,48,56]),'Schedules')
    return beam,col,cages
def revised(source):
    bm,cm,cages=gettables()
    beams=[]
    changed=0
    for old in source['beams']:
        r=keep(old,'beam zone width_mm depth_mm segments z_m inward_mm fck_MPa longitudinal_fy_MPa side top bottom top_outer bottom_outer top_extra_mm bottom_extra_mm top_effective_mm bottom_effective_mm span_m clear_m sway_length_m Mr_hogging_kNm Mr_sagging_kNm')
        if 'apex_node' in old:
            r['apex_node']=old['apex_node']
        r['hoops']=keep(old['hoops'],'legs hoop_mm spacing_mm')
        v=bm.pop((r['beam'],r['zone']),None)
        if v:
            label='/'.join(f'{n}Ø{d:g}' for n,d,_ in (r['top'],r['bottom']))
            need(label==v['installed'] and all(float(v[k])==r[k] for k in ('width_mm','depth_mm','inward_mm')),('beam',v['beam']))
            changed+=int(label!=v['trial'])
            for k,bars in zip(('top','bottom'),v['trial'].split('/'),strict=True):
                n,d=map(int,bars.split('Ø'))
                need(r[k][1:]==[d,1] and n>=r[k][0],('beam change',v['beam'],k))
                r[k]=[n,d,1]
                r[k+'_outer']=n
            h=r['hoops']
            need((h['legs'],h['hoop_mm'],h['spacing_mm'])==tuple(float(v[k]) for k in ('links_n','links_dia','pitch')),('links',v['beam']))
            top,bot=rc.Face(*r['top']),rc.Face(*r['bottom'])
            for key,a,b in [('hogging',top,bot),('sagging',bot,top)]:
                curve=rc.beam_curve(r['width_mm'],r['depth_mm'],a,b,25+rd.HOOP_ALLOWANCE+r['inward_mm'],45.,550.)
                r[f'Mr_{key}_kNm']=float(rc.moment_capacity(curve,0.))
                need(math.isclose(float(v['trial_'+key[:3]]),r[f'Mr_{key}_kNm']),'changed beam moment')
        beams.append(r)
    columns=[]
    for old in source['columns']:
        r=keep(old,'column size_mm x_m y_m z_m segment storey fck_MPa longitudinal_fy_MPa')
        v=cm.pop(r['column'])
        key=v['trial']
        pts=cages[key]
        steel=sum(rc.bar_area(d) for x,y,d in pts)
        need(v['installed']==old['cage'] and int(v['storey'])==r['storey'] and all(math.isclose(float(v[k]),r[k]) for k in ('x_m','y_m')) and math.isclose(float(v['bottom_z_m']),r['z_m']),'column identity')
        need(steel/1300**2<=.044 and math.isclose(steel/1300**2*100,float(v['rho_pct'])),'column ratio')
        h=dict(legs=int(v['legs']),hoop_mm=float(v['tie_dia_mm']),link_mm=float(v['link_span_mm']),spacing_mm=float(v['pitch_mm']),middle_spacing_mm=float(v['pitch_mm']),confined_length_mm=float(v['lo_mm']),clear_mm=float(v['clear_mm']))
        r.update(cage=key,section_bar_centres_mm=pts,bars=len(pts),bars_per_side=h['legs'],n36=int(v['n36']),n40=int(v['n40']),largest_bar_mm=max(p[2] for p in pts),steel_mm2=steel,steel_ratio=steel/1300**2,hoops=h)
        columns.append(r)
    need(not bm and not cm and changed==22 and len(columns)==450 and len(beams)==1778,'revision count')
    return beams,columns
def mapped(q,digest,old):
    geom=node_derived_pier_layout(q,digest)
    plates=wp.of_piers(q,digest)
    walls={r['pier']:keep(r,'pier stack z_m length_mm thickness_mm fck_MPa web_bars web_ratio horizontal_bars horizontal_ratio end_bars end_hoops end_ratio end_zone_mm') for r in old['walls']}
    headers={r['beam']:keep(r,'beam depth_m thickness_m span_m z_m floor fck_MPa diagonal_angle_deg diagonal_bar_pitch_mm diagonal_bars diagonal_cage_mm diagonal_columns diagonal_hoops_mm diagonal_provided_mm2 design_strength_kN') for r in old['coupling_beams']}
    need(len(walls)==len(geom['piers'])==225 and len(headers)==len(geom['openings'])==100,'wall coverage')
    shellset=set()
    for p in geom['piers']:
        key=p['id']
        r=walls[key]
        t,share=plates[key]
        z=p['z_min_m']
        need(t==(55 if z<8 else 45 if z<16 else 36) and math.isclose(z,r['z_m'],abs_tol=1e-6),'plate by elevation')
        r.update(plate_mm=t,plate_share=share,net_mm=600-t)
        need(r['thickness_mm']==600 and r['fck_MPa']==45,'wall section')
        for i in p['source_shell_indices']:
            prop=q['shells'][i]['properties']
            need(i not in shellset and prop['thickness']==.6 and math.isclose(prop[wp.PROPERTY]*1000,t),'plate shell')
            shellset.add(i)
    need(len(shellset)==3200 and shellset=={i for i,s in enumerate(q['shells']) if s['properties'].get(wp.PROPERTY)},'extraneous plate')
    objects=set()
    for o in geom['openings']:
        r=headers[o['id']]
        obj,={str(q['shells'][i]['object']) for i in o['header_shell_indices']}
        n,d=r['diagonal_bars']
        angle=math.radians(r['diagonal_angle_deg'])
        need(obj not in objects and (o['width_m'],r['span_m'],r['depth_m'],r['thickness_m'],r['fck_MPa'])==(2,2,1.5,.6,45),'header geometry')
        need(math.isclose(n*rc.bar_area(d),r['diagonal_provided_mm2']) and math.isclose(1.74*n*rc.bar_area(d)*.55*math.sin(angle),r['design_strength_kN']),'header strength')
        objects.add(obj)
    return list(walls.values()),list(headers.values())
class Capture:
    """Dry-run section commands. No elements, loading or solver."""
    def __init__(self):
        self.commands=Counter()
    def __getattr__(self,name):
        if name not in ('uniaxialMaterial','nDMaterial','section','fiber','patch'):
            raise AttributeError(name)
        def record(*args):
            self.commands[name]+=1
        return record
def install(study,m):
    case=study/'Cases'/m
    dest=out/m
    expected=next(r for r in rows(nom/'Build/InstalledDesigns.csv') if r['layout']==m)
    old=original()
    q=read(data(case))
    digest=sha(data(case))
    cfg=read(config(case))
    need(digest!=expected['model_sha256'] and q['config_sha256']==sha(config(case)) and cfg['outrigger_layout']['variant']==m,'Model identity')
    need(cfg['storey_heights_mm']==[3800 if i in (13,25) else 4000 for i in range(1,26)],'Storey heights')
    built=read(study/'Build'/f'Built{m}.json')
    need(built['model_sha256']==digest and built['config']==q['config_sha256'] and built['layout']==m and built['parent']==expected['model_sha256'],'Stale Taper17 build')
    beams,columns=revised(old)
    dp._validate_frames(q,beams,columns)
    walls,headers=mapped(q,digest,old)
    detail=dict(approved=False,scope='Isolated tapered candidate. Section inputs only. Static and nonlinear checks required.',layout=m,
                model_sha256=digest,config_sha256=sha(config(case)),reference_design_sha256=expected['design_sha256'],
                cover_mm=old['cover_mm'],steel_fy_MPa=550.,beams=beams,columns=columns,walls=walls,coupling_beams=headers)
    model=dr.DesignedModel(Capture(),detail,confine_all_ends=True)
    with patch.object(dr,'beam_section',dp._beam),patch.object(dr,'column_section',dp._column),patch.object(rd,'FY',550.):
        tags=model.frames(q)
        panels=model.walls(q,digest)
    need(len(tags)==3750 and len(panels)==3200 and all(a!=b for a,b in panels.values()) and all(model.frame_cores.values()),'confinement')
    need(Counter(round(1000*v) for v in model.plates.values())=={55:256,45:256,36:2688},'Mapped plate count')
    for row in model.rows:
        if row['kind']!='WALL_WEB':
            need(row['fcc_MPa']>36 and row['eps_cu']>row['eps_cc']>0,'Confined material record')
    share=Counter(r['cage'] for r in columns)
    dest.mkdir(exist_ok=True,parents=True)
    file=dest/'CandidateSections.json.gz'
    file.write_bytes(gzip.compress(json.dumps(detail,separators=(',',':'),allow_nan=False).encode(),compresslevel=5,mtime=0))
    write(dest/'Confinement.csv',model.rows)
    summary=dict(layout=m,model_sha256=digest,config_sha256=detail['config_sha256'],section_sha256=sha(file),
        beam_zones=len(beams),beam_zones_revised=22,columns=len(columns),**dict(sorted(share.items())),max_rho_pct=max(r['steel_ratio'] for r in columns)*100,
        piers=len(walls),pier_shells=len(panels),coupling_beams=len(headers),added_end_hoops=model.added_ends,frame_segments=len(tags),
        distinct_fibres=len(model.sections),distinct_panels=len(model.panels),nonlinear_analysis='not run',approved=False)
    write(dest/'Sections.csv',[summary])
    return summary
if __name__=='__main__':
    study=Path(sys.argv[1]).resolve()
    wanted=sys.argv[2:] or [f'M{i}' for i in range(7)]
    allrows=[]
    for m in wanted:
        summary=install(study,m)
        allrows.append(summary)
        print(m,summary['section_sha256'],flush=True)
    if set(wanted)=={f'M{i}' for i in range(7)}:
        write(out/'Sections.csv',allrows)
