"""Recheck the uncapped shared schedule after changes to the four floor-12 corners.

This reads the verified signed force and quarter-frame archives. No global
analysis is repeated, and no action, width or material factor is modified.
"""
import argparse
from unittest.mock import patch
import orchestrate as job
import floor12,stagger
from run import HERE, direct, f
from design import CAGES, lanes
import audit

def router(branch):
    # Use the original column selection to restrict the beam track count. The
    # final verification repeats the geometric checks with the revised cages.
    index={g.name:g for g in CAGES}
    limits={}
    for row in audit.read(branch,'Lanes'):
        key=int(row['node']),'XY'.index(row['axis'])
        bars=tuple(index[k]for k in row['cages'].split())
        limits[key]=bars
    assert len(limits)==900
    original,props=direct.options,direct.properties
    mixed=set()
    for table in ('Crossings','WallCrossings'):
        for row in audit.read(branch,table):
            if f.depth_map()[row['X']]!=f.depth_map()[row['Y']]:
                mixed.add(int(row['node']))
    assert mixed
    def specials(z,*args):
        if any(s.get('mixed_depth')for s in z['stations']):
            return stagger.mixed_options(z,*args)
        return original(z,*args)
    def route(data):
        pressure=[q for q in data if any(floor12.corner(q,i)for i in (0,1))]
        other=[q for q in data if q not in pressure]
        assert len(pressure)in (0,8)
        widths={}
        for q in data:
            for i in range(2):
                key=direct.key(q,i)
                q['zone'][direct.S[i]]['mixed_depth']=key[0]in mixed
                width=q['zone'][direct.S[i]]['width']
                widths[key]=min(width,widths.get(key,width))
        def tracks(q,i):
            s,n=props(q,i)
            key=direct.key(q,i)
            if key[0]in mixed:s=0 if q['depth']==1150 else 65
            if key in limits:
                capacity=len(lanes(limits[key],40,25,widths[key]))
                n=min(n,capacity)
            return s,n
        with patch.object(direct,'properties',tracks),patch.object(direct,'options',specials):
            # Solve all connected spans together so opposing bars at each
            # column remain identical, including inner-to-outer transitions.
            return floor12.route(data,allow_exceedance=True)
    return route

def finish(common,parts,sources,basic,geometry):
    branch=common/'AnnexB'
    dest=HERE/'Detail'
    dest.mkdir(exist_ok=True)
    (dest/'Inputs').mkdir(exist_ok=True)
    job.write_sources(dest,geometry,sources)
    with patch.object(direct,'route',router(branch)):
        r=job.design_set(dest,'AnnexB',parts,sources)
    f.save(dest/'Audit.csv',[r])
    rows=[q for q in audit.read(dest/'AnnexB','WallCrossings') if int(q['storey'])==12]
    assert len(rows)==8 and min(float(r['gap_mm'])for r in rows)>=25.
    print('Minimum cross gap at the four wall corners, mm',min(float(r['gap_mm'])for r in rows),flush=True)

if __name__=='__main__':
    with patch.object(job,'alternatives',finish):
        job.resume()
