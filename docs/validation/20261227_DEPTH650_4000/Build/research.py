"""Project research selection. Compare adjacent RC amplification without using it to select bars."""
import csv,hashlib,json
from pathlib import Path

study=Path(__file__).resolve().parents[1]
frame=study/'Frame'
def rows(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def evaluate(schedule):
    # Research choice for the hybrid tower only. This cannot waive the design rules for the steel system.
    # NBC 105:2025 Annex B §§1, 6.1 and 6.2, pp. 81 and 93–94. The extra adjacent-RC multiplier is separate.
    counts=('beam_flags','column_flags','joint_flags','beam_link_spacing_failures')
    required=[schedule[key]for key in ('Common/Direct','Nominal/DirectPull')]
    if any(float(r['adjacency'])!=1.0 for r in required):raise ValueError('Unexpected RC factor')
    return all(int(r[x])==0 for r in required for x in counts)
def main():
    audit={r['study']+'/'+r['branch']:r for r in rows(frame/'BranchAudit.csv')}
    main='Nominal/DirectPull'
    ref='Detail/AnnexB'
    identities={r['layout']:r['model_sha256']for r in rows(study/'Build'/'SourceWeights.csv')}
    if set(identities)!={f'M{x}' for x in range(7)}:raise ValueError('Missing current layouts')
    for branch in (main,'Common/Direct',ref):
        src=rows(frame/branch/'Sources.csv')
        if len(src)!=7 or {r['layout']:r['model_sha256']for r in src}!=identities:raise ValueError('Mixed source identities')
    primary=audit[main]
    remarks=audit[ref]
    passed=evaluate(audit)
    if float(remarks['adjacency'])!=2.75:raise ValueError('Unexpected comparison factor')
    comparisons={}
    for branch in (main,ref):
        replay=rows(frame/branch/'ByLayout.csv')
        if len(replay)!=7 or {r['layout'] for r in replay}!=set(identities):raise ValueError('Incomplete replay')
        if any(r['branch']!=branch.split('/')[-1] or int(r['zones'])!=1778 or int(r['columns'])!=450 for r in replay):
            raise ValueError('Wrong branch or coverage')
        comparisons[branch]={r['layout']:dict(shear_zones=int(r['shear_over']),columns=int(r['columns_over'])) for r in replay}
    for row in rows(frame/main/'ByLayout.csv'):
        if any(int(row[k]) for k in ['flexure_over','shear_over','columns_over']):passed=False
    decision=dict(study=study.name,model_hashes=identities,selection=main,adjacent_RC_factor=1.0,
        nominal_inverted_V_imbalance=True,frame_strength_screen='PASS' if passed else 'FAIL',
        links_sha256=digest(frame/main/'EnvelopeLinks.csv'),section_schedule_sha256=digest(frame/main/'Recheck.json'),member_schedule_sha256=digest(study/'MemberChecks/Common.json'),
        scope='Numerical thesis study. No code exemption, physical qualification or approval.',
        remark=dict(reference='NBC 105:2025 Annex B §§1, 6.1 and 6.2, printed pages 81 and 93–94',
            status='REPORTED_ONLY',applied_to_RC=False,blocks_research_run=False,
            per_layout=comparisons[ref],comparison_schedule=ref,comparison_factor=float(remarks['adjacency']),
            comparison_beam_zones_over=int(remarks['beam_flags']),comparison_columns_over=int(remarks['column_flags']),
            note='Additional amplification of adjacent RC seismic axial force and moment omitted by researcher. Steel checks and actual brace imbalance remain separate. Confirm classification of the hybrid system.'),
        projected_crossings_under_25=int(primary['projected_crossing_shortfalls']),
        projected_wall_gaps_under_25=int(primary['projected_wall_shortfalls']),
        anchor_faces_pending=int(primary['terminal_faces_on_hold']),design_approved=False,
        other_open_checks=['RC anchorage and local detailing','wall response and composite transfer','slab restraint','short piers','damper sizing and qualification'])
    (study/'ResearchBasis.json').write_text(json.dumps(decision,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(decision['frame_strength_screen'],decision['selection'],decision['remark']['status'])
if __name__=='__main__':main()
