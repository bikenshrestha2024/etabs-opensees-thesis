"""Map the mixed-height design to section inputs. No older cage fallbacks.
Only the study driver imports these functions, for the duration of a single process.
"""
from collections import Counter, defaultdict
from startup import STUDY,ROOT,rd,save,require,sha,rows
from components.nbc105 import reinforcement_design as design
import math

def area(d):
    return math.pi*d*d/4

def beam(r,cover):
    width,depth,h=r['width_mm'],r['depth_mm'],r['hoops']
    require((width,depth) in {(650,1050),(700,1050),(750,1050),(800,1050),(850,1050),(800,1150),(900,1150),(1100,1150)} and (cover,r['fck_MPa'],r['longitudinal_fy_MPa'])==(25,45,550),'Beam identity')
    edge=cover+design.HOOP_ALLOWANCE
    bars=[]
    for face,sign in (('top',1),('bottom',-1)):
        count,d,layers=r[face]
        n=r[face+'_outer']
        require(layers==1+int(n<count) and count>=n>0,'Beam layer count')
        first=edge+r['inward_mm']+d/2
        second=first+d+max(25,d)+r[face+'_extra_mm']
        require(math.isclose(depth-(n*first+(count-n)*second)/count,r[face+'_effective_mm'],abs_tol=1.e-7),'Beam centroid')
        half=width/2-edge-d/2
        # Frame design specifies counts and depths per layer. Use the same
        # symmetric within-layer distribution as the project fibre generator.
        for m,offset in [(n,first),(count-n,second)]:
            for i in range(m):
                y=-half+2*half*i/(m-1) if m>1 else 0.
                bars.append((y,sign*(depth/2-offset),area(d)))
    n,d=r['side']
    for i in range(1,n+1):
        bars.extend((side*(width/2-edge-d/2),depth*(i/(n+1)-.5),area(d))for side in [-1,1])
    require(len(bars)==sum(r[x][0]for x in ['top','bottom'])+2*n,'Bar count')
    require(len(set((x,y)for x,y,a in bars))==len(bars),'Repeated beam fibre')
    require(abs(sum(y*a for y,z,a in bars))<1.e-6,'Beam lateral centroid')
    return ('BEAM',width,depth,r['fck_MPa'],bars,cover,h['hoop_mm'],h['spacing_mm'],
            min(r['top'][1],r['bottom'][1]),h['legs'],2+n)

def column_layouts(f):
    layouts=defaultdict(list)
    for item in rows(f):
        layout=layouts[item['cage']]
        require(int(item['number'])==len(layout)+1,'Column slot')
        layout.append(tuple(float(item[k])for k in ('x_mm','y_mm','diameter_mm')))
    require(set(layouts) and set(layouts)<=set('ABCD'),'Column layout keys')
    for cage,points in layouts.items():
        require(len(set((x,y)for x,y,d in points))==len(points),'Repeated column fibre')
        require(all((-x,-y,d) in points and (y,x,d) in points and d in (36,40) for x,y,d in points),'Column symmetry and grade')
    return dict(layouts)

def column(r,cover):
    size,h=r['size_mm'],r['hoops']
    require((size,cover,r['fck_MPa'],r['longitudinal_fy_MPa'])==(1300,40,45,550),'Column identity')
    coords=r['section_bar_centres_mm']
    bars=[(x,y,area(d)) for x,y,d in coords]
    sizes=Counter(d for x,y,d in coords)
    require((len(bars),sizes[36],sizes[40],max(sizes))==(r['bars'],r['n36'],r['n40'],r['largest_bar_mm']),'Mixed column bar count')
    steel=sum(a for _,_,a in bars)
    require(math.isclose(steel,r['steel_mm2']) and math.isclose(steel/size**2,r['steel_ratio']),'Column area')
    require(h['legs']==r['bars_per_side'],'Column restraint count')
    # Use the least longitudinal diameter for the hoop formula, consistent
    # with the independent column confinement schedule.
    return ('COLUMN',size,size,r['fck_MPa'],bars,cover,h['hoop_mm'],h['spacing_mm'],min(sizes),h['legs'],h['legs'])

def merge(case,name,base=False):
    require(not base or name=='M0','M0-only bars cannot be used for other models')
    group='Base/Direct' if base else 'Nominal/DirectPull'
    frame=STUDY/'Frame'/group
    wall=STUDY/'MemberChecks'/('M0/Design.json' if base else 'Common.json')
    files=[frame/x for x in ('Recheck.json','Sources.csv','ColumnCoordinates.csv','ColumnConfinement.csv','BeamLinks.csv')]+[wall]
    require(not base,'Use the common nominal schedule for all seven layouts')
    files.append(frame/'EnvelopeLinks.csv')
    hashes={str(f.relative_to(STUDY)):sha(f)for f in files}
    names=['M0'] if base else ['M'+str(i) for i in range(7)]
    expected={k:(STUDY/'Done'/k).read_text().strip()for k in names}
    require(expected[name]==case.model_sha256,'Model hash')
    sources=rows(frame/'Sources.csv')
    require(len(sources)==len(names) and {r['layout']:r['model_sha256']for r in sources}==expected,'Frame model hashes')
    for s in sources:
        require(s['config_sha256']==sha(STUDY/'Cases'/s['layout']/'OpenSees_Complete_Model_Config_V118.json'),'Config hash')
    b,c,j=rd(frame/'Recheck.json')
    envelope=rows(frame/'EnvelopeLinks.csv')
    links={(x['beam'],x['zone']):x for x in envelope}
    require(len(links)==len(envelope)==len(b)==1778 and sum(x['upgrade']=='True' for x in envelope)==16,'Link schedule')
    for r in b:
        x=links.pop((str(r['beam']),r['zone']))
        h=r['hoops']
        require(x['envelope_ok']=='True' and all(math.isclose(float(x[ref]),h[key]) for ref,key in [('support_tie_mm','hoop_mm'),('support_legs','legs'),('support_pitch_mm','spacing_mm')]),'Original hoops')
        h.update(hoop_mm=float(x['tie_mm']),legs=int(x['legs']),spacing_mm=float(x['pitch_mm']),
            needed_mm2_per_m=float(x['required_mm2_per_m']),provided_mm2_per_m=float(x['provided_mm2_per_m']),
            use=max(float(x[k]) for k in ('total_steel_use','outer_steel_use')),stress_MPa=float(x['max_MPa']))
        require(h['use']<=1 and h['stress_MPa']<=h['stress_limit_MPa'],'Link envelope')
    w=rd(wall)
    require(w['model_hashes']==expected and w['approved'] is False and w['steel_fy_MPa']==550,'Wall model hashes')
    require(len(set(r['beam'] for r in b))==750 and len(c)==450 and len(j)==900,'Frame inventory')
    require(len(w['coupling_beams'])==100 and len(w['walls'])==225,'Wall inventory')
    for r in w['walls']:
        require((r['plate_mm'],r['net_mm'],r['thickness_mm'],r['fck_MPa'])==(36,564,600,45),'Plate thickness')
    for r in w['coupling_beams']:
        f=1.74*r['diagonal_provided_mm2']*.550*math.sin(math.radians(r['diagonal_angle_deg']))
        require(math.isclose(f,r['design_strength_kN']) and r['fck_MPa']==45,'Coupling strength')
    payload=case.payload
    layouts=column_layouts(frame/'ColumnCoordinates.csv')
    hits=[]
    for kind,lst in [('BEAM',b),('COLUMN',c)]:
        for r in lst:
            if kind=='COLUMN':
                r['section_bar_centres_mm']=layouts[r['cage']]
                section=column(r,40.)
                ids=[r['segment']]
            else:
                section=beam(r,25.)
                ids=r['segments']
            for i in ids:
                hits.append(i)
                f=payload['frames'][i]
                xyz=payload['nodes'][str(f['nodes'][0])]
                require(f['category']==kind and str(f['object'])==str(r[kind.lower()]) and math.isclose(xyz[2],r['z_m'],abs_tol=1.e-7),'Frame mismatch')
                if kind=='BEAM':
                    require((round(f['physical_width_m']*1000),round(f['physical_depth_m']*1000))==(r['width_mm'],r['depth_mm']),'Assigned section')
                if kind=='COLUMN':require(math.dist(xyz[:2],[r['x_m'],r['y_m']])<1.e-7,'Column position')
    require(len(set(hits))==len(hits)==3750 and set(hits)=={i for i,r in enumerate(payload['frames'])if r['category']in('BEAM','COLUMN')},'Frame coverage')
    combined=dict(w,model_sha256=case.model_sha256,config_sha256=case.config_sha256,beams=b,columns=c,joints=j,braces=[],cover_mm=design.COVER,approved=False,
        scope='Depth650_4000 '+group+'. Mixed fibre geometry for a truncated startup test only. Local connection qualification excluded.',
        mapped_from=hashes,bar_geometry='Symmetric across each beam layer. Measured from row counts, depths and offsets. Actual column coordinates. No clash certification.')
    combined['summary']=design.summarize(combined)
    require(all(combined['summary'][k]==v for k,v in w['summary'].items()),'Wall summary changed')
    require(hashes=={str(f.relative_to(STUDY)):sha(f)for f in files},'Input change')
    return combined
