"""Populate known inputs with provenance; never reinterpret empirical T as eigen T."""

__release__ = '134'
from pathlib import Path
import json
import math

from components.shared.file_hashing import sha256_file


def _runtime_repo_root():
    """Repository/runtime root in both direct-module and exec facade contexts.

    Root-level compatibility facades set _component_source to the actual
    components/<package>/<module>.py. __file__ alone then names the facade
    and its parents[2] would point outside the active project.
    """
    from components.shared.repository_paths import runtime_repo_root
    return runtime_repo_root(__file__, globals().get("_component_source"))



def workbook_adopted_period(height_m, aw_m2, rayleigh_s, factor=1.25):
    """[REF NBC105-2025 §5.1, printed p. 28]
    Return ``(period_s, note)``: lesser of Rayleigh and 1.25 x empirical.

    A workbook factor other than the fixed NBC 105:2025 §5.1.3 value of 1.25
    is not applied: the period is None and the note is a DEVIATION message.
    """
    from components.nbc105.clause_05_dynamic_characteristics import (
        amplified_period_s, empirical_period_s, period_factor_deviation)
    deviation = period_factor_deviation(factor)
    if deviation:
        return None, deviation + '; period field left unset'
    empirical = empirical_period_s(height_m, 'concrete shear-wall', aw_m2)
    return min(amplified_period_s(empirical), float(rayleigh_s)), None


def matching_modal_reference(folder, state, model_sha, *,
                             support_case=None, seismic_mass_policy=None,
                             config_sha=None, stiffness_basis=None,
                             compatible_fingerprints=None):
    """[REF docs/source/components/inputs/analysis_autofill.py.md]
    Read a saved modal result only for this model, state and selected policies.

    Both support restraints and seismic mass operator affect eigenmodes.
    A legacy result without required policy evidence is not compatible with
    a current LTHA selected policy; no filename/mtime fallback can override it.
    """
    from components.inputs.output_contract import (
        inspect_case_manifest, modal_run_requires_manifest, read_saved_modal_result)
    from components.inputs.output_layout import result_roots
    from components.model.support_case_contract import normalize_support_case

    state=str(state).strip().upper()
    if state not in ("ULS","SLS") or not model_sha:
        return None
    selected_support = normalize_support_case(support_case) if support_case is not None else None
    selected_mass = str(seismic_mass_policy).strip().upper() if seismic_mass_policy is not None else None
    if selected_mass is not None and selected_mass not in ("SOURCE_DISTRIBUTED","STORY_LUMPED_NBC"):
        return None
    candidates = {}
    for root in result_roots(folder,stages=("MODAL",)):
        for filename in ("NBC105_Modal_V111.json", f"NBC105_Modal_{state}_V127.json"):
            for path in root.rglob(filename):
                candidates[path] = ("MODAL", path.parent.parent)
    if config_sha and stiffness_basis and compatible_fingerprints:
        for root in result_roots(folder, stages=("MRSM",), include_legacy=False):
            pattern = f"RUNS/{state}/**/02_RESULTS/Modal_Reference/{state}/SEISMIC_SOURCE/NBC105_Modal_V111.json"
            for path in root.glob(pattern):
                candidates[path] = ("MRSM", path.parents[4])
    excluded={"06_review","review_snapshots","organized_results","seismic_review_packages",
              "07_export_zip","90_upload_packages","modal_reference"}
    eligible=[]
    for path, (stage, run) in candidates.items():
        blocked = excluded if stage == "MODAL" else excluded - {"modal_reference"}
        if any(part.casefold() in blocked for part in path.parts):
            continue
        managed_modal = stage == "MODAL" and modal_run_requires_manifest(run)
        if managed_modal and path.parent.name != "02_RESULTS":
            continue
        evidence = None
        if stage == "MRSM" or managed_modal or (run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").exists():
            evidence = inspect_case_manifest(run, expected_stage=stage)
            if (not evidence["valid"] or evidence["solver_status"] != "COMPLETED_SOLVER_ONLY"
                    or evidence.get("state") != state
                    or evidence.get("model_sha256") not in (None, model_sha)):
                continue
        try:
            data, _ = read_saved_modal_result(path, case_manifest=evidence)
            mtime = path.stat().st_mtime_ns
        except (OSError,ValueError,TypeError):
            continue
        if (not isinstance(data,dict)
                or data.get("model_sha256")!=model_sha
                or data.get("limit_state")!=state
                or not isinstance(data.get("rows"),list)
                or not data["rows"]):
            continue
        if config_sha is not None and data.get("model_config_sha256") != config_sha:
            continue
        basis = data.get("modal_model_basis_audit")
        if stiffness_basis is not None and (
                not isinstance(basis, dict) or basis.get("case_stiffness_basis") != stiffness_basis):
            continue
        if compatible_fingerprints is not None and not any(
                isinstance(data.get(key), str) and data[key] in compatible_fingerprints
                for key in ("modal_numeric_sha256", "implementation_sha256")):
            continue
        if compatible_fingerprints is not None and "modal_builder_sha256" in data and (
                not isinstance(data["modal_builder_sha256"], str)
                or data["modal_builder_sha256"] not in compatible_fingerprints):
            continue
        # Legacy standalone modal runners always selected SEISMIC_SOURCE.
        # The MRSM cache must explicitly attest its executions' load basis.
        default_gravity = "SEISMIC_SOURCE" if stage == "MODAL" else None
        if data.get("gravity_profile", default_gravity) != "SEISMIC_SOURCE":
            continue
        if selected_support is not None:
            evidence=data.get("selected_support_case_verification")
            if (not isinstance(evidence,dict)
                    or evidence.get("selected_profile")!=selected_support
                    or evidence.get("status")!="MATCHED_SELECTED_CASE_NOT_NATIVE_EQUIVALENT"):
                continue
        if selected_mass is not None and data.get("seismic_mass_policy") != selected_mass:
            continue
        eligible.append((mtime, str(path), path))
    return max(eligible, default=(0, "", None))[2]


def _read_modal_reference(path):
    from components.inputs.output_contract import read_saved_modal_result

    if path is None:
        return None
    try:
        data, _ = read_saved_modal_result(path)
    except (OSError, ValueError):
        return None
    return data


def clear_history_reference(gui, reason):
    """Clear obsolete automatic history periods and provenance.

    [REF docs/source/components/inputs/analysis_autofill.py.md]
    This resets GUI state only, not source data or a numerical model.
    """
    for attr, value in getattr(gui, "_history_autofill_values", {}).items():
        variable=getattr(gui,attr,None)
        if variable is not None and variable.get() == value:
            variable.set('')
    gui._history_autofill_values = {}
    gui.modal_reference_status=dict(usage='NOT_VERIFIED',reason=str(reason))
    gui.project_input_audit=dict(values={},notes=[str(reason)],
                                 modal_reference_status=gui.modal_reference_status)


def _modal_history_periods(result, mode_count, notes):
    from components.shared.eigen_solver import validated_mode_count

    rows = {}
    for row in result["rows"]:
        try:
            mode = validated_mode_count(row["mode"])
            period = float(row["period_s"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(period) and period > 0:
            rows[mode] = (period, row)
    periods = {}
    for axis in ("X", "Y"):
        key = "U" + axis + "_cumulative_percent"
        for mode, (period, row) in sorted(rows.items()):
            try:
                participation = float(row[key])
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(participation) and participation >= 90:
                periods["tn" + axis.lower()] = str(period)
                notes.append(f"{axis} Tn from mode {mode} at {participation:.6g}% cumulative {axis} mass.")
                break
        else:
            notes.append(f"{axis} modal mass did not reach 90%. Supply a reviewed directional Tn.")

    try:
        count = validated_mode_count(mode_count, name="modes to check")
    except ValueError:
        notes.append("Enter a valid mode count to load the Rayleigh calibration periods.")
        return periods
    band = [period for mode, (period, _) in rows.items() if mode <= count]
    if len(band) == count and min(band) < max(band):
        periods.update(p1=str(max(band)), p2=str(min(band)))
        notes.append(f"Rayleigh calibration periods use the saved elastic eigenperiod range for modes 1–{count}.")
    else:
        notes.append(f"Rayleigh calibration requires distinct periods and complete modal coverage for modes 1–{count}.")
    return periods


def _modal_mismatch_reason(folder, state, model_sha, config_sha, fingerprints):
    """Say WHICH check rejected the saved modal results, so blank period fields are explained. GUI note only."""
    try:
        from components.inputs.output_contract import read_saved_modal_result
        found = same_model = 0; code_mismatch = config_mismatch = 0
        for root in result_roots(folder, stages=("MODAL",)):
            for path in root.rglob("NBC105_Modal_*.json"):
                try:
                    data, _ = read_saved_modal_result(path)
                except (OSError, ValueError, TypeError):
                    continue
                if not isinstance(data, dict) or data.get("limit_state") != state:
                    continue
                found += 1
                if data.get("model_sha256") != model_sha:
                    continue
                same_model += 1
                if config_sha is not None and data.get("model_config_sha256") != config_sha:
                    config_mismatch += 1
                elif fingerprints is not None and not any(
                        isinstance(data.get(k), str) and data[k] in fingerprints
                        for k in ("modal_numeric_sha256", "implementation_sha256")):
                    code_mismatch += 1
        if not found:
            return "PERIODS BLANK because: no saved modal result for limit state " + str(state) + " exists under this export."
        if not same_model:
            return ("PERIODS BLANK because: " + str(found) + " saved modal result(s) belong to a different model export (model SHA-256 differs); "
                    "run Modal on this export.")
        if code_mismatch:
            return ("PERIODS BLANK because: " + str(code_mismatch) + " saved modal result(s) for this model were made with a different version of the modal "
                    "numerical source files (assembly, solver stack, definitions, modal analysis, analysis basis); re-run Modal, or register the "
                    "digest in NUMERICAL_INPUT_COMPATIBILITY_V132.json after review.")
        if config_mismatch:
            return "PERIODS BLANK because: saved modal result(s) used a different model configuration (config SHA-256 differs)."
        return "PERIODS BLANK because: saved modal result(s) differ in support case, mass policy, stiffness basis or run manifest."
    except Exception as exc:  # explanation must never break the refresh
        return "PERIODS BLANK; reason unavailable: " + type(exc).__name__


def populate_linear(gui, folder):
    """Fill linear-analysis input fields from the selected source files. [REF docs/source/components/inputs/analysis_autofill.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    from OpenSees_Project_Inputs_V123 import import_project_inputs
    folder=Path(folder)
    clear_history_reference(gui,'No matching current modal reference loaded.')
    from components.nbc105.clause_05_dynamic_characteristics import RC_DUAL_SHEAR_WALL_ROW
    inputs=import_project_inputs(_runtime_repo_root(),folder,gui.ls.get(),
                                 structural_system_row=RC_DUAL_SHEAR_WALL_ROW)
    inputs['modal_reference_status']=gui.modal_reference_status
    gui.project_input_audit=inputs;v=inputs['values']
    periods = {}
    for axis in ('x','y'):
        value=v.get('workbook_adopted_t'+axis)
        if value is not None:
            periods['t1'+axis] = str(value)
            inputs['notes'].append(axis.upper()+' T1 imported as workbook adopted design-period reference; confirm for this current model.')
    datafile=folder/'OpenSees_Complete_Model_Data_V118.json'
    model_sha = config_sha = stiffness_basis = fingerprints = None
    if datafile.is_file():
        from components.modal.analysis import modal_model_basis_report
        from components.model.load_and_diaphragm_audit import implementation_digest, modal_numeric_digest

        data=json.loads(datafile.read_text(encoding='utf-8-sig'))
        H=max(p[2] for p in data['nodes'].values())-data['base_z_m']
        for axis in ('x','y'):
            if 'aw'+axis in v and 'rayleigh_t'+axis in v:
                period,deviation=workbook_adopted_period(H,v['aw'+axis],v['rayleigh_t'+axis],v.get('period_factor',1.25))
                if deviation:
                    periods.pop('t1'+axis, None)
                    inputs['notes'].append(axis.upper()+' '+deviation)
                else:periods['t1'+axis] = f'{period:.9g}'
        model_sha = sha256_file(datafile)
        config_path = folder / 'OpenSees_Complete_Model_Config_V118.json'
        if config_path.is_file():
            config = json.loads(config_path.read_text(encoding='utf-8-sig'))
            config_sha = sha256_file(config_path)
            stiffness_basis = modal_model_basis_report(data, config, gui.ls.get())["case_stiffness_basis"]
        repo = _runtime_repo_root()
        compatibility_path = repo / 'NUMERICAL_INPUT_COMPATIBILITY_V132.json'
        compatibility = (json.loads(compatibility_path.read_text(encoding='utf-8-sig'))
                         if compatibility_path.is_file() else {})
        content_fingerprint = modal_numeric_digest(repo, source_line_ending=b'\n')
        runtime = folder / 'OpenSees_Runtime_V118'
        fingerprints = {content_fingerprint, modal_numeric_digest(repo),
                        modal_numeric_digest(repo, source_line_ending=b'\r\n'),
                        implementation_digest(repo), *compatibility}
        if (runtime / 'OpenSees_Complete_Export_V118.py').is_file():
            assembly = runtime / 'components' / 'model' / 'assembly.py'
            if assembly.is_file() and (
                    modal_numeric_digest(runtime, source_line_ending=b'\n') == content_fingerprint):
                fingerprints.add(modal_numeric_digest(runtime))
            else:
                fingerprints.clear()
                inputs['notes'].append('The bundled assembly runtime differs from the active modal solver. Refresh the export runtime and rerun Modal before importing periods.')
    modal=matching_modal_reference(
        folder,gui.ls.get(),model_sha,
        support_case=gui.support_case.get() if hasattr(gui,"support_case") else "PHYSICAL_32",
        seismic_mass_policy=(gui.seismic_mass_policy.get()
                             if hasattr(gui,"seismic_mass_policy")
                             else "SOURCE_DISTRIBUTED"),
        config_sha=config_sha, stiffness_basis=stiffness_basis,
        compatible_fingerprints=fingerprints)
    result = _read_modal_reference(modal)
    if result is None:
        inputs['notes'].append(_modal_mismatch_reason(folder, gui.ls.get(), model_sha, config_sha, fingerprints))
        inputs['notes'].append(
            'Run Modal on the selected elastic model with the same limit state, '
            'support case and mass policy, then refresh. No saved modal or MRSM '
            'eigen result matches the current model, stiffness and numerical implementation.')
    else:
        inputs['notes'].append('Modal input reference: '+str(modal))
        gui.modal_reference_status=dict(path=str(modal), state_matches=True, model_matches=True,
                                        implementation_matches=True, model_config_sha256=config_sha,
                                        stiffness_basis=stiffness_basis, usage='VERIFIED ELASTIC REFERENCE')
        inputs['modal_reference_status']=gui.modal_reference_status
        periods.update(_modal_history_periods(result, gui.nmodes.get(), inputs['notes']))
        inputs['notes'].append('The history solver checks damping against fresh modes of the executed model.')
    # The MRSM and LTH windows must use the same NBC §5.1.3 adopted
    # directional T1 source. Previously this window cleared T1 X/Y, then
    # relied on project inputs that can be blank when an EDB path differs.
    # [REF components/response_spectrum/model_analysis.py mrsm_period_defaults]
    # [REF NBC105-2025 §5.1.2–5.1.3, printed pp. 28–30] Empirical periods are NOT modal eigenperiods.
    try:
        from components.response_spectrum.model_analysis import mrsm_period_defaults
        directional, period_note = mrsm_period_defaults(folder, v, gui.ls.get())
        for axis in ('x', 'y'):
            candidate = directional.get('T1_' + axis.upper())
            if candidate not in (None, ''):
                number = float(candidate)
                if math.isfinite(number) and number > 0:
                    periods['t1' + axis] = format(number, '.12g')
        inputs['notes'].append('Linear TH directional adopted T1: ' + period_note)
        if 'research comparison only' in period_note.casefold():
            inputs['notes'].append(
                'RESEARCH ONLY: original linked workbook T1 was not derived '
                'from a fresh current-model Rayleigh run. Validate the EDB '
                'identity, Aw and directional periods before accepting TH.')
        if not all(getattr(gui, 't1' + axis).get().strip() or periods.get('t1' + axis)
                   for axis in ('x', 'y')):
            inputs['notes'].append(
                'BLOCKED T1: no complete source-reviewed X/Y periods; '
                'run ESM preliminary Rayleigh X/Y and refresh this window.')
    except Exception as exc:
        inputs['notes'].append(
            'Directional period synchronization failed; T1 fields require '
            'manual reviewed input: ' + str(exc))
    for attr, value in periods.items():
        variable = getattr(gui, attr)
        if not variable.get().strip():
            variable.set(value)
            gui._history_autofill_values[attr] = value
    gui.project_input_audit=inputs
    return inputs


def populate_spectrum(app, gui):
    """Fill response-spectrum input fields from the selected source files. [REF docs/source/components/inputs/analysis_autofill.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    inputs=populate_linear(gui,Path(gui.model.get()).parent)
    values=inputs['values']
    for target,source in [('soil','soil'),('z','Z'),('imp','I'),('rmu','rmu'),('omega','omegau')]:
        if source in values:getattr(app,target).set(str(values[source]))
    if hasattr(app,'omegas') and 'omegas' in values:app.omegas.set(str(values['omegas']))
    for attr in ('t1x','t1y','tnx','tny'):getattr(app,attr).set(getattr(gui,attr).get())
    if hasattr(app,'source_folder'):
        app.source_folder.set(str(Path(gui.model.get()).expanduser().parent))
    if hasattr(app,'period_source'):
        app.period_source.set('Adopted X/Y T1 transferred from selected history-model source; '
                              'NBC §5.1.3 provenance is in the history input audit. '
                              'Elastic modal Tn is independent of adopted T1.')
    app.status.set('Imported current project parameters and matching analysis periods. Review soil evidence and record matching procedure. '+ ' '.join(inputs['notes']))


def populate_available(gui,folder=None,role='linear_model_script'):
    """Fill available analysis input fields from the selected export folder. [REF docs/source/components/inputs/analysis_autofill.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    from OpenSees_Complete_Export_V118 import autoselect_inputs
    folder=Path(folder or (Path(gui.model.get()).parent if hasattr(gui,'model') and gui.model.get() else r'D:/Thesis Opensees/Etabs Nodes Export'))
    old_output=gui.output.get() if hasattr(gui,'output') else ''
    output_is_automatic=bool(getattr(gui,'_output_is_automatic',False))
    try:
        # Synchronize after selection so this also works with exported
        # auto-selectors that only locate the builder and story CSV.
        autoselect_inputs(gui,folder,role)
        model_path = Path(gui.model.get()) if hasattr(gui,'model') and gui.model.get() else None
        if (model_path is not None and model_path.is_file()
                and model_path.resolve().parent==folder.resolve()):
            # A manually selected model in this exact folder remains usable.
            if output_is_automatic and hasattr(gui,'output'):
                from components.inputs.output_layout import export_root_for
                stage='07_NONLINEAR_TIME_HISTORY' if role=='nonlinear_model_script' else '06_LINEAR_TIME_HISTORY'
                gui.output.set(str(export_root_for(model_path.resolve().parent)/stage))
            populate_linear(gui,model_path.resolve().parent)
        else:
            clear_history_reference(gui,'No model builder in the selected export; choose a matching model.')
            if hasattr(gui,'model'):gui.model.set('')
            if hasattr(gui,'stories'):gui.stories.set('')
            if output_is_automatic and hasattr(gui,'output'):gui.output.set('')
        if hasattr(gui,'log') and hasattr(gui.log,'insert'):
            notes=getattr(gui,'project_input_audit',{}).get('notes',[])
            if role=='nonlinear_model_script':notes=notes+['Imported modal values are elastic baseline references; validate nonlinear initial stiffness and retain the calibration/readiness gate.']
            gui.log.insert('end','[INPUT SOURCES] '+str(folder)+'\n'+'\n'.join(notes)+'\n')
    except Exception as exc:
        clear_history_reference(gui,'History input selection failed: '+str(exc))
        if output_is_automatic and hasattr(gui,'output'):gui.output.set('')
        if hasattr(gui,'log') and hasattr(gui.log,'insert'):gui.log.insert('end','[AUTOFILL] '+str(exc)+'\n')
    finally:
        if hasattr(gui,'output') and not output_is_automatic:gui.output.set(old_output)


def populate_site(app,folder=None):
    """[REF docs/source/components/inputs/analysis_autofill.py.md]
    Load site-spectrum T1 from the SAME selected source/state as MRSM.

    NBC-adopted T1 is not an eigenperiod. Never use an unrelated legacy
    workbook value, stale GUI value, or first available modal result.
    """
    from OpenSees_Project_Inputs_V123 import import_project_inputs
    from components.inputs.project_workbooks import source_limit_state
    from components.response_spectrum.model_analysis import mrsm_period_defaults
    if folder is None:
        raise ValueError('Select a current ETABS/OpenSees export folder to load periods.')
    folder=Path(folder).expanduser()
    if not folder.is_dir():
        raise FileNotFoundError('Selected site-spectrum source folder does not exist: '+str(folder))
    source_state,source_note=source_limit_state(folder)
    state=source_state or 'ULS'
    from components.nbc105.clause_05_dynamic_characteristics import RC_DUAL_SHEAR_WALL_ROW
    inputs=import_project_inputs(_runtime_repo_root(),folder,state,
                                 structural_system_row=RC_DUAL_SHEAR_WALL_ROW)
    v=inputs['values']
    if hasattr(app,'source_folder'):
        app.source_folder.set(str(folder))
    for target in ('t1x','t1y','tnx','tny'):
        getattr(app,target).set('')
    if hasattr(app,'omegas') and 'omegas' in v:
        app.omegas.set(str(v['omegas']))
    for target,source in (('soil','soil'),('z','Z'),('imp','I'),
                          ('rmu','rmu'),('omega','omegau')):
        if source in v and v[source] not in (None,''):
            getattr(app,target).set(str(v[source]))
    adopted,note=mrsm_period_defaults(folder,v,state)
    for axis in ('X','Y'):
        candidate=adopted.get('T1_'+axis)
        if candidate not in (None,''):
            try:
                numeric=float(candidate)
            except (TypeError,ValueError) as exc:
                raise ValueError('Invalid source-adopted period T1 '+axis+': '+str(candidate)) from exc
            if not math.isfinite(numeric) or numeric<=0:
                raise ValueError('NBC-adopted T1 '+axis+' must be finite and positive.')
            getattr(app,'t1'+axis.lower()).set(format(numeric,'.15g'))
    if source_state is None:
        inputs['notes'].append('Source EDB limit state unclassified; using ULS as a '
                               'provisional diagnostic only: '+source_note)
    inputs['notes'].append('NBC §5.1.3 adopted X/Y design periods: '+note)
    if any(not getattr(app,'t1'+axis).get() for axis in ('x','y')):
        inputs['notes'].append('T1 unavailable from the selected source; run '
                               'the appropriate ESM/Rayleigh audit or supply '
                               'reviewed current-model parameters.')
    model=folder/'OpenSees_Complete_Model_Data_V118.json'
    model_sha=sha256_file(model) if model.is_file() else None
    modal=matching_modal_reference(folder,state,model_sha)
    result = _read_modal_reference(modal)
    if result is not None:
        for axis in ('X','Y'):
            row=next((r for r in result.get('rows',[]) if
                      float(r.get('U'+axis+'_cumulative_percent') or 0)>=90),None)
            if row:
                value=float(row['period_s'])
                if math.isfinite(value) and value>0:
                    getattr(app,'tn'+axis.lower()).set(str(value))
        inputs['notes'].append('Tn from model-SHA/state-matched '+state+
                               ' elastic modal file: '+str(modal)+
                               '. This is NOT the NBC-adopted design period.')
    else:
        inputs['notes'].append('No model-SHA/state-matched '+state+
                               ' modal reference; Tn remains empty.')
    if hasattr(app,'period_source'):
        app.period_source.set('NBC §5.1.3 T1 ['+state+']: '+note)
    app.status.set('Current export: '+str(folder)+' | '+state+' | '+
                   ' '.join(inputs['notes']))
    app.project_input_audit=inputs
    return inputs


