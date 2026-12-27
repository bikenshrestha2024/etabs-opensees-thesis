"""Deeper common beam alternatives. Keep floor elevation and decrease the soffit."""
from pathlib import Path
import sys,json,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from uniform import ca,rd,rc,change,memoize,set_pull,columns
specs=[(1100,700,.30),(1100,725,.30),(1100,750,.30),(1150,700,.30),(1150,725,.30),(1150,750,.30),(1150,775,.265),(1150,800,.265)]
def run(parts):
    a,m=ca._case(parts,False,.30)
    memoize(a)
    for depth,width,share in specs:
        p=copy.deepcopy(parts['M0'].payload)
        change(p,width,1250,1400)
        for f in p['frames']:
            if f['category']=='BEAM':f['physical_depth_m']=depth/1000
        clear=min(s['end_m']-s['start_m']-sum(h or 0 for h in s['half_width_m']) for s in rd.beam_zones(p))
        assert 4*depth/1000<=clear+1e-9
        set_pull(a,share)
        rd.MESH_MOMENT=rd.MESH_SHEAR=1.05 if share==.30 else 1.10
        b=rd.design_beams(p,a,m)
        c,j=rd.design_columns(p,a,m,b) if share==.30 else columns(p,a,m,b,.95)
        assert len({x['beam']for x in b})==750 and len(c)==450 and len(j)==900
        print(depth,width,len(b),sum(bool(x['reason'])for x in b),max(x['hoops']['stress_MPa'] for x in b),
              max(x['use']for x in c),sum(x['strong_column']=='FAIL' or x['joint_shear']=='FAIL'for x in j),flush=True)
        (ca.dest/f'D{depth}W{width}.json').write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')

def summary(destination):
    import csv,hashlib,math
    rows=[]
    L=math.hypot(3000,3800)
    G,S=3000/L,3800/L
    gamma=24.992618
    for d,w,share in specs:
        f=ca.dest/f'D{d}W{w}.json'
        b,c,j=json.loads(f.read_bytes())
        assert len({r['beam']for r in b})==750 and len(c)==450 and len(j)==900
        tags=[s for r in b for s in r['segments']]
        assert len(tags)==len(set(tags))==3300
        # Compare middle-quarter brace-end reserve with the 70 mm toe recessed.
        hi=(d+279*G+80)/S
        lo=(700+279*S+80)/G
        gap=.375*(L-hi-lo)-610
        r=max(b,key=lambda r:r['hoops']['stress_MPa'])
        rows.append(dict(depth_mm=d,width_mm=w,residual=share,MV=1.05 if share==.30 else 1.10,
            zones=len(b),beam_flags=sum(bool(x['reason'])or x['use']>1 for x in b),
            column_flags=sum(bool(x['reason'])or x['use']>1 for x in c),
            joint_flags=sum(x['strong_column']=='FAIL'or x['joint_shear']=='FAIL'for x in j),
            max_stress_MPa=r['hoops']['stress_MPa'],beam=r['beam'],zone=r['zone'],
            max_beam_use=max(x['use']for x in b),max_column_use=max(x['use']for x in c),
            min_nonroof_scwb=min(x['ratio']for x in j if not x['roof']),
            beam_area_m2=round(d*w/1e6,6),gross_I_over_850=round(w/850*(d/1000)**3,5),
            weight_change_from_850_kN=round((d*w/1e6-.85)*3730*gamma,3),
            depth_limit_mm=1150,seat_reserve_mm=round(gap,4),extra_end_loss_mm=round(.375*(d-1000)/S,4),
            sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    with (Path(destination)/'Depth.csv').open('w',encoding='utf8',newline='') as f:
        table=csv.DictWriter(f,fieldnames=rows[0]);table.writeheader();table.writerows(rows)

if __name__=='__main__':
    run(ca._get())
    summary(sys.argv[3])
