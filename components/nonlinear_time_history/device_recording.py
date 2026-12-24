"""Accepted-step FVD/BRB recorder. All metrics are demands, NOT qualifications.

Device mapping comes from actual activated override tags; source: OpenSees
ViscousDamper and Steel02 manuals; Korkmaz & Kircil (2026),
doi:10.3390/buildings16040711. Verify force sign in a device benchmark.
[REF L010 Korkmaz & Kircil (2026) (FVD parameters); L012 Guerrero Bobadilla et al. (2025) (BRB cumulative ductility); L053, L054 (BRB literature cited at the Fatigue Material use); OpenSees documentation: ViscousDamper, Steel02, Corotational Truss]
"""
import csv
import json
import math
from collections import Counter
from pathlib import Path

def active_device_catalog(folder,frames,*,scenario=None,validate=False,include_inactive=False):
    """Read active source-frame device assignments without creating elements.

    Args:
        folder: Assembled-model folder with the existing override JSON.
        frames: Ordered assembled frame definitions.
        scenario: Existing loaded override JSON for this build, when available.
        validate: Check active assignments before native model creation.
        include_inactive: Also resolve staged assignments for review. This is
            incompatible with solver validation and never activates an override.

    Returns:
        Active FVD/BRB element tags, source objects and end-node identities.

    References:
        [REF docs/source/components/nonlinear_time_history/device_recording.py.md]
        [REF components/shared/response_recorders.py FRAME_SOLVER_TAG_BASE]

    Limitations:
        Mapping alone does not qualify device properties or native response.
    """
    from components.inputs.project_output_layout import sha256_file
    from components.sections.mapping_audit import (
        ASSEMBLED_MODEL_DATA, DEVICE_INPUTS, OVERRIDES, device_source_provenance, read, validate_device,
    )
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    config=read(folder,OVERRIDES) if scenario is None else scenario
    if validate and include_inactive:
        raise ValueError("Staged device review cannot validate activation.")
    if not config.get("active") and not include_inactive:return []
    overrides = config.get("assignments", {})
    pending = {key for key, selection in overrides.items() if selection.get("target") in DEVICE_INPUTS}
    if not pending:
        return []
    segment_counts = Counter(str(frame["object"]) for frame in frames)
    model_sha256 = None
    result = []
    for tag, frame in enumerate(frames, FRAME_SOLVER_TAG_BASE):
        obj = str(frame["object"])
        solver_key = f"SOLVER:{tag}"
        key = solver_key if solver_key in overrides else f"FRAME:{obj}"
        setting = overrides.get(key, {})
        kind = {"FVD_MAXWELL": "FVD", "BRB_STEEL02": "BRB"}.get(setting.get("target"))
        if not kind:
            continue
        nodes = frame.get("nodes", [])
        if len(nodes) != 2:
            raise ValueError("Device needs two nodes")
        if (validate or include_inactive) and frame.get("category") != "BRACE":
            raise ValueError(f"{kind} assignment for {obj} requires a BRACE source member.")
        if key == solver_key:
            section = frame.get("properties", {}).get("section")
            if (setting.get("source_frame") != obj or setting.get("source_nodes") != list(nodes)
                    or not section or setting.get("source_property") != section
                    or not setting.get("source_model_sha256")):
                raise ValueError(f"{key} device source binding is missing or stale. Review and save the segment again.")
            if model_sha256 is None:
                model_sha256 = sha256_file(Path(folder) / ASSEMBLED_MODEL_DATA)
            if setting["source_model_sha256"] != model_sha256:
                raise ValueError(f"{key} device source binding refers to a different assembled export.")
        elif segment_counts[obj] != 1:
            raise ValueError(f"Segmented brace {obj}: review and assign individual solver segments.")
        pending.remove(key)
        provenance = validate_device(setting) if validate else device_source_provenance(setting)
        result.append(dict(tag=tag, kind=kind, source_frame=obj, node_i=int(nodes[0]), node_j=int(nodes[1]),
                           parameters=dict(setting.get("parameters", {})), source_provenance=provenance))
    if pending:
        raise ValueError("Unresolved or shadowed active device assignments: " + ", ".join(sorted(pending)))
    return result

def _vector(raw):
    if raw is None:return []
    try:return [float(x) for x in raw]
    except TypeError:return [float(raw)]

def _axis(nodes,d):
    a=[float(x) for x in nodes[str(d["node_i"])]]
    b=[float(x) for x in nodes[str(d["node_j"])]]
    v=[b[k]-a[k] for k in range(3)]
    l=math.sqrt(sum(x*x for x in v))
    if not math.isfinite(l) or l<=0:raise ValueError("Device has invalid initial length")
    return [x/l for x in v]

def _project(ops,d,axis,fn):
    a=_vector(fn(d["node_i"]))
    b=_vector(fn(d["node_j"]))
    if len(a)<3 or len(b)<3:raise ValueError("Device node fewer than 3 DOFs")
    return sum((b[k]-a[k])*axis[k] for k in range(3))

def baseline_axial_projection(ops,device,nodes):
    """Project gravity-state relative displacement along the initial device axis.

    Args:
        ops: Active OpenSees-compatible domain.
        device: Source-bound device mapping.
        nodes: Original node coordinates.

    Returns:
        Signed axial projection in the existing model length unit.

    References:
        [REF docs/source/components/nonlinear_time_history/device_recording.py.md]

    Limitations:
        Requires a valid initial axis and three translational DOFs.
    """
    return _project(ops,device,_axis(nodes,device),ops.nodeDisp)

def device_sample(ops,device,nodes,baseline):
    """Sample a device using the original coordinate-derived axis.

    Args:
        ops: Active OpenSees-compatible domain.
        device: Source-bound device mapping.
        nodes: Original coordinates.
        baseline: Gravity-reference axial projection.

    Returns:
        Current time, relative displacement/velocity and signed force.

    References:
        [REF docs/source/components/nonlinear_time_history/device_recording.py.md]

    Limitations:
        Retains legacy behavior for callers with mutable input geometry.
        Native force-sign approval and fatigue qualification are not implied.
    """
    return _sample_on_axis(ops,device,_axis(nodes,device),baseline)


def prepare_device_sampler(ops,device,nodes):
    """Prepare a case-local recorder using immutable initial geometry.

    Args:
        ops: Active gravity-preloaded OpenSees-compatible domain.
        device: Fixed source-bound device mapping for this case.
        nodes: Initial source coordinates, not deformed geometry.

    Returns:
        Zero-argument callable reading each current accepted solver state.

    Raises:
        ValueError: Invalid original axis or insufficient baseline DOFs.

    References:
        [REF docs/source/components/nonlinear_time_history/device_recording.py.md]

    Limitations:
        Recreate for each rebuilt domain or changed source geometry.
        No live response values are cached; native sign approval is pending.
    """
    # Freeze the mapping and original axis only; gravity baseline is per case.
    device=dict(device)
    axis=tuple(_axis(nodes,device))
    baseline=_project(ops,device,axis,ops.nodeDisp)
    def sample():
        return _sample_on_axis(ops,device,axis,baseline)
    return sample


def _sample_on_axis(ops,device,axis,baseline):
    u=_project(ops,device,axis,ops.nodeDisp)-baseline
    v=_project(ops,device,axis,ops.nodeVel)
    response="basicForce" if device["kind"]=="FVD" else "axialForce"
    raw=_vector(ops.eleResponse(device["tag"],response))
    if len(raw)!=1:
        raise ValueError("Device %s: expected scalar %s, got %s" %
                         (device["tag"],response,len(raw)))
    t=float(ops.getTime());f=raw[0]
    if any(not math.isfinite(x) for x in (t,u,v,f)):
        raise ValueError("Nonfinite device recorder")
    row=dict(time_s=t,element_tag=device["tag"],
        source_frame=device["source_frame"],device_kind=device["kind"],
        relative_displacement_m=u,relative_velocity_m_s=v,
        signed_force_kN=f,force_response_type=response,
        sign_convention="UNVERIFIED",qualification="DEMAND_ONLY",
        brb_native_core_strain=None,brb_native_fatigue_damage=None,
        fatigue_recorder_status="NOT REQUESTED")
    fatigue=device.get("parameters",{}).get("fatigue")
    if device["kind"]=="BRB" and isinstance(fatigue,dict) and fatigue.get("enabled") is True:
        # [REF OpenSees Fatigue Material, Corotational Truss Element; L053/L054]
        # Native material response, not a gravity-subtracted axial projection.
        try:
            strain=_vector(ops.eleResponse(device["tag"],"material","strain"))
            damage=_vector(ops.eleResponse(device["tag"],"material","damage"))
            if len(strain)!=1 or len(damage)!=1 or not all(map(math.isfinite,strain+damage)):
                raise ValueError("Expected finite scalar strain and damage responses.")
            if damage[0]<0:
                raise ValueError("Negative native fatigue damage.")
            row.update(brb_native_core_strain=strain[0],
                brb_native_fatigue_damage=damage[0],
                fatigue_recorder_status="NATIVE MODEL RESPONSE; NOT EXPERIMENT VALIDATED")
        except Exception as exc:
            row["fatigue_recorder_status"]="UNAVAILABLE: "+str(exc)
    return row

_PEAKS = {}                                     # history file -> [bytes read, columns, peaks so far]


def saved_fvd_peaks(folder):
    """Largest force (kN), stroke (mm) and speed (m/s) of each damper in a saved nonlinear case folder.

    A finished run has its summary. A run that is going on or stopped early has only the accepted-step history. That file
    is read from where the last call stopped, so a table can ask again without reading everything.
    [REF docs/source/components/nonlinear_time_history/device_recording.py.md]
    """
    folder = Path(folder)
    summary, history = folder / "Device_Demand_Summary.csv", folder / "Device_Accepted_Step_History.csv"
    if summary.is_file():
        with summary.open(encoding="utf-8-sig", newline="") as stream:
            return [dict(tag=int(r["element_tag"]), force_kN=float(r["peak_force_kN"]),
                         stroke_mm=1000 * float(r["peak_displacement_m"]), speed_m_s=float(r["peak_velocity_m_s"]))
                    for r in csv.DictReader(stream) if r["device_kind"] == "FVD"]
    if not history.is_file():
        return []
    state = _PEAKS.get(history)
    if state is None or history.stat().st_size < state[0]:
        state = _PEAKS[history] = [0, None, {}]
    with history.open("rb") as stream:
        stream.seek(state[0])
        block = stream.read()
    block = block[:block.rfind(b"\n") + 1]                     # leave a half-written line for the next call
    state[0] += len(block)
    for row in csv.reader(block.decode("utf-8-sig").splitlines()):
        if state[1] is None:
            state[1] = [row.index(k) for k in ("element_tag", "device_kind", "signed_force_kN", "relative_displacement_m",
                                               "relative_velocity_m_s")]
            continue
        tag, kind, *values = (row[i] for i in state[1])
        if kind == "FVD":
            peak = state[2].setdefault(int(tag), [0., 0., 0.])
            for i, value in enumerate(values):
                peak[i] = max(peak[i], abs(float(value)))
    return [dict(tag=tag, force_kN=f, stroke_mm=1000 * u, speed_m_s=v) for tag, (f, u, v) in sorted(state[2].items())]


def summarize_device_demands(rows, *, device_catalog=None):
    """Summarize accepted device samples without changing integration order.

    Args:
        rows: Accepted device records in per-device increasing time order.

    Returns:
        Absolute peak force (kN), terminal displacement (m), velocity (m/s), and signed
        trapezoidal force-velocity work (kN m), with unqualified flags.

    Raises:
        ValueError: Nonincreasing sample time within any device history.

    References:
        [REF docs/source/components/nonlinear_time_history/device_recording.py.md]

    Limitations:
        Signed work is not approved dissipated energy or a fatigue check.
    """
    from components.sections.devices import maxwell_fvd_energy_balance, brb_normalized_work
    catalog = {d['tag']: d for d in (device_catalog or ())}
    by={}
    for r in rows:by.setdefault(r["element_tag"],[]).append(r)
    result=[]
    for tag,s in sorted(by.items()):
        if any(s[i]["time_s"]<=s[i-1]["time_s"] for i in range(1,len(s))):
            raise ValueError("Nonincreasing device sample times")
        f=[r["signed_force_kN"] for r in s]
        v=[r["relative_velocity_m_s"] for r in s]
        u=[r["relative_displacement_m"] for r in s]
        t=[r["time_s"] for r in s]
        work=sum(.5*(f[i-1]*v[i-1]+f[i]*v[i])*(t[i]-t[i-1])
                 for i in range(1,len(s)))
        record=dict(element_tag=tag,source_frame=s[0]["source_frame"],
            device_kind=s[0]["device_kind"],samples=len(s),
            peak_force_kN=max(map(abs,f)),
            peak_velocity_m_s=max(map(abs,v)),
            peak_displacement_m=max(map(abs,u)),
            signed_force_velocity_work_kNm=work,
            energy_sign_approved=False,fatigue_validated=False,
            signed_force_displacement_work_kNm=sum(
                .5*(f[i-1]+f[i])*(u[i]-u[i-1]) for i in range(1,len(s))),
            maxwell_dashpot_energy_estimate_kNm=None,
            maxwell_spring_energy_change_kNm=None,
            maxwell_energy_residual_kNm=None,
            brb_normalized_incremental_axial_work=None,
            brb_peak_incremental_total_ductility=None,
            l158_stroke_ratio=None,l158_stroke_status="NOT APPLICABLE",
            l158_terminal_travel_ratio=None,
            literature_diagnostic_status="NOT EVALUATED: requires source parameters and >=2 samples",
            brb_peak_abs_native_core_strain=None,brb_peak_native_fatigue_damage=None,
            fatigue_samples_available=0,fatigue_recorder_status="NOT REQUESTED")
        if record["device_kind"]=="FVD":
            # [REF L158 Sect. 2.2] The 900 mm reference is a piston stroke.
            # This recorder has gravity-relative terminal motion and unverified force sign.
            from components.sections import verified_source_values as _vsv
            limit=_vsv.value("l158.market.stroke_max","m")
            record["l158_terminal_travel_ratio"]=record["peak_displacement_m"]/limit
            record["l158_stroke_status"]="PISTON TRAVEL UNAVAILABLE; TERMINAL COMPARISON ONLY"
        fatigue_rows=[row for row in s if row.get("brb_native_fatigue_damage") is not None
                      and row.get("brb_native_core_strain") is not None]
        if any(row.get("fatigue_recorder_status","NOT REQUESTED")!="NOT REQUESTED" for row in s):
            record["fatigue_samples_available"]=len(fatigue_rows)
            record["fatigue_recorder_status"]=("NATIVE MODEL RESPONSE; NOT EXPERIMENT VALIDATED"
                if len(fatigue_rows)==len(s) else "INCOMPLETE NATIVE FATIGUE RESPONSE")
            if fatigue_rows:
                record["brb_peak_abs_native_core_strain"]=max(abs(row["brb_native_core_strain"]) for row in fatigue_rows)
                record["brb_peak_native_fatigue_damage"]=max(row["brb_native_fatigue_damage"] for row in fatigue_rows)
        p=catalog.get(tag,{}).get("parameters",{})
        provenance=catalog.get(tag,{}).get('source_provenance')
        if provenance is not None:
            record['source_provenance_json']=json.dumps(provenance, ensure_ascii=False, sort_keys=True)
        try:
            if len(t)>=2 and record["device_kind"]=="FVD" and all(p.get(k) is not None for k in ("K","Cd","alpha")):
                # [REF L010 DOI 10.3390/buildings16040711] Model-implied heat only;
                # raw work sign/axis and native gap-free model must be verified.
                diagnostic=maxwell_fvd_energy_balance(t,u,v,f,K_kN_m=p["K"],
                    Cd_kN_s_m_alpha=p["Cd"],alpha=p["alpha"])
                record.update(maxwell_dashpot_energy_estimate_kNm=diagnostic["dashpot_dissipation_kN_m"],
                    maxwell_spring_energy_change_kNm=diagnostic["spring_energy_change_kN_m"],
                    maxwell_energy_residual_kNm=diagnostic["maxwell_energy_balance_residual_kN_m"],
                    literature_diagnostic_status="MODEL-IMPLIED GAP-FREE MAXWELL; SIGN/AXIS UNVERIFIED")
            elif len(t)>=2 and record["device_kind"]=="BRB" and all(p.get(k) is not None for k in ("yield_force_kN","yield_displacement_m")):
                # [REF L012 DOI 10.1016/j.soildyn.2025.109700] Work is relative to
                # the recorder's gravity reference, not full material strain.
                diagnostic=brb_normalized_work(u,f,yield_force_kN=p["yield_force_kN"],
                    yield_displacement_m=p["yield_displacement_m"])
                record.update(brb_normalized_incremental_axial_work=diagnostic["normalized_axial_work"],
                    brb_peak_incremental_total_ductility=diagnostic["peak_absolute_total_ductility"],
                    literature_diagnostic_status="INCREMENTAL PROJECTION ONLY; NOT CORE PLASTIC STRAIN OR FATIGUE")
        except (ValueError, TypeError, OverflowError, ArithmeticError) as exc:
            record["literature_diagnostic_status"]="DIAGNOSTIC REJECTED: "+str(exc)
        result.append(record)
    return result
