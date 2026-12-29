"""Run from the repository root against the sibling Study39 working data."""
from review39_common import *

from types import SimpleNamespace
sys.path.insert(0,str(repo))
from components.ui import opensees_studio_inputs as ui
from tools.preview50_queue.bind_trial import _motions
counts=[];dv=[];test=[];motions=[]
for name in names:
    cfg,rc=config(name)
    dest=root/'Inputs'/name
    base=src/'Cases'/name
    emit(dest/cfgfile,cfg)
    ownersha=sha(dest/cfgfile)
    inp=base/'09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio'/rc['model_sha256']/'Inverted_V_Review.json'
    if rc['FVD']:
        assert sha(inp)==next(j['fvd_nomination_sha256'] for j in jobs if j['layout']==name)
        nom=read(inp)
        assert nom['selected']==design and len(nom['proposed'])==len(set(a['source_frame'] for a in nom['proposed']))==rc['FVD']
        for a in nom['proposed']:
            assert a['parameters']==design
            dv.append(dict(layout=name,storey=a['storey'],bay=a['bay'],axis=a['axis'],frame=a['source_frame'],lower=a['node_i'],upper=a['node_j'],Cd=5200,alpha=0.4,K_kN_m=design['K'],policy='REPLACE',basis='Uniform trial only'))
        emit(dest/'Nominations.json',dict(case=name,config_sha256=ownersha,active=False,proposed=nom['proposed'],selected=design))
    source=next(j for j in jobs if j['layout']==name)
    def rcfile(j):return p/'Cases'/name/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/j['baseline_run']/'Nonlinear_RC_Config.json'
    source_folder=Path(read(rcfile(source))['x_path']).parent
    # Mirror link metadata in an isolated location with the original Trial F identity only.
    mirror=root/'BaselineMotionChecks'/name
    owner=SimpleNamespace(root=mirror,model_sha256=rc['model_sha256'],config_sha256=rc['config'],source_edb_sha256=None)
    if not ui._linked_motions(owner):ui.link_registered_motions(owner,source_folder)
    links=ui._linked_motions(owner)
    assert len(links)==16
    for rec in links:
        motions.append(dict(layout=name,**{k:v for k,v in rec.items()if k!='source'}))
    counts.append(dict(layout=name,beams=750,square1168=4,square1175=36,square1250=16,columns=450,panels=len(cfg['core_trial']['plate_by_object_mm']),headers=100,CHS=rc['CHS'],FVD=rc['FVD'],Cd=5200 if rc['FVD'] else '',alpha=.4 if rc['FVD'] else '',linked_baseline=len(links),config_sha256=ownersha,parent_sha256=rc['model_sha256'],state='INPUT ONLY'))
    for j in jobs:
        if j['layout']!=name:continue
        _motions(mirror,j)
        old=read(rcfile(j));plan=j['plan'].copy()
        assert old['pair_id']==plan['event'] and old['orientations']==['XY'] and old['scale']==1
        assert old['dt_s']==plan['dt_s']==.0025 and old['convergence_tolerance']==plan['tolerance']==1e-7
        assert math.isclose(old['record_start_s'],plan['start_s']) and math.isclose(old['duration_s'],plan['duration_s'])
        assert old['expected_model_sha256']==j['p36_sha256']
        plan.update(cd=5200 if rc['FVD'] else None,alpha=.4 if rc['FVD'] else None,scale=1)
        seq=[r for r in links if r['event']==plan['event']]
        assert [r['component'] for r in seq]==['A','B'] and all(plan['start_s']+plan['duration_s']<r['duration'] for r in seq)
        item=dict(layout=name,event=plan['event'],order='XY',start_s=plan['start_s'],duration_s=plan['duration_s'],dt_s=.0025,scale=1,tol=1e-7,cd=plan['cd'],alpha=plan['alpha'],FVD=rc['FVD'],baseline=j['baseline_run'],channels=j['baseline_plate_channels'],A=seq[0]['content_hash'],B=seq[1]['content_hash'],config_sha256=ownersha,eligible=False)
        test.append(item)
        emit(dest/(plan['event'].replace(' ','')+'.json'),dict(plan=plan,match=item,enable=False))
assert len(test)==14 and len(dv)==80 and collections.Counter(a['storey']for a in dv if a['layout']=='M6')=={13:20,25:20}
assert len({r['content_hash']for r in motions})==16
save(rel/'Inputs.csv',counts);save(rel/'Devices.csv',dv);save(rel/'Pairs.csv',test);save(rel/'Motions.csv',motions)
print(len(counts),len(test),len(motions),len(dv))
