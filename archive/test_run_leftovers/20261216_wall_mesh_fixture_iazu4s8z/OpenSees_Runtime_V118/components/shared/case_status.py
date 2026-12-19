"""Thread-safe analysis case ledger and live GUI view; no inferred completion."""
import time,threading,datetime,re
from pathlib import Path

from components.inputs.output_contract import atomic_json


_CASE_START=re.compile(r'^\[START\]\s+([^:]+):')
_CASE_PROGRESS=re.compile(
    r'^\[PROGRESS\]\s+([^:]+):\s+(\d+)/(\d+)\s+steps,\s+t=([\d.eE+-]+)s')
_CASE_COMPLETE=re.compile(r'^\[OK\]\s+([^:]+):')
_CASE_TRUNCATED=re.compile(r'^\[TRUNCATED\]\s+([^:]+):\s+analyzed\s+([\d.eE+-]+)s\s+of\s+([\d.eE+-]+)s')


class CaseLedger:
 """Track per-case run status in a thread-safe JSON ledger saved atomically.

 Purpose: record the status and stage actually observed for each queued
 record/orientation or modal case so the GUI and exit gates never infer
 completion. Every case starts as QUEUED; only the caller moves it on.

 Args:
     path: Ledger JSON file.
     ids: Case keys.
     provenance: Optional dict of source/run identifiers stored under the
         "provenance" key (older ledgers without it stay readable).

 Raises: ValueError when provenance is not a dictionary (constructor) or a
 provenance field name is not a non-empty string (set_provenance).

 References:
     [REF docs/source/components/shared/case_status.py.md]

 Limitations: a COMPLETED row is a process/log status, not numeric or
 structural equivalence evidence and not engineering acceptance.
 """
 def __init__(self,path,ids,*,provenance=None):
  if provenance is not None and not isinstance(provenance,dict):
   raise ValueError('Case ledger provenance must be a dictionary')
  self.path=Path(path);self.lock=threading.RLock()
  self.provenance=dict(provenance or {})
  self.rows={i:dict(case=i,status='QUEUED',stage='Waiting',elapsed_s=0.) for i in ids}
  self.save()
 def save(self):
  with self.lock:
   self._write_rows(self.rows)
 def _write_rows(self,rows):
  payload=dict(updated_at=datetime.datetime.now().astimezone().isoformat(),
               cases=[{key:value for key,value in row.items() if key!='_start'}
                      for row in rows.values()])
  # Older history ledgers have no provenance field and remain readable.
  if self.provenance:payload['provenance']=dict(self.provenance)
  atomic_json(self.path,payload)
 def set_provenance(self,**values):
  """Attach the exact created run to an existing saved batch, atomically."""
  if any(not isinstance(key,str) or not key for key in values):
   raise ValueError('Invalid provenance field name')
  with self.lock:
   self.provenance.update(values)
   self.save()
 def set(self,key,status,stage):
  with self.lock:
   row=self.rows[key]
   if status in ('RUNNING','PREPARING') and '_start' not in row:row['_start']=time.monotonic()
   row.update(status=status,stage=stage)
   if '_start' in row:row['elapsed_s']=time.monotonic()-row['_start']
   self.save()
 def snapshot(self):
  with self.lock:
   return [dict(r,elapsed_s=time.monotonic()-r['_start'] if r['status'] in ('RUNNING','PREPARING') else r['elapsed_s']) if '_start' in r else dict(r) for r in self.rows.values()]
 def finish_pending(self,reason):
  with self.lock:
   now=time.monotonic()
   updates={
       key:dict(row,status='NOT COMPLETED',stage=reason,
                elapsed_s=now-row['_start'] if '_start' in row else row['elapsed_s'])
       for key,row in self.rows.items()
       if row['status'] in ('QUEUED','RUNNING','PREPARING')
   }
   if updates:
    self._write_rows({**self.rows,**updates})
    self.rows.update(updates)


def update_history_case(ledger,line,current_case=None):
 """Update an LTH/NLTH case from its structured stdout progress messages.

 Args:
     ledger: A CaseLedger or None.
     line: One stdout line.
     current_case: Case key currently running.

 Returns: the case key that is still running after a [START] or [PROGRESS]
 line, None after a [TRUNCATED] or [OK] line, and current_case unchanged for
 any other line, any case key absent from the ledger, or ledger=None.

 Assumptions: only the structured [START], [PROGRESS], [TRUNCATED] and [OK]
 line formats are recognised. A later [OK] line never overwrites a TRUNCATED,
 FAILED or NOT COMPLETED row, so a diagnostic truncation stays visible.

 References:
     [REF docs/source/components/shared/case_status.py.md]
 """
 if ledger is None:return current_case
 # Ordinary stdout cannot match any of the anchored status patterns.
 # Keep the regex path for non-string inputs and string subclasses.
 # [REF docs/source/components/shared/case_status.py.md]
 if type(line) is str and not line.startswith(
     ('[START]', '[PROGRESS]', '[TRUNCATED]', '[OK]')
 ):
  return current_case
 match=_CASE_START.search(line)
 if match:
  case=match.group(1).strip()
  if case in ledger.rows:
   ledger.set(case,'RUNNING','Building model, completing gravity, and preparing transient analysis')
   return case
 match=_CASE_PROGRESS.search(line)
 if match:
  case=match.group(1).strip()
  if case in ledger.rows:
   step,total=int(match.group(2)),int(match.group(3))
   percent=100.*step/total if total else 0.
   ledger.set(case,'RUNNING',
              f'Transient steps {step}/{total} ({percent:.1f}%), physical time {match.group(4)} s')
   return case
 match=_CASE_TRUNCATED.search(line)
 if match:
  case=match.group(1).strip()
  if case in ledger.rows:
   ledger.set(case,'TRUNCATED',
              f'Diagnostic interval {match.group(2)} s of {match.group(3)} s; not a full-record result')
   return None
 match=_CASE_COMPLETE.search(line)
 if match:
  case=match.group(1).strip()
  if case in ledger.rows:
   # A diagnostic truncation must not be overwritten by a later generic
   # [OK] message. A separate rerun uses a fresh ledger and run identity.
   if ledger.rows[case].get('status') in ('TRUNCATED','FAILED','NOT COMPLETED'):
    return None
   ledger.set(case,'COMPLETED','Configured record/orientation completed; inspect summary for full-record coverage')
   return None
 return current_case


def _terminate_history_process(process):
 if process is None or process.poll() is not None:
  return
 try:
  process.terminate()
 except OSError:
  if process.poll() is None:
   raise


def cancel_history_batch(holder):
 """Request cancellation.

 References:
     [REF docs/source/components/shared/case_status.py.md]
 """
 holder['cancelled']=True
 _terminate_history_process(holder.get('process'))
 if holder.get('ledger'):
  holder['ledger'].finish_pending('Stopped by user; no completion claimed')


def attach_history_process(holder, process):
 """Attach a child.

 References:
     [REF docs/source/components/shared/case_status.py.md]
 """
 holder['process']=process
 if holder.get('cancelled'):
  _terminate_history_process(process)


def panel(parent):
 """Build the case-status table and Stop control inside a Tk container.

 Args:
     parent: A tkinter container; tkinter is imported lazily so headless
         imports of this module stay possible.

 Returns: the shared holder dict with keys ledger, process and cancelled. The
 caller assigns holder['ledger'] and holder['process']; the table refreshes
 from ledger.snapshot() every 1000 ms and the button calls cancel_history_batch.

 References:
     [REF docs/source/components/shared/case_status.py.md]

 Limitations: the elapsed column is wall-clock time, not physical analysis time.
 """
 from tkinter import ttk
 box=ttk.LabelFrame(parent,text='Record / orientation completion (physical-step progress; elapsed is wall time)');box.pack(fill='x',pady=4)
 tree=ttk.Treeview(box,columns=('case','status','stage','elapsed'),show='headings',height=5)
 for c,w in [('case',190),('status',125),('stage',600),('elapsed',100)]:tree.heading(c,text=c);tree.column(c,width=w,stretch=c=='stage')
 scrollbar=ttk.Scrollbar(box,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=scrollbar.set)
 tree.pack(side='left',fill='x',expand=True);scrollbar.pack(side='right',fill='y')
 holder={'ledger':None,'process':None,'cancelled':False}
 ttk.Button(box,text='Stop selected batch',command=lambda:cancel_history_batch(holder)).pack(anchor='w')
 def tick():
  if not tree.winfo_exists():return
  ledger=holder['ledger']
  if ledger:
   for r in ledger.snapshot():
    vals=(r['case'],r['status'],r['stage'],format(r['elapsed_s'],'.1f')+' s')
    if tree.exists(r['case']):tree.item(r['case'],values=vals)
    else:tree.insert('', 'end',iid=r['case'],values=vals)
  tree.after(1000,tick)
 tick();return holder



def history_batch_exit_gate(ledger, exit_code, *, cancelled=False):
 """Return conservative history-run status from actual per-record completion.

 A zero child exit cannot turn TRUNCATED, missing, failed, or queued motion
 into a completed solver batch. COMPLETED means structured [OK] was observed
 for every requested record/orientation, not engineering/design acceptance.

 References:
     [REF docs/source/components/shared/case_status.py.md]
 """
 if cancelled:
  return {"status":"INTERRUPTED","complete":False,
          "reason":"Operator interrupted the history batch"}
 if exit_code!=0:
  return {"status":"FAILED","complete":False,
          "reason":"History runner exited nonzero: "+str(exit_code)}
 if ledger is None:
  return {"status":"INCOMPLETE","complete":False,
          "reason":"No per-record completion ledger available"}
 rows=ledger.snapshot()
 if not rows:
  return {"status":"INCOMPLETE","complete":False,
          "reason":"No configured record/orientation cases"}
 unfinished=[str(row["case"])+":"+str(row["status"]) for row in rows
             if row.get("status")!="COMPLETED"]
 if unfinished:
  return {"status":"INCOMPLETE","complete":False,
          "reason":"Unfinished or truncated record/orientation cases: "
                   +", ".join(unfinished[:20]),
          "total_cases":len(rows),
          "completed_cases":len(rows)-len(unfinished)}
 return {"status":"COMPLETED_SOLVER_ONLY","complete":True,
         "reason":"All configured record/orientations have structured [OK]; full physical duration and acceptance still require native review",
         "total_cases":len(rows),"completed_cases":len(rows)}


def modal_exit_status(cancelled, exit_code):
 """Map subprocess outcome to an honest modal case status.

 An operator-terminated solver may return a nonzero process exit code, but
 the outcome must be CANCELLED (not natural eigenanalysis failure).

 Args:
     cancelled: Operator stop flag.
     exit_code: Child-process return code (zero means a normal exit).

 Returns: "CANCELLED" when cancelled, else "FAILED" for a nonzero exit code,
 else "COMPLETED". COMPLETED is a process status only, not evidence that the
 eigenvalues are valid or that the model is accepted.

 References:
     [REF docs/source/components/shared/case_status.py.md]
 """
 if cancelled:
  return "CANCELLED"
 return "FAILED" if exit_code else "COMPLETED"
