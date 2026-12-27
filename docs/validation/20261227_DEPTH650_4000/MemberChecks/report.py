"""Build a concise, checked local summary. Run after side.py."""
import json
import check as c
from verify import verify
from restraint import compile_screens

def peak(rows,key):
    return max(rows,key=lambda r:float(r[key]))

def table(headers,rows):
    lines=['| '+' | '.join(headers)+' |','|'+'---|'*len(headers)]
    for row in rows:lines.append('| '+' | '.join(map(str,row))+' |')
    return '\n'.join(lines)

def main():
    verify(False)
    d=c.HERE
    direct,alternate=compile_screens()
    occupation=[r for r in direct if r['group']=='OCCUPIED']
    baseline=occupation[0]
    spans=[float(r[k])for r in c.read(d/'M0/Supports.csv') if r['n_supports']=='4'
                  for k in ('effective_x_m','effective_y_m')]
    alt={r['restraint']:r['deflection_use']for r in alternate if r['group']=='OCCUPIED' and r['layout']=='M0'}
    summary=c.read(d/'Summary.csv')
    members=c.read(d/'Members.csv')
    sides=[r for r in c.read(d/'SideChecks.csv') if r['group']=='All']
    edge=c.read(d/'M0/FreeEdge.csv')
    cb=json.loads((d/'Common.json').read_bytes())
    combined_peak=peak(cb['walls'],'use')
    local_peak=peak(c.read(d/'CommonUse.csv'),'use')
    section=[row for entry in members for row in c.read(d/entry['layout']/'Piers.csv')
             if row['pier']==combined_peak['pier']]
    assert len(section)==7 and combined_peak['out_of_plane_use']==combined_peak['use']
    transverse=peak(section,'M_out_of_plane_kNm')['layout']
    low=min(section,key=lambda row:float(row['N_min_kN']))['layout']
    high=peak(section,'N_max_kN')['layout']
    number=lambda r,k:f"{float(r[k]):.4f}" if r[k]else '—'
    counts=json.loads(summary[0]['beam_section_counts'])
    widths=', '.join(f'{counts[w]} at {w} mm'for w in sorted(counts,key=lambda pair:tuple(map(int,pair.split(' × ')))))
    member_table=table(['Layout','RC wall','P36','Coupling','At ±0.1°','Tubes','CHS','4-edge slabs'],[
        [r['layout'],*[number(r,k) for k in ('wall','plate','coupling','angle_bound')],r['tube_count'],
         number(r,'tube_ratio'),number(r,'four_supported_edges')] for r in members])
    side_table=table(['Section basis','Above 1','Peak','Layout and location','Paired above 1'],[
        [r['basis'],f"{r['over_one']} / {r['checked']}",number(r,'use'),r['governing_layout']+' '+r['member'],r['paired_over'] or '—']
        for r in sides])
    edge_table=table(['Load','Boundary','Final mm','After partitions mm','Deflection ratio','Frequency Hz'],[
        [r['group'].title(),r['restraint'].title(),*[f"{float(r[k]):.3f}"for k in
          ('deflection_mm','later_mm','deflection_use','frequency_Hz')]]for r in edge if r['restraint']in ('HINGE','HELD')])
    assert len({r['common_cage'] for r in members})==1
    sag=peak(summary,'largest_free_edge_sag_DL_mm')
    brace=[r for r in summary if r['CHS_workpoint']]
    critical=peak(brace,'CHS_workpoint')
    lengths=sorted({round(float(t['length_m']),5)for r in brace for t in c.read(d/r['layout']/'Braces.csv')})
    lengths_text=' and '.join(f'{v:.5f} m'for v in lengths)
    hold=sum(int(r['RC_over'])+int(r['coupling_angle_over'])+int(r['tube_over'])for r in members)
    cover=min(x['cover_plus_0p1_deg_mm']for x in cb['coupling_beams'])
    bars=cb['diagonals']
    notes=f"""# {c.STUDY} member checks

**Hold for engineering review.** The common RC wall, coupling diagonal and CHS screens have {hold} member ratios above 1, including the diagonal angle sensitivity. Every layout has 100 short piers requiring classification and 50 panels with a free edge requiring a restraint check. The plate, local connections, frame and device qualification remain separate. These results cannot release earthquake histories.

**Beam schedule.** The 750 source objects comprise {widths}. Every width is less than or equal to its depth. Levels 12 and 13 contain the 28 beams of 1,150 mm depth. All seven layouts use the same section map, 1,300 mm square columns, M45 and a Fe550 reinforcement trial. Receiver and stud weights are absent. Connections are idealised.

**Elevations.** The intervals from 12 to 13 and 24 to 25 are 3.8 m. The other 23 intervals are 4 m. Floors 13 and 25 are at 51.8 and 99.6 m. The 1.5 m coupling beams give 2.3 m clear below the soffit in the shorter storeys and 2.5 m elsewhere. See [Levels.csv](Levels.csv) for the complete height ledger.

Confirm the actual thermomechanically treated bars meet elongation above 14.5% and an ultimate to yield or proof strength ratio of at least 1.15. These properties need material evidence. [NBC 105:2025 Annex A §§2.1–2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81).

## Common schedule

{member_table}

Values are peak demand divided by screened capacity. A dash means no active steel tube. [Members.csv](Members.csv) gives model hashes and exceedance counts. [ByMethod.csv](ByMethod.csv) identifies critical members and force combinations. [CommonUse.csv](CommonUse.csv) holds all 1,575 fixed-cage pier checks. [Common.json](Common.json) links the proposed reinforcement to seven models with approval withheld.

**Wall margin.** When the common cage is checked within each layout, the largest wall ratio is {float(local_peak['use']):.6f} in {local_peak['layout']} at {local_peak['pier']}. For selection of the common cage the cross-layout envelope reaches **{combined_peak['use']:.6f}** at {combined_peak['pier']}. This out-of-plane check combines a {combined_peak['M_out_of_plane_kNm']:,.1f} kN·m transverse moment from {transverse} with the axial limits of {combined_peak['N_min_kN']:,.1f} kN from {low} and {combined_peak['N_max_kN']:,.1f} kN from {high}. The envelope is conservative because those actions need not occur together.

The 49 saved combinations per layout give factored gravity plus 24 opposite-sign pairs. ULS ESM remains comparative. SLS forces are included in the strength envelope. MRSM components have independent signs and represent bounds. Direct full D + L gravity, D + 0.5L for frame capacity, the NBC Table 5-1 seismic weight and signed initial P–Δ cases have different purposes. The member checks use the saved first-order combinations. Adjacent-member amplification belongs to the frame review.

### Walls and fixed openings

[CommonWalls.csv](CommonWalls.csv) reports 225 pier-storeys from 375 cut records per layout. The concrete strength calculation uses 282 + 282 mm beside the central 36 mm steel plate. The RC cut excludes the plate action. Combined in-plane axial force and bending use paired values. The transverse check bounds the transverse moment with axial extremes. End zones and joints use the project reinforcement rules. The common compression and shear envelopes can combine different cuts.

The two X wall lines remain at y = 6 and 12 m, with gaps x = 8–10 and 14–16 m at every floor. [ShortPiers.csv](ShortPiers.csv) retains 700 layout and pier combinations. Each 2,000 / 600 mm end segment gives **3.333** against 4 when treated as a wall on its own. The connected 12 m line gives 20. Its ratio alone cannot resolve the local classification. [NBC 105:2025 Annex A §§5.1(3), 5.5–5.6](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=99).

At each required boundary, the calculated end length is 0.2 times the pier length, respectively 400, 800 and 1,200 mm for 2, 4 and 6 m piers. Check the nonlinear mapping explicitly. A uniform 400 mm assumption would halve the end length on all 50 four-metre pier-storeys per layout. [NBC Annex A §5.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=101).

Request a project-specific determination for coupled opening jambs, including confinement, local force paths and the interrupted reinforcement at all opening edges. The dimensional alternatives alone are 2,400 mm minimum length at 600 mm thickness, or 500 mm maximum thickness at 2,000 mm length. Neither alternative was applied. Any physical change requires new mass, stiffness, strength and interface checks.

**P36.** The project estimates steel force from compatible RC and steel strains. It uses 0.90 × 0.60 × 345 MPa times plate area as a conditional shear resistance. The combined plate ratio uses a shear-reduced plastic interaction assumption. The common check uses the ULS stiffness share as an upper bound. The per-method table uses each state's share. Buckling restraint, transfer, steel boundaries and anchors require verification. [AISC 341-22 §§H6.4–6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179).

**Coupling.** [CommonCB.csv](CommonCB.csv) compares five trial schedules for 100 unplated beams of 600 × 1,500 mm across 2 m openings. The selected schedule is **{bars}**. The largest of direct shear and 2|M|/span combines with |N| at the same face and load pair, using component bounds. The project applies the axial term in addition to the diagonal equation of [NBC Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102). The 374 mm cage at 26.565° has 40.93 mm nominal face cover and 38.56 mm at +0.1°. Cover and Wide use the shallower 348 mm cage for groups of 10Ø36, with 72 mm pitch, 27.1° and Ø10 overlapping hoops at 32 mm. Minimum projected cover over the selected schedule at +0.1° is {cover:.2f} mm. This small tolerance needs detailing review. The hoop area, pitch and face checks leave the three-dimensional crossings, torsion, out-of-plane interaction and development into jambs open.

**CHS.** Centre-to-centre lengths are {lengths_text}. The highest ratio occurs in {critical['layout']}. The 406.4 × 20 mm ribless tube uses nominal 345 MPa, K = 1 and the project's supplementary IS 800:2007 gross tension and curve b buckling calculations. The elastic analysis modulus is 210 GPa. The strength curve uses 200 GPa and the same lower value gives a conservative slenderness comparator. [NBC Annex B §6.1.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116). Clear lengths and model-modulus limits are sensitivities. Material certification, section class, actual restraint and cyclic strength are unverified.

## Supplementary IS shear comparison

{side_table}

[SideChecks.csv](SideChecks.csv) gives per-layout counts and [SideOver.csv](SideOver.csv) the governing cuts. The project's core_limits function interprets IS 16700:2023 §8.5.8 with IS 456 Table 20 as 4 MPa for M45 and 2 MPa for coupling beams or piers with any tensile axial case. Pier shear uses 0.8 times length. Full coupling depth produces a lower bound on stress. Gross and net pier rows cover identical locations. The paired sensitivity applies axial classification at the same cut and case group as shear. A spectral sign set remains a bound. These comparisons do not set NBC acceptance. Reconcile the authenticated BIS amendment before relying on this interpretation.

## Floors

[FloorSummary.csv](FloorSummary.csv) separates the 300 four-edge panels per layout from the 50 three-edge panels. Each layout folder contains Supports.csv with widths in low-X, high-X, low-Y, high-Y order. The coordinates and line coverage are recovered from beam and wall top edges. The original Slabs.csv uses the minimum beam width everywhere and assumes four supported edges. It is retained for comparison only.

* Four edges. Clear span uses half the width of each support, with 115 mm added for nominal depth. The measured widths give effective spans of {min(spans):.3f} to {max(spans):.3f} m. The shorter effective direction carries the outer layer. The project IS 456 Table 26 coefficients, creep and shrinkage procedure and hinged-panel frequency screen are applied to 140 mm concrete. A two-face Ø10 at 150 mm trial in each direction uses 20 mm cover and effective depths of 115 and 105 mm. Shear uses the longer clear span and both reinforcement depths.
* Three edges. Two core panels per level have an unframed edge along x = 8 or 16 m between y = 6 and 12 m. A local plate calculation compares support rotation assumptions using a 3.7575 m projection and 5.515 m effective span. The trial uses Ø12 at 90 mm each face each way with Y outermost. Each design moment includes absolute twisting moment, with a minimum one-way qL²/8 in Y. This is an engineering sensitivity. [M0/FreeEdge.csv](M0/FreeEdge.csv) reports both end cases and intermediate rotational springs. The table below uses M0's panel loads. Each layout has its own independent file.

{edge_table}

The three-edge service calculation uses the project's effective inertia with peak absolute Y service moment for the full panel, sustained dead plus 30% live, creep coefficient 1.6 and an upper shrinkage coefficient of 0.125 across all restraints. The 30% sustained fraction is a serviceability assumption. The limits are span/250 total and span/350 after partitions. The Ritz solution uses uniform pressure and 13 polynomials per axis. A nine-term comparison is recorded. Peak corner moments, especially with rotational springs, are resolution-sensitive. The vibration calculation uses gross rigidity and also reports 0.35 Ig as a sensitivity. Slab detailing, corner forces, punching and diaphragm transfer remain unverified.

**Check against the global model.** The maximum sampled full D + L free-edge displacement below the support chord was **{float(sag['largest_free_edge_sag_DL_mm']):.3f} mm** in {sag['layout']}. [Restraint.csv](Restraint.csv) compares the measured immediate sag with independent elastic plates at the actual 4 × 6 m centrelines and 0.25 Ig used by the ULS gravity model. On occupied floors the held, Y-ends-only held and hinged predictions are {baseline['held_DL_mm']:.2f}, {baseline['y_held_DL_mm']:.2f} and {baseline['hinged_DL_mm']:.2f} mm. The measured response supports substantial restraint. The gravity log label LEGACY_GROSS_SHELL is distinct from the floor's actual stiffness factor.

[EdgeAlternative.csv](EdgeAlternative.csv) checks an unadopted reinforcement trial in the same slab. Both faces have Ø10 at 50 mm in Y outside Ø10 at 75 mm in X. The occupied deflection ratio becomes **{alt['Y_HELD']:.3f}** with both Y ends held, {alt['HELD']:.3f} with all three supports held and {alt['HINGE']:.3f} when hinged. Congestion, support rotations under sustained actions and the resolution-sensitive local moments still require review. No measured long-term restraint or refined cracked-panel verification is available. The opening plan and specified section maps are unchanged by these checks.

## Reproduction

Run the following commands from the repository with the project interpreter and one BLAS thread. Keep assertions enabled. Reproduction requires the original analysed case folders and Done markers.

~~~powershell
$p = '../outputs/{c.STUDY}/MemberChecks'
python -B "$p/test_checks.py"
python -B "$p/check.py" M0 M1 M2 M3 M4 M5 M6
python -B "$p/check.py" common
python -B "$p/side.py"
python -B "$p/report.py"
python -B "$p/verify.py" --source --write
~~~

Run verify.py without arguments for the local tables and file hashes. Sources.csv inside each layout records model, configuration, load table, receipt and action-file hashes. Walls.npz stores only these cases' wall actions. Native ETABS equivalence, component testing and engineering approval remain unverified.
"""
    (d/'README.md').write_text(notes,encoding='utf8')

if __name__=='__main__':main()
