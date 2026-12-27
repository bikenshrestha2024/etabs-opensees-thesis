"""Corrected receiver study, U800 widths and M0-M6. [REF Plate/README.md]"""
import sys
sys.dont_write_bytecode=True
import wall, path, bearing, panel, hooks, check, continuous, slip, openings, segments
from wall import here, read, save, need, sha, register, json, np, detail, radians, sin, cos, tan, area, defaultdict
from math import isclose
from collections import Counter
from pathlib import Path
width=int(wall.root.name[1:])

def tables(name,folder=here):
    return read(folder/(name+'.csv'))

def verify_grid():
    masses={r['pier']:r for r in tables('Mass')}
    grid={r['pier']:r for r in tables('Grid')}
    need(len(masses)==225 and set(grid)==set(masses),'panel count')
    total=0
    unit=(area(19)*150+area(32)*10)*1.e-9*(7.85*9.81-24.992618)
    records=[]
    for key,r in masses.items():
        w,k=int(r['width_mm']),int(r['floor'])
        stations=() if w==6000 else ((0,w) if w==4000 else ((w,) if key.endswith('X6-8') else (0,)))
        h,_,_,g=path.station_masks(k,w,stations)
        ref=grid[key]
        for old,new in zip(('minus','plus','x_mm','z_mm'),('minus_face','plus_face','x_candidates_mm','z_candidates_mm')):
            need(ref[old]==g[new],'mask discrepancy '+key)
        need(h==int(r['height_mm']) and g['shanks']==int(r['shanks']) and isclose(float(r['net_kN']),unit*g['shanks']),'mass discrepancy')
        total+=g['shanks']
        records.append(dict(pier=key,floor=k,width_mm=w,height_mm=h,**g))
    need(total==217000,'stud count')
    for file in ('NodeMass','ShellMass'):
        by=Counter()
        for r in tables(file):
            by[r['pier']]+=float(r['net_kN'])
        need(set(by)==set(masses) and all(isclose(by[k],float(v['net_kN']))for k,v in masses.items()),file)
    save('GridAudit',records)
    print('Verified two masks per pier, 217000 studs and load sums.',flush=True)

def guard():
    reg=register()
    mass=tables('Mass')
    studs=[[r['pier'],int(r['node']),float(r['net_kN'])] for r in tables('NodeMass')]
    forces=sum(float(r['net_kN'])for r in mass)
    need(len(studs)==2550 and isclose(sum(r[2]for r in studs),forces),'stud actions')
    ledger=tables('Mass',here.parent/'Ends')
    totals={r['layout']:r for r in tables('Summary',here.parent/'Ends')}
    records=[]
    mapped=tables('ShellMass')
    for layout,digest in reg.items():
        dst=wall.root/layout/'OpenSees_Complete_Model_Data_V118.json'
        config=dst.with_name('OpenSees_Complete_Model_Config_V118.json')
        cfg=json.loads(config.read_bytes())
        need(sha(dst)==digest,'model identity')
        model=json.loads(dst.read_bytes())
        fix=cfg['connection_weights']
        need(fix['layout']==layout and fix['studs']==studs and isclose(fix['studs_kN'],forces),'stud assignment')
        need(isclose(fix['side_elevation_m'],2.910) and isclose(fix['head_elevation_m'],2.455),'receiver elevations')
        nodes=model['nodes']
        rec=[r for r in ledger if r['layout']==layout]
        expected=[[r['node'],int(r['node']),float(r['added_kN'])]for r in rec]
        need(expected==fix['receiver'] and len(rec)==int(totals[layout]['nodes']),'corrected receiver assignment')
        need(all(isclose(nodes[r['node']][2],float(r['z_m']),abs_tol=1e-6)for r in rec),'receiver nodes')
        weight=sum(x[2]for x in expected)
        moment=sum(q*nodes[n][2]for n,_,q in expected)
        need(isclose(weight,fix['receiver_kN']) and isclose(weight,float(totals[layout]['added_kN']),abs_tol=1e-6),'receiver force')
        need(isclose(sum(q*nodes[str(n)][2]for _,n,q in studs),
                     sum(float(r['net_kN'])*float(r['Z_m'])for r in mass),rel_tol=1e-7),'stud centroid')
        for k,d in [('BEAM',(width/1000,1.)),('COLUMN',(1.3,1.3))]:
            need({(r['physical_width_m'],r['physical_depth_m'])for r in model['frames'] if r['category']==k}=={d},k)
        plated={(str(r['object']),' '.join(map(str,r['nodes'])))for r in model['shells']if r['category']=='SHEAR WALL' and r['properties'].get('steel_plate_m')==.036}
        need(len(plated)==3200 and all((r['object'],r['nodes'])in plated for r in mapped),'P36 shell mapping')
        records.append(dict(layout=layout,model_sha256=digest,config_sha256=sha(config),beam_mm=width,studs_kN=forces,
                            receiver_kN=weight,receiver_kNm=moment,receiver_Z_m=moment/weight if weight else '',
                            side_m=fix['side_elevation_m'],head_m=fix['head_elevation_m']))
    save('Identity',records)
    print('Corrected receiver elevations and model identities checked M0-M6.',flush=True)

def options():
    # Check retained stud centres against both adjacent storeys for every beam seat.
    zones=defaultdict(list)
    for panel in tables('GridAudit'):
        line,_,span=panel['pier'].split('_')
        if not line.startswith('X'):continue
        lo,hi=(int(v)*1000 for v in span[1:].split('-'))
        k=int(panel['floor'])
        x=np.fromstring(panel['x_candidates_mm'],dtype=float,sep=' ')+lo
        z=np.fromstring(panel['z_candidates_mm'],dtype=float,sep=' ')+3800*(k-1)
        for face,key in [(-1,'minus_face'),(1,'plus_face')]:
            mask=np.array([list(v) for v in panel[key].split()])=='1'
            a,b=mask.nonzero()
            for edge in (lo,hi):
                if edge in (6000,18000):continue
                for level in (k-1,k):
                    if level>0:
                        zones[line,level,edge].append((face*(1 if edge==lo else -1),np.abs(x[b]-edge),z[a]-(3800*level-750)))
    need(len(zones)==200,'openings')
    out=[]
    for (line,k,edge),adj in zones.items():
        a=8 if edge in (8000,10000) else 14
        beam=f'{line}_Z{3.8*k-1.5:g}_gap{a}-{a+2}'
        for mark,trial in [('main',None),('16D32',(32,8,22,70,32,36)),('8D40',(40,4,27.5,80,32,36))]:
            d=detail(k,trial)
            angle=radians(d['angle_deg'])
            offsets=[]
            for sign,dx,z in adj:
                normal=abs(z*cos(angle)-sign*(1000+dx)*sin(angle))
                # Same rectangular exclusion as in generating the baseline mask.
                offsets.extend(np.maximum(dx-d['seat_projection_mm'],normal-d['group_height_mm']/2)-16)
            gap=np.array(offsets)
            if mark=='main':need(min(gap)>25,'original shank reservation')
            db=d['db_mm']
            avail=(1942-db*sin(angle)/2)/cos(angle)
            if k==25:avail=min(avail,(d['face_cover_mm']-40)/sin(angle))
            out.append(dict(beam=beam,floor=k,station_mm=edge,mark=mark,
                    bar_count=d['bars_per_diagonal'],db_mm=db,angle_deg=d['angle_deg'],
                    cover_mm=d['face_cover_mm'],roof_tip_cover_mm=d['roof_tip_cover_mm'],
                    Ld_assumed_mm=40*db,anchor_required_mm=60*db,anchor_available_mm=avail,
                    max_Ld_db=avail/(1.5*db),anchor_use=60*db/avail if avail>0 else '',
                    staggered_end_margin_mm=d['seat_margin_mm'],square_end_margin_mm=1942-d['square_end_projection_mm'],
                    link_use=d['link_index'],hook_clear_mm=d['hook_gap_mm'],head_box_overlap=int(sum(gap<=0)),
                    inside_work_zone=int(sum(gap<=25)),min_box_gap_mm=min(gap),status='REVIEW'))
    save('SeatOptions',out)
    for mark in ['main','16D32','8D40']:
        q=[r for r in out if r['mark']==mark and r['floor'] in (3,4,5)]
        print(mark,'L3-5 seats',len(q),'with overlap',sum(r['head_box_overlap']>0 for r in q),
              'head-box entries',sum(r['head_box_overlap'] for r in q),'inside 25',sum(r['inside_work_zone'] for r in q),
              'min gap',min(r['min_box_gap_mm']for r in q),'max Ld/db',q[0]['max_Ld_db'],'end margins',q[0]['staggered_end_margin_mm'],q[0]['square_end_margin_mm'],flush=True)


def verify(actions_only):
    regs=register()
    evidence=[]
    counts={'Identity':7,'GridAudit':225,'Grid':225,'ShellMass':1100,'NodeMass':2550,'Hooks':504,'Slip':5400,'Panel':1800,'Trimmers':36,'Sources':343,'Headers':700,'Alternates':1400,'Stress':700,'Allocation':700,'SeatOptions':600,
        'Piers':1575,'CommonBoundaries':225,'Details':25,'Mass':225,'Masks':225,'Buckling':225,'Exchange':1575,
        'Transfer':900,'Contact':1575,'Concrete':2700}
    if not actions_only:counts.update(Openings=200,Routes=200,ShortSegments=700,Jambs=None)
    for key,count in counts.items():
        rows=tables(key)
        if count is not None:need(len(rows)==count,key)
        if 'layout' in rows[0]:need(all(regs[r['layout']]==r['model_sha256']for r in rows),key)
        evidence.append(dict(file=key+'.csv',rows=len(rows),sha256=sha(here/(key+'.csv'))))
    need({r['pier']:r for r in tables('Masks')}=={r['pier']:r for r in tables('GridAudit')},'changed shank masks')
    need(all(float(r['residual_kN'])<1e-6 for r in tables('Slip')),'row equilibrium')
    need(all((r['status']=='NO_COLLECTIVE_EQUILIBRIUM')==(float(r['collective_use'])>=1)for r in tables('Concrete')),'collective check')
    actions=read(here.parent/'Build/AppliedFactors.csv')
    need(len(actions)==343 and {(r['layout'],r['case'],r['model_sha256'])for r in actions}==
            {(r['layout'],r['case'],r['model_sha256'])for r in tables('Sources')},'applied factors')
    for r in actions:
        v=tuple(float(r[k])for k in ('dead_factor','ordinary_factor','roof_factor'))
        need(v=={'Gravity':(1.2,1.5,1.5),'Stability':(.9,0.,0.),'Earthquake':(1.,.3,0.)}[r['action']],'load factor')
    if not actions_only:
        for r in tables('Routes'):
            need(isclose(float(r['H_net_mm2']),area(28)*(int(r['H_per_face_D28'])-int(r['H_G_pair_per_face']))),'horizontal reservation')
            need(int(r['H_G_pair_per_face'])==int(3<=int(r['floor'])<=5),'pair location')
        demand=Counter({r['pier']:int(r['seats'])for r in tables('CommonBoundaries')if r['net_trigger']=='True'and int(r['seats'])})
        checked=Counter(r['pier']for r in tables('Jambs'))
        need(not checked-demand,'CWT excess')
        missing=[r for r in tables('Routes')if r['confined']=='True'and r['route_checked']!='True']
        need(Counter(r['pier']for r in missing)==demand-checked,'CWT mismatch')
        print('Jambs net trigger',sum(demand.values()),'checked',sum(checked.values()),'missing templates',len(missing),flush=True)
    need(all(isclose(float(r['seat_projection_mm']),60*float(r['db_mm'])*cos(radians(float(r['angle_deg'])))+
                  float(r['db_mm'])*sin(radians(float(r['angle_deg'])))/2)
             for r in tables('Alternates')),'alternate projections')
    for r in tables('Allocation'):
        a=radians(float(r['angle_deg']))
        ratio=(float(r['V_or_2M_kN'])/sin(a)+float(r['diagonal_N_kN'])/cos(a))/(.957*float(r['diag_mm2']))
        need(isclose(ratio,float(r['diag_use'])) and isclose(float(r['G_N_kN'])+float(r['E_N_kN']),
                   float(r['diagonal_N_kN'])+float(r['G_pair_kN'])),'residual')
    for r in tables('Alternates'):
        a=radians(float(r['angle_deg']))
        ratio=(float(r['V_or_2M_kN'])/sin(a)+float(r['N_kN'])/cos(a))/(.957*float(r['As_mm2']))
        need(isclose(ratio,float(r['use'])),'full axial')
    compare=[('Headers','use'),('Alternates','use'),('Allocation','diag_use'),('Allocation','peak_pair_use'),('Stress','gross_MPa'),
             ('Piers','all_shear_web_index'),('Exchange','shear_use'),('Contact','effective_50pct_use')]
    if not actions_only:compare += [('Routes',f)for f in ['V_web_use','V_total_use','H_total_use','V_enlarged_pct']]
    out=[]
    for name,field in compare:
        for group in (['16D32','8D40'] if name=='Alternates' else ['all']):
            limit={'gross_MPa':.62*np.sqrt(45),'V_enlarged_pct':4.4}.get(field,1.)
            subset=[r for r in tables(name) if group=='all' or r['mark']==group]
            row=max(subset,key=lambda r:float(r[field]))
            peak=float(row[field])
            n=sum(float(r[field])>limit for r in subset)
            out.append(dict(beam_mm=width,table=name,field=field,group=group,scope=len(subset),reference=limit,
                 peak=peak,above=n,layout=row.get('layout',''),member=row.get('beam',row.get('pier','')),
                 action=row.get('peak_pair_case' if field=='peak_pair_use' else 'case',''),status='REVIEW'))
            print(name,field,group,'peak',peak,'above',n,'/',len(subset),flush=True)
    title='ActionSummary' if actions_only else 'Summary'
    save(title,out)
    evidence.append(dict(file=title+'.csv',rows=len(out),sha256=sha(here/(title+'.csv'))))
    for folder,file in [('Build','Weights'),('Build','AppliedFactors'),('Ends','Summary'),('Ends','Mass')]+([] if actions_only else [('Build','PierSizing')]):
        f=here.parent/folder/(file+'.csv')
        evidence.append(dict(file='../'+folder+'/'+file+'.csv',rows=len(read(f)),sha256=sha(f)))
    save('ActionEvidence' if actions_only else 'Evidence',evidence)
    print('Verified',len(evidence),'tables and all 343 applied factor sets.',flush=True)

def comparison():
    groups={}
    for mm in [750,800]:
        folder=here.parents[1]/('Level'+str(mm))/'Plate'
        for row in tables('Evidence',folder):
            p=folder/row['file']
            if row['file']=='../Build/Weights.csv' and sha(p)!=row['sha256']:
                # Build/ledger.py can append gravity reaction columns after the check.
                weights=read(p)
                need(len(weights)==7 and all(isclose(float(r['level25_roof_kN']),720) and
                       float(r['level25_other_kN'])==0. for r in weights),'roof register')
                need({r['layout']:r['model_sha256']for r in weights}==
                     {r['layout']:r['model_sha256']for r in tables('Identity',folder)},'model register')
                print('Weights.csv updated after checking. Model identities and roof loads verified.',flush=True)
            else:
                need(sha(p)==row['sha256'],'stale comparison '+str(p))
        data=tables('Summary',folder)
        need(all(int(r['beam_mm'])==mm for r in data),'study mixup')
        groups[mm]={(r['table'],r['field'],r['group']):r for r in data}
    rows=[]
    need(groups[750].keys()==groups[800].keys(),'matching assessments')
    for key,a in groups[750].items():
        b=groups[800][key]
        need(a['scope']==b['scope'] and a['reference']==b['reference'],'scope')
        x,y=float(a['peak']),float(b['peak'])
        rows.append(dict(table=a['table'],field=a['field'],group=a['group'],scope=a['scope'],reference=a['reference'],
                 peak_750=x,peak_800=y,change_750_relative_to_800_pct=100*(x/y-1)if y else '',
                 above_750=a['above'],above_800=b['above'],layout_750=a['layout'],layout_800=b['layout'],
                 member_750=a['member'],member_800=b['member'],action_750=a['action'],action_800=b['action']))
    save('Comparison',rows)
    print('Compared two verified studies',len(rows),flush=True)

if __name__=='__main__':
    need(__debug__ and sys.argv[1:] in [[],['--grid'],['--geometry'],['--actions'],['--finish'],['--compare']],'options or disabled assertions')
    if '--compare' in sys.argv:
        comparison()
        sys.exit(0)
    verify_grid()
    options()
    if '--grid' in sys.argv:sys.exit(0)
    guard()
    if '--geometry' in sys.argv:sys.exit(0)
    if '--finish' not in sys.argv:
        wall.run()
        path.pier_rows()
        path.trimmers()
        bearing.run()
        slip.run()
        panel.run()
        hooks.run()
    check.checks()
    if '--actions' not in sys.argv:
        openings.run()
        continuous.register_cages()
        segments.run()
    verify('--actions' in sys.argv)
