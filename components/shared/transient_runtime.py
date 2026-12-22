"""Transient workload and measured timings; never change integration bounds to save time."""
from components.nbc105.constants import GRAVITY_M_S2
from pathlib import Path
import json,math,time
from OpenSees_Timing_V130 import stamp


def workload(motions,config,*,orientations=None):
    """Compute requested transient step counts without relaxing integration bounds.

    Args:
        motions: Selected motion pairs, samples and digitization intervals (s).
        config: Existing directional periods (s).
        orientations: Explicit subset for a preliminary linear worker.

    Returns:
        Cases, controlling time-step bounds, durations (s) and step counts.

    References:
        [REF docs/source/components/shared/transient_runtime.py.md]

    Limitations:
        Nonlinear substeps and iterations are additional; not a runtime guarantee.
    """
    trial = config.get('trial_duration_s')
    if trial in (None, ''):
        trial = 0.0
    trial = float(trial)
    if not math.isfinite(trial) or trial < 0:
        raise ValueError('Trial duration must be finite and nonnegative.')
    rows=[]
    for m in motions:
        single=m.get('mode')=='X_ONLY'
        digit=m['dt_x'] if single else min(m['dt_x'],m['dt_y'])
        axes=('x',) if single else ('x','y')
        bounds=dict(digitization=digit,T1_over_100=min(float(config['T1_'+a+'_s']) for a in axes)/100,Tn=min(float(config['Tn_'+a+'_s']) for a in axes),absolute_maximum=.01)
        if not all(math.isfinite(v) and v>0 for v in bounds.values()):raise ValueError('Time-step bounds must be positive and finite')
        dt=min(bounds.values())
        full_duration=(len(m['x'])-1)*m['dt_x'] if single else max((len(m['x'])-1)*m['dt_x'],(len(m['y'])-1)*m['dt_y'])
        duration = min(trial, full_duration) if trial else full_duration
        for orient in (orientations or (('X_ONLY',) if single else ('XY','YX'))):
            rows.append(dict(case=m['pair_id']+'_'+orient,dt_s=dt,duration_s=duration,
                requested_steps=math.ceil(duration/dt), full_record_duration_s=full_duration,
                full_record_steps=math.ceil(full_duration/dt),
                is_truncated_trial=duration < full_duration - 1e-9,
                controlling_bounds=[k for k,v in bounds.items() if math.isclose(v,dt)],bounds_s=bounds))
    return dict(cases=rows,total_cases=len(rows),total_requested_steps=sum(r['requested_steps'] for r in rows),
                total_full_record_steps=sum(r['full_record_steps'] for r in rows),
                note='Cases are enumerated above. Nonlinear substeps/iterations are additional; elapsed nonlinear time cannot be inferred from linear time alone.')


def save_workload(motions,config,*,orientations=None):
    """Write and return the existing transient workload report.

    Args:
        motions: Selected source motion pairs.
        config: Existing periods and output directory.
        orientations: Explicit subset for a preliminary linear worker.

    References:
        [REF docs/source/components/shared/transient_runtime.py.md]

    Limitations:
        Reports requested steps only; does not solve or accept a case.
    """
    report=workload(motions,config,orientations=orientations);path=Path(config['output_dir'])/'Transient_Workload_V133.json';path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(f"[WORKLOAD] {report['total_cases']} cases | {report['total_requested_steps']} requested steps | integration bounds retained",flush=True)
    return report


class CaseProfiler:
    """Record elapsed processing time and diagnostic information for one case.

    Args:
        folder: Case output directory.
        case: Case identifier.
        kind: Analysis kind.

    References:
        [REF docs/source/components/shared/transient_runtime.py.md]

    Limitations:
        Wall-clock measurements are machine-specific, not engineering acceptance.
    """
    def __init__(self,folder,case,kind):
        self.folder=Path(folder);self.case=case;self.kind=kind;self.started=stamp();self.clock=time.perf_counter();self.stages={};self.internal_steps=0;self.sample_seconds=0.;self.solve_clock=None;self.complete=False;self.solver_diagnostics={}
    def add(self,name,started):self.stages[name]=self.stages.get(name,0.)+time.perf_counter()-started
    def progress(self,done,total):
        elapsed=time.perf_counter()-self.solve_clock if self.solve_clock else 0.;rate=done/elapsed if elapsed>0 else 0.;eta=(total-done)/rate if rate else None
        print(f"[PERFORMANCE] {self.case}: {done}/{total} | {rate:.2f} requested steps/s | elapsed={elapsed:.1f}s | case ETA={eta:.1f}s" if eta is not None else f'[PERFORMANCE] {self.case}: preparing',flush=True)
    def finish(self,status='completed',error=None):
        if self.complete:return
        self.complete=True;elapsed=time.perf_counter()-self.clock
        result=dict(case=self.case,analysis=self.kind,status=status,error=error,started_at=self.started,finished_at=stamp(),elapsed_seconds=elapsed,stages_seconds=self.stages,accepted_internal_steps=self.internal_steps,recording_seconds=self.sample_seconds,solver_diagnostics=self.solver_diagnostics,scope='Measured wall time on this machine; solve stages include native solver and Python call overhead. ETA is current-case extrapolation, not a nonlinear suite guarantee.')
        path=self.folder/(self.case+'_Performance_V133.json');path.write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(f'[CASE TIMING] {self.case} | {status} | elapsed={elapsed:.3f}s | stages='+json.dumps(self.stages),flush=True)
        return result


def history_metadata(path,model,stories,limit_state,status="completed"):
    """Publish transient history provenance with a fresh exact model digest.

    Args:
        path: Accepted-history CSV path; write only its metadata sidecar.
        model: Model-builder script beside the assembled-model JSON.
        stories: Existing story/channel definitions.
        limit_state: Declared analysis limit state.
        status: Caller-supplied running, completed or incomplete status.

    References:
        [REF docs/source/components/shared/transient_runtime.py.md]

    Limitations:
        Source-byte identity is not physical equivalence or completion proof.
        Missing model data retains a null digest; no digest is cached.
    """
    import hashlib
    payload=Path(model).parent/'OpenSees_Complete_Model_Data_V118.json'
    digest = None
    if payload.is_file():
        # Stream every source byte, without materializing the complete JSON.
        with payload.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    report=dict(status=status,model_script=str(Path(model).resolve()),limit_state=limit_state,stories=stories,model_data_sha256=digest,displacement_reference='Gravity-preloaded baseline subtracted',sample_scope='All accepted adaptive substeps for nonlinear; every accepted step for linear',units=dict(translation='m',rotation='rad',time='s'))
    Path(str(path)+'.metadata.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


class HistoryStream:
    """Keep accepted history samples on disk even if a later interval fails.

    Args:
        path: History CSV destination.

    References:
        [REF docs/source/components/shared/transient_runtime.py.md]

    Limitations:
        The first accepted row sets the CSV schema. This writer does not
        establish physical completion or replace the accepted-history gate.
    """
    def __init__(self,path):
        import csv
        self.path=Path(path);self.file=self.path.open('w',newline='',encoding='utf-8-sig');self.writer=None;self.csv=csv
    def append(self,row):
        if self.writer is None:
            self.writer=self.csv.DictWriter(self.file,fieldnames=list(row));self.writer.writeheader()
        self.writer.writerow(row)
    def flush(self):
        if not self.file.closed:self.file.flush()
    def close(self):
        if not self.file.closed:self.file.close()


def acceleration_conversion(units,model_length_unit,scale):
    """Compute the existing acceleration unit conversion and scale factor.

    Args:
        units: Source acceleration units, g or m/s2.
        model_length_unit: Model length unit, m or mm.
        scale: Positive dimensionless record scale.

    Returns:
        Source and target units and the combined path factor.

    References:
        [REF components/nbc105/constants.py GRAVITY_M_S2]
        [REF docs/source/components/shared/transient_runtime.py.md]

    Limitations:
        Callers must establish the correct record units and avoid double scaling.
    """
    if model_length_unit not in ('m','mm') or units not in ('g','m/s2'):raise ValueError('Explicit g or m/s2 input and m or mm model length are required')
    scale=float(scale)
    if not math.isfinite(scale) or scale<=0:raise ValueError('Motion scale must be finite and positive')
    unit=(GRAVITY_M_S2 if units=='g' else 1.)*(1000. if model_length_unit=='mm' else 1.)
    return dict(source_units=units,model_acceleration_units=model_length_unit+'/s2',record_scale_factor=scale,unit_conversion=unit,total_path_factor=unit*scale)


def verify_post_start_history(rows, initial_time_s, requested_duration_s,
                              full_record_duration_s, max_step_s, solver_time_s):
    """Validate existing post-start samples without inventing an initial response.

    [REF docs/source/components/shared/transient_runtime.py.md]
    Time and increment bounds are seconds. Rows may be a sequence or a
    single-pass iterator. This checks numerical recorder completeness only,
    not native model equivalence or NBC design acceptance.
    """
    from components.nonlinear_time_history.full_record_gate import verify_numeric_accepted_row
    def number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError("History time and bounds must be finite numerical seconds")
        return float(value)
    start,requested,record,step_limit,clock=map(number,(
        initial_time_s,requested_duration_s,full_record_duration_s,max_step_s,solver_time_s))
    if requested<=0 or record<=0 or step_limit<=0 or requested>record:
        raise ValueError("Invalid requested/full history duration or step bound")
    tolerance=min(1e-7,step_limit*1e-5,requested*1e-5)
    if abs(start)>tolerance:
        raise ValueError("Transient history did not start at the zero-time gravity-frozen state")
    previous=start
    min_step=math.inf
    max_step=0.
    expected_columns=None
    first_time=None
    count=0
    for index,row in enumerate(rows):
        verify_numeric_accepted_row(row,row_index=index)
        columns=set(row)
        if expected_columns is None:
            expected_columns=columns
        elif columns!=expected_columns:
            raise ValueError("Inconsistent accepted history response channels")
        current=float(row["time_s"])
        if first_time is None:
            first_time=current
        count+=1
        actual=current-previous
        roundoff=min(.01*step_limit,max(1e-12,step_limit*1e-7,abs(previous)*1e-13))
        if actual<=0 or actual>step_limit+roundoff:
            raise ValueError("Accepted history increment is nonpositive or exceeds the integration bound")
        min_step=min(min_step,actual)
        max_step=max(max_step,actual)
        previous=current
    if count==0:
        raise ValueError("No accepted post-start history samples")
    if abs(previous-requested)>tolerance or abs(clock-previous)>tolerance:
        raise ValueError("Accepted history and solver clock do not reach the requested duration")
    full=abs(previous-record)<=tolerance
    return dict(status="FULL_DURATION_NUMERIC_SCREEN" if full else "TRUNCATED_DIAGNOSTIC",
                initial_time_s=start,first_time_s=first_time,
                achieved_time_s=previous,requested_duration_s=requested,
                full_record_duration_s=record,accepted_states=count,
                min_accepted_step_s=min_step,max_accepted_step_s=max_step,
                time_monotonic=True,accepted_channels_finite=True,
                full_record_completed=full,physical_validation="NOT_VERIFIED")


def history_completion_message(case, gate, details, *, declared_truncated=False):
    """Return a structured batch-ledger status using verified recorded duration.

    [REF docs/source/components/shared/transient_runtime.py.md]
    A configured diagnostic interval must not be reported as a full-record OK.
    """
    if declared_truncated or gate.get("full_record_completed") is not True:
        return (f"[TRUNCATED] {case}: analyzed {gate['achieved_time_s']:.12g}s "
                f"of {gate['full_record_duration_s']:.12g}s; diagnostic only, not a full-record result")
    return f"[OK] {case}: {details}"
