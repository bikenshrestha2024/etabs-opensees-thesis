"""Model-bound readiness drafts and transparent missing prerequisites."""
from pathlib import Path
import json,hashlib

SIGNED_PDELTA_REPORT = 'OpenSees_IS16700_Initial_PDelta_Results.json'


def _is_reviewed_evidence_reference(value):
    """Only reviewer-supplied source references qualify, never UI placeholders.

    Presence of a discovered local result is not a reviewed source approval.
    This syntactic guard cannot independently authenticate a human review,
    experiment or nonlinear source material calibration.
    """
    from components.model.readiness import is_short_review_placeholder
    if not isinstance(value,str) or not value.strip() or is_short_review_placeholder(value):
        return False
    normalized=value.strip().casefold()
    return not normalized.startswith((
        "available for review:",
        "available for review only:",
        "input / review required:",
        "review required:",
        "missing:",
        "not configured",
    ))


def review_metadata_problems(checks, evidence, reviewers, review_dates):
    """[REF docs/source/components/model/readiness_gui.py.md]
    Validate human-entered reviewer / ISO calendar date for checked items.
    This is a UI documentation gate, not independent source certification.
    """
    from datetime import date
    from components.model.readiness import is_short_review_placeholder
    issues=[]
    for key,flag in checks.items():
        if not flag:
            continue
        if not _is_reviewed_evidence_reference(evidence.get(key, '')):
            issues.append(key+': reviewer-cited evidence reference is required')
        who=str(reviewers.get(key,'')).strip()
        when=str(review_dates.get(key,'')).strip()
        if not who or is_short_review_placeholder(who):
            issues.append(key+': named reviewer is required')
        try:
            if not when or date.fromisoformat(when).isoformat()!=when:
                raise ValueError('not an ISO date')
        except ValueError:
            issues.append(key+': review date must be ISO YYYY-MM-DD')
    return issues


def prepare(model_script,template=None):
    """Create or reuse the model-bound UNAPPROVED draft (shared non-GUI implementation). [REF docs/source/components/model/readiness_gui.py.md (software rule; no external source)]"""
    from components.model.readiness import bind_readiness_draft
    model=Path(model_script).resolve()
    if template is None:
        import components.model.readiness as _r
        for root in (Path(_r.__file__).resolve().parents[2],model.parent,Path.cwd()):
            template=root/'OpenSees_Model_Readiness_Template_V116.json'
            if template.is_file():break
        else:raise FileNotFoundError('OpenSees_Model_Readiness_Template_V116.json not found')
    return bind_readiness_draft(template,model)


def available_evidence(model_script, *, with_metadata=False, config=None):
    """Inventory saved facts; presence never certifies review or calibration.

    with_metadata=True additionally returns a local-only mapping of requirement
    keys to source paths. Historical GUI hint strings remain unchanged.

    [REF docs/source/components/model/readiness_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    model=Path(model_script).resolve();folder=model.parent;out=folder/'OpenSees_Analysis_Results';result={};discovered={}
    from components.inputs.project_workbooks import analysis_output_folder
    def add(key,paths,note):
        found=[str(p.resolve()) for p in paths if p.is_file()]
        if found:
            result[key]='AVAILABLE FOR REVIEW: '+note+' | '+'; '.join(found)
            discovered[key]=found
    add('etabs_topology_and_story_mapping_reviewed',[folder/'OpenSees_Complete_Model_Data_V118.json',folder/'OpenSees_Complete_Story_Masters_V118.csv'],'source geometry / story mapping')
    add('wall_opening_and_coupling_beam_mesh_reviewed',[folder/'OpenSees_Area_Section_Assignment_Audit.json'],'area geometry audit; opening/coupling mesh still needs review')
    add('area_and_frame_gravity_loads_reconciled_to_etabs',[folder/'OpenSees_Load_Conversion_Audit.json',folder/'Gravity_Storey_Load_Breakdown_V131.json'],'load inventory only; load-set completeness and ETABS comparison required')
    add('seismic_mass_reconciled_to_etabs_by_storey',[folder/'OpenSees_Complete_Model_Data_V118.json'],'nodal mass inventory; independent ETABS reconciliation required')
    add('support_conditions_and_foundation_assumptions_reviewed',[folder/'OpenSees_Source_Model_Metadata_V118.json'],'exported restraints; foundation assumptions not certified')
    add('p_delta_and_gravity_preload_completed',[folder/'OpenSees_Complete_Gravity_Check_V118.json'],'saved gravity result; verify nonlinear model identity and P-Delta basis')
    modal_stage=folder/'04_MODAL'/'RUNS'
    modal_canonical=[
        item for state in ('ULS','SLS')
        for layout in ('*','*/*')
        for item in sorted(modal_stage.glob(
            f'{state}/{layout}/02_RESULTS/NBC105_Modal_V111.json'))
    ]
    add('modal_periods_modes_and_mass_participation_reviewed',[
        analysis_output_folder(folder,state)/('Modal_'+state)/'NBC105_Modal_V111.json'
        for state in ('ULS','SLS')
    ]+[out/'Modal_ULS/NBC105_Modal_V111.json',out/'Modal_SLS/NBC105_Modal_V111.json']
      +modal_canonical,
        'saved elastic modal results; not nonlinear initial-stiffness validation')
    add('brace_fvd_brb_case_matches_selected_scenario',[folder/'OpenSees_Complete_Model_Config_V118.json'],'configuration available; scenario needs review')
    add('slab_and_diaphragm_idealization_compatible',[folder/'OpenSees_Complete_Model_Config_V118.json',folder/'LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json'],'configured slab modifiers and constraints; compatibility needs engineering review')
    pdelta_stage=folder/'02_GRAVITY'
    pdelta_candidates=([folder/SIGNED_PDELTA_REPORT]+list(out.glob('*PDelta*.json'))
                       +list(pdelta_stage.glob('RUNS/**/*PDelta*.json'))[:50])
    add('is16700_initial_pdelta_plus_minus_cases_completed',
        pdelta_candidates,'saved elastic results; check all four cases, input fingerprint and nonlinear state transfer')
    lth_stage=folder/'06_LINEAR_TIME_HISTORY'
    add('record_pair_units_scales_and_nbc_limits_reviewed',
        list(out.glob('LTH*/*RunConfig*.json'))
        +list(lth_stage.glob('RUNS/*/*/00_INPUT_SOURCE/*RunConfig*.json'))[:50]
        +list(lth_stage.glob('RUNS/*/*/*/00_INPUT_SOURCE/*RunConfig*.json'))[:50],
        'saved input configuration; unit/spectrum compatibility requires review')
    if config is None:
        cfg=folder/'OpenSees_Complete_Model_Config_V118.json'
        config=json.loads(cfg.read_text(encoding='utf-8-sig')) if cfg.is_file() else {}
    material=config.get('nonlinear_materials_file')
    if material:
        path=Path(material);path=path if path.is_absolute() else folder/path
        add('wall_nonlinear_materials_and_reinforcement_cited_calibrated',[path],'material definitions found; calibration not inferred')
        add('frame_concrete_and_rebar_materials_reviewed',[path],'material definitions found; reinforcement calibration not inferred')
    # The exploratory builder constructs these laws dynamically; its
    # Research_Material_Assignment is NOT a model-bound production material
    # file nor an experimentally calibrated project reinforcement schedule.
    historical=(list(out.glob('**/Research_Material_Assignment_V161.json'))
        +list((folder/'07_NONLINEAR_TIME_HISTORY').glob(
            'RUNS/**/Research_Material_Assignment_V161.json'))[:50])
    if historical:
        result['research_material_transfer_reference_only']=(
            'AVAILABLE FOR REVIEW ONLY: exploratory research-material assignment, '
            'not a calibrated production mapping | '+str(historical[-1]))
    return (result,discovered) if with_metadata else result


def evidence_inventory(model_script):
    """[REF docs/source/components/model/readiness_gui.py.md]
    Read-only evidence index; source existence and SHA are NOT review or approval.
    
    Modal results are compared to the serialized model JSON SHA, not the
    nonlinear Python-builder SHA (different files with different identities).
    """
    from components.model.readiness import READINESS_CHECK_KEYS
    model=Path(model_script).expanduser().resolve()
    if not model.is_file():
        raise FileNotFoundError("No selected nonlinear builder: "+str(model))
    serialized=model.with_name("OpenSees_Complete_Model_Data_V118.json")
    payload_sha=hashlib.sha256(serialized.read_bytes()).hexdigest() if serialized.is_file() else None
    hints,sources=available_evidence(model,with_metadata=True)
    output={}
    for key in READINESS_CHECK_KEYS:
        items=[]
        for raw in sources.get(key,[]):
            path=Path(raw)
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            identity="NOT_ASSERTED"
            details={}
            if path.name.startswith("NBC105_Modal") and path.suffix.lower()==".json":
                try:
                    source=json.loads(path.read_text(encoding="utf-8-sig"))
                    claim=source.get("model_sha256") if isinstance(source,dict) else None
                except (OSError,ValueError,UnicodeError):
                    claim=None
                identity=("MATCHING_SERIALIZED_MODEL" if payload_sha and claim==payload_sha
                          else "MISMATCH" if payload_sha and claim
                          else "UNVERIFIED_NO_MODEL_HASH")
            if path.name == SIGNED_PDELTA_REPORT:
                from components.model.analysis_basis import history_initial_state_evidence
                try:
                    signed=json.loads(path.read_text(encoding='utf-8-sig'))
                except (OSError,ValueError):
                    signed=None
                evidence=history_initial_state_evidence(
                    {"IS16700_INITIAL_PDELTA_RESULTS":signed},linear=False,case_folder=model.parent)
                status=evidence["signed_case_artifacts"]
                if status == "STALE_FOR_CURRENT_MODEL_INPUTS_OR_SAVED_RUNTIME":
                    identity="MISMATCH"
                elif status == "FOUR_CONVERGED_MATCH_CURRENT_INPUTS_AND_SAVED_RUNTIME":
                    identity="MATCHING_ELASTIC_INPUT_FINGERPRINT"
                else:
                    identity="UNVERIFIED_NO_MODEL_HASH"
                fingerprints=sorted({row["input_sha256"] for row in signed.values()
                                     if isinstance(row,dict) and isinstance(row.get("input_sha256"),str)}
                                    ) if isinstance(signed,dict) else []
                signed_detail=evidence["signed_case_detail"]
                details=dict(signed_case_artifacts=status,saved_input_fingerprints=fingerprints,
                             signed_pdelta_state_transfer=evidence["signed_pdelta_state_transfer"],
                             reported_converged_cases=signed_detail.get("required_cases",[])
                             if isinstance(signed_detail,dict) else [],
                             expected_input_sha256=signed_detail.get("expected_input_sha256")
                             if isinstance(signed_detail,dict) else None)
            items.append({"path":str(path),"sha256":digest,"bytes":path.stat().st_size,
                          "model_identity":identity,**details})
        output[key]={"status":"AVAILABLE_NOT_REVIEWED" if items else "MISSING",
                     "files":items,"review_status":"HUMAN_REVIEW_REQUIRED",
                     "hint":hints.get(key,"No source evidence found")}
    return {"schema":"NLTHA_EVIDENCE_INVENTORY_V1",
            "model_script":str(model),
            "model_script_sha256":hashlib.sha256(model.read_bytes()).hexdigest(),
            "serialized_model_sha256":payload_sha,
            "approved_for_nltha":False,"approval_unchanged":True,
            "purpose":"DISCOVERY_ONLY_NOT_ANALYSIS_OR_ENGINEERING_APPROVAL",
            "checks":output}


def readiness_status_summary(checks, evidence, config, approved):
    """[REF docs/source/components/model/readiness_gui.py.md]
    Status chips for the readiness window: ``[(label, text, state)]``, state ok/warn/bad.

    Pure display logic from the values on screen and the model config; it never
    approves anything. A USER_DECLARED parameter review is shown as a warning
    (trial only), and placeholder evidence text does not count as a reference.
    """
    from components.model.readiness import READINESS_CHECK_KEYS, trial_only_material_basis
    total=len(READINESS_CHECK_KEYS)
    confirmed=sum(1 for k in READINESS_CHECK_KEYS if checks.get(k) is True)
    cited=sum(1 for k in READINESS_CHECK_KEYS if _is_reviewed_evidence_reference(evidence.get(k,'')))
    def level(n):
        return 'ok' if n==total else ('warn' if n else 'bad')
    material=str(config.get('nonlinear_materials_file') or '').strip()
    tags=config.get('nonlinear_wall_fsam_tags') or {}
    reviewed=config.get('nonlinear_parameters_reviewed') is True
    basis=config.get('nonlinear_parameters_review_basis')
    declared=trial_only_material_basis(basis)
    if not reviewed:review=('Parameter review','not reviewed','bad')
    elif declared:review=('Parameter review','declared, trial only','warn')
    else:review=('Parameter review','reviewed','ok')
    if approved and declared:
        approval=('Approval','recorded, blocked by trial materials','bad')
    elif approved:
        approval=('Approval','approved','ok')
    else:
        approval=('Approval','not approved','warn')
    return [
        ('Checks confirmed',str(confirmed)+' / '+str(total),level(confirmed)),
        ('Evidence references',str(cited)+' / '+str(total),level(cited)),
        ('Material file',material or 'not configured','ok' if material else 'bad'),
        ('Wall FSAM tags',str(len(tags)) if tags else '0','ok' if tags else 'bad'),
        review,
        approval,
    ]


def current_readiness_display(model, draft):
    """Use one configuration snapshot for the chips and the prerequisite notice.

    [REF docs/NLTHA_READINESS_WORKFLOW.md]
    """
    from components.model.readiness import diagnose_nonlinear_readiness, material_prerequisite_notice

    config_path = Path(model).with_name('OpenSees_Complete_Model_Config_V118.json')
    try:
        config = json.loads(config_path.read_text(encoding='utf-8-sig'))
        if not isinstance(config, dict):
            raise ValueError('Expected a JSON object')
    except FileNotFoundError:
        config = {}
    except (OSError, ValueError) as exc:
        return {}, f'Cannot read {config_path.name}. {exc}'
    material_options = {key: config.get(key) for key in (
        'nonlinear_materials_file', 'nonlinear_wall_fsam_tags', 'nonlinear_parameters_reviewed',
        'nonlinear_parameters_review_basis')}
    return config, material_prerequisite_notice(diagnose_nonlinear_readiness({
        **material_options, 'model_script': str(model), 'model_readiness_json': str(draft),
    }))


def launch(parent,model_script,readiness_variable):
    """Open the readiness window. [REF docs/source/components/model/readiness_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,messagebox
    model=Path(model_script).resolve();path=prepare(model);data=json.loads(path.read_text(encoding='utf-8-sig'))
    if str(Path(data['model_script']).resolve())!=str(model):raise ValueError('Draft bound to another model; select the correct draft')
    # prepare() keeps a draft whose model SHA is unchanged even if the config, material file or FSAM tags
    # changed since approval: reset approval/checks (pure helper) and persist before showing the form.
    from components.model.readiness import rebind_if_binding_changed,binding_change_notice
    binding_mismatches=rebind_if_binding_changed(data,model)
    if binding_mismatches:path.write_text(json.dumps(data,indent=2),encoding='utf-8')
    win=tk.Toplevel(parent);win.title('Nonlinear model readiness — evidence and model binding');win.geometry('1180x820');readiness_variable.set(str(path))
    ttk.Label(win,text='Selected nonlinear builder: '+str(model)+'\nChecklist: '+str(path)+'\nThis is a draft, not automatic approval. A source/material model must exist and checks require real evidence.',wraplength=1120).pack(anchor='w')
    ttk.Label(win,text='Exploratory PEER materials are research transfers, not approved source reinforcement.',foreground='#6b7280').pack(anchor='w',padx=8)
    status_bar=ttk.Frame(win);status_bar.pack(fill='x',padx=8,pady=(6,2))
    prerequisite_label=ttk.Label(win,wraplength=1100,foreground='#9a3e1d')
    change_notice=binding_change_notice(binding_mismatches)
    if change_notice:ttk.Label(win,text=change_notice,wraplength=1100,foreground='#b00020').pack(anchor='w')
    from components.model.readiness import runtime_copy_notice
    stale_notice=runtime_copy_notice(model)
    if stale_notice:ttk.Label(win,text=stale_notice,wraplength=1100,foreground='#b00020').pack(anchor='w')
    from OpenSees_Research_UI_V123 import scrollable_form
    footer=ttk.Frame(win);footer.pack(side='bottom',fill='x',padx=8,pady=8)
    def _group(title,note):
        frame=ttk.LabelFrame(footer,text=title,padding=6);frame.pack(side='left',fill='both',expand=True,padx=4)
        ttk.Label(frame,text=note,foreground='#6b7280').pack(anchor='w',pady=(0,4))
        return frame
    grp_ev=_group('1 · Evidence','Suggestions only; nothing is approved.')
    grp_mat=_group('2 · Material model','Research transfer, not calibration.')
    grp_rev=_group('3 · Review and approval','Only you can confirm these.')
    body=ttk.Frame(win);body.pack(fill='both',expand=True);form=scrollable_form(body,min_width=850)
    checks={};evidence={};reviewers={};review_dates={};hints={}
    from components.model.readiness import READINESS_CHECK_KEYS
    checked_data=data.get('checks') or {};raw_evidence=data.get('evidence') or {}
    previous_reviews=data.get('review_metadata') or {}
    for key in READINESS_CHECK_KEYS:
        record=previous_reviews.get(key,{}) if isinstance(previous_reviews,dict) else {}
        checks[key]=tk.BooleanVar(value=checked_data.get(key) is True)
        evidence[key]=tk.StringVar(value=raw_evidence.get(key,'') if isinstance(raw_evidence,dict) else '')
        reviewers[key]=tk.StringVar(value=record.get('reviewer',''))
        review_dates[key]=tk.StringVar(value=record.get('reviewed_on',''))
        hints[key]=tk.StringVar(value='No evidence indexed; refresh discovery.')
        block=ttk.Frame(form);block.pack(fill='x',pady=(8,0));block.columnconfigure(1,weight=1)
        ttk.Checkbutton(block,text=key.replace('_',' ').capitalize(),variable=checks[key]).grid(row=0,column=0,columnspan=6,sticky='w')
        ttk.Label(block,text='Evidence found',foreground='#6b7280').grid(row=1,column=0,sticky='w',padx=(22,6))
        ttk.Entry(block,textvariable=hints[key],state='readonly').grid(row=1,column=1,columnspan=5,sticky='ew')
        ttk.Label(block,text='Your reference').grid(row=2,column=0,sticky='w',padx=(22,6),pady=(2,0))
        ttk.Entry(block,textvariable=evidence[key]).grid(row=2,column=1,sticky='ew',pady=(2,0))
        ttk.Label(block,text='Reviewer').grid(row=2,column=2,sticky='e',padx=(10,4),pady=(2,0))
        ttk.Entry(block,textvariable=reviewers[key],width=18).grid(row=2,column=3,pady=(2,0))
        ttk.Label(block,text='Date').grid(row=2,column=4,sticky='e',padx=(10,4),pady=(2,0))
        ttk.Entry(block,textvariable=review_dates[key],width=12).grid(row=2,column=5,pady=(2,0))
        ttk.Separator(block).grid(row=3,column=0,columnspan=6,sticky='ew',pady=(8,0))
    def refresh_evidence():
        # Discovery is not sign-off: NEVER set editable evidence/reviewer fields.
        refresh_model_status()
        available=available_evidence(model,config=cfg_now)
        for key,var in hints.items():
            var.set(available.get(key,'INPUT / REVIEW REQUIRED: No source-specific evidence discovered.'))
        win._available_evidence=available
        return len(available)
    ttk.Button(grp_ev,text='Refresh evidence suggestions',command=refresh_evidence).pack(anchor='w')
    def export_evidence_index():
        from tkinter import filedialog
        try:
            index=evidence_inventory(model)
            target=filedialog.asksaveasfilename(parent=win,title='Save local unapproved readiness evidence index',
                initialfile='NLTHA_Readiness_Evidence_UNAPPROVED.json',
                defaultextension='.json',filetypes=[('JSON','*.json')])
            if not target:return
            Path(target).write_text(json.dumps(index,indent=2),encoding='utf-8')
            messagebox.showinfo('Local evidence index saved',
                'Discovery only: source hashes and model identity recorded; no check approved.\\n'+str(target),parent=win)
        except Exception as exc:
            messagebox.showerror('Evidence index export',str(exc),parent=win)
    def export_review_workbook_gui():
        from tkinter import filedialog
        try:
            from components.model.readiness_workbook import export_review_workbook
            target=filedialog.asksaveasfilename(parent=win,title='Save readiness review workbook (Excel)',
                initialfile='NLTHA_Readiness_Review_UNAPPROVED.xlsx',defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')])
            if not target:return
            if Path(target).exists():Path(target).unlink()
            export_review_workbook(model,target,path)
            messagebox.showinfo('Review workbook saved','All checks in one sheet; discovery only, nothing approved.\n'+str(target),parent=win)
        except Exception as exc:
            messagebox.showerror('Review workbook',str(exc),parent=win)
    ttk.Button(grp_ev,text='Export MAIN review workbook (Excel)',command=export_review_workbook_gui).pack(anchor='w',fill='x',pady=(0,3))
    ttk.Button(grp_ev,text='Export evidence index (JSON)',
               command=export_evidence_index).pack(anchor='w')

    def load_available_project_values():
        """Read real project/PEER research numbers, never tick human review."""
        from tkinter import filedialog
        from tkinter.scrolledtext import ScrolledText
        from components.model.readiness_available_values import collect_available_project_values
        try:
            viewer=tk.Toplevel(win)
            viewer.title("Available project and literature values")
            viewer.geometry("1040x720")
            ttk.Label(viewer,text=("Inspect source values, section assignments, reading status and "
                "missing project inputs. The PEER specimen values are for research review."),
                wraplength=990,foreground="#8a3412").pack(anchor='w',padx=9,pady=8)
            area=ScrolledText(viewer,wrap='none',font=('Consolas',10))
            area.pack(fill='both',expand=True,padx=8,pady=4)
            workbook=None
            def show_values():
                snapshot=collect_available_project_values(model,literature_workbook=workbook)
                area.configure(state='normal')
                area.delete('1.0','end')
                area.insert('1.0',json.dumps(snapshot,indent=2))
                area.configure(state='disabled')

            def choose_workbook():
                nonlocal workbook
                selected=filedialog.askopenfilename(parent=viewer,title='Select literature status workbook',
                    filetypes=[('Excel workbook','*.xlsx')])
                if selected:
                    workbook=selected
                    show_values()

            def save_values():
                from components.model.readiness_available_values import attach_available_values_to_draft
                try:
                    saved=attach_available_values_to_draft(model,path,literature_workbook=workbook)
                    saved_data=json.loads(saved.read_text(encoding='utf-8-sig'))
                    data['available_project_values']=saved_data['available_project_values']
                    messagebox.showinfo("Existing values bound to draft",
                        "Stored source-backed values in the current UNAPPROVED readiness draft.\n"+
                        str(saved)+"\n\nNo material or checklist review flags changed.",parent=viewer)
                except Exception as exc:
                    messagebox.showerror("Cannot attach existing values",str(exc),parent=viewer)
            actions=ttk.Frame(viewer);actions.pack(fill='x',padx=9,pady=9)
            ttk.Button(actions,text='Select literature status workbook…',command=choose_workbook).pack(side='left',padx=(0,8))
            ttk.Button(actions,text='Attach available values to unapproved draft',command=save_values).pack(side='left')
            show_values()
        except Exception as exc:
            messagebox.showerror("Source values unavailable",str(exc),parent=win)
    ttk.Button(grp_ev,text='View project and literature values',
               command=load_available_project_values).pack(anchor='w')

    ttk.Button(grp_ev,text='Parameter values / missing inputs',command=lambda:__import__('OpenSees_Workflow_V144').launch(win,model.parent)).pack(anchor='w')
    approved=tk.BooleanVar(value=data.get('approved_for_nltha') is True);ttk.Checkbutton(grp_rev,text='I approve this model for NLTHA',variable=approved).pack(anchor='w')
    chip_colours={'ok':('#166534','#dcfce7'),'warn':('#92400e','#fef3c7'),'bad':('#991b1b','#fee2e2')}
    cfg_now={}
    def refresh_status(*_):
        """Redraw the chips using the last refreshed configuration."""
        for child in status_bar.winfo_children():child.destroy()
        for label,text,state in readiness_status_summary({k:v.get() for k,v in checks.items()},
                {k:v.get() for k,v in evidence.items()},cfg_now,approved.get()):
            fg,bg=chip_colours[state]
            tk.Label(status_bar,text=label+': '+text,fg=fg,bg=bg,padx=8,pady=3).pack(side='left',padx=(0,6))
    def refresh_model_status():
        nonlocal cfg_now
        cfg_now,notice=current_readiness_display(model,path)
        prerequisite_label.configure(text=notice)
        prerequisite_label.pack_forget()
        if notice:
            prerequisite_label.pack(after=status_bar,anchor='w',padx=8)
        refresh_status()

    for var in list(checks.values())+list(evidence.values())+[approved]:var.trace_add('write',refresh_status)
    win._refresh_status=refresh_model_status
    refresh_evidence()
    def bulk_accept():
        """Record one explicit human attestation for all checklist items."""
        from datetime import date
        from tkinter import simpledialog
        who=simpledialog.askstring('Accept all reviewed checks','Reviewer name:',parent=win)
        if not who or not who.strip():return
        reference=simpledialog.askstring('Accept all reviewed checks',
            'Reference to your completed review covering all 16 checks (report or evidence index):',parent=win)
        if not _is_reviewed_evidence_reference(reference):
            messagebox.showwarning('Evidence required','Enter a real review reference covering every check.',parent=win)
            return
        when=simpledialog.askstring('Accept all reviewed checks','Review date (YYYY-MM-DD):',
            initialvalue=date.today().isoformat(),parent=win)
        if when is None:return
        issues=review_metadata_problems({k:True for k in checks},
            {k:reference for k in checks},{k:who for k in checks},{k:when for k in checks})
        if issues:
            messagebox.showerror('Invalid review date',issues[0],parent=win)
            return
        if not messagebox.askyesno('Confirm bulk review',
            'I attest that I personally reviewed all 16 requirements against the cited evidence. '
            'This does not create missing materials, verify solver results, or bypass model binding. '
            'Continue?',parent=win):return
        for key in checks:
            checks[key].set(True)
            if not _is_reviewed_evidence_reference(evidence[key].get()):
                evidence[key].set(reference.strip())
            reviewers[key].set(who.strip())
            review_dates[key].set(when)
        approved.set(False)
        from components.model.readiness import approval_binding_problems
        problems=approval_binding_problems(model)
        if problems:
            messagebox.showwarning('Checks filled; model approval blocked',
                'Missing model prerequisites remain:\n'+'\n'.join(problems),parent=win)
        else:
            approved.set(messagebox.askyesno('Approve bound model',
                'Also approve this specific model for NLTHA? Your attestation will be saved.',parent=win))
        save()
    ttk.Button(grp_rev,text='Accept all reviewed checks',command=bulk_accept).pack(anchor='w')
    def rebind_draft():
        data.update(model_script_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),approved_for_nltha=False,checks={k:False for k in checks})
        from components.model.readiness import record_binding
        record_binding(data,model)
        for var in checks.values():var.set(False)
        approved.set(False)
        path.write_text(json.dumps(data,indent=2),encoding='utf8')
        refresh_evidence()
        messagebox.showinfo('Draft rebound','Current script fingerprint saved. Existing evidence retained; approvals reset because the model changed.',parent=win)
    ttk.Button(grp_rev,text='Rebind changed model (unapproved)',command=rebind_draft).pack(anchor='w')
    def save():
        try:
            issues=review_metadata_problems(
                {k:v.get() for k,v in checks.items()},
                {k:v.get() for k,v in evidence.items()},
                {k:v.get() for k,v in reviewers.items()},
                {k:v.get() for k,v in review_dates.items()})
            if issues:raise ValueError('Human source review is incomplete:\\n'+'\\n'.join(issues))
            if approved.get() and not all(v.get() for v in checks.values()):raise ValueError('Approval requires every prerequisite checked and evidenced')
            if approved.get():
                from components.model.readiness import approval_binding_problems
                bp=approval_binding_problems(model)
                if bp:raise ValueError('Approval cannot be bound: '+'; '.join(bp))
            late=rebind_if_binding_changed(data,model)  # inputs changed while this window was open
            if late:
                for var in checks.values():var.set(False)
                approved.set(False);path.write_text(json.dumps(data,indent=2),encoding='utf-8')
                refresh_evidence()
                raise ValueError(binding_change_notice(late)+'\nNothing was approved; review and save again.')
            data.update(model_script=str(model),model_script_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),approved_for_nltha=approved.get(),checks={k:v.get() for k,v in checks.items()},evidence={k:v.get().strip() for k,v in evidence.items()},review_metadata={k:{'reviewer':reviewers[k].get().strip(),'reviewed_on':review_dates[k].get().strip()} for k in checks})
            from components.model.readiness import record_binding
            record_binding(data,model);path.write_text(json.dumps(data,indent=2),encoding='utf-8');readiness_variable.set(str(path));messagebox.showinfo('Readiness saved','Draft saved. Missing model/material prerequisites are not bypassed.',parent=win)
        except Exception as e:messagebox.showerror('Readiness input',str(e),parent=win)
    ttk.Button(grp_rev,text='Save model-bound checklist',command=save).pack(anchor='w')
    def prepare_peer_draft():
        """[REF R01 PEER 2015/12; docs/source/components/nonlinear_time_history/material_draft.py.md]
        Create research-only PEER wall material and FSAM mappings as a copy.
        Does not promote the draft to a production NLTHA approval.
        """
        from datetime import datetime
        from tkinter import messagebox
        from components.nonlinear_time_history.material_draft import prepare as create_draft
        folder=model.parent
        from components.inputs.output_layout import owned_run_destination
        destination=owned_run_destination(
            folder,"SOFTWARE_DIAGNOSTICS","PEER_RESEARCH_MATERIAL_DRAFT")/(
            'PEER_2015_12_RESEARCH_MATERIAL_DRAFT_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
        try:
            card=create_draft(folder,destination,
                basis='PEER_2015_12_SINGLE_SOURCE',
                steelmpf_transition='PEER_APPENDIX_EXACT')
            messagebox.showinfo('Research material draft created',
                'CREATED UNAPPROVED COPY ONLY: '+str(destination)+
                '\\n\\nIt contains Research_Wall_Materials.py, '
                'Research_Wall_Parameters.json and source geometry/config copies. '
                'Source EDB and production export remain unchanged. '
                'This does NOT complete material calibration, reinforcement '
                'schedules, P-Delta or thesis readiness.\\n\\n'
                'Basis: '+str(card['basis']),parent=win)
        except Exception as exc:
            messagebox.showerror('Cannot create PEER research material draft',
                                 str(exc),parent=win)
    ttk.Button(grp_mat,text='Create isolated PEER draft (copy)',
               command=prepare_peer_draft).pack(anchor='w')
    def apply_peer_in_place():
        """[REF R01 PEER 2015/12; docs/source/components/nonlinear_time_history/material_draft.py.md]
        Apply the PEER research material to this model folder after an explicit confirmation.
        Sets the user-declared trial review only on confirmation; never approves readiness.
        """
        import getpass
        from tkinter import messagebox
        from components.nonlinear_time_history.material_draft import apply_peer_research_material
        if not messagebox.askyesno('Apply PEER research material to this model',
                'This edits the model config and model data IN PLACE (originals are backed up).\n\n'
                'It sets the PEER 2015/12 Appendix B.3 wall material file and FSAM tags, and records '
                'YOUR declaration that nonlinear_parameters_reviewed is true as a research transfer for a '
                'NUMERICAL TRIAL only, not calibration.\n\n'
                'Your existing modal and gravity results no longer match the new config hash and must be re-run. '
                'Readiness approval is not set; save the checklist again afterwards.\n\nContinue?',parent=win):
            return
        try:
            out=apply_peer_research_material(model.parent,declared_by=getpass.getuser(),declare_review=True)
            messagebox.showinfo('PEER research material applied',
                'Backup: '+out['backup_dir']+'\nFSAM tags: '+str(out['fsam_tags'])+
                '\n\nClose and reopen this checklist, complete the evidence with real references, then save.',parent=win)
            refresh_evidence()
        except Exception as exc:
            messagebox.showerror('Cannot apply PEER research material',str(exc),parent=win)
    ttk.Button(grp_mat,text='Apply PEER material in place (trial)',
               command=apply_peer_in_place).pack(anchor='w')
    ttk.Button(grp_mat,text='Literature demo / material cards',command=lambda:__import__('OpenSees_Literature_Demo_GUI_V137').launch(win)).pack(anchor='w')
    for _grp in (grp_ev,grp_mat,grp_rev):
        for _w in _grp.winfo_children():
            if isinstance(_w,(ttk.Button,ttk.Checkbutton)):_w.pack_configure(fill='x',pady=1)
    win._readiness_checks=checks;win._readiness_evidence=evidence
    return win
