"""Bind both truncated Northridge diagnostics to this study without sharing motion histories."""
import csv, json, hashlib, math
from pathlib import Path

here = Path(__file__).resolve().parent
def read(p):
    return json.loads(p.read_bytes())
def check(ok, label):
    if not ok:
        raise ValueError(label)

def summarize(layout, d, policy):
    info = read(d/'Evidence.json')
    result = read(d/'Signed.json')
    zones = read(d/'Wall_Boundary_Zones.json')
    bar_file = d/'Reinforcement_Design.json'
    check(hashlib.sha256(bar_file.read_bytes()).hexdigest() == result['bar_sha256'] == info['bar_sha256'], 'Bars')
    check(info['stage'] == policy['selection'] == 'Nominal/DirectPull', 'Design basis')
    check(zones['model_sha256'] == info['model_sha256'] == result['model_sha256'] == policy['model_hashes'][layout], 'Wrong model')
    check(result['layout']==layout and result['event']=='Northridge' and result['orientation']=='XY', 'Event')
    check(result['increments']==48 and math.isclose(result['accepted_s'],.12) and result['full_s']==39.96, 'Partial clock')
    check(result['tolerance']==1.e-7 and not result['convergence']['relaxed_tolerance_steps'], 'Tolerance')
    check(result['unsupported_count']==0 and result['recorders']['states']==49, 'Recorders')
    check(zones['boundary_length_rule']=='DESIGNED_END_ZONE_MM_EACH_SOLID_PIER_END', 'Boundary rule')
    ends={r['pier']:r['end_zone_mm'] for r in read(bar_file)['walls']}
    check(len(ends)==225 and len(zones['panels'])==1150, 'Wall inventory')
    check(ends=={r['id']:r['each_end_mm'] for r in zones['pier_coverage']}, 'Wall ends')
    check(all(math.isclose(r['declared_boundary_area_m2'],r['mapped_boundary_area_m2']) for r in zones['pier_coverage']), 'End areas')
    check(result['devices'].get('count',0) == (20 if layout=='M2' else 0), 'Device inventory')
    return dict(layout=layout, event=result['event'], orientation='XY', increments=result['increments'],
                accepted_s=round(result['accepted_s'],5), record_s=result['full_s'], tolerance=result['tolerance'],
                relaxed_steps=result['convergence']['relaxed_tolerance_steps'], states=result['recorders']['states'],
                wall_piers=len(ends), mapped_panels=len(zones['panels']), devices=result['devices'].get('count',0),
                max_support_readback_error_kN=max(x['readback_error_kN'] for x in result['directions'].values()),
                energy_status=result['energy']['status'],scope='Startup only', approval=False,
                model_sha256=result['model_sha256'],signed_file=d.name+'/Signed.json')

if __name__=='__main__':
    basis=read(here.parent/'ResearchBasis.json')
    results=[]
    for layout in ('M0','M2'):
        folder=max(here.glob('RC'+layout+'_*'), key=lambda p:int(p.name.split('_')[-1]))
        results.append(summarize(layout,folder,basis))
    with (here/'Startup.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
