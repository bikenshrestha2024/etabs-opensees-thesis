"""Read a running Depth650 study. Export only to a new review directory, never to a job.

Run from the project root with --study ../outputs/Depth650_4000 --review NEW_FOLDER.
No queue controls, solver calls, uploads or deletion.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
from components.nonlinear_time_history import run_health


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def write(path, records):
    with path.open('x', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def sizes(file, design, layout, expected):
    check(digest(file) == expected, layout + ' model fingerprint mismatch')
    model = load(file)
    beams = {}
    for frame in model['frames']:
        width, depth = [round(frame['physical_' + key + '_m'] * 1000, 6) for key in ('width', 'depth')]
        if frame['category'] == 'COLUMN':
            check(width == depth == 1300, 'column section')
        if frame['category'] != 'BEAM':
            continue
        key = frame['object']
        check(0 < width <= depth and beams.setdefault(key, (width,depth)) == (width,depth), 'beam geometry ' + key)
    check(len(beams) == 750 and set(beams) == {r['beam'] for r in design['beams']}, 'span coverage')
    for r in design['beams']:
        check((r['width_mm'],r['depth_mm']) == beams[r['beam']], 'design and model differ')
    check(len(design['coupling_beams']) == 100 and
          all((t['thickness_m'],t['depth_m']) == (.6,1.5) for t in design['coupling_beams']), 'coupling geometry')
    check(len(design['walls']) == 225 and all((t['thickness_mm'], t['plate_mm']) == (600,36)
          for t in design['walls']), 'wall geometry')
    return [dict(layout=layout, width_mm=int(w), depth_mm=int(h), spans=n, width_minus_depth_mm=int(w-h))
            for (w,h),n in sorted(Counter(beams.values()).items())]


def review(study, target):
    base, cases = study/'Build', study/'Cases'
    sys.path.insert(0,str(base))
    import queue_pace
    plans = {queue_pace.key(r):r for r in rows(base/'QuickChecks.csv')}
    folder, state, jobs = queue_pace.merged(cases/'Nonlinear_Queue',plans)
    check(len(plans) == len(jobs) == 133 and len({queue_pace.key(r) for r in jobs}) == 133,'incomplete queue')
    installed = {row['layout']:row for row in rows(base/'InstalledDesigns.csv')}
    reviewed, sections, needs_repeat, completed, seen = [], [], [], [], set()
    for j in jobs:
        if j['status'] not in ('DONE','RUNNING'):
            continue
        layout, axis = j['layout'], j['direction']
        log = Path(j['log'])
        with log.open('rb') as stream:
            root, = [Path(s[9:].strip()) for s in stream.read(50000).decode('utf8','replace').splitlines()
                     if s.startswith('[OUTPUT] ')]
        check(root.resolve().is_relative_to((cases/layout).resolve()), 'wrong run directory')
        case = root/'NONLINEAR_RC'/axis
        data, config = load(root/'Inputs.json'), load(root/'Nonlinear_RC_Config.json')
        plan = data['plan']
        binding = load(case/'Material_Model_Binding.json')
        applied = load(case/'Designed_Reinforcement_In_Model.json')
        inventory = load(case/'Nonlinear_Member_Inventory.json')
        boundary = load(root/'Wall_Boundary_Zones.json')
        reference = installed[layout]
        sha = reference['model_sha256']
        check(sha == config['expected_model_sha256'] == j['model_sha256'] == data['model_sha256'] ==
              binding['source_model_sha256'] == boundary['model_sha256'], 'wrong model')
        check(data['config_sha256'] == binding['model_config_sha256'] == reference['config_sha256'], 'wrong config')
        check(reference['design_sha256'] == applied['design_sha256'] == config['expected_reinforcement_sha256']
              == digest(root/'Reinforcement_Design.json'), 'bar schedule mismatch')
        check(digest(root/'Wall_Boundary_Zones.json') == config['expected_boundary_sha256'], 'boundary mismatch')
        check(plan['column_core'] == plan['beam_core'] == 'CONFINED' and plan['wall_boundaries']=='ALL_ENDS'
              and plan['coupling_beams']=='HINGE' and config['nonlinear_walls'] and config['full_recorders']
              and config['dt_s']==.0025 and config['convergence_tolerance']==1e-7, 'unexpected settings')
        check(applied['frame_cores_confined']=={'BEAM':True,'COLUMN':True} and applied['steel_fy_MPa']==550
              and applied['wall_shells']==applied['wall_shells_with_steel_plate']==3200
              and set(applied['wall_plate_m_by_shell'].values())=={.036}
              and len(applied['wall_edge_panels_by_shell'])==3200, 'applied sections')
        check(len(boundary['pier_coverage'])==boundary['pier_count']==225 and
              all(row['boundary_panel_count'] > 0 for row in boundary['pier_coverage']), 'pier coverage')
        elements = {v['category']:v for v in inventory['members']}
        check(not inventory['problems'] and all(elements[k]['nonlinear']==elements[k]['elements']==n
              for k,n in [('BEAM',3300),('COLUMN',450),('WALL',3200),('COUPLING BEAM',100)])
              and all(elements[k]['elements']==elements[k]['confined'] for k in ('BEAM','COLUMN')), 'inventory')
        if layout not in seen:
            sections.extend(sizes(cases/layout/'OpenSees_Complete_Model_Data_V118.json',
                                  load(root/'Reinforcement_Design.json'),layout,sha))
            seen.add(layout)
        count = run_health.saved_plate_forces(root)
        info = dict(layout=layout,event=j['pair'],axis=axis,part=j['part'],status=j['status'],plate_channels=count)
        if count != 6:
            needs_repeat.append(dict(**info,remark='Repeat last, shear only' if count == 1 else 'Repeat last, incomplete plate history'))
        reviewed.append(dict(**info,steel_MPa=applied['steel_fy_MPa'],confined_beam_elements=elements['BEAM']['confined'],
            confined_columns=elements['COLUMN']['confined'],wall_elements=applied['wall_shells'],wall_plate_mm=36,
            mapped_piers=boundary['pier_count'],boundary_verified_by_project=boundary['project_verified'],
            coupling_hinges=elements['COUPLING BEAM']['elements'],model_sha256=sha,bars_sha256=applied['design_sha256']))
        if j['status']=='DONE':
            rank=int(plans[queue_pace.key(j)]['rank'])
            label=f'window_{rank:02}_{layout}.json'
            publication=load(base/'Published'/label)
            check(publication['archive']==load(base/'Verified'/label) and publication['plan']==plan and
                  publication['archive']['model']==sha, 'archive receipt')
            energy=load(case/'Energy_Balance.json')
            checks=rows(case/'Coupling_Beam_Checks.csv')
            peak=max(float(x['shear_ratio']) for x in checks)
            check(len(checks)==100 and math.isfinite(peak),'coupling checks')
            screen=publication['screen']
            completed.append(dict(**info,deciding_flags=screen['flags'],other_flags=screen['other_flags'],
                coupling_shear_raw=peak,governing_screen=screen['governing'],screen_ratio=screen['peak_use'],
                energy=energy['status'],energy_error=energy['max_relative_error'],archive_sha256=publication['archive']['sha256']))
    check(seen=={f'M{i}' for i in range(7)}, 'layouts')
    target.mkdir(parents=True,exist_ok=False)
    for filename, items in [('Sections',sections),('RecorderAudit',reviewed),('Completed',completed),('RepeatLast',needs_repeat)]:
        if items:
            write(target/(filename+'.csv'),items)
    summary = dict(observed_utc=datetime.fromtimestamp(state['updated'],timezone.utc).isoformat(),queue=folder.name,
        jobs=Counter(j['status'] for j in jobs),layouts=len(seen),spans=sum(t['spans'] for t in sections),
        width_over_depth=sum(t['spans'] for t in sections if t['width_minus_depth_mm']>0),
        incomplete_plate_histories=len(needs_repeat),scope='Snapshot only. No release decision or approval.')
    (target/'Session.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(summary)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--study',required=True,type=Path)
    parser.add_argument('--review',required=True,type=Path)
    args=parser.parse_args()
    review(args.study.resolve(), args.review.resolve())
