"""Recompute RC frame demand with the full Annex B 6.2 factor. See README.md."""
from pathlib import Path
import sys,copy,json,functools
import numpy as np
sys.path.insert(0,str(Path('docs/validation/20261227_TRANSFER_CHECK/Shear').resolve()))
import check_apex as ca
rd,rc,cm=ca.rd,ca.rc,ca.cm
root=ca.root
dest=ca.dest

def change(p,width,small,big):
    for row in p['frames']:
        cat=row['category']
        if cat=='BEAM': row['physical_width_m']=width/1000
        elif cat=='COLUMN':
            x,y=p['nodes'][str(row['nodes'][0])][:2]
            if y not in (0,18): continue
            s=small if x in (0,24) else big
            row['physical_width_m']=row['physical_depth_m']=s/1000

def memoize(a):
    # The axial and moment arrays are invariant for the same face coordinates.
    native=a.bending_sets
    @functools.lru_cache(None)
    def cached(i,c,at,f):return native(i,list(c),at=at,factor=f)
    a.bending_sets=lambda i,c,at=None,factor=None:cached(i,tuple(c),at,factor)
    return cached

def set_pull(a,share):
    rd.BUCKLED_SHARE=share
    a.pulls={}
    for part in a.parts:
        for k,v in rd.brace_pulls(part.payload,part.place).items():
            a.pulls[k]=max(v,a.pulls.get(k,0))

def save(name,rows):
    b,c,j=rows
    assert (len(b),len(c),len(j))==(1786,450,900)
    assert len({r['beam'] for r in b})==750 and len({r['segment'] for r in c})==450
    print(name,sum(bool(r['reason']) for r in b),sum(bool(r['reason']) for r in c),
          max(r['hoops']['stress_MPa'] for r in b),max(r['use'] for r in c),flush=True)
    (dest/(name+'.json')).write_text(json.dumps(rd._clean(rows),allow_nan=False),encoding='utf8')

def columns(p,a,m,b,target):
    # Select for a tighter interaction target then re-evaluate each retained cage
    # with the original, unmodified interaction kernel at the same loads.
    original=rc.column_use
    try:
        rc.column_use=lambda *args,**kw: original(*args,**kw)/target
        c,_=rd.design_columns(p,a,m,b)
    finally:
        rc.column_use=original
    return rd.design_columns(p,a,m,b,fixed_cages={r['segment']:r for r in c})

def main():
    assert rc.COLUMN_RATIOS==(.01,.04) and rc.BEAM_MAX_RATIO==.025 and rd.BRACE_NEIGHBOUR==2.75
    parts=ca._get()
    assert list(parts)==[f'M{i}' for i in range(7)]
    payload=copy.deepcopy(parts['M0'].payload)
    a,m=ca._case(parts,True,.517)
    replay=ca._design(payload,a,m)
    ca._assert_baseline(replay)
    patch=copy.deepcopy(payload)
    ca._widen(patch,600)
    ref=ca._fixed600(patch,a,m,replay[0])
    assert [sum((r['full_rule_use'] or 0)>1 for r in z) for z in ref[:2]]==[122,36]
    save('Local600',ref)
    del a
    a,m=ca._case(parts,False,.517)
    assert {v for part in a.parts for v in part.actions.adjacent.values()}=={2.75}
    assert len(a.names)==287 and all(len(part.actions.names)==41 for part in a.parts)
    memoize(a)
    for width in (550,650):
        p=copy.deepcopy(payload)
        change(p,width,1100,1250)
        save(f'Original{width}',ca._design(p,a,m))
    for width,share in ((650,.517),(700,.517),(750,.30),(800,.30),(850,.30),(850,.265),(900,.265)):
        p=copy.deepcopy(payload)
        change(p,width,1250,1400)
        set_pull(a,share)
        save(f'U{width}_{round(1000*share)}',ca._design(p,a,m))
    # Preserve both original and higher estimates of shear and bending.
    rd.MESH_MOMENT=rd.MESH_SHEAR=1.10
    b=rd.design_beams(p,a,m)
    c,j=columns(p,a,m,b,.95)
    save('Reserve900',(b,c,j))
if __name__=='__main__':
    main()
