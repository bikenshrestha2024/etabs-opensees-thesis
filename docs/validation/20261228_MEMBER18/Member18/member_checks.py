"""Read finished Depth650 quick-check pages. No solver, queue mutation or publication.

Run from the repository root. Use --cases <Depth650_4000/Cases> to include
finished local windows and recover selected peak times. Absolute times are
seconds from the start of the original record. Leave missing times blank.
Supply --completed <finished-folder> for a finished
window that has no published page yet. Preserve a distinct dataset for each
design. Ratios describe project screens or comparisons, never design acceptance.
"""
import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

REPORTS = Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050')
RUNS = Path('docs/validation/20261227_DEPTH650_4000/QuickResults/Runs')
FIELDS = ('layout earthquake direction part member check status ratio demand capacity unit '
          'storey object time_s remark source model_sha256 key role basis time_source').split()
KINDS = {'Steel plates':'Steel plate','Walls':'Shear wall','Coupling beams':'Coupling beam',
         'Beams':'Beam','Columns':'Column','Braces':'Brace','Dampers':'FVD'}
TITLES = {
    'column_core':'Confined core strain', 'column_shear':'Shear', 'column_axial':'Axial compression',
    'beam_core':'Confined core strain', 'beam_shear':'Shear', 'beam_shear_torsion':'Shear with torsion',
    'wall_core':'Confined end strain', 'wall_shear_bars':'Horizontal bar strain',
    'wall_shear_struts':'Diagonal concrete strain', 'wall_shear_angle':'Pier shear angle',
    'wall_shear_strength':'Expected wall strength', 'wall_shear_storey':'Storey shear',
    'wall_shear_pier':'Pier shear', 'wall_shear_storey_concrete':'RC only, storey shear',
    'wall_shear_pier_concrete':'RC only, pier shear', 'wall_aci_concrete':'Vertical concrete strain',
    'wall_aci_bars':'Vertical bar strain', 'wall_shear':'Design shear stress',
    'wall_bars':'Horizontal steel area', 'wall_bars_concrete':'RC only, horizontal bars',
    'plate_shear':'In-plane shear', 'plate_use':'Concurrent N, M and V',
    'coupling_shear':'Shear at yield', 'coupling_turn':'Post-yield hinge rotation',
    'brace_shortening':'Post-buckling shortening', 'brace_extension':'Post-yield extension',
    'brace_fracture':'Deformation range', 'brace_tension':'Tension', 'brace_compression':'Compression',
    'damper_force':'Force with margins', 'damper_stroke':'Terminal travel with margins'
}
NOTES = {
    'column_axial':'Static axial reference with gravity. Biaxial capacity requires a separate check.',
    'plate_use':'Sampled in-plane interaction. Section force recovery and composite action remain open.',
    'plate_shear':'Every-step shear envelope. Composite transfer remains open.',
    'brace_tension':'Yield reference. See post-yield extension.',
    'brace_compression':'Buckling reference. See post-buckling shortening.',
    'brace_fracture':'Range sensitivity. Cyclic fracture capacity remains open.',
    'coupling_shear':'Yield reference. Check hinge rotation separately.',
    'wall_shear':'Separate design stress comparison.',
}


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def identity(values):
    return (values['event'], values['direction'], int(values['part']), values['layout'])


def validate(values, models):
    if values['layout'] not in models or values['model_sha256'] != models[values['layout']]['parent']:
        raise ValueError(f"Model mismatch for {identity(values)}. Separate revisions before comparing.")
    if values['full_record'] or int(values['accepted_steps']) <= 0 or float(values['length_s']) <= 0:
        raise ValueError(f"Expected a finished quick check for {identity(values)}")


def published(folder):
    rows = read(folder/'Checks.csv')
    legs = read(folder/'Dampers.csv') if (folder/'Dampers.csv').is_file() else []
    plates = read(folder/'Steel_plates.csv') if (folder/'Steel_plates.csv').is_file() else []
    if any(float(r['plate_mm']) != 36 for r in plates):
        raise ValueError(f'Unexpected plate section in {folder}')
    fields = min((1 + 2*bool(r.get('use')) + 3*all(r.get(k) for k in
                  ('V_OUT_kN','M_OUT_kNm','T_kNm')) for r in plates), default=0)
    for row in rows:
        if row['check'] in ('plate_shear','plate_use') and plates:
            col = 'ratio' if row['check']=='plate_shear' else 'use'
            peak = max(float(p[col]) for p in plates)
            # Shear is the envelope of every accepted step. The pier table samples a subset.
            if not math.isclose(peak, float(row['use']), rel_tol=1e-7) and (
                    col=='use' or peak > float(row['use'])):
                raise ValueError(f'Inconsistent plate results in {folder}')
    return rows, legs, fields


def finished(repo, folder, models):
    """Use the same postprocessor as the publisher, only for explicit finished folders."""
    end = json.loads((folder/'Completed.json').read_bytes())
    card = json.loads((folder/'Inputs.json').read_bytes())
    plan = card['plan']
    if (end['status'] != 'NONLINEAR_RC_PROCESS_FINISHED' or not plan['peak_window']
            or plan['limit_state'] != 'ULS' or plan['beam_axial'] != 1e-5
            or card['model_sha256'] != models[card['layout']]['parent']
            or end['model_sha256'] != card['model_sha256']):
        raise ValueError(f'Not a finished P36 quick check in {folder}')
    sys.path.insert(0, str(repo))
    from components.nonlinear_time_history import record_demands, report_tables, result_book, run_health, run_page
    design = json.loads((folder/'Reinforcement_Design.json').read_bytes())
    if design['model_sha256'] != card['model_sha256']:
        raise ValueError('Reinforcement design does not match the run')
    if not (folder/'NONLINEAR_RC'/plan['orientation']/'Member_History.f32').is_file():
        raise ValueError('No local member history. Use the published page for offloaded windows.')
    run = result_book.load_run(folder)
    worst = run_page.largest(record_demands.member_rows(run, design))
    vals = run_page._values(run, worst)
    if not math.isclose(float(vals['length_s']), float(plan['duration_s']), abs_tol=1e-6):
        raise ValueError('Incomplete window')
    rows = []
    for row in worst:
        spec = record_demands.CHECKS[row['check']]
        rows.append(dict(row, member_kind=spec.member, title=spec.title, unit=spec.unit,
                         counts='side value' if spec.side else 'decides', basis=spec.basis))
    legs = report_tables.dampers(run)
    return vals, (rows, legs.rows if legs else [], run_health.saved_plate_forces(folder))


def leg_peak(row, legs, times, run, force):
    """The summary groups floors by axis. Recover the correct floor from the controlling leg."""
    col = 'force_kN' if force else 'stroke_mm'
    def adjusted(leg):
        raw = float(leg[col])
        return raw*1.15*1.3**float(leg['alpha']) if force else raw*1.3+10
    if not legs:
        row.update(object=row['object']+' axis', storey='', remark='Assumed rating. Device record missing.')
        return
    peak = max(legs, key=adjusted)
    if peak['axis'] != row['object'] or not math.isclose(adjusted(peak), float(row['demand']), rel_tol=1e-6):
        raise ValueError(f'Unmatched damper margin in {run}')
    raw = float(peak[col])
    row.update(storey=peak['storey'], object=f"{peak['tag']} · {peak['axis']} {peak['bay']}",
               remark=f"Peak {raw:.2f} {row['unit']} at frame {peak['frame']}. Assumed rating.")
    t = times.get((*run, str(peak['tag'])))
    if force and t and math.isclose(raw, float(t['peak_force_kN']), rel_tol=1e-6):
        row.update(time_s=t['time_force_s'], time_source='TAPER17/Loma_devices.csv')


def collect(values, data, source, models, times, plate_times):
    validate(values, models)
    run = identity(values)
    event, direction, part, layout = run
    checks, legs, fields = data
    applicable = {'FVD':int(models[layout]['FVD']), 'Brace':int(models[layout]['CHS'])}
    if legs and len(legs) != applicable['FVD']:
        raise ValueError(f'Unexpected damper count in {run}')
    common = dict(layout=layout, earthquake=event, direction=direction, part=part, source=source,
                  model_sha256=values['model_sha256'])
    seen = set()
    for entry in checks:
        if entry['member_kind']=='Storeys':
            continue
        member = KINDS[entry['member_kind']]
        key = entry['check']
        if key in seen or not applicable.get(member, True):
            raise ValueError(f'Unexpected or duplicate {key} in {run}')
        seen.add(key)
        ratio, demand, capacity = (float(entry[k]) for k in ('use','demand','limit'))
        if (not all(math.isfinite(x) for x in (ratio, demand, capacity)) or demand < 0 or capacity <= 0
                or not math.isclose(demand/capacity, ratio, rel_tol=1e-7)):
            raise ValueError(f'Inconsistent ratio in {run}, {key}')
        active = {'decides':True,'side value':False}[entry['counts']]
        status = ('OVER' if active else 'REVIEW') if ratio>1 else 'WITHIN'
        note = NOTES.get(key,'RC alone, omitting the plate.' if key.endswith('_concrete') else '')
        if member == 'Steel plate' and fields in (1,3):
            note = ('Repeat last, shear only. ' if fields==1 else 'Repeat last, 3 of 6 components. ') + note
        row = dict(common, member=member, key=key, check=TITLES.get(key,entry['title']), status=status,
                   ratio=ratio, demand=demand, capacity=capacity, unit=entry['unit'], storey=entry['storey'],
                   object=entry['member'], role='Screen' if active else 'Comparison', basis=entry['basis'], remark=note)
        if member == 'FVD':
            leg_peak(row, legs, times, run, key=='damper_force')
        if key=='plate_use' and run in plate_times:
            info = plate_times[run]
            pier, cut = info['pier_cut'].split('@')
            if pier == row['object'] and math.isclose(ratio,float(info['U']),rel_tol=1e-6):
                row.update(time_s=info['record_s'], object=info['pier_cut'], time_source='LOMA_YX_REVIEW/Thickness.csv')
        if 'time_s' in row and not (0 <= float(row['time_s'])-float(values['start_s']) <= float(values['length_s'])+1e-6):
            raise ValueError(f'Time falls outside the record window for {run}')
        yield row
    for member, prefix in zip(KINDS.values(), ('plate','wall','coupling','beam','column','brace','damper')):
        if not applicable.get(member, True):
            yield dict(common, member=member, check='Absent from layout', status='N/A', role='Coverage',
                       key=prefix+'_absent', remark=f'No {member} in {layout}.')
        else:
            for key in TITLES:
                if key.startswith(prefix+'_') and key not in seen:
                    note = ('Repeat last. Shear only, no coincident N and M.' if key=='plate_use' and fields==1
                            else 'No value in the completed summary.')
                    yield dict(common, member=member, check=TITLES[key], key=key, status='NO DATA',
                               role='Coverage', remark=note)


def peak_times(folder, values, rows, axial):
    """Read only local files for a completed run. Leave peak-only envelopes undated."""
    import numpy as np
    from components.nonlinear_time_history import record_demands as rd, wall_steel_plates as steel

    run = identity(values)
    data = folder/'NONLINEAR_RC'/values['direction']
    index = json.loads((data/'Member_History_Index.json').read_bytes())
    design = json.loads((folder/'Reinforcement_Design.json').read_bytes())
    if design['model_sha256'] != values['model_sha256']:
        raise ValueError(f'Design mismatch at {run}')
    keyed = {r['key']:r for r in rows if 'ratio' in r}
    start = float(values['start_s'])

    def verify(key, demand, local_s, source, tol=1e-6):
        row = keyed[key]
        if not math.isclose(row['demand'], demand, abs_tol=tol, rel_tol=1e-6):
            return False
        t = float(local_s)
        if not 0 <= t <= float(values['length_s'])+1e-5:
            raise ValueError(f'Time outside {run}: {t}')
        if row.get('time_s') and not math.isclose(float(row['time_s']), start+t, abs_tol=1e-5):
            raise ValueError(f'Conflicting peak times for {key} in {run}')
        row.update(time_s=round(start+t,6 if source=='Member_History.f32' else 7), time_source=source)
        return True

    def columns(file, names):
        with (data/file).open(encoding='utf-8-sig') as f:
            header = next(csv.reader(f))
            cols = [header.index(n) for n in ['time_s',*names]]
            return np.loadtxt(f, delimiter=',', usecols=cols, unpack=True)

    if 'column_axial' in keyed:
        row = keyed['column_axial']
        entry = axial.get((*run,str(row['object'])))
        if entry:
            verify('column_axial', float(entry['peak_compression_kN']), entry['peak_P_local_s'],
                   'SECTION_RECHECK/Column_windows.csv')
        elif (data/'Column_Axial_History.csv').is_file():
            t, force = columns('Column_Axial_History.csv',[f"C{row['object']}_S{row['storey']}_N_kN"])
            i = int(force.argmax())
            verify('column_axial', force[i], t[i], 'Column_Axial_History.csv')

    wallfile = 'Wall_Plane_Checks.csv'
    planes = {r['plane']:r for r in read(data/wallfile)}
    for key in ('wall_shear','wall_shear_strength'):
        if key not in keyed:
            continue
        plane = planes.get(keyed[key]['object'].split(',')[0])
        if plane:
            peak = float(plane['shear_kN'])/float(plane['net_area_m2'])/1000
            verify(key, float(plane['stress_MPa']) if key=='wall_shear' else peak,
                   plane['peak_shear_time_s'], wallfile)

    section_file = 'Wall_Pier_Section_Forces.json'
    if (data/section_file).is_file():
        cuts = json.loads((data/section_file).read_bytes())['cuts']
        piers = {r['pier']:r for r in read(data/'Wall_Pier_Checks.csv')}
        for key in ('wall_shear_pier','wall_shear_pier_concrete','plate_shear'):
            if key not in keyed:
                continue
            row = keyed[key]
            name = row['object'].split(',')[0]
            field = 'plate_shear_kN' if key=='plate_shear' else 'shear_kN'
            matches = [r for r in cuts if r['pier']==name and field in r]
            if not matches:
                continue
            cut = max(matches, key=lambda r:max(map(abs,r[field])))
            peak = max(map(abs,cut[field]))
            if key=='plate_shear':
                # The recorded time is for the combined wall, not plate shear.
                if math.isclose(peak,row['demand'],rel_tol=1e-6):
                    row['object'] = f"{name}@{cut['z_m']:g}"
            else:
                area = float(piers[name]['length_mm'])*float(piers[name]['thickness_mm'])
                if verify(key, 1e3*peak/area, cut['peak_shear_time_s'], section_file):
                    row['remark'] += f" Peak section at z = {cut['z_m']:g} m."
                    row['remark'] = row['remark'].strip()

    if (data/'Brace_Envelopes.csv').is_file():
        limits = rd.brace_limits({'data':data}, design)
        braces = {r['member']:r for r in read(data/'Brace_Envelopes.csv')}
        for key, field, scale, offset in (
                ('brace_tension','N_max',1,None),('brace_compression','N_min',-1,None),
                ('brace_extension','extension_max',1000,'yield_mm'),
                ('brace_shortening','extension_min',-1000,'buckling_mm')):
            if key not in keyed or not keyed[key]['demand']:
                continue
            member = str(keyed[key]['object'])
            b = braces[member]
            demand = scale*float(b[field+('_m' if offset else '_kN')]) - (limits[member][offset] if offset else 0.)
            verify(key, demand, b[field+'_time_s'], 'Brace_Envelopes.csv', 2e-5)

    if 'coupling_shear' in keyed and 'coupling_turn' in keyed and (data/'Coupling_Beam_History.csv').is_file():
        shear = keyed['coupling_shear']['object']
        turn = keyed['coupling_turn']['object']
        lintels = next(g for g in index['groups'] if g['category']=='COUPLING BEAM')
        length = lintels['length_m'][lintels['members'].index(str(turn))]
        t, v, slip = columns('Coupling_Beam_History.csv',[f'L{shear}_V_kN', f'L{turn}_slip_m'])
        for key, series in [('coupling_shear',abs(v)),('coupling_turn',abs(slip)*1000/length)]:
            i = int(series.argmax())
            verify(key, series[i], t[i], 'Coupling_Beam_History.csv')

    fvd_file = 'Device_Accepted_Step_History.csv'
    if 'damper_force' in keyed and 'damper_stroke' in keyed and (data/fvd_file).is_file():
        ft, st = (str(keyed[key]['object']).split()[0] for key in ('damper_force','damper_stroke'))
        with (data/fvd_file).open(encoding='utf-8-sig',newline='') as f:
            it = csv.reader(f)
            header = next(it)
            tm, tag, force, move = [header.index(h) for h in ('time_s','element_tag','signed_force_kN','relative_displacement_m')]
            fmax = smax = -1.
            for r in it:
                if r[tag]==ft and abs(float(r[force]))>fmax:
                    fmax, tf = abs(float(r[force])), r[tm]
                if r[tag]==st and abs(float(r[move]))>smax:
                    smax, ts = abs(float(r[move])), r[tm]
        if fmax>=0 and smax>=0:
            alpha = next(float(d['parameters']['alpha']) for d in json.loads((folder/'Inputs.json').read_bytes())['devices']
                         if str(d['tag'])==ft)
            verify('damper_force', fmax*1.15*1.3**alpha, tf, fvd_file)
            verify('damper_stroke', smax*1300+10, ts, fvd_file)

    strengths = rd.shear_strengths(design)
    frames = {k:r for k,r in keyed.items() if k in ('column_core','column_shear','beam_core','beam_shear')}
    if (data/'Member_States.csv').is_file():
        with (data/'Member_States.csv').open(encoding='utf-8-sig', newline='') as stream:
            for state in csv.DictReader(stream):
                category = state['category'].lower()
                if category not in ('column','beam'):
                    continue
                for measure in ('core','shear'):
                    row = frames.get(category+'_'+measure)
                    if not row or str(row['object'])!=state['member'] or int(row['storey'])!=int(state['storey']):
                        continue
                    is_core = measure=='core'
                    field = 'core_ratio' if is_core else 'shear_kN'
                    capacity = 1. if is_core else strengths.get(int(state['element']))
                    if (state[field] and capacity and math.isclose(float(state[field]),row['demand'])
                            and math.isclose(capacity,row['capacity'])):
                        row['remark'] = f"Element {state['element']}. Peak envelope only."

    # Sparse read of the controlling beam and pier cuts. Never restore offloaded histories.
    file = data/'Member_History.f32'
    if not file.is_file():
        return
    hist = np.memmap(file, dtype='<f4', mode='r').reshape(-1,index['columns'])
    def subset(group, i, names):
        size = len(group['channels'])
        return [np.asarray(hist[:,1+group['first']+i*size+group['channels'].index(n)],float) for n in names]
    if 'beam_shear_torsion' in keyed:
        row = keyed['beam_shear_torsion']
        sizes = {rd.FRAME_TAG+s:b for b in design['beams'] for s in b['segments']}
        beam = next(g for g in index['groups'] if g['category']=='BEAM')
        peaks = []
        for i, member in enumerate(beam['members']):
            if (str(member) != str(row['object']) or beam['tags'][i] not in sizes
                    or not math.isclose(strengths.get(beam['tags'][i],0),row['capacity'])):
                continue
            b = sizes[beam['tags'][i]]
            cracks = rd.cracking_torque(b['width_mm'], b['depth_mm'], b['fck_MPa'])
            vy, vz, torque = subset(beam, i, ('VY','VZ','T'))
            demand = np.hypot(vy,vz) + 1600*np.minimum(abs(torque), cracks)/b['width_mm']
            k = int(demand.argmax())
            peaks.append((demand[k], hist[k,0], beam['tags'][i]))
        if peaks:
            d, t, tag = max(peaks)
            if verify('beam_shear_torsion', d, t, file.name):
                row['remark'] = f'Sampled shear and capped torque, element {tag}.'
    if 'plate_use' in keyed:
        row = keyed['plate_use']
        pier = row['object'].split('@')[0]
        wall = next(w for w in design['walls'] if w['pier']==pier)
        group = next(g for g in index['groups'] if g['category']=='PIER')
        peaks = []
        for i, cut in enumerate(group['members']):
            if cut.partition('@')[0] != pier:
                continue
            n, m, v = subset(group, i, ('N_PLATE_kN','M_PLATE_kNm','V_PLATE_kN'))
            ratio = steel.elastic_use(wall, n, m, abs(v))[1]
            k = int(ratio.argmax())
            peaks.append((ratio[k],hist[k,0],cut))
        if peaks:
            d, t, cut = max(peaks)
            if verify('plate_use', d, t, file.name):
                row['object'] = cut


def finished_candidates(cases, models):
    for end in sorted(cases.glob('M?/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/Completed.json')):
        card = json.loads((end.parent/'Inputs.json').read_bytes())
        plan = card['plan']
        if (card['model_sha256'] != models.get(card['layout'],{}).get('parent') or not plan.get('peak_window')
                or plan.get('limit_state')!='ULS' or plan.get('beam_axial')!=1e-5):
            continue
        yield end.parent


def gather(repo, completed=(), cases=None):
    reports = repo/REPORTS
    models = {r['layout']:r for r in read(reports/'TAPER17/Taper17_inputs.csv')}
    times = {(r['earthquake'],r['direction'],1,r['layout'],r['tag']):r
             for r in read(reports/'TAPER17/Loma_devices.csv')}
    plate_times = {(r['event'],r['axis'],1,r['layout']):r
                   for r in read(reports/'LOMA_YX_REVIEW/Thickness.csv') if float(r['thickness_mm'])==36}
    found, plans, local = {}, {}, {}
    axial = {(r['event'],r['axis'],1,r['layout'],r['ID']):r
             for r in read(reports/'SECTION_RECHECK/Column_windows.csv')}
    for path in sorted((repo/RUNS).glob('*/Values.json')):
        values = json.loads(path.read_bytes())
        if values['full_record']:
            continue
        run = identity(values)
        if run in found:
            raise ValueError(f'Duplicate window {run}. Resolve first and repeat records explicitly.')
        source = (path.parent/'Checks.csv').relative_to(repo).as_posix()
        found[run] = list(collect(values, published(path.parent), source, models, times, plate_times))
        plans[run] = values
    if cases:
        completed = list(completed)+list(finished_candidates(cases, models))
    for folder in completed:
        end = json.loads((folder/'Completed.json').read_bytes())
        card = json.loads((folder/'Inputs.json').read_bytes())
        plan = card['plan']
        run = (plan['event'],plan['orientation'],int(plan['peak_part']),card['layout'])
        if (end['status']!='NONLINEAR_RC_PROCESS_FINISHED' or end['model_sha256']!=card['model_sha256']
                or card['model_sha256']!=models[run[-1]]['parent'] or plan['beam_axial']!=1e-5
                or plan['limit_state']!='ULS' or not plan['peak_window']):
            raise ValueError(f'Unexpected result in {folder}')
        if run in local and folder.resolve()!=local[run].resolve():
            raise ValueError(f'Duplicate local window {run}')
        local[run] = folder
        if run not in found:
            values, data = finished(repo, folder, models)
            found[run] = list(collect(values, data, folder.name, models, times, plate_times))
            plans[run] = values
        if not all(math.isclose(float(plans[run][k]),float(plan[j]),abs_tol=1e-6)
                   for k,j in [('start_s','start_s'),('length_s','duration_s'),('damping_percent','damping_percent')]):
            raise ValueError(f'Window mismatch {run}')
    if local:
        sys.path.insert(0, str(repo))
        for run, folder in local.items():
            peak_times(folder, plans[run], found[run], axial)
    if not found:
        raise ValueError('No finished quick checks found')
    return [row for run in sorted(found) for row in found[run]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path.cwd())
    parser.add_argument('--output',type=Path,default=Path('MemberChecks.csv'))
    parser.add_argument('--completed',type=Path,action='append',default=[])
    parser.add_argument('--cases',type=Path,help='Read optional local Completed.json windows for peak times')
    args = parser.parse_args()
    rows = gather(args.repo.resolve(), args.completed, args.cases)
    target = args.output
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(f'.{os.getpid()}.tmp')
    with temp.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(target)
    print(f"{len({r['source'] for r in rows})} quick checks, {len(rows)} member rows in {target}")


if __name__=='__main__':
    main()
