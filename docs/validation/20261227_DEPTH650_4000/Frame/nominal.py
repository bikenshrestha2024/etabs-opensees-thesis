"""Check direct unamplified actions, RC capacity shear and nominal CHS imbalance.

Reuses locked M0-M6 action files. The steel-frame §6.2 comparison is not
part of this branch. Keep code applicability and anchorage open.
"""
from unittest.mock import patch
from run import HERE, STUDY, configure, design, direct, f
import audit, corner, envelope, families, stagger, storeys, spans, test_stagger, summary, reserve
import shutil
from components.nonlinear_time_history import wall_steel_plates

def route(data):
    # The two soffits differ by 100 mm. Stagger each depth transition
    # vertically by choosing the deeper beam as the outer carrier. Permit
    # the two lower layers in that direction to be only 80 mm apart.
    mixed={int(r['node']) for r in audit.read(HERE/'Corner25/DirectPull','DepthTransition')}
    assert len(mixed)==28
    for q in data:
        for i,n in enumerate(q['nodes']):
            q['zone'][direct.S[i]]['mixed_depth']=n in mixed
    props,opts=direct.properties,direct.options
    def tracks(q,i):
        s,t=props(q,i)
        if q['nodes'][i] in mixed:s=0 if q['depth']==1150 else 65
        return s,t
    def menu(z,*args):
        if any(r['mixed_depth'] for r in z['stations']):
            return stagger.mixed_options(z,*args)
        return opts(z,*args)
    def target(q,i):
        x,y=q['xy'][i]
        return x in (6,18) and y in (6,12) and q['nodes'][i] not in mixed and corner.floor_number(q['z']) in (13,25)
    with patch.object(direct,'properties',tracks),patch.object(direct,'options',menu),patch.object(corner,'target',target):
        return corner.route(data)

def publish_audit(dest):
    # Merge after aggregate.py so earlier comparisons remain intact.
    results=audit.read(HERE,'BranchAudit')
    item,=audit.read(dest,'Audit')
    assert item['study']=='Nominal' and item['branch']=='DirectPull'
    assert set(item)==set(results[0])
    keep=[r for r in results if (r['study'],r['branch'])!=('Nominal','DirectPull')]
    old=audit.read(HERE/'Corner25/DirectPull','DepthTransition')
    revised=audit.read(dest,'DepthTransition')
    assert len(old)==len(revised)==56
    modified=[]
    for r in old:
        n,=[t for t in revised if (t['node'],t['side'])==(r['node'],r['side'])]
        assert float(n['gap_mm'])>=25
        if r['below25']=='True':
            modified.append(dict(node=r['node'],level=r['level'],face=r['side'],
                         beam_x=n['beam_x'],beam_y=n['beam_y'],old_mm=r['gap_mm'],new_mm=n['gap_mm']))
    assert len(modified)==8
    audit.write(dest/'CrossingChanges.csv',modified)
    assert [r['layout'] for r in audit.read(dest,'ByLayout')]==list(f.LAYOUTS)
    assert len(audit.read(dest,'EnvelopeLinks'))==1778
    audit.write(HERE/'BranchAudit.csv',keep+[item])

def main():
    configure()
    common=HERE/'Common'
    folder=HERE/'Nominal'
    dest=folder/'DirectPull'
    dest.mkdir(parents=True,exist_ok=True)
    (folder/'Inputs').mkdir(exist_ok=True)
    sources=audit.read(common/'Direct','Sources')
    assert len(sources)==7 and sources==audit.read(common/'Inputs','Sources')
    # Reuse the exact common input archives as a read-only snapshot.
    for file in ['Geometry.csv','Inputs/Sources.csv']+['Inputs/'+k+'_quarter.npz' for k in f.LAYOUTS]:
        target=folder/file
        if not target.exists():shutil.copyfile(common/file,target)
        assert f.sha(target)==f.sha(common/file)
    assert [r['model_sha256']for r in f.inputs(STUDY,f.LAYOUTS)]==[r['model_sha256']for r in sources]
    parts={}
    for item in sources:
        name=item['layout']
        p,a,m=families.replay(name,item,common/'Direct')
        pairs=[j for j,v in enumerate(a.names) if v.startswith('ESM_ULS_')]*2
        assert len(pairs)==16
        a.wall_g=f.np.concatenate((a.wall_g,a.wall_g[pairs]))
        a.wall_e=f.np.concatenate((a.wall_e,f.np.zeros_like(a.wall_e[pairs])))
        a.plates=wall_steel_plates.of_piers(p,item['model_sha256'])
        a.pulls=f.rd.brace_pulls(p,m)
        parts[name]=f.cm.Part({k:p[k]for k in ('frames','nodes','shells','supports')},a,m)
        print('Reused',name,flush=True)
    with patch.object(direct,'route',route):
        design(parts,dest,sources)
    del parts
    assert f.sha(dest/'Demand.json')==f.sha(HERE/'Corner25/DirectPull/Demand.json')
    checks=audit.audit(dest,False)
    audit.write(dest/'Audit.csv',[checks])
    print(checks,flush=True)
    corner.detail(dest)
    links=envelope.check(dest)
    audit.write(dest/'LinkSummary.csv',[links])
    test_stagger.clearances(dest)
    storeys.compile_storeys(dest)
    rows=spans.spans(dest)
    audit.write(dest/'SpanWidths.csv',rows)
    audit.write(dest/'SpanRoles.csv',spans.distributions(rows))
    audit.write(dest/'Reserve.csv',[reserve.summary(dest)])
    families.analyze(dest)
    layouts,widths=summary.report(dest)
    audit.write(dest/'FrameLayouts.csv',layouts)
    audit.write(dest/'FrameWidths.csv',widths)
    publish_audit(dest)
    print('Completed nominal audit',checks,links,flush=True)

if __name__=='__main__':main()
