"""Read-only, explicit-case ETABS API results for model-equivalence comparison.

SI outputs: periods [s], base reactions [kN], point displacements [m],
story drift ratios [-]. This uses the attached ETABS session and never
runs/saves/unlocks its EDB. Calling Result.Setup/SetPresentUnits temporarily
changes session settings; both are snapshotted and restored in finally.

References: CSI ETABS API Results.ModalPeriod, ModalParticipatingMassRatios,
BaseReact, StoryDrifts, JointDispl; Results.Setup and SapModel.SetPresentUnits.
The 2016 API signatures are a documented baseline; verify ETABS v23 COM
binding with the supplied mocked contract and native Windows integration.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

UNITS_KN_M_C = 6  # ETABS eUnits.kN_m_C; verify active ETABS API enumeration.
LINEAR_STATIC = 1  # CSI eLoadCaseType.LinearStatic.
FIELD_NAMES = ("method","limit_state","case","axis","location","metric","unit","basis")


def _ok(result, label):
    """Raise ``RuntimeError`` when an ETABS API return code is not 0 (or None).

    Args:
        result: Return code from an ETABS API call.
        label: Call description used in the error text.
    """
    if result not in (0, None):
        raise RuntimeError(f"ETABS {label} returned {result!r}")


def _arrays(raw, expected, label):
    """COM out tuples end with the ETABS return code; no silent field shift."""
    if not isinstance(raw, (tuple,list)) or len(raw)!=expected+1:
        raise RuntimeError(f"ETABS {label}: expected {expected} returned arguments and code, got {type(raw).__name__} with {len(raw) if isinstance(raw,(tuple,list)) else 'unknown'} values; check ETABS v23 API.")
    _ok(raw[-1], label)
    count=raw[0]
    if not isinstance(count,int) or count<0:
        raise RuntimeError(f"ETABS {label}: invalid result count {count!r}")
    for a in raw[1:]:
        if hasattr(a,"__len__") and len(a)<count:
            raise RuntimeError(f"ETABS {label}: returned array shorter than NumberResults.")
    return raw[:-1]


def _names(api, label):
    """Return the name list of an ETABS collection API object after checking the COM result.

    Args:
        api: Object exposing ``GetNameList`` (for example ``LoadCases`` or ``RespCombo``).
        label: Collection name used in error messages.
    Returns:
        List of names.
    Raises:
        RuntimeError: on an unexpected signature, a non-zero return code or a count mismatch.
    """
    raw=api.GetNameList()
    if not isinstance(raw,(tuple,list)) or len(raw)<3:
        raise RuntimeError(f"ETABS {label}.GetNameList signature unexpected.")
    _ok(raw[-1], label+".GetNameList")
    names=list(raw[1])
    if len(names)!=int(raw[0]):
        raise RuntimeError(f"ETABS {label} name count mismatch.")
    return names


def _selection_flag(value, label):
    """Decode a ``(selected, return_code)`` pair from ``Get*SelectedForOutput``.

    Args:
        value: Tuple or list of exactly two items.
        label: Case or combination name used in error messages.
    Returns:
        The selection state as bool.
    Raises:
        RuntimeError: when the signature is unknown or the return code is non-zero.
    """
    # comtypes GetCaseSelectedForOutput normally returns (bool, returncode).
    if not isinstance(value,(tuple,list)) or len(value)!=2:
        raise RuntimeError(f"ETABS {label} selection status signature unknown.")
    _ok(value[-1], label)
    return bool(value[0])


def _snapshot_setup(sap):
    """Record the output-selection state of every load case and response combination.

    Args:
        sap: ETABS ``SapModel`` object.
    Returns:
        tuple ``(cases, combos)`` of ``(name, selected)`` lists, used by ``_restore_setup``.
    """
    # The entire selection state, not only cases used by this extractor.
    cases=_names(sap.LoadCases,"LoadCases")
    combos=_names(sap.RespCombo,"RespCombo")
    setup=sap.Results.Setup
    return ([(c,_selection_flag(setup.GetCaseSelectedForOutput(c),c)) for c in cases],
            [(c,_selection_flag(setup.GetComboSelectedForOutput(c),c)) for c in combos])


def _restore_setup(sap, snapshot):
    """Restore the output selection recorded by ``_snapshot_setup``.

    Args:
        sap: ETABS ``SapModel`` object.
        snapshot: Value returned by ``_snapshot_setup``.
    Raises:
        RuntimeError: when an ETABS call returns a non-zero code.
    """
    cases,combos=snapshot
    setup=sap.Results.Setup
    _ok(setup.DeselectAllCasesAndCombosForOutput(),"clear result selection on restore")
    for name,selected in cases:
        if selected:_ok(setup.SetCaseSelectedForOutput(name),"restore case "+name)
    for name,selected in combos:
        if selected:_ok(setup.SetComboSelectedForOutput(name),"restore combo "+name)


def _select(sap,case):
    """Select exactly one load case or combination for ETABS results output.

    Args:
        sap: ETABS ``SapModel`` object.
        case: ETABS case or combination name.
    """
    setup=sap.Results.Setup
    _ok(setup.DeselectAllCasesAndCombosForOutput(),"clear output selection")
    _ok(setup.SetCaseSelectedForOutput(str(case)),"select "+str(case))


def _finite(value,label):
    """Convert a value to float and reject non-finite values.

    Args:
        value: Numeric value.
        label: Quantity name used in the error text.
    Returns:
        The value as float (unit unchanged).
    Raises:
        ValueError: when the value is not finite.
    """
    v=float(value)
    if not math.isfinite(v):
        raise ValueError(label+" is nonfinite")
    return v


def _validate_esm_case(mapping, case):
    axis=case['axis']
    if (axis not in ('X','Y') or case['case'] not in {
            f"{case['limit_state']}_{axis}{sign}_E{ecc}"
            for sign in ('+','-') for ecc in ('0','+','-')}):
        raise ValueError('ESM mapping requires the exact OpenSees state, signed axis and eccentricity case.')
    if (mapping.get('assumptions_verified') is not True or
        case.get('support_case') not in ('PHYSICAL_32','SOURCE_76','WALL_BASE_97') or
        case.get('seismic_mass_policy') not in ('SOURCE_DISTRIBUTED','STORY_LUMPED_NBC') or
        not str(case.get('static_basis_note') or '').strip()):
        raise ValueError('Review the ESM case, restraints, mass, load pattern, signs and static displacement basis.')
    basis=case.get('static_displacement_basis')
    baseline=case.get('etabs_gravity_case')
    if basis=='case_minus_gravity':
        if not isinstance(baseline,str) or not baseline.strip() or baseline==case['etabs_case']:
            raise ValueError('A distinct exact gravity load case is required for ESM displacement subtraction.')
    elif basis!='already_gravity_increment' or baseline:
        raise ValueError('Specify case_minus_gravity or a reviewed already_gravity_increment ESM response.')
    points=case.get('points')
    if not isinstance(points,list) or not points:
        raise ValueError('ESM requires at least one verified point shared by ETABS and OpenSees.')
    names=set()
    for point in points:
        name=point.get('etabs_point') if isinstance(point,dict) else None
        if (not isinstance(name,str) or not name.strip() or name!=name.strip() or
                point.get('same_location_verified') is not True or name in names):
            raise ValueError('ESM requires unique verified point names shared by ETABS and OpenSees.')
        names.add(name)


def _static_point_rows(sap, source, points, axis):
    kind=sap.LoadCases.GetTypeOAPI(source)
    if not (isinstance(kind,(tuple,list)) and len(kind)==3):
        raise RuntimeError('ETABS load case type query returned an unexpected signature.')
    _ok(kind[-1],'get load case type '+source)
    if kind[0]!=LINEAR_STATIC:
        raise ValueError('ESM signed displacement requires a linear static load case: '+source)
    _select(sap,source)
    matches={}
    for obj in points:
        result=_arrays(sap.Results.JointDispl(obj,0),12,'JointDispl')
        indices=[i for i in range(result[0]) if str(result[1][i])==obj and str(result[3][i])==source]
        if len(indices)!=1:
            raise ValueError('Expected one static ETABS point row for '+source+' / '+obj)
        i=indices[0]
        step=str(result[4][i] or '').strip()
        number=_finite(result[5][i],'static point step')
        if step.casefold() not in ('','step') or number not in (0.,1.):
            raise ValueError('ETABS point result is an envelope or multistep response: '+source+' / '+obj)
        matches[obj]=(_finite(result[6 if axis=='X' else 7][i],'signed displacement'),step,number)
    return matches


def _require_global_joint_axes(sap, point):
    axes=sap.PointObj.GetLocalAxes(point)
    if not (isinstance(axes,(tuple,list)) and len(axes)==5):
        raise RuntimeError('ETABS point axis query returned an unexpected signature.')
    _ok(axes[-1],'check point local axes '+point)
    if axes[3] or any(abs(_finite(angle,'local axis angle'))>1e-10 for angle in axes[:3]):
        raise ValueError('Match ESM global displacement using an aligned ETABS point: '+point)


def validate_mapping(mapping):
    """Explicit ETABS→OpenSees case/point identities, no fuzzy case guessing. [REF docs/source/components/validation/etabs_direct_api.py.md (software rule; no external source)]"""
    if not isinstance(mapping, dict):
        raise ValueError(
            "Selected file is not an ETABS case-and-story mapping JSON object. "
            "A list of nodes, results or metadata is not a verified case mapping. "
            "Generate ETABS_API_Mapping_TEMPLATE.json in the comparison window, "
            "fill its actual ETABS case/story identifiers, and reselect it.")
    cases=mapping.get("cases")
    if not isinstance(cases,list) or not cases:
        raise ValueError("Provide at least one explicit ETABS case mapping.")
    seen=set()
    for m in cases:
        if not isinstance(m,dict):
            raise ValueError('Each ETABS case mapping must be a JSON object.')
        for key in ("etabs_case","method","limit_state","case","axis"):
            if not str(m.get(key,"")).strip():
                raise ValueError("Mapping case missing "+key)
        if m["method"] not in ("ESM","MRSM","MODAL"):
            raise ValueError("Direct API supports explicit ESM, MRSM and MODAL case mappings.")
        if m["limit_state"] not in ("ULS","SLS"):
            raise ValueError("State must be ULS or SLS.")
        if m["method"]=="MRSM" and m["axis"] not in ("X","Y"):
            raise ValueError("MRSM axis must be X or Y.")
        if m["method"]=="MRSM" and not m["case"].startswith(m["axis"]+"_E"):
            raise ValueError("MRSM OpenSees case must specify axis and E0/Eplus/Eminus.")
        ident=(m["method"],m["limit_state"],m["case"],m["axis"])
        if ident in seen:raise ValueError("Duplicated OpenSees case mapping "+str(ident))
        seen.add(ident)
        if m['method']=='ESM':
            _validate_esm_case(mapping,m)
            continue
        if m["method"]=="MRSM" and not m.get("story_map"):
            raise ValueError("MRSM mapping requires exact ETABS story-name to OpenSees storey-number mapping.")
        if m.get("force_basis_verified") and not m.get("force_scale_note"):
            raise ValueError("Force-basis verification needs a force_scale_note explaining CQC and NBC §7.5 handling.")
        if m.get("displacement_basis_verified") and not m.get("displacement_scale_note"):
            raise ValueError("Displacement/drift-basis verification needs a displacement_scale_note.")
        names=list(m.get("story_map",{}).values())
        if len(names)!=len(set(map(str,names))):
            raise ValueError("Multiple ETABS stories map to the same OpenSees storey.")
        for point in m.get("points",[]):
            if not point.get("etabs_point") or not str(point.get("story_number","")).strip():
                raise ValueError("Point map requires ETABS point object and OpenSees story_number.")
    return cases


def extract_from_sap(sap, mapping, *, loaded_edb=None):
    """Read results directly from an already analysed ETABS model object.

    Physical comparability is NOT inferred from same-looking case names.
    Without explicit verification flags results carry incompatible basis
    markers, blocking misleading equality. No COM call is made in tests.

    [REF docs/source/components/validation/etabs_direct_api.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    cases=validate_mapping(mapping)
    from components.inputs.project_workbooks import source_limit_state
    # The ETABS EDB selected here must correspond to the actual OpenSees
    # export. A source-labelled Ultimate model must not be compared with
    # Service responses (or vice versa), even when numeric units and case
    # names happen to match.
    model_state,_=source_limit_state(mapping.get("export_dir",""))
    if not model_state:
        name=Path(str(mapping.get("source_edb",""))).stem.casefold()
        import re
        ultimate=bool(re.search(r'(?<![a-z])(ultimate|uls)(?![a-z])',name))
        service=bool(re.search(r'(?<![a-z])(service|sls)(?![a-z])',name))
        if ultimate != service:model_state='ULS' if ultimate else 'SLS'
    if model_state:
        for case in cases:
            if case["limit_state"]!=model_state:
                raise ValueError("Cross-limit-state comparison blocked: source EDB is "+
                                 model_state+" but case is "+case["limit_state"])
    selected=Path(str(mapping.get("source_edb",""))).expanduser()
    if not selected.is_file():
        raise FileNotFoundError("Select an existing original .EDB file on this Windows PC.")
    selected=selected.resolve()
    _verify_loaded_source(sap, selected, loaded_edb)
    original_units=sap.GetPresentUnits()
    snapshot=_snapshot_setup(sap)
    rows=[]
    def add(m,location,metric,unit,basis,value,source_case,extra=None,axis_override=None):
        """Append one extracted row for a mapped case with its ETABS provenance columns.

        Args:
            m: Mapping case dictionary supplying method, limit state, case and axis.
            location: Mode, story or point identifier.
            metric: Quantity name.
            unit: Unit of ``value``.
            basis: Response-basis label.
            value: Finite number, or None to skip the row.
            source_case: ETABS case name read.
            extra: Optional dict with ``step_type`` and ``step_number``.
            axis_override: Optional axis replacing the mapped axis.
        Raises:
            ValueError: when ``value`` is not finite.
        """
        if value is None:return
        rows.append({**{k:str(m.get(k,"")) for k in ("method","limit_state","case","axis")},
            "location":str(location),"metric":metric,"unit":unit,"basis":basis,
            "value":_finite(value,metric),"source_file":str(selected),
            "etabs_source_case":str(source_case),"etabs_step_type":str((extra or {}).get("step_type","")),
            "etabs_step_number":(extra or {}).get("step_number",""),
            **({"etabs_gravity_case":m.get("etabs_gravity_case") or '',
                "etabs_displacement_basis":m['static_displacement_basis'],
                "support_case":m['support_case'],"seismic_mass_policy":m['seismic_mass_policy']}
               if m['method']=='ESM' else {}),
            **({"axis":axis_override} if axis_override is not None else {})})
    try:
        _ok(sap.SetPresentUnits(UNITS_KN_M_C),"SetPresentUnits(kN-m-C)")
        for m in cases:
            source=m["etabs_case"]
            if m['method']=='ESM':
                points=[point['etabs_point'] for point in m['points']]
                for point in points:
                    _require_global_joint_axes(sap,point)
                response=_static_point_rows(sap,source,points,m['axis'])
                baseline=m.get('etabs_gravity_case')
                gravity=_static_point_rows(sap,baseline,points,m['axis']) if baseline else {}
                for point,(value,step,number) in response.items():
                    shift=gravity[point][0] if baseline else 0.
                    add(m,point,'displacement','m','static_elastic_increment',value-shift,
                        source,{'step_type':step,'step_number':number})
                continue
            _select(sap,source)
            if m["method"]=="MODAL":
                r=_arrays(sap.Results.ModalPeriod(),8,"ModalPeriod")
                # NumberResults, LoadCase, StepType, StepNum, Period,
                # Frequency, CircFreq, EigenValue (CSI official signature).
                for i in range(r[0]):
                    if str(r[1][i])!=source:continue
                    mode=int(r[3][i])
                    add(m,mode,"period","s","eigen" if m.get("modal_mode_pairing_verified") else "ETABS_mode_unpaired",
                        r[4][i],source,{"step_type":r[2][i],"step_number":r[3][i]},axis_override="")
                # Modal mass is recorded for audit only; aggregate is not an
                # equivalent shape pairing or matching OpenSees mass model.
                mm=_arrays(sap.Results.ModalParticipatingMassRatios(),17,"ModalParticipatingMassRatios")
                matched=[]
                for i in range(mm[0]):
                    if str(mm[1][i])!=source:continue
                    matched.append(i)
                    # Individual effective modal mass ratio; use the same
                    # mode/axis/basis as the OpenSees modal collector.
                    add(m,int(mm[3][i]),"individual_mass","percent","modal_mass",
                        _finite(mm[5][i],"UX")*100,source,axis_override="X")
                    add(m,int(mm[3][i]),"individual_mass","percent","modal_mass",
                        _finite(mm[6][i],"UY")*100,source,axis_override="Y")
                if matched:
                    last=max(matched,key=lambda i:float(mm[3][i]))
                    # CSI SumUX / SumUY fields are 8 and 9. The OpenSees
                    # modal audit reports cumulative mass in percent at ALL.
                    add(m,"ALL","cumulative_mass","percent","modal_mass",
                        _finite(mm[8][last],"SumUX")*100,source,axis_override="X")
                    add(m,"ALL","cumulative_mass","percent","modal_mass",
                        _finite(mm[9][last],"SumUY")*100,source,axis_override="Y")
                continue
            force_basis=("CQC_force_scaled" if m.get("force_basis_verified") else "ETABS_force_unverified")
            disp_basis=("CQC_design_unscaled_by_7_5" if m.get("displacement_basis_verified") and m.get("drift_location_verified") else "ETABS_displacement_unverified")
            r=_arrays(sap.Results.BaseReact(),13,"BaseReact")
            if not r[0]:raise RuntimeError("ETABS returned no BaseReact rows for "+source)
            for i in range(r[0]):
                if str(r[1][i])!=source:continue
                axis_index=4 if m["axis"]=="X" else 5
                # CQC envelopes require magnitudes; do not sum signed
                # modal results or interpret this as a transient base force.
                add(m,"BASE","base_shear","kN",force_basis,abs(_finite(r[axis_index][i],"base reaction")),source,
                    {"step_type":r[2][i],"step_number":r[3][i]})
            dr=_arrays(sap.Results.StoryDrifts(),11,"StoryDrifts")
            # CSI v18+ StoryDrifts.Drift is a dimensionless drift ratio.
            # The StoryDrifts API reports envelope at its critical plan
            # point; this is comparable only to matching OpenSees edge drift.
            grouped={}
            for i in range(dr[0]):
                if str(dr[2][i])!=source or str(dr[5][i]).strip().upper()!=m["axis"]:continue
                story=m["story_map"].get(str(dr[1][i]))
                if story is None:continue
                value=abs(_finite(dr[6][i],"drift"))
                grouped[str(story)]=max(grouped.get(str(story),0.),value)
            for story,v in grouped.items():
                add(m,story,"drift_ratio","ratio",disp_basis,v,source)
            for point in m.get("points",[]):
                p=str(point["etabs_point"])
                dis=_arrays(sap.Results.JointDispl(p,0),12,"JointDispl")
                vals=[abs(_finite(dis[6 if m["axis"]=="X" else 7][i],"U")) for i in range(dis[0]) if str(dis[3][i])==source]
                if not vals:
                    raise RuntimeError("No JointDispl output for "+source+" / ETABS object "+p)
                point_basis=("CQC_design_unscaled_by_7_5"
                             if m.get("displacement_basis_verified") and
                                point.get("same_location_verified") is True and
                                m.get("point_response_basis_verified") is True
                             else "ETABS_point_location_unverified")
                add(m,str(point["story_number"]),"displacement","m",point_basis,max(vals),source,
                    {"point_object":p})
    finally:
        # Restore original case/combo selections and display units even on errors.
        try:_restore_setup(sap,snapshot)
        finally:_ok(sap.SetPresentUnits(original_units),"restore ETABS present units")
    if not rows:
        raise RuntimeError("No ETABS API result rows for configured case mapping.")
    return rows


def _verify_loaded_source(sap, selected, loaded_edb):
    loaded = Path(loaded_edb).resolve() if loaded_edb is not None else selected
    actual = Path(str(sap.GetModelFilename())).resolve()
    if actual != loaded or (loaded != selected and fingerprint(loaded) != fingerprint(selected)):
        raise ValueError("Active ETABS model is NOT selected source EDB; its path or bytes do not match the selected model.")


def read_native_comparison_source(source_edb, read):
    """Read the exact active source or an isolated copy of its saved results.

    [REF docs/source/components/validation/etabs_direct_api.py.md]
    Only the private ETABS instance opened here is closed.
    """
    from OpenSees_Project_Inputs_V123 import connect_etabs
    from components.validation.gravity_etabs_direct import _new_etabs_instance, _release_owned_instance

    selected = Path(source_edb).expanduser().resolve(strict=True)
    if not selected.is_file() or selected.suffix.lower() != ".edb":
        raise ValueError("Select an existing original .EDB file.")
    try:
        session = connect_etabs()
        sap = session.SapModel
        loaded = Path(str(sap.GetModelFilename())).resolve()
    except (OSError, RuntimeError, ImportError, ValueError, AttributeError):
        loaded = None
    if loaded == selected:
        return read(sap, selected)

    # CSI keys saved solver files to the original model basename. Copy known
    # companion files under that same name, without saving or running ETABS.
    result_file = re.compile(r"\.(?:Y(?:_|\$\$|[0-9][0-9A-F]?)?|K_[0-9A-F]+|MSH|OUT)", re.I)
    original_sha = fingerprint(selected)
    with TemporaryDirectory(prefix="etabs_read_") as temporary:
        copy = Path(temporary) / selected.name
        shutil.copy2(selected, copy)
        for file in selected.parent.iterdir():
            if (file.stem.casefold() == selected.stem.casefold()
                    and result_file.fullmatch(file.suffix) and file.is_file()):
                shutil.copy2(file, copy.parent / file.name)
        if fingerprint(copy) != original_sha or fingerprint(selected) != original_sha:
            raise ValueError("Source EDB changed while preparing the read-only comparison.")
        private = _new_etabs_instance(copy)
        try:
            result = read(private.SapModel, copy)
            if fingerprint(selected) != original_sha:
                raise ValueError("Source EDB changed during the comparison read.")
            return result
        finally:
            _release_owned_instance(private)


def connect_and_extract(folder, mapping, *, automatic=False):
    """Read reviewed native results from the selected existing ETABS model.

    [REF docs/source/components/validation/etabs_direct_api.py.md (software rule; no external source)]
    """
    from OpenSees_Project_Inputs_V123 import connect_etabs
    from components.inputs.project_workbooks import source_limit_state
    from components.shared.timing import operation_timing
    with operation_timing(folder, 'ETABS mapped results read'):
        current,reason=source_limit_state(folder)
        if current:
            for item in validate_mapping(mapping):
                if item['limit_state']!=current:
                    raise ValueError('Selected export is '+current+
                                     ' but ETABS comparison requests '+item['limit_state']+
                                     '. '+reason)
        policy = {**mapping, 'export_dir': str(folder)}
        if automatic:
            return read_native_comparison_source(mapping["source_edb"],
                lambda sap, loaded: extract_from_sap(sap, policy, loaded_edb=loaded))
        app=connect_etabs()
        return extract_from_sap(app.SapModel, policy)


def discover_native_base_reactions(sap, source_edb, *, max_cases=250, loaded_edb=None):
    """Read actual analyzed native ETABS case and combo base forces, as RAW data.

    [REF docs/validation/etabs_direct/README.md]
    This observation is NOT a matching CQC/NBC response basis and must never
    fill a verified ETABS comparison row until case/story/scaling assumptions
    have been reviewed. Read-only: restore original output selections/units.
    """
    selected=Path(source_edb).expanduser().resolve()
    if not selected.is_file() or selected.suffix.lower()!='.edb':
        raise FileNotFoundError('Exact existing source EDB is required for live native ETABS read.')
    _verify_loaded_source(sap, selected, loaded_edb)
    from components.validation.gravity_etabs_direct import _get_case_status
    try:
        available = _get_case_status(sap)
    except (AttributeError, ValueError, RuntimeError, OSError):
        available = {}
    if available and 4 not in available.values():
        raise RuntimeError(f"ETABS could read the source, but none of its {len(available)} load cases "
                           "has saved finished results. Run the reviewed native cases to supply comparison values.")
    limit=int(max_cases)
    if limit<1 or limit>5000:
        raise ValueError('max_cases must be between 1 and 5000.')
    case_names=_names(sap.LoadCases,'LoadCases')
    combo_names=_names(sap.RespCombo,'RespCombo')
    if len(case_names)+len(combo_names)>limit:
        raise ValueError('Native ETABS model contains too many cases for raw preview ('+
                         str(len(case_names)+len(combo_names))+'); explicitly raise max_cases.')
    old_units=sap.GetPresentUnits()
    snapshot=_snapshot_setup(sap)
    rows=[];excluded=[]
    try:
        _ok(sap.SetPresentUnits(UNITS_KN_M_C),'SetPresentUnits(kN-m-C)')
        for kind,items in (('load_case',case_names),('response_combo',combo_names)):
            for name in items:
                try:
                    _ok(sap.Results.Setup.DeselectAllCasesAndCombosForOutput(),
                        'clear native raw selection')
                    if kind=='load_case':
                        _ok(sap.Results.Setup.SetCaseSelectedForOutput(name),
                            'select native load case '+str(name))
                    else:
                        _ok(sap.Results.Setup.SetComboSelectedForOutput(name),
                            'select native combo '+str(name))
                    result=_arrays(sap.Results.BaseReact(),13,
                                   'BaseReact raw '+str(name))
                    for i in range(result[0]):
                        if str(result[1][i])!=str(name):
                            continue
                        rows.append(dict(etabs_case=str(name),case_kind=kind,
                            step_type=str(result[2][i]),
                            step_number=float(result[3][i]),
                            Fx_kN=_finite(result[4][i],'FX'),
                            Fy_kN=_finite(result[5][i],'FY'),
                            Fz_kN=_finite(result[6][i],'FZ'),
                            Mx_kNm=_finite(result[7][i],'MX'),
                            My_kNm=_finite(result[8][i],'MY'),
                            Mz_kNm=_finite(result[9][i],'MZ')))
                except (RuntimeError,ValueError,TypeError,IndexError) as exc:
                    excluded.append(dict(case=str(name),case_kind=kind,
                                         reason=type(exc).__name__+': '+str(exc)))
    finally:
        try:
            _restore_setup(sap,snapshot)
        finally:
            _ok(sap.SetPresentUnits(old_units),'restore ETABS present units')
    if not rows:
        raise RuntimeError('ETABS returned no analyzed native BaseReact rows for available cases. '
                           'Run the correct case in ETABS and review excluded cases.')
    return dict(source_edb=str(selected),source_edb_sha256=fingerprint(selected),
                observed_native_model=str(selected),
                native_read_basis=("ISOLATED_SAVED_RESULTS_COPY" if loaded_edb is not None
                                   and Path(loaded_edb).resolve()!=selected else "ACTIVE_SOURCE_EDB"),
                units='kN-m-s',analysis_equivalence='NOT_VERIFIED',
                response_basis='RAW_ETABS_BASE_REACTIONS_SIGNED_NOT_CQC_NBC_MATCHED',
                scanned_load_cases=len(case_names),scanned_combos=len(combo_names),
                rows=rows,excluded=excluded)


def fingerprint(path):
    """Return the SHA-256 digest of a file read in 1 MiB blocks. [REF docs/source/components/validation/etabs_direct_api.py.md (software rule; no external source)]"""
    digest=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):digest.update(block)
    return digest.hexdigest()


def mapping_template(source_edb):
    """Produce a safe incomplete example; users must name real ETABS cases. [REF docs/source/components/validation/etabs_direct_api.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    return {"source_edb":str(source_edb),"assumptions_verified":False,
        "notes":"Verify spectrum, mass, stiffness, CQC, NBC force scale and eccentricity before assigning PASS.",
        "cases":[
            {"etabs_case":"REPLACE_WITH_ACTUAL_ETABS_LINEAR_STATIC_CASE","method":"ESM",
             "limit_state":"ULS","case":"ULS_X+_E0","axis":"X",
             "support_case":"PHYSICAL_32","seismic_mass_policy":"SOURCE_DISTRIBUTED",
             "static_displacement_basis":"case_minus_gravity",
             "etabs_gravity_case":"REPLACE_WITH_BASELINE_ETABS_LINEAR_STATIC_CASE",
             "static_basis_note":"","points":[]},
            {"etabs_case":"REPLACE_WITH_ACTUAL_ETABS_MODAL_CASE","method":"MODAL",
             "limit_state":"ULS","case":"MODAL","axis":"X","modal_mode_pairing_verified":False},
            {"etabs_case":"REPLACE_WITH_ACTUAL_ETABS_RSX_CASE","method":"MRSM",
             "limit_state":"ULS","case":"X_E0","axis":"X",
             "story_map":{},"points":[],"force_basis_verified":False,
             "displacement_basis_verified":False}]} 
