"""Check closed histories only, using Review 53 support identities and geometry.

[REF docs/source/docs/validation/20261230_REVIEW54/axial54.py.md]
See README_axial.md for the separate grade and strain assumptions.
"""
import argparse
import csv
import math
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "20261230_REVIEW53"))
from columns53 import PUBLIC, audit, code, np, old, psutil, save, trial

PREV = PUBLIC / "REVIEW_53"
PINS = dict(ColumnBase53="1f0804fde651a1a58919a6e76846cf417a3721eebbd9e25a41102fa580bafd8f",
            ColumnFloor53="cf2621cb1e2f552eb0dce0cbdd9b9e8ae45654a364a46bb45f8c4028f8493e3a")


def previous(name):
    path = PREV / (name+".csv")
    audit.sha(path,PINS[name])
    return audit.rows(path)


def options(level):
    if level <= 12:
        return [(1400,56,f) for f in ((65,70) if level <= 5 else (60,65,70))]
    return [(1300,40 if level <= 14 else 28,45)]


def curves(b, count, fck):
    """One symmetric perimeter. Second curve limits extreme compression strain to .002."""
    _, section, tie = trial(b,count)
    steps = count//4
    y = np.linspace(76.,b-76.,steps+1)
    areas = np.full(len(y),2*code.bar_area(40))
    areas[[0,-1]] = (steps+1)*code.bar_area(40)
    assert math.isclose(areas.sum(),section.area)
    ref = code.interaction(b,b,list(zip(y,areas)),fck,550)
    if fck == 45:
        np.testing.assert_allclose(ref,section.curve,atol=1.e-5,rtol=1.e-6)
    # Same design stress and bar law, including displaced concrete. No plateau beyond .002.
    axis = b*np.geomspace(.005,1.e4,720)[:,None]
    def strain(depth):
        return .002*(1-depth/axis)
    def stress(e):
        return code.CONCRETE_FACTOR*fck*(1-(1-np.clip(e/.002,0,1))**2)
    strips = (np.arange(320)+.5)*b/320
    fc = stress(strain(strips))*b*b/320
    es = strain(y)
    fs = (code.steel_stress(es,550)-stress(es))*areas
    n = (fc.sum(axis=1)+fs.sum(axis=1))/1.e3
    m = (fc@(b/2-strips)+fs@(b/2-y))/1.e6
    assert np.all(np.diff(n)>0)
    tie.update(fck_MPa=fck)
    tie["Ash_mm2"] *= fck/45
    tie["ash_use"] = tie["Ash_mm2"]/tie["provided_mm2"]
    # Keep the same project shear ceiling and omit the concrete contribution.
    del tie["shear_limit_kN"]
    return section,ref,(n,m),tie


def reactions(h, clock, refs):
    path = h/"Support_Reaction_History.csv"
    digest, = set(q["support_sha256"] for q in refs.values())
    audit.sha(path,digest)
    with path.open(encoding="utf-8-sig") as stream:
        header = next(csv.reader(stream))
        a = np.loadtxt(stream,delimiter=",")
    assert a.shape==(len(clock),193) and len(refs)==18 and np.isfinite(a).all()
    np.testing.assert_allclose(a[:,0],clock,atol=1.e-6,rtol=0.)
    return {name:tuple(a[:,header.index("N"+q["node"]+"_"+key)] for key in ("FZ_kN","MX_kNm","MY_kNm"))
            for name,q in refs.items()}


def critical(a, names, ends):
    i,j = np.unravel_index(a.argmax(),a.shape)
    return a[i,j],names[j],ends[j],i


def one(loaded,job,level,idx,base,refs,option,definition):
    _,g,_,_,peaks,fields,matrix,sel,data,start,_ = loaded
    b,count,fck = option
    cage,ref,low,_ = definition
    height = 3800 if level in (13,25) else 4000
    delta = max(13-level,0)*4*(1.4**2-1.3**2)*25
    names = [g["members"][j] for j in idx]
    assert len(set(names))==18
    assert all(fields[j+1]==f"C{name}_S{level}_N_kN" for name,j in zip(names,idx))
    n = matrix[:,1+idx]
    peak,col,_,step = critical(n,names,[""]*18)
    channels = g["channels"]
    ns = -data[:,idx,channels.index("N")].astype(float)
    np.testing.assert_allclose(ns,n[sel],rtol=1.e-6,atol=1.e-4)
    def use(axial,my,mz,curve=ref):
        u = code.column_use(cage,axial,my,mz,size=b,edge=56,fck=fck,fy=550,height_mm=height,curve=curve)
        assert np.isfinite(u).all()
        return u
    # Base I uses the actual concurrent support result. All other ends retain envelopes.
    feet = level==1
    if feet:
        fz,mx,my = [np.column_stack([base[name][k] for name in names]) for k in range(3)]
        np.testing.assert_allclose(fz-n,np.broadcast_to([float(refs[name]["support_weight_kN"]) for name in names],n.shape),
                                   rtol=0,atol=.0001)
        for value,channel in ((-my,"MY_I"),(mx,"MZ_I")):
            np.testing.assert_allclose(value[sel],data[:,idx,channels.index(channel)],rtol=1.e-6,atol=1.e-5)
        ui = use(n,-my,mx)
        ui_low = use(n,-my,mx,low)
        ui_stress = use(1.05*(n+delta),-1.05*my,1.05*mx,low)
        imax,iname,_,itime = critical(ui,names,["I"]*18)
    keep = [1] if feet else [0,1]
    mult = len(keep)
    ends = ["IJ"[k] for name in names for k in keep]
    labels = [name for name in names for k in keep]
    y,z = [data[:,idx,:][:,:,[channels.index(f"M{a}_{e}") for e in "IJ"]].reshape(len(sel),-1).astype(float)
           for a in "YZ"]
    us = use(np.repeat(ns,2,axis=1),y,z)
    sample,sname,send,stime = critical(us,[name for name in names for k in "IJ"],list("IJ")*18)
    cap = peaks[2,idx,:,:][:,keep,4:6].reshape(-1,2)*1.00001+.0001
    def envelope(curve,factor=1.,add=0.):
        axial = factor*(n+add)
        e = use(np.repeat(axial,mult,axis=1),cap[:,0]*factor,cap[:,1]*factor,curve)
        return np.maximum(e,np.repeat(use(axial,0.,0.,curve),mult,axis=1))
    ub = envelope(ref)
    represented = us[:,1::2] if feet else us
    assert (represented<=ub[sel]+.00001).all()
    bound,bname,bend,_ = critical(ub,labels,ends)
    limit = .4*fck*b*b/1000
    low_bound = float(envelope(low).max())
    stress_bound = float(envelope(low,1.05,delta).max())
    return dict(storey=level,size_mm=b,bars=count,fck_MPa=fck,job=job,states=len(n),columns=len(names),
                compression_kN=peak,axial_column=col,axial_s=start+matrix[step,0],ref040=peak/limit,
                added_kN=delta,ref040_plus=1.05*(peak+delta)/limit,required_MPa_plus=1.05*(peak+delta)*1000/(.4*b*b),
                samples=us.size,sample_max=sample,sample_column=sname,sample_end=send,sample_s=start+matrix[sel[stime],0],
                base_states=n.size if feet else 0,base_max=imax if feet else "",base_column=iname if feet else "",
                base_s=start+matrix[itime,0] if feet else "",other_bound=bound,bound_column=bname,bound_end=bend,
                pmm=max(imax,bound) if feet else bound,base_002=ui_low.max() if feet else "",other_002=low_bound,
                pmm_002=max(ui_low.max(),low_bound) if feet else low_bound,base_002_plus=ui_stress.max() if feet else "",
                other_002_plus=stress_bound,pmm_002_plus=max(ui_stress.max(),stress_bound) if feet else stress_bound)


def run(outputs):
    base53 = [r for r in previous("ColumnBase53") if r["option"]=="1400-56Ø40"]
    prior = {(int(r["storey"]),r["option"]):r for r in previous("ColumnFloor53")}
    definitions = {opt:curves(*opt) for opt in sorted(set(o for l in range(1,26) for o in options(l)))}
    rows = []
    for case in old.sources(outputs):
        assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        job = case["job"]
        loaded = old.load(outputs,case)
        _,g,_,full,_,_,matrix,sel,_,_,h = loaded
        levels = np.array([1+full["storey_of"][str(tag)] for tag in g["tags"]])
        refs = {r["column"]:r for r in base53 if r["job"]==job}
        base = reactions(h,matrix[:,0],refs)
        for level in range(1,26):
            idx = np.where(levels==level)[0]
            for opt in options(level):
                rows.append(one(loaded,job,level,idx,base,refs,opt,definitions[opt]))
        print(job,"complete",flush=True)
    floors = []
    for level in range(1,26):
        for b,count,f in options(level):
            group = [r for r in rows if r["storey"]==level and r["fck_MPa"]==f]
            assert len(group)==len(set(q["job"] for q in group))==9
            def highest(k):
                return max(group,key=lambda q:q[k])
            axial = highest("compression_kN")
            p,lo,stress = [highest(k) for k in ("pmm","pmm_002","pmm_002_plus")]
            tie = definitions[b,count,f][-1]
            saved = prior[level,tie["option"]]
            assert math.isclose(axial["compression_kN"],float(saved["compression_kN"]))
            if f==45:
                assert math.isclose(p["pmm"],float(saved["upper_bound"]),rel_tol=1.e-6)
            controlling = dict(storey=level,size_mm=b,bars=count,fck_MPa=f,intervals=len(group),
                               compression_kN=axial["compression_kN"],axial_job=axial["job"])
            for k in ("axial_column","axial_s","ref040","added_kN","ref040_plus","required_MPa_plus"):
                controlling[k] = axial[k]
            shear = max(float(saved[k]) for k in ("recorded_kN","V_analysis_kN","V_capacity_kN","V_sway550_kN"))
            assert math.isclose(shear/tie["steel_only_kN"],float(saved["steel_only_use"]),rel_tol=1.e-6)
            floors.append(dict(**controlling,samples=sum(q["samples"] for q in group),sample_max=highest("sample_max")["sample_max"],
                               base_states=sum(q["base_states"] for q in group),base_max=highest("base_max")["base_max"],
                               other_bound=highest("other_bound")["other_bound"],pmm=p["pmm"],pmm_job=p["job"],
                               pmm_002=lo["pmm_002"],job_002=lo["job"],pmm_002_plus=stress["pmm_002_plus"],
                               job_002_plus=stress["job"],V_kN=shear,steel_use=shear/tie["steel_only_kN"],
                               steel_use_plus=1.05*shear/tie["steel_only_kN"],ash_use=tie["ash_use"],
                               beam_margin_mm=saved["beam_margin_mm"]))
    assert len(floors)==44 and len(rows)==396
    assert all(q["base_states"]==431496 for q in floors if q["storey"]==1)
    return {"AxialFloor54":floors,"AxialCases54":rows,"AxialTies54":[q[-1] for q in definitions.values()]}


def transition(outputs):
    """Supplement S13-14 only, keeping the original M45 reference and varying bar count."""
    prior = {(int(r["storey"]),r["option"]):r for r in previous("ColumnFloor53")}
    choices = {opt:curves(*opt) for opt in ((1300,48,45),(1300,52,45))}
    rows = []
    for case in old.sources(outputs):
        assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        loaded = old.load(outputs,case)
        _,g,_,full,_,_,_,_,_,_,_ = loaded
        levels = np.array([1+full["storey_of"][str(tag)] for tag in g["tags"]])
        for level in (13,14):
            idx = np.where(levels==level)[0]
            for opt,definition in choices.items():
                tie = definition[-1]
                q = one(loaded,case["job"],level,idx,None,None,opt,definition)
                saved = prior[level,tie["option"]]
                q.update(steel_pct=tie["steel_pct"],clear_mm=tie["clear_mm"],legs=tie["legs"],
                         pitch_mm=tie["pitch_mm"],link_mm=tie["link_mm"],h_mm=tie["h_mm"],
                         ash_use=tie["ash_use"],steel_use_plus=1.05*float(saved["steel_only_use"]),
                         beam_margin_mm=saved["beam_margin_mm"])
                rows.append(q)
    for level in (13,14):
        for opt,definition in choices.items():
            group = [r for r in rows if r["storey"]==level and r["bars"]==opt[1]]
            saved = prior[level,definition[-1]["option"]]
            assert len(group)==9 and math.isclose(max(r["pmm"] for r in group),float(saved["upper_bound"]),rel_tol=1.e-6)
            print(level,opt[1],*(max(r[k] for r in group) for k in ("sample_max","pmm","pmm_002","pmm_002_plus")))
    return {"AxialTransition54":rows}


def schedule(dest):
    """Pick one option per storey without pooling intervals or replacing the screened alternatives."""
    prior = {(int(r["storey"]),r["option"]):r for r in previous("ColumnFloor53")}
    records = [r for key in ("Cases","Transition") for r in audit.rows(dest/f"Axial{key}54.csv")]
    result = []
    for level in range(1,26):
        b = 1400 if level<=12 else 1300
        count = 56 if level<=12 else 52 if level<=14 else 28
        grade = 70 if level<=5 else 65 if level<=12 else 45
        selected = [r for r in records if (int(r["storey"]),int(r["size_mm"]),int(r["bars"]),int(r["fck_MPa"]))
                    == (level,b,count,grade)]
        assert len(selected)==len({q["job"] for q in selected})==9
        def highest(k):
            return max(selected,key=lambda q:float(q[k]))
        axial = highest("compression_kN")
        p,lo,stress = [highest(k) for k in ("pmm","pmm_002","pmm_002_plus")]
        tie = curves(b,count,grade)[-1]
        saved = prior[level,tie["option"]]
        assert float(saved["compression_kN"])==float(axial["compression_kN"]) and int(tie["legs"])==8
        shear = max(float(saved[k]) for k in ("recorded_kN","V_analysis_kN","V_capacity_kN","V_sway550_kN"))
        is_base = level==1 and float(p["base_max"])>=float(p["other_bound"])
        row = dict(storey=level,size_mm=b,bars=count,bar_mm=40,fck_MPa=grade,intervals=len(selected),
                   compression_kN=axial["compression_kN"],axial_job=axial["job"])
        for key in ("axial_column","axial_s","ref040","added_kN","ref040_plus","required_MPa_plus"):
            row[key] = axial[key]
        row.update(samples=sum(int(q["samples"]) for q in selected),sample_max=highest("sample_max")["sample_max"],
                   base_states=sum(int(q["base_states"]) for q in selected),
                   base_max=highest("base_max")["base_max"] if level==1 else "",
                   other_bound=highest("other_bound")["other_bound"],pmm=p["pmm"],pmm_job=p["job"],
                   pmm_column=p["base_column"] if is_base else p["bound_column"],
                   pmm_end="I" if is_base else p["bound_end"],basis="Concurrent" if is_base else "Bound",
                   pmm_002=lo["pmm_002"],job_002=lo["job"],pmm_002_plus=stress["pmm_002_plus"],
                   job_002_plus=stress["job"],V_kN=shear,steel_use=shear/tie["steel_only_kN"],
                   steel_use_plus=1.05*shear/tie["steel_only_kN"],beam_margin_mm=saved["beam_margin_mm"])
        for key in ("steel_pct","clear_mm","link_mm","legs","pitch_mm","h_mm","Ash_mm2","provided_mm2","ash_use"):
            row[key] = tie[key]
        result.append(row)
    assert sum(q["samples"] for q in result)==2595600 and sum(q["base_states"] for q in result)==431496
    return {"AxialSchedule54":result}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs",type=Path)
    parser.add_argument("destination",type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--transition",action="store_true")
    modes.add_argument("--schedule",action="store_true")
    args = parser.parse_args()
    if sys.platform=="win32":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    dest = args.destination.resolve()
    assert not dest.is_relative_to(args.outputs.resolve()/"OutriggerBeams")
    if args.schedule:
        assert not (dest/"AxialSchedule54.csv").exists()
        tables = schedule(dest)
    elif args.transition:
        assert not (dest/"AxialTransition54.csv").exists()
        tables = transition(args.outputs.resolve())
    else:
        assert not any(dest.glob("Axial*54.csv"))
        tables = run(args.outputs.resolve())
    assert not any(k.startswith("openseespy") for k in sys.modules)
    dest.mkdir(parents=True,exist_ok=True)
    for name,rows in tables.items():
        save(dest/(name+".csv"),rows)
        print(name,len(rows))
