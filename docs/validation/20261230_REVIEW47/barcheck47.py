"""Recheck exact wall reinforcement, then screen a common schedule offline with fixed elastic actions.
The bar comparison follows the independent outrigger study. No active input is updated.
"""
from pathlib import Path
import copy,sys,math,json,collections
from unittest.mock import patch
base=Path.cwd().parent/'outputs'
sys.path.insert(0,str(base/'Study46'))
import matched46 as z
from trials46 import guard,rc

def held(a,bars,**kwargs):
    stacks={}
    for act in a.walls:
        if act['kind']=='PIER':
            name=act['member']
            stack=bars[name]['stack']
            stacks.setdefault(stack,{})[name]=float(act['z_low_m'])
    names=[n for group in stacks.values() for n in sorted(group,key=group.get)]
    assert len(names)==225 and set(names)==bars.keys() and len(stacks)==9
    todo=iter(names)
    def menu(length,t,zone,**options):
        w=bars[next(todo)]
        assert math.isclose(length,w['length_mm']) and math.isclose(t,w['thickness_mm']) and math.isclose(zone,w['end_zone_mm'])
        web=w['web_ratio']
        edge=w['end_ratio']if w['end_bars']else web
        ends=(*w['end_bars'],edge)if w['end_bars']else None
        steel=t*(web*(length-2*zone)+2*edge*zone)
        return [(steel,tuple(w['web_bars']),web,ends,edge)]
    with patch.object(z.rd.rc,'wall_choices',menu):
        check=z.rd.design_walls(a,**kwargs)
    assert [r['pier']for r in check]==names
    for r in check:
        w=bars[r['pier']]
        assert w['web_bars']==r['web_bars'] and w['end_bars']==r['end_bars']
        r['horizontal_use']=r['horizontal_needed_mm2_per_m']/(w['horizontal_ratio']*w['thickness_mm']*1000)
        r['joint_use']=r['joint_steel_needed_mm2']/r['vertical_steel_mm2']
        r['governing']=max(r['use'],r['horizontal_use'],r['joint_use'])
        if r['horizontal_use']>1:
            r['reason']=';'.join(filter(None,[r['reason'],'HORIZONTAL_CAPACITY']))
        assert (r['governing']>1)==bool(r['reason'])
        assert math.isfinite(r['governing'])
    return {v['pier']:v for v in check}

def improve(schedule,results):
    change=copy.deepcopy(schedule)
    for name,w in change.items():
        options=[r[name]for r in results.values()]
        h=max(options,key=lambda r:r['horizontal_use'])
        if h['horizontal_use']>1:
            assert h['horizontal_ratio']>w['horizontal_ratio']
            w.update(horizontal_bars=h['horizontal_bars'],horizontal_ratio=h['horizontal_ratio'])
        if any((v['reason'] and v['reason']!='HORIZONTAL_CAPACITY')or v['use']>1 for v in options):
            choices=[(rc.web_ratio(b,w['thickness_mm']),list(b))for b in rc.WEB_BARS]
            w['web_ratio'],w['web_bars']=min(v for v in choices if v[0]>w['web_ratio']+1e-9)
    above={}
    for w in sorted(change.values(),key=lambda v:-v['z_m']):
        prev=above.get(w['stack'])
        if prev and prev['web_ratio']>w['web_ratio']+1e-9:
            w.update(web_ratio=prev['web_ratio'],web_bars=prev['web_bars'])
        above[w['stack']]=w
    return change

def main(dest):
    guard()
    f=base/'Study46/Bindings/Tables/WallAndHeader.json'
    assert z.sha(f)==z.sha(base/'Study40/Frames/Tables/WallAndHeader.json')
    bars={w['pier']:w for w in json.loads(f.read_bytes())['walls']}
    states,_=z.rsp.collect()
    actions={}
    for m in 'AB':
        pin,=[r for r in states if r['variant']==m]
        assert pin['spectrum']=='VERIFIED'
        _,a,_,sources=z.load_actions(base/'Study46/BuildPair/EA'/m/'Cases/M5',pin)
        assert [v['sha256']for v in z.rows(base/'Study46/Response'/('Frame_'+m)/'Sources.csv')]==[v['sha256']for v in sources]
        from components.nonlinear_time_history.wall_steel_plates import of_piers
        model=z.ck.data(base/'Study46/BuildPair/EA'/m/'Cases/M5')
        assert z.sha(model)==pin['model_sha256']
        a.plates=of_piers(json.loads(model.read_bytes()),pin['model_sha256'])
        assert len(a.plates)==225
        for name,w in bars.items():
            assert math.isclose(a.plates[name][0],55 if w['z_m']<19 else 36)
        actions[m]=a
    schedule=bars
    ordinary={m:held(a,bars,shear_factor=1.)for m,a in actions.items()}
    for i in range(9):
        guard()
        replay={m:held(a,schedule)for m,a in actions.items()}
        if i==0:original=replay
        print(i,[(m,collections.Counter(r['reason']for r in v.values()if r['reason'] or r['governing']>1),max(r['governing']for r in v.values()),max(r['horizontal_use']for r in ordinary[m].values()))for m,v in replay.items()])
        updated=improve(schedule,replay)
        if updated==schedule:break
        schedule=updated
    else:raise ValueError('No stable common schedule')
    def desc(w,k):return 'D%g at %g'%tuple(w[k+'_bars'])
    report=[]
    for name,b in bars.items():
        c=schedule[name]
        item=dict(pier=name,base_m=b['z_m'],web=desc(b,'web'),trial_web=desc(c,'web'),horizontal=desc(b,'horizontal'),
                  trial_horizontal=desc(c,'horizontal'),changed=int(b!=c))
        for m in 'AB':
            for label,r in [('assigned',original[m][name]),('common',replay[m][name])]:
                for k in ['governing','horizontal_use','bending_use','out_of_plane_use','shear_use','joint_use','reason']:
                    item[m+'_'+label+'_'+k]=r[k]
            item[m+'_load_horizontal']=ordinary[m][name]['horizontal_use']
        report.append(item)
    print('Changes',sum(v['changed']for v in report))
    dest.mkdir()
    z.write(dest,'WallBars.csv',report)
    (dest/'Alternative.json').write_text(json.dumps(dict(original=z.sha(f),scope='Fixed elastic action sensitivity only. No model update.',walls=[w for n,w in schedule.items() if bars[n]!=w]),indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf8')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    main(Path(sys.argv[1]))
