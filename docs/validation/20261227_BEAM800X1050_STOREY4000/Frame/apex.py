"""Independent direct RC beam lower bound with no gravity, torsion, or sway demand."""
from collections import defaultdict
import math
from audit import HERE, PULLS, read, write, close

def main():
    assert __debug__
    end=HERE.parent/'Ends'
    rows=read(end,'Ports')
    hashes={r['layout']:r['model_sha256']for r in read(HERE/'Common','Geometry')}
    assert hashes=={r['layout']:r['model_sha256']for r in read(HERE.parent/'Build','Weights')}
    t=.345*math.pi*20*(406.4-20)
    v=.8*t
    bearing=read(end,'Bearing')
    assert bearing
    for r in bearing:
        close(r['tension_limit_kN'],1.375*t)
        close(r['compression_limit_kN'],1.25*t)
    groups=defaultdict(list)
    for r in rows:
        close(float(r['z_m'])+4,r['upper_m'])
        assert r['mode']=='CHS'
        groups[(r['layout'],r['apex'])].append(r)
    assert len(groups)==94 and len({k[1]for k in groups})==56
    screens=[]
    for (layout,node),pair in groups.items():
        a,b=pair
        x,y=map(lambda key:float(a[key])-float(b[key]),('x_m','y_m'))
        close(math.hypot(x,y),6.)
        for ax in ('dx','dy'):
            close(float(a[ax])+float(b[ax]),0.)
        roles=sorted(i['role']for i in pair)
        assert roles in (['Column','Column'],['Column','Wall'])
        for method in (['column_faces']if 'Wall'not in roles else ['wall_line','wall_face']):
            l=2.35
            r={'column_faces':2.35,'wall_line':3.,'wall_face':2.7}[method]
            for tag,mult,share in PULLS:
                unbal=v*mult*(1-share)
                # No gravity, torsion or capacity contribution is included.
                high=unbal*r/(l+r)
                low=unbal*l/(l+r)
                d=1.05*high/3.2
                screens.append(dict(layout=layout,model_sha256=hashes[layout],apex=node,beam_floor=int(a['floor'])+1,
                                    method=method,variant=tag,span_m=l+r,unbalance_kN=unbal,
                                    max_reaction_kN=high,other_reaction_kN=low,
                                    unfactored_d_lower_mm=high/3.2,
                                    d_lower_mm=d,min_width_at_d989_mm=1.05*high*1000/(4*989.),
                                    min_fraction_to_divert_d989=max(0.,1-989./d),over_1005=d>1005,over_1050=d>1050))
    write(HERE/'ApexGeometry.csv',screens)
    summary=[]
    for tag,mult,share in PULLS:
        for method in ('column_faces','wall_line','wall_face'):
            rows=[r for r in screens if r['variant']==tag and r['method']==method]
            assert rows
            summary.append(dict(variant=tag,method=method,pairs=len(rows),unique_beams=len({r['apex']for r in rows}),
                                unbalance_kN=rows[0]['unbalance_kN'],max_reaction_kN=rows[0]['max_reaction_kN'],
                                unfactored_d_lower_mm=rows[0]['unfactored_d_lower_mm'],
                                d_lower_mm=rows[0]['d_lower_mm'],min_width_at_d989_mm=rows[0]['min_width_at_d989_mm'],
                                min_fraction_to_divert_d989=rows[0]['min_fraction_to_divert_d989'],over_1005=rows[0]['over_1005'],over_1050=rows[0]['over_1050']))
    write(HERE/'ApexGeometrySummary.csv',summary)

if __name__=='__main__': main()
