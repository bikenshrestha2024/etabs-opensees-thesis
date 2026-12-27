"""Verify projection proof and, where available, print the common-schedule force comparisons."""
from pathlib import Path
import json,csv,math,runpy
from hashlib import sha256
D=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError('Assertions required')
def _sha(path):return sha256(path.read_bytes()).hexdigest()
def _data(name):return json.loads((D/name).read_bytes())
def _rows(name):
    with (D/name).open(encoding='utf-8') as src:
        return list(csv.DictReader(src))
runpy.run_path(str(D/'verify.py'))
inputs=_rows('Inventory.csv')
track=_data('Mapping.json')
assert _sha(D/'mapping.py')==track['script'] and _sha(D/'projection.py')==track['projection_script']
assert _sha(D/'EndZones.csv')==track['end_zones'] and _sha(D/'Inventory.csv')==track['inventory']
for code,digest in track['sources'].items():
    assert _sha(Path('components')/code)==digest,code
zones=_rows('EndZones.csv')
assert len(zones)==225
assert sum(float(z['shortfall_each_end_mm'])>0 for z in zones)==50
for z in zones:
    assert math.isclose(float(z['DesignLength_each_end_mm']),float(z['length_mm'])/5)
assert len(inputs)==7
for inv,r in zip(inputs,_rows('Projection.csv'),strict=True):
    assert all(inv[k]==r[k] for k in ('case','data_sha256','plan_sha256'))
    assert [int(r[k]) for k in ('original_piers','projected_shells','projected_plates','projected_link_tags',
     'parent_mapped','projected_mapped','omitted_by_unmodified_shell_tags','extra_piers_if_redetected',
     'collisions_if_children_sequential')]==[225,3400,3400,1200,1150,1200,400,25,100]
    assert float(r['end_area_m2'])==1354.56 and float(r['area_m2'])==3386.4
print('PASS - mesh ownership and 225 end-zone geometries. Engineering hold.')
upper=_data('ShortStoreys.json')
assert upper['name']=='M0' and upper['model_sha256']==inputs[0]['data_sha256'] and upper['history_gate']=='HOLD'
for file,digest in upper['files'].items():
    assert _sha(D/file)==digest
segments=_rows('ShortStoreys.csv')
assert len(segments)==4 and {(r['level'],r['load']) for r in segments}=={(i,j) for i in ('13','25') for j in ('X','Y')}
for r in segments:
    assert r['model_sha256']==upper['model_sha256'] and r['plan_sha256']==inputs[0]['plan_sha256']
    assert math.isclose(float(r['top_m'])-float(r['base_m']),3.8)
    assert max(float(r[k]) for k in ('support_error','cut_error'))<1.e-8
    assert math.isclose(float(r['change_pct']),100*(float(r['K_parent_kN_m'])/float(r['K_edges_kN_m'])-1))
    assert math.isclose(float(r['difference_kN']),float(r['parent_kN'])-float(r['edges_kN']))
print('PASS - 8 local probes at shortened storeys in M0. Artificial section cuts only.')
if (D/'Schedule.json').exists() or (D/'FSAM.csv').exists():
    ledger=_data('Schedule.json')
    assert _sha(D/'FSAM.csv')==ledger['fsam_sha256']
    assert ledger['mapping_sha256']==_sha(D/'Mapping.json')
    assert ledger['common_sha256']==_sha(D.parent/'MemberChecks'/'Common.json')
    assert ledger['history_gate']=='HOLD' and ledger['study']==D.parent.name
    assert _sha(D/'ShortFSAM.csv')==ledger['short_fsam_sha256']
    assert _sha(D/'ShortStoreys.json')==ledger['cuts_sha256']
    short=_rows('ShortFSAM.csv')
    by_cut={(q['level'],q['load'],q['mesh']):q for q in short}
    assert len(short)==len(by_cut)==8
    cut_table=[]
    for level in ('13','25'):
        for direction in 'XY':
            left=by_cut[level,direction,'Parent']
            right=by_cut[level,direction,'Edges']
            for q in (left,right):
                assert float(q['K_kN_m'])>0. and float(q['applied_kN'])==10.
                assert abs(sum(float(q[k]) for k in ('wall_kN','column_kN','link_kN'))-10.)<1.e-5
                assert max(float(q[k]) for k in ('support_error','cut_error'))<1.e-6
            a,b=float(left['K_kN_m'])/1.e6,float(right['K_kN_m'])/1.e6
            cut_table.append(f"| {level} | {direction} | {a:.5f} | {b:.5f} | {100*(b/a-1):+.3f}% | "
                f"{left['pier']} | {float(left['pier_kN']):.5f} | {float(right['pier_kN']):.5f} |")
    local_rows='\n'.join(cut_table)
    upper_error=max(float(q[k]) for q in short for k in ('support_error','cut_error'))
    fsam=_rows('FSAM.csv')
    assert len(fsam)==8
    wrench_errors=short+fsam
    for item in wrench_errors:
        assert max(float(item[k]) for k in ('force_error_kN','cut_error_force_kN','worst_base_dof_kN_or_kNm','free_node_error_kN'))<1.e-5
        assert max(float(item[k]) for k in ('moment_error_kNm','cut_error_moment_kNm'))<1.e-4
    force_error=max(float(item[k]) for item in wrench_errors for k in ('force_error_kN','cut_error_force_kN'))
    moment_error=max(float(item[k]) for item in wrench_errors for k in ('moment_error_kNm','cut_error_moment_kNm'))
    table=[]
    rows={(r['load'],r['variant'],r['boundary']):r for r in fsam}
    for d in ('X','Y'):
        for mesh in ('Parent','Edges'):
            for label in ('OnePanel','DesignLength'):
                r=rows[d,mesh,label]
                assert float(r['applied_kN'])==10.
                assert max(abs(float(r[k])) for k in ('support_vs_load_rel','cut_vs_support_rel'))<1.e-6
                assert abs(float(r['wall_cut'])+float(r['column_cut'])+float(r['link_cut'])-10)<1.e-5
                base=float(rows[d,'Parent','DesignLength']['K'])
                assert base>0.
                table.append(f"| {d} | {mesh} | {label} | {float(r['K'])/1.e6:.5f} | {100*(float(r['K'])/base-1):+.3f}% | "
                  f"{float(r['wall_cut']):.5f} | {float(r['plate_cut']):.5f} | {float(r['pier626_kN']):.5f} |")
    blocks='\n'.join(table)
    worst=max(abs(float(r[k])) for r in fsam for k in ('support_vs_load_rel','cut_vs_support_rel'))
    note=f"""# {D.parent.name} | Nonlinear wall subassembly

**Numerical feasibility demonstrated for sixteen small static loads. Earthquake checks remain on hold.** Each fresh first-storey model has the same elastic frames and four elastic coupling beams as the [matched tests](README.md), with the project nonlinear wall and P36 laws. [The common design](../MemberChecks/Common.json) supplies the M45 and Fe550 reinforcement after matching all seven model hashes and release markers.

| Load | Mesh | End strips | K, GN/m | ΔK vs Parent with design lengths | Wall kN | P36 inside wall kN | Object 626 kN |
|---|---|---|---:|---:|---:|---:|---:|
{blocks}

The X and Y probes apply 10 kN separately at the diaphragm master with no preload. K is load divided by the corresponding displacement. The Edges variant splits the central return at 2.5 m and includes 48 translation links. The Parent variant keeps the unmodified nonlinear wall mesh without those links. OnePanel uses the default single mesh panel at each end. DesignLength uses the bar schedule widths, including 800 mm per end on each 4 m pier. Read effects separately at matched geometry or matched end lengths. The largest relative cut-to-support or support-to-applied error was {worst:.3g}. [Raw values](FSAM.csv) · [Input identities](Schedule.json).

The script installs E_SFI_MVLEM_3D with five starting strips, ConcreteCM, SteelMPF and FSAM, all-end confinement, 564 mm concrete and the project's corrected out-of-plane stiffness option. The paired P36 shells use the nonlinear J2 law. The same four node tags are checked in native order. E-SFI returns the top pair in the opposite order to ASDShellQ4. The solve uses Transformation constraints, RCM, UmfPack, Newton and a displacement increment tolerance of 1 × 10⁻¹¹ with 30 iterations allowed. This single-increment test measures near-origin stiffness. It does not validate cyclic composite action, strength, the global runtime or history recorders.

## Shortened storeys

The [eight upper probes](ShortFSAM.csv) apply the same 10 kN forces to the two M0 specimens in the [shortened-storey comparison](ShortStoreys.md). These use the reinforcement at the relevant level, design-length end zones, a 2.30 m lower panel in Edges and artificial restraints at the lower cut. Objects 614 and 379 had the largest absolute changes under Y in the matched elastic probes. The table compares the split mesh against Parent. The largest relative support or cut discrepancy at these levels was {upper_error:.3g}.

| Level | Load | Parent GN/m | Edges GN/m | Change | Object | Parent kN | Edges kN |
|---|---|---:|---:|---:|---|---:|---:|
{local_rows}

Across all 16 probes the largest component errors for external and cut equilibrium were {force_error:.3g} kN and {moment_error:.3g} kNm about the global origin. A single confined material law covers each end strip. See [cover and confinement](Projection.md#cover-and-confinement) for the physical limitations.
"""
    (D/'FSAM.md').write_text(note,encoding='utf-8')
    print('PASS - 16 small static probes with current common wall schedule. Engineering hold.')
