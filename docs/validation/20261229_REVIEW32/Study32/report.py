from pathlib import Path
import csv, json
from word_base import doc,pg,sub,para,table,cite
dest=Path('Release')
def rows(n):
 with (dest/(n+'.csv')).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def by(name,trial):return sorted([r for r in rows(name)if r['trial']==trial],key=lambda z:z['layout'])
def num(x):return float(x) if x else None
layouts=[f'M{i}'for i in range(7)]
selected=by('Summary','F')
assert [r['layout'] for r in selected]==['M0','M1','M5','M6']
m5=max([r for r in rows('WallLines')if r['layout']=='M5' and r['state']=='ULS'],key=lambda x:float(x['V_in_kN']))
assert m5['storey']=='2' and m5['cut']=='TOP' and round(float(m5['V_in_kN']),2)==9671.69
tabs={}
def sheet(n,title,note,heads,w,values,fmt='',ht=25):
 assert all(len(row)==len(heads.split('|'))==len(w) for row in values)
 tabs[n]=dict(title=title,note=note,heads=heads.split('|'),width=w,rows=values,formats=fmt,ht=ht)
sheet('Findings','Trial F    /    Four layouts screened, three pending',
      'Review 32   •   29 December 2026     |     Screening only. The forces belong to Preview50. No Trial F building has been solved.',
      'Question|Result|Evidence and decision',[26,24,70],[
      ['Common schedule','Trial F','Only F cleared the selected frame checks in all four available layouts. All seven still need reanalysis.'],
      ['Saved actions','196 sets','49 original combinations per layout. Positive and negative pairs form 25 action groups including gravity.'],
      ['Beam receiver','1,250 × 1,250 mm','56 beam lines per layout. See the 184 reinforcement zones on the Schedule sheet.'],
      ['Closest link use','0.999804','M1, beam 402 middle. Link spacing is already at its limit in other zones.'],
      ['Smallest joint ratio','1.211558','M0, node 1322 about X at floor 13. Required ratio exceeds 1.20. Check again after rebuilding.'],
      ['Wall above screen','1.051821','P36 M5 Gorkha XY at +4 m, 47.4575 s. This whole-pier comparison does not identify the share carried by the plate.'],
      ['New histories','14 on hold','M5 Gorkha XY first. Model, recorder and transfer checks must precede the new nonlinear tests.'],
      ['Design status','Unverified','Review anchorage, joints, walls, couplers, independent frame and devices under revised actions.']],ht=39)
sheet('Trials','Fixed-force comparison by layout',
      'Flags count check locations and can overlap. A ratio above 1 exceeds a screen except for the strong-column ratio, which must exceed 1.20. Blanks mean absent.',
      'Layout|Trial|Flags|Flexure|Apex|Stress|Links|Column|SCWB|Brace|Screen',
      [10,12,9,12,11,11,12,11,12,10,21],[[r['layout'],r['trial'],int(r['flags'])]+[num(r[k])for k in ('flexure','mechanism','stress','links','column','min_SCWB','brace')]+[r['result']] for r in rows('Summary')],'E:u F:u G:u H:u I:u J:u K:u',21)
sheet('Controls','Trial F    /    Governing locations',
      'Largest utilization in each check. The SCWB row uses required divided by available. The Trials sheet shows the actual strength ratio.',
      'Layout|Member|Criterion|Ratio|Location|Checked|Above',[10,13,30,15,32,11,10],
      [[r['layout'],r['member'],r['check'],num(r['ratio']),r['location'],int(r['count']),int(r['above'])]for r in by('Checks','F')],'E:u',24)
sheet('Actions','Trial F    /    Method and combination',
      'Signed ESM and unsigned spectrum actions remain separate. Serviceability and ESM ratios are sensitivity checks. The axial-free beam assumption applies.',
      'Layout|Method|Member|Check|Peak use|Location|Governing combination',[10,15,12,24,14,24,39],
      [[r['layout'],r['method'],r['member'],r['check'],num(r['ratio']),r['location'],r['case']]for r in by('Peaks','F')],'F:u',34)
sheet('Schedule','Trial F    /    Changed zones only',
      'Common proposed schedule in millimetres. Elevations are in metres. Link columns show the number of legs, diameter and spacing. No change has been applied to the running models.',
      'Beam|Zone|Level m|Width|Depth|Top|Bottom|Legs|Link Ø|Pitch|Inset',[10,13,11,10,11,13,13,10,10,10,10],
      [[int(r['beam']),r['zone'],float(r['level_m']),num(r['b_mm']),num(r['h_mm'])]+[f"{r[k+'_n']}Ø{float(r[k+'_mm']):g}" for k in ('top','bottom')]+[num(r[k])for k in ('legs','hoop_mm','spacing_mm','inward_mm')]for r in rows('TrialF')],'D:m',21)
wall=[]
for m,s in sorted(set((r['layout'],r['state'])for r in rows('WallLines'))):
 for face in ('BOTTOM','TOP'):
  r=next(x for x in rows('WallLines') if (x['layout'],x['state'],x['storey'],x['cut'],x['line'])==(m,s,'2',face,'P2.1'))
  wall.append([m,s,face,r['V_in_kN_case']]+[float(r[k])for k in ('z_m','V_in_kN','net_RC_m2','steel_m2','gross_m2')])
sheet('Wall','Preview50    /    Y12 at the second storey',
      'Absolute in-plane MRSM shear by face. RC and plate areas sum to gross area. Neither area fractions nor independent component maxima establish a force split.',
      'Layout|State|Face|Case|Height m|Shear kN|RC m²|Steel m²|Gross m²|Δ area m²',[10,10,12,17,12,14,11,11,12,13],[r+[None]for r in wall],'G:m H:d I:d J:d K:d',22)
sheet('History','P36    /    Unresolved items',
      'Includes comparisons above a reference, missing data and the single over-screen check. The separate Sizing.csv contains every disposition including those within limits.',
      'Layout|Member|Result|Ratio|Check|Location|Source row',[11,16,13,13,32,44,12],
      [[r['model']+' '+r['layout'],r['member'],r['status'],num(r['ratio']),r['check'],r['location'],int(r['source'].split('#')[-1])] for r in rows('Sizing') if r['model']=='P36' and r['method']=='NLTHA' and r['status']in ('REVIEW','OVER','NO DATA')],'E:u',35)
sheet('Queue','Matched nonlinear tests    /    Held',
      'The queue is isolated. The original P36 ground motions provide pairing information. Six Loma Prieta windows only recorded plate shear. New target model digests must be assigned after rebuild.',
      'Order|Test ID|P36 plate channels|Status|Blocker',[10,34,15,12,53],
      [[int(r['priority']),r['job'],int(r['recorders']),r['status'],r['reason']]for r in rows('MatchedJobs')],ht=39)
Path('tabs.json').write_text(json.dumps(tabs,ensure_ascii=False),encoding='utf8')
pg('Sizing tests for M0 to M6')
para('Trial F was the only schedule to clear the selected frame checks for M0, M1, M5 and M6. M2, M3 and M4 still need both sets of elastic forces. No revised building has been solved.')
sub('Where the earlier cage fell short')
para('For M5 the receiving beam at the inverted V must transfer a vertical imbalance. Assuming expected tension and no residual compression gives 8,218 kN at each active apex. The largest mechanism ratio was 1.757 at beam 523. This capacity scenario is separate from the calculated brace force during an earthquake.')
sub('What changed in Trial F')
para('The 56 receiver lines use a trial width and depth of 1,250 mm. Typical ends have five Ø40 bars on each face. Four ends retain nine Ø40 bars on each face. Middle zones have five Ø40 top and thirteen Ø40 bottom bars. The trial uses eight-leg Ø16 links at 75 mm. The schedule identifies ten other beams with local bar or link changes.')
table('Layout|Flexure|Apex|Links|Column¹|SCWB²',[[r['layout']]+[f'{float(r[k]):.5f}' if r[k] else 'Absent' for k in ('flexure','mechanism','links','column','min_SCWB')]for r in selected],[.85,1.14,1.10,1.13,1.15,1.13],(1,2,3,4,5),10)
para('¹ Governing column strength screen. ² Minimum column-to-beam moment resistance ratio at checked non-roof joints. Values must exceed 1.20. Wall anchorage is separate.',small=True)
sub('Little reserve remains')
para('Beam 402 in M1 reaches 0.999804 in link use. M0 reaches 0.999272 in flexure and torsion at beam 310. The smallest joint ratio is 1.21156 at node 1322. Any change in actions could reverse these results. Keep the proposed sections in the test queue only.')
pg('Wall forces and the next tests')
sub('The M5 wall check is still open')
para('The P36 Gorkha XY whole-pier check at 47.4575 s reaches 1.051821 at +4 m. It compares the entire shear with a plate reference. It cannot establish failure of the plate or acceptance of the composite wall. The 52.05% steel share comes from a later sample at 47.465 s.')
para('The corrected Preview50 spectrum sums signed modal forces before combination. For Y12 the two faces of storey 2 give different shear envelopes. The 55 mm plate occupies 0.33 m² of the 3.60 m² section. The net concrete occupies 3.27 m².')
table('Layout|Lower cut, +4 m|Upper cut, +8 m',[[m]+[f'{r[5]:,.2f} kN'for r in wall if r[0]==m and r[1]=='ULS']for m in ('M0','M1','M5','M6')],[1.3,2.6,2.6],(1,2))
para('These ULS values describe the original Preview50 building. Separate component peaks need not coincide. The historical combination output omitted steel at this cut. Subtracting those values from building spectra cannot recover plate force.',small=True)
sub('Conditions for a new analysis')
para('Rebuild the revised mass, clear spans and stiffness. Repeat gravity, second-order analysis, response spectra and the independent frame test. Check beam anchorage, shear, confinement, joints, brace connections, wall boundaries, plate stability and damper stroke, velocity and energy.')
para('Fourteen tests are staged, beginning with M5 Gorkha XY. Each needs a new model identity, verified cages and all signed cut channels on the same accepted steps. Preserve the seven active workers. IFC files convey geometry only.')
cite([('NBC 105:2025','https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf'),('Project evidence','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/tools/preview50_sizing')])
doc.save(dest/'Depth650_Review_32.docx')
