"""Local Roof800 Fe550 section and positioning search, using kN, kNm, mm and MPa."""
import sys, math, itertools, json
from pathlib import Path
from functools import lru_cache
from dataclasses import dataclass
from collections import Counter,defaultdict
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import rc_section_design as rc, reinforcement_design as rd
from forces import save
root=Path(__file__).resolve().parent

@dataclass(frozen=True)
class Cage:
    name:str
    per_side:int
    diameter:float
    @property
    def count(self):return len(points(self))
    @property
    def area(self):return sum(rc.bar_area(db)for x,y,db in points(self))
    @property
    def bundle(self):return 1
    @property
    def corner(self):return 0

@lru_cache(None)
def points(c):
    d=c.diameter
    h=594-d/2
    layout=[(h,396,108)]
    if c.name=='B':layout=[(h,486,396,108)]
    if c.name=='C':layout=[(h,486,396,108),(486,396,108)]
    if c.name=='D':layout=[(574,474,374,145),(474,374,145),(374,145)]
    out=set()
    for i,grid in enumerate(layout):
        for y in grid:
            if i==2 and y==374:continue
            db=36 if c.name=='D' and (i==2 or (i==1 and y==474)) else d
            for sx,sy in itertools.product((-1,1),repeat=2):
                out.add((sx*grid[0],sy*y,db))
                out.add((sy*y,sx*grid[0],db))
    assert min(math.hypot(x-u,y-v)-(d1+d2)/2-max(40,1.5*max(d1,d2))for (x,y,d1),(u,v,d2)in itertools.combinations(out,2))>=-1.e-9
    return tuple(sorted(out))
CAGES=(Cage('A',6,36.),Cage('B',8,36.),Cage('C',8,36.),Cage('D',8,40.))

@lru_cache(None)
def curve(size,c,edge,fck,fy):
    assert (size,edge,fck,fy)==(1300,56,45,550)
    rows=defaultdict(float)
    for x,y,d in points(c):rows[650+y]+=rc.bar_area(d)
    return rc.interaction(1300,1300,list(rows.items()),45,550)

@lru_cache(None)
def lanes(cages,d,gap):
    block={(x,r)for c in cages for x,y,r in points(c)}
    forbid=sorted((x-(r+d)/2-gap,x+(r+d)/2+gap) for x,r in block)
    lim=359-d/2
    bars=[]
    at=-lim
    while at<=lim:
        for a,b in forbid:
            if a<at<b:at=b
        if at>lim:break
        bars.append(at)
        at+=d+max(25,d)
    if bars:assert min(abs(x-y)-(r+d)/2 for x in bars for y,r in block)>=gap
    return tuple(bars)

@dataclass(frozen=True)
class Face:
    count:int
    diameter:float
    outer:int
    shift:float
    extra:float=0.
    @property
    def area(self):return rc.bar_area(self.diameter)*self.count
    @property
    def layers(self):return 1+int(self.count>self.outer)
    def positions(self,edge=41.):
        db=self.diameter
        y=edge+self.shift+db/2
        data=[(y,self.outer*rc.bar_area(db))]
        if self.layers==2:data.append((y+db+max(25,db)+self.extra,(self.count-self.outer)*rc.bar_area(db)))
        return data

@lru_cache(None)
def depth(f):
    return 1000.-sum(y*a for y,a in f.positions())/f.area

@lru_cache(None)
def strength(t,b):
    return float(rc.moment_capacity(rc.beam_curve(800,1000,t,b,41,45,550),0))

@lru_cache(None)
def menu(shift,tracks,dual,small):
    out=[]
    for d in ((20,25,32,36,40) if small else (32,36,40)):
        fit=min(tracks,int((718+max(25,d))//(d+max(25,d))))
        for k in range(2,fit+1):
            for extra in ([0]+list(range(1,k+1)) if dual else [0]):
                f=Face(k+extra,d,k,shift)
                if rc.beam_minimum_ratio(45,550)*800*depth(f)<=f.area<=.025*800*depth(f):
                    out.append(f)
    return sorted(out,key=lambda f:(f.area,f.layers,-f.outer))

def candidates(z,shift,tracks,dual=False,small=False,mid=False,floor=0,extra=0):
    v=max(z['V'],z['pull'])
    low=(1.05*v+2*z['T'])/3.2
    faces=[f for f in menu(shift,tracks,dual,small)if depth(f)>=low and f.area>=floor]
    if extra:faces=[Face(f.count,f.diameter,f.outer,f.shift,extra)if f.layers==2 else f for f in faces]
    def keep(A):
        return [f for f in faces if max(0.,A-200)/.46<=f.area<=max(4200,floor+2500,A*3.2)] if not mid else faces
    A,B=z['A'],z['B']
    hits=[]
    for h,s in itertools.product(keep(A),keep(B)):
        if not mid and s.area<h.area/2:continue
        hcap=strength(h,s)
        if hcap<A:continue
        scap=strength(s,h)
        if scap<B:continue
        cap=(3.2*min(depth(h),depth(s))-2*z['T'])/1.05-z['gravity']
        use=max(A/hcap,B/scap)
        cost=(h.count+s.count)*1.0+(h.area+s.area)/4000+1.*(h.layers+s.layers-2)+.5*(h.diameter!=s.diameter)
        if use>.98:cost+=20*(use-.98)
        hits.append((h,s,hcap,scap,cap,use,cost))
    return sorted(hits,key=lambda x:x[-1])

def optimize(q,shift,targets,dual=False,small=False):
    left,right=[candidates(q['zone'][k],shift,n,dual,small,extra=42 if (q['corner'] and q['axis']==0 and n==8 and round(q['z']/3.8)==12)else 0)for k,n in zip(('START','END'),targets)]
    if not left or not right:return
    min_sway=1.4*max(min(x[2]for x in left)+min(y[3]for y in right),min(x[3]for x in left)+min(y[2]for y in right))/q['L']
    left=[x for x in left if x[4]>=min_sway]
    right=[x for x in right if x[4]>=min_sway]
    if not left or not right:return
    middle='MIDDLE'in q['zone']
    if middle:
        mid=candidates(q['zone']['MIDDLE'],shift,10,False,False,True)
        if not mid:return
    best=1.e8
    choice=None
    for x in left:
        if x[-1]+right[0][-1]>best:break
        for y in right:
            fit=x[-1]+y[-1]
            if fit>best:break
            sway=1.4*max(x[2]+y[3],x[3]+y[2])/q['L']
            if min(x[4],y[4])<sway:continue
            floor=.25*max(x[0].area,y[0].area)
            if min(f.area for f in (x[0],x[1],y[0],y[1]))<floor:continue
            selected={'START':x,'END':y}
            if middle:
                required=0 if 'apex' not in q else q['need']-(x[2]*q['right']+y[2]*q['left'])/q['clear']
                take=next((v for v in mid if v[4]>=sway and min(v[0].area,v[1].area)>=floor and v[3]>=required),None)
                if not take:continue
                selected['MIDDLE']=take
                fit+=take[-1]
            fit+=max(0.,max(sway/v[4] for v in selected.values())-.97)*10.
            if fit<best:
                best=fit
                choice=selected
    return choice



def search(data):
    found={}
    stage=Counter()
    for q in data:
        axis=q['axis']
        x,y=q['xy'][0]
        high=round(q['z']/3.8)in (12,13)
        if high or any('apex'in item and item['z']==q['z']for item in data):
            shift=(0 if x in (6,12,18) else 53) if axis else (0 if y in (6,12) else 108 if x in (0,18) else 65)
        else:shift=65 if axis else 0
        if round(q['z']/3.8)==12:
            shift=(0 if x in (6,12,18) else 43) if axis else (0 if y in (6,12) else 145)
        targets=[10 if (xx in (6,12,18)and yy in (6,12)) else 7 if xx in (6,12,18) or (xx in (0,24)and yy in (0,18)) else 8 for xx,yy in q['xy']]
        trials=[(shift,targets,False,False),(shift,targets,True,False),(shift,[max(v,8)for v in targets],False,False),
                (shift,[max(v,8)for v in targets],False,True),(shift,[max(v,8)for v in targets],True,False),
                (shift,[max(v,8)for v in targets],True,True),
                (0,[max(v,8)for v in targets],True,False),(0,[max(v,8)for v in targets],True,True),
                (0,[12,12],True,True)]
        for k,trial in enumerate(trials):
            selected=optimize(q,*trial)
            if selected:break
        else:
            print('NOT FOUND',q['beam'],q,flush=True)
            continue
        stage[k]+=1
        found[q['beam']]=selected
        if k>1:print(q['beam'],k,'shift',trial[0],[(z,[(f.count,f.diameter,f.outer)for f in row[:2]]) for z,row in selected.items()],flush=True)
    print('Search',len(found),stage,flush=True)
    return found
