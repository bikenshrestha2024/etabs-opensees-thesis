"""Offline Review 54. Signed samples and distinct independent upper bounds.
[REF docs/source/docs/validation/20261230_REVIEW54/steel54.py.md]
"""
import csv
import io
import math
import runpy
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
s = runpy.run_path(str(repo/"docs/validation/20261230_REVIEW53/coupling53.py"))
# Reuse the idle, single-threaded reader and verified path conventions only.
np, rows, read, sha, check, root = (s[k] for k in ("np", "rows", "read", "sha", "check", "root"))
out, rev, common, base = (s[k] for k in ("out", "rev", "common", "base"))
dest = out/"Study54/Review"
FY, RY, E, G, g = 345., 1.1, 200000., 77200., 2080.
specs = {"I1100": (1100,350,30,48), "I1150": (1150,360,30,70), "I1200": (1200,360,30,75)}
names = ("V_kN","N_kN","Vo_kN","T_kNm","M_kNm","Mo_kNm")
target = 1920.  # optimistic 2 m jamb, 40 mm deducted each side


def bearing(bf, bw, fc, vbe):
    beta = max(.65, .85 - .05 * max(fc-28., 0.)/7.)
    coeff = 4.04*math.sqrt(fc)*(bw/bf)**.66*beta*bf*(.58-.22*beta)/1000
    length = (.88*vbe+math.sqrt((.88*vbe)**2+2*g*vbe*coeff))/(2*coeff)
    def strength(le):
        return coeff*le/(.88+g/(2*le))
    check(math.isclose(strength(length),vbe), length)
    return beta, length, strength(target)


def geometry(option, dim):
    d,bf,tw,tf = dim
    h = d-2*tf
    aw, af = h*tw, bf*tf
    ag = aw+2*af
    ix = aw*h*h/12+af*(tf*tf/6+(d-tf)**2/2)
    iy = aw*tw*tw/12+af*bf*bf/6
    zx, zy = af*(d-tf)+aw*h/4, af*bf/2+aw*tw/4
    ry = math.sqrt(iy/ag)
    lp = 1.76*ry*math.sqrt(E/FY)
    jt = (2*af*tf*tf+aw*tw*tw)/3
    cw = (af*bf*bf/6)*(d-tf)**2/4
    fe = min(math.pi**2*E*(ry/g)**2, (math.pi**2*E*cw/g**2+G*jt)/(ix+iy))
    check(FY/fe<2.25 and lp>=g and h/tw<=1.49*math.sqrt(E/FY)
          and bf/(2*tf)<=.30*math.sqrt(E/(RY*FY)),option)
    py = FY*ag/1000
    pc = .90*py*.658**(FY/fe)
    mp, vp = FY*zx/1e6,.6*FY*aw/1000
    mcy = .9*FY*min(zy,1.6*(2*iy/bf))/1e6
    eta = g*vp/(1000*mp)
    check(eta<1.6,option)
    vbe = 1.1*RY*min(vp,2000*mp/g)
    le = bearing(bf,600,36,vbe)[1]
    factor = 1+2*le/(3*g)
    stiff = 30*tw-d/5
    stiffness = 1/(2000**3/(12*E*ix)+2000/(G*aw))/1000
    return dict(option=option,d_mm=d,bf_mm=bf,tw_mm=tw,tf_mm=tf,Ag_mm2=ag,web_mm2=aw,
                kg_m=.00785*ag,Ix_mm4=ix,Iy_mm4=iy,Zx_mm3=zx,Zy_mm3=zy,ry_mm=ry,
                Lp_mm=lp,hub_K_kN_mm=stiffness,flange=bf/(2*tf),hd_flange=.30*math.sqrt(E/(RY*FY)),
                web=h/tw,axial_web=1.49*math.sqrt(E/FY),Py_kN=py,phiPc_kN=pc,Mp_kNm=mp,
                phiMcx_kNm=.9*mp,phiMcy_kNm=mcy,Vp_kN=vp,phiV_kN=.9*vp,
                phiVo_kN=.9*.6*FY*2*af/1000,link_index=eta,detail_rad=.08,
                stiff_max_mm=stiff,panels=math.ceil(g/stiff),min_pair_each_mm=bf/2-tw,
                min_stiff_t_mm=tw,face_min_t_mm=max(10,.75*tw),Vbe_kN=vbe,Le_mm=le,
                Mu_factor=factor,depth_remaining_mm=1500-d,flange_side_gap_mm=(600-bf)/2-92,
                plate_conflict="Web and flanges",steel_rotation="Unobserved")


def transfers(sec, v):
    bf, demand = sec["bf_mm"], sec["Vbe_kN"]
    for bw,fc in ((600,36),(545,36),(564,36),(600,45)):
        beta, le, available = bearing(bf,bw,fc,demand)
        _, least, _ = bearing(bf,bw,fc,1.1*RY*v/.9)
        yield_req = max(1., (g/(2*le)+.33*beta)/(.88-.33*beta))
        yield dict(option=sec["option"],bw_mm=bw,fc_MPa=fc,beta1=beta,g_mm=g,Vbe_kN=demand,
                   seat_mm=target,seat_kN=available,Le_mm=le,short_mm=le-target,
                   transfer_use=demand/available,minimum_Le_at_peak_mm=least,
                   wall_long_kN=yield_req*demand,Atb_each_region_mm2=.03*fc*le*bf/500,
                   Mu_factor=1+2*le/(3*g),status="Insufficient seat" if le>target else "Plate conflict")


def evaluate(sec, a, mid):
    v,n,vo,t,m,mo = np.abs(a).T
    if mid:
        m,mo = m+v,mo+vo  # 1 m from midpoint to each face
    p = n/sec["Py_kN"]
    # Use F3 axial reductions before taking the lesser of shear and flexure.
    check(p.max()<1, "axial yield")
    vp = sec["Vp_kN"]*np.where(p>.15,np.sqrt(1-p*p),1.)
    mp = sec["Mp_kNm"]*np.where(p>.15,(1-p)/.85,1.)
    rho = p*sec["Vp_kN"]/np.maximum(v,1.e-12)
    short = (p>.15) & (g>1600*mp/vp*np.minimum(1.,1.15-.3*rho))
    vr = v/(.9*np.minimum(vp,2000*mp/g))
    pr = n/sec["phiPc_kN"]
    br = (m/sec["phiMcx_kNm"]+mo/sec["phiMcy_kNm"])
    def h1(b):
        return np.where(pr<.2,pr/2+b,pr+(8/9)*b)
    hx = h1(br*sec["Mu_factor"])
    vy = vo/sec["phiVo_kN"]
    return np.maximum.reduce([vr,hx,vy]),dict(V_use=vr.max(),Vo_use=vy.max(),
        P_Py=p.max(),H1_face=h1(br).max(),H1_embedded=hx.max(),
        length_flags=int(short.sum()),Mx_abs_kNm=m.max(),My_abs_kNm=mo.max(),T_abs_kNm=t.max())


def histories(w, verify, mapping, sections):
    path = root(w)
    d = path/"NONLINEAR_RC"/w["axis"]
    material = read(d/"Research_Material_Assignment_V161.json")
    check(math.isclose(-material["wall_concrete"]["fpcc"],55.778586501732036)
          and math.isclose(-material["wall_boundary_material"]["concrete"]["fpcc"],72.25514658463422),d)
    file = d/"Member_History.f32"
    check(sha(file)==verify["member_sha256"]==s["member_hash"](w,path) and
          sha(d/"Coupling_Beam_Checks.csv")==verify["checks_sha256"],file)
    ix = read(d/"Member_History_Index.json")
    g1, = [i for i in ix["groups"] if i["category"]=="COUPLING BEAM"]
    checks = {i["beam"]:i for i in rows(d/"Coupling_Beam_Checks.csv")}
    check(g1["channels"]==["V_kN","N_kN","V_OUT_kN","T_kNm","M_kNm","M_OUT_kNm","slip_m"]
          and g1["length_m"]==[2.]*100 and set(g1["members"])==set(checks)==set(mapping)
          and read(d/"Wall_Coupling_Targets.json")["hinges"]==g1["members"], file)
    data = np.memmap(file,mode="r",dtype="<f4").reshape(-1,ix["columns"])
    times = data[:,0].astype(float)
    start = 1+g1["first"]
    a = data[:,start:start+700].astype(float).reshape(-1,100,7)[:,:,:6]
    force = np.loadtxt(d/"Coupling_Beam_Peak_Force.out").reshape(3,100,12)
    bound = force[2][:,[2,0,1,3,4,5]]
    check(np.allclose(np.maximum(-force[0],force[1]),force[2],rtol=1e-5) and
          np.all(np.abs(a).max(axis=0)<=bound*1.00002+.00002) and len(times)==int(verify["sampled"])
          and np.all(np.diff(times)>0) and math.isclose(bound[:,0].max(),float(verify["peak_V_kN"]),rel_tol=1e-6),file)
    values = a.reshape(-1,6)
    if w["job"]=="window_01_M0":
        # This P36 history has 564 mm net concrete. 545 is a separate fixed-force sensitivity.
        ref = next(x for x in sections if x["option"]=="I1200")
        for bw in (564,545):
            length = bearing(360,bw,36,ref["Vbe_kN"])[1]
            scenario = dict(ref,Mu_factor=1+2*length/(3*g))
            print("M0 P36 fixed-force independent bound",bw,evaluate(scenario,bound,True)[0].max())
    for sec in sections:
        ratio, metrics = evaluate(sec,values,True)
        upper, limit = evaluate(sec,bound,True)
        check(np.all(ratio.reshape(-1,100).max(axis=0)<=upper*1.0001+.00002),file)
        k = int(ratio.argmax())
        j = int(upper.argmax())
        tag = g1["members"][k%100]
        v,n,vo,t,m,mo = values[k]
        yield dict(option=sec["option"], **{k:w[k] for k in ("job","variant","layout","event","axis","part")},
            samples=len(times),sampled_max=ratio[k],object=tag,storey=checks[tag]["storey"][5:],
            record_s=times[k//100]+float(w["start_s"]),**dict(zip(names,values[k])),
            M_minus_kNm=m-v,M_plus_kNm=m+v,**metrics,peak_V_kN=bound[:,0].max(),
            peak_N_kN=bound[:,1].max(),old_RC_rotation_rad=verify["turn_rad"],
            bound_max=upper[j],bound_object=g1["members"][j],bound_Mx_kNm=limit["Mx_abs_kNm"],
            bound_My_kNm=limit["My_abs_kNm"],bound_T_kNm=limit["T_abs_kNm"],
            bound_V_use=limit["V_use"],bound_H1=limit["H1_embedded"],bound_P_Py=limit["P_Py"],
            over_sampled=int((ratio.reshape(-1,100).max(axis=0)>1).sum()),over_bound=int((upper>1).sum()),
            envelope_sha256=sha(d/"Coupling_Beam_Peak_Force.out"))


def elastic(layout,mapping,sections):
    bars = common/"Bars"/layout
    verified = read(bars/"Verified.json")
    linear = read(common/"Linear"/f"T1_{layout}_AISC.json")
    ledger = linear["coupling_beams"]
    check(linear["model_sha256"]==verified["model_sha256"] and len(ledger)==100
          and all(x["seat_lengths_mm"]==[2000,2000] and x["fck_MPa"]==45
                  and x["wall_line"] in ("X6","X12") and x["opening_m"] in ([8,10],[14,16])
                  for x in ledger),layout)
    stacks = {(x["stack"],x["length_mm"]) for x in read(bars/"Reinforcement_Design.json")["walls"]}
    check(stacks=={(f"{key}_X{start}-{end}",1000*(end-start)) for key in ("X6","X12")
                   for start,end in ((6,8),(10,14),(16,18))} |
          {(f"Y{n}_X6-12",6000) for n in (6,12,18)},layout)
    check(sha(bars/"HeaderMap.csv")==verified["sha256"]["HeaderMap.csv"],layout)
    headers = {x["opening"]:x for x in rows(bars/"HeaderMap.csv")}
    check({x["object"]:x["opening"] for x in headers.values()}==mapping,layout)
    sources = sorted((base/"T1/Cases"/layout).glob(
        "0*/RUNS/LINEAR_FOUNDATION_ULS/*/*/02_RESULTS/Native_Wall_Section_Actions.csv"))
    check(len(sources)==len({f.parents[2].name for f in sources})==33,layout)
    data = {}
    for f in sources:
        src = read(f.with_name("Linear_Combination_Source.json"))
        check(src["model_sha256"]==verified["model_sha256"] and src["coupling_beam_basis"]=="TBI",f)
        ends = [x for x in rows(f) if x["kind"]=="COUPLING_BEAM"]
        check(len({(x["member"],x["cut"]) for x in ends})==len(ends)==200,f)
        for x in ends:
            check(x["combination"]==f.parents[2].name and float(x["length_m"])==2 and
                  float(x["thickness_m"])==.6 and x["member"] in headers,f)
            data.setdefault(x["scope"],[]).append(x)
    check(len(data)==2,layout)
    for scope,group in sorted(data.items()):
        a = np.array([[float(x[k]) for k in ("V_in_kN","P_kN","V_out_kN","T_kNm","M_in_kNm","M_out_kNm")]
                      for x in group])
        check(np.isfinite(a).all(),layout)
        for sec in sections:
            ratio, metrics = evaluate(sec,a,False)
            k = int(ratio.argmax())
            x = group[k]
            place = headers[x["member"]]
            yield dict(option=sec["option"],layout=layout,scope=scope,faces=len(group),
                maximum=ratio[k],over_faces=int((ratio>1).sum()),object=place["object"],
                storey=place["story"][5:],case=x["combination"],face=x["cut"],
                **dict(zip(names,a[k])),**metrics,peak_V_kN=max(abs(a[:,0])),peak_N_kN=max(abs(a[:,1])),
                model_sha256=verified["model_sha256"])


def collect():
    windows = [w for w in rows(rev/"REVIEW_52/Windows.csv") if w["variant"]!="Critical"]
    verified = {x["job"]:x for x in rows(rev/"REVIEW_53/CouplingWindows.csv")}
    check(len(windows)==len(verified)==len({w["inputs_sha256"] for w in windows})==59,"coverage")
    mapping = {r["object"]:r["opening"] for r in rows(common/"Bars/M2/HeaderMap.csv")}
    sections = [geometry(k,d) for k,d in specs.items()]
    dyn = [r for w in windows for r in histories(w,verified[w["job"]],mapping,sections)]
    linear = [r for i in range(7) for r in elastic(f"M{i}",mapping,sections)]
    for sec in sections:
        group = [r for r in dyn if sec["option"]==r["option"]]
        els = [r for r in linear if sec["option"]==r["option"]]
        ca = max(r["peak_N_kN"] for r in group+els)/(RY*sec["Py_kN"])
        limit = 2.45*(1-1.04*ca) if ca<=.113 else max(1.56,2.26*(1-.38*ca))
        sec.update(Ca=ca,hd_web=limit*math.sqrt(E/(RY*FY)),
                   signed_max=max(r["sampled_max"] for r in group),
                   bound_max=max(r["bound_max"] for r in group),
                   ULS_max=max(r["maximum"] for r in els))
        check(sec["web"]<=sec["hd_web"] and ca*RY<.15,sec)
        print(sec["option"],sec["signed_max"],sec["bound_max"],sec["ULS_max"],ca*RY)
    peak = max(x["peak_V_kN"] for x in dyn)
    for fc in (36.,45.,55.778586501732036,72.25514658463422):
        print("I1200 material sensitivity only",fc,bearing(360,600,fc,sections[-1]["Vbe_kN"]))
    return {"SteelSections": sections, "SteelWindows": dyn, "SteelElastic": linear,
            "SteelTransfer": [x for sec in sections for x in transfers(sec,peak)]}


if __name__=="__main__":
    for key,group in collect().items():
        text = io.StringIO(newline="")
        writer = csv.DictWriter(text,fieldnames=list(group[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(group)
        data = text.getvalue().encode("utf-8-sig")
        path = dest/(key+".csv")
        if "--write" in sys.argv and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        if path.exists():
            check(path.read_bytes()==data,path)
        print(key,len(group))
