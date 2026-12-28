"""Design review memo. Generate after both studies and the member checks finish."""
from wordlib import *
import json, math

base=root.parent
def rows(p):
    with (base/p).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def peak(data,key):return max(float(x[key]) for x in data)
def us(x,n=0):return f'{float(x):,.{n}f}'
def statement(before, words, target, after):
    p=para(before);link(p,words,target);p.add_run(after)

sizes=rows('Build/Locations.csv')
floors=rows('Build/FloorWidths.csv')
mass=rows('Build/MassChange.csv')
ab=rows('Build/Comparison.csv')
assert len(sizes)==750 and len(mass)==7 and len(ab)==28
assert sum(int(x['width_mm'])==650 for x in sizes)==672
assert len(rows('Build/Jobs.csv'))==91 and len(rows('Build/Paths.csv'))==42
for x in mass:
    assert -22371 < float(x['weight_change_kN']) < -22336
    assert all(r['model_sha256']==x['selective_hash'] for r in ab if r['layout']==x['layout'])
summary=json.loads((base/'Decision.json').read_bytes())

title('Beam sizes at the outrigger and roof',False)
assert sum(int(x['depth_mm'])==1150 for x in sizes)==28
assert all(int(x['width_mm'])<=int(x['depth_mm']) for x in sizes)
para('The standard 650 × 1,050 mm beam covers 672 of 750 spans. There are 78 wider beams. Of these, 76 meet an in-plane brace or damper in at least one layout and two maintain continuity. All 14 beams with 1,100 mm width have 1,150 mm depth.')
h('Storey heights and clearances')
para('Levels 12–13 and 24–25 are 3.80 m apart. The other storeys are 4.00 m high. The 99.60 m roof elevation is common to all models. Eighteen beams at L12 and ten at L13 are 1,150 mm deep. Minimum clearance before finishes is 2.65 m under a frame beam and 2.30 m under a coupling beam.')
h('Widths by level')
para('Each row counts the 30 physical beams on one level. Widths are in millimetres. All layouts use this same map so the comparison isolates the outrigger system.')
widths=[650,700,750,800,850,900,1100]
ft=[['Floor','Location',*widths]]
for i in (11,12,13,14,23,24,25):
    r=floors[i-1]
    ft.append([i,r['role'],*[r['n'+str(w)] for w in widths]])
table(ft,[.59,1.90]+[.57]*7,range(2,9))
para('Every other floor uses 30 beams at 650 mm width. The diagonals spanning 3 m in plan shorten from 5.000 to 4.841 m between node centres. The actual damper body length depends on its end fittings.')
h('Effect of the revised geometry')
para('Dead weight falls by 22,337–22,370 kN against uniform 900 × 1,050 mm beams. Against the earlier selective 4 m design, the first-mode periods fall 0.72–1.49% and ULS modal base shears rise 0.43–1.04%. Both the beam sections and heights changed.')
statement('For columns 1,300 mm wide, a centred 650 mm beam projects inside the column faces. ', 'NBC 105:2025, Annex A §4.1.1 and Figure 4-1',nbc+'83',' limit beam proportions. The 4.70 m clear column bay permits up to 1,175 mm depth. A 5.05 m clear wall return permits 1,262.5 mm. The load ledger uses 5.35 m to the wall axis at those returns. Joint overlap remains a separate quantity check.')
para('See the floor plan and Build/Locations.csv for the exact section and elevation of each span.')

title('Gravity and lateral response')
para('All layouts share a 99.60 m roof and the same 25 floor elevations. The models retain M45 concrete, Fe550 reinforcement, 600 mm walls with a central 36 mm steel plate, 600 × 1,500 mm coupling beams and 140 mm slabs.')
h('Gravity and seismic weight')
para('Full gravity includes dead and live loads. Occupied floors carry 4 kPa live load. The accessible roof carries 1.5 kPa. Floor finish and partition each contribute 1.5 kPa. Line loads of 4 and 7 kN/m remain as assigned. Seismic weight includes 30% of occupied live load and excludes roof live load. Wall concrete occupies 564 mm after deducting the plate.')
tab=[['Model','D + L\nkN','Seismic\nkN','Tx\ns','Ty\ns','Vx\nkN','Vy\nkN']]
for x in mass:
    a,c=sorted((r for r in ab if r['layout']==x['layout'] and r['state']=='ULS'),key=lambda r:r['axis'])
    tab.append([x['layout'],us(x['gravity_new_kN']),us(x['seismic_new_kN']),us(a['used_s'],3),us(c['used_s'],3),us(a['spectral_shear_kN']),us(c['spectral_shear_kN'])])
table(tab,[.7,1.05,1.05,.7,.7,1.15,1.15],range(1,7))
para('T is the adopted period for equivalent static forces. V is the largest scaled modal response spectrum base shear across eccentricity cases for that direction. The model compares the directional Rayleigh period with the empirical upper bound separately in each layout.')
statement('For this building, ', 'NBC 105:2025 §§3.2.1–3.2.2',nbc+'38',' support modal analysis for ultimate design. Equivalent static ULS values provide a comparison and a scaling reference. Section 7.5 applies scaling to forces and reactions only.')
h('Drift and second-order effects')
for s,label in [('ULS','Ultimate'),('SLS','Serviceability')]:
    result=[r for r in ab if r['state']==s]
    para(f'{label} checks give maximum interstorey drift of {peak(result,"drift_pct"):.3f}% by the equivalent static method and {peak(result,"spectral_drift_pct"):.3f}% by the modal method. The §5.5.3 limit is {peak(result,"limit_pct"):.2f}%. Peak stability coefficient θ is {peak(result,"theta"):.4f}.')
para('See Build/Comparison.csv for all 28 model, direction and limit-state combinations. The P–Δ analysis uses the reassembled loads and stiffness.')

title('Strength and earthquake readiness')
h('Member checks')
for t in summary['strength']:para(t)
statement('The study omits the extra 2.75 multiplier on adjacent RC seismic axial force and moment. ', 'NBC 105:2025 Annex B §§1, 6.1–6.2 (pp. 81, 93–94)',nbc+'117',' covers steel framing including inverted-V bracing. Applicability to the mixed system requires confirmation. No exemption or code approval is claimed.')
h('Wall and slab limitations')
for t in summary['limitations']:para(t)
statement('The minimum length-to-thickness ratio in ', 'Annex A §5.1(3)',nbc+'99',' is 4. The 2 m return piers give 3.33 at 600 mm thickness. Treating each as a separate wall flags 100 locations in each layout. Openings stay fixed. The classification of the connected wall system requires review.')
statement('The P36 model enforces compatible steel and concrete motion. ', 'AISC 341-22 §H6', 'https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178',' requires separate evidence for boundary action, plate stability and connector forces if this system is used. No local receiver or anchor resistance is credited in this study.')
h('Bidirectional Northridge startup')
pilot=rows('Smoke/Startup.csv')
assert {r['layout'] for r in pilot}=={'M0','M2'} and all(r['increments']=='48' and r['energy_status']=='PASS' and r['relaxed_steps']=='0' for r in pilot)
para('M0 and M2 completed 48 steps to 0.120 s of 39.96 s without relaxing tolerance. Both energy checks passed. The trials do not reach peak shaking or size the dampers. The wall mesh changed pier 626 force by 15.70% in the elastic Y test. Full histories remain pending.')
title('Nonlinear model and check sequence')
install=rows('Build/InstalledDesigns.csv')
legs=rows('Build/LegsM2M4M6.csv')
assert len(install)==7 and len(legs)==80 and len(rows('Build/QuickChecks.csv'))==133
assert all(float(x['Cd'])==5200 and float(x['alpha'])==0.4 and abs(float(x['K'])-362478.461044)<0.00001 for x in legs)
para('The common model uses M45 concrete, Fe550 reinforcement, 1,300 mm square columns, 600 × 1,500 mm coupling beams and a 140 mm ShellDKGQ floor. The 600 mm wall includes a 36 mm vertical steel plate between two 282 mm concrete layers. The CHS braces are 406.4 × 20 mm without ribs.')
table([['Layout','CHS legs','FVD legs','Cd per FVD','Exponent α']]+[
    [x['layout'],x['brace_count'],x['devices'], '5,200' if int(x['devices']) else 'No FVD','0.4' if int(x['devices']) else '—'] for x in install],
    [1.02,1.13,1.14,1.52,1.55],(1,2,3,4))
statement('The ', 'OpenSees ViscousDamper model','https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material',' uses a spring and dashpot in series. The study sets K to 362,478.46 kN/m and Cd to 5,200 kN/(m/s)⁰·⁴ per device. Cd is a coefficient, not a force rating. The schedule in Build/LegsM2M4M6.csv is a numerical proposal. Product qualification remains open.')
h('Confined reinforcement and wall mapping')
para('Build/InstalledDesigns.csv binds the seven schedules to their models. Each layout has 750 beam spans, 450 column segments, 225 piers and 100 coupling beams. WallAudit and LiveAudit verified 1,150 end panels and 2,050 web panels in M0 and M2 startup trials and the M0 and M1 Loma Prieta installations. Compatible slip-free motion cannot establish connector strength.')
h('What the 133 checks can show')
para('Build/QuickChecks.csv lists 19 windows for eight records per layout. Each applies two simultaneous components in XY or YX order. Loma Prieta XY runs first, from 4.355 to 9.855 s. The step is 0.0025 s with 2.5% inherent damping. A window starts from gravity and omits earlier cyclic damage.')
statement('The schedule records inputs. Evaluate each result separately. See ', 'NBC 105:2025 §§9.3.1–9.3.3',nbc+'68', ' for time-history requirements. Full Northridge histories remain conditional on successful screens and device selection.')
d.core_properties.title='Beam sizes at the outrigger and roof'
d.core_properties.author='Thesis design review'
d.save(root/'Depth650.docx')
