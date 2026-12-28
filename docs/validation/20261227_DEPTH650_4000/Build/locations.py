"""Reassemble the span map and compare the two freshly solved schedules. From repository root."""
import csv, json, math, hashlib, sys
from collections import Counter, defaultdict
from pathlib import Path
from gravity import save
from components.model.outrigger_layout import MODEL, CONFIG
from components.model.common_sections import require_current_study
from components.model.wall_effective_stiffness import torsion_trial

b=Path(__file__).resolve().parent
m=b.parent
reference=m.parent/'U900_4000'
def readcsv(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source(root,layout):
    item,=[r for r in readcsv(root/'Build/SourceWeights.csv') if r['layout']==layout]
    path=root/'Cases'/layout
    p=load(path/MODEL);cfg=load(path/CONFIG)
    assert item['model_sha256']==sha(path/MODEL) and p['config_sha256']==sha(path/CONFIG)
    return item,p,cfg,path

def schedule(p,cfg,path):
    count=Counter()
    nodes=p['nodes']
    grouped=defaultdict(list)
    for f in p['frames']:
        if f['category']=='BEAM':
            grouped[str(f['object'])].append(f)
    qty={str(r['etabs_object']):r for r in readcsv(path/'ETABS_OpenSees_Beam_Weight_Reconciliation.csv')}
    assert len(grouped)==750 and set(grouped)==set(qty)
    rows=[]
    for obj,parts in grouped.items():
        w=cfg['beam_widths_mm'][obj]
        D=cfg['beam_depths_mm'][obj];depth=D/1000
        pts=Counter(v for f in parts for v in f['nodes'])
        assert all(i in (1,2) for i in pts.values())
        a,z=sorted(nodes[str(i)] for i,n in pts.items() if n==1)
        assert math.isclose(math.dist(a,z),6) and a[2]==z[2]
        level=round(a[2]/4)
        assert level in range(1,26) and sum(cfg['storey_heights_mm'][:level])/1000==a[2]
        cnt=qty[obj]
        weight_len=float(cnt['clear_length_m'])
        ends=[float(cnt[k]) for k in ('end_i_m','end_j_m')]
        assert sorted(ends) in ([0.,.65],[.65,.65])
        assert math.isclose(weight_len,6-sum(ends))
        clear=weight_len-.30*ends.count(0.)
        assert clear/4>=depth and .2<=w/1000<=depth and w/D>.30
        for f in parts:
            g=f['properties'];width=w/1000
            assert g['section']==f'Beam {w}*{D}'
            assert math.isclose(g['Iy'],width*depth**3/12) and math.isclose(g['Iz'],depth*width**3/12)
            assert math.isclose(g['A'],width*depth) and math.isclose(g['weight'],24.992618)
        weight=weight_len*depth*24.992618
        assert math.isclose(weight*width,float(cnt['selected_weight_kN']))
        rows.append(dict(level=level,span=obj,axis='X' if a[0]!=z[0] else 'Y',x1=a[0],y1=a[1],x2=z[0],y2=z[1],
            support='wall return' if 0. in ends else 'columns',segments=len(parts),width_mm=w,depth_mm=D,elevation_m=a[2],height_m=cfg["storey_heights_mm"][level-1]/1000,clear_headroom_m=(cfg["storey_heights_mm"][level-1]-D)/1000,
            weight_length_m=round(weight_len,2),face_span_m=round(clear,2),limit_depth_mm=round(clear*250,1),
            beam_kN=weight*width,change_vs_900_kN=weight_len*24.992618*(width*depth-.9*1.05),change_vs_650_kN=weight_len*24.992618*(width*depth-.65*1.05),
            strong_I_m4=g['Iy'],weak_I_m4=g['Iz'],J_m4=g['J']))
        count[level]+=1
    assert len(count)==25 and set(count.values())=={30}
    return sorted(rows,key=lambda r:(r['level'],int(r['span'])))

def main():
    assert __debug__
    require_current_study(m/'Cases')
    widths=load(m/'ScreenWidths.json')
    compare=[]
    saved=None
    for i in range(7):
        name=f'M{i}'
        old,p0,c0,_=source(reference,name)
        new,p1,c1,path=source(m,name)
        assert c0['member_scope']['study']=='U900_4000' and c1['beam_widths_mm']==widths
        assert old['model_sha256']!=new['model_sha256']
        assert p0['supports']==p1['supports'] and p0['nodes'].keys()==p1['nodes'].keys()
        for k,(x,y,z) in p0['nodes'].items():
            lev=round(z/4)
            assert math.dist((x,y,z-.2*(lev>=13)-.2*(lev>=25)),p1['nodes'][k])<1.e-6
        assert c1['beam_depths_mm']==load(m/'Depths.json')
        for collection in ('frames','shells'):
            for f,h in zip(p0[collection],p1[collection],strict=True):
                assert f['nodes']==h['nodes'] and f['object']==h['object'] and f['category']==h['category']
                if f['category']!='BEAM':assert f['properties']==h['properties']
        assert torsion_trial(c0,p0)==torsion_trial(c1,p1)
        for label,v in p0['unfactored_patterns'].items():
            if label!='Self Weight':assert p1['unfactored_patterns'][label]==v
        rows=schedule(p1,c1,path)
        if saved is None:saved=rows
        assert saved==rows
        beam_delta=sum(r['change_vs_900_kN']for r in rows)
        # Two 200 mm reductions over 18 columns and 34 m of wall per level.
        columns_delta=-.4*18*1.3**2*24.992618
        wall_delta=-.4*34*(.564*24.992618+.036*7.85*9.81)
        leg_delta=sum((h['length']-f['length'])*76.972865*f['properties']['A']
          for f,h in zip(p0['frames'],p1['frames'],strict=True) if f['category']=='BRACE')
        delta=beam_delta+columns_delta+wall_delta+leg_delta
        for field in ('full_D_L_kN','active_Table5_kN','dead_kN','capacity_D_halfL_kN'):
            assert abs(float(new[field])-float(old[field])-delta)<1.e-5
        compare.append(dict(layout=name,reference_hash=old['model_sha256'],selective_hash=new['model_sha256'],
            depth_schedule_hash=sha(m/"Depths.json"),beam_delta_kN=beam_delta,columns_delta_kN=columns_delta,wall_delta_kN=wall_delta,brace_host_delta_kN=leg_delta,
            width_schedule_hash=sha(m/'ScreenWidths.json'),gravity_ref_kN=old['full_D_L_kN'],gravity_new_kN=new['full_D_L_kN'],
            seismic_ref_kN=old['active_Table5_kN'],seismic_new_kN=new['active_Table5_kN'],weight_change_kN=delta,
            mass_change_t=delta/9.81,base_beams=sum(w==650 for w in widths.values()),widened=sum(w>650 for w in widths.values())))
    save(b/'Locations.csv',saved)
    save(b/'MassChange.csv',compare)
    save(b/'WidthDistribution.csv',[dict(width_mm=w,spans=list(widths.values()).count(w),
        length_m=sum(r['weight_length_m'] for r in saved if r['width_mm']==w),
        weight_kN=sum(r['beam_kN'] for r in saved if r['width_mm']==w)) for w in sorted(set(widths.values()))])
    print(Counter(widths.values()),compare[0])
if __name__=='__main__':main()
