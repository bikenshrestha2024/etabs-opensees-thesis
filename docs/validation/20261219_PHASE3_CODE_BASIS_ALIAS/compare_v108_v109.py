import itertools, math, json
import sys, importlib.util, pathlib
# Usage: python3 compare_v108_v109.py <path to old legacy_code_basis.py> <output json>  (run from repo root, PYTHONPATH=.)
import components.equivalent_static.code_basis as N
_spec = importlib.util.spec_from_file_location("legacy_v108_old", sys.argv[1])
L = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(L)
def run(f,*a,**k):
    try: return ("ok",f(*a,**k))
    except Exception as e: return ("err",type(e).__name__)
def close(a,b):
    if isinstance(a,float) and isinstance(b,(int,float)): return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)
    if isinstance(a,dict) and isinstance(b,dict): return all(k in b and close(a[k],b[k]) for k in a)
    if isinstance(a,(list,tuple)) and isinstance(b,(list,tuple)): return len(a)==len(b) and all(close(x,y) for x,y in zip(a,b))
    return a==b
diffs={}; n=0
def cmp(name,*a,**k):
    global n; n+=1
    x=run(getattr(L,name),*a,**k); y=run(getattr(N,name),*a,**k)
    if not (x[0]==y[0] and close(x[1],y[1])):
        diffs.setdefault(name,[]).append((repr(a)[:80],repr(k)[:120],repr(x)[:160],repr(y)[:160]))
Ts=[0.0,0.05,0.1,0.3,0.5,0.7,1.0,1.5,2.0,2.5,3.0,4.0,6.0,-0.1]
for T in Ts:
    cmp("esm_period_exponent",T)
    for s in "ABCDE": cmp("esm_spectral_shape_factor",T,s)
for c in ["beam","rc_beam","column","rc_column","wall","wall_cracked","cracked_wall","wall_uncracked","uncracked_wall","masonry","masonry_wall","flat_slab","steel","Beam"," column "]:
    for st in ["ultimate","serviceability","ULS","bad"]: cmp("flexural_stiffness_modifier",c,st)
for H in [10,15,16,30,39.9,40,45]:
    for T in [0.3,0.5,0.8]:
        for ls in ["ULS","SLS","uls","X"]:
            for irr in [None,True,False]: cmp("esm_eligibility",H,T,ls,irr)
for occ in ["storage","other","residential","STORAGE","x"]: cmp("live_load_factor",occ)
for p in ["Dead","SDL","Live","Roof Live","Storage","LL_storage","Wall"]:
    for r in [False,True]: cmp("mass_source_factor",p,r)
for ns in range(1,8):
    st=[{"height_m":3.0*(i+1),"dead_load_kN":1000.0+50*i,"live_load_kN":200.0} for i in range(ns)]
    for s in "ABCD":
        for T in [0.0,0.2,0.6,1.2,2.8]:
            for ls in ["ULS","SLS"]:
                for irr in [None,False,True]:
                    cmp("calculate_esm",st,period_s=T,soil_type=s,zoning_factor_z=0.35,importance_factor_i=1.25,limit_state=ls,irregular=irr)
report={"old_module":sys.argv[1].split("/scratchpad/")[-1],"comparisons":n,
 "differences":{k:{"count":len(v),"examples":[list(r) for r in v[:3]]} for k,v in diffs.items()},
 "calculate_esm_differences_with_T_not_0":sum("'period_s': 0.0" not in r[1] for r in diffs.get("calculate_esm",[]))}
json.dump(report,open(sys.argv[2],"w"),indent=1)
print(json.dumps({k:report[k] for k in ("comparisons","calculate_esm_differences_with_T_not_0")}),{k:v["count"] for k,v in report["differences"].items()})
