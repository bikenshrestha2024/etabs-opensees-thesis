"""Staggered X–Y–Y–X layers at the four floor-12 wall corners, ordinary bars only."""
from unittest.mock import patch
import direct

def corner(q,i):
    x,y=q['xy'][i]
    return q['z']==48 and x in (6,18) and y in (6,12)

def route(data,original=direct.route,local=True,verbose=True,allow_exceedance=False):
    # The x-bar outer layer is at 37 mm (25 cover + 12 link) and occupies [37,69].
    # The y-bars start at 94. Two Ø40 layers with 40 mm gap reach 214 mm.
    # X layer two starts at 239, leaving 25 mm clear even for the largest y-bars.
    props,options,menu=direct.properties,direct.options,direct.menu
    def special(q,i):
        if corner(q,i):
            return (-4,10013) if q['axis']==0 else (53,20013)
        return props(q,i)
    def choose(z,shift,tracks,dual,small,pitch=130,relax=False):
        if tracks<10000:
            return options(z,shift,tracks,dual,small,pitch,relax)
        x=tracks==10013
        def filtered(*args):
            return [face for face in menu(*args)if face.diameter in ((32,) if x else (32,36,40))]
        with patch.object(direct,'menu',filtered):
            return options(z,shift,13,dual,False,202 if x else 0,relax)
    with patch.object(direct,'properties',special),patch.object(direct,'options',choose):
        return original(data,local,verbose,allow_exceedance)
