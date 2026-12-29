from word_base import *
import csv
def read(k):
 with open('Reports/'+k+'.csv',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def num(r,k):return float(r[k])
def high(rows,k):return max(rows,key=lambda r:num(r,k))
base='https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/'
pg('M1 spectra and wall force review')
para('M0 and M1 each completed 13 elastic stages. The separate Preview50 controller started M5 next. The 33 completed P36 windows still include one failed whole-pier screen. Keep the original queue intact.','Decision.')
sub('What changed in the building response')
para('M1 has a first ULS period of 2.258 s, compared with 2.355 s in M0. The M1 building analysis captured 95.299% of X mass and 93.199% of Y mass in 96 modes. Its ULS force combinations captured 95.289% and 93.200% in a separate modal solution.')
spec=read('PreviewMRSM');out=[]
for m in ['M0','M1']:
 for state in ('ULS','SLS'):
  for axis in 'XY':
   r=high([a for a in spec if a['layout']==m and a['state']==state and a['case'][0]==axis],'drift')
   out.append([m,state,axis,f"{num(r,'force_scale'):.4f}",f"{num(r,'scaled_kN'):,.0f}",r['storey'],f"{num(r,'drift'):.3%}",f"{num(r,'limit'):.2%}"])
table('Case|State|Axis|Scale|Base kN|Floor|Drift|Limit',out,[.7,.68,.57,.85,1.1,.69,1,.91],(3,4,5,6,7))
para('The force factors bring the response spectrum base shear to the ESM reference. The displacement scale remains 1.0. The stored ETABS comparison uses drift amplification of 3.5 at ULS and 1.0 at SLS. Each row gives the largest drift among three eccentricities.','How to read the table.',True)
sub('Keep the analysis methods separate')
para('M1 ULS static drift reached 0.664% in X and 1.042% in Y. The model marks this static check as a comparison. The empirical periods remain 1.648 s and 1.594 s in M0 and M1. In M1, the Y Rayleigh period of 2.244 s was capped at 1.993 s for the static calculation.')
para('M0 retained the failed 48-mode ULS attempt and the successful 96-mode retry. Its service combinations used 48 modes. Review 29 holds the M0 and M1 ULS force files. This review adds all eight M1 service combinations and 300 M1 storey rows.',small=True)
sub('M5 gravity and load path')
para('Under full dead plus live load, 32 support reactions sum to 354,992.87 kN. Reading only the column and wall rows leaves 18,155.59 kN unexplained. Shells, embedded nodes and direct loads account for that difference within rounding. All six load patterns balance. The separate Table 5 seismic weight is 319,742.77 kN.',small=True)
cite([('M0 recovery evidence',base+'PREVIEW50_REVIEW_29'),('Current data tables',base+'REVIEW_30')])
pg('Where the plate check governs')
para('The original 36 mm wall plate remains unchanged in every P36 window. At M5 Gorkha XY, the whole pier at storey 2 still exceeds the project screen at 47.4575 s. The calculated horizontal bar area was outside the valid stress range and cannot support a reinforcement decision.','Y12_Z4-8_X6-12.')
table('Quantity|Value|Interpretation',[
 ['Whole pier','1.051821','Total shear against the project plate reference.'],
 ['Plate shear','0.420799','Only the recorded steel component enters this check.'],
 ['Plate interaction','1.129374','Sampled axial force, bending and shear at the same cut.'],
 ['55 mm trial','0.688464','Same location and same P36 total shear. A changed model will redistribute forces.']
 ],[1.62,1.03,3.85],(1,))
para('At the total peak, the signed records bound the steel share between 47.20% and 52.01%. The net concrete stress ratio lies between 1.388 and 1.527 under the RC comparison. The measured 52.05% fraction belongs to a later sample. Check the steel connections, wall boundaries and local concrete transfer before revising the cage.',small=True)
sub('What simultaneous forces show at the base')
para('M0 Gorkha XY, X6_Z0-2.5_X6-8 at elevation 0 m controls the independent upper bound. The 55 mm sensitivity gives 1.2053 when separate extrema are combined. The largest synchronized value among 376 saved samples was 0.7111 at 47.185 s. The record contains 3,121 states including the initial state.')
table('Plate yield assumption|Bounds above 1|Largest sampled ratio',[
 ['345 MPa','51 at storey 1','0.943629'],['335 MPa sensitivity','71 across 4 storeys','0.987974']],[2.1,2.2,2.2],(2,))
para('In the controlling trace, absolute shear and moment peaked at 46.345 s. Axial force peaked at 47.465 s. The saved 0.02 s traces cannot exclude a higher interaction between samples. Use the plate yield stress certified for its thickness. Neither sensitivity qualifies Preview50.',small=True)
sub('Preview50 actions at the M5 storey 2 cut')
para('At elevation 4 m the largest absolute in-plane shear was 4,115.33 kN in 16 signed ULS static combinations and 4,166.82 kN in 16 ULS spectrum combinations. Spectrum component envelopes cannot supply concurrent N, M and V. These new elastic actions leave the Gorkha nonlinear check open. The P36 window also reaches 1.801 at a different cut on storey 1.',small=True)
para('The review covers 12,375 cuts. Of these, 10,125 have plate N, M and V extrema. The signed split resolves concrete separately at 7,425 cuts and leaves concrete plus links together at 4,950. Eight windows retain recorder warnings.',small=True)
cite([('Force bounds and archived traces',base+'REVIEW_30'),('Original M5 force recovery',base+'PREVIEW50_REVIEW_29')])
pg('Chi-Chi XY and the member decisions')
para('The two new four-second windows cover 34.875–38.875 s. M3 and M4 use different brace and device assignments. Their peak-to-peak comparison describes this interval only.','P36 quick checks.')
def row(r):
 return [r['layout'],f"{num(r,'drift_X'):.3%}",f"{num(r,'drift_Y'):.3%}",f"{num(r,'roof_X'):.1f}",f"{num(r,'roof_Y'):.1f}",f"{num(r,'Vx'):,.0f}",f"{num(r,'Vy'):,.0f}"]
table('Case|Drift X|Drift Y|Roof X mm|Roof Y mm|Vx kN|Vy kN',[row(r) for r in read('ChiChi')],[.65,.88,.88,1.08,1.08,.96,.97],(1,2,3,4,5,6))
para('Relative to M3, M4 reduced X and Y peak edge drift by 2.41% and 0.77%. Base shear fell by 2.88% and 0.68%, while roof motion rose by 2.72% and 1.38%. The 20 dampers recorded 823.5 kJ of signed terminal work and an estimated 800.4 kJ of dashpot energy. The change also includes replacement of host braces.')
para('The largest terminal force and travel were 1,669.45 kN and 18.32 mm on different legs. With the project margins, demands were 2,132.30 kN and 33.81 mm against assumed 3,000 kN and 125 mm ratings. Verify piston motion, temperature, cyclic endurance and support flexibility before changing Cd.',small=True)
sub('What still needs checking')
table('Component|Finding and next check',[
 ['Plate and wall','M3 and M4 pier screens reached 0.666 and 0.658. Sampled P36 plate interactions reached 1.433 and 1.519 at X6_Z0-2.5_X6-8. Verify the revised steel under its own loads.'],
 ['Column and brace','Column 985 reached 1.285 and 1.270 of its axial reference. Brace compression reached 1.056 and 1.052. Recheck biaxial column demand, brace stability and apex transfer.'],
 ['Beams and links','Five Taper17 static comparisons exceed 1.0. Check the M0 and M2 floor 20 beams, M4 and M6 floor 6 beams and M5 floor 4 coupling group. Verify anchorage before changing bars.']
 ],[1.54,4.96])
para('The 1,118 nonlinear rows include 633 screens within their limits, one over, 306 above reference, 109 within reference, 40 unavailable and 29 absent. Gravity, ESM, MRSM and the independent 25% frame account for 491 more P36 rows. See the separate Taper17 sheet for its 403 elastic groups.',small=True)
cite([('Taper17 elastic study',base+'TAPER17_REVIEW_28'),('Current Excel and data',base+'REVIEW_30')])
doc.save('Reports/Depth650_Review_30.docx')
