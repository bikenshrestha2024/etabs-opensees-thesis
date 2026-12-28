"""Build fresh user-requested P36 trial exports from the pinned M0-M6 input audits."""
import json
import sys
import csv
import math
import shutil
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path.cwd()))
from components.model import outrigger_layout as layout, damper_hosts
from components.model.assembly import prepare_complete_export
from components.model.run_all_checks import study_site_values, FOLDER, SITE
from components.inputs.output_contract import atomic_json
from components.shared.file_hashing import sha256_file


def read(p):
    return json.loads(p.read_bytes())


def build(study, target, name, draft=None):
    src, dest = study/name, target/name
    reg = read(Path('docs/validation/20261227_JOINTS_AND_PILOT/source.json'))
    assert reg['schedule'] == '20261226_235303'
    parent, parent_cfg = reg['models'][name][:2]
    assert parent == sha256_file(src/layout.MODEL) and parent_cfg == sha256_file(src/layout.CONFIG)
    cfg = read(src/layout.CONFIG)
    assert cfg['outrigger_layout']['variant'] == name
    assert cfg['core_trial']['resize']['beam_m'] == [.55,1.]
    cfg['core_trial']['resize']['beam_m'] = [.8,1.]
    cfg['core_trial']['columns_mm'] = [1300,1300]
    cfg['section_overrides']['Beam 600*800'] = dict(assigned_section='Beam 800*1000',width_m=.8,depth_m=1.)
    for old in ['Col 1100*1100','Col 1250*1250']:
        cfg['section_overrides'][old] = dict(assigned_section='Col 1300*1300',width_m=1.3,depth_m=1.3)
    cfg['nonlinear_parameters_reviewed'] = False
    cfg['nonlinear_materials_file'] = ''
    cfg['uniform_frame_trial'] = dict(parent=parent,scope='Linear trial only. All bars, devices and interfaces require recheck.')
    if draft:
        # Re-index the ORIGINAL verified plan for this layout before checking the
        # resized frames. No structural or connectivity changes to wall edges.
        from components.model.elastic_wall_edges import plan_for_model
        from components.model.input_identity import geometry_sha256
        previous = read(src/layout.MODEL)
        first = read(draft/name/layout.MODEL)
        assert all(previous[k]==first[k] for k in ('nodes','supports','shells','diaphragms'))
        for u,v in zip(previous['frames'],first['frames'],strict=True):
            assert all(u[k]==v[k] for k in ('object','nodes','category','basis','length','release_i','release_j'))
            if u['category'] not in ('COLUMN','BEAM'):
                assert u==v
        edges=plan_for_model(cfg['elastic_wall_edge_plan'],previous,cfg['outrigger_layout'])
        assert edges['geometry_sha256']==geometry_sha256(previous)
        cfg['elastic_wall_edge_plan']=dict(edges,geometry_sha256=geometry_sha256(first))
        del previous,first
    dest.mkdir(exist_ok=False,parents=True)
    for fn in (layout.TOPOLOGY,layout.METADATA,layout.ASSIGNMENTS,layout.LOADS,layout.MATERIALS):
        if (src/fn).is_file():
            shutil.copyfile(src/fn,dest/fn)
    # The archived ETABS Auto values describe 1100/1250 columns. Only in the
    # trial, replace each end that meets a column by the new physical half-width.
    # End releases, axes and the wall-face convention are preserved.
    data = read(src/layout.MODEL)
    meta = read(src/layout.METADATA)
    nodes = {n for f in data['frames'] if f['category']=='COLUMN' for n in f['nodes']}
    walls = {n for f in data['shells'] if f['category']=='SHEAR WALL' for n in f['nodes']}
    spans = {}
    for f in data['frames']:
        if f['category']=='BEAM':
            spans.setdefault(f['object'],[]).append(f)
    ends = Counter()
    clear = 0.
    for key, parts in spans.items():
        parts.sort(key=lambda f:f['start'])
        offsets = meta['frames'][key]['GetEndLengthOffset']
        assert offsets[0] and offsets[-1]==0
        for j,n in enumerate([parts[0]['nodes'][0],parts[-1]['nodes'][1]],1):
            ends[offsets[j]]+=1
            if n in nodes:
                assert n not in walls and offsets[j] in (.55,.625)
                offsets[j]=.65
            else:
                assert n in walls and offsets[j]==0.
        clear+=sum(f['length'] for f in parts)-sum(offsets[1:3])
    assert ends==Counter({.55:800,.625:450,0.:250})
    cfg['uniform_frame_trial'].update(beam_end_derivation='Half 1300 mm at actual column nodes. Keep parent wall offsets. No ETABS equivalence claim.',
                                     source_metadata_sha256=sha256_file(src/layout.METADATA))
    cfg['uniform_frame_trial']['use_column_faces']=True
    atomic_json(dest/layout.CONFIG,cfg)
    del data,meta
    _, report = prepare_complete_export(dest)
    if not report.get('elastic_assembled'):
        raise ValueError(str(report.get('assembly_errors'))[:1300])
    old, new = (read(p/layout.MODEL) for p in (src,dest))
    for key in ('nodes','supports','shells','diaphragms'):
        assert old[key] == new[key],key
    if draft:
        assert geometry_sha256(new)==cfg['elastic_wall_edge_plan']['geometry_sha256']
        with (dest/'ETABS_OpenSees_Beam_Weight_Reconciliation.csv').open(encoding='utf-8-sig') as fh:
            rows=list(csv.DictReader(fh))
        assert len(rows)==750 and all(float(r['end_i_m']) in (0.,.65) and float(r['end_j_m']) in (0.,.65) for r in rows)
        assert math.isclose(sum(float(r['clear_length_m']) for r in rows), clear)
        assert math.isclose(clear,3687.5)
        check = read(draft/name/layout.MODEL)
        assert check['gravity']==new['gravity']
        expected=(.8*3687.5-.55*3778.75+3.8*(450*1.69-300*1.21-150*1.5625))*24.992618
        assert math.isclose(new['total_downward_load_kN']-old['total_downward_load_kN'],expected,abs_tol=1.e-5)
        del check
    counts = Counter()
    for before, f in zip(old['frames'],new['frames'],strict=True):
        assert all(before[k] == f[k] for k in ('object','nodes','category','length'))
        k = f['category']
        counts[k] += 1
        if k not in ('BEAM','COLUMN'):
            assert before == f
            continue
        w,d = (.8,1.) if k=='BEAM' else (1.3,1.3)
        assert f['physical_width_m']==w and f['physical_depth_m']==d
        p = f['properties']
        assert math.isclose(p['A'],w*d) and math.isclose(p['E'],before['properties']['E'])
        assert math.isclose(p['Iy'],w*d**3/12) and math.isclose(p['Iz'],d*w**3/12)
    assert (counts['BEAM'],counts['COLUMN']) == (3300,450)
    model, config = sha256_file(dest/layout.MODEL), sha256_file(dest/layout.CONFIG)
    receipt = read(src/layout.RECEIPT)
    receipt.update(model_sha256=model,uniform_frame_parent=parent)
    atomic_json(dest/layout.RECEIPT,receipt)
    if cfg['outrigger_layout']['damped']:
        review = read(damper_hosts.review_path(src,parent))
        assert review['identity']['model_sha256']==parent and review['identity']['config_sha256']==parent_cfg and not review['active']
        review['identity'].update(model_sha256=model,config_sha256=config)
        review['scope']='Unchanged host coordinates. Linear omission only. Recheck device forces.'
        path = damper_hosts.review_path(dest,model)
        path.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(path,review)
    damper_hosts.trial_hosts(dest,model,config,cfg)
    site=study_site_values(src)
    (dest/FOLDER).mkdir(exist_ok=True,parents=True)
    atomic_json(dest/FOLDER/SITE,site)
    assert study_site_values(dest)==site
    print('VERIFIED',name,model,counts,new['total_downward_load_kN']-old['total_downward_load_kN'],flush=True)


if __name__ == '__main__':
    assert __debug__, 'Run with assertions enabled'
    for name in sys.argv[4:]:
        study, draft, target = [Path(v).resolve() for v in sys.argv[1:4]]
        build(study,draft,name)
        build(study,target,name,draft)
