"""Check whether rearranging bars alone could clear the flagged uncapped column P-M pairs.

This is a fixed-action sensitivity only. Checks every signed and spectral combination,
including isolated frame actions, for the columns flagged by the uncapped branch.
Actual links, beam crossings, joint shear and changed stiffness are outside this screen.
"""
from types import SimpleNamespace
from itertools import product
import math
import numpy as np
from audit import HERE, read, write
from design import CAGES,curve
from families import replay
from forces import rd,rc
from run import configure

def cages(size):
    for outer_d,inner_d in product((36,40),repeat=2):
        for no,ni in product(range(6,17),range(4,15)):
            a=56+outer_d/2
            b=a+100
            eo=(size-2*a)/(no-1)
            ei=(size-2*b)/(ni-1)
            if not 2.5*outer_d<=eo<=270 or not 2.5*inner_d<=ei<=270:
                continue
            total=4*((no-1)*rc.bar_area(outer_d)+(ni-1)*rc.bar_area(inner_d))
            if not .01<=total/size**2<=.04:
                continue
            layers=[]
            for count,d,r in ((no,outer_d,a),(ni,inner_d,b)):
                layers.extend((y,rc.bar_area(d)*(count if j in (0,count-1) else 2)) for j,y in enumerate(np.linspace(r,size-r,count)))
            assert math.isclose(sum(x for y,x in layers),total)
            yield dict(size_mm=size,outer_bars=4*(no-1),outer_d_mm=outer_d,inner_bars=4*(ni-1),inner_d_mm=inner_d,
                       outer_pitch_mm=eo,inner_pitch_mm=ei,steel_mm2=total,rho=total/size**2),layers

def usage(q,cage,p,size):
    return rc.column_use(cage,-q[:,0],q[:,1],q[:,2],size=size,edge=56,fck=45,fy=550,height_mm=4000,curve=p)

def load(folder):
    failed=[r for r in read(folder,'Columns')if r['reason']or float(r['use'])>1]
    if not failed:return [],[]
    cases=[[]for _ in failed]
    for source in read(folder,'Sources'):
        name=source['layout']
        p,a,m=replay(name,source,folder.parent/'Direct')
        a.adjacent={k:rd.BRACE_NEIGHBOUR for k in rd.brace_factors(p,a,m)}
        for actions,row in zip(cases,failed,strict=True):
            idx=m[int(row['segment'])]
            assert row['column']==str(a.frames[idx]['object'])
            actions.append(a.bending_sets(idx,[0,4,5])[0])
    cases=[np.concatenate(x)for x in cases]
    for r,x in zip(failed,cases,strict=True):
        cage,=[it for it in CAGES if it.name==r['cage']]
        old=usage(x,cage,curve(1300,cage,56,45,550),1300)
        np.testing.assert_allclose(old.max(),float(r['bending_use']),rtol=1.e-8)
    return failed,cases

def main():
    configure()
    folder=HERE/'Common/AnnexB'
    failed,cases=load(folder)
    if not failed:
        print('No flagged columns')
        return
    rows=[]
    indices=np.cumsum([0]+list(map(len,cases)))[:-1]
    q=np.concatenate(cases)
    for size in range(1300,1651,50):
        candidates=[]
        for d,layers in cages(size):
            p=rc.interaction(size,size,layers,45,550)
            all_uses=usage(q,SimpleNamespace(area=d['steel_mm2']),p,size)
            peaks=np.maximum.reduceat(all_uses,indices)
            k=peaks.argmax()
            candidates.append(dict(**d,combinations=len(all_uses),governing_column=failed[k]['column'],
                governing_floor=failed[k]['storey'],peak_PM=float(peaks[k]),flags=sum(peaks>1),original_columns=len(failed),
                note='Fixed forces on flagged columns only. New dimensions require full analysis.'))
        assert candidates
        rows.append(min(candidates,key=lambda r:(r['flags'],r['peak_PM'],r['steel_mm2'])))
        print(size,rows[-1]['flags'],rows[-1]['peak_PM'],flush=True)
        if rows[-1]['peak_PM']<=.95:break
    write(folder/'TwoLayerColumnScreen.csv',rows)

if __name__=='__main__':main()
