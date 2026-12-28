"""Fixed-action comparison of local details for the 28 apex stress flags. [REF README.md]"""
from pathlib import Path
import csv, hashlib, sys, copy
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import common_design as cm, reinforcement_design as rd, rc_section_design as rc
from components.model.common_sections import CURRENT_STUDY
root=Path(sys.argv[1]).resolve()
dest=Path(sys.argv[2]).resolve()
dest.mkdir(exist_ok=True,parents=True)
prior=Path('docs/validation/20261227_JOINTS_AND_PILOT/Reserve')
def _read(path):
    with path.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def _save(name,rows):
    with (dest/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def _sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def _get():
    assert root.name==CURRENT_STUDY and rd.BUCKLED_SHARE==.54 and rd.MESH_MOMENT==1.005 and rd.MESH_SHEAR==1.02
    parts={}
    for src in _read(prior/'Source.csv'):
        n=src['layout']
        path=root/n
        assert _sha(path/'OpenSees_Complete_Model_Data_V118.json')==src['sha_model']
        latest=max((path/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN').glob('*/Reinforcement_Design.json'))
        assert latest.parent.name=='20261226_235303' and _sha(latest)==src['sha_design']
        p,folders,q=cm._gather(path)
        assert len(folders)==49 and abs(q['force_error_kN'])<1e-7
        parts[n]=p
        print(n,len(folders),flush=True)
    assert len(parts)==7
    return parts
def _case(parts,capped,share):
    rd.MESH_MOMENT=rd.MESH_SHEAR=1.05
    rd.BUCKLED_SHARE=share
    for p in parts.values():
        p.actions.pulls=rd.brace_pulls(p.payload,p.place)
        raw=rd.brace_factors(p.payload,p.actions,p.place)
        p.actions.adjacent=raw if capped else {k:rd.BRACE_NEIGHBOUR for k in raw}
    return cm.combine(parts)
flags={(r['id'],r['zone']):float(r['stress_MPa']) for r in _read(prior/'Flags.csv') if r['scenario']=='apex'}
target={k[0] for k in flags}
assert len(flags)==28 and len(target)==20
def _design(payload,a,m):
    b=rd.design_beams(payload,a,m)
    c,j=rd.design_columns(payload,a,m,b)
    return b,c,j
def _metrics(name,t):
    b,c,j=t
    affected=[r for r in b if r['beam'] in target]
    return dict(case=name,zones=len(b),original_over=sum(r['hoops']['stress_MPa']>4 for r in affected if (r['beam'],r['zone']) in flags),
        beam_flags=sum(bool(r['reason']) or r['use']>1 for r in b),
        column_flags=sum(bool(r['reason']) or r['use']>1 for r in c),
        joint_flags=sum(r['strong_column']=='FAIL' or r['joint_shear']=='FAIL' for r in j),
        scwb_min=min(r['ratio'] for r in j if not r['roof']),column_max=max(r['use'] for r in c),
        stress20_MPa=max(r['hoops']['stress_MPa'] for r in affected),stress_all_MPa=max(r['hoops']['stress_MPa'] for r in b),
        pull20_max=max(r.get('brace_pull_use',0) for r in affected),M20_max=max(r['bending_use'] for r in affected),
        V20_max=max(r['hoops']['use'] for r in affected))
def _assert_baseline(t):
    got={(r['beam'],r['zone']):r['hoops']['stress_MPa'] for r in t[0] if r['reason']}
    assert got.keys()==flags.keys() and max(abs(got[k]-flags[k]) for k in flags)<1e-8
def _widen(p,w):
    for f in p['frames']:
        if f['category']=='BEAM' and str(f['object']) in target:
            f['physical_width_m']=w/1000

def _fixed600(payload,a,m,base):
    # Use the native selector with explicit lower bounds, isolating the 20 whole spans.
    p=dict(payload, frames=[f if f['category']!='BEAM' or str(f['object']) in target else dict(f,category='SKIP') for f in payload['frames']])
    area=16*rc.bar_area(25.)
    least={(i,k):(area,area) for i in target for k in ('START','MIDDLE','END')}
    old=rd.COVER['BEAM'],rd.HOOP_ALLOWANCE
    try:
        rd.COVER['BEAM'],rd.HOOP_ALLOWANCE=30.,12.
        fixed=rd.design_beams(p,a,m,minimum_faces=least)
    finally:
        rd.COVER['BEAM'],rd.HOOP_ALLOWANCE=old
    selected={(r['beam'],r['zone']):r for r in fixed}
    assert len(selected)==60
    for r in fixed:
        assert r['width_mm']==600 and r['depth_mm']==1000 and r['top']==r['bottom']==[16,25.,2]
        h=r['hoops']
        assert (h['hoop_mm'],h['spacing_mm'],h['legs'])==(12.,75.,4) and r['side']==[2,16.]
    b=[selected.get((r['beam'],r['zone']),r) for r in base]
    c,j=rd.design_columns(payload,a,m,b)
    return b,c,j

def _finish(payload,a,m,base,options):
    _assert_baseline(base)
    _widen(payload,600)
    trial=_fixed600(payload,a,m,base[0])
    options['B600_16T25']=trial
    summary=[]
    for name,t in options.items():
        row=_metrics(name,t)
        row.update(zones20_uncapped_over=sum((r['full_rule_use'] or 0)>1 and r['beam'] in target for r in t[0]),
                   zones_all_uncapped_over=sum((r['full_rule_use'] or 0)>1 for r in t[0]),
                   columns_uncapped_over=sum((r['full_rule_use'] or 0)>1 for r in t[1]))
        assert len(t[0])==1786 and len(t[1])==450 and len(t[2])==900
        assert row['beam_flags']==(28 if name=='B550_replay' else 0) and row['column_flags']==row['joint_flags']==0
        summary.append(row)
    _save('Options.csv', summary)
    print(summary[-1],flush=True)
    cols=cm.different_bars(dict(baseline={'columns':base[1]},trial={'columns':trial[1]}))
    assert not cols
    mid={r['beam']:r for r in trial[0] if r['beam'] in target and r['zone']=='MIDDLE'}
    sources={k:','.join('M'+str(i) for i,p in enumerate(a.parts) if r['apex_node'] in p.actions.pulls) for k,r in mid.items()}
    zones=rd.beam_zones(payload,a.pulls)
    compare=[]
    for old,r in zip(base[0],trial[0],strict=True):
        if r['beam'] not in target:
            continue
        i=r['beam']
        assert old['beam']==i and old['zone']==r['zone']
        assert r['V_analysis_kN']==old['V_analysis_kN'] and r['T_kNm']==old['T_kNm'] and r['V_brace_pull_kN']==old['V_brace_pull_kN']
        v=rd.MESH_SHEAR*rc.hoop_shear(r)
        eq=1000*(v+1.6*r['T_kNm']/.6)/(600*920.5)
        assert abs(eq-r['hoops']['stress_MPa'])<1e-9
        # Additional 0.30 screen keeps the gravity term intact.
        share=mid[i]['brace_pull_kN']
        span=next(s for s in zones if s['beam']==i)
        left=span['apex_m']-span['start_m']-(span['half_width_m'][0] or 0)
        right=span['end_m']-span['apex_m']-(span['half_width_m'][1] or 0)
        extra=share*(.70/.483-1)*max(left,right)/(left+right)
        v30=rd.MESH_SHEAR*max(r['V_analysis_kN'],r['V_capacity_kN'],r['V_brace_pull_kN']+extra)
        compare.append(dict(beam=i,level=round(r['z_m']/3.8),zone=r['zone'],original_flag=(i,r['zone']) in flags,
            original_MPa=old['hoops']['stress_MPa'],apex_layouts=sources[i],apex_node=mid[i]['apex_node'],trial_MPa=eq,
            V_analysis_kN=r['V_analysis_kN'],V_capacity_kN=r['V_capacity_kN'],V_pull_plus_gravity_kN=r['V_brace_pull_kN'],
            V_adjusted_kN=v,T_kNm=r['T_kNm'],shear_ratio=r['hoops']['use'],bending_ratio=r['bending_use'],
            pull_ratio=mid[i]['brace_pull_use'],uncapped_bending=r['full_rule_use'],residual030_apex_ratio=mid[i]['brace_pull_code_use'],
            residual030_stress_MPa=(v30+1.6*r['T_kNm']/.6)*1000/(600*920.5)))
    _save('Spans.csv',compare)
    gamma,={f['properties']['weight'] for f in payload['frames'] if f['category']=='BEAM'}
    ledger=[]
    for i,part in enumerate(a.parts):
        label=f'M{i}'
        spans=[f for f in _read(root/label/'ETABS_Frame_End_Offset_Weight_Audit.csv') if f['category']=='BEAM' and f['etabs_object'] in target]
        assert len(spans)==20 and {f['etabs_object'] for f in spans}==target
        length=sum(float(f['reported_clear_length_m']) for f in spans)
        ledger.append(dict(layout=label,cases=len(part.actions.names),apexes=len(part.actions.pulls),
                    modified_apexes=sum(label in names.split(',') for names in sources.values()),beam_count=len(spans),
                    total_clear_m=length,delta_beam_weight_kN=length*.05*1.*gamma))
    _save('Layouts.csv',ledger)
    print(ledger,flush=True)

if __name__=='__main__':
    parts=_get()
    payload=copy.deepcopy(parts['M0'].payload)
    a,m=_case(parts,True,.517)
    options={}
    for width in (550,575,600):
        _widen(payload,width)
        options['B550_replay' if width==550 else f'B{width}_minimum']=_design(payload,a,m)
    _finish(payload,a,m,options['B550_replay'],options)
