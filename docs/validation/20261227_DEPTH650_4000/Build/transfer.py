"""Map physical span contact with either truss chord. A device uses its actual replacement nodes."""
from collections import defaultdict,Counter
from pathlib import Path
import csv, json, math
from locations import source,readcsv,save,m,b

def contacts(layout):
    stamp,p,cfg,path=source(m,layout)
    legs=[r for r in readcsv(b/'LegsM2M4M6.csv') if r['layout']==layout]
    assert all(r['model_sha256']==stamp['model_sha256'] for r in legs)
    damper={r['source']:[int(r['i']),int(r['j'])] for r in legs}
    node=p['nodes']
    links=defaultdict(list)
    counts=Counter()
    beams=defaultdict(set)
    for f in p['frames']:
        o=str(f['object'])
        if f['category']=='BEAM':
            beams[o].update(f['nodes'])
        if f['category']!='BRACE':continue
        kind='FVD' if o in damper else 'CHS'
        i,j=damper.get(o,f['nodes'])
        x,y,lo=node[str(i)]
        a,z,hi=node[str(j)]
        level=round(max(lo,hi)/4)
        assert math.isclose(abs(lo-hi),3.8) and level in (13,25)
        assert math.isclose(math.dist([x,y],[a,z]),3)
        axis='X' if a!=x else 'Y'
        assert (a==x)!=(z==y)
        for key in (i,j):links[key].append((kind,axis,o))
        counts[level,kind]+=1
    assert len(damper)==sum(n for (_,kind),n in counts.items() if kind=='FVD')
    result={}
    for o,nodes in beams.items():
        xs,ys,levels=zip(*(node[str(v)] for v in nodes))
        assert min(levels)==max(levels)
        endnodes={v for v in nodes if node[str(v)][0] in (min(xs),max(xs)) and node[str(v)][1] in (min(ys),max(ys))}
        axis='Y' if min(xs)==max(xs) else 'X'
        assert len(endnodes)==2
        for kind in ('CHS','FVD'):
            inline={s for n in nodes for k,a,s in links[n] if k==kind and a==axis}
            cross={s for n in nodes for k,a,s in links[n] if k==kind and a!=axis}
            internal=any(k==kind and a==axis for n in nodes-endnodes for k,a,s in links[n])
            role='apex' if internal else 'end' if inline else 'transverse' if cross else 'none'
            result[o,kind]=(role,','.join(sorted(inline)),','.join(sorted(cross)))
    return result,counts

def main():
    assert __debug__
    places=readcsv(b/'Locations.csv')
    assert len(places)==750
    rows=[];schedule=[];group=[]
    for i in range(7):
        model=f'M{i}'
        ties,counts=contacts(model)
        for f in (13,25):
            schedule.append(dict(layout=model,system='outrigger' if f==13 else 'cap',lower_level=f-1,upper_level=f,
                CHS=counts[f,'CHS'],FVD=counts[f,'FVD']))
        for r in places:
            key=r['span']
            out=dict(layout=model,level=r['level'],span=key,width_mm=r['width_mm'],depth_mm=r['depth_mm'],axis=r['axis'])
            for k in ('CHS','FVD'):
                role,inline,cross=ties[key,k]
                out.update({k:role,k+'_inline':inline,k+'_transverse':cross})
            if out['CHS']!='none' or out['FVD']!='none':rows.append(out)
    for f in range(1,26):
        spans=[r for r in places if int(r['level'])==f]
        counts=Counter(int(r['width_mm']) for r in spans)
        direct={r['span']for r in rows if int(r['level'])==f and set((r['CHS'],r['FVD'])) & {'end','apex'}}
        wide={r['span']for r in spans if int(r['width_mm'])>650}
        group.append(dict(level=f,elevation_m=spans[0]["elevation_m"],height_m=spans[0]["height_m"],deep=sum(r["depth_mm"]=="1150" for r in spans),role={12:'Outrigger lower',13:'Outrigger upper',24:'Cap lower',25:'Cap upper',
             11:'Below outrigger',14:'Above outrigger',23:'Below cap'}.get(f,'Ordinary'),in_plane_contacts=len(direct),
             widened=len(wide),widened_with_contact=len(direct&wide),**{f'n{w}':counts[w] for w in range(650,1101,50)},
             beam_weight_kN=sum(float(r['beam_kN'])for r in spans)))
    save(b/'TrussLocations.csv',schedule);save(b/'JointMap.csv',rows);save(b/'FloorWidths.csv',group)
    print(*[g for g in group if g['role']!='Ordinary'],sep='\n')
if __name__=='__main__':main()
