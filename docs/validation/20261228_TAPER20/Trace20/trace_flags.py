"""Reproduce two P36 Loma Prieta XY flags. See README.md. Reads only listed completed cases."""
from beam_strains import csv, sys, Path, np, js, digest, save
import math


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def match(cases, out, layout):
    source, = [row for row in table(out/"BeamSources.csv")
               if row["earthquake"] == "Loma Prieta" and row["layout"] == layout and row["direction"] == "XY"]
    case = cases/layout
    root = case/"07_NONLINEAR_TIME_HISTORY"/"DAMPED_OUTRIGGER"/source["run"]
    assert js(root/"Completed.json")["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
    folder = root/"NONLINEAR_RC"/"XY"
    assert digest(case/"OpenSees_Complete_Model_Data_V118.json") == source["model_sha256"]
    assert digest(folder/"Designed_Reinforcement_In_Model.json") == source["Designed_Reinforcement_In_Model.json"]
    assert js(folder/"Case_Summary.json")["inherent_damping_ratio"] == .025
    assert float(source["beam_axial"]) == 1e-5
    return source, case, folder


def beam(cases, out):
    source, case, p = match(cases, out, "M6")
    model = js(case/"OpenSees_Complete_Model_Data_V118.json")
    index = js(p/"Full_Recorder_Index.json")
    report = js(p/"Designed_Reinforcement_In_Model.json")
    laws = {r.get("section_tag"):r for r in report["layouts"]}
    fy, modulus = report["steel_fy_MPa"], report["steel_E_MPa"]
    apex = {d["node_j"] for d in js(p/"Supplemental_FVD_Installation.json")["devices"]}
    result = []
    for record in index["native"]:
        name = record["file"]
        if not name.startswith("Beam_Peak_Bar_"):
            continue
        assert digest(p/name) == source[name]
        end, corner = name.removesuffix(".out").removeprefix("Beam_Peak_Bar_").split("_")
        values = np.loadtxt(p/name).reshape(3,len(record["tags"]),2)
        for j,(tag, member) in enumerate(zip(record["tags"], record["source"])):
            if str(member) != "287":
                continue
            frame = tag - index["frame_tag_base"]
            section = report["frame_section"][str(frame)]
            line = model["frames"][frame]
            assert str(line["object"]) == member
            node = line["nodes"][int(end=="J")]
            x,y,z = model["nodes"][str(node)]
            (smin, emin), (smax, emax), (sabs, eabs) = values[:,j,:]
            result.append(dict(run=source["run"], storey=index["storey_of"][str(tag)]+1,
                       member=member, element=tag, section=section, width_mm=laws[section]["width_mm"],
                       depth_mm=laws[section]["depth_mm"], end=end, corner=corner, node=node,
                       X_m=x, Y_m=y, Z_m=z, device_apex=node in apex,
                       min_strain=emin, max_strain=emax, fy_MPa=fy, E_MPa=modulus, fy_over_E=fy/modulus,
                       absolute_strain_over_yield=eabs*modulus/fy, absolute_peak_stress_MPa=sabs/1000,
                       absolute_peak_stress_over_fy=sabs/1000/fy, file=name, index_zero_based=j))
    assert len(result)==32
    ref = next(r for r in result if r["element"]==100397 and r["end"]=="J" and r["corner"]=="Bottom")
    assert abs(ref["absolute_strain_over_yield"]-6.99274) < 5e-6
    save(out/"Beam287.csv", sorted(result,key=lambda r:(r["element"],r["end"],r["corner"])))


def wall(cases, out):
    source, case, p = match(cases, out, "M5")
    name = "Y12_Z4-8_X6-12"
    design, = (q for q in (case/"09_SOFTWARE_DIAGNOSTICS"/"REINFORCEMENT_DESIGN").glob("*/Reinforcement_Design.json")
               if digest(q)==source["design_sha256"])
    g = js(design)
    w, = [r for r in g["walls"] if r["pier"] == name]
    cuts = js(p/"Wall_Pier_Section_Forces.json")
    cut, = [r for r in cuts["cuts"] if r["pier"]==name]
    assert cuts["samples"] == int(source["active_states"]) and cut["link_shear_kN"]==[0,0]
    saved, = [r for r in table(p/"Wall_Pier_Checks.csv") if r["pier"]==name]
    plane, = [r for r in table(p/"Wall_Plane_Checks.csv") if r["plane"]==name]
    aci, = [r for r in js(p/"Wall_Coupling_Checks.json")["aci_wall_shear"] if r["member"]==name]
    assert saved["screen"]=="STRESS_ABOVE_LIMIT" and not saved["steel_needed_mm2"]
    assert int(plane["piers"]) == 1 and aci["decides"] == "plate"
    t,L,fck,fy = w["thickness_mm"],w["length_mm"],w["fck_MPa"],g["steel_fy_MPa"]
    bar, spacing = w["horizontal_bars"]
    provided = 2*math.pi*(bar/2)**2
    assert math.isclose(provided, float(saved["steel_provided_mm2"]))
    # Reproduce annex_a_rc_detailing.py:102-136 on total recorded action.
    V = max(cut["shear_kN"],key=abs)
    time_s = cut["peak_shear_time_s"]
    zero = float(source["start_s"])
    d = .8*L
    pt = 100*w["vertical_steel_mm2"]/(t*L)
    beta = max(1,.8*fck/(6.89*pt))
    tc = .85*math.sqrt(.8*fck)*(math.sqrt(1+5*beta)-1)/(6*beta)
    tmax = .62*math.sqrt(fck)
    screen = tmax*t*d/1000
    area = max(.0025*t*spacing, (abs(V)*1000-tc*t*d)/(.87*fy*d/spacing))
    plate = w["plate_mm"]
    # Project assumption BRACE_FY from reinforcement_design.py:51, shared by wall_steel_plates.py.
    plate_fy = 345
    Vplate = .9*.6*plate_fy*plate*L/1000
    assert math.isclose(abs(V)/screen,float(plane["stress_ratio"]))
    assert math.isclose(area/provided, 2.3276537481335673)
    assert math.isclose(1.3*abs(V)/Vplate,aci["use"])
    h = js(p/"Member_History_Index.json")
    group, = [r for r in h["groups"] if r["category"]=="PIER"]
    channels = group["channels"]
    assert "V_PLATE_kN" in channels and not any(x in channels for x in ("M_PLATE_kNm","N_PLATE_kN"))
    first = 1 + group["first"] + group["members"].index(name+"@4")*len(channels)
    a = np.memmap(p/h["data"], mode="r", dtype="<f4").reshape(-1,h["columns"])
    def series(key):
        return a[:, first + channels.index(key)].astype(float)
    v, vp, times = series("V_kN"), series("V_PLATE_kN"), a[:,0].astype(float)
    assert np.all(np.diff(times)>0) and abs(v).max() <= abs(V)
    assert vp.min() >= cut["plate_shear_kN"][0] and vp.max() <= cut["plate_shear_kN"][1]
    i = abs(times-time_s).argmin()
    assert i==abs(v-vp).argmax()
    base = dict(run=source["run"],pier=name,storey=aci["storey"],start_s=zero)
    info = dict(samples=cuts["samples"], peak_window_s=time_s, peak_record_s=time_s+zero,
        peak_total_kN=V, plate_min_kN=cut["plate_shear_kN"][0], plate_max_kN=cut["plate_shear_kN"][1],
        length_mm=L, thickness_mm=t, depth_mm=d, plate_mm=plate, fck_MPa=fck, fy_bar_MPa=fy,
        fy_plate_MPa=plate_fy, wall_vertical_mm2=w["vertical_steel_mm2"], vertical_pct=pt, beta=beta,
        tau_c_MPa=tc, tau_MPa=abs(V)*1000/(d*t), tau_max_MPa=tmax, RC_screen_kN=screen,
        tau_ratio=abs(V)/screen, bar_mm=bar, spacing_mm=spacing, extrapolated_area_mm2=area,
        provided_area_mm2=provided, bar_ratio=area/provided, plate_shear_strength_kN=Vplate,
        total_to_plate_project_ratio=1.3*abs(V)/Vplate,
        plate_shear_only_ratio=max(map(abs,cut["plate_shear_kN"]))/Vplate,
        nearest_window_s=times[i], nearest_total_kN=v[i], nearest_plate_kN=vp[i],
        nearest_difference_kN=v[i]-vp[i], nearest_difference_RC_ratio=abs(v[i]-vp[i])/screen,
        remainder_lower_bound_ratio=(abs(V)-abs(cut["plate_shear_kN"][0]))/screen,
        design_sha256=source["design_sha256"], model_sha256=source["model_sha256"],
        **{file:digest(p/file) for file in ("Wall_Pier_Section_Forces.json","Wall_Pier_Checks.csv",
                "Wall_Plane_Checks.csv","Wall_Coupling_Checks.json","Member_History_Index.json",h["data"])})
    save(out/"WallM5.csv",[base|info])
    save(out/"WallSamples.csv",[base | dict(window_s=tm,record_s=tm+zero,total_kN=total,
        plate_kN=part,remainder_kN=total-part,remainder_RC_ratio=abs(total-part)/screen)
        for tm,total,part in zip(times,v,vp)])


if __name__=="__main__":
    cases,out = (Path(s).resolve() for s in sys.argv[1:])
    if not __debug__ or out.is_relative_to(cases):
        raise ValueError("Use a separate output and enable assertions")
    beam(cases, out)
    wall(cases, out)
