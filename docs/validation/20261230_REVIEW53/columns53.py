"""Offline PMM and shear comparisons for nine closed intervals. See README_columns.md.

[REF docs/source/docs/validation/20261230_REVIEW53/columns53.py.md]
"""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_REVIEW52"))
import columns52 as old
from columns52 import PUBLIC, audit, np, psutil, rc
from base52 import spans
from beams52 import LINEAR
from components.nbc105 import rc_section_design as code, reinforcement_design as rd

# Width, equal Ø40 count and first storey screened.
GRID = ((1300,24,8),(1300,28,8),(1300,40,1),(1300,48,1),(1300,52,1),
        (1350,56,1),(1400,56,1),(1400,60,1))
KEYS = {"193","199","985","240","1010","1009","1003","55","999","20","48"}
BASE = "Installed"
SIZES = (1300,1350,1400)


def save(path, rows):
    with path.open("x", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    assert len(audit.rows(path)) == len(rows)


def tie_data(option, section, max_bar, link, legs, pitch, h):
    b = section.size
    effective = b - 56 - max_bar/2
    area = code.bar_area(link)
    provided = legs*area/pitch
    ash = max(.18*((b/(b-80))**2-1),.05) * pitch*h*45/415
    rho = 100*section.area/b**2
    vsteel = code.STEEL_FACTOR * code.STIRRUP_FY_LIMIT * provided * effective/1000
    ceiling = code.table_20(45)*b*effective/1000
    concrete = code.table_19(100*section.area*.5/(b*effective),45)*b*effective/1000
    return dict(option=option, size_mm=b, bars=section.bars, max_bar_mm=max_bar, steel_pct=rho,
                link_mm=link, pitch_mm=pitch, legs=legs, h_mm=h, Ash_mm2=ash, provided_mm2=area,
                ash_use=ash/area, pitch_use=pitch/min(b/4,8*max_bar,100),
                min_link_use=.4*b/(code.STEEL_FACTOR*code.STIRRUP_FY_LIMIT*provided),
                shear_limit_kN=min(ceiling, concrete+vsteel), steel_only_kN=min(vsteel,ceiling))


def trial(b, count):
    # 40 mm cover, Ø16 links and 20 mm bar radius. Keep the project 56 mm edge.
    n, e = count//4, b/2-76
    assert count == 4*n
    points = []
    for i in range(n):
        x = round(-e + 2*e*i/n, 7)
        for y,z in ((x,-e),(e,x),(-x,e),(-e,-x)):
            points.append((y,z,code.bar_area(40)))
    section = rc.section(b,points)
    step = 2*e/n
    count_step = min(2,math.floor((300-72)/step))
    assert count_step >= 1 and step-40 >= 40
    h = count_step*step+72
    legs = 1+math.ceil(n/count_step)
    key = f"{b}-{count}Ø40"
    row = tie_data(key,section,40,16,legs,75,h)
    row.update(clear_mm=step-40,cover_mm=40,support_step=count_step)
    assert 1 <= row["steel_pct"] <= 4 and h <= 300
    return key,section,row


def baseline_steel(design):
    rows = {}
    for key,title in old.OPTIONS.items():
        c = design["sections"][key]
        pts = [tuple(p) for p in json.loads(c["fibres_y_z_mm_area_mm2"])]
        largest = round(max(math.sqrt(4*a/math.pi) for _,_,a in pts))
        link, legs, pitch = [int(float(c[f])) for f in ("link_mm","legs_y","pitch_mm")]
        assert c["legs_y"] == c["legs_z"] and float(c["cover_mm"])==40
        section = rc.section(1300,pts)
        # Nominal centre spacing estimate only for historical ties.
        rows[key] = tie_data(f"Existing {title}",section,largest,link,legs,pitch,(1220-link)/(legs-1)+link)
        rows[key].update(clear_mm="",cover_mm=40,support_step="")
    return rows


def linear_demands(root):
    """Use all seven common T1 saved V-analysis and V-capacity rows, retaining higher Fe550 sway demand."""
    cm = root / "OutriggerBeams/T1/Nonlinear_M0_M6"
    model = audit.read(cm.parent / "Cases/M5/OpenSees_Complete_Model_Data_V118.json",
                       "d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d")
    bars = audit.read(cm / "Bars/M5/Reinforcement_Design.json",
                      "88c2847c966ae2ffb71a93ef4c3447ffebdac7c7aeb0cbefdca645b60d79d3c2")
    ends, strengths = [], {}
    for g in bars["frame_map"]:
        if g["kind"] != "BEAM" or g["zone"] not in ("START","END"):
            continue
        k = g["matched_id"]
        if k not in strengths:
            sec = bars["sections"][k]
            b,d = float(sec["width_mm"]),float(sec["depth_mm"])
            pts = json.loads(sec["fibres_y_z_mm_area_mm2"])
            assert float(sec["fy_MPa"])==550 and float(sec["fck_MPa"])==45
            strengths[k] = [float(code.moment_capacity(code.interaction(
                b,d,[(d/2+s*z,a) for _,z,a in pts],45.,550.),0.)) for s in (1,-1)]
        hog,sag = strengths[k]
        ends.append(dict(zone=g["zone"],segments=g["indices"],Mr_hogging_kNm=hog,Mr_sagging_kNm=sag))
    joints = rd._joints(model,ends)
    cases = [audit.read(cm/f"Linear/T1_M{i}_AISC.json",p) for i,p in enumerate(LINEAR)]
    forces = {}
    for g in bars["frame_map"]:
        if g["kind"] == "COLUMN":
            frame = model["frames"][g["indices"][0]]
            name = str(frame["object"])
            assert name == g["member"] and name not in forces
            terms = [rd._beam_sum(pair) for node in frame["nodes"] for pair in joints.get(node,{}).values()]
            forces[name] = dict(sway550=code.OVERSTRENGTH*max(terms,default=0.)/frame["length"],
                                V_analysis=0.,V_capacity=0.,sid=g["matched_id"])
    assert len(forces)==450
    for i,case in enumerate(cases):
        assert case["name"]=="T1_M"+str(i) and len(case["columns"])==450
        assert {r["column"] for r in case["columns"]} == set(forces)
        for r in case["columns"]:
            f = forces[r["column"]]
            for key in ("V_analysis","V_capacity"):
                f[key] = max(f[key],r[key+"_kN"])
    return forces, baseline_steel(bars)


def verify_case(source, loaded, forces):
    tags, group, _, full, _, fields, matrix, sel, data, start, _ = loaded
    count = len(group["tags"])
    assert count == len(set(group["members"])) == 450
    names = group["members"]
    levels = np.array([1+full["storey_of"][str(tag)] for tag in group["tags"]])
    for j,(tag,name) in enumerate(zip(group["tags"],names,strict=True)):
        assert tags[tag]["member"]==name and tags[tag]["matched_id"]==forces[name]["sid"]
        assert fields[j+1]==f"C{name}_S{levels[j]}_N_kN"
    sample_n = -data[:,:,group["channels"].index("N")].astype(float)
    np.testing.assert_allclose(sample_n, matrix[sel,1:], rtol=1.e-6, atol=1.e-4)
    assert source["job"].endswith("_ULS_1") and matrix[0,0]==0
    return levels, sample_n


def points(loaded, target, sel_cols, sample_n, height, cage):
    """Evaluate both ends. Arrays have one column per end and one row per instant."""
    _,group,_,_,peaks,_,matrix,sel,data,start,_ = loaded
    idx = np.array(sel_cols)
    axial = matrix[:,1+idx]
    ns = np.repeat(sample_n[:,idx],2,axis=1)
    columns = group["channels"]
    my,mz = [data[:,idx,:][:,:,[columns.index(f"M{a}_{e}") for e in "IJ"]].reshape(len(sel),-1).astype(float)
             for a in "YZ"]
    cap = peaks[2,idx,:,4:6].reshape(-1,2)*1.00001+.0001
    assert (np.abs(my)<=cap[:,0]).all() and (np.abs(mz)<=cap[:,1]).all()
    u, outside = rc.evaluate(cage,ns,my,mz,height)
    assert not outside.any() and np.isfinite(u).all()
    n = np.repeat(axial,2,axis=1)
    ub, off = rc.evaluate(cage,n,cap[:,0],cap[:,1],height)
    assert not off.any() and np.isfinite(ub).all()
    near = rc.evaluate(cage,axial,0.,0.,height)[0]
    ub = np.maximum(ub,np.repeat(near,2,axis=1))
    assert np.isfinite(ub).all() and np.all(u <= ub[sel]+1.e-5)
    ub[sel] = np.maximum(ub[sel],u)
    high, imax = u.max(axis=0),u.argmax(axis=0)
    over, bounds = (u>1).sum(axis=0),ub.max(axis=0)
    compression = axial.max(axis=0)
    shear = np.hypot(peaks[2,idx,:,1],peaks[2,idx,:,2]).max(axis=1)
    for col,j in enumerate(idx):
        for k,end in enumerate("IJ"):
            p = col*2+k
            yield dict(job=target,column=group["members"][j],end=end,samples=len(sel),
                       sample_max=high[p],record_s=start+matrix[sel[imax[p]],0],above=int(over[p]),
                       upper_bound=bounds[p],compression_kN=compression[col],recorded_kN=shear[col])


def peak(rows, key):
    return max(rows,key=lambda q:q[key])


def reduce_rows(rows, key, storey, tr, margin):
    high, bound = peak(rows,"sample_max"),peak(rows,"upper_bound")
    axial, shear = peak(rows,"compression_kN"),peak(rows,"shear_use")
    size = tr["size_mm"]
    return dict(storey=storey,option=key,size_mm=size,bars=tr["bars"],
                samples=sum(q["samples"] for q in rows),sample_max=high["sample_max"],
                column=high["column"],end=high["end"],job=high["job"],record_s=high["record_s"],
                above=sum(q["above"] for q in rows),upper_bound=bound["upper_bound"],
                bound_column=bound["column"],bound_end=bound["end"],bound_job=bound["job"],
                bounds_over=sum(q["upper_bound"]>1 for q in rows),
                axial_ref=axial["compression_kN"]/(.4*45*size**2/1000),
                axial_column=axial["column"],axial_job=axial["job"],compression_kN=axial["compression_kN"],
                shear_use=shear["shear_use"],shear_column=shear["column"],
                steel_only_use=peak(rows,"steel_only_use")["steel_only_use"],beam_margin_mm=margin,
                recorded_kN=peak(rows,"recorded_kN")["recorded_kN"],
                V_analysis_kN=peak(rows,"V_analysis")["V_analysis"],
                V_capacity_kN=peak(rows,"V_capacity")["V_capacity"],
                V_sway550_kN=peak(rows,"sway550")["sway550"])


def assess(outputs):
    forces, existing = linear_demands(outputs)
    section_grid = [(*trial(b,n),level) for b,n,level in GRID]
    summary = {BASE:dict(size_mm=1300,bars="Varies")}
    ties = list(existing.values())
    for key,_,tie,_ in section_grid:
        summary[key] = tie
        ties.append(tie)
    limits = spans(outputs, axial=True)
    cases = old.sources(outputs)
    prior = audit.rows(PUBLIC/"REVIEW_52/ColumnSummary52.csv")
    ledger = defaultdict(list)
    for case in cases:
        job = case["job"]
        assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        loaded = old.load(outputs,case)
        levels,sample_n = verify_case(case,loaded,forces)
        cages,group = loaded[2],loaded[1]
        actual = []
        for floor in range(1,26):
            idx = np.flatnonzero(levels==floor)
            assert len(idx)==18
            choice = [(BASE,cage,existing[sid],[i for i in idx if forces[group["members"][i]]["sid"]==sid])
                      for sid,cage in cages.items()]
            choice += [(key,section,tie,idx) for key,section,tie,first in section_grid if floor>=first]
            for key,cage,tie,subset in choice:
                if not len(subset):
                    continue
                for q in points(loaded,job,subset,sample_n,3800 if floor in (13,25) else 4000,cage):
                    f = forces[q["column"]]
                    demand = max(q["recorded_kN"],f["V_analysis"],f["V_capacity"],f["sway550"])
                    q.update(f,shear_use=demand/tie["shear_limit_kN"],steel_only_use=demand/tie["steel_only_kN"])
                    ledger[floor,key].append(q)
                    if key==BASE:
                        actual.append(q)
        prior_job, = [r for r in prior if r["job"]==job]
        assert len(actual)==900
        assert math.isclose(peak(actual,"sample_max")["sample_max"], float(case["pmm"]),rel_tol=1.e-9)
        assert sum(q["above"] for q in actual)==int(prior_job["samples_over"])
        assert sum(q["upper_bound"]>1 for q in actual)==int(prior_job["bounds_over"])
        print("Verified",job,flush=True)
        del loaded
    floors,focus = [],[]
    for (level,key),rows in ledger.items():
        assert len(rows)==len({(r["job"],r["column"],r["end"]) for r in rows})==9*36
        tie = summary[key]
        # All spans with a governing cap on this model have columns at both ends.
        margin = (min(limits[level])[0]-tie["size_mm"])/4
        assert margin >= 0
        floors.append(reduce_rows(rows,key,level,tie,margin))
        for col in sorted(KEYS.intersection(q["column"] for q in rows),key=int):
            selected = [q for q in rows if q["column"]==col]
            assert len(selected)==18
            detail = reduce_rows(selected,key,level,tie,margin)
            if key==BASE:
                detail["bars"] = existing[forces[col]["sid"]]["bars"]
            focus.append(detail)
    sample_check = [q for q in floors if q["option"]==BASE]
    assert len(sample_check)==25 and sum(q["samples"] for q in sample_check)==2595600
    assert sum(q["above"] for q in sample_check)==195
    assert {q["column"] for q in focus}==KEYS
    strengths = []
    verified = audit.rows(PUBLIC / "REVIEW_52/BaseAxial52.csv")
    for row in sample_check:
        saved, = [p for p in verified if int(p["storey"])==row["storey"]]
        assert math.isclose(row["compression_kN"],float(saved["compression_kN"]),rel_tol=1.e-12)
        for side in SIZES:
            stress = row["compression_kN"]*1000/side**2
            strengths.append(dict(storey=row["storey"],size_mm=side,column=row["axial_column"],
                                  job=row["axial_job"],compression_kN=row["compression_kN"],
                                  stress_MPa=stress,required_for_040_MPa=stress/.4,
                                  **{f"ref_M{f}":stress/(.4*f) for f in (45,50,55,60,65,70,75)}))
    return dict(ColumnFloor53=floors,ColumnTargets53=focus,ColumnTies53=ties,ColumnStrength53=strengths)


def recover_base(outputs):
    """Recover I-end moments only where a fully fixed support has exactly one incident frame."""
    from collections import Counter
    result = []
    grid = [(key,cage) for b,n,first in GRID if first==1 for key,cage,_ in [trial(b,n)]]
    for case in old.sources(outputs):
        assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(outputs).free>18*2**30
        tags,g,cages,full,peaks,fields,matrix,sel,data,start,h = old.load(outputs,case)
        supports = audit.read(h/"NLTHA_Active_Foundation_Supports.json")
        assert supports["selected_case"]=="PHYSICAL_32" and len(set(supports["active_tags"]))==32
        steel = audit.read(h/"Designed_Reinforcement_In_Model.json")
        design = audit.read(h.parents[1]/"Reinforcement_Design.json",steel["design_sha256"])
        model = audit.read(h.parent/"isolated_model/OpenSees_Complete_Model_Data_V118.json",design["model_sha256"])
        incidence = Counter(n for typ in ("frames","shells") for row in model[typ] for n in row["nodes"])
        p = h/"Support_Reaction_History.csv"
        digest = audit.sha(p)
        with p.open(encoding="utf-8-sig") as fp:
            labels = next(csv.reader(fp))
            history = np.loadtxt(fp,delimiter=",")
        assert history.shape==(len(matrix),193) and np.isfinite(history).all()
        np.testing.assert_allclose(history[:,0],matrix[:,0],rtol=0,atol=1.e-6)
        seen = set()
        for j,(name,tag) in enumerate(zip(g["members"],g["tags"],strict=True)):
            if full["storey_of"][str(tag)]!=0:
                continue
            frame = model["frames"][tag-full["frame_tag_base"]]
            assert frame["category"]=="COLUMN" and frame["object"]==name==tags[tag]["member"]
            node = frame["nodes"][0]
            assert incidence[node]==1 and node not in seen and node in supports["active_tags"]
            assert model["supports"][str(node)]==[1]*6 and model["nodes"][str(node)][2]==0.
            seen.add(node)
            assert frame["basis"]==[[0,0,1],[0,-1,0],[1,0,0]]
            nodal, = [v[str(node)] for v in model["gravity"].values() if str(node) in v]
            assert nodal[:2]==[0,0] and nodal[3:]==[0,0,0] and nodal[2]<0
            weight = frame["properties"]["weight"]*frame["properties"]["A"]*frame["length"]/2
            assert math.isclose(weight,-nodal[2],rel_tol=1.e-7)
            fz,mx0,my0 = [history[:,labels.index(f"N{node}_{a}")] for a in ("FZ_kN","MX_kNm","MY_kNm")]
            assert fields[j+1]==f"C{name}_S1_N_kN"
            n,my,mz = matrix[:,j+1],-my0,mx0
            n_error = max(abs(fz-n-weight))
            assert n_error<.0001
            m_error = 0.
            for values,channel,at in ((my,"MY_I",4),(mz,"MZ_I",5)):
                sample = data[:,j,g["channels"].index(channel)].astype(float)
                m_error = max(m_error,max(abs(values[sel]-sample)))
                np.testing.assert_allclose(values[sel],sample,rtol=1.e-6,atol=1.e-5)
                np.testing.assert_allclose([min(values),max(values),max(abs(values))],
                                           peaks[:,j,0,at],rtol=1.e-6,atol=1.e-5)
            for key,cage in [(BASE,cages[tags[tag]["matched_id"]]),*grid]:
                u,off = rc.evaluate(cage,n,my,mz,4000)
                assert np.isfinite(u).all() and not off.any()
                k = int(u.argmax())
                result.append(dict(job=case["job"],column=name,node=node,end="I",option=key,size_mm=cage.size,
                                   bars=cage.bars,states=len(n),samples=len(sel),sample_max=max(u[sel]),
                                   all_state_max=u[k],above=int((u>1).sum()),record_s=start+matrix[k,0],
                                   compression_kN=n[k],My_kNm=my[k],Mz_kNm=mz[k],support_weight_kN=weight,
                                   max_N_error_kN=n_error,max_M_error_kNm=m_error,support_sha256=digest))
        assert len(seen)==18
        print("Base moments verified",case["job"],flush=True)
        del model
    assert len(result)==len({(r["job"],r["column"],r["option"]) for r in result})==9*18*(len(grid)+1)
    return dict(ColumnBase53=result)


def residual_bounds(outputs,dest):
    """Replace unmatched base I envelopes by verified support histories, retaining J envelopes."""
    baseline = audit.rows(dest / "ColumnBase53.csv")
    floors = audit.rows(dest / "ColumnFloor53.csv")
    s1 = {q["option"]:q for q in floors if q["storey"]=="1"}
    results = []
    grid = {key:cage for b,n,first in GRID if first==1 for key,cage,_ in [trial(b,n)]}
    assert set(s1)==set(grid)|{BASE}
    for case in old.sources(outputs):
        tags,g,cages,full,peaks,fields,matrix,sel,data,start,_ = old.load(outputs,case)
        e = [j for j,t in enumerate(g["tags"]) if full["storey_of"][str(t)]==0]
        assert len(e)==18
        for key in s1:
            prior = [q for q in baseline if q["option"]==key and q["job"]==case["job"]]
            assert len(prior)==len({q["column"] for q in prior})==18
            bounds = []
            for j in e:
                name = g["members"][j]
                cage = cages[tags[g["tags"][j]]["matched_id"]] if key==BASE else grid[key]
                n = matrix[:,j+1]
                ns,my,mz = [data[:,j,g["channels"].index(c)].astype(float) for c in ("N","MY_J","MZ_J")]
                y,z = peaks[2,j,1,4:6]*1.00001+.0001
                sampled = rc.evaluate(cage,-ns,my,mz,4000)[0]
                bound = np.maximum(rc.evaluate(cage,n,y,z,4000)[0],rc.evaluate(cage,n,0.,0.,4000)[0])
                assert np.isfinite(bound).all() and np.all(sampled<=bound[sel]+1.e-5)
                bounds.append((max(max(bound),max(sampled)),name,max(sampled)))
            v = max(prior,key=lambda q:float(q["all_state_max"]))
            j_peak,j_name,_ = max(bounds)
            results.append(dict(job=case["job"],option=key,size_mm=v["size_mm"],columns=18,
                                i_all_states=int(v["states"])*18,i_max=float(v["all_state_max"]),i_column=v["column"],
                                i_above=sum(int(q["above"]) for q in prior),j_samples=int(v["samples"])*18,
                                j_sample_max=max(q[2] for q in bounds),j_bound=j_peak,j_column=j_name,
                                j_bounds_over=sum(q[0]>1 for q in bounds)))
    assert len(results)==63
    return dict(ColumnBounds53=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--base-only",action="store_true",help="Run the separate support-reaction cross-check.")
    parser.add_argument("--bounds-only",action="store_true",help="Complete S1 J envelope and I reaction reconciliation.")
    args = parser.parse_args()
    outputs, dest = args.outputs.resolve(), args.destination.resolve()
    assert not dest.is_relative_to(outputs/"OutriggerBeams")
    if args.bounds_only:
        assert not args.base_only and not (dest/"ColumnBounds53.csv").exists()
        tables = residual_bounds(outputs,dest)
    elif args.base_only:
        assert not (dest/"ColumnBase53.csv").exists()
        tables = recover_base(outputs)
    else:
        assert not any((dest/f"Column{key}53.csv").exists() for key in ("Floor","Targets","Ties","Strength"))
        tables = assess(outputs)
    assert not any(k.startswith("openseespy") for k in sys.modules)
    dest.mkdir(parents=True,exist_ok=True)
    for name,rows in tables.items():
        save(dest/(name+".csv"), rows)
        print(name,len(rows))
