"""Local selective scheduled b x D Fe550 section and positioning search, using kN, kNm, mm and MPa."""
import sys, math, itertools, json
from pathlib import Path
from functools import lru_cache
from dataclasses import dataclass
from collections import Counter,defaultdict
from unittest.mock import patch
import numpy as np
_repo=Path.cwd()
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    _repo=Path(__file__).resolve().parents[3]/'kobe-y-drift-nltha-speed'
if not (_repo/'components/nbc105/rc_section_design.py').is_file():
    raise RuntimeError('Run from the project repository root')
sys.path.insert(0,str(_repo))
from components.nbc105 import rc_section_design as rc, reinforcement_design as rd
from forces import save
import fast
ACTIVE_DEPTH=1050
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
def lanes(cages,d,gap,width):
    block={(x,r)for c in cages for x,y,r in points(c)}
    forbid=sorted((x-(r+d)/2-gap,x+(r+d)/2+gap) for x,r in block)
    lim=(width/2-41)-d/2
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
    section_depth:float=1050.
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
    return f.section_depth-sum(y*a for y,a in f.positions())/f.area

@lru_cache(None)
def strength(t,b,width):
    assert t.section_depth==b.section_depth
    return float(fast.capacity(t.section_depth,t,b,width))

@lru_cache(None)
def menu(shift,tracks,dual,small,width):
    out=[]
    for d in ((20,25,28,32,36,40) if small else (32,36,40)):
        fit=min(tracks,int((width-2*41+max(25,d))//(d+max(25,d))))
        for k in range(2,fit+1):
            for extra in ([0]+list(range(1,k+1)) if dual else [0]):
                f=Face(k+extra,d,k,shift,section_depth=ACTIVE_DEPTH)
                if rc.beam_minimum_ratio(45,550)*width*depth(f)<=f.area<=.025*width*depth(f):
                    out.append(f)
    return sorted(out,key=lambda f:(f.area,f.layers,-f.outer))

def candidates(z,shift,tracks,dual=False,small=False,mid=False,floor=0,extra=0,relax=False):
    width=z["width"]
    v=max(z['V'],z['pull'])
    low=(1.05*v+(1600./width)*z['T'])/(4.*width/1000)
    faces=[f for f in menu(shift,tracks,dual,small,width)if (relax or depth(f)>=low) and f.area>=floor]
    if extra:faces=[Face(f.count,f.diameter,f.outer,f.shift,extra,f.section_depth)if f.layers==2 else f for f in faces]
    def keep(A):
        return [f for f in faces if max(0.,A-200)/.46<=f.area<=max(4200,floor+2500,A*3.2)] if not mid else faces
    A,B=z['A'],z['B']
    hits=[]
    for h,s in itertools.product(keep(A),keep(B)):
        if not mid and s.area<h.area/2:continue
        hcap=strength(h,s,width)
        if hcap<A:continue
        scap=strength(s,h,width)
        if scap<B:continue
        cap=(4.*width/1000*min(depth(h),depth(s))-(1600./width)*z['T'])/1.05-z['gravity']
        use=max(A/hcap,B/scap)
        cost=(h.count+s.count)*1.0+(h.area+s.area)/4000+1.*(h.layers+s.layers-2)+.5*(h.diameter!=s.diameter)
        if use>.98:cost+=20*(use-.98)
        hits.append((h,s,hcap,scap,cap,use,cost))
    return sorted(hits,key=lambda x:x[-1])
