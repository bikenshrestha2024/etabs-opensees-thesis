"""Saved MRSM reports; generation requires no new model/eigen solve."""
from pathlib import Path
import hashlib,json,math,re
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio
from OpenSees_Timing_V130 import timed_outputs


def _drift_basis_of(result):
    """Drift-basis label of a saved MRSM case: design-scaled like ETABS (legacy JSON lacks the key)."""
    return result.get('drift_basis','ETABS_COMPARISON')


def saved_cases(folder):
    """[REF docs/source/components/response_spectrum/reports.py.md]
    Discover real MRSM case files in both canonical and legacy directories.

    A state/case identity MUST NOT silently blend different model digests.
    A repeated result from the same model selects the latest original solver
    file, not a report ZIP copy. This is file-scoped selection, not acceptance.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import result_roots, export_root_for, mrsm_review_selection

    folder, manifest = mrsm_review_selection(folder)
    saved = folder / 'MRSM_Results_V132.json'
    if manifest is not None:
        candidates = [require_unlinked_export_path(saved)]
    elif saved.is_file():
        candidates = [saved]
    else:
        candidates=[folder/('MRSM_'+state)/'MRSM_Results_V132.json'
                    for state in ('ULS','SLS')]
        for root in result_roots(folder,stages=('MRSM',)):
            candidates.extend(root.rglob('MRSM_Results_V132.json'))
        if folder.is_dir() and export_root_for(folder)==folder:
            candidates.extend(folder.glob('MRSM_Results_V132.json'))
    excluded={'review_snapshots','organized_results','seismic_review_packages',
              'gravity_evidence_upload','etabs_comparison_v148','07_export_zip',
              '09_software_diagnostics','90_upload_packages'}
    paths=sorted({p.resolve() for p in candidates if p.is_file() and not
                  any(part.casefold() in excluded for part in p.parts)},
                 key=lambda p:(p.stat().st_mtime_ns,str(p)),reverse=True)
    unique={}
    conflicts=[]
    state_identities={}
    for path in paths:
        try:
            document=json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError,ValueError) as exc:
            raise ValueError('Unreadable MRSM saved result '+str(path)+': '+str(exc)) from exc
        if not isinstance(document,dict):
            raise ValueError('MRSM saved result is not a case dictionary: '+str(path))
        for key,case in document.items():
            if not isinstance(case,dict):
                raise ValueError('MRSM saved case is not an object: '+str(path)+' '+key)
            state=case.get('limit_state')
            digest=case.get('model_sha256')
            if state not in ('ULS','SLS') or not isinstance(digest,str) or not digest.strip():
                raise ValueError('MRSM saved case lacks explicit state/model identifier: '+str(path)+' '+key)
            # Old saved MRSM reference files sometimes contain a non-SHA
            # source label. Keep them READABLE, but do not promote that label
            # to the production six-case/source-hash acceptance gate.
            # The producer hashes its numerical implementation, not per-axis eigenvectors.
            # Require both available implementation identifiers, and a common drift basis.
            basis=(digest,case.get('support_case'),case.get('seismic_mass_policy'),
                   case.get('gravity_profile'),case.get('modal_numeric_sha256'),
                   case.get('implementation_sha256'),_drift_basis_of(case))
            if state in state_identities and state_identities[state][0]!=basis:
                conflicts.append((state,key,str(state_identities[state][1]),str(path)))
            else:
                state_identities.setdefault(state,(basis,path))
            identity=(state,key)
            if identity in unique:
                continue
            unique[identity]=(path,key,case)
    if conflicts:
        raise ValueError('Multiple incompatible MRSM models or policies within one limit state; '
                         'select a specific RUNS/.../02_RESULTS folder: '+repr(conflicts[:5]))
    return list(unique.values())

def _case_deformation(path,key,case):
    """Read the exact case-bound nodal envelope or explicitly label legacy data."""
    state=case['limit_state']
    if state not in ('ULS','SLS') or not re.fullmatch(r'[A-Za-z0-9_-]+',key):
        raise ValueError('Invalid MRSM deformation case identifier')
    target=path.parent/('Deformation_MRSM_'+state+'_'+key+'_V132.json')
    bound='deformation_sha256' in case
    digest=case.get('deformation_sha256')
    if bound and (not isinstance(digest,str) or not re.fullmatch(r'[a-fA-F0-9]{64}',digest)):
        raise ValueError('Invalid MRSM deformation SHA256 for '+key)
    if target.is_symlink():
        raise ValueError('Redirected MRSM deformation file: '+key)
    if not target.is_file():
        if bound:
            raise ValueError('MRSM deformation file missing for '+key)
        return None,'MISSING'
    raw=target.read_bytes()
    if bound and hashlib.sha256(raw).hexdigest()!=digest.lower():
        raise ValueError('MRSM deformation SHA256 mismatch for '+key)
    d=json.loads(raw.decode('utf-8-sig'))
    if not isinstance(d,dict):
        raise ValueError('Invalid MRSM deformation object: '+key)
    for field,expected in (('limit_state',state),('response_case',key),
                           ('model_sha256',case.get('model_sha256'))):
        if (bound or field in d) and d.get(field)!=expected:
            raise ValueError('MRSM deformation case identity mismatch: '+field+' '+key)
    return d,'SHA256_BOUND' if bound else 'LEGACY_UNBOUND'


def figures(cases):
    """Build saved MRSM response plots without rerunning the analysis.

    Args:
        cases: Ordered source path, response-case ID and case-result triples.

    Returns:
        Plot titles and Matplotlib figures containing saved shear, drift and
        available nodal displacement envelopes.

    References:
        [REF docs/source/components/response_spectrum/reports.py.md]

    Limitations:
        CQC component envelopes are non-concurrent; plots are not design
        acceptance. Missing or mismatched deformation evidence retains its
        existing explicit status or failure.
    """
    from matplotlib.figure import Figure
    items=[]
    for state in ('ULS','SLS'):
        rows=[(key,r) for _,key,r in cases if r['limit_state']==state]
        if not rows:continue
        fig=Figure(figsize=(11,7),layout='constrained');axes=fig.subplots(1,2)
        for key,r in rows:
            z=[v['height_m'] for v in r['stories']];label=r['axis']+' | '+('centered' if r.get('accidental_eccentricity_sign',0)==0 else 'e=+5% b' if r['accidental_eccentricity_sign']>0 else 'e=-5% b');style={0:'-',1:'--',-1:':'}[r.get('accidental_eccentricity_sign',0)]
            axes[0].plot([v['scaled_story_shear_kN'] for v in r['stories']],z,ls=style,label=label);axes[1].plot([v['design_drift_ratio'] for v in r['stories']],z,ls=style,label=label)
        axes[0].set(xlabel='Scaled storey shear (kN)',ylabel='Height above base (m)',title=state+' MRSM actions');axes[1].set(xlabel='Design edge drift ratio [ETABS_COMPARISON]',ylabel='Height above base (m)',title=state+' NBC §5.5 design drift; force scale excluded');axes[1].axvline(drift_limit_ratio(state),color='black',ls='--',label='NBC drift limit')
        for ax in axes:ax.grid(alpha=.25);ax.legend(fontsize=8)
        items.append((state+' MRSM: shear and drift',fig))
    comparison=Figure(figsize=(12,10),layout='constrained');grid=comparison.subplots(3,2,sharey='row',sharex='row')
    for col,state in enumerate(('ULS','SLS')):
        rows=[(path,key,r) for path,key,r in cases if r['limit_state']==state]
        for path,key,r in rows:
            z=[v['height_m'] for v in r['stories']];label=r['axis']+' '+key
            grid[0,col].plot([v['scaled_story_shear_kN'] for v in r['stories']],z,label=label)
            grid[1,col].plot([v['design_drift_ratio'] for v in r['stories']],z,label=label)
            d,evidence=_case_deformation(path,key,r)
            if d is not None:
                levels={};i=0 if r['axis']=='X' else 1
                mask=d.get('dof_availability',[True]*6)
                if i<len(mask) and mask[i] is True:
                    for tag,xyz in d['nodes'].items():
                        u=d['displacements'].get(str(tag),[])
                        if len(u)>i:levels[float(xyz[2])]=max(levels.get(float(xyz[2]),0.),abs(float(u[i]))*1000)
                if levels:
                    heights=sorted(levels);grid[2,col].plot([levels[z] for z in heights],heights,label=label+' ['+evidence+']')
        for row,title,unit in [(0,'Storey shear','kN'),(1,'Design edge drift','ratio'),(2,'Nodal deflection envelope','mm')]:
            grid[row,col].set(title=state+' '+title,xlabel=unit,ylabel='Elevation / height (m)');grid[row,col].grid(alpha=.25)
            if grid[row,col].lines:
                grid[row,col].legend(fontsize=7)
            else:
                grid[row,col].text(.5,.5,'No saved '+state+' '+title.lower()+' evidence',
                                   transform=grid[row,col].transAxes,ha='center',va='center',
                                   wrap=True,fontsize=10,color='#666666')
        if rows:
            grid[1,col].axvline(drift_limit_ratio(state),color='black',ls='--')
    comparison.suptitle('ULS left / SLS right | Deflection: saved non-concurrent CQC envelopes; force-only scale excluded')
    items.append(('ULS-SLS comparison: shear drift deflection',comparison))
    return items


def _set_report_column_widths(ws):
    """Set the existing uniform widths without visiting every response cell."""
    from openpyxl.utils import get_column_letter

    # The width is constant, not a function of any cell value.
    for index in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(index)].width = 22


def export_reports(folder):
    """Export the authoritative saved MRSM cases to Excel and plots.

    Args:
        folder: Selected saved-result folder and derived report destination.

    Returns:
        Path string for the generated MRSM workbook.

    Raises:
        ValueError: No saved cases or invalid case/deformation evidence.

    References:
        [REF docs/source/components/response_spectrum/reports.py.md]

    Limitations:
        Reads existing responses; does not solve a new model or establish
        native equivalence or code acceptance.
    """
    from components.inputs.output_layout import mrsm_review_selection

    output, _ = mrsm_review_selection(folder)
    return _export_reports(output)


@timed_outputs('MRSM charts and Excel report','folder')
def _export_reports(folder):
    cases = saved_cases(folder)
    if not cases:raise ValueError('No saved MRSM_Results_V132.json in '+str(folder))
    # Application runtime uses its existing openpyxl dependency, as the gravity and history exporters do.
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.chart import ScatterChart,Series,Reference
    wb=Workbook();summary=wb.active;summary.title='Case summary';summary.append(['MRSM saved analysis results — NBC 105:2025']);summary.append(['E0 = centered; Eplus/Eminus = signed 5% perpendicular breadth eccentric inertia. CQC envelopes are not concurrent physical states.']);summary.append(['Displacement/drift are not multiplied by the force-only section 7.5 base-shear scale.']);summary.append(['Saved cases: '+', '.join(f"{state}: {sum(r['limit_state']==state for _,_,r in cases)}" for state in ('ULS','SLS'))+' | Absent states have no saved evidence in this report.'])
    headers=['State','Axis','Case','Eccentricity sign','Raw V (kN)','ESM reference V (kN)','Force scale','Scaled V (kN)','Max design drift','Drift limit','Modal mass (%)','Analysis status','Source JSON','Drift basis','Nodal envelope evidence']
    summary.append(headers);storey=wb.create_sheet('Storey response');storey.append(['State','Case','Storey','Height (m)','Scaled shear (kN)','Elastic master drift','Design edge drift','Design master drift','Drift limit','Drift status','Drift basis'])
    modal=wb.create_sheet('Modal response');modal.append(['State','Case','Mode','Period (s)','Frequency (Hz)','Signed modal base shear (kN)','UX mode (%)','UY mode (%)','RZ mode (%)','UX cumulative (%)','UY cumulative (%)'])
    nodes=wb.create_sheet('Nodal 6DOF');nodes.append(['State','Case','OpenSees node','X (m)','Y (m)','Z (m)','Ux (m)','Uy (m)','Uz (m)','Rx (rad)','Ry (rad)','Rz (rad)','Scope'])
    derivation=wb.create_sheet('NBC 5.5 Deflections')
    derivation.append(['NBC §5.5.1-5.5.3','Elastic MRSM displacement is unamplified',
                       'ULS design displacement = Rmu × elastic; SLS design=elastic',
                       'Effective stiffness §3.4 and native equivalence need review'])
    derivation.append(['State','Case','Floor','Elevation m','Elastic master U m',
                       'Design master U m','Observed design/elastic factor',
                       'Elastic drift ratio','Design edge drift ratio','Limit',
                       'Numerical drift status','Code acceptance status','Drift basis'])
    basis=wb.create_sheet('Spectrum inputs')
    basis_keys=('soil','Z','I','R_mu','Omega_u','Omega_s','modal_damping_ratio',
                'esm_reference_period_s','esm_reference_weight_kN','esm_reference_design_cd')
    basis.append(('State','Case',*basis_keys,'Evidence'))
    chart_index=0
    for path,key,r in cases:
        spectrum=r.get('spectrum_basis',{})
        basis.append((r['limit_state'],key,*(spectrum.get(name) for name in basis_keys),
                      'Saved case values' if spectrum else 'See saved run config for legacy cases'))
        d,evidence=_case_deformation(path,key,r)
        limit=drift_limit_ratio(r['limit_state']);maxdrift=max(v['design_drift_ratio'] for v in r['stories']);summary.append([r['limit_state'],r['axis'],key,r.get('accidental_eccentricity_sign',0),r['unscaled_modal_base_shear_kN'],r['reference_ESM_base_shear_kN'],r['force_scale'],r['scaled_modal_base_shear_kN'],maxdrift,limit,r['mass_participation_percent'],r['status'],str(path),_drift_basis_of(r),evidence])
        first=storey.max_row+1
        for v in r['stories']:
            storey.append([r['limit_state'],key,v['story_number'],v['height_m'],
                          v['scaled_story_shear_kN'],v['elastic_drift_ratio'],
                          v['design_drift_ratio'],v.get('master_design_drift_ratio'),
                          limit,'WITHIN NUMERICAL LIMIT' if v['design_drift_ratio']<=limit else 'EXCEEDS',_drift_basis_of(r)])
            elastic=v.get('elastic_displacement_m')
            design=v.get('design_displacement_m')
            factor=(float(design)/float(elastic)
                    if elastic not in (None,0) and design is not None else None)
            derivation.append([r['limit_state'],key,v['story_number'],v['height_m'],
                               elastic,design,factor,v['elastic_drift_ratio'],
                               v['design_drift_ratio'],limit,
                               'WITHIN NUMERICAL LIMIT' if v['design_drift_ratio']<=limit else 'EXCEEDS',
                               'OPEN: effective stiffness, source native equivalence and site proof',_drift_basis_of(r)])
        if len(r['stories'])>1 and not r.get('accidental_eccentricity_sign',0):
            chart=ScatterChart();chart.title=r['limit_state']+' '+key+' storey shear';chart.x_axis.title='kN';chart.y_axis.title='Height (m)';chart.width=16;chart.height=10;chart.series.append(Series(Reference(storey,min_col=4,min_row=first,max_row=storey.max_row),Reference(storey,min_col=5,min_row=first,max_row=storey.max_row),title=key));summary.add_chart(chart,'O'+str(5+chart_index*20));chart_index+=1
        for i,v in enumerate(r['modal_rows']):modal.append([r['limit_state'],key,v['mode'],v['period_s'],v.get('frequency_Hz'),r['modal_base_shears_kN'][i],v.get('UX_participation_percent'),v.get('UY_participation_percent'),v.get('RZ_participation_percent'),v.get('UX_cumulative_percent'),v.get('UY_cumulative_percent')])
        if d is not None:
            mask=d.get('dof_availability',[True]*6)
            for tag,xyz in d['nodes'].items():
                u=d['displacements'].get(tag,[]);nodes.append([r['limit_state'],key,int(tag),*xyz,*[u[i] if i<len(u) and i<len(mask) and mask[i] else None for i in range(6)],'Non-concurrent positive CQC design component envelopes; missing legacy rotations left blank; '+evidence])
    sources=wb.create_sheet('Sources and units');sources.append(['Source','Meaning']);sources.append(['https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf','NBC §§4 and 5.5, pp. 21–27 and 36–37, and §§7.1–7.5, pp. 40–41']);sources.append(['https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/responseSpectrumAnalysis.html','Native modal responses combined with CQC']);sources.append(['kN-m-s; rotations rad','Dimensionless Cd converted to m/s2 using g = 9.81 m/s2 (NBC 105:2025 p. 7); displayed node translation envelopes are in metres.']);sources.append(['Case summary / Source JSON','Per-case numerical provenance; full member action and support diagnostics remain in sibling CSV files.'])
    sources.append(['https://doi.org/10.1002/eqe.4290090207',
                    'Wilson, Der Kiureghian and Bayo (1981), A replacement for the SRSS method in seismic analysis, pp. 187–192'])
    sources.cell(sources.max_row,1).hyperlink='https://doi.org/10.1002/eqe.4290090207'
    for ws in wb:
        header=5 if ws==summary else 2 if ws==derivation else 1;ws.freeze_panes='A'+str(header+1);ws.auto_filter.ref=f'A{header}:{ws.cell(ws.max_row,ws.max_column).coordinate}'
        for c in ws[header]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='16334C')
        _set_report_column_widths(ws)
        if ws==summary:ws.column_dimensions['M'].width=65
    from components.gravity.workbook_publishing import publish_workbook

    workbook_path = folder / 'MRSM_Results_V134.xlsx'
    publish_workbook(wb, workbook_path, temp_prefix='.mrsm_', temp_suffix='.xlsx.tmp')
    for title,fig in figures(cases):
        stem=title.split()[0]+'_MRSM_Profiles_V134'
        for ext in ('png','pdf'):fig.savefig(folder/(stem+'.'+ext),dpi=180)
    return str(workbook_path)


def launch(parent,folder):
    """Open the saved MRSM report viewer and existing export actions.

    Args:
        parent: Tk parent window.
        folder: Selected saved-result scope.

    Returns:
        Viewer Toplevel window.

    References:
        [REF docs/source/components/response_spectrum/reports.py.md]

    Limitations:
        Displays saved evidence only; does not rerun analysis or approve cases.
    """
    import tkinter as tk
    from tkinter import ttk,messagebox
    from OpenSees_Research_UI_V123 import embed_figures
    cases=saved_cases(folder);win=tk.Toplevel(parent);win.title('Saved MRSM graphs — ULS / SLS');win.geometry('1220x850')
    ttk.Label(win,text='E0: centered | Eplus: +5% breadth | Eminus: -5% breadth. X/Y denote force axis. Similar base-shear magnitudes can have different torsion and edge drift. This viewer does not rerun analysis.',wraplength=1150).pack(anchor='w')
    def export():
        try:messagebox.showinfo('MRSM reports',export_reports(folder),parent=win)
        except Exception as e:messagebox.showerror('MRSM reports',str(e),parent=win)
    actions=ttk.Frame(win);actions.pack(fill='x');ttk.Button(actions,text='Export saved data to Excel / PNG / PDF',command=export).pack(side='left')
    def open_book(state):
        try:
            current=saved_cases(folder)
            sources={p.parent for p,_,case in current if case['limit_state']==state}
            if not sources:
                messagebox.showinfo('MRSM Excel','No saved '+state+' result in selected scope. Run that state first.',parent=win)
                return
            books=sorted(p/'MRSM_Results_V134.xlsx' for p in sources
                         if (p/'MRSM_Results_V134.xlsx').is_file())
            if len(books)==1:
                __import__('os').startfile(str(books[0]))
            else:
                messagebox.showinfo('MRSM Excel','Export the selected saved data or open its exact run folder. Multiple or missing source workbooks are not auto-selected.',parent=win)
        except (OSError,ValueError) as exc:
            messagebox.showerror('MRSM Excel',str(exc),parent=win)
    for state in ('ULS','SLS'):ttk.Button(actions,text='Open '+state+' Excel',command=lambda state=state:open_book(state)).pack(side='left')
    body=ttk.Frame(win);body.pack(fill='both',expand=True)
    if cases:embed_figures(body,figures(cases))
    else:ttk.Label(body,text='Run MRSM or select the folder holding saved MRSM results.').pack()
    return win
