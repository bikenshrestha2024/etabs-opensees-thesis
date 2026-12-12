"""Property → source object → solver element mapping with source provenance."""

__release__ = '134'
from pathlib import Path
import json
import tkinter as tk
from tkinter import ttk,messagebox
import webbrowser
from OpenSees_Mapping_Audit_V125 import collect,library,save_assignment,export_excel


def _open_mapping_review_excel(folder, parent):
    import os
    from datetime import datetime
    from uuid import uuid4
    from components.inputs.output_layout import owned_run_destination

    try:
        review_root = owned_run_destination(folder, 'MODEL', 'SECTION_MAPPING')
        run = review_root / (datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid4().hex[:8])
        run.mkdir(parents=True, exist_ok=False)
        workbook = export_excel(folder, run / 'OpenSees_Property_Element_Load_Audit_V125.xlsx',
                                write_library=False)
        os.startfile(workbook)
    except Exception as exc:
        messagebox.showerror('Excel audit', str(exc), parent=parent)


def plotly_query_for_key(key,data):
    """[REF docs/source/components/sections/mapping_gui.py.md]
    Carry ETABS frame/area namespace across the Tk-to-Plotly 3D handoff.
    Solver segments retain their actual parent source-object dimension.
    """
    elements={row['key']:row for row in data['elements']}
    solver_by_tag={str(row['solver_tag']):row for row in data['solver_elements']}
    if key.startswith('SOLVER:'):
        source=solver_by_tag.get(key.split(':',1)[1])
        if source is None:
            raise ValueError('No assembled solver element for '+key)
        parent=elements.get(source['key'])
        if parent is None:
            raise ValueError('No current parent ETABS source for '+key)
        return dict(idKind='solver',idValue=key.split(':',1)[1],
                    category='frame' if parent['dimension']=='line_2_node' else 'area')
    source=elements.get(key)
    if source is None:
        raise ValueError('No selected current ETABS source object for '+key)
    if source['dimension'] not in ('line_2_node','area_polygon'):
        raise ValueError('Unsupported ETABS topology dimension: '+str(source['dimension']))
    return dict(idKind='object',idValue=str(source['etabs_object']),
                category='frame' if source['dimension']=='line_2_node' else 'area')


def inline_source_keys(kind,value,data):
    """[REF docs/source/components/sections/mapping_gui.py.md]
    Resolve exact inline namespace or reject ambiguous ETABS numeric IDs.
    """
    value=str(value).strip()
    if not value:
        return []
    if kind=='OpenSees node':
        if not any(str(n['opensees_node_tag'])==value for n in data['nodes']):
            raise ValueError('No source or mesh node with OpenSees tag '+value)
        return ['NODE:'+value]
    if kind=='OpenSees solver element':
        if not any(str(row['solver_tag'])==value for row in data['solver_elements']):
            raise ValueError('No assembled solver element tag '+value)
        return ['SOLVER:'+value]
    kinds={'ETABS frame object':'line_2_node','ETABS area object':'area_polygon'}
    if kind not in (*kinds,'ETABS object'):
        raise ValueError('Unknown source identifier namespace: '+str(kind))
    matches=[row for row in data['elements']
             if str(row['etabs_object'])==value and
             (kind=='ETABS object' or row['dimension']==kinds[kind])]
    if kind=='ETABS object' and len({r['dimension'] for r in matches})>1:
        raise ValueError('Ambiguous ETABS object ID '+value+
                         ': choose ETABS frame object or ETABS area object')
    if not matches:
        raise ValueError('No ETABS source object in selected namespace: '+value)
    return [r['key'] for r in matches]


class MappingGUI:
    """Build the Tk window for ETABS property mapping and device assignment. [REF docs/source/components/sections/mapping_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    def __init__(self,parent,folder):
        from OpenSees_Research_UI_V123 import scrollable_form
        self.folder=Path(folder);self.win=tk.Toplevel(parent);self.win.title('V126 — Properties, individual elements and device assignments')
        outer=scrollable_form(self.win,min_width=1180)
        ttk.Label(outer,text='ETABS properties and individual OpenSees elements',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(outer,text='Select a property group, source object or individual solver segment. Candidate device selections preserve the elastic baseline until the scenario is activated.').pack(anchor='w')
        ttk.Label(outer,text='Mapping meaning: KEEP_SOURCE_ELASTIC uses the exported ETABS E, G, A, Iy, Iz and J in an OpenSees elasticBeamColumn (with the configured stiffness modifiers); it does not create an OpenSees nonlinear material. RC fiber mappings are candidate overrides and take effect only in a rebuilt nonlinear model with the mapped scenario active. Nonlinear wall materials are configured separately in the wall-material/model settings.',wraplength=1150,foreground='#8a3412',justify='left').pack(anchor='w',pady=(3,5))
        tools=ttk.Frame(outer);tools.pack(fill='x',pady=5)
        self.category=tk.StringVar(value='All');self.search=tk.StringVar();self.target=tk.StringVar(value='KEEP_SOURCE_ELASTIC')
        ttk.Combobox(tools,textvariable=self.category,values=('All','BRACE','SHEAR WALL','FLOOR','BEAM','COLUMN'),state='readonly',width=17).pack(side='left')
        ttk.Entry(tools,textvariable=self.search,width=28).pack(side='left',padx=5)
        ttk.Button(tools,text='Reload source audit',command=self.reload).pack(side='left')
        ttk.Button(tools,text='Save and open review Excel',command=self.excel).pack(side='left',padx=5)
        ttk.Button(tools,text='Highlight selected ID in 3D',command=self.highlight).pack(side='left')
        ttk.Button(tools,text='Parameter citations',command=lambda:show_parameter_sources(self.win)).pack(side='left',padx=5)
        self.load_banner=tk.StringVar(value='Loading source mapping and geometry…')
        ttk.Label(outer,textvariable=self.load_banner,foreground='#8a3412',
                  wraplength=1150,justify='left').pack(anchor='w',pady=(1,4))
        pane=ttk.Frame(outer);pane.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(pane,columns=('category','etabs','topology','solver','nodes','assembly','target'),height=18,selectmode='extended')
        self.tree.heading('#0',text='Property / source object / solver segment');self.tree.column('#0',width=310)
        for key,title,width in [('category','Type',90),('etabs','ETABS ID',85),('topology','Display / topology tag',165),('solver','Solver tag(s)',130),('nodes','Node tags',140),('assembly','Solver status',210),('target','Selected target',210)]:
            self.tree.heading(key,text=title);self.tree.column(key,width=width)
        sy=ttk.Scrollbar(pane,orient='vertical',command=self.tree.yview);sx=ttk.Scrollbar(pane,orient='horizontal',command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        self.tree.grid(row=0,column=0,sticky='nsew');sy.grid(row=0,column=1,sticky='ns');sx.grid(row=1,column=0,sticky='ew')
        pane.columnconfigure(0,weight=1);pane.rowconfigure(0,weight=1)
        preview=ttk.LabelFrame(pane,text='3D source geometry — selection highlights automatically');preview.grid(row=0,column=2,rowspan=2,sticky='nsew',padx=(7,0))
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
        self.figure=Figure(figsize=(4.8,4.8),dpi=90,layout='constrained');self.axis=self.figure.add_subplot(projection='3d')
        self.chart=FigureCanvasTkAgg(self.figure,master=preview);self.chart.get_tk_widget().pack(fill='both',expand=True)
        NavigationToolbar2Tk(self.chart,preview).update()
        from OpenSees_View_Controls_V134 import camera_controls
        camera_controls(preview,self.axis,self.chart)
        viewtools=ttk.Frame(preview);viewtools.pack(fill='x')
        for label,callback in [('Zoom +',lambda:self.zoom_view(.8)),('Zoom -',lambda:self.zoom_view(1.25)),('Fit model',self.fit_model),('Fit selection',self.fit_selection),('Isometric',lambda:self.set_camera(27.5,45))]:
            ttk.Button(viewtools,text=label,command=callback).pack(side='left',padx=2)
        ttk.Button(viewtools,text='Export 3D figure…',command=self.export_figure).pack(side='left',padx=2)
        ttk.Label(preview,text='Wheel: zoom | Left drag: rotate | Fit selection: focus highlight | Export PNG/SVG/PDF').pack(anchor='w')
        self.chart.mpl_connect('scroll_event',self.scroll_zoom)
        self.chart.get_tk_widget().bind('<MouseWheel>',lambda event:'break',add='+')
        self.selected_points=[]
        pick=ttk.Frame(outer);pick.pack(fill='x',pady=3)
        self.id_kind=tk.StringVar(value='OpenSees node');self.id_value=tk.StringVar(value='')
        ttk.Combobox(pick,textvariable=self.id_kind,values=('OpenSees node','OpenSees solver element','ETABS frame object','ETABS area object','ETABS object'),state='readonly',width=24).pack(side='left')
        ttk.Entry(pick,textvariable=self.id_value,width=14).pack(side='left',padx=5)
        ttk.Button(pick,text='Highlight ID',command=self.highlight_inline_id).pack(side='left')
        controls=ttk.LabelFrame(outer,text='Mapping and device library',padding=7);controls.pack(fill='x',pady=5)
        ttk.Combobox(controls,textvariable=self.target,values=[r['name'] for r in library()],state='readonly',width=42).grid(row=0,column=0,sticky='w')
        ttk.Button(controls,text='Assign selected objects / segments',command=self.assign).grid(row=0,column=1,padx=5)
        self.active=tk.BooleanVar(value=False);self.weight=tk.BooleanVar(value=False)
        ttk.Checkbutton(controls,text='Activate mapped scenario (devices require nonlinear model)',variable=self.active).grid(row=0,column=2,sticky='w')
        ttk.Label(controls,text='Device parameters (kN–m–s; missing values stay null)').grid(row=1,column=0,sticky='w')
        self.parameters=tk.Text(controls,height=5,width=85,wrap='word');self.parameters.grid(row=2,column=0,columnspan=2,sticky='ew')
        self.citation=tk.StringVar()
        ttk.Label(controls,text='Project test / manufacturer citation').grid(row=1,column=2,sticky='w')
        ttk.Entry(controls,textvariable=self.citation,width=58).grid(row=2,column=2,sticky='ew')
        ttk.Checkbutton(controls,text='Physical device weight / retained load model reviewed',variable=self.weight).grid(row=3,column=2,sticky='w')
        ttk.Button(controls,text='Open selected formulation reference',command=self.reference).grid(row=3,column=0,sticky='w')
        ttk.Button(controls,text='Load published FVD example (reference only)',command=self.load_benchmark).grid(row=3,column=1,sticky='w')
        self.details=tk.Text(outer,height=10,wrap='word');self.details.pack(fill='x')
        self.status=tk.StringVar();ttk.Label(outer,textvariable=self.status,wraplength=1150).pack(anchor='w')
        self.tree.bind('<<TreeviewSelect>>',self.selection_details)
        self.tree.bind('<<TreeviewOpen>>',self.expand_tree_node)
        self.category.trace_add('write',lambda *_:self.populate());self.search.trace_add('write',lambda *_:self.populate())
        self.target.trace_add('write',lambda *_:self.parameter_template())
        self.reload();self.parameter_template()

    def reload(self):
        """Load source evidence without leaving an incomplete tree as if mapped.

        The source ETABS/OpenSees mappings are unchanged. Tree failure and
        missing 3D geometry are reported at the top of the window rather than
        swallowed in the bottom status widget.
        """
        try:
            self.data=collect(self.folder)
            self.active.set(self.data['selections'].get('active',False))
        except Exception as exc:
            message='SOURCE MAPPING LOAD FAILED: '+str(exc)
            self.status.set(message)
            if hasattr(self,'load_banner'):self.load_banner.set(message)
            return
        errors=[]
        try:
            self.populate()
        except Exception as exc:
            # A partial tree is dangerously misleading. Preserve loaded data,
            # but never show only the first source object as a complete map.
            self.tree.delete(*self.tree.get_children())
            errors.append('property tree: '+str(exc))
        try:
            self.draw_source()
        except Exception as exc:
            errors.append('3D source geometry: '+str(exc))
        try:
            self.highlight_keys([])
        except Exception as exc:
            errors.append('selection highlight: '+str(exc))
        if errors:
            message='MAPPING DISPLAY INCOMPLETE — '+ ' | '.join(errors)
            self.status.set(message)
            if hasattr(self,'load_banner'):self.load_banner.set(message)
            return
        unassembled=sum(r['assembly_status']=='SOURCE_TOPOLOGY_ONLY_NO_SOLVER_ELEMENT'
                        for r in self.data['elements'])
        status=(f"Loaded {len(self.data['properties'])} property groups, "
                f"{len(self.data['elements'])} source objects, "
                f"{len(self.data['solver_elements'])} solver elements; "
                f"{unassembled} source-only objects without solver tags. "
                "Expand a property group, then a source object, to view "
                "individual solver segments. Excel export is on demand.")
        self.status.set(status)
        if hasattr(self,'load_banner'):self.load_banner.set(status)

    def populate(self):
        """Render the small property index; defer source and solver row creation.

        A full 25-storey model can have >14,000 solver segments. Inserting
        each row before drawing the 3D preview blocks Tk and leaves a partial
        display if even one entry fails. Group/object selection still maps to
        the exact source keys, with solver rows created only on expansion.
        """
        if not hasattr(self,'data'):return
        self.tree.delete(*self.tree.get_children())
        self.item_keys={}
        self.record_items={}
        self._pending_groups={}
        self._pending_solver={}
        self.bykey={r['key']:r for r in self.data['elements']}
        self.solver_by_tag={str(s['solver_tag']):s
                            for s in self.data['solver_elements']}
        property_by_group={p['group']:p for p in self.data['properties']}
        grouped={}
        search=self.search.get().strip().lower()
        category=self.category.get()
        for r in self.data['elements']:
            if category!='All' and r['category']!=category:continue
            if search and search not in json.dumps(r).lower():continue
            group=r['category']+' / '+r['property']
            grouped.setdefault(group,[]).append(r)
        for group,rows in grouped.items():
            prop=property_by_group.get(group)
            if prop is None:
                raise ValueError('Property group absent from source audit: '+group)
            material=prop.get('material') or 'material pending'
            title=f"{group} ({len(rows)} shown / {prop['count']} source objects) | {material}"
            iid=self.tree.insert('','end',text=title,open=False)
            self.item_keys[iid]=[r['key'] for r in rows]
            self._pending_groups[iid]=rows
            self.tree.insert(iid,'end',
                text=f"Expand to display {len(rows)} source objects")

    def expand_tree_node(self,_event=None):
        """Expand source hierarchy on demand without inventing solver tags."""
        if not hasattr(self,'_pending_groups'):return
        iid=self.tree.focus()
        if iid in self._pending_groups:
            records=self._pending_groups.pop(iid)
            self.tree.delete(*self.tree.get_children(iid))
            try:
                for r in records:
                    label=r.get('display_label') or 'UNCLASSIFIED_MEMBER'
                    values=(r['category'],r['etabs_object'],
                            f"{label} ({r['topology_tag']})",
                            ','.join(map(str,r['solver_tags'])),
                            ','.join(map(str,r['node_tags'])),
                            r['assembly_status'],r['target'])
                    child=self.tree.insert(
                        iid,'end',
                        text=f"{label} / {r['key']} / Storey {r['storey']}",
                        values=values)
                    self.item_keys[child]=[r['key']]
                    self.record_items[child]=r
                    if r['solver_tags']:
                        self._pending_solver[child]=r
                        self.tree.insert(child,'end',
                            text=f"Expand to display {len(r['solver_tags'])} solver segments")
            except Exception as exc:
                self.tree.delete(*self.tree.get_children(iid))
                self._pending_groups[iid]=records
                self._mapping_expand_error(exc)
        elif iid in self._pending_solver:
            record=self._pending_solver.pop(iid)
            self.tree.delete(*self.tree.get_children(iid))
            try:
                label=record.get('display_label') or 'UNCLASSIFIED_MEMBER'
                assignments=self.data.get('selections',{}).get('assignments',{})
                if not isinstance(assignments,dict):
                    raise ValueError('Malformed device assignments in selected export')
                for tag in record['solver_tags']:
                    sr=self.solver_by_tag.get(str(tag))
                    if sr is None:
                        raise ValueError(f"Solver tag {tag} absent from assembled mapping")
                    target=assignments.get(f'SOLVER:{tag}',{}).get(
                        'target',record['target'])
                    child=self.tree.insert(iid,'end',
                        text=f"{label} / solver element {tag}",
                        values=(record['category'],record['etabs_object'],
                                f"{label} ({record['topology_tag']})",tag,
                                ','.join(map(str,sr['node_tags'])),
                                'ASSEMBLED_SOLVER_ELEMENT',target))
                    self.item_keys[child]=[f'SOLVER:{tag}']
                    self.record_items[child]=record
            except Exception as exc:
                self.tree.delete(*self.tree.get_children(iid))
                self._pending_solver[iid]=record
                self._mapping_expand_error(exc)

    def _mapping_expand_error(self,exc):
        message='MAPPING DISPLAY INCOMPLETE — '+str(exc)
        self.status.set(message)
        if hasattr(self,'load_banner'):self.load_banner.set(message)

    def parameter_template(self):
        target=self.target.get()
        if target=='FVD_MAXWELL':p=dict(K=None,Cd=None,alpha=None)
        elif target=='BRB_STEEL02':
            p=dict(core_area=None,Fy=None,E0=None,b=None,R0=20.,cR1=.925,cR2=.15,
                   a1=None,a2=None,a3=None,a4=None,yield_force_kN=None,
                   yield_displacement_m=None,
                   fatigue=dict(enabled=False,E0=None,m=None,strain_min=None,
                                strain_max=None,yielding_length_m=None,
                                citation='',yielding_segment_verified=False))
        else:p={}
        self.parameters.delete('1.0','end');self.parameters.insert('1.0',json.dumps(p,indent=2))

    def load_benchmark(self):
        from OpenSees_Mapping_Audit_V125 import FVD_EXAMPLE
        self.target.set('FVD_MAXWELL');self.active.set(False);self.weight.set(False)
        p=dict(K=25000.,Cd=20.74*1000**.35,alpha=.35,reference_only=True)
        self.parameters.delete('1.0','end');self.parameters.insert('1.0',json.dumps(p,indent=2));self.citation.set(FVD_EXAMPLE)
        self.status.set('Loaded published one-storey FVD example with kN-mm → kN-m unit conversion. It is reference-only and cannot activate the project device scenario.')

    def selected_keys(self):
        return list(dict.fromkeys(k for iid in self.tree.selection() for k in self.item_keys.get(iid,[])))

    def assign(self):
        try:
            keys=self.selected_keys()
            if not keys:raise ValueError('Select a property group, object or solver segment first.')
            p=json.loads(self.parameters.get('1.0','end'));p['weight_reviewed']=self.weight.get()
            save_assignment(self.folder,keys,self.target.get(),p,self.citation.get(),self.active.get())
            self.reload();self.status.set(f'Saved {len(keys)} assignments. Rebuild the selected model before using an activated scenario. Inactive selections retain the baseline.')
        except Exception as exc:messagebox.showerror('Mapping needs review',str(exc),parent=self.win)

    def selection_details(self,_event=None):
        keys=self.selected_keys();self.details.delete('1.0','end')
        self.highlight_keys(keys)
        for key in keys[:3]:
            owner=next((r['key'] for r in self.data['solver_elements'] if key==f"SOLVER:{r['solver_tag']}"),key)
            r=self.bykey.get(owner,{})
            prop=next((p for p in self.data['properties'] if p['property']==r.get('property') and p['category']==r.get('category')), {})
            target=r.get('target','KEEP_SOURCE_ELASTIC')
            active=bool(self.data.get('selections',{}).get('active'))
            if not r.get('solver_tags'):
                implementation=('Source-only topology object: NO ASSEMBLED SOLVER ELEMENT. '
                                'Preview tags and KEEP_SOURCE_ELASTIC are labels, not a '
                                'constitutive assignment or solved stiffness. Verify the '
                                'ETABS source property and regenerate a source-backed model.')
            elif r.get('dimension')=='line_2_node' and target=='KEEP_SOURCE_ELASTIC':
                implementation=('Elastic run: source E/G/A/Iy/Iz/J are passed directly to elasticBeamColumn; '
                                'there is no uniaxial material tag. Nonlinear run: this target supplies no fiber '
                                'section, so a separate nonlinear section mapping is required.')
            elif r.get('dimension')=='line_2_node' and target in ('FVD_MAXWELL','BRB_STEEL02'):
                implementation=('Candidate device replacement. It is consumed only by a nonlinear build when '
                                'the mapped scenario is active and calibrated device parameters pass validation.')
            elif r.get('dimension')=='line_2_node':
                implementation=('Nonlinear fiber-section candidate: '+('active' if active else 'saved but inactive')+
                                '. It does not change the elastic ETABS-source beam-column.')
            elif r.get('category')=='SHEAR WALL':
                implementation=('Wall shell material/element assignment is controlled by the separate nonlinear '
                                'wall configuration; this element-map target is not a wall material assignment.')
            else:
                implementation='Elastic shell properties are taken from the assembled source payload; this mapping target does not assign a nonlinear material.'
            self.details.insert('end',json.dumps(dict(element=r,source_properties=prop,effective_builder=implementation,
                                                       mapped_scenario_active=active),indent=2,ensure_ascii=False)+'\n')
        self.details.insert('end','\nETABS section names/properties are source identifiers, not automatic nonlinear constitutive materials. Review the exported material/section mapping and rebuild the intended model before analysis.')

    def draw_source(self):
        from mpl_toolkits.mplot3d.art3d import Line3DCollection
        from matplotlib.ticker import MaxNLocator
        self.axis.clear();self.xyz={str(n['opensees_node_tag']):n['coordinates_m'] for n in self.data['nodes']}
        paths=[]
        for r in self.data['elements']:
            points=[self.xyz[str(n)] for n in r['node_tags'] if str(n) in self.xyz]
            if len(points)>2:points.append(points[0])
            if len(points)>1:paths.append(points)
        if not paths:
            self.axis.text2D(.06,.53,"3D geometry unavailable: no source edges resolved",
                             transform=self.axis.transAxes,color='#8a3412')
            self.chart.draw_idle()
            raise ValueError(
                f"No source edges resolved from {len(self.data['elements'])} "
                f"objects and {len(self.xyz)} node coordinates")
        self.axis.add_collection3d(
            Line3DCollection(paths,colors='#94a3b8',linewidths=.3,alpha=.45))
        self.selection_line=Line3DCollection([],colors='#d00080',linewidths=3);self.axis.add_collection3d(self.selection_line,autolim=False)
        if self.xyz:
            spans=[]
            for i in range(3):
                values=[p[i] for p in self.xyz.values()];lo=min(values);hi=max(values);pad=max(.5,(hi-lo)*.03)
                (self.axis.set_xlim,self.axis.set_ylim,self.axis.set_zlim)[i](lo-pad,hi+pad);spans.append(max(hi-lo,1))
            self.axis.set_box_aspect(spans)
        __import__('OpenSees_View_Controls_V134').apply_view(self.axis);self.axis.set(xlabel='X (m)',ylabel='Y (m)',zlabel='Z (m)')
        self.axis.xaxis.set_major_locator(MaxNLocator(nbins=3));self.axis.yaxis.set_major_locator(MaxNLocator(nbins=3));self.annotations=[]
        self.chart.draw_idle()

    def highlight_keys(self,keys):
        if not hasattr(self,'selection_line'):return
        paths=[]
        for key in keys:
            if key.startswith('NODE:'):
                point=self.xyz.get(key.split(':')[1])
                if point:
                    for i in range(3):
                        a=list(point);b=list(point);a[i]-=.3;b[i]+=.3;paths.append([a,b])
            else:
                if key.startswith('SOLVER:'):
                    r=next((r for r in self.data['solver_elements'] if key==f"SOLVER:{r['solver_tag']}"),{})
                else:r=self.bykey.get(key,{})
                points=[self.xyz[str(n)] for n in r.get('node_tags',[]) if str(n) in self.xyz]
                if len(points)>2:points.append(points[0])
                if len(points)>1:paths.append(points)
        self.selected_points=[point for path in paths for point in path]
        self.selection_line.set_segments(paths)
        for text in self.annotations:text.remove()
        self.annotations=[]
        if paths and keys:
            labels=[]
            for key in keys[:2]:
                owner=next((entry.get('key') for entry in self.data['solver_elements']
                            if key==f"SOLVER:{entry['solver_tag']}"),key)
                record=self.bykey.get(owner,{})
                labels.append(record.get('display_label') or key)
            self.annotations.append(self.axis.text2D(.02,.98,
                f'{len(keys)} selected: '+', '.join(labels),
                transform=self.axis.transAxes,va='top',fontsize=8,color='#9b0058',clip_on=True))
        self.chart.draw_idle()

    def export_figure(self):
        """Export current plotted orientation and highlighting without modifying analysis files."""
        from tkinter import filedialog
        try:
            label='model'
            keys=self.selected_keys()
            if keys:
                key=keys[0]
                owner=next((e['key'] for e in self.data.get('solver_elements',[])
                            if key==f"SOLVER:{e['solver_tag']}"),key)
                label=self.bykey.get(owner,{}).get('display_label') or 'selection'
            safe=''.join(c if c.isalnum() or c in '-_' else '_' for c in label)
            output=filedialog.asksaveasfilename(
                parent=self.win,title='Export 3D geometry and highlighted selection',
                initialdir=str(self.folder),initialfile=f'OpenSees_Mapping_3D_{safe}.png',
                defaultextension='.png',
                filetypes=[('PNG image','*.png'),('SVG vector figure','*.svg'),
                           ('PDF figure','*.pdf')])
            if not output:return
            suffix=Path(output).suffix.lower()
            if suffix not in ('.png','.svg','.pdf'):
                raise ValueError('Select PNG, SVG or PDF output format.')
            self.figure.savefig(output,dpi=240,bbox_inches='tight',
                                facecolor='white')
            self.status.set(f'3D figure exported to {output} (display only; no model changed)')
        except Exception as exc:
            messagebox.showerror('Export 3D figure',str(exc),parent=self.win)

    def zoom_view(self,factor):
        for get,setter in [(self.axis.get_xlim3d,self.axis.set_xlim3d),(self.axis.get_ylim3d,self.axis.set_ylim3d),(self.axis.get_zlim3d,self.axis.set_zlim3d)]:
            lo,hi=get();middle=(lo+hi)/2;half=max(abs(hi-lo)*factor/2,.001)
            setter(middle-half,middle+half)
        self.chart.draw_idle()

    def scroll_zoom(self,event):
        if event.inaxes is self.axis:self.zoom_view(.8 if event.button=='up' else 1.25)

    def fit_points(self,points):
        if not points:return
        spans=[]
        for i,setter in enumerate((self.axis.set_xlim3d,self.axis.set_ylim3d,self.axis.set_zlim3d)):
            lo=min(p[i] for p in points);hi=max(p[i] for p in points);pad=max(.5,(hi-lo)*.08)
            setter(lo-pad,hi+pad);spans.append(hi-lo+2*pad)
        self.axis.set_box_aspect(spans);self.chart.draw_idle()

    def fit_model(self):
        self.fit_points(list(getattr(self,'xyz',{}).values()))

    def fit_selection(self):
        self.fit_points(self.selected_points)

    def set_camera(self,elev,azim):
        self.axis.view_init(elev=elev,azim=azim);self.chart.draw_idle()

    def highlight_inline_id(self):
        if not hasattr(self,'data'):return
        value=self.id_value.get().strip();kind=self.id_kind.get()
        if not value:
            self.highlight_keys([])
            return
        try:
            self.highlight_keys(inline_source_keys(kind,value,self.data))
        except ValueError as exc:
            self.highlight_keys([])
            self.status.set(str(exc))

    def reference(self):
        row=next(r for r in library() if r['name']==self.target.get())
        if row['source'].startswith('https://'):webbrowser.open(row['source'])

    def highlight(self):
        from urllib.parse import urlencode
        keys=self.selected_keys()
        if not keys:return
        try:
            query=plotly_query_for_key(keys[0],self.data)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        path=self.folder/'OpenSees_Element_Connectivity_3D.html'
        if path.is_file():
            webbrowser.open(path.resolve().as_uri()+'?'+urlencode(query))
        else:
            self.status.set('Source-connected 3D HTML is missing: '+str(path))

    def excel(self):
        _open_mapping_review_excel(self.folder, self.win)


def launch(parent,folder):
    """Create and return the MappingGUI window for the project folder. [REF docs/source/components/sections/mapping_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    return MappingGUI(parent,folder)


def show_parameter_sources(parent):
    """Open a window listing material parameter values and their citation status. [REF docs/source/components/sections/mapping_gui.py.md (software rule; no external source)]"""
    from OpenSees_Mapping_Audit_V125 import parameter_sources
    from OpenSees_Research_UI_V123 import scrollable_form
    win=tk.Toplevel(parent);win.title('Material parameter values and citation status')
    outer=scrollable_form(win,min_width=1150)
    ttk.Label(outer,text='A cited constitutive model does not validate numerical project inputs. Values below retain their actual source status.',wraplength=1050).pack(anchor='w')
    text=tk.Text(outer,width=140,height=32,wrap='word');text.pack(fill='both',expand=True)
    for row in parameter_sources():
        text.insert('end',f"{row['family']} / {row['parameter']}: {row['value'] if row['value'] is not None else 'REQUIRED'} {row['unit']}\n{row['status']}\n{row['source']}\n\n")
    text.configure(state='disabled')
    return win


def show_load_audit(parent,folder):
    """Open a window showing the ETABS-to-OpenSees load transfer audit. [REF docs/source/components/sections/mapping_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import os
    from OpenSees_Research_UI_V123 import scrollable_form
    data=collect(folder);win=tk.Toplevel(parent);win.title('Current ETABS source and assembled OpenSees load audit')
    outer=scrollable_form(win,min_width=1050)
    ttk.Label(outer,text='Current source-to-OpenSees load transfer',font=('Segoe UI',15,'bold')).pack(anchor='w')
    report=data['assembly'];text=tk.Text(outer,height=28,wrap='word');text.pack(fill='both',expand=True)
    text.insert('end','SOURCE EDB\n'+str(data['source_edb'])+'\n\n')
    text.insert('end','ASSEMBLED MODEL\n'+json.dumps({key:report.get(key) for key in ('elastic_assembled','assembly_errors','total_downward_load_kN','active_horizontal_seismic_weight_kN','gravity_by_pattern_kN')},indent=2)+'\n\n')
    text.insert('end','The assembled export integrates source frame/area loads and geometric self-weight using source pattern multipliers. The topology-only preview is a separate audit. Compare reactions, source weight conventions and mass against ETABS.\n\n')
    from OpenSees_Mapping_Audit_V125 import summarize_assembly_warnings
    text.insert('end','WARNINGS (grouped for readability; full source-specific list is saved in the export report)\n'+'\n'.join(summarize_assembly_warnings(report.get('warnings',[]))))
    bar=ttk.Frame(outer);bar.pack(fill='x',pady=5)
    ttk.Button(bar,text='Save and open review Excel',command=lambda:_open_mapping_review_excel(folder,win)).pack(side='left')
    ttk.Button(bar,text='Property and individual-element mapping',command=lambda:launch(win,folder)).pack(side='left',padx=5)
    ttk.Button(bar,text='3D loads with ID highlight',command=lambda:os.startfile(Path(folder)/'OpenSees_Load_Assignment_3D.html')).pack(side='left')
    ttk.Button(bar,text='Copy text',command=lambda:(win.clipboard_clear(),win.clipboard_append(text.get('1.0','end-1c')))).pack(side='left')
    return win
