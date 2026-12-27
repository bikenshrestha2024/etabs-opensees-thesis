"""Read locked primary gravity/ESM/MRSM files and solve only the isolated dual-frame check."""
import argparse,csv,gc,json,math
from pathlib import Path
import forces as f
from forces import rd,rc,np
import direct,recheck,verify
from levels import H,HM,floor_number
import design as sections
from components.nbc105.annex_a_rc_detailing import rc_column_confinement_requirement

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent/'Cases'
BRANCHES=('Direct','DirectPull','AnnexB','YieldCap')


def configure():
    if not __debug__:raise RuntimeError('Enable assertions')
    rd.FY=550.
    rd.MESH_MOMENT=rd.MESH_SHEAR=1.05
    rd.BUCKLED_SHARE=.30
    assert rd.BRACE_NEIGHBOUR==2.75 and rc.OVERSTRENGTH==1.4
    assert rc.STIRRUP_FY_LIMIT==415 and rc.table_20(45)==4
    assert rc.COLUMN_RATIOS==(.01,.04)


def confinement(branch,beams,columns):
    """Re-evaluate the chosen cages, accounting for the mixed Ø36/40 cage's actual area."""
    cages=[]
    for r in columns:
        h=r['hoops']
        db=36 if r['n36'] else 40
        checks=rc_column_confinement_requirement(width_mm=1300,depth_mm=1300,clear_length_mm=h['clear_mm'],
            cover_mm=40,longitudinal_bar_diameter_mm=db,longitudinal_bar_count=r['bars'],
            hoop_diameter_mm=h['hoop_mm'],hoop_spacing_mm=h['spacing_mm'],leg_spacing_mm=h['link_mm'],
            fck_mpa=45,fy_hoop_mpa=550)
        ratio=(rc.bar_area(36)*r['n36']+rc.bar_area(40)*r['n40'])/1300**2
        assert math.isclose(ratio,r['steel_ratio']) and r['n36']+r['n40']==r['bars']
        checks['checks']['rho_between_0.01_and_0.04']=.01<=ratio<=.04
        assert math.isclose(checks['lo_mm'],h['confined_length_mm']) and h['confined_length_mm']==1300
        assert math.isclose(checks['ash_required_mm2'],h['ash_needed_mm2'])
        cages.append(dict(column=r['column'],storey=r['storey'],x_m=r['x_m'],y_m=r['y_m'],
            bottom_z_m=r['z_m'],clear_mm=h['clear_mm'],lo_each_end_mm=checks['lo_mm'],cage=r['cage'],
            n36=r['n36'],n40=r['n40'],rho=ratio,hoop_dia_mm=h['hoop_mm'],legs=h['legs'],link_span_mm=h['link_mm'],
            pitch_throughout_mm=h['spacing_mm'],max_end_pitch_mm=checks['special_spacing_limit_mm'],
            ash_required_mm2=h['ash_needed_mm2'],ash_provided_mm2=h['ash_provided_mm2'],
            printed_minima=all(checks['checks'].values()),link_use=h['use'],section_errors=r['reason']))
    assert len(cages)==450
    f.save(branch/'ColumnConfinement.csv',cages)
    links=[]
    for r in beams:
        h=r['hoops']
        hinge=r['zone']!='MIDDLE' or 'apex_node' in r
        d=min(r['top_effective_mm'],r['bottom_effective_mm'])
        smallest=min(r['top'][1],r['bottom'][1])
        limit=max(75.,min(d/4,8*smallest,100.)) if hinge else min(d/2,300.)
        links.append(dict(beam=r['beam'],zone=r['zone'],floor=floor_number(r['z_m']),z_m=r['z_m'],
            depth_mm=r['depth_mm'],ordinary_clear_under_mm=H(floor_number(r['z_m']))-r['depth_mm'],close_spacing_region=hinge,
            end_extent_from_face_mm=2*r['depth_mm'],first_link_max_mm=50,hoop_mm=h['hoop_mm'],legs=h['legs'],pitch_mm=h['spacing_mm'],
            spacing_screen_mm=limit,spacing_ok=h['spacing_mm']<=limit,min_face_d_mm=d,
            required_mm2_per_m=h['needed_mm2_per_m'],provided_mm2_per_m=h['provided_mm2_per_m'],
            support_link_use=h['use'],max_pull_reason=r['max_pull_reason'],section_errors=r['reason']))
    f.save(branch/'BeamLinks.csv',links)


def pick_lines(data):
    # A depth break must not interrupt a through-bar line. Avoid stale
    # cached bar menus or strength states across different section depths.
    seen={}
    for q in data:
        for node in q['nodes']:
            assert seen.setdefault((node,q['axis']),q['depth'])==q['depth']
    picks={}
    for D in sorted({q['depth'] for q in data}):
        group=[q for q in data if q['depth']==D]
        sections.menu.cache_clear()
        sections.ACTIVE_DEPTH=D
        try:
            picks.update(direct.route(group))
        finally:
            sections.ACTIVE_DEPTH=1050
            sections.menu.cache_clear()
    return picks

def design(parts,branch,sources):
    base=parts['M0'].payload
    branch.mkdir(parents=True,exist_ok=True)
    f.save(branch/'Sources.csv',sources)
    name=branch.name
    assert name in BRANCHES
    cap={'Direct':None,'DirectPull':None,'AnnexB':False,'YieldCap':True}[name]
    a,m=f.classify(parts,cap)
    if name=='Direct':
        a.pulls={}
    else:f.share(a,.30)
    if cap is None:assert not a.adjacent
    assert len(a.names)==len(a.signed)==41*len(parts)
    f.save(branch/'Actions.csv',[dict(action=n,signed=v)for n,v in zip(a.names,a.signed)])
    data=f.demands(base,a,m)
    for row in data:row['layout_has_braces']=len(parts)>1
    assert len(data)==750
    (branch/'Demand.json').write_text(json.dumps(data,allow_nan=False),encoding='utf8')
    picks=pick_lines(data)
    missed=[dict(beam=k,stage='NO_LAYOUT_HOLD') for k,v in picks.items() if not v]
    if missed:
        f.save(branch/'Unassigned.csv',missed)
        raise RuntimeError(f'{name} unresolved bar layouts, see Unassigned.csv')
    assert len(picks)==750
    b=recheck.beams(base,a,m,data,picks)
    c,j=recheck.columns(base,a,m,b)
    assert len(c)==450 and len(j)==900
    confinement(branch,b,c)
    (branch/'Recheck.json').write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')
    verify.verify(STUDY,branch)


def report_pulls(parts,output):
    brace_rows=[]
    for name,part in parts.items():
        for node,force in rd.brace_pulls(part.payload,part.place).items():
            x,y,z=part.payload['nodes'][str(node)]
            level=floor_number(z)
            dz=HM(level)
            length=math.hypot(3.,dz)
            sin_theta=dz/length
            nominal=.7*345e3*math.pi*(.4064-.020)*.020*sin_theta
            assert math.isclose(force,nominal,rel_tol=1.e-9)
            brace_rows.append(dict(layout=name,node=node,x_m=x,y_m=y,z_m=z,storey=level,
                                  rise_m=dz,work_point_m=length,sin_theta=sin_theta,independent_kN=nominal,
                                  unbalanced_kN=force,residual_share=.30))
    if len(parts)>1:
        assert len(brace_rows)==148
        f.save(output/'ApexLoads.csv',brace_rows)
