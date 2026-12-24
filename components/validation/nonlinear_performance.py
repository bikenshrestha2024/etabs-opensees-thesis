# NBC 105:2025 AUDIT NOTE: 5.5.3 contains the 0.025 ULS/0.006 SLS drift limits.
# Clause 9.3.3.1 references 5.6, which describes accidental eccentricity; retain a
# transparent cross-reference warning rather than silently inventing a correction.
# Performance checks require actual element-specific criteria and complete-record evidence.
# [REF R10 DUDBC NBC 105:2025 §§5.5.3 and 9.3.3.1, printed pp. 37, 48] The NBC constant below links to the official PDF.
"""Explicit nonlinear performance criteria and complete-suite assessment (V151)."""
from pathlib import Path
import csv,json,math,datetime,webbrowser
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio
from components.nbc105.clause_09_nonlinear_analysis import history_time_step_limit_s
NBC='https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'
NIST='https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v3.pdf'
FIELDS=['pair_id','orientation','status','model_sha256','metric','demand','unit','result_file']

def template(state='ULS'):
 """Build a performance criteria template with drift limits for the chosen limit state. [REF R10 NBC105-2025 §5.5.3, printed p. 37 (drift limits); §9.3.3.1 cross-reference flagged for review]"""
 if state not in ('ULS','SLS'):raise ValueError('Choose ULS or SLS')
 criteria=[]
 for axis in ('X','Y'):
  criteria.append(dict(metric='peak_edge_drift_'+axis,limit=drift_limit_ratio(state),unit='ratio',control='deformation',source=NBC,clause='5.5.3; 9.3.3.1 cross-reference discrepancy requires review',reviewed=False))
 for metric,unit,control in [('residual_drift','ratio','deformation'),('plastic_rotation','rad','deformation'),('concrete_compression_strain','strain','deformation'),('steel_strain','strain','deformation'),('wall_shear','kN','force'),('joint_shear','kN','force'),('BRB_ductility','ratio','deformation'),('FVD_stroke','m','deformation'),('FVD_force','kN','force')]:
  criteria.append(dict(metric=metric,limit=None,unit=unit,control=control,source='',clause='',reviewed=False))
 return dict(release='V151',performance_objective='PROJECT INPUT REQUIRED',limit_state=state,model_sha256='',expected_pair_ids=[],orientations=['XY','YX'],torsion_sensitive=True,criteria=criteria,notes='Each metric must identify its member/station/axis when needed. Supply component limits for actual detailing and axial load. No generic IO/LS/CP strains or rotations are assumed. Residual drift is not defined as the last sample of a truncated record. Drift limits are screens pending review of the 9.3.3.1 reference to 5.6, which is accidental eccentricity in this edition.')

def finite(value):
    """Return a finite float for demand, limit or saved history evidence.

    [REF docs/source/components/validation/nonlinear_performance.py.md]
    """
    if isinstance(value, bool):
        raise ValueError("Boolean demand, limit or history value")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid numeric demand, limit or history value") from exc
    if not math.isfinite(number):
        raise ValueError("Non-finite demand, limit or history value")
    return number


def _read_saved_evidence(path):
    """Read a saved JSON object without silently replacing duplicate keys.

    [REF docs/source/components/validation/nonlinear_performance.py.md]
    """
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key {key!r} in {path.name}")
            result[key] = value
        return result

    with path.open(encoding="utf-8-sig") as stream:
        return json.load(stream, object_pairs_hook=unique_object)


def _verify_full_record(row, limit_state, model_sha256):
    from components.shared.transient_runtime import verify_post_start_history

    selected = Path(row["result_file"]).expanduser().resolve()
    summary_path = (selected.with_name("NBC105_Nonlinear_Time_History_Summary_V116.json")
                    if selected.suffix.lower() == ".csv" else selected)
    if not summary_path.is_file():
        raise ValueError("Missing native nonlinear suite summary")
    summary = _read_saved_evidence(summary_path)
    if not isinstance(summary, dict) or not isinstance(summary.get("records"), list):
        raise ValueError("Invalid native nonlinear suite summary")
    if summary["limit_state_context"] != limit_state:
        raise ValueError("Result limit state differs from the assessment")
    matching = [record for record in summary["records"]
                if isinstance(record, dict) and (record.get("pair_id"), record.get("orientation"))
                == (row["pair_id"], row["orientation"])]
    if len(matching) != 1 or matching[0]["status"] != "COMPLETED_FULL_RECORD":
        raise ValueError("Result does not identify one completed full-record case")
    record = matching[0]
    duration = finite(record["full_record_duration_s"])
    history = (summary_path.parent / record["history_csv"]).resolve()
    if (history.parent != summary_path.parent
            or (selected.suffix.lower() == ".csv" and selected != history)):
        raise ValueError("Selected history differs from the saved case")
    metadata = _read_saved_evidence(history.with_name(history.name + ".metadata.json"))
    if (metadata["status"] != "completed" or metadata["limit_state"] != limit_state
            or metadata["model_data_sha256"] != model_sha256):
        raise ValueError("History metadata differs from the assessment model, state or completion")
    if duration <= 0 or not math.isclose(finite(record["duration_s"]), duration,
                                         rel_tol=0, abs_tol=1e-7):
        raise ValueError("Saved case duration differs from the earthquake record")
    gate = record.get("history_completion_gate")
    if (not isinstance(gate, dict)
            or gate.get("status") != "FULL_DURATION_NUMERIC_SCREEN"
            or any(gate.get(key) is not True for key in
                   ("full_record_completed", "time_monotonic", "accepted_channels_finite"))
            or type(gate.get("accepted_states")) is not int
            or gate["accepted_states"] < 2):
        raise ValueError("Missing or invalid full-record completion gate")
    step_bound = finite(record["analysis_dt_max_s"])
    record_dt = finite(record["record_dt_min_s"])
    modal_step_limit = min(
        history_time_step_limit_s(finite(summary[f"T1_{axis}_s"]),
                                  finite(summary[f"Tn_{axis}_s"]), record_dt)
        for axis in ("x", "y")
    )
    if not 0 < step_bound <= modal_step_limit:
        raise ValueError("Saved analysis step exceeds the digitization or modal integration bound")
    with history.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        columns = reader.fieldnames or []
        if ("time_s" not in columns or len(columns) < 2
                or len(set(columns)) != len(columns) or any(not name.strip() for name in columns)):
            raise ValueError("Accepted history requires time and named, unique response channels")
        checked = verify_post_start_history(
            reader, finite(gate["initial_time_s"]), finite(record["duration_s"]),
            duration, step_bound, finite(gate["achieved_time_s"]))
    if not checked["full_record_completed"] or checked["accepted_states"] != gate["accepted_states"]:
        raise ValueError("Accepted history does not match the full-record state count")
    for key in ("initial_time_s", "first_time_s", "achieved_time_s",
                "requested_duration_s", "full_record_duration_s",
                "min_accepted_step_s", "max_accepted_step_s"):
        if not math.isclose(finite(gate[key]), checked[key], rel_tol=1e-8, abs_tol=1e-12):
            raise ValueError("Accepted history completion gate differs: " + key)


def assess(config,rows):
 """Assess configured performance criteria against demand rows and return statuses. [REF R10 NBC105-2025 §§5.5.3 and 9.3.3.1, printed pp. 37, 48; project criteria are user input]"""
 expected=config.get('expected_pair_ids',[]);orientations=config.get('orientations',[]);digest=config.get('model_sha256','');out=[]
 verified_results=set()
 if len(expected)!=len(set(expected)):raise ValueError('Duplicate expected pair IDs')
 if orientations!=['XY','YX']:raise ValueError('Paired 3D assessment requires XY and YX')
 for criterion in config['criteria']:
  q=dict(criterion);q.update(status='NOT EVALUATED',reason='',demand=None,utilization=None)
  try:
   if not expected or not digest:raise ValueError('Supply expected suite and model SHA256')
   if len(digest)!=64 or any(c not in '0123456789abcdefABCDEF' for c in digest):raise ValueError('Model SHA256 must contain 64 hexadecimal characters')
   if any(not isinstance(pair,str) or not pair.strip() for pair in expected):raise ValueError('Pair IDs must be nonempty strings')
   if config.get('torsion_sensitive',True) and len(expected)<3:raise ValueError('NBC 9.3.2.1: three orthogonal pairs required for torsionally sensitive 3D assessment; smaller suite is a trial')
   if not config.get('performance_objective') or 'REQUIRED' in config['performance_objective']:raise ValueError('Specify performance objective')
   if config.get('limit_state') not in ('ULS','SLS'):raise ValueError('Invalid limit state')
   if criterion.get('reviewed') is not True or not criterion.get('source') or not criterion.get('clause'):raise ValueError('Criterion needs reviewed source and clause')
   if criterion.get('control') not in ('force','deformation'):raise ValueError('Specify force/deformation control')
   limit=finite(criterion['limit'])
   if limit<=0:raise ValueError('Positive acceptance limit required')
   values={}
   for r in rows:
    if r['metric']!=criterion['metric']:continue
    if r['pair_id'] not in expected:raise ValueError('Unexpected pair in demand evidence')
    if r['model_sha256']!=digest:raise ValueError('Demand model fingerprint differs')
    if r['unit']!=criterion['unit']:raise ValueError('Demand/limit units differ')
    if r['status']!='COMPLETED_FULL_RECORD':raise ValueError('Failed/truncated case is not full-record evidence')
    key=(r['pair_id'],r['orientation'])
    if key in values:raise ValueError('Duplicate metric/pair/orientation; distinguish member metrics')
    evidence_key=(r['result_file'],*key)
    if evidence_key not in verified_results:
     _verify_full_record(r,config['limit_state'],digest)
     verified_results.add(evidence_key)
    values[key]=abs(finite(r['demand']))
   keys={(pair,o) for pair in expected for o in orientations}
   if set(values)!=keys:raise ValueError('Missing or unexpected pair/orientation demands')
   pair_peaks=[max(values[pair,o] for o in orientations) for pair in expected]
   if len(expected)==7:raise ValueError('Exactly seven: NBC 9.3.3 wording needs interpretation')
   rule=criterion.get('aggregation','NBC_SUITE')
   if rule not in ('NBC_SUITE','MAXIMUM'):raise ValueError('Aggregation must be NBC_SUITE or MAXIMUM')
   demand=max(pair_peaks) if len(expected)<7 or rule=='MAXIMUM' else sum(pair_peaks)/len(pair_peaks)
   q.update(demand=demand,utilization=demand/limit,status='PASS' if demand<=limit else 'FAIL',statistic='maximum' if len(expected)<7 or rule=='MAXIMUM' else 'mean',pair_count=len(expected))
  except (OSError,ValueError,TypeError,KeyError,csv.Error) as exc:q['reason']=str(exc)
  out.append(q)
 return dict(overall='FAIL' if any(r['status']=='FAIL' for r in out) else 'INCOMPLETE' if not out or any(r['status']=='NOT EVALUATED' for r in out) else 'SUPPLIED CRITERIA PASS',checks=out,scope='Only supplied metrics assessed. Convergence, drift or coupon PASS is not building acceptance.',finished=datetime.datetime.now().astimezone().isoformat())

def launch(parent,folder):
 """Open the nonlinear performance objectives and acceptance window. [REF docs/source/components/validation/nonlinear_performance.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
 import tkinter as tk
 from tkinter import ttk,filedialog,messagebox
 win=tk.Toplevel(parent);win.title('Nonlinear performance objectives and acceptance - V151');win.geometry('1150x780')
 root=Path(folder);state=tk.StringVar(value='ULS');bar=ttk.Frame(win);bar.pack(fill='x');ttk.Combobox(bar,textvariable=state,values=['ULS','SLS'],state='readonly',width=8).pack(side='left')
 ttk.Label(win,text='Define objective, actual model SHA, expected earthquake pairs, and sourced component limits. Import completed full-record metric evidence. No automatic project approval.',wraplength=1100).pack(fill='x')
 tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True);editframe=ttk.Frame(tabs);resultframe=ttk.Frame(tabs);tabs.add(editframe,text='Editable criteria JSON');tabs.add(resultframe,text='Assessment')
 text=tk.Text(editframe,wrap='none');ys=ttk.Scrollbar(editframe,command=text.yview);xs=ttk.Scrollbar(editframe,orient='horizontal',command=text.xview);text.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);text.grid(row=0,column=0,sticky='nsew');ys.grid(row=0,column=1,sticky='ns');xs.grid(row=1,column=0,sticky='ew');editframe.rowconfigure(0,weight=1);editframe.columnconfigure(0,weight=1)
 output=tk.Text(resultframe,wrap='word');output.pack(fill='both',expand=True);current={'rows':[]}
 objective=tk.StringVar(value='PROJECT INPUT REQUIRED')
 ttk.Combobox(win,textvariable=objective,values=['PROJECT INPUT REQUIRED','Operational','Immediate Occupancy (IO)','Life Safety (LS)','Collapse Prevention (CP)'],state='readonly').pack(fill='x',before=tabs)
 def reset():text.delete('1.0','end');text.insert('1.0',json.dumps(template(state.get()),indent=2))
 def apply_objective(*args):
  try:
   data=json.loads(text.get('1.0','end'));data['performance_objective']=objective.get();data['acceptance_basis']='Supply applicable component standard/table, hazard level, detailing, axial load and deformation definition; objective label supplies no numerical limits.';text.delete('1.0','end');text.insert('1.0',json.dumps(data,indent=2))
  except Exception:pass
 objective.trace_add('write',apply_objective)
 def load():
  path=filedialog.askopenfilename(parent=win,filetypes=[('JSON','*.json')])
  if path:text.delete('1.0','end');text.insert('1.0',Path(path).read_text(encoding='utf-8-sig'))
 def save():
  try:
   data=json.loads(text.get('1.0','end'));path=filedialog.asksaveasfilename(parent=win,defaultextension='.json',initialfile='Nonlinear_Performance_V151.json')
   if path:Path(path).write_text(json.dumps(data,indent=2),encoding='utf8')
  except Exception as e:messagebox.showerror('Criteria',str(e),parent=win)
 def demands():
  path=filedialog.askopenfilename(parent=win,filetypes=[('Metric demands CSV','*.csv')])
  if path:
   base=Path(path).resolve().parent
   with Path(path).open(encoding='utf-8-sig',newline='') as stream:
    current['rows']=[{**row,'result_file':str(base/row['result_file'])} for row in csv.DictReader(stream)]
 def csv_template():
  path=filedialog.asksaveasfilename(parent=win,defaultextension='.csv',initialfile='Nonlinear_Metric_Demands_V151.csv')
  if path:
   with Path(path).open('w',encoding='utf-8-sig',newline='') as stream:csv.writer(stream).writerow(FIELDS)
 def evaluate():
  try:
   report=assess(json.loads(text.get('1.0','end')),current['rows']);output.delete('1.0','end');output.insert('1.0',json.dumps(report,indent=2));tabs.select(resultframe)
   path=filedialog.asksaveasfilename(parent=win,defaultextension='.json',initialfile='Nonlinear_Performance_Report_V151.json')
   if path:Path(path).write_text(json.dumps(report,indent=2),encoding='utf8')
  except Exception as e:messagebox.showerror('Performance inputs',str(e),parent=win)
 for label,fn in [('New state template',reset),('Load criteria',load),('Save criteria',save),('Demand CSV template',csv_template),('Load demands',demands),('Assess / export JSON',evaluate)]:ttk.Button(bar,text=label,command=fn).pack(side='left')
 ttk.Button(win,text='NBC 105:2025 source',command=lambda:webbrowser.open(NBC)).pack(anchor='w');ttk.Button(win,text='NIST RC nonlinear modelling and acceptance guidance',command=lambda:webbrowser.open(NIST)).pack(anchor='w');reset();return win
