"""Build the all-member trial audit. Invoke from the repository root after uniform.py."""
import csv,sys,json,hashlib
from pathlib import Path

from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import rc_section_design as rc
raw,dest=map(Path,sys.argv[1:])
dest.mkdir(exist_ok=True,parents=True)
def save(name,rows):
    with (dest/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def load(name):return json.loads((raw/(name+'.json')).read_text(encoding='utf8'))
def face(r,k):return rc.Face(*r[k])
def rho(r):
    side=2*r['side'][0]*rc.bar_area(r['side'][1])
    return 100*(side+sum(face(r,k).area for k in ('top','bottom')))/(r['width_mm']*r['depth_mm'])
def demand(x):return (x['full_rule_use'] or 0)
def bars(r):
    if 'top' in r:
        def text(v):return f'{v[0]}T{v[1]:g}/{v[2]}L'
        return text(r['top'])+' + '+text(r['bottom'])
    return f"{r['bars']}T{r['bar_mm']:g} bundle {r['bundle']} extra {r['corner_bars']}"
def links(r):
    h=r['hoops']
    return f"{h['legs']}L T{h['hoop_mm']:g} at {h['spacing_mm']:g}"
def marks(b,c):
    return {('B',r['beam'],r['zone']):r for r in b}|{('C',r['column'],r['storey']):r for r in c}
def outcome(name,b,c,j):
    bcrit=max(b,key=lambda r:r['hoops']['stress_MPa'])
    ccrit=max(c,key=lambda r:r['use'])
    share=int(name.split("_")[1])/1000 if "_" in name else dict(Reserve900=.265).get(name,.517)
    assert max(max(abs(r['N_compression_kN']),abs(r['N_tension_kN'])) for r in b)<1e-8
    assert len(marks(b,c))==2236
    assert all(0.01<=r['steel_ratio']<=.04 for r in c)
    pctFace=max(100*face(r,k).area/(r['width_mm']*rc.effective_depth(r['depth_mm'],face(r,k),41)) for r in b for k in ('top','bottom'))
    assert pctFace<=2.5 and max(map(rho,b))<=4.4
    return dict(trial=name,share=share,beam_MV=1.1 if name=='Reserve900' else 1.05,widths_mm='/'.join(str(int(x)) for x in sorted(set(r['width_mm'] for r in b))),
        column_lines=' / '.join(f'{int(k)}x{n//25}' for k,n in sorted(Counter(r['size_mm'] for r in c).items())),
        B_fail=sum(bool(r['reason']) or r['use']>1 or demand(r)>1 for r in b),
        C_fail=sum(bool(r['reason']) or r['use']>1 or demand(r)>1 for r in c),
        joint_fail=sum(r['joint_shear']=='FAIL' or r['strong_column']=='FAIL' for r in j),
        max_B_stress_MPa=bcrit['hoops']['stress_MPa'],stress_beam=bcrit['beam'],zone=bcrit['zone'],
        max_B_native_M=max(r['bending_use'] for r in b),max_B_hoops=max(r['hoops']['use'] for r in b),
        max_B_pull=max(r.get('brace_pull_use',0) for r in b),max_B_shear_MPa_limit=4,
        max_B_full_275=max(map(demand,b)),max_B_face_pct=pctFace,max_B_gross_pct=max(map(rho,b)),B_above4=sum(rho(r)>4.0 for r in b),
        max_C_use=ccrit['use'],critical_C=ccrit['column'],C_case=ccrit['case'],max_C_full_275=max(map(demand,c)),
        max_C_gross_pct=100*max(r['steel_ratio'] for r in c),max_C_Ash=max(r['hoops']['ash_needed_mm2']/r['hoops']['ash_provided_mm2'] for r in c),
        min_SCWB_nonroof=min(r['ratio'] for r in j if not r['roof']),max_joint_V_over_Vjc=max(r['joint_shear_kN']/r['joint_strength_kN'] for r in j),
        max_joint_As_ratio=max(r['joint_steel_needed_mm2']/r['joint_steel_provided_mm2'] for r in j))
def main():
    trials=['Local600','Original550','Original650','U650_517','U700_517','U750_300','U800_300','U850_300','U850_265','U900_265','Reserve900']
    rows=[]
    for name in trials:
        if (raw/(name+'.json')).is_file():
            rows.append(outcome(name,*load(name)))
    save('Trials.csv',rows)
    assert len(rows)==len(trials)
    old=marks(*load('Local600')[:2])
    flags={k:v for k,v in old.items() if demand(v)>1}
    assert Counter(k[0] for k in flags)=={'B':122,'C':36}
    b,c,j=load('Reserve900')
    new=marks(b,c)
    orig=marks(*load('Original550')[:2])
    out=[]
    for k,v in sorted(flags.items()):
        x=new[k]
        assert not x['reason'] and demand(x)<=1 and x['use']<=1
        out.append(dict(kind=k[0],object_id=k[1],zone_or_storey=k[2],old_full_275=demand(v),redesigned_original550_use=orig[k]['use'],
                        old_bars=bars(v),reserve_bars=bars(x),reserve_links_mm=links(x),new_full_275=demand(x),
                        reserve_native_use=x['use'],reserve_shear_MPa=x['hoops']['stress_MPa'],flexure_reference=x['case']))
    save('Recheck.csv',out)
    schedules=[]
    for r in sorted(c,key=lambda r:(r['x_m'],r['y_m'],r['storey'])):
        h=r['hoops']
        row=dict(x_m=r['x_m'],y_m=r['y_m'],square_mm=r['size_mm'],bars=bars(r),steel_pct=r['steel_ratio']*100,
                 links_mm=links(r),mid_spacing_mm=h['middle_spacing_mm'],confined_mm=h['confined_length_mm'])
        if not schedules or any(schedules[-1][k]!=v for k,v in row.items()):
            schedules.append(row|dict(first=r['storey'],last=r['storey'],max_use=r['use']))
        else:
            last=schedules[-1]
            assert last['last']==r['storey']-1
            last.update(last=r['storey'],max_use=max(r['use'],last['max_use']))
    assert sum(v['last']-v['first']+1 for v in schedules)==450
    save('ColumnLines.csv',schedules)
    groups=Counter((bars(v),links(v),v['side'][0],v['side'][1]) for v in b)
    save('BeamCages.csv',[dict(top_plus_bottom=k[0],links_mm=k[1],side_count_each=k[2],side_dia_mm=k[3],zone_count=n)for k,n in sorted(groups.items())])
    files=[Path('components/nbc105')/(f+'.py') for f in ('common_design','reinforcement_design','rc_section_design')]
    files+=[Path('docs/validation/20261227_TRANSFER_CHECK/Shear/check_apex.py'),Path('docs/validation/20261227_JOINTS_AND_PILOT/Reserve/Source.csv')]
    files+=list(sorted(raw.glob('*.json')))
    save('Sources.csv',[dict(source=f.name if f.parent==raw else f.as_posix(),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in files])
if __name__=='__main__':main()
