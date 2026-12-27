"""Independent audit of the common Fe550 frame schedule used in scheduled sections, no dynamic analysis."""
from design import *
from forces import sha,receipt,width_map,depth_map
from levels import H,HM,LEVELS,floor_number
import csv

@lru_cache(None)
def resistance(t,b,width,D):
    layers=[]
    for (db,outer,inner,shift,extra),flip in ((t,True),(b,False)):
        for k,n in enumerate((outer,inner)):
            if not n:continue
            y=41+shift+db/2+k*(db+max(db,25)+extra)
            layers.append((D-y if flip else y,n*math.pi*db**2/4))
    rows,d=rc.side_bars(width,D)
    layers.extend((D*(k+1)/(rows+1),math.pi*d**2/2)for k in range(rows))
    return float(rc.moment_capacity(rc.interaction(width,D,layers,45,550),0))

def saved(r,key):
    n,d,k=r[key]
    outer=r[key+'_outer']
    return d,outer,n-outer,r['inward_mm'],r[key+'_extra_mm']

def routing(p,b,c):
    cg={g.name:g for g in CAGES}
    near=defaultdict(list)
    for r in c:
        for n in p['frames'][r['segment']]['nodes']:near[n].append(cg[r['cage']])
    routes=[]
    cross=[]
    wall=[]
    terminals=[]
    ends=defaultdict(lambda:defaultdict(list))
    for r in b:
        if r['zone']=='MIDDLE':continue
        left=r['zone']=='START'
        f=p['frames'][r['segments'][0 if left else -1]]
        n=f['nodes'][0 if left else -1]
        axis=int(np.argmax(np.abs(f['basis'][0][:2])))
        ends[n][axis].append(r)
    for n,directions in ends.items():
        x,y,z=p['nodes'][str(n)]
        level=floor_number(z)
        for key in ('top','bottom'):
            gaps=[]
            for r,s in itertools.product(directions.get(0,[]),directions.get(1,[])):
                tx,ty=[saved(row,key)for row in (r,s)]
                for i,k in itertools.product(range(1+int(tx[2]>0)),range(1+int(ty[2]>0))):
                    xx=tx[3]+tx[0]/2+i*(tx[0]+max(tx[0],25)+tx[4])
                    yy=ty[3]+ty[0]/2+k*(ty[0]+max(ty[0],25)+ty[4])
                    if key=='bottom':xx,yy=r['depth_mm']-xx,s['depth_mm']-yy
                    gaps.append((abs(xx-yy)-(tx[0]+ty[0])/2,r['beam'],s['beam']))
            if gaps:
                gap,bx,by=min(gaps)
                (cross if n in near else wall).append(dict(node=n,x_m=x,y_m=y,storey=level,face=key,X=bx,Y=by,gap_mm=gap,overlap=gap<0,below25=gap<25))
            if n not in near:
                for axis,sides in directions.items():
                    for r in sides:
                        db,no,ni,shift,extra=saved(r,key)
                        hook=db*550/(4.85*math.sqrt(45))
                        # Available penetration is a strict upper bound, excluding bend and construction clearance.
                        avail=300.-18.
                        assert hook>avail
                        terminals.append(dict(node=n,x_m=x,y_m=y,storey=level,axis='XY'[axis],beam=r['beam'],zone=r['zone'],face=key,
                            diameter_mm=db,outer=no,inner=ni,inward_mm=shift,depth_mm=r[key+'_effective_mm'],plate_mm=36,
                            wall_face_to_plate_mm=avail,exterior_column_hook_reference_mm=hook,reference_tail_mm=12*db,
                            orthogonal_face_gap_mm=min(gaps)[0] if gaps else '',anchorage='HOLD_NO_P36_PENETRATION'))
                continue
            assert len(near[n])in (1,2) and len(directions)==2
            cages=tuple(near[n])
            for ax,sides in directions.items():
                envelope=[saved(r,key)for r in sides]
                need=max(f[1]for f in envelope)
                d=max(f[0]for f in envelope)
                width=min(r['width_mm']for r in sides)
                zero=lanes(cages,d,0,width)
                target=lanes(cages,d,25,width)
                gap=next((g for g in range(25,-1,-1) if len(lanes(cages,d,g,width))>=need),None)
                tracks=lanes(cages,d,gap,width) if gap is not None else ()
                # Spread the retained tracks over the available width.
                indices=np.rint(np.linspace(0,len(tracks)-1,need)).astype(int) if tracks else []
                trial=[float(tracks[k])for k in indices]
                hook=d*550/(4.85*math.sqrt(45))
                routes.append(dict(node=n,x_m=x,y_m=y,storey=level,axis='XY'[ax],face=key,beams=' '.join(r['beam']for r in sides),
                        cages=' '.join(g.name for g in cages),tracks=need,diameter_mm=d,zero=len(zero),at25=len(target),
                        overlap=len(zero)<need,short25=len(target)<need,projected_gap_mm=gap,
                        trial_centres_mm=' '.join(f'{v:g}' for v in trial),terminal=len(sides)==1,
                        opposing_differ=len(set(envelope))>1,section_change=len(set(cages))>1,
                        horizontal_hook_formula_mm=hook if len(sides)==1 else '',hook_tail_mm=12*d if len(sides)==1 else '',
                        column_minus_cover_mm=1260 if len(sides)==1 else ''))
                assert 20*d<=1300
    assert len(routes)==1800 and len(cross)==900
    assert len(wall)==200 and len(terminals)==500 and len({r['beam']for r in terminals})==250
    save(root/'WallEnds.csv',terminals)
    for name,rows in [('Lanes',routes),('Crossings',cross),('WallCrossings',wall)]:save(root/(name+'.csv'),rows)
    return dict(joint_axis_faces=len(routes),geometric_clashes=sum(r['overlap']for r in routes),
        below_25=sum(r['short25']for r in routes),crossings=len(cross),cross_conflicts=sum(r['overlap']for r in cross),
        cross_under25=sum(r['below25']for r in cross),min_cross_mm=min(r['gap_mm']for r in cross),
        wall_terminal_faces_on_hold=len(terminals),min_wall_gap_mm=min(r['gap_mm']for r in wall),projected_wall_crossings=len(wall),wall_conflicts=sum(r['overlap']for r in wall),wall_under25=sum(r['below25']for r in wall),
        unequal_opposing_bars=sum(r['opposing_differ']for r in routes),terminal=sum(r['terminal']for r in routes),
        column_changes=len({r['node']for r in routes if r['section_change']}))

def verify(study,destination):
    global root
    root=destination
    assert __debug__
    b,c,j=json.loads((root/'Recheck.json').read_bytes())
    with (root/'Sources.csv').open(encoding='utf-8-sig')as f:sources=list(csv.DictReader(f))
    assert [s['layout'] for s in sources] in (['M0'],[f'M{i}'for i in range(7)]) and all(int(s['folders'])==49 and int(s['groups'])==41 for s in sources)
    for r in sources:
        assert sha((root.parent.parent/'Common' if root.parent.name in ('Corner25','Detail') else root.parent)/'Inputs'/(r['layout']+'_quarter.npz'))==r['quarter_sha256']
        path=study/r['layout']/'OpenSees_Complete_Model_Data_V118.json'
        assert r['config_sha256']==receipt(study,r['layout'],json.loads(path.read_bytes()),r['model_sha256'])
    p=json.loads((study/'M0/OpenSees_Complete_Model_Data_V118.json').read_bytes())
    expected=sum(len(q['zone']) for q in json.loads((root/'Demand.json').read_bytes()))
    assert len(b)==expected and len(c)==450 and len(j)==900
    assert len({r['beam']for r in b})==750 and len({r['column']for r in c})==450
    assert len({(r['node'],r['direction'])for r in j})==900
    assert len({i for r in b for i in r['segments']})==sum(len(r['segments']) for r in b)==3300
    zones={(r['beam'],r['zone']):r for r in b}
    demands={r['beam']:r for r in json.loads((root/'Demand.json').read_bytes())}
    beams=[]
    for r in b:
        width=int(r['width_mm'])
        D=depth_map()[r['beam']]
        assert width==width_map()[r['beam']] and width<=D
        assert (r['width_mm'],r['depth_mm'],r['longitudinal_fy_MPa'],r['fck_MPa'])==(width,D,550,45)
        assert abs(r['N_compression_kN'])+abs(r['N_tension_kN'])<1.e-8
        start,end=(zones[r['beam'],z] for z in ('START','END'))
        floor=.25*max(t['top'][0]*rc.bar_area(t['top'][1])for t in(start,end))
        row=dict(width_mm=width,depth_mm=D,beam=r['beam'],zone=r['zone'],storey=floor_number(r['z_m']),inward_mm=r['inward_mm'],grade_MPa=550)
        for key in ('top','bottom'):
            db,n,m,s,extra=saved(r,key)
            assert 2<=n and 0<=m<=n
            clear=(width-2*41-n*db)/(n-1)
            assert clear>=max(25,db)-1.e-9
            area=(n+m)*math.pi*db**2/4
            d=D-41-s-db/2-m*(db+max(25,db)+extra)/(n+m)
            assert abs(d-r[key+'_effective_mm'])<1.e-8
            assert max(floor,.24*math.sqrt(45)/550*width*d)-1.e-8<=area<=.025*width*d+1.e-8
            row.update({key+'_diameter_mm':db,key+'_outer':n,key+'_inner':m,key+'_extra_gap_mm':extra,key+'_d_mm':d,key+'_area_mm2':area})
        if r['zone']!='MIDDLE':assert row['bottom_area_mm2']>=.5*row['top_area_mm2']-1.e-8
        for k,t,u in [('Mr_hogging_kNm','top','bottom'),('Mr_sagging_kNm','bottom','top')]:
            assert abs(resistance(saved(r,t),saved(r,u),width,D)-r[k])<1.e-7
        sway=1.4*max(start['Mr_hogging_kNm']+end['Mr_sagging_kNm'],start['Mr_sagging_kNm']+end['Mr_hogging_kNm'])/r['sway_length_m']
        assert abs(r['V_capacity_kN']-r['simple_kN']-sway)<1.e-7
        v=1.05*max(r['V_capacity_kN'],r['V_analysis_kN'],r.get('V_brace_pull_kN',0))
        tau=(v+(1600/width)*r['T_kNm'])*1000/(width*min(row['top_d_mm'],row['bottom_d_mm']))
        h=r['hoops']
        assert abs(tau-h['stress_MPa'])<1.e-8 and h['both_tension_faces']
        assert abs(r['bending_use']-max(r['A']/r['Mr_hogging_kNm'],r['B']/r['Mr_sagging_kNm']))<1.e-8
        q=demands[r['beam']]
        if 'apex' in q:
            z=r['zone']
            arm={'START':q['right'],'END':q['left'],'MIDDLE':max(q['left'],q['right'])}[z]
            simple=q['need']-q['force']*q['left']*q['right']/q['clear']
            simple*=24/q['clear']**2
            assert abs(r['V_brace_pull_kN']-simple-q['force']*arm/q['clear'])<1.e-7
            assert abs(r['max_pull_kN']-simple-q['force']*max(q['left'],q['right'])/q['clear'])<1.e-7
        row.update(max_pull_kN=r['max_pull_kN'],max_pull_tau_MPa=r['max_pull_tau'],max_pull_use=r['max_pull_use'],max_pull_reason=r['max_pull_reason'])
        row.update(side_each=r['side'][0],side_mm=r['side'][1],links=h['legs'],tie_mm=h['hoop_mm'],pitch_mm=h['spacing_mm'],
            analysis_kN=r['V_analysis_kN'],capacity_kN=r['V_capacity_kN'],pull_kN=r.get('V_brace_pull_kN',0),design_kN=v,
            T_kNm=r['T_kNm'],sway_m=r['sway_length_m'],gravity_kN=r['simple_kN'],sway_kN=sway,tau_MPa=tau,
            hog_demand_kNm=r['A'],sag_demand_kNm=r['B'],hog_resistance_kNm=r['Mr_hogging_kNm'],sag_resistance_kNm=r['Mr_sagging_kNm'],
            hog_case=r['hog_case'],sag_case=r['sag_case'],factor=r['brace_factor'],flexure=r['bending_use'],pull_use=r.get('brace_pull_use',''),
            links_use=h['use'],use=r['use'],reason=r['reason'])
        beams.append(row)
    save(root/'Beams.csv',beams)
    reserve=[]
    for r in beams:
        span=demands[r['beam']]
        width=r['width_mm']
        end1,end2=(span['zone'][k] for k in ('START','END'))
        min_sway=1.4*max(end1['A']+end2['B'],end1['B']+end2['A'])/r['sway_m']
        assert min_sway<=r['sway_kN']+1.e-6
        for envelope,pull in [('SUPPORT',r['pull_kN']),('BOTH_MAX',r['max_pull_kN'])]:
            lower=(1.05*max(r['analysis_kN'],pull,min_sway+r['gravity_kN'])+(1600/width)*r['T_kNm'])/(4.*width/1000)
            provided=min(r['top_d_mm'],r['bottom_d_mm'])
            need=(1.05*max(r['analysis_kN'],pull,r['capacity_kN'])+(1600/width)*r['T_kNm'])/(4.*width/1000)
            stress=4*need/provided
            assert abs(stress-(r['tau_MPa'] if envelope=='SUPPORT' else r['max_pull_tau_MPa']))<1.e-8
            reserve.append(dict(depth_mm=r['depth_mm'],beam=r['beam'],zone=r['zone'],storey=r['storey'],branch=envelope,
                                minimum_sway_kN=min_sway,provided_sway_kN=r['sway_kN'],minimum_required_d_mm=lower,
                                d_required_mm=need,d_mm=provided,depth_margin_mm=provided-need,stress_MPa=stress,
                                exceeds_4MPa=stress>4,shallower_than_bound=provided<lower,exceeds_D_less_45_envelope=lower>r['depth_mm']-45))
    save(root/'CriticalDepth.csv',reserve)
    save(root/'ColumnCoordinates.csv',[dict(cage=t.name,number=i+1,x_mm=x,y_mm=y,diameter_mm=d) for t in CAGES for i,(x,y,d)in enumerate(points(t))])
    cages={v.name:v for v in CAGES}
    columns=[]
    for r in c:
        v=cages[r['cage']]
        assert r['longitudinal_fy_MPa']==550 and r['fck_MPa']==45
        assert abs(v.area/1300**2-r['steel_ratio'])<1.e-8 and .01<=r['steel_ratio']<=.04
        fresh=rc.interaction(1300,1300,[(650+y,math.pi*db**2/4)for x,y,db in points(v)],45,550)
        u=rc.column_use(v,r['N_kN'],r['My_kNm'],r['Mz_kNm'],size=1300,edge=56,fck=45,fy=550,height_mm=H(r['storey']),curve=fresh)
        if not math.isfinite(u):
            assert r['bending_use'] is None and r['use'] is None and r['reason']
            r['bending_use']=r['use']=math.inf
        else:assert abs(u-r['bending_use'])<1.e-8
        columns.append({k:v for k,v in r.items() if k not in ('hoops',)}|r['hoops']|dict(use=r['use'],reason=r['reason']))
    save(root/'Columns.csv',columns)
    joint_widths=rd._joints(p,b)
    for r in j:
        sides=joint_widths[r['node']]['XY'.index(r['direction'])]
        width=max(s['width_mm']for s in sides.values())
        r['joint_width_mm']=width
        r['min_beam_width_mm']=min(s['width_mm']for s in sides.values())
        multiplier={4:1.5,3:1.2}.get(r['beam_faces'],1.)
        assert abs(r['joint_strength_kN']-multiplier*width*1300*math.sqrt(45)/1000)<1.e-7
    # Independent story-height check using beam strengths at the two joints
    # bounding each column. The clear length belongs to confinement.
    moments=defaultdict(list)
    for joint in j: moments[joint['node']].append(joint['beam_moment_kNm'])
    for col in c:
        frame=p['frames'][col['segment']]
        assert math.isclose(frame['length'],HM(col['storey']))
        need=max(v for node in frame['nodes'] for v in moments[node])
        assert abs(col['V_capacity_kN'] - 1.4*need/HM(col['storey']))<1.e-7
        assert abs(col['z_m']-LEVELS[col['storey']-1])<1.e-7
    save(root/'Joints.csv',j)
    lanes_report=routing(p,b,c)
    flagged=lambda r:bool(r['reason'])or r['use']>1
    peak=max(b,key=lambda r:r['hoops']['stress_MPa'])
    crit=max(c,key=lambda r:r['bending_use'])
    result=dict(source=study.parent.name,width_mm=' '.join(str(w)for w in sorted({v['width_mm'] for v in beams})),depth_mm='1050 1150',column_mm=1300,max_pull_flags=sum(bool(r['max_pull_reason']) or r['max_pull_use']>1 for r in b),
                 max_pull_peak_MPa=max(r['max_pull_tau'] for r in b),Bflags=sum(map(flagged,b)),Cflags=sum(map(flagged,c)),Jflags=sum(r['strong_column']=='FAIL'or r['joint_shear']=='FAIL' for r in j),
                 maxB=max(r['use'] for r in b),maxB_flexure=max(r['bending_use'] for r in b),maxC=max(r['use']for r in c),maxC_biaxial=crit['bending_use'],
                 critical_column=crit['column'],critical_case=crit['case'],peak_tau=peak['hoops']['stress_MPa'],peak_beam=peak['beam'],peak_zone=peak['zone'],
                 min_ratio=min(r['ratio']for r in j if not r['roof']),return_wall_spans=len({r['beam']for r in b if r['sway_length_m']==5.05}),
                 double_faces=sum(r[k][2]==2 for k in ('top','bottom')for r in b),total_faces=2*len(b),
                 bars36_40_faces=sum(r[k][1]in (36,40)for k in ('top','bottom')for r in b),
                 beam_zone_bar_count=sum(r[k][0]for k in ('top','bottom')for r in b),column_storey_bar_count=sum(r['bars']for r in c),
                 largest_cage=max(r['bars']for r in c),max_steel_ratio=max(r['steel_ratio']for r in c),**lanes_report)
    for branch in ('SUPPORT','BOTH_MAX'):
        records=[r for r in reserve if r['branch']==branch]
        result[branch+'_d_over_D_less45']=sum(r['minimum_required_d_mm']>r['depth_mm']-45 for r in records)
        result[branch+'_d_over_D']=sum(r['minimum_required_d_mm']>r['depth_mm'] for r in records)
        if records:
            worst=max(records,key=lambda r:r['minimum_required_d_mm'])
            result[branch+'_d_bound_mm']=worst['minimum_required_d_mm']
            result[branch+'_critical']=worst['beam']+' '+worst['zone']
    result.update(storey_mm='3800 4000',clear_frame_mm=' '.join(map(str,sorted({int(r['clear_mm']) for r in columns}))),layouts=' '.join(v['layout'] for v in sources),branch_name=root.name,approved=False)
    save(root/'Result.csv',[result])
    print(result,flush=True)
