"""Read-only independent checks on all ten trial families and joint projections."""
import csv,json,math,sys
from pathlib import Path

def rows(path):
    with path.open(encoding="utf-8-sig")as f:return list(csv.DictReader(f))
def failed(r):return bool(r["reason"]) or r["use"] is None or r["use"]>1

def review(dest,build):
    assert len(rows(build/'BeamCages.csv'))==1786 and len(rows(build/'ColumnCages.csv'))==450
    sources=rows(dest/'Sources.csv')
    assert len(sources)==7 and sum(int(r["folders"])for r in sources)==343
    trials={r["trial"]:r for r in rows(dest/'Trials.csv')}
    assert set(trials)==set("Full517 Full300 Fe550 Cap300 Cap517 Bars300 Rings300 ShiftX ShiftY Priority300".split())
    routes={r["trial"]:r for r in rows(dest/'Routes.csv')}
    assert set(routes)==set("Rings300 ShiftX ShiftY Priority300".split())
    control=json.loads((dest/'Raw/Full300.json').read_bytes())[0]
    actions={(r["beam"],r["zone"]):(r["T_kNm"],r["V_analysis_kN"],r.get("V_brace_pull_kN"))for r in control}
    assert len(actions)==1786
    for name,summary in trials.items():
        b,c,j=json.loads((dest/'Raw'/(name+'.json')).read_bytes())
        assert (len(b),len(c),len(j))==(1786,450,900)
        assert len({i for r in b for i in r['segments']})==sum(len(r['segments'])for r in b)==3300
        assert len({r["beam"]for r in b})==750 and len({r['column']for r in c})==450
        assert len({(r['node'],r['direction'])for r in j})==900
        assert sum(map(failed,b))==int(summary["failed_B"])
        assert sum(map(failed,c))==int(summary["failed_C"])
        assert sum(r["strong_column"]=="FAIL" or r["joint_shear"]=="FAIL"for r in j)==int(summary["failed_J"])
        for r in c:
            area=math.pi*r['bar_mm']**2/4*r['bars']
            assert r["size_mm"]==1300 and .01<=area/1300**2<=.04
            assert abs(area/1300**2-r['steel_ratio'])<1e-9
        for r in b:
            if name in routes or name=='Bars300':
                assert (r['T_kNm'],r['V_analysis_kN'],r.get('V_brace_pull_kN'))==actions[r['beam'],r['zone']]
            assert r['width_mm']==800 and r['depth_mm']==1000
            depths=[]
            for face in ('top','bottom'):
                n,d,k=r[face]
                assert n%k==0 and (800-82-(n//k)*d)/(n//k-1)>=max(d,25)-1e-8
                depth=1000-41-r.get('inward_mm',0)-d/2-(k-1)*(d+max(25,d))/2
                depths.append(depth)
                assert n*math.pi*d*d/4<=.025*800*depth+1e-8
            equivalent=1.05*max(r['V_analysis_kN'],r['V_capacity_kN'],r.get('V_brace_pull_kN',0))+2*r['T_kNm']
            tau=equivalent*1000/(800*min(depths))
            assert abs(tau-r['hoops']['stress_MPa'])<1e-8
        if name in routes:
            lane=rows(dest/f'Lanes_{name}.csv')
            cross=rows(dest/f'Crossings_{name}.csv')
            assert len(cross)==900 and len(lane)==1800
            assert len({(q['node'],q['face'],q['axis']) for q in lane})==1800
            if name!='Rings300':assert min(float(r['min_XY_mm']) for r in cross)>=32-1e-8
            for r in lane:
                if r['trial_gap_mm']=='':continue
                vals=list(map(float,r['trial_xverse_mm'].split()))
                db=float(r['db_mm'])
                assert len(vals)==int(r['tracks'])
                assert all(abs(v)<=400-41-db/2+1e-3 for v in vals)
                assert all(v-u>=db+max(db,25)-1.1e-3 for u,v in zip(vals,vals[1:]))
        print(name,'checked',summary['failed_B'],summary['failed_C'],summary['failed_J'])

if __name__=='__main__':
    assert __debug__
    review(*map(Path,sys.argv[1:]))
