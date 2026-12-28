"""Independent corrected receiver centroid list, preserving the solved Mass.csv unchanged."""
from pathlib import Path
from collections import defaultdict,Counter
from math import pi,isclose
import json,hashlib
from mass import read,save,here as OUT

H=3.8
# Receiver/support locations are offsets DOWN from upper floor. Heel locations are UP from lower floor.
SIDE=H-(.140+1.500/2)
HEAD=H-(1.000+.050+.590/2)
STEEL=7.85*9.81
RC=24.992618

def run():
    assert __debug__ and isclose(SIDE,2.910) and isclose(HEAD,2.455)
    old=read(OUT/'InitialMass.csv')
    rows=read(OUT/'InitialSummary.csv')
    ports=read(OUT.parents[1]/'Roof800/Ends/Ports.csv')
    assert len(rows)==7 and len(ports)==376
    data=[];totals=[];levels=[]
    for i,r in enumerate(rows):
        m=r['layout']
        assert m=='M'+str(i)
        base=OUT.parents[1]/'Roof800/U800'/m
        model=json.loads((base/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
        cfg=json.loads((base/'OpenSees_Complete_Model_Config_V118.json').read_bytes())
        assert cfg['core_trial']['resize']['beam_m']==[.8,1.]
        assert hashlib.sha256((base/'OpenSees_Complete_Model_Data_V118.json').read_bytes()).hexdigest()==r['parent_sha256']
        xyz=model['nodes']
        oldmap={a['node']:float(a['added_kN']) for a in old if a['layout']==m}

        arms=[q for q in ports if q['layout']==m]
        buckets=defaultdict(Counter)
        seen=set();pairs=Counter()
        level=0.
        for q in arms:
            a,b=q['foot'],q['upper']
            assert xyz[a][2]>0 and abs(xyz[b][2]-xyz[a][2]-H)<1.e-5
            assert all(abs(x-y)<1.e-6 for x,y in zip(xyz[a][:2],xyz[b][:2]))
            assert all(abs(float(q[k])-xyz[a][j])<1.e-5 for j,k in enumerate(('x_m','y_m','z_m')))
            pairs[q['apex']]+=1
            def add(name,w,h):
                nonlocal level
                assert w>0 and 0<h<H
                buckets[a][name]+=w*(1-h/H)
                buckets[b][name]+=w*h/H
                level+=w*(xyz[a][2]+h)
            add('box_kN',(.3*1.5-.17*1.32)*4.4*STEEL,SIDE)
            add('head_kN',(1.3*.59-1.*.39)*.85*STEEL/2,HEAD)
            # Keep the upper allowance at the head and split two seats and four keys out of the heel allowance.
            # The remaining heel reserve stays at the reaction point as a provisional centroid.
            add('apex_fittings_kN',40.,HEAD)
            key=(2*.39*.56*.44+4*pi*.18**2/4*.56)*STEEL
            add('heel_fittings_kN',key,SIDE)
            if q['role']=='Column':
                add('heel_fittings_kN',45.-key,.720*H/3)
                if a not in seen:
                    add('sleeve_bottom_kN',(1.44**2-1.3**2)*1.675*STEEL,.8625)
                    add('sleeve_top_kN',(1.6**2-1.3**2)*1.075*STEEL,2.2375)
                    add('diaphragm_net_kN',1.3**2*.4*(STEEL-RC),1.4)
                    seen.add(a)
            else:
                assert q['role']=='Wall'
                add('heel_fittings_kN',45.-key,.5*H/3)
                add('post_kN',.4*.56*2.75*STEEL,1.4)
                add('return_net_kN',.3*.060*2.75*(STEEL-RC),1.4)
        assert all(v==2 for v in pairs.values())
        assert set(buckets)==set(oldmap)
        fields=list(old[0])[4:]
        floor=Counter()
        for n,parts in sorted(buckets.items(),key=lambda kv:int(kv[0])):
            kN=sum(parts.values())
            floor[round(xyz[n][2]/H)]+=kN-oldmap[n]
            data.append(dict(layout=m,node=n,added_kN=kN,z_m=xyz[n][2],**{k:parts[k] for k in fields}))
        levels.extend(dict(layout=m,floor=k,delta_kN=floor[k],delta_t=floor[k]/9.81) for k in sorted(floor))
        assert abs(sum(floor.values()))<1.e-6
        total=sum(sum(v.values()) for v in buckets.values())
        assert abs(total-float(r['added_kN']))<1.e-6
        assert abs(level-sum(xyz[n][2]*sum(v.values()) for n,v in buckets.items()))<1.e-5
        delta=level-sum(xyz[n][2]*v for n,v in oldmap.items())
        totals.append(dict(**{**r,'added_kN':total},peak_floor_shift_kN=max(map(abs,floor.values()),default=0.),
            increase_kNm=delta,receiver_z_change_m=delta/total if total else 0.,side_m=SIDE,head_m=HEAD,
            status='Updated vertical split only. Hardware positions provisional.'))
        print(m,round(total,3),round(delta,3),dict(floor))
    save('MassHeight',data);save('SummaryHeight',totals);save('FloorHeight',levels)
if __name__=='__main__':run()
