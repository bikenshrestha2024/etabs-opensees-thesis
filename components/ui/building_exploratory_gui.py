# NLTHA GUI REVIEW NOTE: user-selected research inputs must be visible and logged.
# Preserve separate exploratory/production labels and original source export integrity.
# Never label 0.005-s diagnostic, nominal material profile or partial Kobe run VALIDATED.
# Reference docs/00_THESIS_ACCEPTANCE_GATES.md and docs/programs/21_NLTHA_TRIAGE.md.
"""Explicit literature-informed route on the selected building."""
from pathlib import Path
import json,sys,subprocess,threading,queue,datetime,importlib.util,re


def _runtime_repo_root():
    """Repository/runtime root in both direct-module and exec facade contexts.

    Root-level compatibility facades set _component_source to the actual
    components/<package>/<module>.py. __file__ alone then names the facade
    and its parents[2] would point outside the active project.
    """
    from components.shared.repository_paths import runtime_repo_root
    return runtime_repo_root(__file__, globals().get("_component_source"))

def resolve_runner():
    """Resolve the installed facade, whether this code is imported or exec-loaded. [REF docs/source/components/ui/building_exploratory_gui.py.md (software rule; no external source)]"""
    spec=importlib.util.find_spec('OpenSees_Building_Exploratory_V138')
    if spec is None or not spec.origin:
        raise FileNotFoundError('Cannot locate OpenSees_Building_Exploratory_V138.py in the active package. Extract the complete package and launch its main script.')
    runner=Path(spec.origin).resolve()
    if not runner.is_file(): raise FileNotFoundError('Nonlinear runner is missing: '+str(runner))
    return runner

def launch(parent,model_folder,output_folder=None):
    """Open the building nonlinear research history window. [REF docs/source/components/ui/building_exploratory_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from OpenSees_Input_Records_V130 import LTH_DEFAULT_PEER_PAIRS
    from components.inputs.output_layout import owned_run_destination
    from components.nonlinear_time_history.thesis_quality import (
        DEFAULT_CONVERGENCE_TOLERANCE, STRICT_CONVERGENCE_TOLERANCE, validate_convergence_settings,
    )
    # [REF components/ui/plot_utilities.py scrollable_form] the window was
    # taller than a laptop screen; scroll instead of clipping the controls.
    top=tk.Toplevel(parent);top.title('Building nonlinear research history - frames / FSAM walls')
    from components.ui.plot_utilities import scrollable_form
    win=scrollable_form(top,padding=4)
    ttk.Label(win,text='CURRENT BUILDING | SELECT LITERATURE MATERIAL BASIS AND WALL FORMULATION',font=('Segoe UI',12,'bold')).pack(anchor='w',padx=8,pady=6)
    ttk.Label(win,text='Uses the selected building geometry, loads and mass in an isolated copy. Full-wall route assigns nonlinear E-SFI-MVLEM-3D and unconfined FSAM web regions, with per-property ratios from the available wall layout. Published constitutive references and M30/Fe500 sensitivity are distinct. Frame bar schedules remain template assumptions. No automatic calibration or design approval.',wraplength=1100).pack(anchor='w',padx=8)
    form=ttk.Frame(win,padding=8);form.pack(fill='x');form.columnconfigure(1,weight=1)
    source_folder=Path(model_folder)
    if output_folder is None or Path(output_folder).name=='OpenSees_Analysis_Results':
        initial_output=owned_run_destination(source_folder,"NLTHA","EXPLORATORY_ULS")
    else:
        initial_output=Path(output_folder)
    folder=tk.StringVar(value=str(source_folder));out=tk.StringVar(value=str(initial_output));x=tk.StringVar();y=tk.StringVar();pair=tk.StringVar(value='RSN1120_KOBE_TAK000');dt=tk.StringVar(value='.005');duration=tk.StringVar(value='0');orientation=tk.StringVar(value='XY + YX');ls=tk.StringVar(value='ULS');scale=tk.StringVar(value='1.0')
    output_is_automatic=(
        output_folder is None
        or Path(output_folder).name=='OpenSees_Analysis_Results'
        or Path(output_folder).name.startswith(
            ('ULS_Floor_','SLS_Floor_','ULS_SLS_Floor_'))
    )
    entries=[('Assembled export folder',folder,'dir'),('Output base folder',out,'dir'),('X component record',x,'file'),('Y component record',y,'file')]
    for i,(label,var,mode) in enumerate(entries):
        ttk.Label(form,text=label).grid(row=i,column=0,sticky='w');ttk.Entry(form,textvariable=var).grid(row=i,column=1,sticky='ew')
        def choose(v=var,m=mode):
            nonlocal output_is_automatic
            path=filedialog.askdirectory(parent=win) if m=='dir' else filedialog.askopenfilename(parent=win)
            if path:
                v.set(path)
                if v is out:output_is_automatic=False
        ttk.Button(form,text='Browse',command=choose).grid(row=i,column=2)
    catalogue={r['pair_id']:r for r in LTH_DEFAULT_PEER_PAIRS};bar=ttk.Frame(win);bar.pack(fill='x',padx=8)
    # [REF OpenSees_Input_Records_V130 LTH_DEFAULT_PEER_PAIRS] IDs can be folder
    # paths on some installations; never assume the literal Kobe ID exists.
    if pair.get() not in catalogue and catalogue:
        pair.set(next((k for k in catalogue if 'KOBE' in k.upper()),next(iter(catalogue))))
    ttk.Label(bar,text='Earthquake').pack(side='left');box=ttk.Combobox(bar,textvariable=pair,values=list(catalogue),state='readonly',width=33);box.pack(side='left')
    def select(*_):
        r=catalogue[pair.get()];x.set(r['x_path']);y.set(r['y_path'])
    box.bind('<<ComboboxSelected>>',select);select()
    for label,var,values,width in [('State',ls,['Both','ULS','SLS'],6),('Orientation',orientation,['XY + YX','XY','YX'],10)]:
        ttk.Label(bar,text=label).pack(side='left');ttk.Combobox(bar,textvariable=var,values=values,state='readonly',width=width).pack(side='left')
    source_edb=''
    topology=source_folder/'OpenSees_Element_Connectivity.json'
    if topology.is_file():
        try:source_edb=str(json.loads(topology.read_text(encoding='utf-8-sig')).get('source_edb') or '')
        except (OSError,ValueError):pass
    source_description=(
        'Linked source EDB: '+(source_edb or 'not recorded in the export manifest')+'. '
        'ULS and SLS selections rebuild from this same exported geometry, assignments, mass, gravity profile, and selected motions. '
        'The state selector does not load a second ETABS model or derive service-load combinations. '
        'With only a ULS export, an SLS-labelled run is exploratory and is not independent SLS validation; use a matched SLS export and verify service-state loads, stiffness, and motion/scaling basis before comparison.'
    )
    ttk.Label(win,text=source_description,wraplength=1100,foreground='#9a3412',justify='left').pack(anchor='w',padx=8,pady=4)
    def state_changed(*_):
        if output_is_automatic:
            out.set(str(owned_run_destination(
            Path(folder.get()),"NLTHA","EXPLORATORY_"+ls.get())))
    ls.trace_add('write',state_changed)
    settings=ttk.LabelFrame(win,text='Analysis settings');settings.pack(fill='x',padx=8,pady=(4,0))
    for label,var in [('dt (s)',dt),('Trial duration (s); 0=full record',duration),('Motion scale (units handled separately)',scale)]:ttk.Label(settings,text=label).pack(side='left');ttk.Entry(settings,textvariable=var,width=8).pack(side='left')
    transient_system=tk.StringVar(value='UmfPack')
    gravity_system=tk.StringVar(value='UmfPack')
    ttk.Label(settings,text='Gravity solver').pack(side='left',padx=(10,2))
    ttk.Combobox(settings,textvariable=gravity_system,values=['UmfPack','SparseGeneral'],state='readonly',width=14).pack(side='left')
    ttk.Label(settings,text='SparseGeneral gravity is diagnostic-only; a full-wall test exited natively.',foreground='#8a3412').pack(side='left',padx=4)
    ttk.Label(settings,text='Transient solver').pack(side='left',padx=(10,2))
    ttk.Combobox(settings,textvariable=transient_system,values=['UmfPack','SparseGeneral'],state='readonly',width=14).pack(side='left')
    recovery=ttk.LabelFrame(win,text='Convergence recovery');recovery.pack(fill='x',padx=8,pady=(4,0))
    recovery_strategy=tk.StringVar(value='EARLY_ALTERNATIVES')
    subdivision_depth=tk.StringVar(value='5')
    strict_recovery=tk.BooleanVar(value=False)
    transient_iterations=tk.StringVar(value='40')
    component_transfer=tk.BooleanVar(value=True);fiber_mesh=tk.StringVar(value='REFERENCE')
    from components.sections.definitions import RC_FIBER_MESHES
    recorders=ttk.LabelFrame(win,text='Recorders and RC fibre mesh');recorders.pack(fill='x',padx=8,pady=(4,0))
    ttk.Checkbutton(recorders,text='Component demands and load transfer at every accepted step (beams, columns, wall piers, coupling beams, braces, diaphragms, supports)',
                    variable=component_transfer).pack(side='left')
    ttk.Label(recorders,text='RC fibre mesh').pack(side='left',padx=(12,4))
    ttk.Combobox(recorders,textvariable=fiber_mesh,values=list(RC_FIBER_MESHES),state='readonly',width=12).pack(side='left')
    ttk.Label(recovery,text='Recovery strategy').grid(row=0,column=0,sticky='w',padx=4,pady=3)
    from components.nonlinear_time_history.runner_and_gui import RECOVERY_STRATEGIES
    ttk.Combobox(recovery,textvariable=recovery_strategy,values=RECOVERY_STRATEGIES,state='readonly',width=28).grid(row=0,column=1,sticky='w')
    ttk.Label(recovery,text='Maximum halvings').grid(row=0,column=2,sticky='w',padx=(12,4))
    ttk.Combobox(recovery,textvariable=subdivision_depth,values=['3','4','5','6','7','8'],state='readonly',width=4).grid(row=0,column=3,sticky='w')
    ttk.Checkbutton(recovery,text='Strict tolerance (1e-7)',variable=strict_recovery).grid(row=1,column=0,columnspan=2,sticky='w',padx=4,pady=3)
    ttk.Label(recovery,text='Max iterations / attempt').grid(row=1,column=2,sticky='w',padx=(12,4))
    ttk.Entry(recovery,textvariable=transient_iterations,width=5).grid(row=1,column=3,sticky='w')
    ttk.Label(recovery,text='Default exploratory tolerance: 1e-6. Select strict for 1e-7 at every attempt. No automatic relaxation in strict mode; relaxed steps are counted. Nonfinite states remain rejected.',wraplength=950,justify='left').grid(row=2,column=0,columnspan=4,sticky='w',padx=4,pady=(0,4))
    tracked=tk.StringVar(value='100001');ttk.Label(settings,text='Tracked frame solver tag').pack(side='left');ttk.Entry(settings,textvariable=tracked,width=9).pack(side='left')
    tracked_members=tk.StringVar(value='')
    ttk.Label(settings,text='Additional brace/device tags (comma-separated)').pack(side='left',padx=(8,2))
    ttk.Entry(settings,textvariable=tracked_members,width=22).pack(side='left')
    full=tk.BooleanVar(value=True);basis=tk.StringVar(value='PEER_2015_12_SINGLE_SOURCE')
    steel_transition=tk.StringVar(value='PEER_APPENDIX_EXACT')
    brace_fy=tk.StringVar(value='345');brace_b=tk.StringVar(value='.01')
    materialbar=ttk.LabelFrame(win,text='Material basis and sensitivity');materialbar.pack(fill='x',padx=8,pady=(4,0))
    ttk.Checkbutton(materialbar,text='Nonlinear FSAM walls (unconfined core web)',variable=full).pack(side='left')
    from components.nonlinear_time_history.material_source_sets import BASES as MATERIAL_BASES
    ttk.Combobox(materialbar,textvariable=basis,values=list(MATERIAL_BASES),state='readonly',width=28).pack(side='left')
    ttk.Label(materialbar,text='SteelMPF transition').pack(side='left',padx=(8,2))
    ttk.Combobox(materialbar,textvariable=steel_transition,values=['OPENSEES_DOCUMENTED','PEER_APPENDIX_EXACT'],state='readonly',width=23).pack(side='left')
    ttk.Label(materialbar,text='Brace Fy (MPa)').pack(side='left',padx=(8,2))
    ttk.Entry(materialbar,textvariable=brace_fy,width=8).pack(side='left')
    ttk.Label(materialbar,text='Steel01 b').pack(side='left',padx=(6,2))
    ttk.Entry(materialbar,textvariable=brace_b,width=6).pack(side='left')
    from components.sections.column_confinement_option import MODES as CONFINEMENT_MODES, CORE_MODELS
    confinement_bar=ttk.LabelFrame(win,text='Concrete cover / column core');confinement_bar.pack(fill='x',padx=8,pady=(4,0))
    confinement_mode=tk.StringVar(value='UNCONFINED')
    confinement_ecu=tk.StringVar(value='0.6')
    confinement_model=tk.StringVar(value='Concrete01')
    refine_modal_step=tk.BooleanVar(value=False)
    ttk.Label(confinement_bar,text='Column core').pack(side='left',padx=4)
    ttk.Combobox(confinement_bar,textvariable=confinement_mode,values=CONFINEMENT_MODES,state='readonly',width=28).pack(side='left')
    ttk.Label(confinement_bar,text='Core law').pack(side='left',padx=(8,2))
    ttk.Combobox(confinement_bar,textvariable=confinement_model,values=CORE_MODELS,state='readonly',width=11).pack(side='left')
    ttk.Label(confinement_bar,text='Ultimate strain coefficient').pack(side='left',padx=(8,2))
    ttk.Combobox(confinement_bar,textvariable=confinement_ecu,values=('0.6','1.4'),state='readonly',width=5).pack(side='left')
    ttk.Checkbutton(confinement_bar,text='Refine step using modal periods',variable=refine_modal_step).pack(side='left',padx=8)
    ttk.Label(win,text='Cover remains unconfined. UNCONFINED_CONSISTENT and LITERATURE_CONSISTENT share hoop-centreline geometry; compare these to isolate confinement. Detailing assumed; walls and beams unchanged.',wraplength=1050).pack(anchor='w',padx=8)
    boundary_manifest=tk.StringVar(value='')
    boundary_bar=ttk.Frame(win);boundary_bar.pack(fill='x',padx=8,pady=(4,0))
    ttk.Label(boundary_bar,text='Wall boundary map (optional)').pack(side='left',padx=4)
    ttk.Entry(boundary_bar,textvariable=boundary_manifest,width=60).pack(side='left',fill='x',expand=True)
    def choose_boundary_manifest():
        chosen=filedialog.askopenfilename(parent=win,filetypes=[('JSON','*.json')])
        if chosen:boundary_manifest.set(chosen)
    ttk.Button(boundary_bar,text='Browse',command=choose_boundary_manifest).pack(side='left',padx=4)
    provenance_label=ttk.Label(win,text=(
        'Material source: PEER 2015/12 Appendix B.3 (concrete/steel specimen); '
        '3D E-SFI element comes from Kolozvari–Lopez–Massone 2023. '
        'FSAM ratios, frame bar layouts, brace grade and devices remain assumptions '
        'until individually documented. A 0.1 s or single-storey trial is diagnostic only.'
    ),foreground='#8a3412',wraplength=1050)
    provenance_label.pack(anchor='w',padx=8,pady=(2,4))
    def describe_basis(*_):
        key=basis.get()
        if key=='PEER_2015_12_SINGLE_SOURCE':
            provenance_label.configure(text=(
                'PEER 2015/12 Appendix B.3 supplies wall concrete and steel '
                'and transferred frame material strengths. NOT a 3D model '
                'calibration: element constants, FSAM bar ratios, SHS, devices '
                'and Concrete01 post-peak terms are separately assumed.'))
        elif key=='PUBLISHED_REFERENCE':
            provenance_label.configure(text=(
                'MIXED-SOURCE research model: PEER wall materials, unrelated '
                'frame example/nominal steel, documented SteelMPF transition, '
                'analyst brace parameters. Do not call it one-paper validation.'))
        else:
            provenance_label.configure(text=(
                'M30/Fe500 is a nominal parametric sensitivity model, not '
                'published experimental calibration or project test evidence.'))
    basis.trace_add('write',describe_basis)
    describe_basis()
    # [REF V168_FIRST_STEP_DIAGNOSTICS.md; components/ui/exploratory_options.py]
    # Probe, damping and case-identity settings previously only in RunConfig.json.
    from components.ui.exploratory_options import DAMPING_MODES,EXCITATIONS,VARIANT_CHOICES,build_options,describe,event_name
    probe=ttk.LabelFrame(win,text='Diagnostics, damping and case identity');probe.pack(fill='x',padx=8,pady=(4,0))
    excitation=tk.StringVar(value='XY');damping_mode=tk.StringVar(value=list(DAMPING_MODES)[0])
    damping_ratio=tk.StringVar(value='0.025');allow_high=tk.BooleanVar(value=False);reference_modes=tk.StringVar(value='')
    energy=tk.BooleanVar(value=False);energy_tol=tk.StringVar(value='0.05');variant=tk.StringVar(value=next(iter(VARIANT_CHOICES)))
    row1=ttk.Frame(probe);row1.pack(fill='x')
    ttk.Label(row1,text='Excitation').pack(side='left')
    ttk.Combobox(row1,textvariable=excitation,values=EXCITATIONS,state='readonly',width=6).pack(side='left',padx=(2,10))
    ttk.Label(row1,text='Damping').pack(side='left')
    ttk.Combobox(row1,textvariable=damping_mode,values=list(DAMPING_MODES),state='readonly',width=30).pack(side='left',padx=(2,10))
    ttk.Label(row1,text='Inherent ratio (fraction)').pack(side='left')
    ttk.Entry(row1,textvariable=damping_ratio,width=7).pack(side='left',padx=(2,4))
    ttk.Checkbutton(row1,text='Allow above 2.5% (NBC §8.1.1 cap 5%)',variable=allow_high).pack(side='left',padx=(0,10))
    ttk.Label(row1,text='Damping reference modes (blank = first/last)').pack(side='left')
    ttk.Entry(row1,textvariable=reference_modes,width=8).pack(side='left',padx=2)
    row2=ttk.Frame(probe);row2.pack(fill='x',pady=(2,0))
    ttk.Checkbutton(row2,text='Record energy balance',variable=energy).pack(side='left')
    ttk.Label(row2,text='tolerance').pack(side='left',padx=(6,2))
    ttk.Entry(row2,textvariable=energy_tol,width=6).pack(side='left',padx=(0,10))
    ttk.Label(row2,text='Variant').pack(side='left')
    ttk.Combobox(row2,textvariable=variant,values=tuple(VARIANT_CHOICES),state='readonly',width=58).pack(side='left',padx=(2,10))
    pair_note=tk.StringVar()
    ttk.Label(row2,textvariable=pair_note,foreground='#174a7e').pack(side='left')
    pair.trace_add('write',lambda *_:pair_note.set('pair_id = '+event_name(pair.get())));pair_note.set('pair_id = '+event_name(pair.get()))
    ttk.Label(probe,text='Repeat the documented first-step failure with Excitation X + ZERO damping and a 0.1 s trial. '
              'Probes other than XY with Rayleigh damping are diagnostics, never thesis cases. Energy balance adds Python work per accepted step.',
              foreground='#8a3412',wraplength=1100).pack(anchor='w')
    sensitivity=ttk.Frame(win);sensitivity.pack(fill='x',padx=8,pady=(2,0))
    sensitivity_parameter=tk.StringVar(value='brace.fy_mpa')
    sensitivity_values=tk.StringVar(value='310, 345, 355, 379.5')
    sensitivity_units=tk.StringVar(value='Candidate values (MPa)')
    candidate_reason=tk.StringVar(value='')
    candidates_by_parameter={'brace.fy_mpa':'310, 345, 355, 379.5','brace.b':'0.003, 0.01, 0.02'}
    last_sensitivity_parameter={'value':sensitivity_parameter.get()}
    parameter_units={
        'brace.fy_mpa':'MPa','brace.E_mpa':'MPa','brace.b':'ratio',
        'frame.cover_fc_mpa':'MPa','frame.cover_epsc0':'strain',
        'frame.cover_fcu_mpa':'MPa','frame.cover_epsU':'strain',
        'frame.core_fcc_mpa':'MPa','frame.core_epsc0':'strain',
        'frame.core_fpcu_mpa':'MPa','frame.core_epsU':'strain',
        'frame.rebar_fy_mpa':'MPa','frame.E0_mpa':'MPa',
        'frame.steel_b':'ratio','frame.steel_R0':'dimensionless',
        'frame.steel_cR1':'dimensionless','frame.steel_cR2':'dimensionless',
        'wall.fpcc_mpa':'MPa','wall.epcc':'strain','wall.Ec_mpa':'MPa',
        'wall.rc':'dimensionless','wall.xcrn':'dimensionless',
        'wall.ft_mpa':'MPa','wall.et':'strain','wall.rt':'dimensionless',
        'wall.xcrp':'dimensionless','wall.fyp_mpa':'MPa',
        'wall.fyn_mpa':'MPa','wall.E0_mpa':'MPa','wall.bp':'ratio',
        'wall.bn':'ratio','wall.R0':'dimensionless','wall.cR1':'dimensionless',
        'wall.cR2':'dimensionless','wall.a1':'dimensionless',
        'wall.a2':'dimensionless','wall.a3':'dimensionless',
        'wall.a4':'dimensionless','wall.rho_x':'reinforcement ratio',
        'wall.rho_y':'reinforcement ratio','wall.fsam_nu':'dimensionless',
        'wall.fsam_alpha':'dimensionless',
    }
    from components.nonlinear_time_history.research_building_materials import (
        MATERIAL_OVERRIDE_BOUNDS,MATERIAL_PARAMETER_REFERENCES,
    )
    ttk.Label(sensitivity,text='One-at-a-time parameter').pack(side='left')
    ttk.Combobox(sensitivity,textvariable=sensitivity_parameter,values=list(MATERIAL_OVERRIDE_BOUNDS),state='readonly',width=23).pack(side='left')
    ttk.Label(sensitivity,textvariable=sensitivity_units).pack(side='left',padx=(8,2))
    ttk.Entry(sensitivity,textvariable=sensitivity_values,width=36).pack(side='left')
    ttk.Label(sensitivity,textvariable=candidate_reason,foreground='#174a7e',wraplength=520).pack(side='left',padx=6)
    parameter_note=tk.StringVar()
    parameter_explanation=ttk.Label(win,textvariable=parameter_note,wraplength=1100,foreground='#174a7e',justify='left')
    parameter_explanation.pack(anchor='w',padx=8,pady=3)
    def update_parameter_note(*_):
        key=sensitivity_parameter.get()
        if key in MATERIAL_PARAMETER_REFERENCES:
            card=MATERIAL_PARAMETER_REFERENCES[key]
            citations='; '.join(ref['title']+': '+ref['url'] for ref in card['references'])
            if key=='brace.fy_mpa':
                parameter_note.set(
                    card['meaning']+' Baseline 345 MPa: '+card['baseline_basis']+' '
                    +card['candidate_basis']+' References: '+citations)
            else:
                parameter_note.set(card['meaning']+' '+card['baseline_basis']+' '
                                   +card['candidate_basis']+' References: '+citations)
        else:
            parameter_note.set(
                f'{key}: varies only this selected material input; every other model/input value is held fixed. '
                'The candidate list is investigator-selected, not automatically taken from the paper. '
                'Check the applicable source card in Research_Material_Assignment_V161.json and the material-basis references before interpreting results.')
    def sensitivity_parameter_changed(*_):
        previous=last_sensitivity_parameter['value']
        selected=sensitivity_parameter.get()
        if previous!=selected:
            candidates_by_parameter[previous]=sensitivity_values.get()
            # [REF material_source_sets.default_candidates] fill every parameter
            # (was blank except brace.fy_mpa) from the selected basis baseline.
            text=candidates_by_parameter.get(selected,'')
            if not text.strip():
                from components.nonlinear_time_history.material_source_sets import default_candidates
                text,why=default_candidates(selected,basis.get(),steel_transition.get())
                candidate_reason.set(why)
            sensitivity_values.set(text)
            last_sensitivity_parameter['value']=selected
        sensitivity_units.set(
            'Candidate values ('+parameter_units.get(selected,'parameter units')+')')
        update_parameter_note()
    sensitivity_parameter.trace_add('write',sensitivity_parameter_changed)
    update_parameter_note()
    ttk.Label(win,text='Device history uses localForce component 1 and projected axial extension; check the selected element axis in the exported element map. Results are exploratory, not material calibration or design approval.',wraplength=1100,foreground='#444').pack(anchor='w',padx=8,pady=3)
    def show_parameters():
        target=state.get('last')
        found=list(target.rglob('Research_Material_Assignment_V161.json')) if target else []
        if found:
            from tkinter.scrolledtext import ScrolledText
            details=tk.Toplevel(win);details.title('Actual assigned building parameters / citations')
            details.geometry('1100x750');text=ScrolledText(details,wrap='word');text.pack(fill='both',expand=True)
            text.insert('end',found[0].read_text(encoding='utf8'))
        else:
            from components.validation.material_catalog import launch as show
            show(win,folder.get())
    ttk.Button(materialbar,text='Inspect source parameter cards',command=show_parameters).pack(side='left')
    def make_material_draft():
        try:
            from components.nonlinear_time_history.material_draft import prepare
            dest=Path(out.get())/('Wall_Material_Draft_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
            card=prepare(folder.get(),dest,basis.get(),steel_transition.get())
            messagebox.showinfo('Research draft created',str(dest)+'\n\nWall mappings: '+str(card['fsam_tags'])+'\nParameters remain unapproved. Use this isolated copy for research; the reviewed analysis remains gated.',parent=win)
        except Exception as exc:
            messagebox.showerror('Cannot prepare material draft',str(exc),parent=win)
    ttk.Button(materialbar,text='Prepare wall material + FSAM draft',command=make_material_draft).pack(side='left')
    def show_source_table():
        # [REF material_source_sets.source_table] one row per parameter with status.
        from components.nonlinear_time_history.material_source_sets import source_table
        rows=source_table(basis.get());view=tk.Toplevel(top);view.title('Material source table — '+basis.get())
        cols=('family','parameter','value','unit','status','locator')
        tree=ttk.Treeview(view,columns=cols,show='headings',height=24)
        for c in cols:tree.heading(c,text=c);tree.column(c,width=320 if c=='locator' else 150)
        for row in rows:tree.insert('', 'end',values=[row.get(c,'') for c in cols])
        tree.pack(fill='both',expand=True)
        def save():
            path=filedialog.asksaveasfilename(parent=view,defaultextension='.csv',initialfile='Material_Source_Table_'+basis.get()+'.csv')
            if path:
                import csv as _csv
                with open(path,'w',newline='',encoding='utf-8-sig') as fh:
                    w=_csv.DictWriter(fh,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        ttk.Button(view,text='Save as CSV (opens in Excel)',command=save).pack(anchor='w')
    ttk.Button(materialbar,text='Material source table',command=show_source_table).pack(side='left',padx=4)
    status=tk.StringVar(value='Short trial recommended to inspect numerical behavior. No readiness approval is auto-created.');ttk.Label(win,textvariable=status,wraplength=1100).pack(anchor='w',padx=8,pady=5)
    from tkinter.scrolledtext import ScrolledText
    from components.shared.case_status import panel
    case_board=panel(win)
    log=ScrolledText(win,height=12,wrap='word');log.pack(fill='both',expand=True,padx=8);messages=queue.Queue();state={'running':False,'last':None,'proc':None}
    progress_context={'state':None,'candidate':None,'case':None}
    config_orientations=[]
    def start(run_sensitivity=False):
        nonlocal config_orientations
        if state['running']:return
        try:
            runner=resolve_runner()
            source=Path(folder.get()).resolve()
            if not (source/'OpenSees_Complete_Model_Data_V118.json').is_file():raise ValueError('Select an assembled export folder')
            base=owned_run_destination(
                source,"NLTHA","EXPLORATORY_"+ls.get(),selected=out.get())
            dest=base/('EXPLORATORY_FRAME_NL_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
            dest.mkdir(parents=True,exist_ok=False)
            extra_tags=[int(value.strip()) for value in tracked_members.get().split(',') if value.strip()]
            config=dict(model_folder=str(source),output_dir=str(dest),x_path=x.get(),y_path=y.get(),dt_s=float(dt.get()),duration_s=float(duration.get()) or None,scale=float(scale.get()),orientations=['XY','YX'] if orientation.get()=='XY + YX' else [orientation.get()],limit_state=ls.get(),tracked_frame_tag=int(tracked.get()),tracked_element_tags=extra_tags,nonlinear_walls=full.get(),material_basis=basis.get(),steelmpf_transition=steel_transition.get(),gravity_system=gravity_system.get(),transient_system=transient_system.get(),material_overrides={'brace.fy_mpa':float(brace_fy.get()),'brace.b':float(brace_b.get())})
            from components.nonlinear_time_history.source_model_handoff import source_sha256
            config['expected_model_sha256']=source_sha256(source/'OpenSees_Complete_Model_Data_V118.json')
            options=build_options(excitation=excitation.get(),damping_mode=damping_mode.get(),
                ratio=damping_ratio.get(),allow_above_2_5=allow_high.get(),reference_modes=reference_modes.get(),
                energy_balance=energy.get(),energy_tolerance=energy_tol.get(),variant=VARIANT_CHOICES[variant.get()],
                pair_label=pair.get())
            config.update(options)
            from components.sections.column_confinement_option import resolve_core_model
            resolve_core_model(confinement_model.get(),mode=confinement_mode.get())
            if boundary_manifest.get().strip():
                if not full.get() or basis.get()!='PEER_2015_12_SINGLE_SOURCE':
                    raise ValueError('Wall boundary mapping requires full nonlinear walls and PEER single-source basis')
                config['wall_boundary_manifest']=boundary_manifest.get().strip()
            config.update(column_core_confinement=confinement_mode.get(),
                          column_core_model=confinement_model.get(),
                          column_confinement_ecu_coefficient=float(confinement_ecu.get()),
                          refine_research_dt=refine_modal_step.get())
            config.update(component_transfer='every_step' if component_transfer.get() else 'off',rc_fiber_mesh=fiber_mesh.get())
            config.update(recovery_strategy=recovery_strategy.get(),
                          max_subdivision_depth=int(subdivision_depth.get()),
                          transient_max_iterations=int(transient_iterations.get()),
                          convergence_tolerance=STRICT_CONVERGENCE_TOLERANCE if strict_recovery.get() else DEFAULT_CONVERGENCE_TOLERANCE,
                          final_relaxed_tolerance=None)
            validate_convergence_settings(config)
            run_states=('ULS','SLS') if ls.get()=='Both' else (ls.get(),)
            if run_sensitivity:
                values=[float(value.strip()) for value in sensitivity_values.get().split(',') if value.strip()]
                if not 2<=len(values)<=12:raise ValueError('Enter 2 through 12 comma-separated sensitivity candidate values.')
                from components.nonlinear_time_history.research_building_materials import validate_material_overrides
                values=[validate_material_overrides({sensitivity_parameter.get():value})[sensitivity_parameter.get()] for value in values]
                if len(set(values))!=len(values):raise ValueError('Sensitivity candidate values must be unique.')
                config['sensitivity_parameter']=sensitivity_parameter.get()
                config['sensitivity_values']=values
            from components.shared.case_status import CaseLedger
            orientations=config['orientations']
            config_orientations=list(orientations)
            if run_sensitivity:
                case_ids=[
                    f"candidate {index}/{len(values)} {sensitivity_parameter.get()}={value:g} | {run_state}/{case_orientation}"
                    for index,value in enumerate(values,1)
                    for run_state in run_states for case_orientation in orientations
                ]
            else:
                case_ids=[f'{run_state}/{case_orientation}'
                          for run_state in run_states for case_orientation in orientations]
            case_board['ledger']=CaseLedger(dest/'Exploratory_Case_Status_V151.json',case_ids)
            case_board['process']=None
            progress_context.update(
                state=run_states[0] if len(run_states)==1 else None,
                candidate=None,
                case=None,
            )
            configpath=dest/'Requested_Config.json';configpath.write_text(json.dumps(config,indent=2),encoding='utf-8');state.update(running=True,last=dest);button.configure(state='disabled');status.set('Running exploratory model in separate process ['+describe(options)+']. Outputs: '+str(dest))
            if run_sensitivity:
                sensitivity_button.configure(state='disabled')
                combinations=len(values)*len(config['orientations'])*(2 if ls.get()=='Both' else 1)
                status.set(f'Running {len(values)} material candidates serially ({combinations} state/orientation cases); each uses the selected duration. Outputs: {dest}')
        except Exception as e:messagebox.showerror('Exploratory inputs',str(e),parent=win);return
        def worker():
            started_at=datetime.datetime.now().astimezone()
            log_path=dest/'Run.log'
            expected=dest/'Material_Sensitivity_Summary.json' if config.get('sensitivity_parameter') else dest/('Research_Batch_Summary_V161.json' if config['limit_state']=='Both' else 'Exploratory_Summary.json')
            try:
                messages.put(('line','[RUNNER] '+str(runner)+'\n'))
                proc=subprocess.Popen([sys.executable,'-u',str(runner),'--config',str(configpath)],cwd=str(runner.parent),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
                state['proc']=proc
                case_board['process']=proc
                with log_path.open('w',encoding='utf-8') as stream:
                    stream.write('[RUN START] '+started_at.isoformat()+'\n')
                    stream.write('[CONFIG] '+str(configpath)+'\n')
                    stream.flush()
                    for line in proc.stdout:stream.write(line);stream.flush();messages.put(('line',line))
                code=proc.wait()
                case_board['ledger'].finish_pending(
                    'Runner exited with code '+str(code)+' without an orientation completion report.')
                completed_at=datetime.datetime.now().astimezone()
                summary_exists=expected.is_file()
                status='COMPLETED' if code==0 and summary_exists else 'PROCESS_EXIT_NONZERO' if code!=0 else 'SUMMARY_MISSING'
                execution_report=dict(status=status,exit_code=code,started_at=started_at.isoformat(),finished_at=completed_at.isoformat(),elapsed_seconds=(completed_at-started_at).total_seconds(),config_path=str(configpath),run_log=str(log_path),expected_summary=str(expected),summary_exists=summary_exists)
                (dest/'Process_Exit.json').write_text(json.dumps(execution_report,indent=2),encoding='utf-8')
                if code==0 and not expected.is_file():
                    messages.put(('error','Native process exited without a completion summary; inspect log and last committed state.'))
                else:messages.put(('done',code))
            except Exception as e:
                case_board['ledger'].finish_pending('Runner/logging failure: '+str(e))
                completed_at=datetime.datetime.now().astimezone()
                execution_report=dict(status='RUNNER_START_OR_LOGGING_FAILURE',error_type=type(e).__name__,error=str(e),started_at=started_at.isoformat(),finished_at=completed_at.isoformat(),elapsed_seconds=(completed_at-started_at).total_seconds(),config_path=str(configpath),run_log=str(log_path))
                (dest/'Process_Exit.json').write_text(json.dumps(execution_report,indent=2),encoding='utf-8')
                messages.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def stop():
        proc=state.get('proc')
        if proc is not None and proc.poll() is None:proc.terminate();status.set('Stopped by user; partial outputs remain incomplete.')
    def inspect():
        target=state['last'] or Path(out.get())
        from OpenSees_History_Inspection_V133 import launch
        launch(win,target)
    def response_plots():
        from OpenSees_Building_Response_V144 import launch as show
        show(win,state['last'] or Path(out.get()))
    actions=ttk.Frame(win);actions.pack(fill='x',padx=8,pady=4,before=log);button=ttk.Button(actions,text='Run selected building exploratory case',command=start);button.pack(side='left')
    sensitivity_button=ttk.Button(actions,text='Run material sensitivity sweep',command=lambda:messagebox.askyesno('Run sensitivity cases',f'Run {len([v for v in sensitivity_values.get().split(",") if v.strip()])} candidates serially for the selected state/orientations and duration? A duration of 0 means the full record; a full sweep may take a long time.',parent=win) and start(True));sensitivity_button.pack(side='left',padx=(6,0))
    ttk.Button(actions,text='Inspect saved histories / playback',command=inspect).pack(side='left');ttk.Button(actions,text='Open latest output folder',command=lambda:__import__('os').startfile(str(state['last'] or out.get()))).pack(side='left')
    secondary=ttk.Frame(win);secondary.pack(fill='x',padx=8,pady=4)
    def one_storey_panel():
        """[REF docs/source/components/nonlinear_time_history/one_storey_wall_probe.py.md]
        Run one actual first-storey SHEAR-WALL MESH QUAD only. This is not
        a full-storey building model and not a calibrated NLTHA.
        """
        if state['running']:
            messagebox.showwarning('Existing run active',
                'Stop/finish the current building analysis before opening an '
                'independent first-storey wall-panel diagnostic.',parent=win)
            return
        if not messagebox.askyesno('Isolated ONE WALL QUAD (not entire floor)',
            'Run a small-load monotonic first-storey wall-mesh-PANEL test '
            'using PEER 2015/12 concrete/steel? This excludes columns, '
            'spandrels, diaphragm, gravity/P-Delta and earthquake histories. '
            'It only tests the E-SFI/FSAM element and will NOT approve NLTHA.',
            parent=win):
            return
        source=Path(folder.get()).resolve()
        destination=Path(out.get()).resolve()/(
            'ONE_STOREY_WALL_QUAD_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        if not (source/'OpenSees_Complete_Model_Data_V118.json').is_file():
            messagebox.showerror('Missing source geometry',
                'Select the assembled OpenSees export containing the source '
                'model-data JSON.',parent=win)
            return
        state['running']=True
        status.set('ONE-STOREY PANEL RUNNING | source wall quad, not full building')
        def task():
            code=1
            try:
                root=_runtime_repo_root()
                cmd=[sys.executable,'-u','-m',
                     'components.nonlinear_time_history.one_storey_wall_probe',
                     '--source',str(source),'--output',str(destination)]
                proc=subprocess.Popen(cmd,cwd=str(root),stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,text=True,encoding='utf-8',
                    errors='replace')
                state['proc']=proc
                for line in proc.stdout:messages.put(('line',line))
                code=proc.wait()
            except Exception as exc:
                messages.put(('line','[ONE STOREY PANEL FAILED] '+str(exc)+'\\n'))
            finally:
                state['proc']=None
                def finished():
                    state['running']=False
                    state['last']=destination
                    status.set(('ONE-STOREY PANEL RESULT SAVED' if code==0
                                else 'ONE-STOREY PANEL FAILED / REVIEW REQUIRED')+
                               ' | '+str(destination))
                top.after(0,finished)
        threading.Thread(target=task,daemon=True).start()
    ttk.Button(secondary,text='Run 1st-storey wall-QUAD diagnostic (NOT full floor)',
               command=one_storey_panel).pack(side='left',padx=(0,6))
    ttk.Button(secondary,text='Stop owned process',command=stop).pack(side='left')
    ttk.Button(secondary,text='Building roof / force / section response plots',command=response_plots).pack(side='left')
    def recover():
        if state['running']:
            return
        target = filedialog.askdirectory(parent=win, title='Select the original run folder with saved history')
        if not target:
            return
        project = folder.get()
        state['running'] = True
        status.set('Recovering reports from saved history…')

        def task():
            try:
                from OpenSees_Building_Exploratory_V138 import recover_saved_report
                messages.put(('recovery_done', recover_saved_report(target, project=project)))
            except Exception as exc:
                messages.put(('recovery_error', str(exc)))

        threading.Thread(target=task, daemon=True).start()
    ttk.Button(secondary,text='Recover report from saved trial',command=recover).pack(side='left')
    def track_exploratory_line(line):
        ledger=case_board.get('ledger')
        if ledger is None:return
        candidate_match=re.search(r'\[MATERIAL SENSITIVITY\]\s+(\d+)/(\d+)\s+(.+)',line)
        if candidate_match:
            progress_context['candidate']=(
                f"candidate {candidate_match.group(1)}/{candidate_match.group(2)} "
                f"{candidate_match.group(3).strip()}")
        state_match=re.search(r'\[RESEARCH STATE START\]\s+(ULS|SLS)',line)
        if state_match:
            progress_context['state']=state_match.group(1)
            prefix=(progress_context['candidate']+' | ') if progress_context['candidate'] else ''
            for case_orientation in config_orientations:
                case=prefix+progress_context['state']+'/'+case_orientation
                if case in ledger.rows:
                    ledger.set(case,'RUNNING','State-specific model rebuild and gravity preload')
        start_match=re.search(r'\[EXPLORATORY START\]\s+(XY|YX)',line)
        if start_match:
            case_orientation=start_match.group(1)
            prefix=(progress_context['candidate']+' | ') if progress_context['candidate'] else ''
            progress_context['case']=prefix+(progress_context['state'] or 'ULS')+'/'+case_orientation
            if progress_context['case'] in ledger.rows:
                ledger.set(progress_context['case'],'RUNNING','Model build, gravity, modal check, then transient response')
        if line.startswith('[NLTHA RECOVERY]'):
            detail=line[len('[NLTHA RECOVERY]'):].strip()
            status.set('Convergence recovery | '+detail)
            case=progress_context.get('case')
            if case in ledger.rows:
                ledger.set(case,'RUNNING','Recovery | '+detail)
        progress_match=re.search(
            r'\[EXPLORATORY PROGRESS\]\s+(XY|YX):\s+t=([\d.eE+-]+)/([\d.eE+-]+)s',line)
        if progress_match:
            case_orientation=progress_match.group(1)
            prefix=(progress_context['candidate']+' | ') if progress_context['candidate'] else ''
            case=prefix+(progress_context['state'] or 'ULS')+'/'+case_orientation
            current=float(progress_match.group(2));duration=float(progress_match.group(3))
            percent=100.*current/duration if duration>0 else 0.
            eta_match=re.search(r'eta_s=([\d.eE+-]+)',line)
            wall_match=re.search(r'wall=([\d.eE+-]+)s',line)
            eta=float(eta_match.group(1)) if eta_match else (
                float(wall_match.group(1))*max(0.,duration-current)/current
                if wall_match and current>0 else None)
            detail=f'Transient physical time {current:g}/{duration:g} s ({percent:.2f}%)'
            if eta is not None and eta>=0:
                detail+=f' | estimated remaining {eta/3600:.2f} h'
            status.set(detail+' | '+case)
            if case in ledger.rows:
                ledger.set(case,'RUNNING',detail)
        complete_match=re.search(r'\[EXPLORATORY COMPLETE\]\s+(\{.*\})\s*$',line)
        if complete_match:
            result=json.loads(complete_match.group(1))
            case_orientation=result.get('orientation')
            prefix=(progress_context['candidate']+' | ') if progress_context['candidate'] else ''
            case=prefix+(progress_context['state'] or 'ULS')+'/'+str(case_orientation)
            physical=float(result.get('physical_time_s',0.))
            record=float(result.get('full_record_duration_s',0.))
            relaxed_count=result.get('diagnostics',{}).get('relaxed_tolerance_steps',0)
            recovery_note=f'; {relaxed_count} relaxed-tolerance steps' if relaxed_count else '; no relaxed steps reported'
            if case in ledger.rows:
                if result.get('status')=='COMPLETED_TRUNCATED_TRIAL' or physical+1e-8<record:
                    ledger.set(case,'TRUNCATED',
                               f'Solver finished {physical:g}/{record:g} s; record truncated, no full-history completion'+recovery_note)
                elif result.get('status')=='COMPLETED_EXPLORATORY_RECORD':
                    ledger.set(case,'COMPLETED',
                               f'Full exploratory record {physical:g}/{record:g} s completed; not design acceptance'+recovery_note)
                else:
                    ledger.set(case,'REVIEW',
                               f'Orientation run ended with status {result.get("status","unknown")}')
                progress_context['case']=None
        if '[FAILED' in line and progress_context.get('case') in ledger.rows:
            ledger.set(progress_context['case'],'FAILED',line.strip()[:500])

    def poll():
        try:
            while True:
                kind,value=messages.get_nowait()
                if kind=='line':
                    track_exploratory_line(value)
                    log.insert('end',value);log.see('end')
                elif kind == 'recovery_done':
                    state['running'] = False
                    state['last'] = Path(value['result_directory']).parent
                    missing = ', '.join(value['missing_orientations'])
                    label = f"Recovered {len(value['cases'])} orientation report(s)"
                    if missing:
                        label += f' | missing saved history for {missing}'
                    status.set(label + ' | ' + str(state['last']))
                    log.insert('end', status.get() + '\n')
                    log.see('end')
                elif kind == 'recovery_error':
                    state['running'] = False
                    status.set('Saved trial recovery failed')
                    messagebox.showerror('Report recovery', value, parent=win)
                elif kind=='error':case_board['ledger'].finish_pending('Runner/logging failure: '+str(value));state['running']=False;button.configure(state='normal');sensitivity_button.configure(state='normal');status.set('Runner/logging failure: '+str(value)+'; inspect Process_Exit.json.')
                else:state['running']=False;button.configure(state='normal');sensitivity_button.configure(state='normal');status.set('Exploratory trial finished; inspect assumptions and truncated/full-record status.' if kind=='done' and value==0 else 'Trial incomplete: '+str(value)+'; inspect Run.log and Process_Exit.json. No completion claimed.')
        except queue.Empty:pass
        if win.winfo_exists():win.after(200,poll)
    win.after(200,poll);return win
