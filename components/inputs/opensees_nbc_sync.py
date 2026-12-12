"""Read-only OpenSees-first NBC 105 project input synchronization.

Source priority:
1. Current exported OpenSees model, first-storey shell geometry and hashed
   source-matched Rayleigh results.
2. Explicitly verified source-matched workbook inputs (independent evidence).
3. Optional read-only, currently open ETABS OAPI wall extraction.

This NEVER changes original .EDB or response-spectrum scaling and NEVER
promotes a wall with nonuniform height slices to an adopted NBC Aw.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.shared.file_hashing import sha256_file

from components.inputs.project_workbooks import (
    import_project_inputs, require_source_state, _source_edb_path,
    _wall_aw_profile, _continuous_wall_pier_diagnostic, analysis_output_folder,
)

def _hash(path):
    p = require_unlinked_export_path(path)
    return sha256_file(p) if p.is_file() else None


def _positive(value):
    try:
        value=float(value)
        return value if math.isfinite(value) and value>0 else None
    except (TypeError,ValueError,OverflowError):
        return None


def _source_snapshot(export_dir,state):
    folder = require_unlinked_export_path(export_dir).resolve()
    state=str(state).upper().strip()
    if state not in ('ULS','SLS'):
        raise ValueError('Select one source state: Ultimate→ULS or Service→SLS.')
    require_source_state(folder,state)
    model=folder/'OpenSees_Complete_Model_Data_V118.json'
    ledger=folder/'NBC105_ESM_Story_Weights_Assembled_V118.csv'
    if not model.is_file() or not ledger.is_file():
        raise FileNotFoundError('Current assembled OpenSees model and story-weight ledger required.')
    # Bind the assembled-model and story ledger bytes before importing values.
    # [REF docs/source/components/inputs/opensees_nbc_sync.py.md]
    model_hash = _hash(model)
    ledger_hash = _hash(ledger)
    if not model_hash or not ledger_hash:
        raise FileNotFoundError("Source model or story-weight ledger disappeared")
    # Geometry and model-config sidecars may affect the imported Aw and
    # Rayleigh proof independently of assembled model bytes.
    context_name = "00_SOURCE_MANIFEST/PROJECT_CONTEXT.json"
    sidecars = {
        name: _hash(folder / name)
        for name in (
            "OpenSees_Element_Connectivity.json",
            "OpenSees_Section_Assignment_Audit.json",
            "OpenSees_Complete_Model_Config_V118.json",
            context_name,
        )
    }
    source_edb = _source_edb_path(folder)
    source_edb_hash = None
    edb_hash_error = None
    if source_edb:
        try:
            source_edb_hash = _hash(source_edb)
        except (OSError, ValueError) as exc:
            edb_hash_error = str(exc)
    recorded_edb_hash = None
    if sidecars[context_name]:
        context = json.loads((folder / context_name).read_text(encoding="utf-8-sig"))
        if isinstance(context, dict):
            recorded_edb_hash = context.get("source_edb_sha256")
        if (not isinstance(recorded_edb_hash, str) or len(recorded_edb_hash) != 64
                or any(char not in "0123456789abcdef" for char in recorded_edb_hash)):
            raise ValueError("Invalid recorded export EDB SHA256 in project context")
        if source_edb_hash and source_edb_hash != recorded_edb_hash:
            raise ValueError("Current source bytes differ from the recorded export EDB SHA256")
    from components.nbc105.clause_05_dynamic_characteristics import RC_DUAL_SHEAR_WALL_ROW
    data=import_project_inputs(Path(__file__).resolve().parents[2],folder,state,
                               structural_system_row=RC_DUAL_SHEAR_WALL_ROW)
    v=data['values']
    profile=v.get('wall_aw_profile')
    diagnostic=None
    if profile and not profile.get('uniform_footprint',False):
        # Use the very same base-to-roof height used to create the
        # first-storey wall profile, rather than re-inferring a different
        # datum from the assembled JSON.
        height=_positive(v.get('wall_aw_height_m'))
        if height is None:
            source_model=json.loads(model.read_text(encoding='utf-8-sig'))
            level_roof=max(float(g['master_xyz'][2])
                           for g in source_model['diaphragms'])
            z0=float(source_model.get('base_z_m',
                                     profile['rows'][0]['z_bottom_m']))
            height=level_roof-z0
        if not math.isfinite(height) or height<=0:
            raise ValueError('Invalid seismic height in source OpenSees model')
        diagnostic=_continuous_wall_pier_diagnostic(height,profile)
    approved={}
    evidence={}
    for axis in ('X','Y'):
        key='aw'+axis.lower()
        geometric=_positive(v.get('geometry_aw_'+axis.lower()))
        workbook=_positive(v.get('workbook_'+key))
        imported=_positive(v.get(key))
        if geometric is not None and (not profile or profile.get('uniform_footprint')):
            if imported is not None and not math.isclose(imported,geometric,rel_tol=1e-6,abs_tol=1e-9):
                approved[axis]=None
                evidence[axis]={'status':'CONFLICT_GEOMETRY_VS_WORKBOOK',
                    'open_sees_candidate_m2':geometric,'matching_workbook_candidate_m2':imported}
            else:
                approved[axis]=geometric
                evidence[axis]={'status':'OPEN_SEES_GEOMETRY_CANDIDATE_REVIEW_REQUIRED',
                    'open_sees_candidate_m2':geometric}
        elif profile and not profile.get('uniform_footprint',False):
            # Only the continuous through-height projected material is shown
            # as a provisional diagnostic. A partial-height opening is NOT
            # interchangeable with a single NBC §5.1.2 effective wall pier.
            candidate=diagnostic['aw_candidate_m2'][axis] if diagnostic else None
            approved[axis]=candidate
            evidence[axis]={
                'status':('PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC'
                          if candidate is not None else
                          'NO_CONTINUOUS_PIER_IN_THIS_AXIS'),
                'code_accepted':False,
                'full_height_only':True,
                'continuous_pier_candidate_m2':candidate,
                'section_candidates_m2':[r['aw_'+axis.lower()+'_m2']
                                         for r in profile['rows']],
                'matching_workbook_candidate_m2':imported}
        elif imported is not None:
            approved[axis]=None
            evidence[axis]={'status':'WORKBOOK_ONLY_REVIEW_REQUIRED',
                            'matching_workbook_candidate_m2':imported}
        else:
            approved[axis]=None
            evidence[axis]={'status':'NO_SOURCE_VERIFIED_WALL_INDEX'}
    # The user selected two continuous 12m X walls after reviewing plan and
    # elevation. Prefer that interpretation ONLY if the freshly exported
    # shell/node FIRST-STOREY geometry verifies two aligned 2m doors per wall,
    # a 2.3m opening head, three solid Y walls and H=95m. Original source
    # Excel is kept separately as historical evidence, never edited.
    from components.inputs.grouped_wall_aw import (
        source_matched_grouping, verify_thesis_two_12m_wall_geometry)
    grouped=None
    grouping_error=None
    native_geometry_check=None
    if not source_edb_hash:
        grouping_error=("Current original source EDB unavailable: cannot "
                        "mark the export as source-linked; no 12m auto adoption.")
        if edb_hash_error:
            grouping_error += " Fingerprint failed: " + edb_hash_error
    elif not profile or not profile.get("rows"):
        grouping_error="No first-storey node/shell profile for 12m X wall verification."
    else:
        try:
            grouped=verify_thesis_two_12m_wall_geometry(
                profile,v.get("wall_aw_height_m"))
            grouped["source_edb"]=source_edb
            grouped["source_edb_sha256"]=source_edb_hash
            grouped["recorded_export_edb_sha256"]=recorded_edb_hash
            grouped["assembled_model_sha256"]=model_hash
            native_geometry_check=grouped["wall_geometry_verification"]
        except (OSError, ValueError, TypeError, KeyError) as exc:
            grouped=None
            native_geometry_check=None
            grouping_error="TWO_12M_WALL_NODE_VERIFICATION_BLOCKED: "+str(exc)
    # A previously approved manual wall grouping must not silently supersede
    # the project decision. Compare it with source-derived geometry instead.
    manual=None
    manual_error=None
    try:
        if source_edb_hash:
            manual=source_matched_grouping(
                folder,state,profile,v.get("wall_aw_height_m"),
                source_edb,model_hash)
        elif (folder / "NBC105_Wall_Grouping_Review.json").is_file():
            manual_error="Manual wall grouping requires a readable source EDB fingerprint."
        if manual is not None and grouped is not None:
            for axis in ('X','Y'):
                if not math.isclose(
                        float(manual["aw_candidate_m2"][axis]),
                        float(grouped["aw_candidate_m2"][axis]),
                        rel_tol=1e-6,abs_tol=1e-9):
                    manual_error=(
                        "OLD WALL GROUP MANIFEST CONFLICTS with source-derived "
                        f"12m thesis policy in {axis}: manual="
                        f"{manual['aw_candidate_m2'][axis]} m²; "
                        f"source={grouped['aw_candidate_m2'][axis]} m². "
                        "Original file unchanged; review before design use.")
        elif manual is not None and grouped is None:
            data["notes"].append(
                "Manual wall grouping retained for inspection but cannot "
                "override 12m policy without passing source node verification.")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        manual_error=str(exc)
    if grouped is not None:
        for axis in ('X','Y'):
            candidate=_positive(grouped["aw_candidate_m2"].get(axis))
            if candidate is not None:
                old_workbook=evidence[axis].get("matching_workbook_candidate_m2")
                evidence[axis].update({
                    "historical_ubc_seaoc_grouped_candidate_m2":candidate,
                    "historical_grouped_status":grouped["status"],
                    "code_accepted":False,
                    "user_selected_grouping":"TWO_CONNECTED_12M_X_WALL_LINES",
                    "exported_node_geometry_verified":True,
                    "previous_workbook_value_m2":old_workbook,
                    "continuous_pier_diagnostic_m2":(
                        diagnostic["aw_candidate_m2"].get(axis)
                        if diagnostic is not None else None),
                })
                approved[axis]=candidate
                evidence[axis]["status"]=grouped["status"]
        data["notes"].append(
            "PROJECT WALL DECISION 2026-11-12: two 12m X wall lines, "
            "each with two 2m-wide floor-level doors and concrete above "
            "2.3m, plus three solid 6m Y walls. Source exported shell/node "
            "first-storey geometry matches. NBC empirical wall areas are "
            "reviewed candidates; original EDB/model equivalence and "
            "code acceptance are distinct engineering gates.")
    if grouping_error:
        data["notes"].append("WALL_GROUPING_REVIEW_BLOCKED: "+grouping_error)
    if manual_error:
        data["notes"].append("MANUAL_WALL_GROUP_REVIEW: "+manual_error)
    roof_height=None
    stories=None
    try:
        with ledger.open(newline='',encoding='utf-8-sig') as handle:
            rows=list(csv.DictReader(handle))
        roof_height=max(float(r['height_m']) for r in rows)
        stories=len(rows)
    except (OSError,KeyError,ValueError,TypeError) as exc:
        data['notes'].append('Story ledger could not establish H/stories: '+str(exc))
    # Never relabel imported values with a later digest.
    if _hash(model) != model_hash or _hash(ledger) != ledger_hash:
        raise ValueError("Assembled model or story-weight ledger changed during sync")
    for name, digest in sidecars.items():
        if _hash(folder / name) != digest:
            raise ValueError("Source geometry/configuration changed during sync: " + name)
    if _source_edb_path(folder) != source_edb:
        raise ValueError("Source EDB reference changed during sync")
    if source_edb_hash and _hash(source_edb) != source_edb_hash:
        raise ValueError("Source EDB bytes changed during sync")
    result={
        'workflow':'OPEN_SEES_FIRST_NBC105_INPUT_SYNC',
        'classification':'RESEARCH_INPUT_AUDIT_NOT_NBC_ACCEPTANCE',
        'limit_state':state,
        'source_edb':source_edb,
        'source_edb_sha256':source_edb_hash,
        'recorded_export_edb_sha256':recorded_edb_hash,
        'assembled_model_sha256':model_hash,
        'story_weights_sha256':ledger_hash,
        'source_sidecar_sha256':sidecars,
        'source_export_directory':str(folder),
        'story_count':stories,'seismic_height_m':roof_height,
        'wall_aw_height_m':v.get('wall_aw_height_m'),
        'source_parameters':{k:v.get(k) for k in
            ('soil','Z','I','rmu','omegau','omegas','period_factor')},
        'aw_candidate_m2':approved,
        'aw_evidence':evidence,
        'wall_aw_profile':profile,
        'continuous_pier_diagnostic':diagnostic,
        'grouped_wall_aw_review':grouped,
        'source_node_wall_geometry_verification':native_geometry_check,
        'historical_manual_grouping':manual,
        'historical_manual_grouping_error':manual_error,
        'historical_ubc_seaoc_user_example':(
            __import__('components.inputs.grouped_wall_aw',
                fromlist=['wall_aw_example']).wall_aw_example()),
        'selected_two_12m_aw_reference':(
            __import__('components.inputs.grouped_wall_aw',
                fromlist=['selected_two_12m_wall_reference'])
                .selected_two_12m_wall_reference()),
        'grouped_wall_aw_error':grouping_error,
        'opening_reduction_audit':(
            opening_reduction_audit(profile,height)
            if diagnostic is not None else None),
        'rayleigh_s':{axis:_positive(v.get('rayleigh_t'+axis.lower()))
                      for axis in ('X','Y')},
        'notes':data['notes'],
        'source_audit':data['audit']
    }
    return result


def _profile_intervals(profile, z, *, tolerance=1e-6):
    """Physical wall cross section at z, independent of element mesh splits."""
    matches=[r for r in profile.get('rows',[])
             if float(r['z_bottom_m'])-tolerance <= z <= float(r['z_top_m'])+tolerance]
    if len(matches)!=1:
        raise ValueError(f'Wall cross-section at z={z:g} belongs to {len(matches)} slices')
    grouped={}
    for seg in matches[0].get('segments',[]):
        key=(seg['axis'],round(float(seg['plane_m']),6),
             round(float(seg['thickness_m']),6))
        grouped.setdefault(key,[]).append(
            (float(seg['start_m']),float(seg['end_m'])))
    normalized={}
    for key,spans in grouped.items():
        merged=[]
        for a,b in sorted(spans):
            if merged and a <= merged[-1][1]+tolerance:
                merged[-1]=(merged[-1][0],max(merged[-1][1],b))
            else:merged.append((a,b))
        normalized[key]=merged
    return normalized


def compare_wall_profiles(opensees_profile, etabs_profile, *, tolerance_m=0.001):
    """Exact source-slice geometry comparison, not independent NBC acceptance.

    Compare projected intervals over the common elevation range, split at
    every interior slice boundary in either profile. A mismatch in any X/Y
    pier or opening is a failure. The tolerance is a numerical
    geometry screening setting (1 mm default), NOT an NBC acceptance tolerance.

    [REF docs/source/components/inputs/opensees_nbc_sync.py.md (source not stated in repo; physics rule to be sourced)]
    """
    if not math.isfinite(tolerance_m) or tolerance_m<=0:
        raise ValueError('Geometry comparison tolerance must be positive')
    a=opensees_profile.get('rows',[]);b=etabs_profile.get('rows',[])
    if not a or not b:
        return dict(status='NO_COMMON_SOURCE_GEOMETRY',max_difference_m=None,
                    mismatches=[{'reason':'Missing elevation slices'}],checked_slices=0)
    z1=(float(a[0]['z_bottom_m']),float(a[-1]['z_top_m']))
    z2=(float(b[0]['z_bottom_m']),float(b[-1]['z_top_m']))
    if any(abs(x-y)>tolerance_m for x,y in zip(z1,z2)):
        return dict(status='MISMATCHED_STORY_ELEVATIONS',checked_slices=0,
                    max_difference_m=max(abs(x-y) for x,y in zip(z1,z2)),
                    mismatches=[{'open_sees':z1,'etabs':z2}])
    common_bottom, common_top = max(z1[0], z2[0]), min(z1[1], z2[1])
    if common_top - common_bottom <= 1e-8:
        return dict(status='NO_COMMON_SOURCE_GEOMETRY', max_difference_m=None,
                    mismatches=[{'reason': 'No common elevation range'}], checked_slices=0)
    # Endpoint offsets already passed the elevation tolerance. Compare only
    # within the common range so each midpoint has two source cross-sections.
    cuts = {common_bottom, common_top}
    for row in a + b:
        for field in ('z_bottom_m', 'z_top_m'):
            elevation = float(row[field])
            if common_bottom < elevation < common_top:
                cuts.add(elevation)
    cuts = sorted(cuts)
    issues=[];maxdiff=0.;checked=0
    for lower,upper in zip(cuts,cuts[1:]):
        if upper-lower<=1e-8:continue
        z=(lower+upper)/2
        left=_profile_intervals(opensees_profile,z)
        right=_profile_intervals(etabs_profile,z)
        checked+=1
        for key in sorted(set(left)|set(right)):
            spans_a=left.get(key,[]);spans_b=right.get(key,[])
            if len(spans_a)!=len(spans_b):
                issues.append({'z_mid_m':z,'axis':key[0],'plane_m':key[1],
                               'thickness_m':key[2],'open_sees':spans_a,
                               'etabs':spans_b,'reason':'Pier/opening interval count differs'})
                continue
            for la,lb in zip(spans_a,spans_b):
                diff=max(abs(la[0]-lb[0]),abs(la[1]-lb[1]))
                maxdiff=max(maxdiff,diff)
                if diff>tolerance_m:
                    issues.append({'z_mid_m':z,'axis':key[0],'plane_m':key[1],
                                   'thickness_m':key[2],'open_sees':la,
                                   'etabs':lb,'reason':'Pier boundary discrepancy'})
    return dict(status=('GEOMETRY_MATCHED_REVIEW_REQUIRED' if not issues else
                        'GEOMETRY_MISMATCH'),checked_slices=checked,
                tolerance_m=tolerance_m,max_difference_m=maxdiff,
                mismatches=issues[:200],total_mismatches=len(issues),
                disclaimer='Geometry matching does not establish code-effective '
                           'wall-pier grouping, coupling, materials or actual '
                           'ETABS analysis equivalence.')


def opening_reduction_audit(profile, height_m):
    """Compute gross plan projection and continuous pier contribution separately.

    Gross: union of *all* material projected at any first-storey elevation.
    Net: intersection of physical material available at *every* elevation.
    The difference is a geometry reduction in cross-section contribution;
    it is NOT the vertical opening area nor a blanket NBC deduction rule.

    [REF docs/source/components/inputs/opensees_nbc_sync.py.md (source not stated in repo; physics rule to be sourced)]
    """
    from components.inputs.project_workbooks import (
        _wall_aw_from_lines,_continuous_wall_pier_diagnostic)
    grouped={}
    for row in profile.get('rows',[]):
        for seg in row['segments']:
            key=(seg['axis'],float(seg['plane_m']),float(seg['thickness_m']))
            grouped.setdefault(key,[]).append(
                (float(seg['start_m']),float(seg['end_m'])))
    if not grouped:
        return {'status':'NO_GEOMETRY','axes':{}}
    gross,segments=_wall_aw_from_lines(height_m,grouped)
    continuous=_continuous_wall_pier_diagnostic(height_m,profile)
    net=continuous['aw_candidate_m2']
    axes={}
    for axis in ('X','Y'):
        g=float(gross[axis]);n=net.get(axis)
        # No full-height walls in a direction means net=0 for audit; it
        # remains a null candidate for a prospective NBC input.
        nvalue=float(n) if n is not None else 0.
        axes[axis]={'gross_projected_Aw_m2':g,
                    'continuous_pier_Aw_m2':n,
                    'excluded_noncontinuous_Aw_m2':max(0.,g-nvalue),
                    'excluded_fraction_of_gross':((g-nvalue)/g if g>0 else None),
                    'gross_segments':[v for v in segments if v['axis']==axis],
                    'continuous_segments':[v for v in continuous['continuous_segments']
                                           if v['axis']==axis]}
    return {'status':'OPENING_DEDUCTION_GEOMETRY_AUDIT',
            'axes':axes,'continuous_pier_status':continuous['status'],
            'disclaimer':'Gross-minus-through-height difference is only an '
                         'opening/discontinuity *geometric* exclusion; it is '
                         'not gross opening area and not an NBC-certified Aw.'}


def _etabs_numeric_triplet(response,expected=3):
    if not isinstance(response,(list,tuple)):
        raise ValueError('ETABS returned unexpected coordinate response')
    # In the standard COM tuple the first three values are X/Y/Z and the
    # final field is a return code. Never mistake the trailing 0 for Z.
    if len(response)<expected:
        raise ValueError('ETABS returned too few coordinates')
    if len(response) > expected and response[-1] != 0:
        raise ValueError('ETABS coordinate call returned a failure status')
    values=[float(x) for x in response[:expected]]
    if not all(math.isfinite(v) for v in values):
        raise ValueError('ETABS returned nonfinite coordinates')
    return values


def read_etabs_wall_profile(export_dir, *, sap=None):
    """Optional direct ETABS read-only cross-check. No OpenFile/Save/RunAnalysis.

    Connect ONLY to the existing current instance; fail if the displayed
    EDB does not match the original export source. ETABS is not required for
    the primary OpenSees sync. A height-varying footprint still blocks Aw.

    [REF docs/source/components/inputs/opensees_nbc_sync.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    folder = require_unlinked_export_path(export_dir).resolve()
    expected=_source_edb_path(folder)
    if not expected:
        raise ValueError('Missing original EDB reference in current OpenSees export')
    if sap is None:
        import comtypes.client
        try:
            helper=comtypes.client.CreateObject('ETABSv1.Helper')
            sap=helper.GetObject('CSI.ETABS.API.ETABSObject').SapModel
        except Exception:
            sap=comtypes.client.GetActiveObject('CSI.ETABS.API.ETABSObject').SapModel
    filename=sap.GetModelFilename()
    if isinstance(filename,(list,tuple)):filename=filename[0]
    if not filename or str(Path(str(filename)).resolve()).casefold()!=str(Path(expected).resolve()).casefold():
        raise ValueError('ETABS active EDB differs from OpenSees export source; no fallback imported. '
                         f'Active={filename!r}, expected={expected!r}')
    # Do not change the live ETABS display units unless they can be restored.
    # [REF docs/source/components/inputs/opensees_nbc_sync.py.md]
    original_units=sap.GetPresentUnits()
    if isinstance(original_units,(list,tuple)):
        original_units=original_units[0] if original_units else None
    if (isinstance(original_units,bool) or
            not isinstance(original_units,int) or original_units<=0):
        raise RuntimeError("Cannot establish original ETABS display units")
    source_sha = _hash(expected)
    patches=[];errors=[];skipped=0
    try:
        ret=sap.SetPresentUnits(6)  # kN-m-C; restore in finally
        if isinstance(ret,int) and ret!=0:raise RuntimeError('Cannot set ETABS kN-m-C read units')
        names=sap.AreaObj.GetNameList()
        names=next((part for part in names if isinstance(part,(list,tuple))
                    and part and all(isinstance(v,str) for v in part)),[])
        for name in names:
            try:
                prop=sap.AreaObj.GetProperty(name)
                prop=next((v for v in prop if isinstance(v,str) and v.strip()),'')
                if not prop:continue
                wall=sap.PropArea.GetWall(prop)
                if len(wall)<4 or not isinstance(wall[3],(float,int)):continue
                thickness=float(wall[3])
                if not .001<thickness<10:continue
                pnames=sap.AreaObj.GetPoints(name)
                pnames=next((v for v in pnames if isinstance(v,(tuple,list))
                            and len(v)>=3 and all(isinstance(p,str) for p in v)),[])
                if len(pnames)<3:continue
                xyz=[_etabs_numeric_triplet(sap.PointObj.GetCoordCartesian(p)) for p in pnames]
                xx=[v[0] for v in xyz];yy=[v[1] for v in xyz];zz=[v[2] for v in xyz]
                dx=max(xx)-min(xx);dy=max(yy)-min(yy)
                if dx>1e-6 and dy<1e-6:axis='X';plane=round(yy[0],6);start=min(xx);end=max(xx)
                elif dy>1e-6 and dx<1e-6:axis='Y';plane=round(xx[0],6);start=min(yy);end=max(yy)
                else:
                    skipped+=1;continue
                patches.append((axis,plane,thickness,start,end,min(zz),max(zz)))
            except Exception as exc:
                errors.append(f'ETABS area {name}: {exc}')
        if not patches:raise ValueError('No axis-aligned ETABS wall panels available')
        model=json.loads((folder/'OpenSees_Complete_Model_Data_V118.json').read_text(encoding='utf-8-sig'))
        base=float(model.get('base_z_m',min(p[5] for p in patches)))
        levels=sorted(float(g['master_xyz'][2]) for g in model.get('diaphragms',[])
                      if float(g['master_xyz'][2])>base+1e-6)
        if not levels:raise ValueError('No OpenSees first-storey diaphragm elevation')
        first=levels[0]
        H=max(levels)-base
        clipped=[p for p in patches if p[5]>=base-1e-6 and p[6]<=first+1e-6]
        result=_wall_aw_profile(H,base,first,clipped)
        if _hash(expected) != source_sha:
            raise ValueError("Source EDB bytes changed during the ETABS geometry read")
        return {'source':'READ_ONLY_ETABS_OAPI','source_edb':expected,
                'source_edb_sha256':source_sha,
                'edb_fingerprint_scope':'ON_DISK_BYTES_ONLY',
                'profile':result,'skipped_nonorthogonal':skipped,
                'errors':errors[:100], 'status':('UNIFORM_CANDIDATE_REVIEW_REQUIRED'
                  if result['uniform_footprint'] else 'NONUNIFORM_OPENINGS_REVIEW_REQUIRED')}
    finally:
        # A restoration failure must not be reported as a successful read.
        restored=sap.SetPresentUnits(original_units)
        if isinstance(restored,int) and restored!=0:
            raise RuntimeError("Cannot restore original ETABS display units")


def export_wall_grouping_review_template(export_dir, state):
    """[REF docs/source/components/inputs/grouped_wall_aw.py.md]
    Export source-matched *unapproved* wall grouping template for review.
    The auto-consumed manifest has a different filename: this operation
    never creates or approves wall groups on the engineer's behalf.
    """
    from components.inputs.grouped_wall_aw import INPUT_NAME
    snap=_source_snapshot(export_dir, state)
    source = snap['source_edb']
    if not source or not Path(source).is_file():
        raise FileNotFoundError("Original selected EDB must exist locally")
    source_sha = snap['source_edb_sha256']
    if not source_sha:
        raise ValueError("Original selected EDB fingerprint is unavailable")
    recorded_sha = snap.get('recorded_export_edb_sha256')
    profile=snap.get('wall_aw_profile')
    if not profile or not profile.get('rows'):
        raise ValueError("No first-storey wall slices were exported for grouping review")
    out=require_unlinked_export_path(Path(export_dir)/"REVIEW_MAIN"/"02_ESM")
    destination=require_unlinked_export_path(out/"NBC105_Wall_Grouping_TEMPLATE.json")
    if destination.exists():
        raise FileExistsError("Existing grouping template retained: "+str(destination))
    payload={
        "classification": "UNREVIEWED_TEMPLATE_DO_NOT_AUTO_ADOPT",
        "instructions": (
            "Inspect each first-storey slice and map each structural wall as "
            "one whole connected wall group with axis/plane/thickness/start/end. "
            "Do not assume two piers are coupled solely because close together. "
            "Validate doorway positions and head spandrels from native EDB. "
            "When genuinely verified, copy only required input keys to " +
            INPUT_NAME + " at the selected ETABS export root. "
            "The recorded export digest is separate from the current EDB file digest. "
            "Source-matched grouping still requires professional acceptance."
        ),
        "source_edb_sha256": source_sha,
        "recorded_export_edb_sha256": recorded_sha,
        "source_edb_export_digest_verified": recorded_sha == source_sha,
        "assembled_model_sha256": snap["assembled_model_sha256"],
        "limit_state": snap['limit_state'],
        "height_m": float(snap['wall_aw_height_m']),
        "wall_groups": [],
        "source_slice_geometry_for_manual_mapping": profile['rows'],
        "historical_reference_example": snap.get('historical_ubc_seaoc_user_example'),
        "diagnostic_continuous_pier": snap.get('continuous_pier_diagnostic'),
    }
    text = json.dumps(payload, indent=2, allow_nan=False)
    # Keep the digest for the captured geometry even if the same path is reused.
    if _hash(source) != source_sha:
        raise ValueError("Source EDB bytes changed after the grouping snapshot")
    out.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(destination)
    with destination.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return destination


def export_sync_report(report, output_dir, template=None):
    """Write local JSON + a NEW Excel copy; original source never overwritten. [REF docs/source/components/inputs/opensees_nbc_sync.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    from openpyxl import Workbook,load_workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    output=require_unlinked_export_path(output_dir)
    json_path=require_unlinked_export_path(output/'NBC105_OpenSees_Input_Sync.json')
    excel_path=require_unlinked_export_path(output/'NBC105_OpenSees_Input_Sync.xlsx')
    if any(path.exists() or path.is_symlink() for path in (json_path,excel_path)):
        raise FileExistsError('Sync evidence exists; choose a new output folder to retain provenance')
    # Validate JSON before saving the workbook.
    report_json=json.dumps(report,indent=2,default=str,allow_nan=False)
    if template:
        require_unlinked_export_path(template)
    wb=load_workbook(template) if template else Workbook()
    if template and Path(template).resolve()==excel_path.resolve():
        raise ValueError('Input template and output paths must differ')
    if not template:wb.active.title='Workbook Notes'
    name='OpenSees Source Sync'
    if name in wb.sheetnames or 'Source Review Notes' in wb.sheetnames:
        wb.close()
        raise ValueError('Template already contains OpenSees sync; do not overwrite')
    ws=wb.create_sheet(name,0)
    rows=[
        ('OPENSees-FIRST NBC 105 INPUT SYNCHRONIZATION','SOURCE EVIDENCE ONLY'),
        ('Limit state',report['limit_state']),
        ('Source EDB',report['source_edb']),
        ('Model SHA256',report['assembled_model_sha256']),
        ('Story weight SHA256',report['story_weights_sha256']),
        ('Storeys',report['story_count']),
        ('Seismic H (m)',report['seismic_height_m']),
        ('Directional wall index','X','Y'),
        ('Candidate Aw (m²)',report['aw_candidate_m2']['X'],report['aw_candidate_m2']['Y']),
        ('Evidence status',report['aw_evidence']['X']['status'],report['aw_evidence']['Y']['status']),
        ('Rayleigh period (s)',report['rayleigh_s']['X'],report['rayleigh_s']['Y']),
        ('Continuous-pier diagnostic Aw (m²)',
         (report.get('continuous_pier_diagnostic') or {}).get('aw_candidate_m2',{}).get('X'),
         (report.get('continuous_pier_diagnostic') or {}).get('aw_candidate_m2',{}).get('Y')),
        ('Reviewed source-matched grouped Aw (m²)',
         (report.get('grouped_wall_aw_review') or {}).get('aw_candidate_m2',{}).get('X'),
         (report.get('grouped_wall_aw_review') or {}).get('aw_candidate_m2',{}).get('Y')),
        ('USER SELECTED: 2 connected 12m X walls + 3 solid Y walls (m²)',
         (report.get('selected_two_12m_aw_reference') or {}).get('X'),
         (report.get('selected_two_12m_aw_reference') or {}).get('Y')),
        ('PREVIOUS METHOD: 4 independent 6m X panels (m²)',
         (report.get('historical_ubc_seaoc_user_example') or {}).get('X'),
         (report.get('historical_ubc_seaoc_user_example') or {}).get('Y')),
        ('Export node geometry verification',
         (report.get('source_node_wall_geometry_verification') or {}).get(
             'classification','NOT_VERIFIED'),
         (report.get('grouped_wall_aw_review') or {}).get('policy','')),
        ('Grouped wall status',
         (report.get('grouped_wall_aw_review') or {}).get('status',
                  'NO_SOURCE_MATCHED_GROUP_MANIFEST'),
         report.get('grouped_wall_aw_error') or ''),
        ('REFERENCE: UBC 1997 §1628/§1630.2.2 and SEAOC Vol I Example 19',
         'Historical net-minimum-area and gross-length analogy, NOT NBC acceptance'),
        ('REVIEW REQUIRED',
         'Verify original ULS/SLS EDB, first-storey door/spandrel grouping; '
         'continuous piers and illustrative values are not accepted NBC Aw.')
    ]
    for row in rows:ws.append(list(row))
    ws.append([])
    ws.append(['Wall slice z-bottom (m)','z-top (m)','Aw-X candidate (m²)','Aw-Y candidate (m²)','X piers','Y piers'])
    for p in (report.get('wall_aw_profile') or {}).get('rows',[]):
        ws.append([p['z_bottom_m'],p['z_top_m'],p['aw_x_m2'],p['aw_y_m2'],
                   p['x_segment_count'],p['y_segment_count']])
    ws.append([])
    ws.append(['OPENING REDUCTION: gross projected versus continuous-through-height'])
    for axis,items in (report.get('opening_reduction_audit') or {}).get('axes',{}).items():
        ws.append([axis,'Gross Aw (m²)',items['gross_projected_Aw_m2'],
                   'Continuous Aw (m²)',items['continuous_pier_Aw_m2'],
                   'Excluded (m²)',items['excluded_noncontinuous_Aw_m2']])
    ws.append([])
    ws.append(['ETABS ↔ OpenSees wall-pier geometry crosscheck'])
    cross=report.get('geometry_crosscheck') or {}
    ws.append(['Status',cross.get('status'),'Slices checked',cross.get('checked_slices'),
               'Tolerance (m)',cross.get('tolerance_m')])
    for mismatch in cross.get('mismatches',[])[:100]:
        ws.append(['Mismatch',str(mismatch)])
    ws.append([])
    ws.append(['CONTINUOUS THROUGH-HEIGHT PIER DIAGNOSTIC — NOT CODE ACCEPTED'])
    for seg in (report.get('continuous_pier_diagnostic') or {}).get('continuous_segments',[]):
        ws.append(['FULL HEIGHT',seg['axis'],seg['plane_m'],seg['start_m'],
                   seg['end_m'],seg['thickness_m'],seg['wall_length_m'],
                   seg['Aw_contribution_m2']])
    ws.append([])
    ws.append(['Axis','Plane (m)','Start (m)','End (m)','Thickness (m)','Length (m)','Aw contribution (m²)','z-bottom','z-top'])
    for p in (report.get('wall_aw_profile') or {}).get('rows',[]):
        for seg in p['segments']:
            ws.append([seg['axis'],seg['plane_m'],seg['start_m'],seg['end_m'],
                       seg['thickness_m'],seg['wall_length_m'],seg['Aw_contribution_m2'],
                       p['z_bottom_m'],p['z_top_m']])
    notes=wb.create_sheet('Source Review Notes')
    for line in report['notes']:notes.append([str(line)])
    for col,width in [('A',37),('B',55),('C',32),('D',20),('E',20),('F',20),('G',24)]:
        ws.column_dimensions[col].width=width
    ws.freeze_panes='B8'
    for rownum in (1,8,14):
        for cell in ws[rownum]:
            cell.fill=PatternFill('solid',fgColor='17365D')
            cell.font=Font(color='FFFFFF',bold=True)
            cell.alignment=Alignment(wrap_text=True)
    ws.sheet_view.showGridLines=False
    notes.column_dimensions['A'].width=115
    notes.sheet_view.showGridLines=False
    # Existing Calculator formulas and ETABS result tables are intentionally
    # preserved without replacement; the new sheet carries candidates.
    output.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(excel_path)
    require_unlinked_export_path(json_path)
    # Exclusive creation protects previous evidence, not a multi-file transaction.
    try:
        with excel_path.open("xb") as stream:
            wb.save(stream)
        with json_path.open("x", encoding="utf-8") as stream:
            stream.write(report_json)
    finally:
        wb.close()
    return json_path,excel_path



def write_local_aw_review(report, output_dir):
    """[REF docs/source/components/inputs/grouped_wall_aw.py.md]
    Keep a versioned, machine-readable Aw decision beside the selected
    analysis results, with a pointer to the exact source model SHA256.
    It marks the geometry-review step complete without claiming physical
    ETABS/structural equivalence or official NBC design acceptance.
    """
    from datetime import datetime, timezone
    root=require_unlinked_export_path(output_dir)
    selected=report.get("grouped_wall_aw_review") or {}
    reviewed=(selected.get("status")==
              "EXPORT_NODE_GEOMETRY_MATCHED_12M_X_WALL_POLICY")
    previous=report.get("historical_ubc_seaoc_user_example") or {}
    diagnostic=(report.get("continuous_pier_diagnostic") or {}).get(
        "aw_candidate_m2") or {}
    record={
        "decision":"THESIS_20261112_TWO_CONNECTED_12M_X_WALLS",
        "geometry_review":"COMPLETE_FROM_EXPORTED_SOURCE_NODES" if reviewed
                          else "BLOCKED_INCOMPLETE",
        "code_acceptance":"NOT_CERTIFIED",
        "native_etabs_equivalence":"NOT_CERTIFIED",
        "source_edb":report.get("source_edb"),
        "source_edb_sha256":selected.get("source_edb_sha256"),
        "assembled_model_sha256":report.get("assembled_model_sha256"),
        "limit_state":report.get("limit_state"),
        "height_m":report.get("wall_aw_height_m"),
        "selected_aw_m2":selected.get("aw_candidate_m2") if reviewed else None,
        "former_four_6m_panel_aw_m2":{"X":previous.get("X"),"Y":previous.get("Y")},
        "continuous_pier_weighted_diagnostic_aw_m2":diagnostic,
        "exported_wall_node_geometry":report.get(
            "source_node_wall_geometry_verification"),
        "wall_grouping_error":report.get("grouped_wall_aw_error"),
        "source_references":[
            "NBC 105:2025 section 5.1.2 - governing formula",
            "UBC 1997 sections 1628 and 1630.2.2 - historical definitions",
            "SEAOC 1997 UBC Design Manual Vol I Example 19 - perforated wall",
            "SEAOC Blue Book 2019 Article 04.03.010 - RC wall applicability",
            "Balkaya and Kalkan (2004) DOI:10.1016/j.engstruct.2004.07.005",
            "Goel and Chopra (1998) DOI:10.1061/(ASCE)0733-9445(1998)124:4(426)",
        ],
        "generated_at_utc":datetime.now(timezone.utc).isoformat(),
    }
    path=require_unlinked_export_path(root/"AwX_Node_Geometry_Decision_20261112.json")
    md=require_unlinked_export_path(root/"AW_ENGINEERING_DECISION.md")
    # Preflight both evidence destinations before publishing either.
    # [REF docs/source/components/inputs/opensees_nbc_sync.py.md]
    for destination in (path, md):
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Existing Aw review evidence retained: "+str(destination))
    record_json = json.dumps(record, indent=2, allow_nan=False)
    lines=[
        "# Aw Validation — 12m structural-wall grouping",
        "",
        "**Node geometry review: "+record["geometry_review"]+"**",
        "",
        "Source EDB: "+str(record["source_edb"]),
        "Assembled model SHA256: "+str(record["assembled_model_sha256"]),
        "Limit state: "+str(record["limit_state"]),
        "Method: minimum net first-storey horizontal concrete area combined "
        "with the overall length of each connected structural wall.",
        "",
        "| Calculation | X Aw (m²) | Y Aw (m²) |",
        "|---|---:|---:|",
        "| Selected 2×12m X walls | "+str((record["selected_aw_m2"] or {}).get("X"))+
        " | "+str((record["selected_aw_m2"] or {}).get("Y"))+" |",
        "| Historical 4×6m X panels | "+str(previous.get("X"))+" | "+
        str(previous.get("Y"))+" |",
        "| Continuous full-storey piers (diagnostic) | "+
        str(diagnostic.get("X"))+" | "+str(diagnostic.get("Y"))+" |",
        "",
        "No source EDB, original workbook, wall stiffness or element connectivity "
        "was modified by this calculation.",
        "",
        "**Outstanding:** Independent native ETABS source integrity, exact "
        "wall/reinforcement connectivity and physical response equivalence "
        "must still be checked before NBC design acceptance.",
    ]
    root.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(path)
    require_unlinked_export_path(md)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(record_json)
    with md.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines)+"\n")
    return path,md


def synchronize(export_dir,state='ULS',template=None,output_dir=None,etabs_fallback=False):
    """Build the source snapshot, run optional ETABS cross-check and assemble the sync report. [REF docs/source/components/inputs/opensees_nbc_sync.py.md (software rule; no external source)]"""
    report=_source_snapshot(export_dir,state)
    if etabs_fallback:
        try:
            fallback=read_etabs_wall_profile(export_dir)
            report['etabs_fallback']=fallback
            if report.get('wall_aw_profile') is not None:
                model_source_sha = report.get('source_edb_sha256')
                etabs_source_sha = fallback.get('source_edb_sha256')
                if not model_source_sha or not etabs_source_sha:
                    audit = {
                        'status': 'SOURCE_IDENTITY_UNVERIFIED',
                        'reason': 'Both profiles require an original EDB fingerprint.',
                    }
                elif model_source_sha != etabs_source_sha:
                    audit = {
                        'status': 'SOURCE_IDENTITY_MISMATCH',
                        'reason': 'The OpenSees snapshot and ETABS read used different EDB bytes.',
                    }
                elif report.get('recorded_export_edb_sha256') != model_source_sha:
                    audit = {
                        'status': 'SOURCE_IDENTITY_UNVERIFIED',
                        'reason': 'The assembled export has no matching recorded EDB fingerprint.',
                    }
                else:
                    audit = compare_wall_profiles(report['wall_aw_profile'], fallback['profile'])
                    if fallback.get('errors') or fallback.get('skipped_nonorthogonal'):
                        audit['status'] = 'INCOMPLETE_ETABS_EXTRACTION'
                        audit['reason'] = ('ETABS skipped/failed area objects: '
                                           + str(fallback.get('errors', [])[:5]))
                report['geometry_crosscheck']=audit
                # Source confidence is upgraded only for full matching
                # projected geometry, not for arbitrary comparable Aw numbers.
                for axis in ('X','Y'):
                    report['aw_evidence'][axis]['geometry_crosscheck']=audit['status']
                    report['aw_evidence'][axis]['code_accepted']=False
        except Exception as exc:
            report['etabs_fallback']={'status':'NOT_AVAILABLE','reason':str(exc)}
            report['geometry_crosscheck']={
                'status':'NOT_AVAILABLE','reason':str(exc)}
    if output_dir is None:
        output_dir=analysis_output_folder(export_dir,state,stage='ESM')/'NBC105_Input_Sync'
    review_dir=require_unlinked_export_path(Path(output_dir)/"REVIEW_MAIN"/"02_ESM"/"Aw_Validation")
    for name in ("AwX_Node_Geometry_Decision_20261112.json",
                 "AW_ENGINEERING_DECISION.md"):
        destination=require_unlinked_export_path(review_dir/name)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Existing Aw review evidence retained: "+str(destination))
    paths=export_sync_report(report,output_dir,template=template)
    write_local_aw_review(report,review_dir)
    return report,paths


def main(argv=None):
    """Parse command-line arguments and run the NBC input synchronization. [REF docs/source/components/inputs/opensees_nbc_sync.py.md (software rule; no external source)]"""
    import argparse
    p=argparse.ArgumentParser(description='OpenSees-first NBC input audit; optional read-only ETABS fallback')
    p.add_argument('--export',required=True,help='Current ETABS-to-OpenSees export directory')
    p.add_argument('--state',choices=['ULS','SLS'],default='ULS')
    p.add_argument('--template',help='Optional source NBC calculator .xlsx; preserved in new output copy')
    p.add_argument('--output',help='Fresh local audit output folder')
    p.add_argument('--etabs-fallback',action='store_true',help='Attach to existing matching EDB read-only')
    args=p.parse_args(argv)
    report,paths=synchronize(args.export,args.state,args.template,args.output,args.etabs_fallback)
    print(json.dumps({'state':report['limit_state'],'aw_evidence':report['aw_evidence'],
        'rayleigh_s':report['rayleigh_s'],'files':list(map(str,paths)),
        'classification':report['classification']},indent=2))


if __name__=='__main__':
    main()
