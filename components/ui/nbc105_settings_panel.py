"""NBC 105:2025 project settings and source-evidence viewer (read-only by default).

[REF docs/source/components/ui/nbc105_settings_panel.py.md]
This viewer never assigns ETABS/OpenSees properties or declares code acceptance.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

NBC_PDF = ("https://giwmscdnone.gov.np/media/files/"
           "NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf")
COLUMNS = ("Topic", "Item / equation", "ULS / strength", "SLS / service", "Authority", "Evidence status", "Interpretation / verification")
DISPLAY_COLUMNS = (*COLUMNS[:2], "Value / ULS when applicable", "Additional value / SLS when applicable", *COLUMNS[4:])
IS16700_PDF = "https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf"
STATUS_UNVERIFIED = "NOT VERIFIED"
STATUS_REFERENCE = "CODE REFERENCE ONLY"
STATUS_PROJECT = "PROJECT-ADOPTED; VERIFY APPLIED"
SIGNED_PDELTA_ARTIFACT = "OpenSees_IS16700_Initial_PDelta_Results.json"


def _row(topic, item, uls="", sls="", authority="", status=STATUS_REFERENCE, note=""):
    return dict(zip(COLUMNS,(topic,str(item),str(uls),str(sls),str(authority),
                             str(status),str(note))))


def _file_sha(path):
    p=Path(path)
    if not p.is_file():
        return None
    with p.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def _signed_case_reference(root):
    """Verify the saved §7.2(d) EL artifact using the same input and runtime hash as the solver."""
    from components.model.initial_pdelta import _initial_pdelta_fingerprint
    path = root/SIGNED_PDELTA_ARTIFACT
    if not path.is_file():
        return {},None
    try:
        raw=path.read_bytes()
        results=json.loads(raw.decode("utf-8-sig"))
        if not isinstance(results,dict):
            raise ValueError("Expected named signed case records")
        inputs=[root/name for name in ("OpenSees_Complete_Model_Data_V118.json",
                 "OpenSees_Complete_Model_Config_V118.json","OpenSees_Initial_PDelta_Input_V124.json")]
        bundled=root/"OpenSees_Runtime_V118"
        runtime=bundled if bundled.is_dir() else Path(__file__).resolve().parents[2]
        sources=[runtime/name for name in ("components/model/initial_pdelta.py",
                  "components/model/assembly.py","components/gravity/solver_stack.py",
                  "components/model/load_case_purpose.py")]
        expected=_initial_pdelta_fingerprint(inputs,sources,support_case="PHYSICAL_32",
                                              mass_policy="SOURCE_DISTRIBUTED",limit_state="ULS")
        verified={name:row for name,row in results.items()
                  if isinstance(row,dict) and row.get("converged") is True
                  and row.get("input_sha256")==expected and row.get("support_case")=="PHYSICAL_32"
                  and row.get("seismic_mass_policy")=="SOURCE_DISTRIBUTED" and row.get("limit_state")=="ULS"}
        return verified,{"artifact":path.name,"sha256":hashlib.sha256(raw).hexdigest(),
                         "input_sha256":expected,"verified_cases":sorted(verified)}
    except (OSError,ValueError,TypeError) as exc:
        return {},{"artifact":path.name,"issue":str(exc)}


def design_check_output_diagnostic(export_root):
    """[REF docs/source/components/ui/nbc105_settings_panel.py.md]
    Classify existing V135 folders without moving or deleting historical files.
    """
    from components.validation.design_checks import design_check_locations
    canonical,legacy=design_check_locations(export_root)
    filename="Design_Check_Report_V135.json"
    new_file,old_file=canonical/filename,legacy/filename
    modern=new_file.is_file()
    historical=old_file.is_file()
    status=("CANONICAL_REPORT_PRESENT" if modern else
            "LEGACY_REPORT_ONLY" if historical else "NO_SAVED_DESIGN_REPORT")
    if modern and historical and old_file.stat().st_mtime_ns>new_file.stat().st_mtime_ns:
        status="LEGACY_REPORT_NEWER_REVIEW_ACTIVE_LAUNCHER"
    return {
        "status":status,
        "canonical_dir":str(canonical),
        "legacy_dir":str(legacy),
        "canonical_report_exists":modern,
        "legacy_report_exists":historical,
        "canonical_report_mtime_ns":new_file.stat().st_mtime_ns if modern else None,
        "legacy_report_mtime_ns":old_file.stat().st_mtime_ns if historical else None,
        "interpretation":("Current source writes new V135 reports under 09_SOFTWARE_DIAGNOSTICS/"
                          "DESIGN_CHECKS_V135. An old legacy report does not prove the "
                          "running executable uses the new source. If the legacy report "
                          "is newly updated, pull main, restart the launcher, inspect "
                          "the runtime module path, and re-run V135. Never delete or "
                          "silently relocate the user-edited historical criteria."),
    }


def build_analysis_settings_review(export_dir):
    """[REF docs/source/components/ui/nbc105_settings_panel.py.md]
    Collect code references, adoption, runtime and actual selected-export evidence.

    Neither section flags nor JSON config values establish that a generated
    OpenSees section, ETABS setting or run has the displayed physical property.
    """
    from components.inputs.output_layout import export_root_for
    from components.model.analysis_basis import (
        NBC105_FLEXURAL_MODIFIERS, IS16700_INITIAL_PDELTA_FACTORS,
        IS16700_SLAB_MODIFIERS)
    from components.equivalent_static import legacy_code_basis as source
    root=export_root_for(export_dir)
    config_path=root/"OpenSees_Complete_Model_Config_V118.json"
    model_path=root/"OpenSees_Complete_Model_Data_V118.json"
    config={}
    config_sha=None
    model={}
    model_sha=None
    warnings=[]
    if config_path.is_file():
        try:
            raw=config_path.read_bytes()
            item=json.loads(raw.decode("utf-8-sig"))
            if not isinstance(item,dict):
                raise ValueError("Expected a JSON object")
            config=item
            config_sha=hashlib.sha256(raw).hexdigest()
        except (OSError,ValueError,TypeError) as exc:
            warnings.append("Cannot read model configuration: "+str(exc))
    else:
        warnings.append("Selected export has no OpenSees_Complete_Model_Config_V118.json")
    if not model_path.is_file():
        warnings.append("Selected export has no OpenSees_Complete_Model_Data_V118.json")
    else:
        try:
            raw=model_path.read_bytes()
            model_sha=hashlib.sha256(raw).hexdigest()
            candidate=json.loads(raw.decode("utf-8-sig"))
            if not isinstance(candidate,dict) or not config_sha or candidate.get("config_sha256")!=config_sha:
                raise ValueError("model/config identity could not be confirmed")
            model=candidate
        except (OSError,ValueError,TypeError) as exc:
            warnings.append("Cannot verify assembled gravity or mass patterns: "+str(exc))
    slab_basis=IS16700_SLAB_MODIFIERS["inertia_Ig"]
    slab_uls=float(slab_basis["strength"])
    slab_sls=float(slab_basis["serviceability"])
    for state,key,expected in (("ULS","slab_bending_factor",slab_uls),
                               ("SLS","slab_bending_factor_sls",slab_sls)):
        if key in config:
            try:
                actual=float(config[key])
                if not math.isfinite(actual):
                    raise ValueError("Nonfinite stiffness coefficient")
                if actual <= 0:
                    raise ValueError("Nonpositive stiffness coefficient")
                if abs(actual-expected)>1e-10:
                    warnings.append(
                        f"{state} conventional slab bending factor {actual:g} differs "
                        f"from adopted IS 16700 value {expected:g}; review generated section.")
            except (TypeError,ValueError,OverflowError):
                warnings.append(f"{state} slab bending factor is not a valid number")
        else:
            warnings.append(f"Missing {state} adopted slab factor {key} in selected config")
    diagnostic=design_check_output_diagnostic(root)
    if diagnostic["status"] in ("LEGACY_REPORT_ONLY","LEGACY_REPORT_NEWER_REVIEW_ACTIVE_LAUNCHER"):
        warnings.append("V135 outputs are still recorded under the legacy results path; inspect running launcher/version")
    if not root.is_dir():
        warnings.append("Selected ETABS export directory does not exist")
    code=[]
    from components.nbc105.clause_05_dynamic_characteristics import (
        RC_DUAL_SHEAR_WALL_ROW, RC_DUAL_SHEAR_WALL_SOURCE, table_5_2_system_factors)
    dual=table_5_2_system_factors(RC_DUAL_SHEAR_WALL_ROW)
    code.append(_row("Structural system","Project RC shear-wall dual system (X and Y)",
                     f"Rμ = {dual['Rmu']:g}, Ωu = {dual['Omega_u']:g}",
                     f"Rs = {dual['Rs']:g}, Ωs = {dual['Omega_s']:g}",
                     RC_DUAL_SHEAR_WALL_SOURCE,STATUS_PROJECT,
                     "Review independent moment-frame design capacity for at least 25% of design base shear under §1.3, p. 3."))
    for label,limits in NBC105_FLEXURAL_MODIFIERS.items():
        code.append(_row("Effective elastic flexural EI",label,
                         limits["ULS"],limits["SLS"],
                         "NBC 105:2025 §3.4, p. 19" if label=="steel" else
                         "NBC 105:2025 §3.4, Table 3-1, p. 19",STATUS_REFERENCE,
                         "Applies to equivalent ELASTIC stiffness; no direct multiplication of nonlinear fiber/FSAM constitutive response."))
    code.extend([
        _row("Compatibility torsion","RC beam cracked torsion J",0.10,"",
             "NBC 105:2025 §3.4",STATUS_REFERENCE,
             "10% gross torsional stiffness is recommended for compatibility torsion only; equilibrium torsion needs separate review."),
        _row("Design method","Limit State Method (LSM)","ULS","SLS",
             "NBC 105:2025 §3.5-3.7",STATUS_REFERENCE,
             "Working Stress Method combinations are excluded by the adopted workflow; retain serviceability checks."),
        _row("Parallel combinations","Gravity","1.2 DL + 1.5 LL","",
             "NBC 105:2025 §3.6.1",STATUS_REFERENCE,"Separate design combination; NOT the seismic mass source."),
        _row("Parallel combinations","Conditional action","1.2 DL + 0.5 LL + S","",
             "NBC 105:2025 §3.6.1",STATUS_REFERENCE,
             "S = 1.2 snow/static-liquid action or 1.5 earth-pressure action; verify applicability."),
        _row("Parallel combinations","Seismic","DL + λ LL ± E","",
             "NBC 105:2025 §3.6.1, pp. 19–20",STATUS_REFERENCE,"Use the applicable seismic action."),
        _row("Parallel combinations","Overturning","0.9 DL ± E","",
             "NBC 105:2025 §3.6.1, pp. 19–20",STATUS_REFERENCE,"Independent overturning case."),
        _row("Nonparallel combinations","Seismic, X / Y primary","DL + λ LL ± (Ex ± 0.3 Ey)",
             "DL + λ LL ± (Ey ± 0.3 Ex)","NBC 105:2025 §3.6.2, p. 20",STATUS_REFERENCE,
             "Include both primary axes and sign permutations where the nonparallel rule applies."),
        _row("Nonparallel combinations","Overturning, X / Y primary","0.9 DL ± (Ex ± 0.3 Ey)",
             "0.9 DL ± (Ey ± 0.3 Ex)","NBC 105:2025 §3.6.2, p. 20",STATUS_REFERENCE,
             "Include both primary axes and sign permutations."),
        _row("Vertical seismic combination","Where vertical action applies","(1.1 + 2Z/3) DL + λ LL ± E","",
             "NBC 105:2025 §3.6.3, Eq. 3.6(3), p. 21",STATUS_REFERENCE,"Review applicability under §4.3."),
        _row("Load-combination λ","Storage / other occupancies","0.60","0.30",
             "NBC 105:2025 §3.6.1",STATUS_REFERENCE,
             "Combination λ is separate from factored mass and from gravity preload."),
        _row("Seismic weight Wi","Dead + occupancy-weighted live","Storage 0.60","Other 0.30; roof 0",
             "NBC 105:2025 §5.2, Table 5-1",STATUS_REFERENCE,
             "Mass source is not a 1.2DL+1.5LL gravity combination. Compute m=Wi/g."),
        _row("Period (§5.1.1)","Rayleigh T_R","2π sqrt[Σ(Wi di²)/(g Σ(Fi di))]","X/Y separate",
             "NBC 105:2025 §5.1.1",STATUS_REFERENCE,
             "Use elastic center-of-mass translation ignoring torsion for each direction; validate weights/forces/displacements."),
        _row("Period (§5.1.2)","RC wall empirical","T_emp=0.075 H^(3/4)/sqrt(Aw)","Aw=Σ Awi[0.2+(Lwi/H)²]",
             "NBC 105:2025 §5.1.2",STATUS_REFERENCE,
             "First-story effective wall sections; Lwi/H <= 0.9. Openings require justified pier segmentation and original Excel provenance."),
        _row("Design period (§5.1.3)","Adopt X and Y","min[T_R,1.25 T_emp]","separate X/Y",
             "NBC 105:2025 §5.1.3",STATUS_REFERENCE,
             "Do not confuse empirical/adopted Rayleigh period with eigenperiod or number of modes."),
        _row("ESM coefficient and shear","V=Cd(T1)W","ULS Cd(T)","SLS Cd(T)",
             "NBC 105:2025 §§6.1-6.2",STATUS_REFERENCE,"Verify soil/site/spectrum parameters and accepted source W."),
        _row("Storey force","Fi=V Wi hi^k/Σ(Wj hj^k)","k=1 for T<=0.5s","k=2 for T>=2.5s",
             "NBC 105:2025 §6.3",STATUS_REFERENCE,
             "Use interpolation for intermediate T, applied story-level forces and required eccentricities."),
        _row("Drift","Design horizontal deflection","Rμ × elastic (ESM applicable kd)","elastic",
             "NBC 105:2025 §§5.5, 6.5, 9.3.3",STATUS_REFERENCE,
             "ULS drift limit 0.025; SLS 0.006. Do not multiply MRSM displacements by a force-only scale."),
        _row("Lateral load / P-Delta","Geometric second-order action","P-Delta required","same reviewed model basis",
             "NBC 105:2025 §§8.1.1.3, 9.3.1.3",STATUS_REFERENCE,
             "Independent P-Delta readiness evidence required before using transient results."),
    ])
    project=[
        _row("REQUIRED project adoption","Conventional beam-supported RC slab EI",
             f"{slab_uls:g} Ig",f"{slab_sls:g} Ig",
             "IS 16700:2023 Table 5 (PROJECT ADOPTION)",
             STATUS_PROJECT,"Not NBC flat-slab 0.25/0.50. Keep membrane area, slab physical thickness, weight and mass separately. Verify generated OpenSees section AND ETABS modifiers."),
        _row("REQUIRED project gate","Signed initial P-Delta EL/WL",
             f'{IS16700_INITIAL_PDELTA_FACTORS["DL"]:g} DL + '
             f'{IS16700_INITIAL_PDELTA_FACTORS["IL"]:g} IL ± '
             f'{IS16700_INITIAL_PDELTA_FACTORS["EL_or_WL"]:g} EL/WL',
             "X+/X−, Y+/Y−",
             "IS 16700:2023 §7.2(d) (PROJECT ADOPTION)",
             STATUS_PROJECT,"Must converge and retain audit evidence; distinct from sustained NLTHA preload and NBC §3.6 combinations."),
        _row("Supplementary stability screen","Initial P-Delta θ",
             "Pi Δi / (Vi h(i-1) R)","review θ<=0.20",
             "IS 16700:2023 §7.3.10 (SUPPLEMENTARY)",
             STATUS_UNVERIFIED,"Use clause interpretation and correct P-Delta load combinations; no θ can be inferred from a diagram."),
        _row("Existing project input","Current slab ULS bending factor",
             config.get("slab_bending_factor","MISSING"),
             config.get("slab_bending_factor_sls","MISSING"),
             "OpenSees_Complete_Model_Config_V118.json",STATUS_UNVERIFIED,
             "Saved configuration is not evidence that the produced shell plate section applied each factor."),
        _row("Existing project input","Current slab source",
             config.get("slab_stiffness_source","MISSING"),"",
             "Selected export config",STATUS_UNVERIFIED,
             "Use project-adopted IS Table 5 for beam-supported conventional slab, and verify native implementation."),
        _row("Existing project input","Gravity load factors",
             json.dumps(config.get("gravity_factors","MISSING"),ensure_ascii=False),"",
             "Selected export config",STATUS_UNVERIFIED,
             "Gravity preload is not automatically equal to seismic mass; check double self-weight and occupancy."),
        _row("Seismic inertia","Actual mass center and torsional Jm","NOT COMPUTED","NOT COMPUTED",
             "Model node/element/mass extraction",STATUS_UNVERIFIED,
             "Asymmetric/open plan needs actual mass-weighted inertia; rectangular-floor Jm cannot be assumed."),
        _row("Elastic wall model","Wall in-plane effective stiffness","NOT VERIFIED","NOT VERIFIED",
             "NBC Table 3-1 / native element audit",STATUS_UNVERIFIED,
             "Source gross ShellMITC4 stiffness must be reconciled against ETABS effective flexural wall model."),
        _row("Material/model gate","FSAM wall, FVD/BRB and reinforcement","NOT VERIFIED","NOT VERIFIED",
             "Project-specific nonlinear calibration",STATUS_UNVERIFIED,
             "Do not treat literature examples or nominal properties as calibrated capacities."),
        _row("Foundation gravity","32/76/97 support reactions","NOT VERIFIED","NOT VERIFIED",
             "ETABS/OpenSees independent comparison",STATUS_UNVERIFIED,
             "Do not infer foundation agreement from matching global gravity summation."),
        _row("Slab mesh","MESH_04/08/16 independent gravity recovery","NOT VERIFIED","NOT VERIFIED",
             "Separate source snapshots / solver force recovery",STATUS_UNVERIFIED,
             "A generated workbook alone does not establish convergence or actual transferred forces."),
    ]
    general=[
        _row("Numerical mechanics","Linear eigenproblem","(K−ω² M)φ=0","T=2π/ω",
             "General structural dynamics, NOT NBC equation",STATUS_REFERENCE,
             "Verify eigenmode shapes and X/Y/Rz modal participation; mode 1 need not be an X translation."),
        _row("Material mechanics","Isotropic shear modulus","G=E/[2(1+ν)]","A=bh",
             "General elasticity, NOT NBC equation",STATUS_REFERENCE,
             "Validate local axes for Iy and Iz; torsion uses Saint-Venant J, not Iy+Iz."),
        _row("Rayleigh damping","C=a0M+a1K","ζ(ω)=a0/(2ω)+a1ω/2","Elastic TH: ≤5% linear viscous damping",
             "NBC 105:2025 §8.1.1.5, p. 42 / OpenSees Rayleigh command",STATUS_REFERENCE,
             "Check actual modal damping at all relevant frequencies and nonlinear stiffness choice."),
        _row("Unit check","Ec=4700 sqrt(fc')","NOT NBC 105","source-dependent",
             "Material standard / ETABS source",STATUS_UNVERIFIED,
             "Do not use an unverified Ec equation as if it came from NBC 105."),
        _row("Gravity equilibrium","ΣR=ΣP","six-component reactions","per-load-pattern",
             "General mechanics, NOT NBC equation",STATUS_REFERENCE,
             "Check local forces, physical supports, signs and beam/slab/wall load transfer."),
        _row("Solver preset","Constraint/numberer/system",
             source.OPENSEES_ANALYSIS_STACK["constraints"],
             source.OPENSEES_ANALYSIS_STACK["system"],
             "OpenSees recommended configuration (not NBC)",STATUS_UNVERIFIED,
             "Display-only; actual generated runner, MPC choice and solver must be inspected."),
        _row("Solver preset","Static and transient nonlinear algorithms",
             source.OPENSEES_ANALYSIS_STACK["nonlinear_static"]["algorithm"],
             source.OPENSEES_ANALYSIS_STACK["nonlinear_transient"]["algorithm"],
             "OpenSees implementation reference",STATUS_UNVERIFIED,
             "Alternative algorithms are diagnostics, not repairs for unstable materials or constraints."),
    ]
    mass=[]
    mass_spec=source.EARTHQUAKE_MASS_SOURCE
    for key,description in (
        ("dead_load_factor","Dead weight"),
        ("storage_live_factor","Storage occupancy live weight"),
        ("other_live_factor","Other occupancy live weight"),
        ("roof_live_factor","Roof live weight"),
    ):
        mass.append(_row("NBC seismic mass",description,
                         mass_spec[key],"",
                         "NBC 105:2025 §5.2, Table 5-1",STATUS_REFERENCE,
                         "Mass factor; NOT a gravity DL/LL combination. Confirm assigned physical story weight and m=W/g."))
    for key in ("dead_pattern_names","storage_pattern_names",
                "other_live_pattern_names","roof_live_pattern_names"):
        mass.append(_row("ETABS pattern configuration",key,
                         ", ".join(mass_spec[key]),"",
                         "Configurable pattern-name defaults",STATUS_UNVERIFIED,
                         "Verify these pattern aliases against the selected EDB export; a missing assignment must not silently become zero mass."))
    mass.append(_row("Gravity vs mass","Configured gravity preload factors",
                     json.dumps(config.get("gravity_factors","MISSING"),ensure_ascii=False),"",
                     "Selected export config",STATUS_UNVERIFIED,
                     "An AS_CONFIGURED 0.3 LL gravity factor is NOT automatically the NBC mass source nor the NBC §3.6 strength combination."))
    from components.model.load_case_purpose import (
        SEISMIC_FACTORS, classify_load_pattern, require_nbc_seismic_basis)
    loads=[]
    try:
        if model and not model.get("unfactored_patterns"):
            raise ValueError("Selected assembled model has no unfactored source load vectors")
        for name,vectors in sorted(model.get("unfactored_patterns",{}).items()):
            vertical=-math.fsum(v[2] for v in vectors.values())
            if not math.isfinite(vertical):
                raise ValueError(f"Nonfinite unfactored load for {name}")
            gf=config.get("gravity_factors",{}).get(name)
            mf=config.get("mass_factors",{}).get(name)
            category=classify_load_pattern(name,explicit_category=config.get("seismic_load_categories",{}).get(name))
            loads.append(dict(pattern=name,category=category,full_unfactored_kN=vertical,
                              preload_factor=gf,seismic_mass_factor=mf))
        for r in loads:
            mass.append(_row("Actual assembled pattern",r["pattern"],r["full_unfactored_kN"],r["category"],
                             "Selected unfactored Fz ledger","ASSEMBLED SOURCE",
                             f"Downward kN. Preload factor {r['preload_factor']!r}, mass factor {r['seismic_mass_factor']!r}."))
        if loads:
            total=math.fsum(row["full_unfactored_kN"] for row in loads)
            classified=all(row["category"] in SEISMIC_FACTORS for row in loads)
            mass.append(_row("Gravity case","Full unfactored gravity (kN)",total,"",
                             "Selected unfactored Fz ledger","ASSEMBLED SOURCE",
                             "1.0D + 1.0L across classified patterns." if classified else
                             "Includes unclassified patterns. Confirm dead and live categories before comparing."))
            checked=require_nbc_seismic_basis(model,config)
            mass.append(_row("Seismic case","Preload and unscreened seismic weight (kN)",
                             model["total_downward_load_kN"],checked["seismic_weight_including_fixed_nodes_kN"],
                             "NBC §5.2 Table 5-1, p. 30","ASSEMBLED LEDGER VERIFIED",
                             "First value is preload. Second is source weight before support screening."))
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError) as exc:
        warnings.append("Assembled gravity or seismic basis requires review: "+str(exc))
    mass.append(_row("Torsional mass","Asymmetric floor rotational inertia Jm",
                     "SOURCE MESH REQUIRED","",
                     "Element/node mass coordinates",STATUS_UNVERIFIED,
                     "Compute from actual floor masses and coordinates; do not assume a uniformly filled rectangular diaphragm."))

    pdelta_results,pdelta_evidence=_signed_case_reference(root)
    for direction in ("X","Y"):
        for sign in ("PLUS","MINUS"):
            name="PD_INIT_EL_"+direction+"_"+sign
            observed=pdelta_results.get(name)
            if isinstance(observed,dict):
                details=json.dumps(observed,ensure_ascii=False)
                status=("INPUT FINGERPRINT MATCHED; DIAGNOSTIC EL" if
                        observed.get("converged") is True and
                        (observed.get("result_file") or observed.get("result_note"))
                        else STATUS_UNVERIFIED)
            else:
                details="NO SAVED CASE RECORD"
                status=STATUS_UNVERIFIED
            if status==STATUS_UNVERIFIED:
                warnings.append(
                    name+" signed initial P-Delta evidence absent or incomplete "
                    "in the selected export; inspect independent case evidence.")
            project.append(_row("Mandatory signed P-Delta",name,details,"",
                                "Project IS 16700:2023 §7.2(d)",status,
                                "A saved convergence flag is not a substitute for native solver logs and state-transfer validation."))

    audit_rows=[]
    if config_path.is_file():
        try:
            from components.validation.settings_audit import audit
            saved_audit=audit(root)
            for entry in saved_audit.get("rows",[]):
                val=entry.get("value")
                audit_rows.append(_row("Selected-export audit",
                    entry.get("item","unnamed"),
                    json.dumps(val,ensure_ascii=False) if isinstance(val,(dict,list)) else str(val),
                    "", "components/validation/settings_audit.py",
                    entry.get("status",STATUS_UNVERIFIED),
                    entry.get("basis","")))
        except (OSError,ValueError,TypeError,KeyError) as exc:
            warnings.append("Current exported settings audit unavailable: "+str(exc))
    if not audit_rows:
        audit_rows.append(_row("Selected-export audit","NO CURRENT SETTINGS AUDIT",
                               "NOT EVALUATED","", "Selected model config",
                               STATUS_UNVERIFIED,
                               "Provide valid OpenSees_Complete_Model_Config_V118.json before reviewing actual project assignments."))

    source_rows=[
        _row("Runtime","Viewer module source path",__file__,"",
             "Loaded Python source","RUNTIME PATH ONLY",
             "Use this path to identify stale installed copies; restart after a git pull."),
        _row("Runtime","Source basis implementation",str(Path(source.__file__).resolve()),"",
             "Imported code basis","RUNTIME PATH ONLY","Not an ETABS source model approval."),
        _row("Selected export","Source root",str(root),"",
             "Selected export path","RUNTIME PATH ONLY","Files are not uploaded; all diagnostics remain local."),
        _row("Selected export","Model config SHA256",config_sha or "MISSING","",
             "Source JSON SHA256",STATUS_UNVERIFIED,"Hash identifies bytes, not ETABS physical equivalence."),
        _row("Selected export","Serialized model SHA256",model_sha or "MISSING","",
             "Source JSON SHA256",STATUS_UNVERIFIED,"Do not infer native structural validity from this checksum."),
        _row("V135 output","Preferred new directory",diagnostic["canonical_dir"],"",
             "Current main implementation","RUNTIME PATH ONLY",
             "V135 should write new reports here; legacy edited criteria are read-only fallback."),
        _row("V135 output","Historical directory",diagnostic["legacy_dir"],"",
             "Historical compatibility","RUNTIME PATH ONLY",
             "Do not delete or overwrite historical user-edited criteria."),
        _row("V135 output","Observed report placement",diagnostic["status"],"",
             "Read-only filesystem check",STATUS_UNVERIFIED,diagnostic["interpretation"]),
    ]
    tabs={
        "Review & project":project,
        "NBC code & combinations":code,
        "Mass source & patterns":mass,
        "Current model audit":audit_rows,
        "Mechanics & solver":general,
        "Runtime & folders":source_rows,
    }
    return {"schema":"NBC105_ANALYSIS_SETTINGS_REVIEW_V12",
            "basis":"CODE_REFERENCE_AND_PROJECT_ADOPTION_NOT_ENGINEERING_CERTIFICATE",
            "code_pdf":NBC_PDF,
            "selected_export":str(root),
            "selected_config_exists":config_path.is_file(),
            "selected_model_exists":model_path.is_file(),
            "v135_output_diagnostic":diagnostic,
            "model_config_sha256":config_sha,
            "assembled_model_sha256":model_sha,
            "assembled_pattern_values":loads,
            "signed_pdelta_evidence":pdelta_evidence,
            "references":[
                ("NBC 105:2025", "§3.4 and Table 3-1, p. 19", NBC_PDF+"#page=42"),
                ("NBC 105:2025", "§3.6 and Eqs. 3.6(1)–(3), pp. 19–21", NBC_PDF+"#page=42"),
                ("NBC 105:2025", "§5.2 Table 5-1, p. 30", NBC_PDF+"#page=53"),
                ("NBC 105:2025", "§8.1.1 and §9.3.1, pp. 42 and 45", NBC_PDF+"#page=65"),
                ("IS 16700:2023, adopted base text", "§7.2(d) and Table 5, p. 7", IS16700_PDF+"#page=9"),
                ("IS 16700:2023, adopted base text", "§7.3.10, p. 8", IS16700_PDF+"#page=10"),
                ("Kolozvari, Lopez and Massone (2023)", "Engineering Structures 294, article 116700",
                 "https://doi.org/10.1016/j.engstruct.2023.116700"),
                ("Run parameter literature registry", "LITERATURE/Components/VERIFIED_SOURCE_VALUES.md",
                 "https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/LITERATURE/Components/VERIFIED_SOURCE_VALUES.md"),
            ],
            "warnings":warnings,
            "tables":tabs}


def export_analysis_settings_review(report, *, include_zip=False, output_root=None):
    """[REF docs/source/components/ui/nbc105_settings_panel.py.md]
    Publish local JSON and Excel in the canonical stage, with an optional review ZIP.
    """
    from components.inputs.output_layout import export_root_for
    from components.inputs.output_contract import atomic_json,style_workbook
    from openpyxl import Workbook
    root=export_root_for(report["selected_export"])
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    destination=Path(output_root) if output_root is not None else root
    parent=destination/"09_SOFTWARE_DIAGNOSTICS"/"ANALYSIS_SETTINGS"
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run=parent/"RUNS"/stamp
    jsonfile=run/"JSON"/"NBC105_Settings_Reference.json"
    xlsxfile=run/"EXCEL"/"NBC105_Settings_Reference.xlsx"
    local=dict(report,created_utc=datetime.now(timezone.utc).isoformat())
    atomic_json(jsonfile,local)
    wb=Workbook()
    readme=wb.active
    readme.title="Read first"
    readme.append(("Item","Description"))
    for field,description in [
        ("Scope","Code reference and project-selected settings; NOT a compliance certificate"),
        ("Export",report["selected_export"]),
        ("NBC source",report["code_pdf"]),
        ("V135 placement",report["v135_output_diagnostic"]["status"]),
        ("Warning count",str(len(report["warnings"]))),
    ]:
        readme.append((field,description))
    for tab,rows in report["tables"].items():
        name=tab[:31]
        ws=wb.create_sheet(name)
        ws.append(DISPLAY_COLUMNS)
        for item in rows:
            ws.append(tuple(item[col] for col in COLUMNS))
            for cell in ws[ws.max_row]:
                # Display equations and source-provided text as literals.
                if cell.data_type=="f":
                    cell.data_type="s"
    if report.get("assembled_pattern_values"):
        ws=wb.create_sheet("Assembled patterns")
        keys=tuple(report["assembled_pattern_values"][0])
        ws.append(keys)
        for row in report["assembled_pattern_values"]:
            ws.append(tuple(row[k] for k in keys))
            ws.cell(ws.max_row,1).data_type="s"
    ws=wb.create_sheet("Warnings")
    ws.append(("Warning","Evidence needed"))
    for warning in report["warnings"]:
        ws.append((warning,"Verify latest launcher and source export"))
    ws=wb.create_sheet("References")
    ws.append(("Authority","Printed locator","Source URL"))
    for citation in report.get("references",()):
        ws.append(citation)
        ws.cell(ws.max_row,3).hyperlink=citation[2]
    style_workbook(wb)
    xlsxfile.parent.mkdir(parents=True,exist_ok=True)
    from components.gravity.workbook_publishing import publish_workbook
    publish_workbook(wb,xlsxfile)
    wb.close()
    if include_zip:
        from components.inputs.evidence_archive import publish_case_evidence_zip
        from components.shared.file_hashing import sha256_file
        entries=[("09_SOFTWARE_DIAGNOSTICS/ANALYSIS_SETTINGS/JSON/"+jsonfile.name,jsonfile),
                 ("09_SOFTWARE_DIAGNOSTICS/ANALYSIS_SETTINGS/EXCEL/"+xlsxfile.name,xlsxfile)]
        expected={name:sha256_file(path) for name,path in entries}
        evidence=report.get("signed_pdelta_evidence") or {}
        if evidence.get("verified_cases"):
            if evidence["artifact"]!=SIGNED_PDELTA_ARTIFACT:
                raise ValueError("Unexpected signed P-Delta evidence filename")
            name="09_SOFTWARE_DIAGNOSTICS/ANALYSIS_SETTINGS/VERIFIED_INPUTS/"+SIGNED_PDELTA_ARTIFACT
            entries.append((name,root/SIGNED_PDELTA_ARTIFACT))
            expected[name]=evidence["sha256"]
        archive=publish_case_evidence_zip(parent,filename=f"NBC105_Settings_{stamp}.zip",
                    files=entries, expected_sha256=expected,overwrite=False,
                    status="SETTINGS_REFERENCE_REVIEW_ONLY")
        return jsonfile,xlsxfile,archive
    return jsonfile,xlsxfile


def launch(parent,export_dir):
    """[REF docs/source/components/ui/nbc105_settings_panel.py.md]
    Readable, tabbed, searchable reference UI with selected-row details.
    """
    import tkinter as tk
    from tkinter import ttk,messagebox
    from tkinter.scrolledtext import ScrolledText

    win=tk.Toplevel(parent)
    win.title("NBC 105:2025 | code, project adoption, source + output review")
    win.geometry("1330x840")
    win.minsize(940,620)
    win.transient(parent)
    frame=ttk.Frame(win,padding=12)
    frame.pack(fill="both",expand=True)
    ttk.Label(frame,text="NBC 105:2025 ANALYSIS BASIS & CURRENT MODEL EVIDENCE",
              font=("Segoe UI",15,"bold")).pack(anchor="w")
    ttk.Label(frame,text=("Code requirements, project-adopted IS provisions, numerical "
                         "mechanics and current export evidence are shown separately. "
                         "This window does not assign stiffness or execute solvers."),
              wraplength=1150).pack(anchor="w",pady=(3,8))
    export_var=tk.StringVar(value=str(export_dir))
    row=ttk.Frame(frame)
    row.pack(fill="x")
    ttk.Label(row,text="Export case:").pack(side="left")
    ttk.Entry(row,textvariable=export_var).pack(side="left",fill="x",expand=True,padx=6)
    state=tk.StringVar()
    ttk.Label(frame,textvariable=state,wraplength=1200,foreground="#875014").pack(fill="x",pady=5)
    bar=ttk.Frame(frame);bar.pack(fill="x",pady=4)
    ttk.Label(bar,text="Find within selected tab:").pack(side="left")
    query=tk.StringVar()
    ttk.Entry(bar,textvariable=query,width=36).pack(side="left",padx=(6,12))
    book=ttk.Notebook(frame)
    book.pack(fill="both",expand=True)
    detail=ScrolledText(frame,height=6,wrap="word",font=("Consolas",9))
    detail.pack(fill="x",pady=(7,4))
    detail.configure(state="disabled")
    references = ttk.Frame(frame)
    references.pack(fill="x", pady=(0, 4))
    toolrow=ttk.Frame(frame);toolrow.pack(fill="x")
    report_holder={"report":None,"tables":[]}

    def show_details(item):
        detail.configure(state="normal")
        detail.delete("1.0","end")
        for k in COLUMNS:
            detail.insert("end",k+": "+str(item.get(k,""))+"\n")
        detail.configure(state="disabled")

    def paint():
        report=report_holder["report"]
        for t in book.tabs():
            book.forget(t)
        report_holder["tables"]=[]
        for name,items in report["tables"].items():
            tab=ttk.Frame(book)
            book.add(tab,text=name)
            tab.columnconfigure(0,weight=1)
            tab.rowconfigure(0,weight=1)
            tree=ttk.Treeview(tab,columns=COLUMNS,show="headings",selectmode="browse")
            for col,width in zip(COLUMNS,(160,290,220,220,245,205,430)):
                tree.heading(col,text=DISPLAY_COLUMNS[COLUMNS.index(col)])
                tree.column(col,width=width,minwidth=100,stretch=False)
            ys=ttk.Scrollbar(tab,orient="vertical",command=tree.yview)
            xs=ttk.Scrollbar(tab,orient="horizontal",command=tree.xview)
            tree.configure(xscrollcommand=xs.set,yscrollcommand=ys.set)
            tree.grid(row=0,column=0,sticky="nsew")
            ys.grid(row=0,column=1,sticky="ns")
            xs.grid(row=1,column=0,sticky="ew")
            report_holder["tables"].append((name,tree,items))
            def on_select(event,tree=tree,items=items):
                selected=tree.selection()
                if not selected:return
                idx=int(selected[0])
                show_details(items[idx])
            tree.bind("<<TreeviewSelect>>",on_select)
        filter_rows()

    def filter_rows(*unused):
        selected=book.select()
        for name,tree,items in report_holder["tables"]:
            if selected and str(tree.master)!=str(book.nametowidget(selected)):
                continue
            tree.delete(*tree.get_children())
            needle=query.get().strip().casefold()
            for i,item in enumerate(items):
                if needle and needle not in " ".join(str(x) for x in item.values()).casefold():
                    continue
                tree.insert("","end",iid=str(i),values=tuple(item.get(c,"") for c in COLUMNS))

    def refresh():
        try:
            report=build_analysis_settings_review(export_var.get())
            report_holder["report"]=report
            diagnostic=report["v135_output_diagnostic"]
            state.set("Selected-model evidence: "
                      +("model JSON found" if report["selected_model_exists"] else "model JSON MISSING")
                      +" | V135: "+diagnostic["status"]
                      +" | outstanding input/runtime warnings: "+str(len(report["warnings"])))
            paint()
        except Exception as exc:
            messagebox.showerror("Analysis settings reference",str(exc),parent=win)

    def export():
        if report_holder["report"] is None:
            return
        try:
            paths=export_analysis_settings_review(report_holder["report"],include_zip=True)
            messagebox.showinfo("Local reference evidence",
                "Saved in canonical 09_SOFTWARE_DIAGNOSTICS/ANALYSIS_SETTINGS:\n"
                +"\n".join(map(str,paths)),parent=win)
        except Exception as exc:
            messagebox.showerror("Could not export settings evidence",str(exc),parent=win)

    def copy_selected():
        txt=detail.get("1.0","end").strip()
        if txt:
            win.clipboard_clear()
            win.clipboard_append(txt)

    def open_clause_calculator():
        """Open local, isolated NBC clauses 1–10 calculation interface."""
        from components.nbc105.dispatch import (
            available_operations, run_operation,
            available_annex_operations, run_annex_operation,
            operation_input_spec, annex_operation_input_spec)
        from components.nbc105.project_prefill import (
            build_project_context, prefill_template, null_required,
            missing_value_help)
        from components.nbc105.project_site import (
            read_project_site, save_project_site, SOIL_TYPES)
        all_ops=available_operations()
        all_ops.update(available_annex_operations())
        dialog=tk.Toplevel(win)
        dialog.title("NBC 105:2025 | clauses 1–10 and Annexes A/B")
        dialog.geometry("860x720")
        dialog.transient(win)
        box=ttk.Frame(dialog,padding=12)
        box.pack(fill="both",expand=True)
        ttk.Label(box,text="NBC clauses 1–10 + Annex A/B | reference rules, NOT engineering acceptance",
                  font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Label(box,text=("Select a clause and exported operation, enter JSON named parameters, "
                           "and evaluate a code calculation. This tool never changes ETABS/OpenSees "
                           "or marks structural compliance as passed."),
                  wraplength=790).pack(anchor="w")
        picker=ttk.Frame(box)
        picker.pack(fill="x",pady=9)
        ttk.Label(picker,text="Clause").pack(side="left")
        clause_var=tk.StringVar(value="10")
        clause_box=ttk.Combobox(picker,textvariable=clause_var,
                                 values=[str(i) for i in range(1,11)]+["A","B"],
                                 state="readonly",width=6)
        clause_box.pack(side="left",padx=(6,20))
        ttk.Label(picker,text="Operation").pack(side="left")
        operation_var=tk.StringVar()
        op_box=ttk.Combobox(picker,textvariable=operation_var,
                            state="readonly",width=53)
        op_box.pack(side="left",fill="x",expand=True,padx=(6,0))
        ttk.Label(box,text="Input JSON (named parameters; replace required null placeholders)").pack(anchor="w")
        payload=ScrolledText(box,height=7,wrap="none",font=("Consolas",10))
        payload.pack(fill="x",pady=(3,8))
        ttk.Label(box,text="Result (local calculation only)").pack(anchor="w")
        output=ScrolledText(box,height=11,wrap="word",font=("Consolas",10))
        output.pack(fill="both",expand=True,pady=(3,8))
        output.configure(state="disabled")
        status_var=tk.StringVar(value="Code calculation only; native ETABS acceptance remains open.")
        ttk.Label(box,textvariable=status_var,wraplength=790).pack(anchor="w")
        controls=ttk.Frame(box)
        controls.pack(fill="x",pady=8)
        # Preserve user-entered inputs when switching between clause operations.
        # Show the complete callable signature rather than a misleading empty {}.
        entry_cache={}
        active_key=[None]
        def selected_key():
            selection=clause_var.get()
            return (int(selection) if selection.isdigit() else selection,
                    operation_var.get())

        def schema_for_selected():
            clause,operation=selected_key()
            return (operation_input_spec(clause,operation)
                    if isinstance(clause,int) else
                    annex_operation_input_spec(clause,operation))

        context_holder={"context":None,"note":""}

        def project_context(reload=False):
            """Story-ledger values from the chosen output folder, read once."""
            if context_holder["context"] is None or reload:
                try:
                    folder=export_var.get().strip()
                    found=build_project_context(folder) if folder else {}
                except Exception as exc:
                    found={}
                    context_holder["note"]="Output folder could not be read: "+str(exc)
                else:
                    context_holder["note"]=("" if found else
                        "No story ledger found under the output folder, so numeric "
                        "project values stay null until you enter them.")
                context_holder["context"]=found
            return context_holder["context"]

        def show_result(text):
            output.configure(state="normal")
            output.delete("1.0","end")
            output.insert("1.0",text)
            output.configure(state="disabled")

        def load_operation_template(*unused):
            key=selected_key()
            if active_key[0] is not None:
                entry_cache[active_key[0]]=payload.get("1.0","end").strip()
            # A result belongs to the operation that produced it.
            show_result("Result appears here after Calculate. null = a required "
                        "project value that this tool will not guess.")
            if not key[1]:
                return
            spec=schema_for_selected()
            filled,provenance,unresolved=prefill_template(
                spec["template"],project_context())
            template=json.dumps(filled,indent=2,allow_nan=False)
            payload.delete("1.0","end")
            payload.insert("1.0",entry_cache.get(key,template))
            active_key[0]=key
            required=", ".join(spec["required"]) or "(none)"
            optional=", ".join(spec["optional"]) or "(none)"
            lines=["Required: "+required+" | optional: "+optional+"."]
            if provenance:
                lines.append("Prefilled from output folder: "+
                             ", ".join(p.split(" <- ")[0] for p in provenance)+".")
            still=[n for n in unresolved if n in spec["required"]]
            if still:
                lines.append("Still null, enter your value:")
                lines.extend("  "+h for h in missing_value_help(still))
            elif context_holder["note"] and spec["required"]:
                lines.append(context_holder["note"])
            status_var.set("\n".join(lines))

        def refresh_operations(*unused):
            if active_key[0] is not None:
                entry_cache[active_key[0]]=payload.get("1.0","end").strip()
                active_key[0]=None
            selection=clause_var.get()
            key=int(selection) if selection.isdigit() else selection
            names=all_ops.get(key,[])
            op_box.configure(values=names)
            operation_var.set("component_amplification_factor"
                if "component_amplification_factor" in names else
                names[0] if names else "")
            load_operation_template()
        def evaluate():
            try:
                arguments=json.loads(payload.get("1.0","end").strip())
                selection=clause_var.get()
                spec=schema_for_selected()
                gaps=null_required(arguments,spec)
                if gaps:
                    raise ValueError("these required values are still null:\n  "+
                                     "\n  ".join(missing_value_help(gaps)))
                result=(run_operation(int(selection),operation_var.get(),arguments)
                        if selection.isdigit() else
                        run_annex_operation(selection,operation_var.get(),arguments))
                text=json.dumps(result,indent=2,allow_nan=False)
                status_var.set(result["status"])
            except Exception as exc:
                text=("BLOCKED ("+clause_var.get()+" / "+operation_var.get()+"): "+str(exc))
                status_var.set("Invalid/incomplete input; no result approved.")
            show_result(text)
        def show_source_coverage():
            """Read-only subsection index, clearly separate from engineering approval."""
            from components.nbc105.compliance_coverage import (
                read_source_index, audit_source_index)
            records=read_source_index()
            audit=audit_source_index(records)
            viewer=tk.Toplevel(dialog)
            viewer.title("NBC 105:2025 | source coverage and pending engineering evidence")
            viewer.geometry("1120x640")
            shell=ttk.Frame(viewer,padding=10)
            shell.pack(fill="both",expand=True)
            info=("Indexed source headings: "+str(audit["total_indexed_sections"])+
                  " | 10 clauses + Annex A/B/C | Certification: "+
                  audit["approval"]+
                  " | Source index does not enumerate every normative sentence")
            ttk.Label(shell,text=info,wraplength=1050).pack(anchor="w",pady=(0,8))
            container=ttk.Frame(shell)
            container.pack(fill="both",expand=True)
            cols=("Section","Group","Page","Source review","Approval","Heading")
            tree=ttk.Treeview(container,columns=cols,show="headings")
            widths=(115,75,65,285,185,420)
            for name,width in zip(cols,widths):
                tree.heading(name,text=name)
                tree.column(name,width=width,minwidth=55,stretch=name=="Heading")
            for entry in records:
                tree.insert("","end",values=(
                    entry["id"],entry["group"],entry["printed_page"],
                    entry["source_review"],entry["approval"],entry["title"]))
            vertical=ttk.Scrollbar(container,orient="vertical",command=tree.yview)
            horizontal=ttk.Scrollbar(container,orient="horizontal",command=tree.xview)
            tree.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
            tree.grid(row=0,column=0,sticky="nsew")
            vertical.grid(row=0,column=1,sticky="ns")
            horizontal.grid(row=1,column=0,sticky="ew")
            container.columnconfigure(0,weight=1)
            container.rowconfigure(0,weight=1)
            ttk.Label(shell,text=(
                "This is a heading-level traceability inventory, not full code compliance. "
                "All normative text, equations, tables, annexes, native ETABS/OpenSees "
                "results and signed structural review require independent acceptance."),
                wraplength=1050).pack(anchor="w",pady=(8,4))
            ttk.Button(shell,text="Close",command=viewer.destroy).pack(anchor="e")

        ttk.Button(controls,text="Calculate reference rule",command=evaluate).pack(side="left")
        ttk.Button(controls,text="Source coverage (open gates)",command=show_source_coverage).pack(side="left",padx=10)
        def reload_project_values():
            project_context(reload=True)
            entry_cache.clear()
            active_key[0]=None
            load_operation_template()
        ttk.Button(controls,text="Reload values from output folder",command=reload_project_values).pack(side="left")

        def open_site_form():
            """Enter district, municipality, Z, soil and I once; saved in the output folder."""
            folder=export_var.get().strip()
            if not folder:
                messagebox.showerror("Project site","Choose the output folder first.",parent=dialog)
                return
            try:
                existing=read_project_site(folder) or {}
            except ValueError as exc:
                messagebox.showwarning("Project site",str(exc)+"\nSaving will replace it.",parent=dialog)
                existing={}
            form=tk.Toplevel(dialog)
            form.title("Project site (saved in the output folder)")
            form.transient(dialog)
            frame=ttk.Frame(form,padding=12)
            frame.pack(fill="both",expand=True)
            ttk.Label(frame,text=("Your project decisions, typed once and reused by this dialog and the ESM tool. "
                                  "Nothing is looked up or guessed. Soil is your entry, not a classification "
                                  "(4.1.3.1 needs Vs,30 above 40 m)."),wraplength=480).grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,8))
            rows=(("District","district"),("Municipality (required)","municipality"),
                  ("Ward (optional)","ward"),("Zoning factor Z (0 < Z <= 0.4, Annex C)","z"),
                  ("Importance factor I (Table 4-4)","importance_factor_i"),
                  ("Source of Z","z_source"))
            variables={}
            for index,(label,name) in enumerate(rows,1):
                ttk.Label(frame,text=label).grid(row=index,column=0,sticky="w",padx=(0,8),pady=3)
                current=existing.get(name,"")
                variables[name]=tk.StringVar(value="" if current in (None,"") else str(current))
                ttk.Entry(frame,textvariable=variables[name],width=34).grid(row=index,column=1,sticky="we",pady=3)
            ttk.Label(frame,text="Soil type (Table 4-2)").grid(row=len(rows)+1,column=0,sticky="w",pady=3)
            variables["soil"]=tk.StringVar(value=existing.get("soil",""))
            ttk.Combobox(frame,textvariable=variables["soil"],values=list(SOIL_TYPES),
                         state="readonly",width=6).grid(row=len(rows)+1,column=1,sticky="w",pady=3)
            def save_site():
                try:
                    path=save_project_site(folder,**{k:v.get() for k,v in variables.items()})
                except (ValueError,OSError) as exc:
                    messagebox.showerror("Project site not saved",str(exc),parent=form)
                    return
                messagebox.showinfo("Project site saved","Saved "+str(path),parent=form)
                form.destroy()
                reload_project_values()
            buttons=ttk.Frame(frame)
            buttons.grid(row=len(rows)+2,column=0,columnspan=2,sticky="e",pady=(10,0))
            ttk.Button(buttons,text="Save to output folder",command=save_site).pack(side="left")
            ttk.Button(buttons,text="Cancel",command=form.destroy).pack(side="left",padx=8)
        ttk.Button(controls,text="Project site...",command=open_site_form).pack(side="left",padx=10)
        ttk.Button(controls,text="Close",command=dialog.destroy).pack(side="right")
        clause_box.bind("<<ComboboxSelected>>",refresh_operations)
        op_box.bind("<<ComboboxSelected>>",load_operation_template)
        refresh_operations()

    from components.ui import (
        nbc105_part1, nbc105_part2, nbc105_section3, nbc105_section4, nbc105_section5, nbc105_section6, nbc105_section7, nbc105_section8, nbc105_section9, nbc105_section10, nbc105_annex_a,
    )
    ttk.Button(references, text="Part 1 · Scope and Definitions", command=lambda: nbc105_part1.launch(win)
               ).pack(side="left", padx=8)
    ttk.Button(references, text="§2 · General Principles", command=lambda: nbc105_part2.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§3 · Scope of Analysis", command=lambda: nbc105_section3.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§4 · Seismic Hazard", command=lambda: nbc105_section4.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§5 · Dynamic Characteristics", command=lambda: nbc105_section5.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§6 · Equivalent Static Method", command=lambda: nbc105_section6.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§7 · MRSM", command=lambda: nbc105_section7.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§8 · Elastic TH", command=lambda: nbc105_section8.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§9 · Nonlinear", command=lambda: nbc105_section9.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(references, text="§10 · Components", command=lambda: nbc105_section10.launch(win)
               ).pack(side="left", padx=(0, 8))
    ttk.Button(toolrow, text="Annex A · RC detailing", command=lambda: nbc105_annex_a.launch(win)
               ).pack(side="left", padx=8)
    ttk.Button(toolrow,text="NBC clauses 1–10",command=open_clause_calculator).pack(side="left",padx=8)
    ttk.Button(toolrow,text="Refresh source and paths",command=refresh).pack(side="left")
    ttk.Button(toolrow,text="Export Excel, JSON and review ZIP",command=export).pack(side="left",padx=8)
    ttk.Button(toolrow,text="Copy selected reference",command=copy_selected).pack(side="left")
    ttk.Button(toolrow,text="Close",command=win.destroy).pack(side="right")
    query.trace_add("write",filter_rows)
    book.bind("<<NotebookTabChanged>>",filter_rows)
    refresh()
    return win
