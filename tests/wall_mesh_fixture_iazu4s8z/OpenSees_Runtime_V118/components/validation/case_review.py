"""Compare saved responses and expose combination/preload coverage without inventing runs."""
from pathlib import Path
import csv
import hashlib
import json
import math
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio

WORKBOOK_NAME = "All_Case_Review_V142.xlsx"
REPORT_NAME = "All_Case_Review_V142.json"
FIGURE_NAME = "Drift_Deflection_Comparison_V142.png"

def collect(folder):
    """Collect saved drift, deflection and load-combination coverage rows from result folders. [REF docs/source/components/validation/case_review.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    from OpenSees_Design_Checks_V135 import scan_drift,combinations
    from components.inputs.output_layout import export_root_for, result_roots
    folder=Path(folder)
    export_root=export_root_for(folder)
    # Source-compatible reader: both canonical and archived result roots.
    # The helper avoids scanning a selected case twice through its parent.
    roots=result_roots(folder, stages=("ESM", "MRSM", "LTHA", "NLTHA"))
    rows=[];issues=[]
    for root in roots:
        new_rows,new_issues=scan_drift(root)
        rows.extend(new_rows);issues.extend(new_issues)
    if not roots:
        issues.append(dict(status='MISSING_RESULTS_ROOT',
                           reason='Neither legacy nor canonical analysis stage outputs were found; run compatible seismic analysis first.',
                           file=str(export_root)))
    # All compatible source files are read; duplicate path/row identities from
    # overlapping aliases must never become extra plotted response values.
    distinct=set()
    unique=[]
    for row in rows:
        key=tuple((k,json.dumps(v,sort_keys=True,default=str)) for k,v in sorted(row.items()))
        if key not in distinct:
            unique.append(row)
            distinct.add(key)
    rows=unique
    profiles=[]
    for path in folder.rglob('Gravity_Profile_*_V142.json'):
        if path.is_symlink():
            issues.append(dict(status='LINKED_GRAVITY_PROFILE_REFUSED',file=str(path)))
            continue
        try:
            item=json.loads(path.read_text(encoding='utf-8-sig'))
            if not isinstance(item,dict) or not isinstance(item.get('gravity_context',{}),dict):
                raise ValueError('Gravity profile/context must be JSON objects')
            profiles.append(dict(file=str(path),limit_state=item.get('limit_state'),
                                 **item.get('gravity_context',{})))
        except (OSError,ValueError,TypeError) as exc:
            issues.append(dict(status='INVALID_GRAVITY_PROFILE',file=str(path),error=str(exc)))
    deflections=[]
    for root in roots:
      for path in root.rglob('Floor_Edge_Drift_*.csv'):
        if path.is_symlink():
            issues.append(dict(status='LINKED_FLOOR_EDGE_DRIFT_REFUSED',file=str(path)))
            continue
        try:
            with path.open(encoding='utf-8-sig',newline='') as stream:
                for row in csv.DictReader(stream):
                    if row.get('floor_displacement_m') in (None,''):
                        continue
                    number=float(row['floor_displacement_m'])
                    if not math.isfinite(number):
                        raise ValueError('Nonfinite floor-edge displacement')
                    deflections.append(dict(file=str(path),case=path.stem,
                        limit_state=row.get('limit_state',''),
                        storey=row.get('story_number'),position_basis='STOREY',axis=row.get('axis',''),
                        edge=row.get('edge',''),
                        displacement_m=number,
                        scope='Saved floor-edge response; verify source model and combination before comparison'))
        except (OSError,ValueError,TypeError,OverflowError,csv.Error) as exc:
            issues.append(dict(status='INVALID_FLOOR_EDGE_DRIFT',file=str(path),error=str(exc)))
            deflections=[row for row in deflections if row.get('file')!=str(path)]
    for root in roots:
      for path in root.rglob('Deformation_*.json'):
        if path.is_symlink():
            issues.append(dict(status='LINKED_DEFORMATION_REFUSED',file=str(path)))
            continue
        try:
            item=json.loads(path.read_text(encoding='utf-8-sig'))
            if not isinstance(item,dict):
                raise ValueError('Deformation document must be a JSON object')
            state=item.get('limit_state','')
            if state not in ('ULS','SLS'):continue
            nodes=item.get('nodes',{})
            displacements=item.get('displacements',{})
            if not isinstance(nodes,dict) or not isinstance(displacements,dict):
                raise ValueError('Deformation nodes/displacements must be objects')
            levels={}
            for tag,xyz in nodes.items():
                u=displacements.get(str(tag),[])
                if len(u)<2:continue
                z=float(xyz[2])
                components=[float(u[idx]) for idx in (0,1)]
                if not all(math.isfinite(v) for v in (z,*components)):
                    raise ValueError('Nonfinite deformation elevation/displacement')
                z=round(z,7)
                for idx,axis in enumerate(('X','Y')):
                    levels[z,axis]=max(levels.get((z,axis),0.),abs(components[idx]))
            for (z,axis),value in levels.items():
                deflections.append(dict(file=str(path),case=path.stem,
                    limit_state=state,storey=z,position_basis='ELEVATION_M',axis=axis,displacement_m=value,
                    scope='Maximum absolute saved nodal component at elevation (m); CQC envelopes are non-concurrent; no force-only scale applied'))
        except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError) as exc:
            issues.append(dict(status='INVALID_DEFORMATION_RESULT',file=str(path),error=str(exc)))
    coverage=[]
    for case in combinations(nonparallel=True):
        for method in ('ESM','MRSM','LTH'):
            coverage.append(dict(case=case['case'],limit_state=case['limit_state'],method=method,factors=json.dumps(case['factors']),status='REQUIRES CASE-SPECIFIC RESULT / IDENTITY REVIEW',note='Existing similar state/direction files do not prove this full combination was solved; CQC envelopes cannot be treated as concurrent signed actions.'))
    distinct_deflections={}
    for item in deflections:
        key=(item['file'],item['case'],item['limit_state'],item['position_basis'],item['storey'],
             item['axis'],item.get('edge'),item['displacement_m'])
        distinct_deflections.setdefault(key,item)
    deflections=list(distinct_deflections.values())
    from components.validation.saved_case_identity import (
        current_export_model_sha,identity_screen)
    selected_model_sha=current_export_model_sha(export_root)
    rows,drift_source_issues=identity_screen(
        rows,expected_model_sha=selected_model_sha)
    deflections,deflection_source_issues=identity_screen(
        deflections,expected_model_sha=selected_model_sha)
    issues.extend(drift_source_issues)
    issues.extend(deflection_source_issues)
    # Search results may reference different model configurations. A scan is
    # not authority to blend them into a validated ULS/SLS design envelope.
    issues.append(dict(status='SOURCE_IDENTITIES_REQUIRE_REVIEW',
                       reason='Result locations alone do not verify model SHA, loading, support case or ULS/SLS compatibility. Do not combine unlike source cases.'))
    # The V142 chart must never silently represent absent data as a zero drift.
    # A gravity-only run legitimately has no seismic interstorey drift.
    if not rows:
        issues.append(dict(status='NO_SAVED_SEISMIC_DRIFT',
                           reason='No recognized ULS/SLS Drift_Check_, Floor_Edge_Drift_ or MRSM_Results_V132 response found. Gravity/P-Delta preload alone does not calculate seismic design drift.',
                           searched_paths=[str(p) for p in roots]))
    if not deflections:
        issues.append(dict(status='NO_SAVED_LATERAL_DEFLECTION',
                           reason='No recognized floor-edge displacement or deformation results found. Do not treat an empty chart as zero response.',
                           searched_paths=[str(p) for p in roots]))
    return dict(drift=rows,deflection=deflections,issues=issues,
                selected_serialized_model_sha256=selected_model_sha,
                source_mismatch_excluded_count=len(drift_source_issues)+len(deflection_source_issues),
                searched_paths=[str(p) for p in roots],
                preload_profiles=profiles,combination_coverage=coverage)


def _review_workbook(result):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook

    wb=Workbook();wb.remove(wb.active)
    for key,title in [('drift','Saved drift'),('deflection','Saved deflection'),('preload_profiles','PDelta preload provenance'),('combination_coverage','Combination coverage'),('issues','Read errors')]:
        ws=wb.create_sheet(title);items=result[key]
        if items:
            keys=list(dict.fromkeys(k for r in items for k in r));ws.append(keys)
            for item in items:ws.append([json.dumps(item.get(k)) if isinstance(item.get(k),(dict,list)) else item.get(k) for k in keys])
            ws.auto_filter.ref=ws.dimensions;ws.freeze_panes='A2'
    rootsheet=wb.create_sheet('Searched result paths');rootsheet.append(['Path scanned','Found']);
    for scanned in result.get('searched_paths',[]):rootsheet.append([scanned,Path(scanned).is_dir()]);
    note=wb.create_sheet('Read first');note.append(['Missing combination results are not PASS. Profiles select gravity preloads for future fresh model runs, with original seismic mass retained.'])
    note.append(['AS_CONFIGURED = source configured preload; GRAVITY_1.0D_1.0L = 100% dead + 100% live comparison; GRAVITY_1.2D_1.5L; UPLIFT_0.9D. Snow/liquid/earth/wind/vertical earthquake applicability still requires project action data.'])
    note.append(['Linear time history is a linear transient model about a selected preloaded state. It is not a full nonlinear PDelta time-history solution. Positive CQC component envelopes are not concurrent deformed shapes.'])
    note.append(["In Saved deflection, position_basis tells whether storey holds a storey number or an elevation in metres. Use file, case, axis and edge to identify each saved series."])
    return style_workbook(wb)


def export(folder):
    """Publish a new saved-case review. [REF docs/source/components/validation/case_review.py.md]"""
    from components.inputs.output_contract import (
        atomic_json, create_case_run, record_case_status, stage_new_report_bundle,
    )
    from components.inputs.output_layout import existing_export_root

    project = existing_export_root(folder)
    result = collect(project)
    # The compatibility launcher executes this file under its own __file__.
    source = Path(export.__code__.co_filename)
    run = create_case_run(project, "SOFTWARE_DIAGNOSTICS", "SAVED_CASE_REVIEW",
                          state="SOURCE_ONLY", model_sha256=result["selected_serialized_model_sha256"],
                          source_script_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    try:
        with stage_new_report_bundle(run / "02_RESULTS", (WORKBOOK_NAME, REPORT_NAME)) as (output, staged):
            _review_workbook(result).save(staged / WORKBOOK_NAME)
            atomic_json(staged / REPORT_NAME, result)
    except (OSError, TypeError, ValueError):
        record_case_status(run, "FAILED", message="Saved-case review publication failed")
        raise
    record_case_status(run, "INCOMPLETE", message="Saved-case review published. Native analysis remains unverified.")
    return result, output


def _plot_saved_series(ax, rows, value_key, scale):
    """Draw finite points independently for each saved source, case, axis and edge.

    [REF docs/source/components/validation/case_review.py.md]
    """
    series = {}
    for row in rows:
        try:
            position = float(row["storey"])
        except (TypeError, ValueError, OverflowError):
            continue
        value = abs(row[value_key]) * scale
        if math.isfinite(position) and math.isfinite(value):
            key = (row["file"], row["case"], row["axis"], row.get("edge"))
            series.setdefault(key, []).append((position, value))
    for points in series.values():
        points.sort(key=lambda point: point[0])
        positions, values = zip(*points)
        ax.plot(values, positions, marker=".")
    if not series:
        ax.text(0.5, 0.5, "No saved points to plot", transform=ax.transAxes, ha="center", va="center")


def _review_figure(result):
    """Plot saved drift ratios and deflection in millimetres for the GUI and PNG.

    [REF docs/source/components/validation/case_review.py.md]
    """
    from matplotlib.figure import Figure

    figure = Figure(figsize=(11, 9), layout="constrained")
    axes = figure.subplots(3, 2)
    for col, state in enumerate(("ULS", "SLS")):
        drift = axes[0, col]
        _plot_saved_series(drift, (row for row in result["drift"] if row["limit_state"] == state),
                           "demand", 1)
        drift.axvline(drift_limit_ratio(state), color="red", ls="--", label="NBC 105 drift limit")
        drift.set(title=f"{state} saved drift", xlabel="Design drift ratio", ylabel="Storey")
        for panel, basis, position, title in (
            (1, "STOREY", "Storey", "floor-edge deflection"),
            (2, "ELEVATION_M", "Elevation (m)", "nodal deflection"),
        ):
            deflection = axes[panel, col]
            rows = (row for row in result["deflection"]
                    if row["limit_state"] == state and row["position_basis"] == basis)
            _plot_saved_series(deflection, rows, "displacement_m", 1000)
            deflection.set(title=f"{state} saved {title}",
                           xlabel="Absolute displacement (mm)", ylabel=position)
    for ax in axes.flat:
        ax.grid(alpha=.25)
    if not result["drift"] and not result["deflection"]:
        figure.suptitle("NO SAVED SEISMIC RESPONSE — NOT ZERO DRIFT; CHECK CASE RESULTS AND IDENTITY",
                        color="#a13c23", fontsize=11)
    return figure


def launch(parent,folder):
    """Open the saved drift and combination coverage review window. [REF docs/source/components/validation/case_review.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,messagebox
    from components.inputs.output_contract import stage_new_report_bundle
    from OpenSees_Research_UI_V123 import embed_figures
    win=tk.Toplevel(parent);win.title('V142 saved drift / deflection and combination coverage');win.geometry('1200x800');controls=ttk.Frame(win);controls.pack(fill='x')
    ttk.Label(controls,text='Full gravity: 100% D + all L. Seismic runs: NBC 105:2025 Table 5-1. Select other gravity combinations only in the Gravity window.').pack(side='left')
    text=tk.StringVar();ttk.Label(win,textvariable=text,wraplength=1150).pack(fill='x');body=ttk.Frame(win);body.pack(fill='both',expand=True)
    def refresh():
        """Re-run ``export`` and redraw the ULS/SLS drift and deflection charts and status text.

        Failures are shown in a message box. The comparison PNG is saved beside the workbook.
        """
        try:
            result, out = export(folder)
            fig = _review_figure(result)
            embed_figures(body,[('ULS / SLS saved responses',fig)])
            with stage_new_report_bundle(out.parent / "04_FIGURES", (FIGURE_NAME,)) as (_, staged):
                fig.savefig(staged / FIGURE_NAME, dpi=150)
            text.set(str(len(result['drift']))+' saved drift rows; '+str(len(result['deflection']))+
                     ' saved deflection rows. '+('NO VERIFIED RESPONSE: open Read errors worksheet and check analysis source paths. ' if not result['drift'] and not result['deflection'] else '')+
                     'Full combination coverage remains subject to explicit case/identity verification. Workbook: '+str(out/WORKBOOK_NAME))
        except Exception as exc:messagebox.showerror('Case review',str(exc),parent=win)
    ttk.Button(controls,text='Refresh / export comparison',command=refresh).pack(side='left');refresh();return win
