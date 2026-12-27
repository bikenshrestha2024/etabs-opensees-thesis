"""Render a self-contained, interactive 25-level plan from the new geometry."""
from pathlib import Path
import csv,json,hashlib
from collections import Counter
from locations import source, b, m, readcsv

def export():
    _,p,_,_=source(m,'M0')
    nodes=p['nodes']
    columns=sorted({tuple(nodes[str(i)][:2]) for f in p['frames'] if f['category']=='COLUMN' for i in f['nodes'] if nodes[str(i)][2]==0})
    walls=set()
    for f in p['shells']:
        if f['category']!='SHEAR WALL' or not any(nodes[str(i)][2]==0 for i in f['nodes']):continue
        a,z=sorted({tuple(round(v,5) for v in nodes[str(i)][:2])for i in f['nodes'] if nodes[str(i)][2]==0})
        walls.add((a,z))
    spans=readcsv(b/'Locations.csv')
    floors=readcsv(b/'FloorWidths.csv')
    joints=readcsv(b/'JointMap.csv')
    decision=json.loads((m/'ResearchBasis.json').read_bytes())
    nominal=readcsv(m/'Frame'/decision['selection']/'Beams.csv')
    assert len(nominal)==1778 and decision['adjacent_RC_factor']==1
    zones=readcsv(m/'Frame/Detail/AnnexB/Beams.csv')
    cols=readcsv(m/'Frame/Detail/AnnexB/Columns.csv')
    flags=[r for r in zones if r['reason']]
    assert len(zones)==1778 and len(flags)==56 and len(set(r['beam'] for r in flags))==26
    for r in spans:
        actions=[z for z in nominal if z['beam']==r['span']]
        assert actions and all(int(z['width_mm'])==int(r['width_mm']) and int(z['depth_mm'])==int(r['depth_mm']) for z in actions)
        r['use']=max(float(z['use']) for z in actions)
        r['flags']=[z['zone'] for z in flags if z['beam']==r['span']]
    for f in floors:
        f['flags']=sum(z['storey']==f['level'] for z in flags)
        f['columns']=[z['column'] for z in cols if z['storey']==f['level'] and z['reason']]
    assert len(spans)==750 and len(columns)==18
    table=readcsv(b/'Comparison.csv') if (b/'Comparison.csv').exists() else []
    assert len(table)==28
    for r in table:
        assert (m/'Done'/r['layout']).read_text().strip()==r['model_sha256']
    pilot=readcsv(m/'Smoke/Startup.csv') if (m/'Smoke/Startup.csv').is_file() else []
    for run in pilot:
        assert run['model_sha256']==decision['model_hashes'][run['layout']]
    quick=readcsv(b/'QuickChecks.csv')
    assert len(quick)==133 and all(q['model_sha256']==decision['model_hashes'][q['layout']] and q['status']=='INPUTS_CHECKED_ONLY' for q in quick)
    assert all([int(q['rank']) for q in quick if q['layout']==name]==list(range(1,20)) for name in decision['model_hashes'])
    data=dict(quick=[q for q in quick if q['layout']=='M0'],remark=decision['remark']['per_layout'],pilot=pilot,screen=decision["frame_strength_screen"],spans=spans,floors=floors,columns=columns,walls=sorted(walls),joints=joints,table=table)
    html=(b/'plan.html').read_text(encoding='utf8').replace('__STUDY__',json.dumps(data,separators=(',',':')))
    (m/'index.html').write_text(html,encoding='utf8')

    (b/'Plan.sha256').write_text(hashlib.sha256((m/'index.html').read_bytes()).hexdigest()+'\n',encoding='ascii')

if __name__=='__main__':export()
