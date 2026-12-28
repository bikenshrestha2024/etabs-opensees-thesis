"""Sensitivity in selector thresholds only. All retained demands and reported capacities stay unscaled."""
import inspect
from functools import wraps
CAP=.95

def threshold(fn,before,after):
    source=inspect.getsource(fn)
    assert source.count(before)==1
    ns=fn.__globals__.copy()
    exec(compile(source.replace(before,after),'Sensitivity/'+fn.__name__+'.py','exec'),ns)
    return ns[fn.__name__]

def install(direct,rd,rc):
    ordinary_options=direct.options
    ordinary_middle=direct.candidates
    @wraps(ordinary_options)
    def support(z,*args,**kwargs):
        return [v for v in ordinary_options(z,*args,**kwargs)
                if max(z['A']/v[2], z['B']/v[3])<=CAP]
    @wraps(ordinary_middle)
    def middle(*args,**kwargs):
        return [v for v in ordinary_middle(*args,**kwargs) if v[5]<=CAP]
    direct.options=support
    direct.candidates=middle
    rd.design_columns=threshold(rd.design_columns, 'used(c, k).max() <= 1', 'used(c, k).max() <= .95')
    rc.select_beam_hoops=threshold(rc.select_beam_hoops,
        'legs * bar_area(dia) / pitch >= per_mm and 2 * bar_area(dia) / pitch >= outer',
        '.95 * legs * bar_area(dia) / pitch >= per_mm and .95 * 2 * bar_area(dia) / pitch >= outer')
