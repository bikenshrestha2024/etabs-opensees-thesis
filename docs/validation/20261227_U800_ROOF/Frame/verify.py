"""Independent audit of the common Fe550 frame schedule used in Roof800, no dynamic analysis."""
from design import *
from forces import sha
import csv

@lru_cache(None)
def resistance(t,b):
    layers=[]
    for (db,outer,inner,shift,extra),flip in ((t,True),(b,False)):
        for k,n in enumerate((outer,inner)):
            if not n:continue
            y=41+shift+db/2+k*(db+max(db,25)+extra)
            layers.append((1000-y if flip else y,n*math.pi*db**2/4))
    rows,d=rc.side_bars(800,1000)
    layers.extend((1000*(k+1)/(rows+1),math.pi*d**2/2)for k in range(rows))
    return float(rc.moment_capacity(rc.interaction(800,1000,layers,45,550),0))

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
        level=round(z/3.8)
        for key in ('top','bottom'):
            gaps=[]
            for r,s in itertools.product(directions.get(0,[]),directions.get(1,[])):
                tx,ty=[saved(row,key)for row in (r,s)]
                for i,k in itertools.product(range(1+int(tx[2]>0)),range(1+int(ty[2]>0))):
                    xx=tx[3]+tx[0]/2+i*(tx[0]+max(tx[0],25)+tx[4])
                    yy=ty[3]+ty[0]/2+k*(ty[0]+max(ty[0],25)+ty[4])
                    gaps.append((abs(xx-yy)-(tx[0]+ty[0])/2,r['beam'],s['beam']))
            if gaps:
                gap,bx,by=min(gaps)
                (cross if n in near else wall).append(dict(node=n,x_m=x,y_m=y,storey=level,face=key,X=bx,Y=by,gap_mm=gap,overlap=gap<0,below25=gap<25))
            if n not in near:continue
            assert len(near[n])in (1,2) and len(directions)==2
            cages=tuple(near[n])
            for ax,sides in directions.items():
                envelope=[saved(r,key)for r in sides]
                need=max(f[1]for f in envelope)
                d=max(f[0]for f in envelope)
                zero=lanes(cages,d,0)
                target=lanes(cages,d,25)
                gap=next((g for g in range(25,-1,-1) if len(lanes(cages,d,g))>=need),None)
                tracks=lanes(cages,d,gap) if gap is not None else ()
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
    for name,rows in [('Lanes',routes),('Crossings',cross),('WallCrossings',wall)]:save(root/(name+'.csv'),rows)
    return dict(joint_axis_faces=len(routes),geometric_clashes=sum(r['overlap']for r in routes),
        below_25=sum(r['short25']for r in routes),crossings=len(cross),cross_conflicts=sum(r['overlap']for r in cross),
        cross_under25=sum(r['below25']for r in cross),min_cross_mm=min(r['gap_mm']for r in cross),
        projected_wall_crossings=len(wall),wall_conflicts=sum(r['overlap']for r in wall),wall_under25=sum(r['below25']for r in wall),
        unequal_opposing_bars=sum(r['opposing_differ']for r in routes),terminal=sum(r['terminal']for r in routes),
        column_changes=len({r['node']for r in routes if r['section_change']}))

def verify():
    assert __debug__
    b,c,j=json.loads((root/'Recheck.json').read_bytes())
    with (root/'Sources.csv').open(encoding='utf-8-sig')as f:sources=list(csv.DictReader(f))
    assert len(sources)==7 and sum(int(r['folders'])for r in sources)==343
    for r in sources:
        assert r['model_sha256']==sha(root.parent/'U800'/r['layout']/'OpenSees_Complete_Model_Data_V118.json')
    p=json.loads((root.parent/'U800/M0/OpenSees_Complete_Model_Data_V118.json').read_bytes())
    assert len(b)==1786 and len(c)==450 and len(j)==900
    assert len({r['beam']for r in b})==750 and len({r['column']for r in c})==450
    assert len({(r['node'],r['direction'])for r in j})==900
    assert len({i for r in b for i in r['segments']})==sum(len(r['segments']) for r in b)==3300
    zones={(r['beam'],r['zone']):r for r in b}
    beams=[]
    for r in b:
        assert r['longitudinal_fy_MPa']==550 and r['fck_MPa']==45
        assert abs(r['N_compression_kN'])+abs(r['N_tension_kN'])<1.e-8
        start,end=(zones[r['beam'],z] for z in ('START','END'))
        floor=.25*max(t['top'][0]*rc.bar_area(t['top'][1])for t in(start,end))
        row=dict(beam=r['beam'],zone=r['zone'],storey=round(r['z_m']/3.8),inward_mm=r['inward_mm'],grade_MPa=550)
        for key in ('top','bottom'):
            db,n,m,s,extra=saved(r,key)
            assert 2<=n and 0<=m<=n
            clear=(718-n*db)/(n-1)
            assert clear>=max(25,db)-1.e-9
            area=(n+m)*math.pi*db**2/4
            d=959-s-db/2-m*(db+max(25,db)+extra)/(n+m)
            assert abs(d-r[key+'_effective_mm'])<1.e-8
            assert max(floor,.24*math.sqrt(45)/550*800*d)-1.e-8<=area<=.025*800*d+1.e-8
            row.update({key+'_diameter_mm':db,key+'_outer':n,key+'_inner':m,key+'_extra_gap_mm':extra,key+'_d_mm':d,key+'_area_mm2':area})
        if r['zone']!='MIDDLE':assert row['bottom_area_mm2']>=.5*row['top_area_mm2']-1.e-8
        for k,t,u in [('Mr_hogging_kNm','top','bottom'),('Mr_sagging_kNm','bottom','top')]:
            assert abs(resistance(saved(r,t),saved(r,u))-r[k])<1.e-7
        sway=1.4*max(start['Mr_hogging_kNm']+end['Mr_sagging_kNm'],start['Mr_sagging_kNm']+end['Mr_hogging_kNm'])/r['sway_length_m']
        assert abs(r['V_capacity_kN']-r['simple_kN']-sway)<1.e-7
        v=1.05*max(r['V_capacity_kN'],r['V_analysis_kN'],r.get('V_brace_pull_kN',0))
        tau=(v+2*r['T_kNm'])*1000/(800*min(row['top_d_mm'],row['bottom_d_mm']))
        h=r['hoops']
        assert abs(tau-h['stress_MPa'])<1.e-8 and h['both_tension_faces']
        assert abs(r['bending_use']-max(r['A']/r['Mr_hogging_kNm'],r['B']/r['Mr_sagging_kNm']))<1.e-8
        row.update(side_each=r['side'][0],side_mm=r['side'][1],links=h['legs'],tie_mm=h['hoop_mm'],pitch_mm=h['spacing_mm'],
            analysis_kN=r['V_analysis_kN'],capacity_kN=r['V_capacity_kN'],pull_kN=r.get('V_brace_pull_kN',0),design_kN=v,
            T_kNm=r['T_kNm'],sway_m=r['sway_length_m'],gravity_kN=r['simple_kN'],sway_kN=sway,tau_MPa=tau,
            hog_demand_kNm=r['A'],sag_demand_kNm=r['B'],hog_resistance_kNm=r['Mr_hogging_kNm'],sag_resistance_kNm=r['Mr_sagging_kNm'],
            hog_case=r['hog_case'],sag_case=r['sag_case'],factor=r['brace_factor'],flexure=r['bending_use'],pull_use=r.get('brace_pull_use',''),
            links_use=h['use'],use=r['use'],reason=r['reason'])
        beams.append(row)
    save(root/'Beams.csv',beams)
    save(root/'ColumnCoordinates.csv',[dict(cage=t.name,number=i+1,x_mm=x,y_mm=y,diameter_mm=d) for t in CAGES for i,(x,y,d)in enumerate(points(t))])
    cages={v.name:v for v in CAGES}
    columns=[]
    for r in c:
        v=cages[r['cage']]
        assert r['longitudinal_fy_MPa']==550 and r['fck_MPa']==45
        assert abs(v.area/1300**2-r['steel_ratio'])<1.e-8 and .01<=r['steel_ratio']<=.04
        fresh=rc.interaction(1300,1300,[(650+y,math.pi*db**2/4)for x,y,db in points(v)],45,550)
        u=rc.column_use(v,r['N_kN'],r['My_kNm'],r['Mz_kNm'],size=1300,edge=56,fck=45,fy=550,height_mm=3800,curve=fresh)
        assert abs(u-r['bending_use'])<1.e-8
        columns.append({k:v for k,v in r.items() if k not in ('hoops',)}|r['hoops']|dict(use=r['use'],reason=r['reason']))
    save(root/'Columns.csv',columns)
    save(root/'Joints.csv',j)
    lanes_report=routing(p,b,c)
    flagged=lambda r:bool(r['reason'])or r['use']>1
    peak=max(b,key=lambda r:r['hoops']['stress_MPa'])
    crit=max(c,key=lambda r:r['bending_use'])
    result=dict(Bflags=sum(map(flagged,b)),Cflags=sum(map(flagged,c)),Jflags=sum(r['strong_column']=='FAIL'or r['joint_shear']=='FAIL' for r in j),
                 maxB=max(r['use'] for r in b),maxB_flexure=max(r['bending_use'] for r in b),maxC=max(r['use']for r in c),maxC_biaxial=crit['bending_use'],
                 critical_column=crit['column'],critical_case=crit['case'],peak_tau=peak['hoops']['stress_MPa'],peak_beam=peak['beam'],peak_zone=peak['zone'],
                 min_ratio=min(r['ratio']for r in j if not r['roof']),return_wall_spans=len({r['beam']for r in b if r['sway_length_m']==5.05}),
                 double_faces=sum(r[k][2]==2 for k in ('top','bottom')for r in b),total_faces=2*len(b),
                 bars36_40_faces=sum(r[k][1]in (36,40)for k in ('top','bottom')for r in b),
                 beam_zone_bar_count=sum(r[k][0]for k in ('top','bottom')for r in b),column_storey_bar_count=sum(r['bars']for r in c),
                 largest_cage=max(r['bars']for r in c),max_steel_ratio=max(r['steel_ratio']for r in c),**lanes_report)
    save(root/'Result.csv',[result])
    print(result,flush=True)
if __name__=='__main__':verify()
