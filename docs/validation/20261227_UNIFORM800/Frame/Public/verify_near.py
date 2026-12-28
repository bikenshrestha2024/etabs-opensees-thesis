"""Independently reconstitute U800 near-face checks and schedules from the fresh screen."""
import sys,json,math,csv
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
from frame import rd,rc,save,sha
import routing

def read(path):
    with path.open(encoding="utf-8-sig")as f:return list(csv.DictReader(f))

@lru_cache(None)
def moment(top,bot):
    bars=[]
    for face,flip in ((top,True),(bot,False)):
        d,outer,inner=face
        for i,k in enumerate((outer,inner)):
            if k==0:continue
            y=41+d/2+i*(d+max(25,d))
            bars.append((1000-y if flip else y,k*d*d*math.pi/4))
    rows,d=rc.side_bars(800,1000)
    bars.extend((1000*k/(rows+1),2*d*d*math.pi/4)for k in range(1,rows+1))
    return float(rc.moment_capacity(rc.interaction(800,1000,bars,45,500),0.))

def check(study,original,out):
    assert (original/'Sources.csv').read_bytes()==(out/'Sources.csv').read_bytes()
    for row in read(out/'Sources.csv'):
        assert sha(study/row['layout']/'OpenSees_Complete_Model_Data_V118.json')==row['model_sha256']
    p=json.loads((study/'M0/OpenSees_Complete_Model_Data_V118.json').read_bytes())
    b,c,j=json.loads((out/'Raw/Near.json').read_bytes())
    first=json.loads((original/'Raw/Balanced.json').read_bytes())[0]
    assert len(first)==len(b)==1786 and len(c)==450 and len(j)==900
    assert len({i for r in b for i in r['segments']})==sum(len(r['segments'])for r in b)==3300
    assert len({r["beam"]for r in b})==750 and len({r['column']for r in c})==450
    assert len({(r['node'],r['direction'])for r in j})==900
    base={(r['beam'],r['zone']):r for r in first}
    ref={(r['beam'],r['zone']):r for r in b}
    supports=rd._supports(p)
    schedule=[]
    columns=[]
    for r in b:
        prior=base[r['beam'],r['zone']]
        assert all(r.get(k)==prior.get(k)for k in ('T_kNm','V_analysis_kN','V_brace_pull_kN','N_compression_kN','N_tension_kN','M_hogging_kNm','M_sagging_kNm','segments','brace_factor'))
        assert r['width_mm']==800 and r['depth_mm']==1000
        details={}
        face=[]
        for key in ('top','bottom'):
            n,d,k=r[key]
            outer=r.get(key+'_outer',n//k)
            inner=n-outer
            assert outer>=inner and ((inner==0)==(k==1))
            clear=(800-82-outer*d)/(outer-1)
            assert clear>=max(d,25)-1e-9
            depth=1000-41-d/2-inner*(d+max(d,25))/n
            if key+'_effective_mm' in r:assert abs(depth-r[key+'_effective_mm'])<1e-8
            area=n*d*d*math.pi/4
            assert rc.beam_minimum_ratio(45,500)*800*depth<=area<=.025*800*depth
            details.update({key+'_db_mm':d,key+'_outer':outer,key+'_inner':inner,key+'_gap_mm':clear,key+'_d_mm':depth,key+'_area_mm2':area})
            face.append((d,outer,inner))
        if r['zone']!='MIDDLE':assert details['bottom_area_mm2']>=.5*details['top_area_mm2']-1.e-8
        assert abs(moment(*face)-r['Mr_hogging_kNm'])<1e-6
        assert abs(moment(*face[::-1])-r['Mr_sagging_kNm'])<1e-6
        if 'top_outer'in r:
            start,end=[ref[r['beam'],k] for k in ('START','END')]
            for bars in ('top','bottom'):
                assert details[bars+'_area_mm2']>=.25*max(z['top'][0]*rc.bar_area(z['top'][1])for z in (start,end))-1.e-8
            nodes=(p['frames'][start['segments'][0]]['nodes'][0],p['frames'][end['segments'][-1]]['nodes'][1])
            clear=r['span_m']-sum(supports[n]for n in nodes)
            assert abs(clear-5.35)<1e-9,(nodes,clear)
            def sway(a,b,length):
                return 1.4*max(a['Mr_hogging_kNm']+b['Mr_sagging_kNm'],a['Mr_sagging_kNm']+b['Mr_hogging_kNm'])/length
            expected=prior['V_capacity_kN']-sway(base[r['beam'],'START'],base[r['beam'],'END'],5.35)+sway(start,end,5.05)
            assert abs(expected-r['V_capacity_kN'])<1.e-7,(r['beam'],r['zone'],expected,r['V_capacity_kN'])
        shear=max(r['V_analysis_kN'],r['V_capacity_kN'],r.get('V_brace_pull_kN',0))
        tau=(1.05*shear+2*r['T_kNm'])*1000/(800*min(details['top_d_mm'],details['bottom_d_mm']))
        assert abs(tau-r['hoops']['stress_MPa'])<1e-8
        h=r['hoops']
        if 'top_outer'in r:
            assert r['N_compression_kN']==r['N_tension_kN']==0.
            assert abs(r['brace_factor']-prior['brace_factor'])<1.e-9
            assert max(r['use_hogging'],r['use_sagging'])<=r['bending_use']+1.e-8<=1.+1.e-8
            assert abs(r['V_analysis_kN']-prior['V_analysis_kN'])<1.e-9
        schedule.append(dict(floor=round(r['z_m']/3.8),beam=r['beam'],zone=r['zone'],**details,
            Vcapacity_kN=r['V_capacity_kN'],Vanalysis_kN=r['V_analysis_kN'],Vpull_kN=r.get('V_brace_pull_kN',0),T_kNm=r['T_kNm'],revised_end_span=('top_outer'in r),side_each=r['side'][0],side_db_mm=r['side'][1],links=h['legs'],hoop_mm=h['hoop_mm'],pitch_mm=h['spacing_mm'],
            tau_MPa=tau,flexure_use=r['bending_use'],peak_use=r['use'],shear_kN=shear,M_case=r['case'],status='HOLD'))
    for r in c:
        assert r['size_mm']==1300 and r['longitudinal_fy_MPa']==550
        h=r['hoops']
        cg=rc.saved_cage(r)
        pts=routing.points(1300,cg,56)
        rho=len(pts)*math.pi*r['bar_mm']**2/4/1300**2
        assert len(pts)==r['bars']and .01<=rho<=.04 and abs(rho-r['steel_ratio'])<1e-8
        interaction=rc.interaction(1300,1300,[(650+y,math.pi*r['bar_mm']**2/4) for x,y in pts],45,550)
        again=rc.column_use(cg,[r['N_kN']],r['My_kNm'],r['Mz_kNm'],size=1300,edge=56,fck=45,fy=550,height_mm=3800,curve=interaction)
        assert abs(float(again[0])-r['bending_use'])<1.e-6
        columns.append(dict(floor=r['storey'],column=r['column'],x_m=r['x_m'],y_m=r['y_m'],bars=len(pts),db_mm=r['bar_mm'],
                           rings=cg.bundle,bars_per_side=cg.per_side,corner_extra=cg.corner,rho_pct=rho*100,longitudinal_fy_MPa=550,
                           hoop_mm=h['hoop_mm'],legs=h['legs'],pitch_mm=h['spacing_mm'],middle_mm=h['middle_spacing_mm'],
                           confined_mm=h['confined_length_mm'],interaction=r['bending_use'],peak_use=r['use'],case=r['case'],status='HOLD'))
    result=read(out/'Result.csv')[0]
    assert sum(bool(r['reason'])or r['use']>1 for r in b)==int(result['Bflags'])
    assert sum(bool(r['reason'])or r['use']>1 for r in c)==int(result['Cflags'])
    assert sum(r['strong_column']=='FAIL'or r['joint_shear']=='FAIL'for r in j)==int(result['Jflags'])
    r=routing.audit(p,b,c,'Near',out)
    assert int(result['unequal_opposing_bars'])==r['unequal_opposing_bars']
    for k in ('regular_conflicts','geometric_clashes','through_crossings','cross_conflicts','below_25','column_changes'):
        assert int(result[k])==r[k]
    assert abs(max(r['tau_MPa'] for r in schedule)-float(result['peak_tau']))<1e-7
    save(out/'NearBeams.csv',schedule)
    save(out/'NearColumns.csv',columns)
    save(out/'NearJoints.csv',[dict(**r,status='HOLD') for r in j])
    print('Beam, column, joint counts and all sectional checks verified.',result)
if __name__=='__main__':
    assert __debug__
    check(*map(Path,sys.argv[1:]))
