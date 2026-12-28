"""Research review. Run after Review/tables.py. No recorded waveforms are included."""
from wordlib import *
import json
def rows(name):
    with (root.parent/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def check(name,expected):assert len(rows(name))==expected
checks=rows('FrameResults')
s=rows('MemberChecks/Summary')
a=rows('Build/Comparison')
w=rows('Build/Weights')
sizing=rows('Build/Sizing')
side=[r for r in rows('MemberChecks/SideChecks') if r['group']=='All']
for name,n in [('Build/Jobs',91),('Build/AppliedFactors',343),('Build/Spectrum',84),('Build/Paths',42),('MemberChecks/Summary',7)]:check(name,n)
assert all(r['status']=='DONE'for r in rows('Build/Jobs'))
def peak(group,k):return max(float(p[k])for p in group if p.get(k))
def pct(v):return f'{float(v)*100:.2f}%'
def code(t,n):
    p=d.add_paragraph()
    link(p,t,nbc+str(n))
def result(r):
    return [r['layout'],r['CHS'],r['FVD'],f"{float(r['full_D_L_kN']):,.0f}",f"{float(r['active_Table5_kN']):,.0f}"]
head='Member sizing for the damped outrigger tower'
title(head,False)
para('Seven models use the same sections, openings and floor loads. Their direct strength checks clear the selected limits. An amplified brace action still controls beam shear, so the dimensions below are the analysis basis for a thesis comparison.')
table([['Member','Uniform section or input','Peak use'],
 ['Ordinary beam','800 × 1,050 mm',pct(checks[1]['peak_beam_use'])],
 ['Column','1,300 × 1,300 mm',pct(checks[1]['peak_column_use'])],
 ['Wall concrete','564 mm net within 600 mm',pct(peak(s,'common_wall_use'))],
 ['Steel web','36 mm central vertical plate',pct(peak(s,'plate_use'))],
 ['Coupling beam','600 × 1,500 mm, 2 m span',pct(peak(s,'common_CB_use'))],
 ['Tube brace','406.4 × 20 mm, no ribs',pct(peak(s,'CHS_workpoint'))],
 ['Slab panel','140 mm, gravity strip check',pct(peak(s,'slab_use'))],
 ['Fluid damper','5,200 kN·(s/m)⁰·⁴, α = 0.4','Open']], [1.67,3.71,1.12],(2,))
h('What the ratios cover')
para('The beam and column values use the direct common reinforcement schedule. The wall check uses M45 concrete, Fe550 bars and one shared pier schedule. The plate estimate assumes compatible strain. It excludes a second contribution from the displaced concrete.')
para('The two concrete layers are each 282 mm thick. The model assumes force transfer at the joints. It excludes local receiver, stud and anchorage design and their separate weight. Local buckling, slip and composite action remain unverified.')
h('Where the reserve is smallest')
para('At beam 793, level 3, the M2 negative moment of 1,790.4 kN·m is close to the calculated resistance of 1,791.6 kN·m. Slab use is also above 99.9%. Recheck both if dimensions or permanent loads change.')
title('Loads and dynamic response')
para('The 25 storeys are 4.00 m floor to floor. Ordinary beams leave 2.95 m to the soffit. Each 480 m² floor carries 1.5 kPa finishes, 1.5 kPa partitions and 1,044 kN of wall line loads. The retained 7 and 4 kN/m infill assumptions need confirmation for this height.')
table([['Model','CHS','FVD','D + L, kN','Seismic W, kN']]+[result(dict(**r,CHS=sz['CHS'],FVD=sz['FVD'])) for r,sz in zip(w,sizing,strict=True)],[1,.8,.8,1.76,2.14],(1,2,3,4))
para('The 4.0 kPa occupied and 1.5 kPa roof loads enter full gravity. Active seismic weight includes 30% of occupied live load, excludes roof live load and removes the fixed supports’ mass. Device locations keep a provisional 16.87 kN weight allowance per leg.')
h('Ultimate limit state')
data=[['Model','Tₓ, s','Ty, s','Vₓ, kN','Vy, kN','Drift, %']]
for j in range(7):
    x,y=a[j*4:j*4+2]
    assert x['axis']=='X' and y['axis']=='Y' and x['state']==y['state']=='ULS'
    data.append([x['layout'],*[f"{float(r['used_s']):.3f}"for r in (x,y)],*[f"{float(r['spectral_shear_kN']):,.0f}"for r in (x,y)],f"{peak([x,y],'spectral_drift_pct'):.3f}"])
table(data,[.92,.86,.86,1.27,1.27,1.32],(1,2,3,4,5))
para('The table uses adopted directional periods and scaled response spectrum shears. Rayleigh governs X. The 1.25 × empirical cap governs Y. Scaling to the static minimum explains the matching shears. Peak spectrum drift is 0.689% at ULS and 0.135% at SLS.')
code('NBC 105:2025 §§3.2.1–2 and 5.5.3. At 100 m the ULS static results serve as a comparison.',38)
title('Which reinforcement assumptions matter?')
para('The direct schedule uses identical bar assignments across layouts at a given location. The isolated frame check includes 25% seismic action. Distinct alternatives test a chevron imbalance and amplified actions in members next to braces.')
data=[['Calculation','Beam flags','Column use','Peak shear']]
labels=['M0 alone','All layouts, direct','Uncapped adjacency','Nominal imbalance','Capped adjacency']
for label,r in zip(labels,checks,strict=True):
    data.append([label,r['beam_flags'],pct(r['peak_column_use']),f"{float(r['peak_MPa']):.3f} MPa"])
table(data,[2.56,1.25,1.39,1.30],(1,2,3))
para('The direct and capped schedules use different cages. Direct columns have 20 or 28 Ø36 bars. The largest capped cage has 44 Ø40 and 12 Ø36, or 3.9945% steel. Its result depends on an assumed brace force limit.')
para('In the amplified alternatives, four level-12 joint directions require through-joint steel. The comparison credits the specified links. The 36 roof directions are excluded from the column-to-beam strength check.')
h('Why the larger demand remains open')
para('Amplifying adjacent earthquake actions by 2.75 while retaining gravity produces 4.422 MPa at beam 296, level 12. The project limit is 4 MPa. There are 28 local flags or 36 if the higher support force is applied to both ends. The two counts overlap.')
para('At fixed forces, an 800 mm beam in M50 still has 32 local flags. A 900 × 1,050 mm M45 beam with revised bars reaches 3.933 MPa. Its changed mass and stiffness have yet to be analysed. The adopted model remains 800 mm wide.')
para('Review the applicability of the steel bracing provisions to this hybrid RC structure. The assumed brace yield cap is a separate study choice.')
code('NBC 105:2025, Annex B §§6.1–6.2, adjacent members and brace actions.',117)
title('Nonlinear startup and remaining checks')
para('The matched Northridge pair uses RSN1086 Sylmar 090 and 360 along X and Y together. All runs begin at time zero with P–Delta and a 0.0025 s step. They sample the start of a 39.96 s record.')
tests=rows('Smoke/Summary')
data=[['Model','Frame','Time, s','Steps','Devices']]
for r in tests:data.append([r['layout'],'Elastic',r['time_s'],r['steps'],r['device_count']])
rc=sorted([json.loads(p.read_text('utf8'))for p in (root.parent/'Smoke').glob('RCM2_*/Signed.json')],key=lambda r:r['accepted_s'])
for r in rc:data.append(['M2',f"RC, tol. {r['tolerance']:.0e}",r['accepted_s'],r['increments'],r['devices']['count']])
assert rc
table(data,[.94,2.03,1.27,1.,1.26],(2,3,4))
para('The nonlinear model uses the direct schedule, 3,750 RC segments, 100 coupling hinges, 3,200 plated wall panels and 20 dampers at level 13. It adds confinement at 120 wall ends. Its wall edge constraints differ from the elastic study. Local equivalence remains open.')
para(f"The longest RC test covered {rc[-1]['accepted_s']:.3f} s with maximum energy residual divided by peak input of {rc[-1]['energy']['max_relative_error']*100:.4f}%. Its initial first-mode period was 2.401 s. Modal coverage exceeded 90% in both axes with 80 modes.")
para('The strict M2 run reached +87.565 kN in X and −1,390.43 kN in Y at 0.12 s. The largest damper force magnitude was 2.676 kN. Changing tolerance affected the first eight samples by at most 0.0064 kN in base shear.')
para('The dampers replace their host lines. Their nominal series stiffness is 362,478 kN/m. The small initial velocities cannot determine device capacity, stroke demand, optimum damping or performance at strong shaking.')
h('Other sensitivity checks')
table([['Project comparison','Over limit','Peak ratio']]+[[r['basis'],r['over_one']+' / '+r['checked'],f"{float(r['use']):.3f}"]for r in side],[3.26,1.71,1.53],(1,2))
para('The two IS-based pier checks describe overlapping populations. The 2 MPa coupling comparison is separate from the diagonal steel check. Each layout also has 100 local 2 m end piers with a length-to-thickness ratio of 3.33. The fixed openings are unchanged.')
code('NBC 105:2025 §9.3.2. The short XY checks do not cover a full record suite or swapped orientations.',69)
d.core_properties.title=head
d.core_properties.author='Structural analysis study'
d.save(root/'Member4000.docx')
