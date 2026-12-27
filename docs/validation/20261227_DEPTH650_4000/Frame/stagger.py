"""Route bottom layers in unlike-depth joints with reference to the common slab top."""
from dataclasses import replace
import itertools
from design import depth,strength
import direct

def mixed_options(z,shift,tracks,dual,small,pitch=130,relax=False):
    # The 100 mm soffit step permits both lower layers of the deeper beam to
    # pass below the shallow beam. Keep the shallow outer 65 mm in from its
    # face, the deeper outer 0 mm in, and the deeper lower inner layer 80 mm
    # from its outer. The two upper layers retain the usual interleaving.
    assert all(s['mixed_depth'] for s in z['stations'])
    assert shift in (-4,0,65)
    width=z["width"]
    v=max(z['V'],z['pull'])
    low=max((1.05*max(q['V'],q['pull'])+(1600./q['width'])*q['T'])/(4.*q['width']/1000)for q in z["stations"])
    faces=[replace(f,extra=pitch-f.diameter-max(25,f.diameter)) if f.layers==2 and pitch else f
           for f in direct.menu(shift,tracks,dual,small,width)]
    bottom=[replace(f,extra=80-f.diameter-max(25,f.diameter)) if f.layers==2 else f for f in faces]
    faces=[f for f in faces if (relax or depth(f)>=low) and f.area<=.025*width*depth(f)]
    bottom=[f for f in bottom if (relax or depth(f)>=low) and f.area<=.025*width*depth(f)]
    def keep(a,which):
        return [f for f in which if max(0.,a-200)/.46<=f.area<=max(3950,a*3.35)]
    hits=[]
    for h,s in itertools.product(keep(z['A'],faces),keep(z['B'],bottom)):
        if s.area<h.area/2:continue
        mu=strength(h,s,width)
        if any(strength(h,s,q['width'])<q['A']for q in z['stations']):continue
        mv=strength(s,h,width)
        if any(strength(s,h,q['width'])<q['B']for q in z['stations']):continue
        cost=(h.count+s.count)+(h.area+s.area)/4500+1.5*(h.layers+s.layers-2)+.6*(h.diameter!=s.diameter)
        cost+=25*max(0,max(max(q['A']/strength(h,s,q['width']),q['B']/strength(s,h,q['width']))for q in z['stations'])-.985)
        hits.append((h,s,mu,mv,cost))
    return sorted(hits,key=lambda x:x[-1])
