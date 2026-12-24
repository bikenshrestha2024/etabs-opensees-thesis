# -*- coding: utf-8 -*-
"""NBC 105:2025 equivalent-static seismic weight and floor force calculator.

Input: ETABS converter story-weight CSV or verified user CSV. Geometry/master-node
metadata are linked to the ETABS export folder. Modal periods can be read from
the active ETABS API session after running a modal case.
The dead/live totals must be independently verified against the project model; this GUI never guesses or extracts them.
Outputs: calculation JSON, storey force CSV, and an OpenSeesPy lateral-load
runner. The runner needs a separately verified structural model already built.
"""
from __future__ import annotations

__release__ = '134'
from OpenSees_Timing_V130 import timed_outputs
from components.shared.timing import OperationTimer
import csv, json, math, os, sys, time, traceback, subprocess, threading, hashlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
from components.inputs.project_workbooks import analysis_output_folder
from components.nbc105.clause_05_dynamic_characteristics import (

    adopted_period_s, amplified_period_s, empirical_period_s, period_factor_deviation

)
from components.nbc105.clause_06_equivalent_static import eccentric_floor_moment_kNm
from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS
try:
    from NBC105_Analysis_Settings_V109 import (
        NBC105_ESM_SYSTEM_FACTORS, calculate_esm,
    )
except Exception as exc:
    raise RuntimeError("Keep NBC105_Analysis_Settings_V109.py beside this GUI.") from exc



def resolve_esm_state_periods(*, height_m, aw_by_axis, factor, states,
                              rayleigh_by_state):
    """Calculate NBC 105 §5.1 adopted periods from case-specific Rayleigh evidence.

    A ULS Rayleigh period cannot be silently reused for a separately modeled
    SLS stiffness state. Workbook-adopted references are not Rayleigh results.
    Values in seconds and wall indices in square metres.

    [REF NBC105-2025 §5.1, printed pp. 28–30 (empirical and Rayleigh adopted period; clause_05_dynamic_characteristics.py)]
    """
    h=float(height_m)
    fac=float(factor)
    if not all(math.isfinite(x) and x>0 for x in (h,fac)):
        raise ValueError("ESM height and empirical factor must be finite positive.")
    results={}
    for state in states:
        state=str(state).upper()
        if state not in ("ULS","SLS"):
            raise ValueError("Unsupported ESM limit state: "+state)
        record=rayleigh_by_state.get(state,{})
        results[state]={}
        for axis in ("X","Y"):
            area=float(aw_by_axis[axis])
            if not math.isfinite(area) or area<=0:
                raise ValueError(f"{state} {axis}: wall Aw must be finite and positive.")
            raw=record.get(axis)
            if raw is None or str(raw).strip()=="":
                raise ValueError(f"{state} {axis}: matching limit-state Rayleigh period is required; do not reuse the other state's period.")
            ray=float(raw)
            if not math.isfinite(ray) or ray<=0:
                raise ValueError(f"{state} {axis}: Rayleigh period must be finite positive.")
            empirical=empirical_period_s(h,'concrete shear-wall',area)
            results[state][axis]=adopted_period_s(empirical,ray,fac)['adopted_s']
    return results


def validated_pdelta_sidecar_path(model_script):
    """Return the legacy P-Delta sidecar only for an existing explicit model.

    A blank/invalid GUI model path previously resolved to Path('').parent == '.'
    and wrote OpenSees_Initial_PDelta_Input_V124.json into the current process
    working directory. This can overwrite an unrelated source file. Returning
    None preserves standalone ESM calculation without creating that sidecar.

    [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (software rule; no external source)]
    """
    value=str(model_script or "").strip()
    if not value:
        return None
    model=Path(value)
    if not model.is_file() or model.suffix.lower()!=".py":
        return None
    return model.parent/"OpenSees_Initial_PDelta_Input_V124.json"


def state_rayleigh_provenance(state, selected_axis, gui_by_axis, sls_by_axis=None):
    """Give each exported case its matching state-specific X/Y Rayleigh metadata.

    Does not generate a period or substitute ETABS modal data. For SLS in a
    joint export, use only independently imported source-matched SLS values.

    [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    selected=str(state).strip().upper()
    if selected not in ("ULS","SLS"):
        raise ValueError("Unknown ESM limit state")
    source=sls_by_axis if selected=="SLS" and sls_by_axis is not None else gui_by_axis
    if not isinstance(source,dict):
        raise ValueError("No period metadata dictionary")
    return {"Rayleigh_T1_X_s":source.get("X") or None,
            "Rayleigh_T1_Y_s":source.get("Y") or None,
            "Rayleigh_evidence_state":selected,
            "Rayleigh_evidence_axis":selected_axis}



def recommended_story_weight_input(export_dir):
    """Choose a complete story ledger only when tags match the current model.

    This verifies import consistency, NOT seismic mass or NBC compliance.
    Original exports are never modified.

    [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    export_dir=Path(export_dir)
    manual=export_dir/'NBC105_ESM_Story_Weights_Input_V108.csv'
    assembled=export_dir/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
    model_path=export_dir/'OpenSees_Complete_Model_Data_V118.json'
    if not (assembled.is_file() and model_path.is_file()):
        return (manual if manual.is_file() else None,
                'No complete model-linked ledger; select verified story weights')
    try:
        rows=read_story_csv(assembled)
        data=json.loads(model_path.read_text(encoding='utf-8-sig'))
        diaphragms=data['diaphragms']
        if not rows or len(rows)!=len(diaphragms):
            raise ValueError('assembled ledger story count differs from current model')
        current={(int(r['story_number']),int(r['master_node_tag'])) for r in rows}
        source={(int(d['storey_number']),int(d['master_tag'])) for d in diaphragms}
        if len(current)!=len(rows) or current!=source:
            raise ValueError('assembled ledger diaphragm tags differ from current model')
        # Matching master tags do not establish a matching seismic-base or height.
        from components.modal.rayleigh_ledger_audit import verify_storey_elevations
        verify_storey_elevations(diaphragms,rows,data['base_z_m'])
        for i,r in enumerate(rows,2):
            for k in ('height_m','dead_load_kN','storage_live_load_kN','other_live_load_kN'):
                v=float(r[k])
                if not math.isfinite(v) or v<0:
                    raise ValueError(f'invalid {k} at assembled ledger row {i}')
        return assembled,('Assembled story-weight ledger selected: diaphragm tags and elevations match the model; '
            'independently review ETABS gravity/live-load components and seismic mass')
    except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
        return (manual if manual.is_file() else None,
                'Assembled ledger rejected ('+str(exc)+'); regenerate/review export')


def read_story_csv(path):
    """Read and validate the story CSV rows, converting numeric columns and master node tags. [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    rows=[]
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        fields=reader.fieldnames or []
        if len(fields)!=len(set(fields)):
            raise ValueError("Duplicate story-weight CSV column heading.")
        for line, r in enumerate(reader,2):
            if None in r or any(value is None for value in r.values()):
                raise ValueError(f"Malformed story-weight CSV row {line}: wrong number of fields.")
            if not str(r.get("story_number","")).strip():
                continue
            for key in ("height_m","dead_load_kN","storage_live_load_kN","other_live_load_kN"):
                value=str(r.get(key,"")).strip()
                if not value:
                    raise ValueError(f"CSV row {line}: {key} is blank; enter verified ETABS data.")
                try: r[key]=float(value)
                except ValueError as e: raise ValueError(f"CSV row {line}: {key} must be numeric.") from e
            tag=str(r.get("master_node_tag","")).strip()
            r["master_node_tag"]=int(tag) if tag else None
            if not r["master_node_tag"]:
                raise ValueError(f"CSV row {line}: no unique rigid-diaphragm master node tag; resolve the mapping before force export.")
            r["story_number"]=int(r["story_number"])
            r["story_name"]=str(r.get("story_name",r["story_number"]))
            # Table 5-1 makes roof live load nil in seismic weight regardless
            # of the entered audit field. Preserve it only as a visible note.
            roof=str(r.get("roof_live_load_kN_ignored","")).strip()
            r["roof_live_load_kN_ignored"]=float(roof) if roof else 0.0
            rows.append(r)
    if not rows: raise ValueError("No storey rows were found in the selected CSV.")
    tags=[r["master_node_tag"] for r in rows]
    if len(set(tags)) != len(tags): raise ValueError("Each storey must have a unique diaphragm master-node tag.")
    return rows


def safe_write(path, text):
    """Write text to a path as UTF-8 without newline translation. [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (software rule; no external source)]"""
    Path(path).write_text(text,encoding="utf-8",newline="")


@timed_outputs('Equivalent-static calculations and case export','outdir')
def write_outputs(template_path, rows, result, direction, polarity, accidental, breadth, outdir, model_script="", support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED"):
    """Write the ESM report, force tables and case export files into the output folder. [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    out=Path(outdir); out.mkdir(parents=True,exist_ok=True)
    ecc_case=(f"E{'+' if int(breadth[1])>0 else '-'}" if accidental and int(breadth[1])!=0 else "E0")
    suffix=f"{result['limit_state']}_{direction}{'+' if polarity>0 else '-'}_{ecc_case}"
    result["response_case"]=suffix
    from components.model.support_case_contract import normalize_support_case
    support_case=normalize_support_case(support_case)
    report=dict(result)
    report["support_case"]=support_case
    mass_policy=str(mass_policy).strip().upper()
    if mass_policy not in ("SOURCE_DISTRIBUTED","STORY_LUMPED_NBC"):
        raise ValueError("Unknown seismic mass operator policy")
    report["seismic_mass_policy"]=mass_policy
    report["comparison_remark"] = result["esm_eligibility"] if not result.get("code_eligible",True) else "Eligible ESM case"
    report["direction_case"]=suffix
    report["calculation_route"]="OPENSEES_DIRECT_ESM"
    report["accidental_torsion_included"]=bool(accidental and int(breadth[1])!=0)
    report["accidental_eccentricity_sign"]=int(breadth[1]) if accidental else 0
    report["accidental_eccentricity_m"]=0.05*float(breadth[0])*abs(int(breadth[1])) if accidental else 0.0
    report["note"]="Story gravity totals are user-verified ETABS inputs. Site subsoil status is reported separately; this calculation is not an independent code-compliance certification."
    out_json=out/f"NBC105_ESM_Calculation_{suffix}_V111.json"
    safe_write(out_json,json.dumps(report,indent=2,ensure_ascii=False))
    out_csv=out/f"NBC105_ESM_Storey_Forces_{suffix}_V111.csv"
    out_png=out/f"NBC105_ESM_Force_Profile_{suffix}_V111.png"
    out_xlsx=out/f"NBC105_ESM_Calculation_{suffix}_V111.xlsx"
    fields=["limit_state","location","z_source","soil_type","Vs30_m_s","soil_type_from_Vs30","N_SPT_blow_30cm","soil_type_from_N_SPT","site_subsoil_status","Z","story_number","story_name","master_node_tag","height_m","dead_load_kN","storage_live_load_kN","storage_factor","other_live_load_kN","other_live_factor","roof_live_load_kN_ignored","seismic_weight_kN","k","floor_force_kN","storey_shear_kN","lateral_force_kN","torsional_moment_kNm"]
    with open(out_csv,"w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for story_index,r in enumerate(result["stories"]):
            fx=r["lateral_force_kN"]*polarity
            e=0.05*float(breadth[0])*int(breadth[1]) if accidental else 0.0
            mz=eccentric_floor_moment_kNm(fx,e,direction) if accidental else 0.0
            w.writerow({"limit_state":result["limit_state"],"location":result.get("location_name",""),"z_source":result.get("zoning_factor_source",""),"soil_type":result["soil_type"],"Vs30_m_s":result.get("vs30_m_s"),"soil_type_from_Vs30":result.get("soil_type_from_vs30"),"N_SPT_blow_30cm":result.get("n_spt_blow_30cm"),"soil_type_from_N_SPT":result.get("soil_type_from_n_spt"),"site_subsoil_status":result["site_subsoil_status"],"Z":result["zoning_factor_Z"],"story_number":r["story_number"],"story_name":r["story_name"],"master_node_tag":r["master_node_tag"],"height_m":r["height_m"],"dead_load_kN":r["dead_load_kN"],"storage_live_load_kN":r["storage_live_load_kN"],"storage_factor":NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS["storage_live"],"other_live_load_kN":r["other_live_load_kN"],"other_live_factor":NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS["other_live"],"roof_live_load_kN_ignored":r["roof_live_load_kN_ignored"],"seismic_weight_kN":r["seismic_weight_kN"],"k":r["distribution_exponent_k"],"floor_force_kN":r["lateral_force_kN"],"storey_shear_kN":sum(x["lateral_force_kN"] for x in result["stories"][story_index:]),"lateral_force_kN":fx,"torsional_moment_kNm":mz})
    # Immediate visualization and workbook for the NBC calculation, before
    # launching the OpenSees structural response runner.
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        floors=result["stories"]
        fig,ax=plt.subplots(1,2,figsize=(10,6),constrained_layout=True)
        ax[0].barh([r["height_m"] for r in floors],[r["lateral_force_kN"] for r in floors],height=max(0.15,0.35*min(r["height_m"] for r in floors)))
        ax[0].set(title="NBC 105:2025 floor forces",xlabel="Fi (kN)",ylabel="Height (m)"); ax[0].grid(axis="x",alpha=.25)
        ax[1].step([sum(x["lateral_force_kN"] for x in floors[i:]) for i in range(len(floors))],[r["height_m"] for r in floors],where="mid")
        ax[1].set(title="Cumulative applied floor force (NOT recovered story shear)",xlabel="Σ Fi above level (kN)",ylabel="Height (m)"); ax[1].grid(alpha=.25)
        fig.suptitle(f"{'COMPARISON ONLY | ' if not result.get('code_eligible',True) else ''}{result['limit_state']} {direction} | Z={result['zoning_factor_Z']:g} | soil {result['soil_type']} | V={result['base_shear_kN']:.3f} kN")
        fig.savefig(out_png,dpi=180); plt.close(fig)
    except ImportError:
        report.setdefault("optional_outputs",[]).append("Matplotlib unavailable: force-profile PNG not generated.")
    try:
        from openpyxl import Workbook
        wb=Workbook(); ws=wb.active; ws.title="NBC ESM Summary"
        for row in (("Item","Value"),("Standard",result["standard"]),("Limit state",result["limit_state"]),("Location",result.get("location_name","")),("Z source",result.get("zoning_factor_source","")),("Z",result["zoning_factor_Z"]),("Soil type",result["soil_type"]),("Vs,30 (m/s)",result.get("vs30_m_s")),("Soil type from Vs,30",result.get("soil_type_from_vs30")),("N-SPT (blows/30 cm)",result.get("n_spt_blow_30cm")),("Soil type from N-SPT",result.get("soil_type_from_n_spt")),("Site subsoil status",result["site_subsoil_status"]),("T1 (s)",result["period_s"]),("Ch(T1)",result["spectral_shape_Ch"]),("Cd(T1)",result["design_coefficient_Cd"]),("Seismic weight W (kN)",result["total_seismic_weight_kN"]),("Base shear V (kN)",result["base_shear_kN"]),("Exponent k",result["period_exponent_k"]),("ESM eligibility",result["esm_eligibility"])): ws.append(row)
        # Full intermediate coefficient and verification ledger for NBC §§5-6.
        # Keep source-derived quantities separate from code acceptance.
        trace=wb.create_sheet("NBC 5-6 Derivation")
        for label, value, basis in (
            ("Case",suffix,"ULS/SLS, force polarity and eccentricity"),
            ("Aw-X m2",report.get("period_selection",{}).get("empirical_Aw_X_m2"),
             "NBC §5.1.2; geometry must be independently verified"),
            ("Aw-Y m2",report.get("period_selection",{}).get("empirical_Aw_Y_m2"),
             "NBC §5.1.2; geometry must be independently verified"),
            ("Directional design T1 s",result["period_s"],"NBC §5.1.1-§5.1.3, lesser of Rayleigh / 1.25 empirical"),
            ("Ch(T1)",result["spectral_shape_Ch"],"NBC Figure 4-1(a), Table 4-1 ESM"),
            ("Z",result["zoning_factor_Z"],"NBC §4.1.4; verify municipality/site"),
            ("Importance I",result["importance_factor_I"] if "importance_factor_I" in result else
             result.get("importance_factor_I", None),"NBC Table 4-4"),
            ("C(T1) = Ch Z I",result["elastic_spectrum_C_k"],"NBC §4.1.1, NOT Cd"),
            ("Cs(T1) = 0.20 C(T1)",0.20*result["elastic_spectrum_C_k"],"NBC §4.2"),
            ("Rmu",result["ductility_factor_R_mu"],"NBC Table 5-2 ULS"),
            ("Omega_u",result["overstrength_factor_Omega_u"],"NBC Table 5-2 ULS"),
            ("Omega_s",result["overstrength_factor_Omega_s"],"NBC Table 5-2 SLS"),
            ("Cd(T1)",result["design_coefficient_Cd"],"ULS C/(Rmu*Omega_u); SLS 0.20*C/Omega_s"),
            ("Seismic weight W kN",result["total_seismic_weight_kN"],"NBC §5.2; not 1D+1L gravity"),
            ("V = Cd*W kN",result["base_shear_kN"],"NBC §6.2"),
            ("Period exponent k",result["period_exponent_k"],"NBC §6.3"),
            ("Σ(Wi hi^k)",sum(x["seismic_weight_kN"]*x["height_m"]**result["period_exponent_k"] for x in result["stories"]),"NBC §6.3 denominator"),
            ("ΣFi kN",result["total_floor_force_kN"],"NBC §6.3"),
            ("V minus ΣFi kN",result["base_shear_kN"]-result["total_floor_force_kN"],"Independent distribution equilibrium"),
            ("Force polarity",polarity,"Positive and negative earthquake require separate solved cases"),
            ("Eccentricity m",0.05*float(breadth[0])*int(breadth[1]) if accidental else 0.0,"NBC §5.6; horizontal orthogonal offset"),
            ("ESM eligibility",result["esm_eligibility"],"NBC §3.2.1, high-rise ULS is reference only"),
            ("Initial P-Delta", "NOT ESTABLISHED BY THIS FORCE WORKBOOK",
             "IS 16700:2023 §7.2(d) requires separate 1.2DL+0.5IL±1.5EL/WL cases"),
            ("Native ETABS equivalence","NOT CERTIFIED", "Reactions, stiffness, loads and boundary constraints not fully matched"),
        ):
            trace.append([label,value,basis])
        trace.column_dimensions["A"].width=36
        trace.column_dimensions["B"].width=36
        trace.column_dimensions["C"].width=86
        trace.freeze_panes="A2"
        algebra=wb.create_sheet("Storey Formula Audit")
        algebra.append(["Story","hi (m)","Wi (kN)","Wi hi^k","Fraction","Fi (kN)","Cumulative applied Fi (kN)","Master node","Code basis"])
        denom=sum(x["seismic_weight_kN"]*x["height_m"]**result["period_exponent_k"] for x in result["stories"])
        for i,floor in enumerate(result["stories"]):
            numerator=floor["seismic_weight_kN"]*floor["height_m"]**result["period_exponent_k"]
            algebra.append([floor["story_name"],floor["height_m"],floor["seismic_weight_kN"],
                numerator,numerator/denom,floor["lateral_force_kN"],
                sum(v["lateral_force_kN"] for v in result["stories"][i:]),
                floor.get("master_node_tag"),"NBC §6.3(1); applied profile not recovered ETABS shear"])
        for col,width in {"A":19,"B":14,"C":17,"D":20,"E":17,"F":19,"G":29,"H":17,"I":63}.items():
            algebra.column_dimensions[col].width=width
        algebra.freeze_panes="A2"
        wf=wb.create_sheet("Storey Forces")
        with open(out_csv,newline="",encoding="utf-8-sig") as f:
            for row in csv.reader(f): wf.append(row)
        wb.save(out_xlsx)
    except ImportError:
        report.setdefault("optional_outputs",[]).append("openpyxl unavailable: calculation workbook not generated.")
        safe_write(out_json,json.dumps(report,indent=2,ensure_ascii=False))
    load_rows=[]
    e=0.05*float(breadth[0])*int(breadth[1]) if accidental else 0.0
    for r in result["stories"]:
        horizontal=polarity*r["lateral_force_kN"]
        fx,fy=(horizontal,0.0) if direction=="X" else (0.0,horizontal)
        mz=eccentric_floor_moment_kNm(horizontal,e,direction) if accidental else 0.0
        load_rows.append({"story_number":r["story_number"],"story_name":r["story_name"],"height_m":r["height_m"],"master_node_tag":int(r["master_node_tag"]),"Fx_kN":fx,"Fy_kN":fy,"Mz_kNm":mz})
    # This script assumes the verified structural domain is already in OpenSees,
    # and gravity has already been applied/committed if required by the model.
    script=[
        "# NBC 105:2025 equivalent-static lateral load case (generated by V111 earthquake-analysis GUI).",
        "# NBC 105:2025 source clauses: §§3.2.1, 4.1-4.2, 5.1-5.2, 5.5.1, 5.5.3, 5.6, 6.1-6.5; Tables 4-1, 5-1, 5-2, 6-1; Annex C/Table C-1.",
        "# REQUIRED: build the validated structural model first, with matching diaphragm master tags.",
        "# Freeze the verified gravity stage before running this lateral case. This file does not create slabs/walls/elements/materials.",
        "import json, openseespy.opensees as ops",
        "import os, csv, math, time, traceback, sys",
        "_esm_case_started = time.perf_counter()",
        "os.environ['OPENSEES_SUPPORT_CASE'] = "+repr(support_case),
        "os.environ['OPENSEES_SEISMIC_MASS_POLICY'] = "+repr(mass_policy),
        "OUTPUT_DIR = "+repr(str(out.resolve())),
        "sys.path.insert(0,os.path.join(os.path.dirname("+repr(str(model_script))+"),'OpenSees_Runtime_V118'))",
        "sys.path.insert(0,"+repr(str(HERE))+")",
        "from OpenSees_Timing_V130 import StageTimer",
        "import atexit",
        "_processing_timer=StageTimer(OUTPUT_DIR,'Equivalent-static solver and response export')",
        "atexit.register(_processing_timer.finish)",
        "os.makedirs(OUTPUT_DIR, exist_ok=True)",
        "LOG_PATH = os.path.join(OUTPUT_DIR, 'NBC105_ESM_OpenSees_Run_'+"+repr(suffix)+"+'.log')",
        "_log_file = open(LOG_PATH,'w',encoding='utf-8')",
        "class _Tee:",
        "    def __init__(self,*streams): self.streams=streams",
        "    def write(self,text):",
        "        for s in self.streams: s.write(text); s.flush()",
        "    def flush(self): [s.flush() for s in self.streams]",
        "sys.stdout = _Tee(sys.__stdout__,_log_file); sys.stderr = _Tee(sys.__stderr__,_log_file)",
        "MODEL_BUILDER_SCRIPT = "+repr(str(Path(model_script).resolve()) if model_script else ""),
        "if not MODEL_BUILDER_SCRIPT: raise RuntimeError('Select a complete OpenSeesPy model builder in the earthquake-analysis GUI first.')",
        "if not os.path.isfile(MODEL_BUILDER_SCRIPT): raise FileNotFoundError(MODEL_BUILDER_SCRIPT)",
        "import runpy",
        "sys.path.insert(0, "+repr(str(HERE))+ ")",
        "sys.path.insert(0, os.path.join(os.path.dirname(MODEL_BUILDER_SCRIPT), 'OpenSees_Runtime_V118'))",
        "from OpenSees_Step13_Analysis_Basis_V115 import validate_initial_pdelta_results",
        "print('Building OpenSees model from:', MODEL_BUILDER_SCRIPT)",
        "MODEL_WORKDIR=os.path.dirname(MODEL_BUILDER_SCRIPT)",
        "os.chdir(MODEL_WORKDIR)",
        "from OpenSees_Initial_PDelta_V124 import ensure_initial_checks",
        "_esm_pdelta_started = time.perf_counter()",
        "ensure_initial_checks(MODEL_WORKDIR)",
        "_esm_pdelta_elapsed = time.perf_counter() - _esm_pdelta_started",
        "os.environ['OPENSEES_GRAVITY_PROFILE'] = 'SEISMIC_SOURCE'",
        "os.environ['OPENSEES_LIMIT_STATE'] = "+repr(result["limit_state"]),
        "_esm_build_started = time.perf_counter()",
        "_MODEL_NAMESPACE = runpy.run_path(MODEL_BUILDER_SCRIPT, run_name='__main__')",
        "from components.model.load_case_purpose import require_seismic_build_report",
        "require_seismic_build_report(_MODEL_NAMESPACE.get('MODEL_REPORT'))",
        "_esm_build_elapsed = time.perf_counter() - _esm_build_started",
        "from components.model.support_case_contract import require_runtime_support_case",
        "SUPPORT_CASE_VERIFICATION = require_runtime_support_case(os.environ['OPENSEES_SUPPORT_CASE'], _MODEL_NAMESPACE.get('MODEL_REPORT'))",
        "print('[SELECTED SUPPORT CASE VERIFIED]', SUPPORT_CASE_VERIFICATION,flush=True)",
        "IS16700_PDELTA_AUDIT = validate_initial_pdelta_results(_MODEL_NAMESPACE.get('IS16700_INITIAL_PDELTA_RESULTS'), lateral_actions=('EL',), directions=('X','Y'))",
        "print('Recorded independent signed IS16700 initial PDelta case evidence (fresh solver domains; not the tangent stiffness of ETABS dependent EQX/EQY case):', IS16700_PDELTA_AUDIT)",
        "os.chdir(OUTPUT_DIR)",
        "available_nodes=set(ops.getNodeTags())",
        "missing_masters=[row['master_node_tag'] for row in "+repr(load_rows)+" if row['master_node_tag'] not in available_nodes]",
        "if missing_masters: raise RuntimeError('Diaphragm master node(s) missing from model: '+str(missing_masters))",
        "ops.loadConst('-time', 0.0)  # after the required initial P-Delta stage, freeze the reviewed gravity state before this NBC ESM load case",
        "ESM_CASE = "+repr(suffix),
        "ESM_DIRECTION = "+repr(direction),
        "ESM_LOADS = "+repr(load_rows),
        "if any(ESM_LOADS[i]['height_m'] >= ESM_LOADS[i+1]['height_m'] for i in range(len(ESM_LOADS)-1)): raise RuntimeError('ESM story rows must have strictly increasing story elevation; drift and section-force reconstruction otherwise invalid')",
        "_run_started = time.perf_counter()",
        "ESM_LOAD_PATTERN_TAG = 98001",
        "ESM_TIME_SERIES_TAG = 98001",
        "# Model construction and gravity freeze are completed above, before creating this seismic pattern.",
        "DOF = 1 if ESM_DIRECTION == 'X' else 2",
        "MODEL_DATA_PATH=os.path.join(os.path.dirname(MODEL_BUILDER_SCRIPT),'OpenSees_Complete_Model_Data_V118.json')",
        "if not os.path.isfile(MODEL_DATA_PATH): raise FileNotFoundError('ESM reaction recording requires '+MODEL_DATA_PATH)",
        "with open(MODEL_DATA_PATH,encoding='utf-8-sig') as _stream: MODEL_DATA=json.load(_stream)",
        "# Reactions must follow the actual assembled solver restraints, not the 76-node source export.",
        "from components.model.support_case_contract import solver_reaction_support_tags",
        "ESM_SUPPORT_NODES=solver_reaction_support_tags(_MODEL_NAMESPACE.get('MODEL_REPORT'), os.environ['OPENSEES_SUPPORT_CASE'])",
        "if not ESM_SUPPORT_NODES: raise ValueError('No support nodes found for ESM reaction recording')",
        "ops.reactions()",
        "BASE_REACTION_BEFORE_KN = sum(ops.nodeReaction(n, DOF) for n in ESM_SUPPORT_NODES)",
        "BASE_REACTIONS_BEFORE = {n:[float(ops.nodeReaction(n,j)) for j in range(1,7)] for n in ESM_SUPPORT_NODES}",
        "ALL_GRAVITY_U={n:list(ops.nodeDisp(n)) for n in ops.getNodeTags()}",
        "import importlib.util as _ilu  # frame N, V, T, M after the gravity freeze; loaded from this repository so older export runtimes need no copy",
        "_ma_spec=_ilu.spec_from_file_location('nbc105_member_actions',os.path.join("+repr(str(HERE.parents[1]))+",'components','shared','member_actions.py'))",
        "_member_actions=_ilu.module_from_spec(_ma_spec); _ma_spec.loader.exec_module(_member_actions)",
        "ESM_FRAMES=_member_actions.frame_members(MODEL_DATA); ESM_FRAME_LENGTHS=[m['length_m'] for m in ESM_FRAMES]",
        "ESM_FRAME_BASELINE=_member_actions.capture_local_end_forces(ops,ESM_FRAMES)",
        "_sa_spec=_ilu.spec_from_file_location('nbc105_shell_actions',os.path.join("+repr(str(HERE.parents[1]))+",'components','shared','shell_actions.py'))",
        "_shell_actions=_ilu.module_from_spec(_sa_spec); _sa_spec.loader.exec_module(_shell_actions)",
        "ESM_SHELLS=_shell_actions.shell_elements(ops); ESM_SHELL_BASELINE=_shell_actions.capture_resultants(ops,ESM_SHELLS)",
        "_ct_spec=_ilu.spec_from_file_location('nbc105_component_transfer',os.path.join("+repr(str(HERE.parents[1]))+",'components','shared','component_transfer.py'))",
        "_component_transfer=_ilu.module_from_spec(_ct_spec); _ct_spec.loader.exec_module(_component_transfer)",
        "ESM_STATE_BASELINE=_component_transfer.capture_state(ops)",
        "GRAVITY_BASELINE_U = {row['master_node_tag']: ops.nodeDisp(row['master_node_tag'], DOF) for row in ESM_LOADS}",
        "ops.timeSeries('Linear', ESM_TIME_SERIES_TAG)",
        "ops.pattern('Plain', ESM_LOAD_PATTERN_TAG, ESM_TIME_SERIES_TAG)",
        "for row in ESM_LOADS:",
        "    ops.load(row['master_node_tag'], row['Fx_kN'], row['Fy_kN'], 0.0, 0.0, 0.0, row['Mz_kNm'])",
        "ops.wipeAnalysis()",
        "ops.constraints('Transformation')  # required for rigidDiaphragm MP constraints",
        "ops.numberer('RCM')",
        "# Elastic model: keep the factorisation of the gravity tangent; Newton otherwise. The convergence test is the same.",
        "_esm_elastic=(_MODEL_NAMESPACE.get('MODEL_REPORT') or {}).get('mode')=='elastic'",
        "ops.system(*(('SparseGeneral','-piv') if _esm_elastic else ('UmfPack',)))",
        "ops.test('NormDispIncr', 1.0e-8, 50, 0)",
        "ops.algorithm(*(('ModifiedNewton','-factoronce') if _esm_elastic else ('Newton',)))",
        "ops.integrator('LoadControl', 0.1)",
        "ops.analysis('Static')",
        "_esm_lateral_started = time.perf_counter()",
        "ESM_BASE_CURVE=[]",
        "def _record_esm_state():",
        "    ops.reactions()",
        "    reaction=sum(float(ops.nodeReaction(n,DOF)) for n in ESM_SUPPORT_NODES)-BASE_REACTION_BEFORE_KN",
        "    roof=max(ESM_LOADS,key=lambda x:float(x['height_m']))",
        "    ESM_BASE_CURVE.append({'load_factor':float(ops.getLoadFactor(ESM_LOAD_PATTERN_TAG)), 'time_s':float(ops.getTime()), 'base_shear_kN':-reaction, 'roof_displacement_m':float(ops.nodeDisp(roof['master_node_tag'],DOF)-GRAVITY_BASELINE_U[roof['master_node_tag']])})",
        "ok=0",
        "for _step in range(10):",
        "    ok=ops.analyze(1)",
        "    if ok != 0: break",
        "    _record_esm_state()",
        "if ok != 0:",
        "    ops.wipeAnalysis(); ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('UmfPack')",
        "    ops.test('NormDispIncr', 1.0e-7, 100, 0); ops.algorithm('NewtonLineSearch')",
        "    ops.analysis('Static')",
        "    # Earlier successful steps remain committed. Advance only to factor 1.",
        "    ok = 0",
        "    for _recovery_step in range(21):",
        "        remaining = 1.0 - float(ops.getLoadFactor(ESM_LOAD_PATTERN_TAG))",
        "        if remaining <= 1.0e-10: break",
        "        ops.integrator('LoadControl', min(0.05, remaining))",
        "        ok = ops.analyze(1)",
        "        if ok != 0: break",
        "        _record_esm_state()",
        "if ok != 0:",
        "    raise RuntimeError(f'NBC ESM static analysis did not converge; OpenSees return code={ok}. Review model, sections, gravity state, constraints, and solver log.')",
        "if abs(float(ops.getLoadFactor(ESM_LOAD_PATTERN_TAG)) - 1.0) > 1.0e-8:",
        "    raise RuntimeError('ESM did not reach the intended load factor 1.0; response output suppressed.')",
        "_esm_lateral_elapsed = time.perf_counter() - _esm_lateral_started",
        "_esm_output_started = time.perf_counter()",
        "ops.reactions()",
        "ESM_RESPONSE = []",
        "KD = "+repr(result["deflection_scale_factor_kd"]),
        "R_MU = "+repr(result["ductility_factor_R_mu"]),
        "LIMIT_STATE = "+repr(result["limit_state"]),
        "DRIFT_LIMIT = "+repr(result["drift_limit_ratio"]),
        "print('ESM REMARK:',"+repr(result["esm_eligibility"])+")",
        "PREV_U = 0.0; PREV_RAW = 0.0; PREV_H = 0.0",
        "for row in ESM_LOADS:",
        "    n = row['master_node_tag']; u_raw=ops.nodeDisp(n,DOF)-GRAVITY_BASELINE_U[n]",
        "    displacement_factor = (R_MU if LIMIT_STATE == 'ULS' else 1.0) * KD",
        "    u_design = u_raw * displacement_factor",
        "    story_h = row['height_m'] - PREV_H",
        "    raw_drift_signed = (u_raw-PREV_RAW)/story_h if story_h > 0 else float('nan')",
        "    elastic_drift = abs(u_raw-(PREV_U/((R_MU if LIMIT_STATE == 'ULS' else 1.0)*KD)))/story_h if story_h > 0 else float('nan')",
        "    drift_ratio = abs(u_design-PREV_U)/story_h if story_h > 0 else float('nan')",
        "    story_shear = sum(x['Fx_kN'] if ESM_DIRECTION == 'X' else x['Fy_kN'] for x in ESM_LOADS if x['height_m'] >= row['height_m'])",
        "    drift_m = abs(u_raw-(PREV_U/((R_MU if LIMIT_STATE == 'ULS' else 1.0)*KD)))",
        "    story_stiffness_kN_per_m = abs(story_shear)/drift_m if drift_m > 1.0e-15 else float('inf')",
        "    ESM_RESPONSE.append({**row, 'response_case':"+repr(suffix)+", 'drift_basis':'ETABS_COMPARISON', 'U_elastic_m':u_raw, 'U_design_m':u_design, 'raw_signed_interstory_drift_ratio':raw_drift_signed, 'raw_abs_interstory_drift_ratio':abs(raw_drift_signed), 'raw_response_basis':'UNAMPLIFIED_INCREMENT_FROM_GRAVITY_BASELINE', 'story_height_m':story_h, 'elastic_drift_ratio':elastic_drift, 'design_drift_ratio':drift_ratio, 'story_shear_kN':story_shear, 'story_shear_basis':'SUM_OF_APPLIED_FLOOR_LOADS_NOT_RECOVERED_SECTION_CUT', 'etabs_dependent_nonlinear_stiffness_matched':False, 'story_stiffness_kN_per_m':story_stiffness_kN_per_m, 'drift_limit':DRIFT_LIMIT, 'drift_screen_pass':(drift_ratio <= DRIFT_LIMIT)})",
        "    PREV_U=u_design; PREV_RAW=u_raw; PREV_H=row['height_m']",
        "BASE_REACTION_KN = sum(ops.nodeReaction(n, DOF) for n in ESM_SUPPORT_NODES) - BASE_REACTION_BEFORE_KN",
        "APPLIED_BASE_SHEAR_KN = sum(row['Fx_kN'] if ESM_DIRECTION == 'X' else row['Fy_kN'] for row in ESM_LOADS)",
        "BASE_SHEAR_ERROR_PCT = abs(BASE_REACTION_KN + APPLIED_BASE_SHEAR_KN)/max(abs(APPLIED_BASE_SHEAR_KN),1.0e-12)*100.0",
        "if not (BASE_SHEAR_ERROR_PCT <= 0.1): raise RuntimeError(f'Signed incremental base reaction fails independent lateral equilibrium check: {BASE_SHEAR_ERROR_PCT:.6g}%')",
        "for response in ESM_RESPONSE:",
        "    n = response['master_node_tag']",
        "    response['diaphragm_Rz_increment_rad'] = float(ops.nodeDisp(n, 6) - ALL_GRAVITY_U[n][5])",
        "    response['applied_torque_about_global_Z_kNm'] = sum(float(ops.nodeCoord(r['master_node_tag'], 1)) * r['Fy_kN'] - float(ops.nodeCoord(r['master_node_tag'], 2)) * r['Fx_kN'] + r['Mz_kNm'] for r in ESM_LOADS if r['height_m'] >= response['height_m'])",
        # NBC 105:2025 §5.1.1 Eq. 5.1(1) Rayleigh period from this OpenSees case; §5.1 adopts the
        # lesser of it and 1.25 x empirical. d_i: diaphragm-master translation increment (no torsion term).
        "_RAY_W="+repr({int(r["story_number"]):float(r["seismic_weight_kN"]) for r in result["stories"]}),
        "_ray=[(_RAY_W.get(int(r['story_number'])),float(r['Fx_kN'] if ESM_DIRECTION == 'X' else r['Fy_kN']),float(r['U_elastic_m'])) for r in ESM_RESPONSE]",
        "_ray_den=9.81*sum(f*d for w,f,d in _ray)",
        "ESM_RAYLEIGH_T1_S=2.0*math.pi*math.sqrt(sum(w*d*d for w,f,d in _ray)/_ray_den) if _ray and all(w for w,f,d in _ray) and _ray_den>0 else None",
        "ESM_DESIGN_T1_S="+repr(float(result["period_s"])),
        "ESM_RAYLEIGH={'schema':'nbc105-esm-rayleigh-v1','response_case':ESM_CASE,'axis':ESM_DIRECTION,'clause':'NBC 105:2025 5.1.1 Eq. 5.1(1); 5.1 lesser of Rayleigh and 1.25 x empirical','rayleigh_T1_s':ESM_RAYLEIGH_T1_S,'design_T1_used_s':ESM_DESIGN_T1_S,'g_m_s2':9.81,'basis':'W_i NBC Table 5-1 storey weights; F_i this case floor forces; d_i diaphragm-master translation increment from the frozen gravity state (PDelta transformation as built)','status':('NOT_COMPUTED' if ESM_RAYLEIGH_T1_S is None else 'REVIEW_DESIGN_PERIOD_EXCEEDS_RAYLEIGH_5_1_ADOPTS_LESSER' if ESM_DESIGN_T1_S>ESM_RAYLEIGH_T1_S*1.001 else 'DESIGN_PERIOD_NOT_ABOVE_RAYLEIGH')}",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_Rayleigh_Period_'+ESM_CASE+'.json'),'w',encoding='utf-8') as f: json.dump(ESM_RAYLEIGH,f,indent=2)",
        "print('NBC 5.1 Rayleigh T1 (s):',ESM_RAYLEIGH_T1_S,'| design T1 used (s):',ESM_DESIGN_T1_S,'|',ESM_RAYLEIGH['status'])",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_OpenSees_Response_'+ESM_CASE+'.json'),'w',encoding='utf-8') as f: json.dump(ESM_RESPONSE,f,indent=2)",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_OpenSees_Response_'+ESM_CASE+'.csv'),'w',newline='',encoding='utf-8-sig') as f:",
        "    import csv; w=csv.DictWriter(f,fieldnames=list(ESM_RESPONSE[0]) if ESM_RESPONSE else []); w.writeheader(); w.writerows(ESM_RESPONSE)",
        # Independent per-node displacement ledger and explicit provenance.
        "import hashlib as _hashlib",
        "_hash=_hashlib.sha256()",
        "with open(MODEL_DATA_PATH,'rb') as _sf:",
        "    for _block in iter(lambda:_sf.read(1048576),b''): _hash.update(_block)",
        "_digest=_hash.hexdigest()",
        "ESM_META={'schema':'esm-response-source-v1','model_sha256':_digest,'limit_state':LIMIT_STATE,'axis':ESM_DIRECTION,'response_case':ESM_CASE,'story_shear_basis':'SUM_OF_APPLIED_FLOOR_LOADS_NOT_RECOVERED_SECTION_CUT','gravity_baseline_subtracted':True,'source_model':MODEL_DATA_PATH}",
        "_wall_basis = _MODEL_NAMESPACE.get('MODEL_REPORT') or {}",
        "ESM_META.update({key:_wall_basis.get(key) for key in ('wall_flexural_stiffness_basis', 'wall_stiffness_factor')})",
        "if _wall_basis.get('elastic_wall_edges'): ESM_META['elastic_wall_edges']=_wall_basis['elastic_wall_edges']",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_OpenSees_Response_META_'+ESM_CASE+'.json'),'w',encoding='utf-8') as f: json.dump(ESM_META,f,indent=2)",
        "ESM_NODE_MAP={}",
        "TOPO_PATH=os.path.join(os.path.dirname(MODEL_BUILDER_SCRIPT),'OpenSees_Element_Connectivity.json')",
        "if os.path.isfile(TOPO_PATH):",
        "    with open(TOPO_PATH,encoding='utf-8-sig') as tf: topo=json.load(tf)",
        "    ESM_NODE_MAP={str(r['opensees_node_tag']):r.get('etabs_point_name') for r in topo.get('node_map',[]) if r.get('opensees_node_tag') is not None}",
        "ESM_ALL_NODE_ROWS=[]",
        "for node in ops.getNodeTags():",
        "    nid=int(node);cur=list(ops.nodeDisp(nid));init=ALL_GRAVITY_U[nid];xyz=ops.nodeCoord(nid)",
        "    d=[float(cur[j])-float(init[j]) for j in range(3)]",
        "    ESM_ALL_NODE_ROWS.append(dict(opensees_node_tag=nid,etabs_point_name=ESM_NODE_MAP.get(str(nid)),x_m=xyz[0],y_m=xyz[1],z_m=xyz[2],du_x_m=d[0],du_y_m=d[1],du_z_m=d[2],design_du_x_m=d[0]*displacement_factor,design_du_y_m=d[1]*displacement_factor,response_case=ESM_CASE,limit_state=LIMIT_STATE,model_sha256=_digest))",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_All_Node_Displacements_'+ESM_CASE+'.csv'),'w',newline='',encoding='utf-8-sig') as f:",
        "    import csv;writer=csv.DictWriter(f,fieldnames=list(ESM_ALL_NODE_ROWS[0]) if ESM_ALL_NODE_ROWS else ['opensees_node_tag']);writer.writeheader();writer.writerows(ESM_ALL_NODE_ROWS)",
        "ESM_BASE_CURVE_PATH=os.path.join(OUTPUT_DIR,'NBC105_ESM_BaseShear_RoofDisplacement_'+ESM_CASE+'.csv')",
        "with open(ESM_BASE_CURVE_PATH,'w',newline='',encoding='utf-8-sig') as f:",
        "    import csv; w=csv.DictWriter(f,fieldnames=['load_factor','time_s','base_shear_kN','roof_displacement_m']); w.writeheader(); w.writerows(ESM_BASE_CURVE)",
        "SUPPORT_REACTION_ROWS=[]",
        "for n in ESM_SUPPORT_NODES:",
        "    values=[float(ops.nodeReaction(n,j))-BASE_REACTIONS_BEFORE[n][j-1] for j in range(1,7)]",
        "    SUPPORT_REACTION_ROWS.append(dict(node_tag=n,Fx_kN=values[0],Fy_kN=values[1],Fz_kN=values[2],Mx_kNm=values[3],My_kNm=values[4],Mz_kNm=values[5]))",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_Support_Reactions_'+ESM_CASE+'.csv'),'w',newline='',encoding='utf-8-sig') as f:",
        "    import csv; w=csv.DictWriter(f,fieldnames=list(SUPPORT_REACTION_ROWS[0]) if SUPPORT_REACTION_ROWS else ['node_tag']); w.writeheader(); w.writerows(SUPPORT_REACTION_ROWS)",
        "ESM_FRAME_LOCAL=_member_actions.capture_local_end_forces(ops,ESM_FRAMES)-ESM_FRAME_BASELINE",
        "ESM_MEMBER_PATHS=_member_actions.write_member_actions(OUTPUT_DIR,'NBC105_ESM_'+ESM_CASE,ESM_FRAMES,_member_actions.section_actions(ESM_FRAME_LOCAL,ESM_FRAME_LENGTHS),case=ESM_CASE,state=LIMIT_STATE,method='ESM',basis='SIGNED_INCREMENT_FROM_GRAVITY_BASELINE',model_sha256=_digest,residuals=_member_actions.end_residuals(ESM_FRAME_LOCAL,ESM_FRAME_LENGTHS),missing=[m['solver_tag'] for m,row in zip(ESM_FRAMES,ESM_FRAME_LOCAL) if not all(map(math.isfinite,row))],notes=['Signed NBC design-force increment over the frozen gravity state (unamplified by kd or R_mu). Combine with gravity per NBC 3.6 separately.','Local end forces of the as-built PDelta transformation; the residual checks straight-member statics.'])",
        "ESM_SHELL_PATHS=_shell_actions.write_shell_actions(OUTPUT_DIR,'NBC105_ESM_'+ESM_CASE,ESM_SHELLS,_shell_actions.capture_resultants(ops,ESM_SHELLS)-ESM_SHELL_BASELINE,case=ESM_CASE,state=LIMIT_STATE,method='ESM',basis='SIGNED_INCREMENT_FROM_GRAVITY_BASELINE',model_sha256=_digest,notes=['Signed NBC design-force increment over the frozen gravity state. Combine with gravity per NBC 3.6 separately.'])",
        "ESM_COMPONENT_PATHS=[]",
        "try:",
        "    with open(os.path.join(os.path.dirname(MODEL_BUILDER_SCRIPT),'OpenSees_Complete_Model_Config_V118.json'),encoding='utf-8-sig') as _stream: _roles=json.load(_stream).get('display_member_roles')",
        "    ESM_COMPONENT_PATHS=_component_transfer.record(OUTPUT_DIR,'NBC105_ESM_'+ESM_CASE,MODEL_DATA,_component_transfer.capture_state(ops),baseline=ESM_STATE_BASELINE,roles=_roles,case=ESM_CASE,state=LIMIT_STATE,method='ESM',basis='SIGNED_INCREMENT_FROM_GRAVITY_BASELINE',model_sha256=_digest,period_s=ESM_DESIGN_T1_S,displacement_factor=displacement_factor,notes=['Signed NBC design-force increment over the frozen gravity state. Combine with gravity per NBC 3.6 separately.','Pseudo-velocity = 2 pi / T1 x elongation at the design period; design columns include R_mu (ULS, NBC 5.5.1) and k_d (NBC 6.5, Table 6-1).'])",
        "except Exception as _exc: print('[ESM COMPONENT TRANSFER ERROR]',repr(_exc),flush=True)",
        "from components.shared.response_recorders import write_recorder_index",
        "recorder_files = [(os.path.basename(ESM_BASE_CURVE_PATH), ['accepted load factor', 'base shear', 'roof displacement']), ('NBC105_ESM_OpenSees_Response_'+ESM_CASE+'.csv', ['story displacement', 'story drift', 'story shear', 'secant story stiffness', 'diaphragm rotation', 'applied global Z torque']), ('NBC105_ESM_Support_Reactions_'+ESM_CASE+'.csv', ['incremental support forces and moments']), ('NBC105_ESM_All_Node_Displacements_'+ESM_CASE+'.csv', ['every node displacement increment and ETABS source ID']), ('NBC105_ESM_OpenSees_Response_META_'+ESM_CASE+'.json', ['model SHA256 and response provenance'])]",
        "recorder_files += [(os.path.basename(path), channels) for path, channels in zip(ESM_MEMBER_PATHS, (['signed frame section actions at five stations'], ['per-member peak actions'], ['member action schema and sign convention']), strict=True)]",
        "recorder_files.append(('NBC105_ESM_Rayleigh_Period_'+ESM_CASE+'.json', ['NBC 5.1.1 Rayleigh period from this case']))",
        "recorder_files += [(os.path.basename(path), channels) for path, channels in zip(ESM_SHELL_PATHS, (['signed wall and slab shell resultants'], ['shell action schema and category peaks']), strict=True)]",
        "recorder_files += [(os.path.basename(path), ['component demands and load transfer']) for path in ESM_COMPONENT_PATHS]",
        "write_recorder_index(OUTPUT_DIR, 'equivalent_static', recorder_files, notes=['The roof curve follows the equivalent static load increments.', 'Local section actions use the positive cut face. The floor torque sums applied loads above each storey about the global Z axis.'], filename='Response_Recorder_Index_'+ESM_CASE+'.json')",
        "try:",
        "    if os.environ.get('OPENSEES_ESM_OPTIONAL_OUTPUTS', '1') != '1': raise ImportError('Optional ESM plotting deferred in fast I/O mode')",
        "    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt",
        "    fig, ax=plt.subplots(1,5,figsize=(20,6),constrained_layout=True); h=[r['height_m'] for r in ESM_RESPONSE]",
        "    ax[0].barh(h,[r['Fx_kN'] if ESM_DIRECTION=='X' else r['Fy_kN'] for r in ESM_RESPONSE]); ax[0].set(title='Floor force',xlabel='Fi (kN)',ylabel='Height (m)')",
        "    ax[1].step([r['story_shear_kN'] for r in ESM_RESPONSE],h,where='mid'); ax[1].set(title='Storey shear',xlabel='Vi (kN)')",
        "    ax[2].plot([1000*r['U_design_m'] for r in ESM_RESPONSE],h,'o-'); ax[2].set(title='Design displacement',xlabel='u (mm)')",
        "    ax[3].barh(h,[r['design_drift_ratio'] for r in ESM_RESPONSE]); ax[3].axvline(DRIFT_LIMIT,color='r',ls='--'); ax[3].set(title='Design drift [ETABS_COMPARISON]',xlabel='Drift ratio')",
        "    ax[4].plot([r['story_stiffness_kN_per_m']/1000 for r in ESM_RESPONSE],h,'o-'); ax[4].set(title='Secant storey stiffness',xlabel='ki (MN/m)')",
        "    [a.grid(alpha=.25) for a in ax]; fig.suptitle('NBC 105:2025 '+ESM_CASE+' | V='+str(round(abs(APPLIED_BASE_SHEAR_KN),3))+' kN'); fig.savefig(os.path.join(OUTPUT_DIR,'NBC105_ESM_Response_Profiles_'+ESM_CASE+'.png'),dpi=180); plt.close(fig)",
        "except ImportError: print('ESM response plot deferred or Matplotlib unavailable.')",
        "try:",
        "    if os.environ.get('OPENSEES_ESM_OPTIONAL_OUTPUTS', '1') != '1': raise ImportError('Optional ESM workbook deferred in fast I/O mode')",
        "    from openpyxl import Workbook",
        "    wb=Workbook(); ws=wb.active; ws.title='ESM Summary'; ws.append(['Item','Value'])",
        "    for item,value in [('Case',ESM_CASE),('Limit state',LIMIT_STATE),('Design base shear (kN)',APPLIED_BASE_SHEAR_KN),('Base reaction (kN)',BASE_REACTION_KN),('Equilibrium error (%)',BASE_SHEAR_ERROR_PCT),('Drift limit',DRIFT_LIMIT),('kD',KD)]: ws.append([item,value])",
        "    wr=wb.create_sheet('OpenSees Response'); wr.append(list(ESM_RESPONSE[0]) if ESM_RESPONSE else []); [wr.append([r.get(k) for k in ESM_RESPONSE[0]]) for r in ESM_RESPONSE]",
        "    wb.save(os.path.join(OUTPUT_DIR,'NBC105_ESM_OpenSees_Response_'+ESM_CASE+'.xlsx'))",
        "except ImportError: print('ESM response workbook deferred or openpyxl unavailable.')",
        "print('OpenSees ESM elapsed (s):', round(time.perf_counter()-_run_started,3))",
        "print('Run log:', LOG_PATH)",
        "print('NBC ESM case completed:', ESM_CASE, '| stories:', len(ESM_RESPONSE), '| design V (kN):', "+repr(result["base_shear_kN"])+")",
        "print('Base reaction (kN):', BASE_REACTION_KN, '| applied shear (kN):', APPLIED_BASE_SHEAR_KN, '| equilibrium error (%):', BASE_SHEAR_ERROR_PCT)",
        "from OpenSees_Response_Checks_V132 import export_static_response",
        "export_static_response(ops,MODEL_BUILDER_SCRIPT,OUTPUT_DIR,ESM_RESPONSE,LIMIT_STATE,ALL_GRAVITY_U,(R_MU if LIMIT_STATE=='ULS' else 1.)*KD)",
        "ESM_CASE_TIMING={'schema':'esm-case-timing-v1','response_case':ESM_CASE,'limit_state':LIMIT_STATE,'axis':ESM_DIRECTION,'model_sha256':_digest,'support_case':os.environ['OPENSEES_SUPPORT_CASE'],'seismic_mass_policy':os.environ['OPENSEES_SEISMIC_MASS_POLICY'],'initial_signed_checks_s':round(_esm_pdelta_elapsed,3),'model_build_gravity_s':round(_esm_build_elapsed,3),'lateral_solver_s':round(_esm_lateral_elapsed,3),'response_export_s':round(time.perf_counter()-_esm_output_started,3),'total_elapsed_s':round(time.perf_counter()-_esm_case_started,3),'engineering_acceptance':'NOT_VERIFIED'}",
        "with open(os.path.join(OUTPUT_DIR,'NBC105_ESM_Case_Timings_'+ESM_CASE+'.json'),'w',encoding='utf-8') as stream: json.dump(ESM_CASE_TIMING,stream,indent=2)",
        "print('[ESM CASE TIMING]',json.dumps(ESM_CASE_TIMING),flush=True)",
        "_processing_timer.finish('completed')",
        "print('Master-node displacement/drift results saved under', OUTPUT_DIR)",
        "# Interpret displacements using NBC 105:2025 §§5.5.1, 5.5.3, 6.5 and effective stiffness per §3.4.",
    ]
    out_py=out/f"OpenSees_Direct_NBC105_ESM_Load_And_Static_Analysis_{suffix}_V111.py"
    safe_write(out_py,"\n".join(script)+"\n")
    return tuple([out_json,out_csv,out_py]+[p for p in (out_png,out_xlsx) if p.is_file()])


def verify_generated_esm_result(script_path, export_dir):
    """[REF docs/source/components/equivalent_static/calculation_and_gui.py.md]
    Verify saved result identity, finite story responses and reaction evidence.

    A passed saved-artifact gate is NOT seismic eligibility, source model
    equivalence, complete design review or NBC acceptance.
    """
    import hashlib
    import re
    runner=Path(script_path).expanduser().resolve(strict=True)
    match=re.fullmatch(
        r"OpenSees_(?:Direct_)?NBC105_ESM_Load_And_Static_Analysis_(.+)_V111",
        runner.stem)
    if not match:
        raise ValueError("Unrecognized generated ESM runner: "+runner.name)
    case=match.group(1)
    output=runner.parent
    def required(name):
        file=output/name
        if not file.is_file() or file.stat().st_size==0:
            raise ValueError("ESM saved evidence is missing/empty: "+name)
        return file
    meta_path=required("NBC105_ESM_OpenSees_Response_META_"+case+".json")
    response_path=required("NBC105_ESM_OpenSees_Response_"+case+".json")
    calculation_path=required("NBC105_ESM_Calculation_"+case+"_V111.json")
    recorder=required("Response_Recorder_Index_"+case+".json")
    support=required("NBC105_ESM_Support_Reactions_"+case+".csv")
    model=Path(export_dir).expanduser().resolve(strict=True)/"OpenSees_Complete_Model_Data_V118.json"
    if not model.is_file():
        raise ValueError("ESM source model data missing: "+str(model))
    with model.open("rb") as stream:
        digest=hashlib.file_digest(stream,"sha256").hexdigest()
    metadata=json.loads(meta_path.read_text(encoding="utf-8-sig"))
    responses=json.loads(response_path.read_text(encoding="utf-8-sig"))
    calculation=json.loads(calculation_path.read_text(encoding="utf-8-sig"))
    index=json.loads(recorder.read_text(encoding="utf-8-sig"))
    parts=case.split("_",2)
    if len(parts)<3 or parts[0] not in ("ULS","SLS") or parts[1][:1] not in ("X","Y"):
        raise ValueError("ESM saved response has invalid state/direction identifier")
    state,axis=parts[0],parts[1][0]
    if any((metadata.get("model_sha256")!=digest,
            metadata.get("limit_state")!=state,
            metadata.get("axis")!=axis,
            metadata.get("response_case")!=case)):
        raise ValueError("ESM response metadata differs from selected model/case/state")
    if calculation.get("direction_case")!=case or calculation.get("limit_state")!=state:
        raise ValueError("ESM calculated floor-force case mismatch")
    stories=calculation.get("stories")
    if (not isinstance(responses,list) or not responses
            or not isinstance(stories,list) or len(responses)!=len(stories)):
        raise ValueError("ESM saved story-response rows do not match calculated story weights")
    if index.get("analysis")!="equivalent_static" or not index.get("files"):
        raise ValueError("ESM response recorder index missing expected analysis/files")
    from components.inputs.export_mirror import require_unlinked_export_path
    recorded_files = []
    current_recorder = "units" in index
    for item in index["files"]:
        name = item["name"]
        if not name or Path(name).name != name:
            raise ValueError("Invalid ESM recorder filename")
        path = require_unlinked_export_path(output / name)
        if current_recorder or path.is_file():
            recorded_files.append(str(required(name)))
    with support.open(encoding="utf-8-sig",newline="") as stream:
        supports=list(csv.DictReader(stream))
    if not supports:
        raise ValueError("ESM support reactions missing/empty")
    # Source export has 76 restraint entries; this case's selected runtime
    # profile controls saved physical reaction evidence instead.
    selected_profile=calculation.get("support_case")
    if selected_profile is not None:
        from components.model.support_case_contract import normalize_support_case
        profile=normalize_support_case(selected_profile)
        expected_count={"PHYSICAL_32":32,"SOURCE_76":76,"WALL_BASE_97":97}[profile]
        try:
            recorded_tags=[int(row["node_tag"]) for row in supports]
        except (ValueError,TypeError,KeyError) as exc:
            raise ValueError("ESM support reaction node tags missing or invalid") from exc
        if (len(recorded_tags)!=expected_count or len(set(recorded_tags))!=expected_count):
            raise ValueError(
                "ESM saved support reaction count/identity differs from selected "
                +profile+": expected "+str(expected_count)+", recorded "+str(len(recorded_tags)))
        if profile=="PHYSICAL_32":
            from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
            if set(recorded_tags)!={int(tag) for tag in PROJECT_PRIMARY_32}:
                raise ValueError("ESM saved support reaction tags differ from physical32 foundation identity")
    for row in responses:
        if row.get("response_case")!=case:
            raise ValueError("ESM response case mismatch within story rows")
        if not all(math.isfinite(float(row[k])) for k in (
                 "height_m","U_elastic_m","U_design_m","design_drift_ratio")):
            raise ValueError("ESM result has nonfinite height/displacement/drift")
    # A newly instrumented runner must produce source-bound timing evidence.
    # Legacy saved runners remain readable but cannot claim measured speedups.
    requires_timing = "NBC105_ESM_Case_Timings_" in runner.read_text(encoding="utf-8-sig")
    timing_status = "LEGACY_NO_PERFORMANCE_TIMING"
    phase_times = {}
    if requires_timing:
        timing_path = output / ("NBC105_ESM_Case_Timings_"+case+".json")
        if not timing_path.is_file() or timing_path.stat().st_size==0:
            raise ValueError("ESM timing evidence missing or empty: "+timing_path.name)
        timing = json.loads(timing_path.read_text(encoding="utf-8-sig"))
        if (not isinstance(timing,dict)
                or timing.get("schema")!="esm-case-timing-v1"
                or timing.get("response_case")!=case
                or timing.get("limit_state")!=state
                or timing.get("axis")!=axis
                or timing.get("model_sha256")!=digest
                or timing.get("support_case")!=selected_profile
                or (calculation.get("seismic_mass_policy") is not None and
                    timing.get("seismic_mass_policy")!=calculation["seismic_mass_policy"])):
            raise ValueError("ESM timing evidence differs from current source, support, mass or case")
        keys=("initial_signed_checks_s","model_build_gravity_s",
              "lateral_solver_s","response_export_s","total_elapsed_s")
        for key in keys:
            try:
                v=float(timing[key])
            except (KeyError,TypeError,ValueError) as exc:
                raise ValueError("ESM timing evidence missing or invalid: "+key) from exc
            if not math.isfinite(v) or v<0:
                raise ValueError("ESM timing evidence nonfinite/negative: "+key)
            phase_times[key]=v
        if sum(phase_times[x] for x in keys[:-1])>phase_times["total_elapsed_s"]+0.1:
            raise ValueError("ESM timing phases exceed total elapsed time")
        timing_status="SOURCE_MATCHED_PERFORMANCE_EVIDENCE"
    return {"status":"COMPLETE_SAVED_RESPONSE_ONLY",
            "case":case,"state":state,"axis":axis,"model_sha256":digest,
            "stories":len(responses),"support_count":len(supports),
            "recorder_files":recorded_files,
            "timing_status":timing_status,"timings":phase_times,
            "engineering_acceptance":"NOT_VERIFIED"}



class RayleighReferenceMismatch(ValueError):
    """A calculated period belongs to different ESM inputs.

    [REF docs/source/components/equivalent_static/calculation_and_gui.py.md]
    """


class ESMGui:
    """Build the Tk window for NBC 105 equivalent-static analysis and wire its inputs to the calculators. [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    def __init__(self, root, *, export_dir=None):
        global tk, ttk, filedialog, messagebox
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        if export_dir is None:
            export_dir=Path(sys.argv[1]) if len(sys.argv)>1 and Path(sys.argv[1]).is_dir() else Path(r"D:\Thesis Opensees\Etabs Nodes Export")
        else:
            export_dir = Path(export_dir).expanduser()
            if not export_dir.is_dir():
                raise NotADirectoryError(f"Selected ESM export folder is unavailable at {export_dir}.")
        self.root=root; root.title("NBC 105:2025 — Earthquake Analysis — Equivalent Static Method")
        self.esm_module=tk.StringVar(value="OpenSees Direct Equivalent Static")
        self.export_dir=export_dir
        from components.inputs.project_workbooks import source_limit_state
        detected_state,detected_note=source_limit_state(export_dir)
        # Default to the source model, not a mixed ULS/SLS export. If the
        # source is unidentified ULS is only a visible UI default and the
        # project import gate still requires an explicitly reviewed model.
        initial_state=detected_state or 'ULS'
        story_csv,story_source_note=recommended_story_weight_input(export_dir)
        self.path=tk.StringVar(value=str(story_csv) if story_csv and story_csv.is_file() else "")
        self.story_source_note=story_source_note
        self.outdir=tk.StringVar(value=str(analysis_output_folder(export_dir,initial_state,stage='ESM')))
        self._output_is_automatic=True
        self.state=tk.StringVar(value=initial_state); self.soil=tk.StringVar(value="C")
        self.T=tk.StringVar(value=""); self.Z=tk.StringVar(value="")
        self.location=tk.StringVar(value=""); self.z_source=tk.StringVar(value="Annex C municipality table")
        from components.nbc105.clause_05_dynamic_characteristics import RC_DUAL_SHEAR_WALL_LABEL
        self.I=tk.StringVar(value=""); self.vs30=tk.StringVar(value=""); self.n_spt=tk.StringVar(value=""); self.system=tk.StringVar(value=RC_DUAL_SHEAR_WALL_LABEL)
        # Reuse the project site the user already saved for this output folder.
        try:
            from components.nbc105.project_site import read_project_site
            saved_site=read_project_site(export_dir)
        except (ImportError,OSError,ValueError):
            saved_site=None
        if saved_site:
            self.Z.set(f"{saved_site['z']:g}"); self.location.set(saved_site['municipality'])
            self.soil.set(saved_site['soil']); self.I.set(f"{saved_site['importance_factor_i']:g}")
            if saved_site['z_source']: self.z_source.set(saved_site['z_source'])
        self.rmu=tk.StringVar(value=""); self.omegau=tk.StringVar(value=""); self.omegas=tk.StringVar(value="")
        self._apply_system_factors()
        self.irregular=tk.StringVar(value="Unknown — confirm")
        self.use_workbook_periods=tk.BooleanVar(value=False); self.period_sources={}; self.awx=tk.StringVar(); self.awy=tk.StringVar(); self.period_factor=tk.StringVar(value="1.25")
        self.rayleigh_tx=tk.StringVar(); self.rayleigh_ty=tk.StringVar()
        self.etabs_tx=tk.StringVar(); self.etabs_ty=tk.StringVar()
        self.adopted_tx=tk.StringVar(); self.adopted_ty=tk.StringVar()
        self.computed_x=tk.StringVar();self.computed_y=tk.StringVar()
        self.excel_tx=tk.StringVar();self.excel_ty=tk.StringVar()
        self.period_note=tk.StringVar(value="Load ETABS story export; enter directional Aw and optional ETABS modal periods.")
        self.etabs_modal_metadata=None
        self.excel_direct_reference=None
        self.direction=tk.StringVar(value="Both X/Y"); self.polarity=tk.StringVar(value="Both ±")
        self.centered_case=tk.BooleanVar(value=True); self.include_torsion=tk.BooleanVar(value=True); self.bdim=tk.StringVar(value="")
        self.eccsign=tk.StringVar(value="Both ±")
        self.support_case_var=tk.StringVar(value="PHYSICAL_32")
        self.seismic_mass_policy=tk.StringVar(value="SOURCE_DISTRIBUTED")
        self.esm_optional_case_reports=tk.BooleanVar(value=False)  # Fast I/O: core solver evidence remains mandatory
        self.model_script=tk.StringVar(value="")
        self.python_exe=tk.StringVar(value=sys.executable)
        self.last_runners=[]
        self.status=tk.StringVar(value="Select a verified story-weight CSV, enter project/code inputs, then run the in-house Python NBC calculation.")
        self.esm_operation_state=tk.StringVar(value="IDLE | No ESM process running")
        self._esm_busy=False
        self._build()
        from OpenSees_Complete_Export_V118 import autoselect_inputs
        autoselect_inputs(self, export_dir, 'modal_model_script')
        self._load_project_inputs()
        if not detected_state:
            self.status.set('SOURCE STATE REQUIRES REVIEW: '+detected_note+' | ULS shown as a UI default only; verify the actual .EDB before calculation.')
        self.state.trace_add('write',lambda *_:self._state_changed())
        self.direction.trace_add('write',lambda *_: self._direction_changed())
        self.esm_module.trace_add('write',lambda *_:self._esm_module_changed())
        # ETABS is an optional comparison source; on-start ROT attachment can
        # fail with WinError -2147221021 even when workbook/geometry inputs are
        # valid. Do not automatically obscure input diagnostics with a COM error.
        self.awx.trace_add('write',lambda *_:self._show_empirical())
        self.awy.trace_add('write',lambda *_:self._show_empirical())
        self.rayleigh_tx.trace_add('write',lambda *_:self._show_empirical())
        self.rayleigh_ty.trace_add('write',lambda *_:self._show_empirical())

    def _esm_module_changed(self):
        """Avoid a stale OpenSees Run button when ETABS-linked mode is selected."""
        if getattr(self,"_esm_running",False):
            return
        linked=self.esm_module.get()=="ETABS Linked Equivalent Static"
        self.run_button.configure(
            state="disabled" if linked or not self.last_runners or
                  not Path(self.model_script.get()).is_file() else "normal")
        if linked:
            self.status.set("ETABS-linked workbook reference selected. "
                "An original workbook run does not itself solve ETABS seismic response. "
                "Use the mapping-gated ETABS comparison for native solved cases.")

    def _set_esm_operation(self,state,detail=""):
        """Process-only indication, independent from NBC design acceptance."""
        self.esm_operation_state.set(
            str(state)+" | "+str(detail)+
            " | PROCESS ONLY — NBC / ETABS validation separate")
        palette={
            "RUNNING":("#155e75","#e0f2fe"),
            "EXPORTING":("#155e75","#e0f2fe"),
            "FINISHED":("#166534","#dcfce7"),
            "EXPORTED":("#166534","#dcfce7"),
            "CANCELLED":("#92400e","#fef3c7"),
            "BLOCKED":("#991b1b","#fee2e2"),
            "FAILED":("#991b1b","#fee2e2"),
            "IDLE":("#374151","#f3f4f6"),
        }
        if hasattr(self,"esm_operation_badge"):
            fg,bg=palette.get(state,palette["IDLE"])
            self.esm_operation_badge.configure(fg=fg,bg=bg)
        if state in ("RUNNING","EXPORTING"):
            self.esm_busy_bar.start(12)
        else:
            self.esm_busy_bar.stop()

    def _export_combined_results(self):
        """Snapshot, classify and consolidate both ESM module results without moving sources."""
        if getattr(self,"_esm_combined_export_busy",False):
            self.status.set("ESM combined export already running. Inspect 03_ESM/REVIEW_SNAPSHOTS.")
            return
        self._esm_combined_export_busy=True
        self._set_esm_operation("EXPORTING","Preparing categorized ESM Excel and ZIP")
        root=Path(self.outdir.get())
        def worker():
            try:
                from components.equivalent_static.organized_exports import build_combined_esm_export
                report=build_combined_esm_export(root,allow_incomplete=True)
                def done():
                    self._esm_combined_export_busy=False
                    self._set_esm_operation("EXPORTED","Combined Excel, JSON and ZIP saved | "+report["calculation_status"])
                    self.status.set("ESM SNAPSHOT "+report["solver_batch_status"]+" | "+report["calculation_status"]+" | Excel: "+report["workbook"]+
                                    " | ZIP: "+report["zip"]+" | manifest: "+report["manifest"])
                    messagebox.showinfo("ESM combined results",
                        "Combined Excel:\n"+report["workbook"]+
                        "\n\nCombined JSON:\n"+report["json"]+
                        "\n\nCategorized review ZIP:\n"+report["zip"]+
                        "\n\nSolver batch: "+report["solver_batch_status"]+"\nCalculation status: "+report["calculation_status"]+"\nIf absent, workbook is MANIFEST ONLY with no invented V/T/Fi. Partial exports may omit running cases."+
                        "\nThis report does not imply source-matched ETABS or NBC acceptance.",
                        parent=self.root)
                self.root.after(0,done)
            except Exception as exc:
                reason=str(exc)
                def fail():
                    self._esm_combined_export_busy=False
                    self._set_esm_operation("FAILED","Combined ESM export: "+reason)
                    self.status.set("ESM combined export failed: "+reason)
                    messagebox.showerror("ESM combined export",reason,parent=self.root)
                self.root.after(0,fail)
        threading.Thread(target=worker,daemon=True).start()


    def _auto_bundle_seismic_review(self):
        """Package current ETABS-linked and OpenSees ESM evidence automatically.

        The worker runs off the Tk thread. Missing independent ETABS response
        evidence is explicit; no ETABS model is modified or results invented.
        """
        import threading
        if getattr(self,"_review_bundle_running",False):
            self.status.set(self.status.get()+
                "\\nESM review archive already being built; existing run remains available.")
            return
        self._review_bundle_running=True
        self._set_esm_operation("EXPORTING","Complete ESM evidence ZIP in progress")
        source=Path(self.export_dir)
        output=Path(self.outdir.get())
        def worker():
            try:
                from components.validation.seismic_review_bundle import bundle_seismic_review
                result=bundle_seismic_review(source,output,method="ESM")
                def finished():
                    self._review_bundle_running=False
                    prior=getattr(self,"_esm_last_batch_state",None)
                    self._set_esm_operation(
                        prior if prior in ("CANCELLED","BLOCKED") else "EXPORTED",
                        "Evidence ZIP created (batch acceptance unchanged): "+result["zip"])
                    self.status.set(self.status.get()+
                        "\\n[ESM_AUTO_REVIEW_ZIP] "+result["zip"])
                self.root.after(0,finished)
            except Exception as exc:
                reason=str(exc)
                def failed():
                    self._review_bundle_running=False
                    self._set_esm_operation("FAILED","ESM review ZIP: "+reason)
                    self.status.set(self.status.get()+
                        "\\n[ESM_AUTO_REVIEW_FAILED] "+reason)
                self.root.after(0,failed)
        threading.Thread(target=worker,daemon=True).start()

    def _bundle_esm_evidence(self):
        """One-click rerun of the automatic, SHA-deduplicated review ZIP.

        No extra folder selection and no ambiguous native case inference.
        Current model and analysis output paths are taken from selected GUI.
        """
        if getattr(self,"_review_bundle_running",False):
            self.status.set("Review ZIP creation is already running; see output folder.")
            return
        self._auto_bundle_seismic_review()
        self.status.set(self.status.get()+
            "\\nReview ZIP creation started automatically; find the latest "
            "path in Seismic_Review_Packages/LATEST_ESM_REVIEW.txt.")

    def _export_organized_evidence(self):
        """[REF docs/source/components/ui/organized_results.py.md] Publish copies only."""
        if getattr(self,'_organized_export_busy',False):
            self.status.set('Categorized ZIP export is already running.')
            return
        self._organized_export_busy=True
        self._set_esm_operation("EXPORTING","Categorized module ZIPs in progress")
        self.status.set('Creating categorized Gravity / ESM / Modal / MRSM evidence copies…')
        def task():
            try:
                from components.ui.organized_results import publish_organized_results
                output=Path(self.outdir.get())
                result=publish_organized_results(output)
                def done():
                    self._organized_export_busy=False
                    self._set_esm_operation("EXPORTED","Organized ZIP: "+result['zip_files']['ALL_MODULES'])
                    self.status.set('ORGANIZED ZIP: '+result['zip_files']['ALL_MODULES']+
                                    ' | manifest '+result['manifest'])
                    messagebox.showinfo(
                        'Organized result ZIPs',
                        'Upload all modules:\n'+result['zip_files']['ALL_MODULES']+
                        '\n\nSeparate modules and manifest:\n'+result['folder']+
                        '\n\nOriginal analysis outputs remain unchanged.',
                        parent=self.root)
                self.root.after(0,done)
            except Exception as exc:
                error=str(exc)
                def failed():
                    self._organized_export_busy=False
                    self._set_esm_operation("FAILED","Organized ZIP export: "+error)
                    self.status.set('ORGANIZED EXPORT FAILED: '+error)
                    messagebox.showerror('Organized results export',error,parent=self.root)
                self.root.after(0,failed)
        threading.Thread(target=task,daemon=True).start()

    def _run_etabs_linked(self):
        """Use the uploaded original Excel/ETABS engine, without touching RS scaling."""
        from components.inputs.project_workbooks import (
            _source_edb_path, registered_project_source, require_source_state)
        state=self.state.get()
        if self._esm_busy:
            messagebox.showwarning("ETABS-linked ESM","Another ESM task is running.",parent=self.root)
            return
        try:
            require_source_state(self.export_dir,state)
        except (OSError,ValueError) as exc:
            messagebox.showerror("Select linked limit state",str(exc),parent=self.root)
            return
        from components.equivalent_static.etabs_linked_excel import run_etabs_excel
        source=_source_edb_path(self.export_dir)
        if not source or not Path(source).is_file():
            source=filedialog.askopenfilename(parent=self.root,title="Select ETABS EDB (read-only)",
                                            filetypes=[("ETABS model","*.edb")])
        if not source: return
        try:
            workbook=registered_project_source(self.export_dir,'nbc_calculator')
            engine=registered_project_source(self.export_dir,'nbc_engine')
        except (OSError,ValueError) as exc:
            messagebox.showerror('Registered source requires review',str(exc),parent=self.root)
            return
        if not workbook:
            workbook=filedialog.askopenfilename(parent=self.root,title="Select original NBC105 Excel calculator",
                                              filetypes=[("Excel calculator","*.xlsx")])
        if not workbook: return
        if not engine:
            engine=filedialog.askopenfilename(parent=self.root,title="Select original ETABS NBC105 integrated Python engine",
                                           filetypes=[("Python engine","*.py")])
        if not engine: return
        out=Path(self.outdir.get())/'ETABS_Linked_ESM'
        from components.inputs.aw_sources import resolve_aw
        try:
            if self.state.get()!=state:
                raise ValueError("Linked ESM state changed during source selection; restart the action.")
            require_source_state(self.export_dir,state)
            policy=resolve_aw(self.export_dir,state)
            if policy and policy.get('method')!='EXPORT_NODE_GEOMETRY_MATCHED_12M_X_WALL_POLICY':
                policy=None
        except (ValueError,OSError) as exc:
            messagebox.showerror("Wall basis unavailable",str(exc),parent=self.root)
            return
        out.mkdir(parents=True,exist_ok=True)
        if self._esm_busy:
            messagebox.showwarning("ETABS-linked ESM","Another ESM task is running.",
                parent=self.root)
            return
        self._esm_busy=True
        self._set_esm_operation("RUNNING","ETABS-linked workbook / source identity")
        self.status.set("ETABS linked ESM: reading model and populating a new Excel copy (no RS scaling).")
        def task():
            try:
                target,audit,_=run_etabs_excel(source,workbook,engine,out,wall_policy=policy,
                                               use_project_dual_system=True,
                    log=lambda msg:self.root.after(0,lambda m=str(msg):self.status.set(m)))
                def success():
                    self._esm_busy=False
                    self._set_esm_operation("FINISHED","ETABS-linked Excel: "+str(target))
                    self.status.set("ETABS-linked Excel ready: "+str(target)+" | provenance "+str(audit))
                    if self.state.get()==state:
                        if policy:
                            self._apply_reviewed_wall_policy(policy)
                            self.status.set(self.status.get()+"\nETABS-linked Excel: "+str(target))
                        elif state in ('ULS','SLS'):
                            from components.inputs.aw_sources import linked_reference_from_audit
                            try:
                                reference=linked_reference_from_audit(
                                    json.loads(Path(audit).read_text(encoding='utf-8')),audit,
                                    state=state,current_edb=_source_edb_path(self.export_dir))
                                self._confirm_and_apply_excel_reference(reference,confirm=False)
                            except ValueError as exc:
                                self.status.set(self.status.get()+"\n"+str(exc))
                    self._refresh_route_comparison(out.parent)
                    self._auto_bundle_seismic_review()
                self.root.after(0,success)
            except Exception as exc:
                error=str(exc)
                self.root.after(0,lambda:self._finish_linked_failure(error))
                self.root.after(0,lambda:messagebox.showerror("ETABS Linked ESM failed",error,parent=self.root))
                self.root.after(0,lambda:self.status.set("ETABS linked ESM FAILED: "+error))
        threading.Thread(target=task,daemon=True).start()

    def _refresh_route_comparison(self, output, scripts=None):
        """Publish the calculation comparison after either route finishes."""
        from components.equivalent_static.etabs_linked_excel import publish_route_comparison
        try:
            report=publish_route_comparison(output,self.export_dir,verify_generated_esm_result,scripts=scripts)
            self.status.set(self.status.get()+"\n"+report)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            self.status.set(self.status.get()+"\nESM route comparison pending: "+str(exc))

    def _finish_linked_failure(self,error):
        self._esm_busy=False
        self._set_esm_operation("BLOCKED",error)

    def _field(self,parent,label,var,row,col=0,width=18,*,readonly=False):
        ttk.Label(parent,text=label).grid(row=row,column=col,sticky="w",padx=5,pady=4)
        ttk.Entry(parent,textvariable=var,width=width,state="readonly" if readonly else "normal").grid(row=row,column=col+1,sticky="ew",padx=5,pady=4)

    def _build(self):
        # Purpose-grouped actions, consistent with the Gravity module.
        # Keep only the three primary execution actions visible at all times.
        footer=ttk.Frame(self.root,padding=8)
        footer.pack(side="bottom",fill="x")
        quick=ttk.Frame(footer);quick.pack(fill="x",pady=(0,4))
        for n in range(4):quick.columnconfigure(n,weight=1,uniform="esmprimary")
        self.esm_calculate_button=ttk.Button(
            quick,text="Calculate + export NBC forces",command=self._calculate)
        self.esm_calculate_button.grid(row=0,column=0,sticky="ew",padx=3)
        self.run_button=ttk.Button(
            quick,text="Run exported OpenSees cases",command=self._run_generated,
            state="disabled")
        self.run_button.grid(row=0,column=1,sticky="ew",padx=3)
        self.esm_cancel_button=ttk.Button(
            quick,text="Stop running batch",command=self._cancel_generated,
            state="disabled")
        self.esm_cancel_button.grid(row=0,column=2,sticky="ew",padx=3)
        self.esm_combined_export_button=ttk.Button(
            quick,text="Export combined Excel + ZIP",
            command=self._export_combined_results)
        self.esm_combined_export_button.grid(row=0,column=3,sticky="ew",padx=3)
        actions=ttk.Notebook(footer)
        actions.pack(fill="x",padx=3,pady=(0,4))
        linked=ttk.Frame(actions,padding=5)
        sources=ttk.Frame(actions,padding=5)
        evidence=ttk.Frame(actions,padding=5)
        actions.add(linked,text="ETABS comparison")
        actions.add(sources,text="Wall / period sources")
        actions.add(evidence,text="Plots, reports and files")
        def action(parent,text,callback,row,column):
            return ttk.Button(parent,text=text,command=callback).grid(
                row=row,column=column,sticky="ew",padx=4,pady=3)
        for pane in (linked,sources,evidence):
            pane.columnconfigure(0,weight=1,uniform="esmactions")
            pane.columnconfigure(1,weight=1,uniform="esmactions")
        action(linked,"Run linked ETABS Excel (reference)",self._run_etabs_linked,0,0)
        action(linked,"Compare ETABS / OpenSees (source-verified)",
               lambda:__import__(
                   "components.validation.etabs_comparison",
                   fromlist=["launch"]).launch(
                       self.root,self.export_dir,results_root=self.outdir.get()),0,1)
        action(linked,"Read-only ETABS wall geometry",
               lambda:self._sync_opensees_inputs(etabs=True),1,0)
        action(linked,"Historical Excel Aw / T comparison",
               self._use_explicit_excel_calculation,1,1)
        action(sources,"Run directional Rayleigh X / Y",
               self._run_rayleigh,0,0)
        action(sources,"Review grouped wall Aw from exported mesh",
               lambda:self._sync_opensees_inputs(etabs=False),0,1)
        action(sources,"Audit Excel vs continuous-pier Aw",
               self._audit_wall_aw,1,0)
        action(sources,"Manual wall grouping template",
               self._export_grouped_wall_aw_template,1,1)
        action(sources,"Select Excel/source workbooks",
               self._choose_workbooks,2,0)
        action(sources,"Source / missing-input diagnostics",
               self._show_source_diagnostics,2,1)
        action(sources,"Sync model inputs (read-only)",
               self._sync_opensees_inputs,3,0)
        action(evidence,"View ESM plots",
               self._view_plots,0,0)
        action(evidence,"Open results folder",
               self._open_export_folder,0,1)
        action(evidence,"Bundle all ESM evidence ZIP",
               self._bundle_esm_evidence,1,0)
        action(evidence,"Export all-module review ZIPs",
               self._export_organized_evidence,1,1)
        self.esm_busy_bar=ttk.Progressbar(footer,mode="indeterminate")
        self.esm_busy_bar.pack(fill="x",padx=5,pady=(0,3))
        self.esm_operation_badge=tk.Label(
            footer,textvariable=self.esm_operation_state,
            fg="#374151",bg="#f3f4f6",anchor="w",
            font=("Segoe UI",10,"bold"),padx=8,pady=4,wraplength=1100)
        self.esm_operation_badge.pack(fill="x",padx=5,pady=(0,2))
        from OpenSees_Research_UI_V123 import scrollable_form
        top=scrollable_form(self.root)
        ttk.Label(top,text="NBC 105:2025 EQUIVALENT STATIC ANALYSIS",font=("Segoe UI",16,"bold")).pack(anchor="w")
        module_row=ttk.Frame(top);module_row.pack(fill="x",pady=5)
        ttk.Label(module_row,text="ESM analysis module:").pack(side="left",padx=(0,8))
        ttk.Combobox(module_row,textvariable=self.esm_module,
                     values=["OpenSees Direct Equivalent Static","ETABS Linked Equivalent Static"],
                     state="readonly",width=39).pack(side="left")
        ttk.Label(module_row,text="ETABS linked uses original workbook + ETABS OAPI; OpenSees direct uses existing ESM force export.",
                  wraplength=520).pack(side="left",padx=8)
        ttk.Label(top,text="This earthquake-analysis module calculates NBC forces and can run a complete OpenSeesPy model builder followed by the lateral analysis. ETABS EDB extraction remains in the main converter.",wraplength=1000).pack(anchor="w",pady=(2,10))
        ttk.Label(top,text="ETABS linkage: story elevations and diaphragm tags are read from the selected export. The selected assembled ledger contains imported gravity components. Compare its story totals with ETABS before design use.",foreground="#174a7e",wraplength=1000).pack(anchor="w",pady=(0,6))
        filebox=ttk.LabelFrame(top,text="1. Verified story seismic-weight CSV (ETABS export or prepared input)",padding=8); filebox.pack(fill="x",pady=5)
        ttk.Entry(filebox,textvariable=self.path).pack(side="left",fill="x",expand=True,padx=4)
        ttk.Button(filebox,text="Browse…",command=self._browse).pack(side="left",padx=4)
        ttk.Label(filebox,text="The EDB is not read here. Load the story-weight CSV generated by the main ETABS converter, or a correctly formatted CSV prepared from verified data. Enter DL, storage LL and other LL in kN per storey; roof LL is excluded from Wi by Table 5-1. Count self-weight once.",wraplength=850).pack(anchor="w",pady=5)
        periodbox=ttk.LabelFrame(top,text="2. NBC §5.1 directional period: empirical estimate + Rayleigh period",padding=8); periodbox.pack(fill="x",pady=5)
        self._field(periodbox,"Wall index Aw-X (m²)",self.awx,0,0,12); self._field(periodbox,"Wall index Aw-Y (m²)",self.awy,0,2,12)
        ttk.Label(periodbox,text="Historical Excel adopted T1-X (s) — reference only").grid(row=1,column=0,sticky="w",padx=5)
        ttk.Entry(periodbox,textvariable=self.excel_tx,state="readonly",width=18).grid(row=1,column=1,sticky="w",padx=5)
        ttk.Label(periodbox,text="Historical Excel adopted T1-Y (s) — reference only").grid(row=1,column=2,sticky="w",padx=5)
        ttk.Entry(periodbox,textvariable=self.excel_ty,state="readonly",width=18).grid(row=1,column=3,sticky="w",padx=5)
        self._field(periodbox,"Rayleigh T1-X (s)",self.rayleigh_tx,2,0,12); self._field(periodbox,"Rayleigh T1-Y (s)",self.rayleigh_ty,2,2,12)
        # This action also exists in the bottom footer, which can be off-screen
        # on laptops. Place it adjacent to the required directional inputs.
        ttk.Button(periodbox,text="Run Preliminary Rayleigh (X/Y)",
                   command=self._run_rayleigh).grid(
                       row=2,column=4,columnspan=3,sticky="w",padx=5,pady=3)
        ttk.Label(periodbox,text=(
            "Required for NBC §5.1 directional design periods. "
            "This is a period estimate, NOT Rayleigh damping calibration; "
            "source-state ULS/SLS results cannot be interchanged."),
            wraplength=390,foreground="#174a7e").grid(
                row=13,column=0,columnspan=7,sticky="w",padx=5,pady=2)
        self._field(periodbox,"Adopted design T1-X (s)",self.adopted_tx,12,0,12)
        self._field(periodbox,"Adopted design T1-Y (s)",self.adopted_ty,12,2,12)
        self._field(periodbox,"Empirical multiplier (NBC 1.25)",self.period_factor,3,0,12)
        ttk.Button(periodbox,text="Adopt lesser period for selected direction",command=self._update_periods).grid(row=3,column=2,columnspan=2,sticky="w",padx=5)
        ttk.Button(periodbox,text="Open ETABS / refresh X-Y periods",command=self._read_etabs_periods).grid(row=3,column=4,columnspan=3,sticky="w",padx=5)
        ttk.Label(periodbox,textvariable=self.period_note,foreground="#174a7e",wraplength=1000).grid(row=4,column=0,columnspan=7,sticky="w",padx=5,pady=4)
        for row,axis,var in [(6,'X',self.computed_x),(7,'Y',self.computed_y)]:
            ttk.Label(periodbox,text=f'{axis}: empirical / amplified / adopted (s)').grid(row=row,column=0,columnspan=2,sticky='w')
            ttk.Entry(periodbox,textvariable=var,state='readonly',width=55).grid(row=row,column=2,columnspan=5,sticky='ew')
        ttk.Label(periodbox,text="Empirical Aw/T1 follows the supplied workbook and NBC §5.1.2 wall-system expression; include first-storey wall lengths and openings. NBC §5.1.3 amplifies empirical T1 by 1.25. Enter the separately calculated directional Rayleigh period (NBC §5.1.1); adopted design-action T1 is the lesser of Rayleigh and amplified empirical. ETABS eigenperiod is a comparison only and does not replace Rayleigh. Use the modal-analysis dialog to document modal results and Rayleigh inputs.",wraplength=1000).grid(row=5,column=0,columnspan=7,sticky="w",padx=5)
        for row,axis,var in [(8,'X',self.etabs_tx),(9,'Y',self.etabs_ty)]:
            ttk.Label(periodbox,text=f'{axis}: measured ETABS modal reference (separate)').grid(row=row,column=0,columnspan=2,sticky='w')
            ttk.Entry(periodbox,textvariable=var,state='readonly',width=55).grid(row=row,column=2,columnspan=5,sticky='ew')
        ttk.Label(periodbox,text='Workbook adopted references are not measured eigenperiods. Open ETABS to replace comparison fields with live modal results.',foreground='#8a3412').grid(row=10,column=0,columnspan=7,sticky='w')
        ttk.Checkbutton(periodbox,text="ADVANCED RESEARCH ONLY: use historical workbook T1 instead of current Rayleigh",variable=self.use_workbook_periods).grid(row=11,column=0,columnspan=7,sticky="w")
        refs=ttk.LabelFrame(top,text="NBC 105:2025 references",padding=8); refs.pack(fill="x",pady=5)
        from components.ui import nbc105_section6
        ttk.Button(refs, text="Open §6 calculation review", command=lambda: nbc105_section6.launch(refs)
                   ).pack(anchor="w", pady=(0, 4))
        ttk.Label(refs,text="NBC 105:2025: §3.2.1 ESM eligibility | §4.1.2/Table 4-1 soil spectrum | §4.1.4 and Annex C/Table C-1 zoning Z | Table 4-4 importance I | §4.2 SLS spectrum | §5.1 period | Table 5-1 seismic weight | Table 5-2 system factors | §§6.1–6.4 coefficient, base shear, vertical distribution and eccentric application | §5.5.1 ULS/SLS deflections | §5.5.3 drift limits | §5.6 accidental eccentricity | §6.5 ESM deflection scale kd. Official PDF: https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf | DUDBC code index: https://www.dudbc.gov.np/pages/24231978/. Enter the exact municipality and verified Annex C/Table C-1 Z, or document map interpolation; the GUI does not guess Z. ETABS mapping: ETABS_to_OpenSees_Node_Mapping.csv and OpenSees_Element_Connectivity.json.",wraplength=1000).pack(anchor="w")
        calc=ttk.LabelFrame(top,text="3. Code/project parameters — verify against the approved design basis",padding=8); calc.pack(fill="x",pady=5)
        calc.columnconfigure(1,weight=1); calc.columnconfigure(3,weight=1)
        ttk.Label(calc,text="Limit state cases").grid(row=0,column=0,sticky="w",padx=5,pady=4); ttk.Combobox(calc,textvariable=self.state,values=["ULS","SLS"],state="readonly",width=16).grid(row=0,column=1,sticky="w",padx=5)
        ttk.Label(calc,text="Soil type (Table 4-1)").grid(row=0,column=2,sticky="w",padx=5,pady=4); ttk.Combobox(calc,textvariable=self.soil,values=["A","B","C","D"],state="readonly",width=16).grid(row=0,column=3,sticky="w",padx=5)
        self._field(calc,"Adopted T1 (s), lesser value per §5.1",self.T,1,0); self._field(calc,"Zoning factor Z, §4.1.4",self.Z,1,2)
        self._field(calc,"Location / municipality",self.location,2,0)
        ttk.Label(calc,text="Z source").grid(row=2,column=2,sticky="w",padx=5,pady=4)
        ttk.Combobox(calc,textvariable=self.z_source,values=["Annex C municipality table","Figure 4-3 map interpolation","Geotechnical/project value"],state="readonly",width=34).grid(row=2,column=3,sticky="ew",padx=5)
        self._field(calc,"Importance factor I, Table 4-4",self.I,3,0)
        ttk.Label(calc,text="Structural system (Table 5-2)").grid(row=3,column=2,sticky="w",padx=5,pady=4)
        self.system_combo=ttk.Combobox(calc,textvariable=self.system,values=[self.system.get()],state="readonly",width=34)
        self.system_combo.grid(row=3,column=3,sticky="ew",padx=5)
        self.system_combo.bind("<<ComboboxSelected>>",self._apply_system_factors)
        self._field(calc,"Rμ (ULS, Table 5-2 row 19)",self.rmu,4,0,readonly=True); self._field(calc,"Ωu (ULS)",self.omegau,4,2,readonly=True)
        self._field(calc,"Ωs (SLS)",self.omegas,5,0,readonly=True)
        ttk.Label(calc,text="ULS regularity (§5.4)").grid(row=5,column=2,sticky="w",padx=5,pady=4)
        ttk.Combobox(calc,textvariable=self.irregular,values=["Unknown — confirm","Regular","Irregular"],state="readonly",width=30).grid(row=5,column=3,sticky="ew",padx=5)
        self._field(calc,"Measured Vs,30 (m/s; required if H>40 m)",self.vs30,6,0)
        self._field(calc,"N-SPT (blows/30 cm; alternative if H<=40 m)",self.n_spt,7,0)
        ttk.Label(calc,text="Choose a Nepal municipality and use its Annex C PGA (Z); otherwise select Figure 4-3 interpolation. Enter the verified Z explicitly. Site soil A–D comes from geotechnical classification (Table 4-2 / §4.1.3), not the municipality. Vs,30 is required for H>40 m; otherwise N-SPT may be used when Vs,30 is unavailable. A missing value or mismatch is flagged in the outputs; results remain exploratory until resolved.",foreground="#8a341c",wraplength=1000).grid(row=8,column=0,columnspan=4,sticky="w",padx=5,pady=5)
        tors=ttk.LabelFrame(top,text="4. Direction and accidental eccentricity",padding=8); tors.pack(fill="x",pady=5)
        ttk.Label(tors,text="Earthquake direction").grid(row=0,column=0,sticky="w",padx=5,pady=4); ttk.Combobox(tors,textvariable=self.direction,values=["Both X/Y","X","Y"],state="readonly",width=8).grid(row=0,column=1,sticky="w",padx=4)
        ttk.Label(tors,text="Polarity").grid(row=0,column=2,sticky="w",padx=5); ttk.Combobox(tors,textvariable=self.polarity,values=["Both ±","+1 (+ direction)","-1 (- direction)"],state="readonly",width=18).grid(row=0,column=3,sticky="w",padx=4)
        ttk.Checkbutton(tors,text="Include accidental eccentricity e = selected sign × 0.05b",variable=self.include_torsion).grid(row=1,column=0,columnspan=2,sticky="w",padx=5,pady=4)
        self._field(tors,"b = plan dimension perpendicular to loading (m)",self.bdim,1,2,14)
        ttk.Label(tors,text="Eccentricity sign").grid(row=2,column=0,sticky="w",padx=5); ttk.Combobox(tors,textvariable=self.eccsign,values=["Both ±","+1","-1"],state="readonly",width=10).grid(row=2,column=1,sticky="w",padx=4)
        ttk.Checkbutton(tors,text="Also export centered E0 cases for clause 5.4 torsion review",variable=self.centered_case).grid(row=4,column=0,columnspan=4,sticky="w")
        ttk.Label(tors,text="The default creates both force polarities and both accidental-eccentricity signs for the selected direction. Both X/Y calculates each axis with its own period and perpendicular plan dimension. Master nodes are assumed at the mass centre; verify inherent eccentricity separately.",wraplength=850).grid(row=3,column=0,columnspan=4,sticky="w",padx=5,pady=5)
        runbox=ttk.LabelFrame(top,text="5. OpenSeesPy model execution",padding=8); runbox.pack(fill="x",pady=5)
        ttk.Label(runbox,text="Complete model script (nodes, sections/elements, diaphragms, mass and gravity)").grid(row=0,column=0,sticky="w",padx=5,pady=3)
        ttk.Entry(runbox,textvariable=self.model_script).grid(row=0,column=1,sticky="ew",padx=5,pady=3)
        ttk.Button(runbox,text="Browse…",command=self._browse_model).grid(row=0,column=2,padx=4)
        ttk.Label(runbox,text="Foundation node case (applies to every generated ESM runner)").grid(row=2,column=0,sticky="w",padx=5,pady=3)
        ttk.Combobox(runbox,textvariable=self.support_case_var,values=[
            "PHYSICAL_32","SOURCE_76","WALL_BASE_97"],state="readonly",width=18
        ).grid(row=2,column=1,sticky="w",padx=5,pady=3)
        ttk.Label(runbox,text="Seismic mass operator").grid(row=4,column=0,sticky="w",padx=5,pady=3)
        ttk.Combobox(runbox,textvariable=self.seismic_mass_policy,
                     values=["SOURCE_DISTRIBUTED","STORY_LUMPED_NBC"],
                     state="readonly",width=23).grid(row=4,column=1,sticky="w",padx=5,pady=3)
        ttk.Label(runbox,text="32 physical foundations (primary); 76 exported mesh restraint IDs / 97 idealized fixed wall-base diagnostic only. Native ETABS edge/MPC transfer unverified.",
                  wraplength=900,foreground="#8a341c").grid(row=3,column=0,columnspan=3,sticky="w",padx=5,pady=3)
        ttk.Label(runbox,text="Python executable with OpenSeesPy").grid(row=1,column=0,sticky="w",padx=5,pady=3)
        ttk.Entry(runbox,textvariable=self.python_exe).grid(row=1,column=1,sticky="ew",padx=5,pady=3)
        ttk.Button(runbox,text="Browse…",command=self._browse_python).grid(row=1,column=2,padx=4)
        runbox.columnconfigure(1,weight=1)
        ttk.Checkbutton(runbox,text="Detailed PNG/XLSX per case (slower; core solver evidence always saved)",
                        variable=self.esm_optional_case_reports).grid(
                            row=5,column=0,columnspan=3,sticky="w",padx=5,pady=3)
        ttk.Label(runbox,text="The runner starts a fresh Python process and builds the model. Before NBC ESM it requires the model builder to attest that both IS 16700:2023 §7.2(d) initial P-Delta cases converged and were reviewed (1.2DL + 0.5IL ± 1.5EL/WL). It then freezes the reviewed gravity state, checks diaphragm masters, applies NBC floor forces/torsion, and reports reactions, drift and storey stiffness. This prerequisite does not replace NBC §3.6 combinations; a partial topology exporter is not a complete analysis model.",foreground="#8a341c",wraplength=1100).grid(row=6,column=0,columnspan=3,sticky="w",padx=5,pady=4)
        out=ttk.LabelFrame(top,text="6. ESM case output (default: 03_ESM/RUNS/<state>/<case>; existing legacy folders remain readable)",padding=8); out.pack(fill="x",pady=5)
        ttk.Entry(out,textvariable=self.outdir).pack(side="left",fill="x",expand=True,padx=4); ttk.Button(out,text="Browse…",command=self._browse_out).pack(side="left",padx=4)
        from OpenSees_Research_UI_V123 import copyable_log
        self.run_log=copyable_log(top,self.status)
        ttk.Label(top,text="Workflow: ETABS exports provide story weights, elevations and diaphragm tags. This dialog calculates NBC actions and can execute a complete user-selected OpenSeesPy model-builder script. It does not directly open an ETABS EDB; ETABS API periods can be read when ETABS is open and its modal case has been run.",foreground="#8a341c",wraplength=1100).pack(anchor="w",pady=5)
        if self.path.get(): self._load_story_metadata(self.path.get())
        if self.story_source_note:self.status.set(self.story_source_note)

    def _export_grouped_wall_aw_template(self):
        """[REF docs/source/components/inputs/grouped_wall_aw.py.md]
        Create a source-geometry review TEMPLATE; never an adopted Aw manifest.
        """
        try:
            from components.inputs.opensees_nbc_sync import export_wall_grouping_review_template
            state=self.state.get().strip().upper()
            if state not in ('ULS','SLS'):
                raise ValueError("Select exact ULS or SLS state first.")
            path=export_wall_grouping_review_template(self.export_dir,state)
            self.status.set("Wall grouping REVIEW template: "+str(path))
            messagebox.showinfo(
                "NBC Aw grouping — engineer review required",
                "Saved source-matched wall slice template:\n"+str(path)+
                "\n\nThe four 6 m X panels are archived. For this tower, verify "
                "two 12 m X lines, three 6 m Y lines and coupling. After checking "
                "all first-storey wall groups, populate the reviewed manifest "
                "described in the source guide; only then rerun OpenSees sync.",
                parent=self.root)
        except Exception as exc:
            messagebox.showerror("Wall grouping review template",str(exc),parent=self.root)

    def _audit_wall_aw(self):
        """Compare original Excel and geometric candidates without altering NBC inputs."""
        try:
            from components.equivalent_static.aw_reconciliation import export_reconciliation
            state=self.state.get().strip().upper()
            if state not in ('ULS','SLS'):
                raise ValueError('Select one ULS or SLS state to audit Aw provenance.')
            output=Path(self.outdir.get())/'Aw_Reconciliation'
            report,folder=export_reconciliation(self.export_dir,state,output)
            x=report['axes']['X'];y=report['axes']['Y']
            self.status.set(
                f"Aw review (not code acceptance): X selected 12m={x['selected_two_12m_aw_m2']}, "
                f"historical Excel 6m={x['original_excel_aw_m2']:.8g}, "
                f"continuous-pier={x['continuous_pier_diagnostic_m2']}; "
                f"Y selected={y['selected_two_12m_aw_m2']}, "
                f"original Excel={y['original_excel_aw_m2']:.8g}; "+str(folder))
            messagebox.showinfo('NBC 105 Aw reconciliation',
                'Read-only original Excel / current-source wall diagnostic saved:\n'+
                str(folder)+'\n\nA wall-by-wall match remains blocked unless '
                'both sources have verified common physical wall IDs.\n'
                'No source EDB or Excel calculation was changed.',
                parent=self.root)
        except Exception as exc:
            messagebox.showerror('Aw reconciliation requires source verification',
                                 str(exc),parent=self.root)

    def _view_plots(self):
        # Do not present Python-generated applied-force charts as solved ETABS
        # base reactions, story shears, displacements or drift.
        if self.esm_module.get() == "ETABS Linked Equivalent Static":
            messagebox.showinfo(
                "ETABS-linked ESM: calculation versus structural response",
                "The linked workbook contains the original NBC/ETABS-linked "
                "calculation and source provenance. It does NOT by itself "
                "contain a completed ETABS lateral analysis.\n\n"
                "For verified base shear, recovered storey shear, displacement "
                "and drift, use 'Compare ETABS vs ESM/MRSM responses' and "
                "supply completed, same-model ETABS results. OpenSees direct "
                "force profiles are plotted separately.",
                parent=self.root)
            return
        from OpenSees_Results_UI_V127 import esm_comparison
        esm_comparison(self.root,self.outdir.get())
        try:
            from matplotlib.figure import Figure
            from OpenSees_Research_UI_V123 import embed_figures
            import matplotlib.image as image
            paths=sorted(set(Path(self.outdir.get()).rglob('NBC105_ESM_Force_Profile*.png')) |
                         set(Path(self.outdir.get()).rglob('NBC105_ESM_Response_Profiles*.png')))
            if not paths:raise ValueError('Calculate cases first to create force-profile figures.')
            figures=[]
            for path in paths:
                fig=Figure(figsize=(10,6),layout='constrained');ax=fig.add_subplot();ax.imshow(image.imread(path));ax.axis('off');figures.append((('APPLIED FORCES | ' if 'Force_Profile' in path.name else 'SOLVER RESPONSE | ')+path.stem.replace('NBC105_ESM_Force_Profile_',''),fig))
            window=tk.Toplevel(self.root);window.title('OpenSees Direct ESM | applied force and separately solved response profiles');window.geometry('1250x850');window._esm_output_folder=self.outdir.get();__import__('OpenSees_Case_Selection_V134').profiles(window,figures)
        except Exception as exc:messagebox.showerror('Result plots',str(exc))

    def _state_changed(self):
        from components.inputs.project_workbooks import source_limit_state
        actual,note=source_limit_state(self.export_dir)
        selected=self.state.get()
        if actual and selected!=actual:
            self.status.set('CROSS-STATE COMPARISON BLOCKED: '+note)
            self.state.set(actual)
            return
        if self._output_is_automatic:
            self.outdir.set(str(analysis_output_folder(self.export_dir,self.state.get(),stage='ESM')))
        self._load_project_inputs()

    def _apply_reviewed_wall_policy(self, result=None):
        """[REF docs/source/components/inputs/grouped_wall_aw.py.md]
        Apply user-selected two-12m wall interpretation only when the current
        exported node and shell source geometry verifies all model dimensions.
        """
        from components.inputs.aw_sources import resolve_aw
        state=str(self.state.get()).strip().upper()
        if state not in ('ULS','SLS'):
            return False
        if result is None:
            result=resolve_aw(self.export_dir,state)
        if result.get('method')!='EXPORT_NODE_GEOMETRY_MATCHED_12M_X_WALL_POLICY':
            return False
        if not all(result.get(axis) is not None for axis in ('X','Y')):
            raise ValueError("Reviewed grouped-wall source has a missing Aw axis")
        self.awx.set(f"{result['X']:.12g}")
        self.awy.set(f"{result['Y']:.12g}")
        self.excel_direct_reference=None
        self._aw_sync_evidence=result.get('evidence')
        self._aw_sync_model_hash=result.get('assembled_model_sha256')
        self._reviewed_aw_policy=result
        self._show_empirical()
        self.status.set(
            f"REVIEWED 2x12m X WALLS: Aw-X={result['X']:.9g}, "
            f"Aw-Y={result['Y']:.9g} m². Node/shell geometry verified; "
            "previous 6m Excel comparison retained. NBC acceptance open.")
        return True

    def _load_project_inputs(self):
        self.excel_direct_reference=None
        try:
            from components.inputs.project_workbooks import require_source_state
            require_source_state(self.export_dir,self.state.get())
            self.rayleigh_tx.set('');self.rayleigh_ty.set('')
            from OpenSees_Project_Inputs_V123 import populate
            data=populate(self,HERE,self.export_dir)
            self.project_input_audit=data
            from OpenSees_ETABS_Periods_V125 import populate as period_references
            refs=period_references(self,HERE,self.export_dir)
            self.etabs_modal_metadata={'source':'Excel references unless live ETABS replaces them','references':refs}
            for key,r in refs.items():
                if isinstance(r,dict) and 'value' in r:data['audit'].append(dict(field='period_reference_'+key,value=r['value'],source=r['source'],sheet=r['sheet'],cell=r['cell']))
            present=data['values']
            missing=[k for k in ('awx','awy','Z','I','rmu','omegau','omegas')
                     if k not in present or not str(present[k]).strip()]
            self._show_empirical()
            self._direction_changed()
            if self.state.get() in ('ULS','SLS'):
                # [REF Excel method decision register] same-EDB ETABS-linked
                # original method result is authoritative over geometry.
                try:
                    from components.inputs.aw_sources import latest_linked_reference
                    linked,why=latest_linked_reference(self.export_dir,self.state.get())
                except Exception as exc:
                    linked,why=None,str(exc)
                if linked:
                    self._confirm_and_apply_excel_reference(linked,confirm=False)
                    missing=[k for k in missing if k not in ('awx','awy')]
                    data['notes'].append('Aw loaded from ETABS-linked original Excel method: '
                                         +linked['provenance_json'])
                if self._apply_reviewed_wall_policy():
                    missing=[k for k in missing if k not in ('awx','awy')]
                    data['notes'].append('User-selected 2x12m grouping verified from source shell/node positions; historical Excel retained read-only.')
            # The selected Aw may differ from the workbook default used during populate().
            self.rayleigh_tx.set('');self.rayleigh_ty.set('')
            periods_loaded=self._refresh_saved_rayleigh()
            from openpyxl import Workbook
            # The ESM dialog is initialized with state='Both'; unlike a
            # preliminary Rayleigh run there was no rayleigh_state local here.
            # The earlier NameError aborted source-provenance export silently.
            selected_state=self.state.get().strip().upper()
            if selected_state not in ('BOTH','ULS','SLS'):
                raise ValueError('ESM state must be Both, ULS or SLS')
            out=analysis_output_folder(self.export_dir,selected_state,stage='ESM') if self._output_is_automatic else Path(self.outdir.get())
            out.mkdir(exist_ok=True,parents=True)
            (out/'NBC105_Input_Provenance_V123.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            wb=Workbook();ws=wb.active;ws.title='Imported inputs';ws.append(['Field','Value','Workbook/result file','Sheet','Cell'])
            for row in data['audit']:ws.append([row[k] for k in ['field','value','source','sheet','cell']])
            notes=wb.create_sheet('Review notes')
            for note in data['notes']:notes.append([note])
            segments=data['values'].get('wall_geometry_segments',[])
            if segments:
                walls=wb.create_sheet('Wall Aw geometry');headers=list(segments[0]);walls.append(headers)
                for segment in segments:walls.append([segment[k] for k in headers])
                walls.freeze_panes='A2';walls.auto_filter.ref=walls.dimensions
            wb.save(out/'NBC105_Input_Provenance_V123.xlsx')
            if missing:
                source_notes=[str(note) for note in data['notes']
                              if ('SCALING SUMMARY' in str(note) or
                                  'source EDB differs' in str(note) or
                                  'No NBC Calculator' in str(note) or
                                  'Aw reconstruction unavailable' in str(note) or
                                  'wall Aw reconstruction unavailable' in str(note) or
                                  'Invalid aw' in str(note))]
                self.status.set('ESM source import incomplete: missing '+', '.join(missing)
                    +'. '+(' | '.join(source_notes[:3]) if source_notes else
                          'No model-matched source fields were found.')
                    +' | Click Why are Aw/period fields blank? for the source and geometry errors. '
                    'You may manually enter independently verified Aw; no guessed values are used.')
            elif periods_loaded:
                self.status.set('ESM inputs and matching X/Y Rayleigh periods loaded. Review provenance.')
            else:
                self.status.set('ESM workbook inputs loaded. Rayleigh periods require a matching '
                    'preliminary run; ETABS eigenperiods are reference-only. Review provenance.')
        except Exception as exc:
            # Never suppress the reason for an empty input field. Keep the
            # dialog open for manual/reviewed inputs and report the precise
            # failure in the status line as well as the user-visible dialog.
            self.status.set('Project input import failed: '+str(exc))
            self.period_note.set('Automatic Excel/project import failed: '+str(exc)
                +' | Use Excel sources… to select the exact current model workbooks.')
            if getattr(self,'_show_import_failure_dialog',True):
                messagebox.showwarning('ESM input import incomplete',
                    'Verified project inputs could not be imported. '
                    'The dialog remains usable, but blank values must not be '
                    'interpreted as zero or calculated defaults.\n\n'+str(exc),
                    parent=self.root)

    def _show_empirical(self):
        """Show only periods supported by imported story height and real Aw.

        A missing workbook or wall index is *not* a failure of the entire
        Excel loader. The previous float('') raised ValueError, causing the
        GUI to misreport a failed import and leaving both period fields blank.
        """
        try:
            rows=read_story_csv(self.path.get())
            H=max(float(r['height_m']) for r in rows)
        except (OSError,ValueError,TypeError) as exc:
            self.computed_x.set('');self.computed_y.set('')
            for name in ('adopted_tx','adopted_ty'):
                field=getattr(self,name,None)
                if field is not None:field.set('')
            self.period_note.set('Story-weight CSV not yet usable for ESM periods: '+str(exc))
            return
        values=[]
        for axis,var in [('X',self.awx),('Y',self.awy)]:
            target=self.computed_x if axis=='X' else self.computed_y
            raw=var.get().strip()
            try:
                aw=float(raw)
                factor=float(self.period_factor.get())
                if not (math.isfinite(aw) and aw>0 and math.isfinite(factor) and factor>0):
                    raise ValueError('nonpositive/nonfinite input')
                empirical=empirical_period_s(H,'concrete shear-wall',aw)
                amplified=amplified_period_s(empirical,factor)
                ray=(self.rayleigh_tx if axis=='X' else self.rayleigh_ty).get().strip()
                if ray:
                    ray_value=float(ray)
                    if not math.isfinite(ray_value) or ray_value<=0:
                        raise ValueError('invalid Rayleigh period')
                    adopted=f'{min(amplified,ray_value):.9g}'
                else:
                    adopted='pending Rayleigh run'
                    if getattr(self,'use_workbook_periods',None) and self.use_workbook_periods.get() and self.excel_direct_reference:
                        reference_period=self.excel_direct_reference['values'].get('workbook_adopted_t'+axis.lower())
                        if reference_period is not None:
                            adopted=f'{float(reference_period):.12g}'
                adopted_field=getattr(self,'adopted_t'+axis.lower(),None)
                if adopted_field is not None:
                    adopted_field.set(adopted if adopted!='pending Rayleigh run' else '')
                target.set(f'{empirical:.9g} / {amplified:.9g} / {adopted}')
                values.append(f'{axis}: empirical={empirical:.6g} s; amplified={amplified:.6g} s; adopted={adopted}')
            except (TypeError,ValueError):
                adopted_field=getattr(self,'adopted_t'+axis.lower(),None)
                if adopted_field is not None:adopted_field.set('')
                target.set('')
                try:deviation=period_factor_deviation(float(self.period_factor.get()))
                except (TypeError,ValueError):deviation=None
                if deviation:values.append(f'{axis}: {deviation} Adopted period left unset.')
                else:values.append(f'{axis}: needs reviewed wall Aw, period factor and Rayleigh input')
        self.period_note.set(' | '.join(values)+' | Rayleigh and ETABS modal are separate analysis results.')

    def _direction_changed(self):
        data=getattr(self,'project_input_audit',{}).get('values',{})
        if self.direction.get()=='Both X/Y':
            self._show_empirical();return
        value=data.get('breadth_'+self.direction.get())
        if value is not None:self.bdim.set(str(value))
        ray=(self.rayleigh_tx if self.direction.get()=='X' else self.rayleigh_ty).get()
        if ray:self._update_periods()
        else:self.T.set('')

    def _use_explicit_excel_calculation(self):
        """User-selected historic Excel method, with source-identity warning."""
        from tkinter import filedialog
        from components.inputs.project_workbooks import read_explicit_excel_calculation
        path=filedialog.askopenfilename(parent=self.root,
            title='Select original ETABS NBC 105 calculated SCALING SUMMARY',
            filetypes=[('Excel workbook','*.xlsx')])
        if not path:return
        try:
            reference=read_explicit_excel_calculation(path,self.export_dir,self.state.get())
            self._confirm_and_apply_excel_reference(reference)
        except Exception as exc:
            self.status.set('Direct Excel calculation import failed: '+str(exc))
            messagebox.showerror('Excel calculation source rejected',str(exc),parent=self.root)

    def _confirm_and_apply_excel_reference(self,reference,*,confirm=True):
        """Show the source identity, then apply Excel-method Aw/T to the form.

        [REF NBC105-2025 §5.1.2, printed pp. 28–30; docs/review/20261106_THESIS_EXCEL_METHOD_DECISION_REGISTER.md]
        Shared by 'Use original Excel Aw/T' and the ETABS-linked run.
        """
        if True:
            mismatch=reference['source_identity']=='DIFFERENT_EDB_RESEARCH_REFERENCE_ONLY'
            if mismatch and not confirm:
                raise ValueError('Automatic Excel input reuse requires matching source EDB identity.')
            notice=('Workbook: '+reference['source_workbook']+
                '\nOriginal source EDB: '+reference['workbook_source_edb']+
                '\nCurrent source EDB: '+str(reference['current_export_source_edb'])+
                '\nIdentity: '+reference['source_identity']+
                '\n\nAw-X = '+str(reference['values']['awx'])+' m² ('+
                reference['cells']['awx']+')'+
                '\nAw-Y = '+str(reference['values']['awy'])+' m² ('+
                reference['cells']['awy']+')'+
                '\n\nThe module will use these exact Excel values as '
                'a RESEARCH reference, not derive new ones from the wall mesh. '
                'Workbook adopted periods remain separate from '
                'ETABS eigenperiods and OpenSees Rayleigh periods. '
                'Original EDB, workbook and OpenSees model stay unchanged.')
            if mismatch:
                notice+='\n\nWARNING: The Excel source EDB has NOT been '
                'verified identical to the current Copy EDB. Results using '
                'these inputs are research comparisons only.'
            if reference.get('direct_thickness_status'):
                notice+=('\n\nDirect ETABS wall thickness check (PropArea.GetWall): '
                         +str(reference['direct_thickness_status']))
            if confirm and not messagebox.askyesno('Use original Excel calculation?',
                notice+'\n\nApply these Excel values to the ESM form?',
                parent=self.root):return
            self.excel_direct_reference=reference
            self.awx.set(f"{reference['values']['awx']:.12g}")
            self.awy.set(f"{reference['values']['awy']:.12g}")
            self.excel_tx.set(str(reference['values'].get('workbook_adopted_tx','')))
            self.excel_ty.set(str(reference['values'].get('workbook_adopted_ty','')))
            # A historical workbook number is not the freshly derived
            # §5.1.1 directional Rayleigh period. Require explicit user
            # opt-in when using it solely as a comparison fallback.
            self.use_workbook_periods.set(False)
            self._aw_sync_evidence={
                axis:{'status':'EXCEL_METHOD_DIRECT_'+reference['source_identity'],
                      'code_accepted':False,
                      'source_workbook':reference['source_workbook'],
                      'cell':reference['cells']['aw'+axis.lower()]}
                for axis in ('X','Y')}
            self.period_note.set('Original Excel Aw and workbook-adopted T references: '
                'X='+self.excel_tx.get()+' s, Y='+self.excel_ty.get()+' s. '
                'These do NOT represent OpenSees Rayleigh or ETABS measured eigenperiods.')
            self._show_empirical()
            self.status.set('DIRECT EXCEL CALCULATION: Aw-X='+
                str(reference['values']['awx'])+', Aw-Y='+
                str(reference['values']['awy'])+' m² | '+
                reference['source_identity']+' | '+reference['source_workbook']+
                ' | RESEARCH/REFERENCE ONLY; review EDB identity and openings.')

    def _sync_opensees_inputs(self,etabs=False):
        """Source-labelled wall and period audit; never a silent EDB edit."""
        try:
            from datetime import datetime
            from components.inputs.opensees_nbc_sync import synchronize
            selected=str(self.state.get()).strip().upper()
            if selected not in ('ULS','SLS'):
                messagebox.showwarning('Select source state',
                    'Choose one matching source Ultimate→ULS or Service→SLS model.',
                    parent=self.root)
                return
            audit_dir=Path(self.outdir.get())/'NBC105_Input_Sync'/(
                datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
            report,paths=synchronize(self.export_dir,selected,
                output_dir=audit_dir,etabs_fallback=etabs)
            # A provisional reconstructed wall geometry must NEVER overwrite
            # a model-matched native ETABS-linked ORIGINAL Excel calculation.
            # Keep it as a separate diagnostic, even when a user clicks Sync.
            preserved=getattr(self,'excel_direct_reference',None)
            preserved_status=(preserved or {}).get('source_identity')
            verified_grouping=((report.get('grouped_wall_aw_review') or {})
                .get('status')=='EXPORT_NODE_GEOMETRY_MATCHED_12M_X_WALL_POLICY')
            keep_original=bool(preserved and preserved_status in (
                'SAME_EDB_PATH_REFERENCE','SAME_EDB_SHA256',
                'SAME_EDB_SHA256_REFERENCE') and not verified_grouping)
            # Project decision takes priority over a historical 4x6m Excel
            # calculation ONLY when exported 2x12m geometry passes. Original
            # source Excel remains untouched, even when GUI inputs change.
            statuses=[]
            for axis,var in (('X',self.awx),('Y',self.awy)):
                value=report['aw_candidate_m2'][axis]
                evidence=report['aw_evidence'][axis]['status']
                if keep_original:
                    statuses.append(
                        f"{axis}: OpenSees geometry candidate={value} m² "
                        f"({evidence}); original Excel Aw={preserved['values']['aw'+axis.lower()]} m² "
                        "PRESERVED (candidate NOT applied)")
                elif value is not None and evidence in (
                    'OPEN_SEES_GEOMETRY_CANDIDATE_REVIEW_REQUIRED',
                    'PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC',
                    'SOURCE_MATCHED_GROUPED_WALL_AREA_REVIEW_REQUIRED',
                    'EXPORT_NODE_GEOMETRY_MATCHED_12M_X_WALL_POLICY'):
                    # Prefill the source-derived *diagnostic* to enable a
                    # preliminary comparison, never silent NBC acceptance.
                    var.set(f'{value:.10g}')
                    statuses.append(f'{axis}: {value:.8g} m² '
                        + ('(CONTINUOUS-PIER GEOMETRIC DIAGNOSTIC ONLY; not NBC accepted)'
                           if evidence=='PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC'
                           else '(geometry candidate; REVIEW REQUIRED)'))
                else:
                    statuses.append(f'{axis}: not automatically filled ({evidence})')
            for axis,var in (('X',self.rayleigh_tx),('Y',self.rayleigh_ty)):
                period=report['rayleigh_s'][axis]
                if period is not None:
                    var.set(f'{period:.10g}')
            if not keep_original:
                self.excel_direct_reference=None
                self._aw_sync_evidence=report['aw_evidence']
            # Preserve workbook adopted T and Excel SHA256 reference as well.
            self._aw_sync_model_hash=report['assembled_model_sha256']
            self._show_empirical()
            lines=['OpenSees-first audit complete. No ETABS EDB was modified.',
                   *statuses,'Excel audit copy: '+str(paths[1]),
                   'JSON provenance: '+str(paths[0])]
            deductions=(report.get('opening_reduction_audit') or {}).get('axes',{})
            for axis in ('X','Y'):
                reduction=deductions.get(axis)
                if reduction:
                    lines.append(
                        f"{axis} opening-reduced geometry: "
                        f"gross projected Aw={reduction['gross_projected_Aw_m2']:.8g} m²; "
                        f"continuous pier Aw={reduction['continuous_pier_Aw_m2']} m²; "
                        f"excluded projected contribution="
                        f"{reduction['excluded_noncontinuous_Aw_m2']:.8g} m². "
                        "NOT the vertical opening area or approved NBC Aw.")
            grouped=report.get('grouped_wall_aw_review')
            illustrative=report.get('historical_ubc_seaoc_user_example') or {}
            if grouped:
                lines.append(
                    "SOURCE-MATCHED GROUPED WALL AREA (UBC 1997 §1628/§1630.2.2; "
                    "SEAOC Example 19 historical precedent): "
                    f"Aw-X={grouped['aw_candidate_m2']['X']:.9g} m²; "
                    f"Aw-Y={grouped['aw_candidate_m2']['Y']:.9g} m². "
                    "Engineering wall grouping review required; NOT NBC acceptance.")
                lines.append("Grouped wall source: "+str(
                    grouped.get('source_manifest') or
                    "first-storey exported OpenSees nodes/shells, model SHA256 "+
                    str(grouped.get('assembled_model_sha256'))))
                if verified_grouping:
                    lines.append(
                        "REVIEWED GEOMETRY: 2 connected 12m X walls (two 2m doors "
                        "each); 3 continuous 6m Y walls. Previous 6m Excel Aw "
                        "remains historical evidence; NOT physically recertified.")
            else:
                lines.append(
                    "ILLUSTRATIVE SEAOC/UBC NET-AREA + GROSS-LENGTH EXAMPLE: "
                    f"4 X door walls Aw-X={illustrative.get('X')} m²; "
                    f"3 solid Y walls Aw-Y={illustrative.get('Y')} m². "
                    "Example ONLY, NOT adopted, no EDB-verified wall grouping.")
            if report.get('grouped_wall_aw_error'):
                lines.append('SOURCE GROUPING BLOCKED: '+
                             str(report['grouped_wall_aw_error']))
            if etabs:
                fallback=report.get('etabs_fallback',{})
                lines.append('ETABS read-only fallback: '+str(fallback.get('status')))
                if fallback.get('reason'):lines.append(fallback['reason'])
                matched=report.get('geometry_crosscheck',{})
                lines.append('ETABS↔OpenSees pier/opening geometry: '
                             +str(matched.get('status','NO_COMPARISON')))
                if matched.get('total_mismatches'):
                    lines.append(f"{matched['total_mismatches']} discrepancies "
                                 f"at {matched.get('checked_slices',0)} elevation slices.")
                elif matched.get('status')=='GEOMETRY_MATCHED_REVIEW_REQUIRED':
                    lines.append('Geometry matches numerically; engineer must still '
                                 'confirm first-storey effective piers and NBC §5.1.2.')
            self.status.set(' | '.join(lines))
            messagebox.showinfo('NBC 105 source synchronization',
                '\n'.join(lines)+'\n\nDo not treat a candidate Aw as '
                'NBC acceptance until wall piers/openings are reviewed.',
                parent=self.root)
        except Exception as exc:
            self.status.set('Input synchronization failed: '+str(exc))
            messagebox.showerror('NBC 105 input sync',str(exc),parent=self.root)

    def _show_source_diagnostics(self):
        from components.inputs.project_workbooks import scaling_workbook_diagnostics
        source=getattr(self,'project_input_audit',{}) or {}
        notes=[str(v) for v in source.get('notes',[])]
        notes+=scaling_workbook_diagnostics(HERE,self.export_dir,self.state.get())
        notes=list(dict.fromkeys(notes))
        from components.inputs.project_workbooks import _source_edb_path
        intro=('Current export: '+str(self.export_dir)+'\n'
               +'Source EDB: '+(_source_edb_path(self.export_dir) or 'NOT RECORDED')
               +'\nLimit state: '+self.state.get()
               +'\n\nA workbook with a different B4 EDB is rejected unless '
               +'both EDB files exist and have identical SHA256. Workbook text '
               +'and unevaluated formulas are never wall areas. '
               +'If the exported wall geometry cannot independently reconstruct Aw, '
               +'enter a separately calculated and documented Aw-X/Aw-Y manually. '
               +'ETABS COM connection is optional for importing Excel.\n\n')
        profile=source.get('values',{}).get('wall_aw_profile')
        if profile:
            rows=profile['rows']
            intro+=('First-storey wall footprint: '+
                ('uniform across height' if profile['uniform_footprint'] else
                 'NONUNIFORM (do not adopt one Aw automatically)')+
                 '\n')
            intro+='Wall slices:\n'
            for r in rows:
                intro+=(f"  z={r['z_bottom_m']:.4f}..{r['z_top_m']:.4f} m, "
                        f"Aw-X={r['aw_x_m2']:.8g} m², Aw-Y={r['aw_y_m2']:.8g} m²; "
                        f"segments X={r['x_segment_count']}, Y={r['y_segment_count']}\n")
        report=intro+'\n'.join(notes or ['No additional source diagnostics recorded.'])
        output=Path(self.outdir.get())
        output.mkdir(parents=True,exist_ok=True)
        (output/'ESM_Source_Diagnostics.txt').write_text(report,encoding='utf-8')
        # An information messagebox rendered hundreds of workbook candidates
        # as an unreadable single paragraph. Use a scrollable, selectable
        # report with source files and wall slices on separate lines.
        from tkinter.scrolledtext import ScrolledText
        window=tk.Toplevel(self.root)
        window.title('ESM source audit — read-only diagnostics')
        window.geometry('1080x720')
        ttk.Label(window,text=('Current source and first-storey wall '
            'audit (not NBC engineering acceptance)'),padding=8).pack(anchor='w')
        viewer=ScrolledText(window,wrap='word',font=('Consolas',10))
        viewer.pack(fill='both',expand=True,padx=8,pady=5)
        viewer.insert('1.0',report)
        viewer.configure(state='disabled')
        ttk.Label(window,text='Saved report: '+str(output/'ESM_Source_Diagnostics.txt'),
                  wraplength=1000,padding=8).pack(anchor='w')
        ttk.Button(window,text='Close',command=window.destroy).pack(pady=6)

    def _choose_workbooks(self):
        names=filedialog.askopenfilenames(title='Select calculator and/or scaling workbooks',filetypes=[('Excel workbooks','*.xlsx')])
        if names:
            (self.export_dir/'NBC105_Workbook_Source.json').write_text(json.dumps({'workbooks':list(names)},indent=2),encoding='utf-8')
            self._load_project_inputs()

    @staticmethod
    def _rayleigh_input_preflight(awx_text, awy_text, limit_state, export_dir):
        """Explicit source/field diagnostics before a costly OpenSees model build.

        This checks numeric and file readiness only. It CANNOT certify wall
        openings, NBC §5.1.2 effective pier grouping, or physical ETABS
        equivalence, which remain separately reviewed evidence gates.
        """
        issues=[]
        values={}
        for axis,raw in (('X',awx_text),('Y',awy_text)):
            raw=str(raw).strip()
            if not raw:
                issues.append(f'Aw-{axis} is blank. Inspect first-storey wall slices in '
                              '"Why are Aw/period fields blank?", review pier grouping '
                              'and openings, then enter your source-verified Aw (m²).')
                continue
            try:
                area=float(raw)
            except (TypeError,ValueError,OverflowError):
                issues.append(f'Aw-{axis} must be a finite positive number in m², '
                              f'not {raw!r}. Excel labels are not wall areas.')
                continue
            if not math.isfinite(area) or area<=0:
                issues.append(f'Aw-{axis} must be finite and greater than zero: {raw!r}.')
                continue
            values[axis]=area
        state=str(limit_state).strip().upper()
        if state not in ('ULS','SLS','BOTH'):
            issues.append('Select ULS or SLS from the source-matched stiffness model.')
        folder=Path(export_dir)
        for filename in ('OpenSees_Complete_Model_Data_V118.json',
                         'NBC105_ESM_Story_Weights_Assembled_V118.csv'):
            if not (folder/filename).is_file():
                issues.append(f'Missing current-export input: {folder/filename}. '
                              'Rebuild/export the current model and reconciled story weights.')
        try:
            from components.inputs.project_workbooks import source_limit_state
            actual,reason=source_limit_state(folder)
            if actual and state!='BOTH' and actual!=state:
                issues.append(f'Cross-state source blocked: selected {state}, '
                              f'but export identifies {actual}. {reason}')
            # BOTH is an existing advanced workflow with separate ULS/SLS
            # runs; retain compatibility. The caller must still validate
            # both state-specific source models before accepting results.
            # The source validation for individual states is strict.
        except Exception as exc:
            issues.append('Could not verify source stiffness state: '+str(exc))
        return values,issues

    def _run_rayleigh(self, *, after_verified=None):
        """Run distinct ULS/SLS reference analyses when Both is selected.

        Previous behavior generated ULS only, while the Both ESM export
        (correctly) requires state-specific ULS *and* SLS Rayleigh evidence.
        Each subprocess uses its own stiffness state and result directory;
        no result is synthesized from the other state. Failed runs retain
        their logs and do not become imported periods.
        """
        if getattr(self,'_rayleigh_running',False):
            return
        try:
            areas,issues=self._rayleigh_input_preflight(
                self.awx.get(),self.awy.get(),self.state.get(),self.export_dir)
            if issues:
                explanation=('Preliminary Rayleigh cannot start because source '
                    'inputs are incomplete or mismatched. Gravity PASS does not '
                    'provide the missing effective wall areas.\n\n'
                    + '\n'.join(f'{i+1}. {reason}' for i,reason in enumerate(issues))
                    + '\n\nUse "Why are Aw/period fields blank?" to inspect '
                      'first-storey wall slices. If wall openings change the '
                      'footprint, calculate a reviewed effective Aw from the '
                      'source wall piers. Do not copy values from another EDB.')
                self.status.set('Rayleigh PRECHECK BLOCKED: '+ '; '.join(issues))
                messagebox.showwarning('Rayleigh input evidence required',
                                       explanation,parent=self.root)
                return
            awx=areas['X'];awy=areas['Y']
            if not math.isclose(float(self.period_factor.get()),1.25,abs_tol=1e-12,rel_tol=0):
                raise ValueError('The NBC empirical reference requires the §5.1.3 multiplier 1.25.')
            reference_settings=self._empirical_esm_settings()
            import hashlib
            ledger=Path(self.export_dir)/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
            selected_ledger=Path(self.path.get())
            if (not selected_ledger.is_file()
                    or hashlib.sha256(selected_ledger.read_bytes()).digest()
                    != hashlib.sha256(ledger.read_bytes()).digest()):
                raise ValueError('Select the current model-linked assembled story-weight ledger '
                                 'before generating the empirical Rayleigh reference.')
            # Works through both the root compatibility launcher and direct
            # components.equivalent_static imports (e.g. tests / Spyder).
            script=HERE/'OpenSees_Rayleigh_Preliminary_V123.py'
            if not script.is_file():
                script=HERE.parents[1]/'OpenSees_Rayleigh_Preliminary_V123.py'
            if not script.is_file():raise FileNotFoundError(script)
            states=['ULS','SLS'] if self.state.get()=='Both' else [self.state.get()]
            if any(state not in ('ULS','SLS') for state in states):
                raise ValueError('Select ULS, SLS or Both.')
            python_exe=self.python_exe.get()
            export_dir=Path(self.export_dir).resolve()
            support_case=self.support_case_var.get()
            mass_policy=self.seismic_mass_policy.get()
            out=Path(self.outdir.get());out.mkdir(parents=True,exist_ok=True)
            self._rayleigh_running=True
            self.status.set('Running empirical ESM first, followed by centered Rayleigh for '+', '.join(states)+' X/Y…')
            def worker():
                import os
                from components.modal.rayleigh import RAYLEIGH_PREFIX
                completed=[]
                for state in states:
                    command=[python_exe,str(script),str(export_dir),
                             str(awx),str(awy),'.01',state,json.dumps(reference_settings)]
                    try:
                        proc=subprocess.run(command,capture_output=True,text=True,
                            errors='replace',encoding='utf-8',
                            env={**os.environ, 'PYTHONIOENCODING':'utf-8', 'PYTHONUTF8':'1',
                                 'OPENSEES_GRAVITY_PROFILE':'SEISMIC_SOURCE',
                                 'OPENSEES_SUPPORT_CASE':support_case,
                                 'OPENSEES_SEISMIC_MASS_POLICY':mass_policy})
                        log=out/(RAYLEIGH_PREFIX+'_'+state+'.log')
                        log.write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
                        if proc.returncode:
                            raise RuntimeError(state+' Rayleigh failed (exit '+str(proc.returncode)+
                                               '), see '+str(log)+': '+proc.stderr[-1200:])
                        completed.append(state)
                        self.root.after(0,lambda state=state,count=len(completed):self.status.set(
                            state+' Rayleigh X/Y complete; '+str(count)+
                            '/'+str(len(states))+' states finished.'))
                    except Exception as exc:
                        reason=str(exc)
                        def show_failure(reason=reason):
                            self._rayleigh_running=False
                            self.status.set('Rayleigh run stopped: '+reason)
                        self.root.after(0,show_failure)
                        return
                def refresh_periods():
                    self._rayleigh_running=False
                    current_states=['ULS','SLS'] if self.state.get()=='Both' else [self.state.get()]
                    if (Path(self.export_dir).resolve()!=export_dir or current_states!=states
                            or not self._refresh_saved_rayleigh()):
                        self.status.set('Rayleigh results saved. The current model, story weights, '
                                        'wall areas, support case or ESM inputs require a matching result.')
                        return
                    self._show_empirical()
                    self.status.set('Empirical ESM and centered Rayleigh completed for '
                                    +', '.join(states)+' X/Y. Review the saved reference cases.')
                    if after_verified is not None:
                        after_verified()
                self.root.after(0,refresh_periods)
            threading.Thread(target=worker,daemon=True).start()
        except Exception as exc:
            self._rayleigh_running=False
            self.status.set('Rayleigh setup error: '+str(exc))
            messagebox.showerror('Rayleigh setup',str(exc),parent=self.root)

    def _refresh_saved_rayleigh(self):
        """Load paired periods against the current ESM form after wall-source selection."""
        from components.inputs.project_workbooks import read_verified_rayleigh

        state=self.state.get().strip().upper()
        state='ULS' if state=='BOTH' else state
        fields={'awx':self.awx.get(),'awy':self.awy.get()}
        audit=[]
        notes=[]
        try:
            if not math.isclose(float(self.period_factor.get()),1.25,abs_tol=1e-12,rel_tol=0):
                return False
            if not read_verified_rayleigh(self.export_dir,state,fields,audit,notes,
                    selected_ledger=Path(self.path.get()),expected_settings=self._empirical_esm_settings(),
                    support_case=self.support_case_var.get(),mass_policy=self.seismic_mass_policy.get()):
                return False
        except (ValueError,TypeError,KeyError,OSError):
            return False
        if not hasattr(self,'project_input_audit'):
            self.project_input_audit={'values':{},'audit':[],'notes':[]}
        for key in ('rayleigh_tx','rayleigh_ty','rayleigh_empirical_reference'):
            self.project_input_audit['values'][key]=fields[key]
        self.project_input_audit['audit']=[row for row in self.project_input_audit['audit']
                                          if row['field'] not in ('rayleigh_tx','rayleigh_ty')]+audit
        stale_note=f'Saved {state} Rayleigh results '
        self.project_input_audit['notes']=[note for note in self.project_input_audit.get('notes',[])
                                          if not str(note).startswith(stale_note)]
        self.rayleigh_tx.set(str(fields['rayleigh_tx']))
        self.rayleigh_ty.set(str(fields['rayleigh_ty']))
        return True

    def _empirical_esm_settings(self):
        return dict(soil_type=self.soil.get(),zoning_factor_z=float(self.Z.get()),
                    importance_factor_i=float(self.I.get()),r_mu=float(self.rmu.get()),
                    omega_u=float(self.omegau.get()),omega_s=float(self.omegas.get()),
                    vs30_m_s=self.vs30.get(),n_spt_blow_30cm=self.n_spt.get())

    def _checked_empirical_reference(self, values, axis, rayleigh, aw):
        """Check the imported empirical seed against the current ESM inputs."""
        reference=values.get('rayleigh_empirical_reference')
        if reference is None or not math.isclose(
                float(rayleigh),reference[axis]['rayleigh_period_s'],rel_tol=1e-10):
            return None
        import hashlib
        current_sha=hashlib.sha256(Path(self.path.get()).read_bytes()).hexdigest()
        settings=self._empirical_esm_settings()
        labels={'soil_type':'soil class','zoning_factor_z':'Z','importance_factor_i':'importance factor',
                'r_mu':'Rμ','omega_u':'Ωu','omega_s':'Ωs','vs30_m_s':'Vs30','n_spt_blow_30cm':'N-SPT'}
        changes=[label for key,label in labels.items() if reference['settings'].get(key)!=settings.get(key)]
        if current_sha!=reference['story_weights_sha256']:
            changes.append('story-weight CSV')
        if reference.get('support_case') is not None and reference['support_case']!=self.support_case_var.get():
            changes.append('support case')
        if reference.get('seismic_mass_policy') is not None and reference['seismic_mass_policy']!=self.seismic_mass_policy.get():
            changes.append('seismic mass policy')
        if not math.isclose(reference[axis]['Aw_m2'],aw,rel_tol=1e-8):
            changes.append('Aw-'+axis)
        if not math.isclose(float(self.period_factor.get()),1.25,abs_tol=1e-12,rel_tol=0):
            changes.append('empirical period multiplier')
        if changes:
            raise RayleighReferenceMismatch(axis+' Rayleigh inputs differ in '+', '.join(changes)+'.')
        return reference[axis]

    def _apply_system_factors(self,_event=None):
        from components.nbc105.clause_05_dynamic_characteristics import (
            RC_DUAL_SHEAR_WALL_ROW, table_5_2_system_factors)
        factors=table_5_2_system_factors(RC_DUAL_SHEAR_WALL_ROW)
        self.rmu.set(str(factors["Rmu"]))
        self.omegau.set(str(factors["Omega_u"]))
        self.omegas.set(str(factors["Omega_s"]))
    def _browse(self):
        p=filedialog.askopenfilename(title="Select a verified NBC 105 story-weight CSV",initialdir=self.outdir.get(),filetypes=[("CSV","*.csv"),("All files","*.*")])
        if p:
            self.path.set(p);self._output_is_automatic=True
            self.outdir.set(str(analysis_output_folder(self.export_dir,self.state.get(),stage='ESM')))
            self._load_story_metadata(p)
    def _browse_out(self):
        p=filedialog.askdirectory(title="Select ESM output folder",initialdir=self.outdir.get())
        if not p:
            return
        from components.inputs.project_workbooks import esm_case_output_directory
        chosen=esm_case_output_directory(self.export_dir,self.state.get(),p)
        automatic=analysis_output_folder(self.export_dir,self.state.get(),stage='ESM').resolve()
        self._output_is_automatic=(chosen==automatic)
        self.outdir.set(str(chosen))
        if self._output_is_automatic and Path(p).resolve()!=chosen:
            self.status.set("Output normalized to the current 03_ESM model/state run. Other module folders cannot receive ESM results.")
    def _browse_model(self):
        p=filedialog.askopenfilename(title="Select complete OpenSeesPy model builder",initialdir=self.outdir.get(),filetypes=[("Python script","*.py"),("All files","*.*")])
        if p: self.model_script.set(p)
    def _browse_python(self):
        p=filedialog.askopenfilename(title="Select Python executable with OpenSeesPy",initialdir=str(Path(sys.executable).parent),filetypes=[("Python executable","python.exe"),("All files","*.*")])
        if p: self.python_exe.set(p)
    def _load_story_metadata(self,path):
        try:
            with open(path,newline="",encoding="utf-8-sig") as f: rows=[r for r in csv.DictReader(f) if str(r.get("story_number","")).strip()]
            blanks=sum(1 for r in rows for k in ("dead_load_kN","storage_live_load_kN","other_live_load_kN") if not str(r.get(k,"")).strip())
            if rows: self.period_note.set(f"Loaded {len(rows)} ETABS stories; roof elevation H={max(float(r['height_m']) for r in rows):.3f} m; diaphragm tags imported. {blanks} DL/LL input cells are blank and require verified ETABS totals.")
        except Exception as exc: self.period_note.set(f"ETABS export metadata could not be read: {exc}")
    def _adopted_axis_period(self,axis,height):
        if axis not in ("X","Y"):
            raise ValueError("Axis must be X or Y.")
        aw=float((self.awx if axis=='X' else self.awy).get())
        factor=float(self.period_factor.get())
        H=float(height)
        if not all(math.isfinite(v) and v>0 for v in (aw,factor,H)):
            raise ValueError(axis+": Aw, height and factor must be finite positive.")
        raw_empirical=empirical_period_s(H,'concrete shear-wall',aw)
        empirical=amplified_period_s(raw_empirical,factor)
        ray=(self.rayleigh_tx if axis=='X' else self.rayleigh_ty).get().strip()
        if ray:
            ray_value=float(ray)
            if not math.isfinite(ray_value) or ray_value<=0:
                raise ValueError(axis+": Rayleigh period must be finite positive.")
            seed=self._checked_empirical_reference(
                getattr(self,'project_input_audit',{}).get('values',{}),axis,ray_value,aw)
            self.period_sources[axis]=(
                'Empirical ESM followed by centered Rayleigh' if seed else
                'Manual Rayleigh period input; empirical solve provenance unverified')
            return adopted_period_s(raw_empirical,ray_value,factor)['adopted_s']
        if self.use_workbook_periods.get() and getattr(self,'excel_direct_reference',None):
            r=self.excel_direct_reference
            if r['limit_state']!=self.state.get().strip().upper():
                raise ValueError(axis+': Excel reference belongs to another limit state.')
            original_aw=r['values'].get('aw'+axis.lower())
            original_period=r['values'].get('workbook_adopted_t'+axis.lower())
            if original_aw is None or original_period is None:
                raise ValueError(axis+': Excel calculation lacks an attributed Aw/adopted T pair.')
            if not math.isclose(float(original_aw),aw,rel_tol=1e-7,abs_tol=1e-9):
                raise ValueError(axis+': current Aw differs from selected Excel calculation. '
                                 'Re-select workbook or run Rayleigh.')
            value=float(original_period)
            if not math.isfinite(value) or value<=0 or value>empirical+1e-5:
                raise ValueError(axis+': Excel adopted period exceeds the '
                                 'NBC amplified empirical bound for current H/Aw. '
                                 'Run source-matched Rayleigh.')
            self.period_sources[axis]=(
                'DIRECT EXCEL NBC ADOPTED PERIOD REFERENCE (NOT ETABS EIGEN; '
                'NOT OPENSEES RAYLEIGH); '+r['source_identity'])
            return value
        if self.use_workbook_periods.get():
            v=getattr(self,'project_input_audit',{}).get('values',{})
            raw=v.get('workbook_adopted_t'+axis.lower())
            imported_aw=v.get('aw'+axis.lower())
            if raw is None or imported_aw is None:
                raise ValueError(axis+": an attributed workbook adopted-period and wall Aw reference is required.")
            if not math.isclose(float(imported_aw),aw,rel_tol=1e-7,abs_tol=1e-9):
                raise ValueError(axis+": selected Aw differs from the workbook Aw used for its adopted period; recalculate Rayleigh.")
            geometry_aw=v.get('geometry_aw_'+axis.lower())
            if geometry_aw is not None and not math.isclose(float(geometry_aw),aw,rel_tol=1e-6,abs_tol=1e-9):
                raise ValueError(axis+": workbook Aw conflicts with the exported-wall geometry estimate; reconcile physical wall grouping/openings before relying on its period.")
            value=float(raw)
            if not math.isfinite(value) or value<=0 or value>empirical+1e-5:
                raise ValueError(axis+": workbook adopted period is invalid or exceeds the amplified empirical bound.")
            self.period_sources[axis]='EXPLICIT workbook adopted-period reference only; no matching Rayleigh calculation'
            return value
        raise ValueError(axis+' requires a matching calculated Rayleigh period; workbook reference use is disabled by default.')

    def _update_periods(self):
        if self.direction.get()=='Both X/Y':
            self._show_empirical()
            self.period_note.set(self.period_note.get()+f' | Calculated Rayleigh X={self.rayleigh_tx.get() or "pending"} s, Y={self.rayleigh_ty.get() or "pending"} s. Export adopts each axis separately.')
            return
        try:
            with open(self.path.get(),newline="",encoding="utf-8-sig") as f: rows=[r for r in csv.DictReader(f) if str(r.get("story_number","")).strip()]
            H=max(float(r["height_m"]) for r in rows); d=self.direction.get().upper()
            aw=float((self.awx if d=="X" else self.awy).get()); factor=float(self.period_factor.get())
            if aw<=0 or H<=0 or factor<=0: raise ValueError("Enter positive directional Aw and verify the ETABS story heights.")
            empirical=empirical_period_s(H,'concrete shear-wall',aw); amplified=amplified_period_s(empirical,factor)
            rayleigh=(self.rayleigh_tx if d=="X" else self.rayleigh_ty).get().strip()
            if not rayleigh:
                adopted=self._adopted_axis_period(d,H);self.T.set(f'{adopted:.9g}');self.period_note.set(d+': adopted T1='+str(adopted)+' s | '+self.period_sources[d]);return
            rayleigh=float(rayleigh)
            if rayleigh<=0: raise ValueError('Rayleigh period must be positive.')
            modal=(self.etabs_tx if d=="X" else self.etabs_ty).get().strip()
            adopted=adopted_period_s(empirical,rayleigh,factor)['adopted_s']
            self.T.set(f"{adopted:.12g}")
            self.period_note.set(f"{d}: H={H:.3f} m; Aw={aw:.4f} m²; empirical T1={empirical:.4f} s; amplified={amplified:.4f} s; Rayleigh T1={rayleigh:.4f} s; ETABS/Excel period reference={modal or 'not supplied'}; adopted T1=min(amplified empirical, Rayleigh)={adopted:.4f} s.")
        except Exception as exc: messagebox.showerror("Period calculation needs review",str(exc))
    def _read_etabs_periods(self, show_error=True):
        """Read analyzed ETABS modal periods and mass ratios from the active ETABS session."""
        try:
            import comtypes.client
            from OpenSees_ETABS_Periods_V125 import attach_or_open
            self.status.set('Opening/attaching to the source ETABS model…' if show_error else 'Checking live ETABS period references…')
            self.root.update_idletasks()
            etabs=attach_or_open(self.export_dir,open_if_needed=show_error)
            sap=etabs.SapModel
            # Select a single existing modal case before querying results.
            cases=sap.LoadCases.GetNameList()
            case_names=next((list(x) for x in cases if isinstance(x,(tuple,list))),[])
            modal_cases=[]
            for name in case_names:
                kind=sap.LoadCases.GetTypeOAPI(name)
                if int(kind[0])==3: modal_cases.append(name)
            if len(modal_cases)!=1: raise RuntimeError('Select one modal case in ETABS; found '+str(modal_cases))
            sap.Results.Setup.DeselectAllCasesAndCombosForOutput()
            sap.Results.Setup.SetCaseSelectedForOutput(modal_cases[0])
            raw=sap.Results.ModalParticipatingMassRatios()
            if not isinstance(raw,(tuple,list)) or len(raw)<9:
                raise RuntimeError("ETABS returned an unexpected ModalParticipatingMassRatios result. Verify CSI API version and run a modal case.")
            # CSI API order has LoadCase, StepType, StepNum, Period, UX, UY...
            # COM wrappers differ on whether the scalar return code is first or last;
            # anchor extraction on the LoadCase string SAFEARRAY instead of assuming.
            string_arrays=[]
            for idx,value in enumerate(raw):
                try:
                    seq=list(value)
                    if seq and all(isinstance(v,str) for v in seq): string_arrays.append((idx,seq))
                except Exception: pass
            if not string_arrays: raise RuntimeError("ETABS returned no modal result rows for the selected case. Run ETABS analysis with a modal load case and confirm its results are available; OpenSees modal results do not populate the ETABS Results API.")
            case_idx,cases=string_arrays[0]; period_idx=case_idx+3
            periods=list(raw[period_idx]); ux=list(raw[period_idx+1]); uy=list(raw[period_idx+2])
            scalar_codes=[]
            for value in (raw[0],raw[-1]):
                try:
                    if isinstance(value,(int,float)): scalar_codes.append(int(value))
                except Exception: pass
            ret=scalar_codes[-1] if scalar_codes else 0
            if ret!=0: raise RuntimeError(f"ETABS ModalParticipatingMassRatios returned code {ret}; run/verify modal analysis first.")
            n=min(len(periods),len(ux),len(uy),len(cases)); modes=[]
            for i in range(n):
                p=float(periods[i]); rx=float(ux[i]); ry=float(uy[i])
                if math.isfinite(p) and p>0: modes.append((p,rx,ry,str(cases[i]),i+1))
            if not modes: raise RuntimeError("No positive modal periods were returned. Run a modal analysis in ETABS.")
            mx=max(modes,key=lambda a:a[1]); my=max(modes,key=lambda a:a[2])
            self.etabs_tx.set(f"{mx[0]:.8g}"); self.etabs_ty.set(f"{my[0]:.8g}")
            self.etabs_modal_metadata={"source":"Active ETABS API Results.ModalParticipatingMassRatios","X_dominant":{"mode_number":mx[4],"period_s":mx[0],"UX_ratio":mx[1],"load_case":mx[3]},"Y_dominant":{"mode_number":my[4],"period_s":my[0],"UY_ratio":my[2],"load_case":my[3]}}
            from OpenSees_ETABS_Periods_V125 import save_live
            save_live(self.export_dir,mx[0],my[0],self.etabs_modal_metadata)
            self.period_note.set(f"ETABS autofill complete: T_X={mx[0]:.5g}s from UX-dominant mode {mx[4]} ({mx[1]:.1%} UX); T_Y={my[0]:.5g}s from UY-dominant mode {my[4]} ({my[2]:.1%} UY). These ETABS eigenperiods are comparison values only; the NBC adopted ESM period is still the lesser of 1.25×empirical and the directional Rayleigh period. Verify mode shapes when torsion couples with translation.")
        except Exception as exc:
            if show_error: messagebox.showerror("ETABS modal results unavailable",f"ETABS comparison periods could not be refreshed. This does not invalidate the separate workbook-adopted or Rayleigh periods already shown. To refresh ETABS references, run a modal case in ETABS and retry.\n\n{exc}")
            else: self.status.set('Excel/source inputs loaded. ETABS modal refresh unavailable: '+str(exc))
    def _open_export_folder(self):
        try:
            from components.inputs.output_layout import export_root_for
            root=export_root_for(self.export_dir)
            chosen=Path(self.outdir.get()).expanduser().resolve()
            # The navigation action opens ONE module root, not whichever
            # ULS/SLS case-specific directory happens to be displayed.
            target=(root/"03_ESM" if chosen==root or root in chosen.parents
                    else chosen)
            if not target.is_dir():
                raise FileNotFoundError("No ESM output folder has been generated: "+str(target))
            os.startfile(str(target))
        except Exception as e:
            messagebox.showerror("Could not open ESM output folder",str(e))
    def _open_csv(self):
        if not self.path.get(): self._browse(); return
        try: os.startfile(self.path.get())
        except Exception as e: messagebox.showerror("Could not open CSV",str(e))
    def _esm_export_selection(self):
        return tuple(getattr(self,name).get() for name in (
            'esm_module','direction','polarity','include_torsion','eccsign','centered_case',
            'irregular','location','z_source','bdim','outdir','model_script'))

    def _calculate(self, *, allow_preliminary=True):
        from tkinter import messagebox
        if self.esm_module.get()=="ETABS Linked Equivalent Static":
            return self._run_etabs_linked()
        if getattr(self,'_rayleigh_running',False):
            self.status.set('Preliminary Rayleigh is running. Wait for both directions to finish.')
            return
        try:
            self._apply_reviewed_wall_policy()
            pairs=(('X',self.rayleigh_tx.get().strip(),self.awx.get()),
                   ('Y',self.rayleigh_ty.get().strip(),self.awy.get()))
            periods_ready=all(period or (self.use_workbook_periods.get()
                and getattr(self,'excel_t'+axis.lower()).get().strip()) for axis,period,_ in pairs)
            mismatch=''
            if periods_ready:
                values=getattr(self,'project_input_audit',{}).get('values',{})
                for axis,period,aw in pairs:
                    if period:
                        self._checked_empirical_reference(values,axis,period,float(aw))
        except RayleighReferenceMismatch as exc:
            periods_ready=False
            mismatch=str(exc)
        except (OSError,TypeError,ValueError) as exc:
            self.last_runners=[];self.run_button.configure(state='disabled')
            self.status.set('ESM input check failed. '+str(exc))
            messagebox.showerror('ESM input check failed',str(exc));return
        if not periods_ready and not self._refresh_saved_rayleigh():
            self.last_runners=[];self.run_button.configure(state='disabled')
            if allow_preliminary:
                selection=self._esm_export_selection()

                def resume_export():
                    if self._esm_export_selection()!=selection:
                        self.status.set('Rayleigh results saved. Export selections changed while it was running.')
                        return
                    self._calculate(allow_preliminary=False)

                return self._run_rayleigh(after_verified=resume_export)
            detail=mismatch or 'Both calculated directional periods must match the current ESM inputs.'
            self.status.set(detail)
            messagebox.showerror('Directional periods needed',detail);return
        if self.direction.get()=='Both X/Y':
            all_runners=[]
            completed=[]
            try:
                for axis in ('X','Y'):
                    self.last_runners=[]
                    self.direction.set(axis)
                    completed.append(self._calculate_axis(announce=False))
                    all_runners.extend(self.last_runners)
            finally:
                self.direction.set('Both X/Y')
            if not all(completed):
                self.last_runners=[];self.run_button.configure(state='disabled')
                self.status.set('Both-axis export incomplete. Resolve the axis-specific errors in the run log; no combined run is enabled.');return
            self.last_runners=all_runners
            self.status.set(f'Combined X/Y export: {len(all_runners)} runners. Each direction uses its own adopted period.')
            self._auto_bundle_seismic_review()
            return
        self._calculate_axis()

    def _calculate_axis(self, *, announce=True):
        """Write one axis and report whether all requested states were exported."""
        started=time.perf_counter()
        self._set_esm_operation("RUNNING","Calculating source-linked NBC ESM forces")
        try:
            from components.inputs.project_workbooks import require_source_state
            from components.nbc105.clause_05_dynamic_characteristics import (
                RC_DUAL_SHEAR_WALL_ROW, RC_DUAL_SHEAR_WALL_SOURCE,
                table_5_2_system_factors)
            system_basis=dict(table_5_2_system_factors(RC_DUAL_SHEAR_WALL_ROW),
                              source=RC_DUAL_SHEAR_WALL_SOURCE)
            self._apply_system_factors()
            require_source_state(self.export_dir,self.state.get())
            if not self.path.get(): raise ValueError("Choose the verified story-weight CSV first; this dialog does not read an EDB directly.")
            self._apply_reviewed_wall_policy()
            self._update_periods()
            if not self.T.get().strip() or not self.Z.get().strip(): raise ValueError("Enter the adopted T1 and seismic zoning factor Z from project/geotechnical/code data.")
            # Never relabel a research comparison using a provisional
            # continuous-pier geometry candidate as qualified NBC design.
            candidate_evidence=getattr(self,'_aw_sync_evidence',{})
            preliminary_axes=[axis for axis in ('X','Y')
                if candidate_evidence.get(axis,{}).get('status')==
                    'PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC']
            if preliminary_axes:
                self.status.set(
                    'GEOMETRIC DIAGNOSTIC ONLY: provisional continuous-pier '
                    'Aw used in '+', '.join(preliminary_axes)+
                    '. Review physical NBC §5.1.2 wall piers/openings before '
                    'design acceptance. ESM is comparison only.')
            self._adopted_axis_period(self.direction.get(),max(float(r["height_m"]) for r in read_story_csv(self.path.get())))
            if not self.location.get().strip(): raise ValueError("Enter the project municipality/location used to establish Z.")
            if self.system.get()=="Select / determine from Table 5-2": raise ValueError("Choose the verified structural system in NBC Table 5-2 so the Rμ and Ω factors are populated.")
            rows=read_story_csv(self.path.get())
            # Signed stability checks use a documented ULS coefficient reference.
            # This does not make high-rise ULS ESM a permitted design method.
            references={}
            height=max(float(r['height_m']) for r in rows)
            # Distinct ULS/SLS stiffness states require their own Rayleigh evidence.
            # Do not silently propagate ULS T1 to an SLS ESM force profile.
            selected_states=['ULS','SLS'] if self.state.get()=='Both' else [self.state.get()]
            state_periods={}
            if len(selected_states)==2:
                from components.inputs.project_workbooks import import_project_inputs
                sls_values=import_project_inputs(HERE,self.export_dir,'SLS',
                    structural_system_row=RC_DUAL_SHEAR_WALL_ROW)['values']
                state_periods=resolve_esm_state_periods(
                    height_m=height,aw_by_axis={'X':float(self.awx.get()),'Y':float(self.awy.get())},
                    factor=float(self.period_factor.get()),states=selected_states,
                    rayleigh_by_state={
                        'ULS':{'X':self.rayleigh_tx.get(),'Y':self.rayleigh_ty.get()},
                        'SLS':{'X':sls_values.get('rayleigh_tx'),'Y':sls_values.get('rayleigh_ty')},
                    })
            for axis,awvar,rayvar in [('X',self.awx,self.rayleigh_tx),('Y',self.awy,self.rayleigh_ty)]:
                adopted=self._adopted_axis_period(axis,height)
                reference=calculate_esm(rows,period_s=adopted,soil_type=self.soil.get(),zoning_factor_z=float(self.Z.get()),importance_factor_i=float(self.I.get()),limit_state='ULS',r_mu=system_basis["Rmu"],omega_u=system_basis["Omega_u"],omega_s=system_basis["Omega_s"],vs30_m_s=self.vs30.get(),n_spt_blow_30cm=self.n_spt.get(),diagnostic_reference=True)
                references[axis]=dict(period_s=adopted,stories=reference['stories'],basis='NBC ULS coefficient and floor distribution used only as a diagnostic EL reference; high-rise design requires the applicable dynamic method.',code_eligible=reference['code_eligible'],site_subsoil_status=reference['site_subsoil_status'],structural_system_basis=system_basis)
            # Only create the historical P-Delta sidecar next to an explicitly
            # selected, existing .py model. Standalone ESM calculations are
            # permitted without a model script, but never write into cwd.
            pdelta_path=validated_pdelta_sidecar_path(self.model_script.get())
            if pdelta_path is not None:
                safe_write(pdelta_path,json.dumps(references,indent=2))
            else:
                self.status.set('P-Delta sidecar skipped: select a verified existing Python model script. ESM force tables remain available.')
            H=max(float(r["height_m"]) for r in rows)
            selected=self.state.get(); states=["ULS","SLS"] if selected=="Both" else [selected]
            irr={"Regular":False,"Irregular":True,"Unknown — confirm":None}[self.irregular.get()]
            if self.include_torsion.get():
                if not self.bdim.get().strip(): raise ValueError("Enter the plan dimension b perpendicular to the selected earthquake direction.")
                bdim=float(self.bdim.get())
                if bdim<=0: raise ValueError("The perpendicular plan dimension b must be positive.")
                ecc_signs=[1,-1] if self.eccsign.get()=="Both ±" else [int(self.eccsign.get())]
            else: bdim=0.0; ecc_signs=[0]
            if self.include_torsion.get() and self.centered_case.get() and 0 not in ecc_signs:ecc_signs.append(0)
            polarities=[1,-1] if self.polarity.get()=="Both ±" else [1 if self.polarity.get().startswith("+1") else -1]
            made=[]; summaries=[]; failures=[]; self.last_runners=[]
            for state in states:
                try:
                    result=calculate_esm(rows,period_s=(state_periods[state][self.direction.get()] if state_periods else self._adopted_axis_period(self.direction.get(),H)),soil_type=self.soil.get(),zoning_factor_z=float(self.Z.get()),importance_factor_i=float(self.I.get()),limit_state=state,r_mu=system_basis["Rmu"],omega_u=system_basis["Omega_u"],omega_s=system_basis["Omega_s"],irregular=irr,location_name=self.location.get(),zoning_source=self.z_source.get(),vs30_m_s=self.vs30.get(),n_spt_blow_30cm=self.n_spt.get(),diagnostic_reference=True)
                    result["structural_system_basis"]=system_basis
                    if not result["code_eligible"]:summaries.append("ULS COMPARISON ONLY: "+result["esm_eligibility"])
                    if not result["site_subsoil_verified"]:summaries.append("Site class adopted by the user (research; Vs,30 optional): "+result["site_subsoil_status"])
                    result["period_source"]=("Separate matched "+state+" Rayleigh/empirical minimum" if state_periods else self.period_sources.get(self.direction.get(),"Directional Rayleigh/empirical calculation"))
                    result["input_provenance"]=getattr(self,"project_input_audit",{})
                    result["support_case"]=self.support_case_var.get()
                    result["seismic_mass_policy"]=self.seismic_mass_policy.get()
                    result["wall_aw_source_classification"]={
                        axis: getattr(self,'_aw_sync_evidence',{}).get(axis,{}).get(
                            'status','USER_OR_IMPORTED_UNVERIFIED') for axis in ('X','Y')}
                    from components.equivalent_static.aw_review import evaluate as _aw_review
                    result["wall_aw_code_accepted"],result["wall_aw_review"]=_aw_review(
                        float(self.awx.get()),float(self.awy.get()),H,getattr(self,"export_dir",None))
                    if self.excel_direct_reference:
                        result['excel_method_direct_reference']=self.excel_direct_reference
                        result['diagnostic_only']=True
                        result['research_only_reason']=(
                            'Explicit original Excel calculation: workbook values '
                            'used directly; physical wall area and current EDB '
                            'equivalence not yet verified.')
                        summaries.append('EXCEL METHOD DIRECT RESEARCH REFERENCE — '
                                         'not native model or code acceptance.')
                    if any(status=='PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC'
                           for status in result["wall_aw_source_classification"].values()):
                        result["diagnostic_only"]=True
                        summaries.append("OPENING PIER DIAGNOSTIC ONLY — "
                            "source continuous-through-height geometric Aw "
                            "is NOT NBC engineering acceptance.")
                    period_evidence=state_rayleigh_provenance(
                        state,self.direction.get(),
                        {"X":self.rayleigh_tx.get(),"Y":self.rayleigh_ty.get()},
                        {"X":sls_values.get("rayleigh_tx"),"Y":sls_values.get("rayleigh_ty")} if state_periods and state=="SLS" else None)
                    axis=self.direction.get()
                    ray_period=period_evidence['Rayleigh_T1_'+axis+'_s']
                    evidence_values=(sls_values if state_periods and state=='SLS' else
                                     getattr(self,'project_input_audit',{}).get('values',{}))
                    if ray_period:
                        seed=self._checked_empirical_reference(
                            evidence_values,axis,ray_period,float((self.awx if axis=='X' else self.awy).get()))
                        period_evidence['empirical_esm_reference']=seed
                        if seed is None:
                            result['period_source']='Manual Rayleigh input with unverified empirical seed'
                            result['diagnostic_only']=True
                        else:
                            result['period_source']='Empirical ESM followed by centered Rayleigh'
                    result["period_selection"]={"direction":self.direction.get(),"empirical_Aw_X_m2":self.awx.get() or None,"empirical_Aw_Y_m2":self.awy.get() or None,"empirical_multiplier":self.period_factor.get(),**period_evidence,"ETABS_or_Excel_reference_T1_X_s":self.etabs_tx.get() or None,"ETABS_or_Excel_reference_T1_Y_s":self.etabs_ty.get() or None,"ETABS_modal_metadata":self.etabs_modal_metadata,"selected_period_s":result["period_s"],"selection_rule":"NBC §5.1: adopt the lesser of 1.25 times the empirical period and the directional Rayleigh period. ETABS eigenperiod is a comparison only."}
                    for polarity in polarities:
                        for ecc_sign in ecc_signs:
                            breadth=(bdim,ecc_sign)
                            from components.inputs.project_workbooks import esm_case_output_directory
                            state_outdir=esm_case_output_directory(self.export_dir,state,self.outdir.get())
                            output_paths=write_outputs(self.path.get(),rows,result,self.direction.get(),polarity,self.include_torsion.get(),breadth,state_outdir,self.model_script.get(),self.support_case_var.get(),self.seismic_mass_policy.get())
                            made.extend(output_paths); self.last_runners.append(str(output_paths[2]))
                            summaries.append(f"{state} {self.direction.get()}{'+' if polarity>0 else '-'} E{('+' if ecc_sign>0 else '-') if self.include_torsion.get() and ecc_sign else '0'}: V={result['base_shear_kN']:.3f} kN, k={result['period_exponent_k']:.4f}")
                except Exception as state_exc:
                    failures.append(f"{state}: {state_exc}")
            if not made: raise ValueError("No case was calculated. " + " | ".join(failures))
            elapsed=time.perf_counter()-started
            saved_folders=sorted({str(Path(p).parent) for p in made})
            files=(f"{len(made)} artifacts across {len(saved_folders)} actual output folder(s): "
                   + " | ".join(saved_folders)
                   + "; Export combined Excel + ZIP for a categorized index")
            note=("\nBlocked cases: " + " | ".join(failures)) if failures else ""
            self._set_esm_operation("FINISHED",
                str(len(self.last_runners))+" ESM case scripts generated | "+
                str(len(failures))+" blocked state cases")
            self.status.set(f"Completed in {elapsed:.2f} s | Location={self.location.get()} | soil={self.soil.get()} | Z={self.Z.get()} ({self.z_source.get()})\n"+"\n".join(summaries)+note+f"\nCreated: {files}")
            try:  # keep the entered site so it need not be typed again
                from components.nbc105.project_site import read_project_site, save_project_site
                previous=read_project_site(self.export_dir) or {}
                save_project_site(self.export_dir,district=previous.get('district',''),
                    municipality=self.location.get(),ward=previous.get('ward',''),
                    z=self.Z.get(),soil=self.soil.get(),
                    importance_factor_i=self.I.get(),z_source=self.z_source.get())
            except (ImportError,OSError,ValueError):
                pass
            self.run_button.configure(state="normal" if Path(self.model_script.get()).is_file() else "disabled")
            if announce:
                self._auto_bundle_seismic_review()
                messagebox.showinfo("NBC 105 ESM calculation",f"Created {len(self.last_runners)} case runner(s) and documented force profiles.\n" + ("Blocked: "+" | ".join(failures) if failures else "Review inputs before running the exported cases.") + "\n\nUse Plots or Open output folder to inspect the results.")
            return not failures
        except Exception as exc:
            self._set_esm_operation("BLOCKED",str(exc))
            self.status.set("Blocked: "+str(exc)); messagebox.showerror("ESM calculation blocked",str(exc))
            return False

    def _cancel_generated(self):
        """Cancel the current case without killing the Tk application."""
        self._esm_cancel_requested = True
        proc = getattr(self, "_esm_active_proc", None)
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass
        self._set_esm_operation("CANCELLED",
            "Cancellation requested; active solver ending; saved evidence retained")
        self.status.set("Cancellation requested. Current case is stopping; earlier evidence is retained.")

    def _run_generated(self):
        if getattr(self, "_esm_running", False):
            return
        if not self.last_runners:
            messagebox.showerror("No generated cases", "Calculate the selected ESM case(s) first.")
            return
        if not Path(self.model_script.get()).is_file():
            messagebox.showerror("Model builder required", "Select a complete OpenSeesPy model-building script.")
            return
        if not Path(self.python_exe.get()).is_file():
            messagebox.showerror("Python required", "Select the Python executable with OpenSeesPy.")
            return
        output = Path(self.outdir.get()).resolve()
        output.mkdir(parents=True, exist_ok=True)
        scripts = [Path(p).resolve() for p in self.last_runners]
        missing = [str(p) for p in scripts if not p.is_file()]
        if missing:
            messagebox.showerror("Missing exported cases", "\n".join(missing))
            return
        # Tk variables must be captured on the GUI thread before workers start.
        # Fast I/O does not skip gravity, P-Delta, static response or acceptance gates.
        support_case_for_run = self.support_case_var.get()
        mass_policy_for_run = self.seismic_mass_policy.get()
        optional_reports_for_run = "1" if self.esm_optional_case_reports.get() else "0"
        python_executable_for_run = self.python_exe.get()
        self._esm_cancel_requested = False
        self._esm_last_batch_state = None
        self._esm_running = True
        self._esm_active_proc = None
        self._esm_case_started = None
        self._esm_active_case = None
        self._esm_active_log = None
        def heartbeat():
            if not self._esm_running:
                return
            proc = self._esm_active_proc
            if proc is not None and proc.poll() is None:
                elapsed = time.monotonic() - (self._esm_case_started or time.monotonic())
                self._set_esm_operation(
                    "RUNNING", f"PID={proc.pid} | {self._esm_active_case} | "
                    f"elapsed={elapsed:.0f} s | log={self._esm_active_log}")
            self.root.after(1000, heartbeat)
        self.root.after(1000, heartbeat)
        self.run_button.configure(state="disabled")
        self.esm_cancel_button.configure(state="normal")
        self._set_esm_operation("RUNNING", f"0/{len(scripts)} ESM cases")
        self.status.set("Starting ESM child-process batch; progress and errors saved per case.")
        import datetime
        batch_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        from components.equivalent_static.organized_exports import esm_batch_status_root
        batch_folder = esm_batch_status_root(self.export_dir, output) / batch_id
        batch_folder.mkdir(parents=True, exist_ok=False)
        state_file = batch_folder / "CASE_STATUS.json"
        def worker():
            outcomes = []
            combination_paths = {}
            batch_timer = OperationTimer(batch_folder, "ESM solver batch")
            try:
                for index, script in enumerate(scripts, 1):
                    if self._esm_cancel_requested:
                        break
                    started = time.monotonic()
                    case_name = script.stem.removeprefix(
                        "OpenSees_Direct_NBC105_ESM_Load_And_Static_Analysis_").removesuffix("_V111")
                    case_timer = OperationTimer(batch_folder, f"ESM case {case_name}")
                    log_path = batch_folder / ("GUI_Run_" + script.stem + ".log")
                    proc = None
                    runner_sha256 = None
                    timeout_seconds = 7200  # fail visibly instead of waiting forever
                    timed_out = False
                    try:
                        # Bind the current batch to the runner bytes launched.
                        # A same-named script regenerated later is not this run.
                        runner_sha256 = hashlib.sha256(script.read_bytes()).hexdigest()
                        args = [python_executable_for_run, "-u", str(script)]
                        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                               "OPENSEES_SUPPORT_CASE": support_case_for_run,
                               "OPENSEES_SEISMIC_MASS_POLICY": mass_policy_for_run,
                               "OPENSEES_ESM_OPTIONAL_OUTPUTS": optional_reports_for_run}
                        proc = subprocess.Popen(args, cwd=str(output),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", bufsize=1, env=env)
                        self._esm_active_proc = proc
                        self._esm_case_started = started
                        self._esm_active_case = f"{index}/{len(scripts)} {script.stem}"
                        self._esm_active_log = str(log_path)
                        self.root.after(0, lambda i=index, n=len(scripts), p=proc.pid:
                            self._set_esm_operation("RUNNING", f"Case {i}/{n} | PID {p}"))
                        def watch():
                            nonlocal timed_out
                            while proc.poll() is None:
                                if self._esm_cancel_requested or time.monotonic() - started > timeout_seconds:
                                    if not self._esm_cancel_requested:
                                        timed_out = True
                                    try:
                                        proc.terminate()
                                        proc.wait(timeout=10)
                                    except subprocess.TimeoutExpired:
                                        proc.kill()
                                    except OSError:
                                        pass
                                    return
                                time.sleep(0.5)
                        threading.Thread(target=watch, daemon=True).start()
                        # The log is streamed to disk: no unbounded in-memory
                        # stdout accumulation and no Tk widgets touched from worker.
                        with log_path.open("w", encoding="utf-8") as sink:
                            sink.write("COMMAND: " + repr(args) + "\nPID: " + str(proc.pid) + "\n")
                            last_flush = time.monotonic()
                            for line in proc.stdout:
                                sink.write(line)
                                now = time.monotonic()
                                if now - last_flush >= 1.0:
                                    sink.flush()  # bounded log visibility, not one disk flush per line
                                    last_flush = now
                            proc.wait()
                            sink.flush()
                            sink.write("\nRETURN CODE: " + str(proc.returncode) + "\n")
                        rc = proc.returncode
                        status = ("CANCELLED" if self._esm_cancel_requested
                                  else "TIMEOUT" if timed_out else
                                  "SUCCESS" if rc == 0 else "FAILED")
                        message = str(log_path)
                        if status=="SUCCESS":
                            try:
                                if hashlib.sha256(script.read_bytes()).hexdigest() != runner_sha256:
                                    raise ValueError("Runner script changed during execution; saved process evidence invalid.")
                                evidence=verify_generated_esm_result(script,self.export_dir)
                                from components.inputs.output_contract import atomic_json
                                evidence_path = batch_folder/("SAVED_RESULT_"+script.stem+".json")
                                atomic_json(evidence_path,evidence)
                                from components.inputs.output_contract import record_gui_analysis_outputs
                                try:
                                    case = evidence["case"]
                                    state = evidence["state"]
                                    solver_outputs = [
                                        evidence_path, log_path,
                                        script.parent / f"NBC105_ESM_OpenSees_Response_{case}.json",
                                        script.parent / f"NBC105_ESM_Support_Reactions_{case}.csv",
                                        script.parent / f"Response_Recorder_Index_{case}.json",
                                        *map(Path, evidence["recorder_files"]),
                                    ]
                                    try:
                                        if state not in combination_paths:
                                            from components.nbc105.linear_combination_schedule import write_schedule
                                            from components.ui.opensees_studio_case import load_case
                                            from components.ui.opensees_studio_inputs import linked_linear_combinations

                                            linked = load_case(self.export_dir)
                                            if linked.model_sha256 != evidence["model_sha256"]:
                                                raise ValueError("The ESM combination schedule must match the solved assembly.")
                                            calc = script.parent / f"NBC105_ESM_Calculation_{case}_V111.json"
                                            zoning = json.loads(calc.read_text(encoding="utf-8-sig"))["zoning_factor_Z"]
                                            combinations = linked_linear_combinations(
                                                linked, method="ESM", state=state, zoning=zoning)
                                            combination_paths[state] = write_schedule(batch_folder / state, combinations)
                                        solver_outputs.append(combination_paths[state])
                                    except (OSError, ValueError, KeyError, TypeError) as schedule_error:
                                        with log_path.open("a", encoding="utf-8") as sink:
                                            sink.write("\n[NBC105 COMBINATION SCHEDULE] " + str(schedule_error) + "\n")
                                    record_gui_analysis_outputs(
                                        self.export_dir, "ESM",
                                        case.replace("+", "_PLUS").replace("-", "_MINUS"),
                                        evidence["state"],
                                        model_sha256=evidence["model_sha256"],
                                        status="COMPLETED_SOLVER_ONLY",
                                        files=list(dict.fromkeys(solver_outputs)),
                                        snapshot=True,
                                    )
                                except (OSError, ValueError, TypeError) as link_error:
                                    with log_path.open("a",encoding="utf-8") as sink:
                                        sink.write("\n[STUDIO RESULT LINK] "+str(link_error)+"\n")
                            except (ValueError,OSError,KeyError,TypeError) as integrity_error:
                                status="INCOMPLETE"
                                message="Child exit 0 but saved evidence incomplete: "+str(integrity_error)
                                with log_path.open("a",encoding="utf-8") as sink:
                                    sink.write("\n[ESM_SAVED_EVIDENCE_INCOMPLETE] "+message+"\n")
                    except Exception as exc:
                        rc, status, message = -999, "FAILED", str(exc)
                    except BaseException as exc:
                        case_timer.finish("failed", error=str(exc))
                        raise
                    finally:
                        self._esm_active_proc = None
                    case_outcome = {"SUCCESS": "completed", "CANCELLED": "cancelled"}.get(status, "failed")
                    case_timer.finish(case_outcome, error=None if case_outcome == "completed" else message)
                    entry = {"case": script.name, "runner_path": str(script),
                             "runner_sha256": runner_sha256,
                             "optional_reports": "FULL_PNG_XLSX" if optional_reports_for_run == "1" else "FAST_CORE_JSON_CSV",
                             "status": status,
                             "return_code": rc, "log": str(log_path),
                             "elapsed_s": round(time.monotonic() - started, 3),
                             "error": message if status in ("FAILED","INCOMPLETE") else ""}
                    outcomes.append(entry)
                    state_file.write_text(json.dumps(outcomes, indent=2), encoding="utf-8")
                    self.root.after(0, lambda i=index, n=len(scripts), e=entry:
                        self.status.set(f"{i}/{n} | {e['case']} | {e['status']} | "
                                        f"{e['elapsed_s']} s | {e['log']}"))
                    if status in ("CANCELLED", "TIMEOUT"):
                        break
            except BaseException as exc:
                batch_timer.finish("failed", error=str(exc))
                raise
            finally:
                batch_complete = len(outcomes) == len(scripts) and all(
                    entry["status"] == "SUCCESS" for entry in outcomes)
                batch_outcome = ("completed" if batch_complete else
                                 "cancelled" if self._esm_cancel_requested else "failed")
                batch_timer.finish(batch_outcome,
                                   error=None if batch_complete else f"See {state_file.name}")
                if len(outcomes)<len(scripts):
                    missing_status=("SKIPPED_CANCELLED" if self._esm_cancel_requested
                                    else "NOT_RUN")
                    for script in scripts[len(outcomes):]:
                        outcomes.append({
                            "case":script.name,"status":missing_status,
                            "return_code":None,"log":None,"elapsed_s":0.0,
                            "error":"Not launched; batch incomplete. No solver result.",
                        })
                    state_file.write_text(
                        json.dumps(outcomes,indent=2),encoding="utf-8")
                def done():
                    self._esm_running = False
                    self._esm_active_proc = None
                    self.run_button.configure(state="normal")
                    self.esm_cancel_button.configure(state="disabled")
                    passed = sum(x["status"] == "SUCCESS" for x in outcomes)
                    completed = len(outcomes) == len(scripts) and passed == len(scripts)
                    process_state=("FINISHED" if completed else
                                   "CANCELLED" if self._esm_cancel_requested else "BLOCKED")
                    self._esm_last_batch_state=process_state
                    self._set_esm_operation(process_state,
                        f"{passed}/{len(scripts)} returned exit 0 | {state_file}")
                    self.status.set(
                        ("ESM batch cancelled; incomplete cases retained. " if
                         process_state=="CANCELLED" else "ESM batch completed. ")
                        +"Status manifest: "+str(state_file))
                    if completed:
                        self._refresh_route_comparison(output,scripts)
                    self._auto_bundle_seismic_review()
                    if completed:
                        messagebox.showinfo("ESM child processes finished",
                            f"{passed}/{len(scripts)} returned exit 0. Review engineering gates separately.\n{state_file}")
                    else:
                        messagebox.showwarning("ESM batch incomplete",
                            f"{passed}/{len(scripts)} returned exit 0. Remaining cases were not validated.\n{state_file}")
                self.root.after(0, done)
        threading.Thread(target=worker, daemon=True).start()


def main():
    """Create the Tk root, open ESMGui and run the event loop. [REF docs/source/components/equivalent_static/calculation_and_gui.py.md (software rule; no external source)]"""
    import tkinter as tk
    root=tk.Tk(); ESMGui(root); root.mainloop()
if __name__=="__main__": main()
