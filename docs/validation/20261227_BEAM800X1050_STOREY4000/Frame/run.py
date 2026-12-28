"""Read locked primary gravity/ESM/MRSM files and solve only the isolated dual-frame check."""
import argparse,csv,gc,json,math
from pathlib import Path
import forces as f
from forces import rd,rc,np
import direct,recheck,verify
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
        checks=rc_column_confinement_requirement(width_mm=1300,depth_mm=1300,clear_length_mm=2950,
            cover_mm=40,longitudinal_bar_diameter_mm=db,longitudinal_bar_count=r['bars'],
            hoop_diameter_mm=h['hoop_mm'],hoop_spacing_mm=h['spacing_mm'],leg_spacing_mm=h['link_mm'],
            fck_mpa=45,fy_hoop_mpa=550)
        ratio=(rc.bar_area(36)*r['n36']+rc.bar_area(40)*r['n40'])/1300**2
        assert math.isclose(ratio,r['steel_ratio']) and r['n36']+r['n40']==r['bars']
        checks['checks']['rho_between_0.01_and_0.04']=.01<=ratio<=.04
        assert math.isclose(checks['lo_mm'],h['confined_length_mm']) and h['confined_length_mm']==1300
        assert math.isclose(checks['ash_required_mm2'],h['ash_needed_mm2'])
        cages.append(dict(column=r['column'],storey=r['storey'],x_m=r['x_m'],y_m=r['y_m'],
            bottom_z_m=r['z_m'],clear_mm=2950,lo_each_end_mm=checks['lo_mm'],cage=r['cage'],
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
        links.append(dict(beam=r['beam'],zone=r['zone'],floor=round(r['z_m']/4.00),z_m=r['z_m'],
            depth_mm=1050,ordinary_clear_under_mm=2950,close_spacing_region=hinge,
            end_extent_from_face_mm=2100,first_link_max_mm=50,hoop_mm=h['hoop_mm'],legs=h['legs'],pitch_mm=h['spacing_mm'],
            spacing_screen_mm=limit,spacing_ok=h['spacing_mm']<=limit,min_face_d_mm=d,
            required_mm2_per_m=h['needed_mm2_per_m'],provided_mm2_per_m=h['provided_mm2_per_m'],
            support_link_use=h['use'],max_pull_reason=r['max_pull_reason'],section_errors=r['reason']))
    f.save(branch/'BeamLinks.csv',links)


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
    picks=direct.route(data)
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


def main():
    configure()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--m0',action='store_true',help='Design base layout independently')
    parser.add_argument('--inputs',action='store_true',help='Geometry, hashes and weights only')
    parser.add_argument('--branches',nargs='+',choices=BRANCHES,default=None)
    args=parser.parse_args()
    names=('M0',)if args.m0 else f.LAYOUTS
    output=HERE/('Base' if args.m0 else 'Common')
    records=f.inputs(STUDY,names)
    output.mkdir(exist_ok=True)
    f.save(output/'Geometry.csv',records)
    print('Verified model and load identities',names,flush=True)
    if args.inputs:return
    # Preflight every case before running any frame-only load case.
    for row in records:
        folders=rd.design_folders(STUDY/row['layout'],row['model_sha256'])
        assert len(folders)==49
    parts=f.gather(STUDY,names,output/'Inputs')
    with (output/'Inputs/Sources.csv').open(encoding='utf8')as stream:
        sources=list(csv.DictReader(stream))
    assert [r['layout']for r in sources]==list(names)
    brace_rows=[]
    for name,part in parts.items():
        for node,force in rd.brace_pulls(part.payload,part.place).items():
            x,y,z=part.payload['nodes'][str(node)]
            brace_rows.append(dict(layout=name,node=node,x_m=x,y_m=y,z_m=z,storey=round(z/4.00),
                                  unbalanced_kN=force,residual_share=.30))
    if len(parts)>1:
        assert len(brace_rows)==94
        f.save(output/'ApexLoads.csv',brace_rows)
    for name in args.branches or (('Direct',) if args.m0 else BRANCHES):
        print('Selecting and verifying',name,flush=True)
        design(parts,output/name,sources)
        gc.collect()

if __name__=='__main__':main()
