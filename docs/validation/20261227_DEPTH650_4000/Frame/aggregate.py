"""Independent audit of every completed branch, followed by a compact summary."""
from pathlib import Path
from audit import read,write,HERE,audit
import families,envelope,storeys,spans,summary,corner,biaxial,tension_variants
from run import configure
import test_stagger,test_floor12,reserve

def main():
    configure()
    paths=('Base/Direct','Common/Direct','Common/AnnexB','Detail/AnnexB','Corner25/DirectPull','Corner25/YieldCap')
    folders=[HERE/name for name in paths if (HERE/name/'Result.csv').is_file()]
    assert len(folders)>=4
    comparisons=[]; supports=[]; roles=[]; locations=[]; groups=[]
    for branch in folders:
        a=audit(branch,branch.parent.name=='Base')
        comparisons.append(a)
        if branch.parent.name=='Corner25':
            corner.detail(branch)
            supports.append(envelope.check(branch))
        if branch.parent.name=='Detail':test_floor12.check(branch)
        test_stagger.clearances(branch)
        storeys.compile_storeys(branch)
        rows=spans.spans(branch)
        write(branch/'SpanWidths.csv',rows)
        roles.extend(dict(study=branch.relative_to(HERE).as_posix(),**r)for r in spans.distributions(rows))
        print('Checked',branch,flush=True)
    write(HERE/'BranchAudit.csv',comparisons)
    write(HERE/'Reserve.csv',[reserve.summary(branch)for branch in folders])
    if supports:
        write(HERE/'Corner25/LinkSummary.csv',supports)
        write(HERE/'Corner25/Audit.csv',[r for r in comparisons if r['study']=='Corner25'])
    write(HERE/'SpanRoles.csv',roles)
    families.analyze_many(folders)
    for path in folders:
        l,w=summary.report(path)
        locations.extend(l);groups.extend(w)
    write(HERE/'FrameLayouts.csv',locations)
    write(HERE/'FrameWidths.csv',groups)
    branch=HERE/'Detail/AnnexB'
    if branch in folders:
        biaxial.controls(branch)
        biaxial.all_signs(branch)
        if (branch/'AllTensionVectors.csv').is_file():
            tension_variants.compare_variants(branch)
    print('Completed checked schedules', len(folders))

if __name__=='__main__':
    main()
